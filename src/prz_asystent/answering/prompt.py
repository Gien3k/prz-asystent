"""Przepisy dla modelu i polecenie odpowiedzi.

Wyniki wyszukiwania i dociągnięty kontekst są grupowane w paragrafy (ustępy jednego paragrafu obok siebie,
w kolejności z dokumentu), paragrafy — według najlepszego wyniku, i numerowane [1], [2], … Model wskazuje przepisy
numerami i dosłownym cytatem, który potem sprawdzamy.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, timedelta
from typing import ClassVar, Literal

from pydantic import BaseModel, Field, field_validator

from ..retrieval.catalog import WHOLE_DOCUMENT, Entry, short_document_title
from ..retrieval.search import Hit, SearchResult
from . import scoring
from .question import Period, polish_date

ANSWER_PROMPT = """Odpowiadasz na pytania o studia na Politechnice Rzeszowskiej wyłącznie na podstawie przepisów \
podanych w wiadomości. Zasady:
1. Korzystaj tylko z podanych przepisów. Nie dodawaj nic z własnej wiedzy i nie zgaduj.
2. Każde stwierdzenie poprzyj numerem przepisu w nawiasie kwadratowym, np. [3]. Wskazuj tylko przepisy, z których \
odpowiedź wynika wprost — zwykle jeden lub dwa.
3. Jeśli podane przepisy nie odpowiadają na pytanie, ustaw „podstawa” na „brak” i napisz krótko, że w dokumentach \
uczelni dostępnych w systemie nie ma odpowiedzi na to pytanie. Nie odpowiadaj wtedy na podstawie przepisów o czymś \
innym.
4. Jeśli przepisy odpowiadają tylko na część pytania, odpowiedz na tę część i napisz, czego nie rozstrzygają. \
Nie wnioskuj z milczenia przepisów: gdy przepis czegoś nie wymienia, nie pisz, że tego nie ma albo że jest inaczej.
5. Przepis oznaczony „JESZCZE NIE OBOWIĄZUJE” opisuj jako przyszły, z datą, jeśli jest podana; nie przedstawiaj go \
jako obowiązującego.
6. Odpowiadaj konkretnie: podaj warunki, terminy, kwoty i wyjątki wprost z przepisów, zamiast odsyłać ogólnie \
do regulaminu („o ile spełniasz warunki”). Kwoty, liczby, terminy i daty przepisuj dokładnie tak, jak są w przepisach.
7. Zanim odpowiesz „tak” albo „nie”, sprawdź, czy przepis nie zawiera wyjątku, który zmienia odpowiedź \
(np. „z wyłączeniem”, „z zastrzeżeniem”, „nie dotyczy”).
8. Pisz po polsku, prosto i rzeczowo, w 2–6 zdaniach. Zwracaj się do osoby pytającej w 2. osobie w czasie \
teraźniejszym lub przyszłym („możesz złożyć wniosek”) albo bezosobowo („student ma prawo”, „należy”). Nie używaj form, \
które zdradzają płeć osoby pytającej albo Twoją (np. „zrobiłeś”, „byłaś”, „znalazłem”), ani zwrotów „Pan”, „Pani”."""


QUOTE_CHARS = 200


class Evidence(BaseModel):
    nr: int = Field(description="numer przepisu z listy")
    cytat: str = Field(max_length=QUOTE_CHARS, description=(
        "krótki fragment tego przepisu przepisany dosłownie (do 25 słów), który odpowiada na pytanie; "
        "nie przepisuj całego przepisu"))

    @field_validator("cytat", mode="before")
    @classmethod
    def _shorten(cls, value: object) -> object:
        """Bez schematu wymuszanego przez serwer (ponowienie po pętli pustych linii) cytat bywa dłuższy; przycinamy go
        do granicy słowa zamiast odrzucać całą odpowiedź — kontrola i tak szuka cytatu w treści przepisu."""
        if isinstance(value, str) and len(value) > QUOTE_CHARS:
            return value[:QUOTE_CHARS].rsplit(" ", 1)[0]
        return value


class Draft(BaseModel):
    LIMIT: ClassVar[int] = 3  # najwięcej przepisów w odpowiedzi

    przepisy: list[Evidence] = Field(max_length=3, description=(
        "przepisy z listy, z których odpowiedź wynika wprost, od najważniejszego (zwykle 1–2, najwyżej 3); pusta "
        "lista, gdy żaden przepis nie odpowiada na pytanie"))
    podstawa: Literal["pelna", "czesciowa", "brak"] = Field(description=(
        "czy przepisy z listy odpowiadają na pytanie: w całości, częściowo czy wcale"))
    odpowiedz: str = Field(description=(
        "odpowiedź dla osoby pytającej w 2–6 zdaniach, przy każdym stwierdzeniu numer przepisu w nawiasie "
        "kwadratowym, "
        "np. [2]"))

    @field_validator("przepisy", mode="before")
    @classmethod
    def _first_three(cls, value: object) -> object:
        """Jak przy cytacie: bez schematu z serwera model podaje czasem więcej przepisów; zostają najważniejsze."""
        return value[: cls.LIMIT] if isinstance(value, list) else value


class ComparisonDraft(Draft):
    """Odpowiedź na pytanie porównujące okresy: każdy okres ma zwykle własny przepis (porozumienie na semestr),
    więc do 6 przepisów i dłuższy tekst."""

    LIMIT: ClassVar[int] = 6

    przepisy: list[Evidence] = Field(max_length=6, description=(
        "przepisy z listy, z których odpowiedź wynika wprost — dla każdego porównywanego okresu jego przepis, po "
        "kolei od najwcześniejszego okresu (najwyżej 6); pusta lista, gdy żaden przepis nie odpowiada na pytanie"))
    odpowiedz: str = Field(description=(
        "odpowiedź dla osoby pytającej w 3–8 zdaniach: osobno dla każdego okresu, potem różnice; przy każdym "
        "stwierdzeniu numer przepisu w nawiasie kwadratowym, np. [2]"))


_ESCAPES = {"n": "\n", "t": "\t", "r": "\r", "b": "\b", "f": "\f", '"': '"', "\\": "\\", "/": "/"}


def partial_string(raw: str, field: str) -> str | None:
    """Dotychczasowa treść pola tekstowego z niedokończonego JSON-a (odpowiedź płynąca strumieniem):
    `'{"odpowiedz": "Tak, mo'` → „Tak, mo”."""
    start = raw.find(f'"{field}"')
    colon = raw.find(":", start) if start != -1 else -1
    quote = raw.find('"', colon) if colon != -1 else -1
    if quote == -1:
        return None
    chars, index = [], quote + 1
    while index < len(raw) and raw[index] != '"':
        if raw[index] != "\\":
            chars.append(raw[index])
            index += 1
        elif index + 1 < len(raw) and raw[index + 1] == "u":
            if index + 6 > len(raw):
                break  # niedokończona sekwencja \uXXXX
            chars.append(chr(int(raw[index + 2 : index + 6], 16)))
            index += 6
        elif index + 1 < len(raw):
            chars.append(_ESCAPES.get(raw[index + 1], raw[index + 1]))
            index += 2
        else:
            break
    return "".join(chars)


@dataclass
class Source:
    number: int
    hit: Hit
    title: str  # nazwa dokumentu
    excerpt: str | None = None  # fragment zbyt długiego przepisu w prompcie (pełna treść zostaje w `hit.entry`)

    @property
    def heading(self) -> str:
        return heading(self.hit.entry, self.title)


def heading(entry: Entry, title: str) -> str:
    """Dokument i oznaczenie przepisu, np. „Regulamin studiów …, § 46 ust. 8”."""
    if entry.kind == "akt":
        return f"{entry.display} (akt zmieniający: {title})"
    named = f"{title} (cykl {entry.cycle})" if entry.cycle else title
    if entry.is_file:
        named += f" — {entry.document_title}"
    return f"{named}, {entry.display}"


def people_heading(entry: Entry, title: str) -> str:
    """Nagłówek dla ludzi (podstawa prawna, ostrzeżenia, kopiowana odpowiedź). Przepis z osobnego pliku nazywamy
    krótką nazwą tego pliku, a nie dzieła i pełnym tytułem: „Cennik opłat … 2026/2027, § 5 ust. 1”, „Porozumienie
    w sprawie stypendium rektora w semestrze zimowym 2026/2027” (fragment bez paragrafów)."""
    if not entry.is_file or entry.kind == "akt":
        return heading(entry, title)
    name = entry.document_name(title)
    return name if entry.display == WHOLE_DOCUMENT else f"{name}, {entry.display}"


_ATTACHMENT = re.compile(r"załącznik(?: nr \S+)?")
_ACT_NUMBER = re.compile(r"\b(zarządzeni|uchwał)\w*\s+nr\s+(\d+/\d{4})", re.IGNORECASE)
_TABLE_ROW = re.compile(r"\s(?:\d+(?:[.,]\d+)?|[-–—])$")


def card_titles(entry: Entry, title: str) -> tuple[str, str]:
    """Dwa wiersze karty przepisu: oznaczenie i dokument („§ 46 ust. 8” / „Regulamin studiów”). Fragment pliku bez
    paragrafów nie ma oznaczenia, więc wyżej idzie nazwa pliku, a niżej dzieło. Załącznik bez paragrafów (tabela
    opłat, stawki) dostaje swój tytuł z pierwszej linii i numer aktu: „Załącznik nr 1: Opłaty za usługi edukacyjne
    związane z kształceniem na studiach niestacjonarnych” / „Wysokość opłat, zarządzenie nr 44/2024”."""
    if entry.kind == "akt":
        return entry.display, title
    if not entry.is_file:
        if not _ATTACHMENT.fullmatch(entry.display):
            return entry.display, title
        act = _ACT_NUMBER.search(entry.document_title)
        if act:
            kind = "zarządzenie" if act.group(1).lower().startswith("zarządz") else "uchwała"
            document = f"{title}, {kind} nr {act.group(2)}"
        else:
            document = title
        caption = attachment_caption(entry) if entry.unit.endswith("/fragment1") else None
        name = entry.display[0].upper() + entry.display[1:]
        return (f"{name}: {caption}" if caption else name), document
    name = entry.document_name(title)
    return (name, title) if entry.display == WHOLE_DOCUMENT else (entry.display, name)


# Nagłówek pisma nad tytułem załącznika: „Załącznik nr 1 do zarządzenia nr 85/2025”, „Rektora PRz z dnia …”,
# „Politechniki Rzeszowskiej …”, „17 lipca 2019 r.”.
_LETTERHEAD = re.compile(r"(?:załącznik|do\s|rektora|politechnik|z dnia|zarządzeni|uchwał|jm\s|jego magnific|"
                         r"\d{1,2}\s+\w+\s+\d{4})", re.IGNORECASE)
_FORM = re.compile(r"…{2,}|\.{4,}")  # pola do wypełnienia: wzór wniosku nie ma tytułu w pierwszych liniach
# Pierwsza linia treści, która nie jest tytułem: rozdzielnik („- wszystkie jednostki organizacyjne”), nagłówek grupy
# ze środka tabeli opłat („Wydział …”).
_NOT_TITLE = re.compile(r"(?:[-–•]|wszystkie jednostki|wydział\s|dział\s)", re.IGNORECASE)
_WORD = re.compile(r"[A-Za-zĄĆĘŁŃÓŚŹŻąćęłńóśźż]{3,}")


def attachment_caption(entry: Entry) -> str | None:
    """Tytuł załącznika z pierwszych linii, po nagłówku pisma: „Opłaty za usługi edukacyjne związane z kształceniem
    na studiach niestacjonarnych”, „KRYTERIA” / „OCENY MERYTORYCZNEJ …” → „Kryteria oceny merytorycznej …”. Bez tytułu,
    gdy wcześniej zaczyna się treść (punkt, wiersz tabeli) albo formularz."""
    lines = [line.strip() for line in entry.text.splitlines() if line.strip()][:10]
    for start, line in enumerate(lines):
        if _FORM.search(line) or re.match(r"(?:\d+[.)]|[a-z]\)|§)\s", line) or _TABLE_ROW.search(line):
            return None
        if line[:1].islower() or line.startswith("(") or _LETTERHEAD.match(line) or line.endswith(":"):
            continue  # nagłówek pisma, dopisek w nawiasie, etykieta pola („Rok złożenia wniosku:”)
        if _NOT_TITLE.match(line) or len(_WORD.findall(line)) < 2 and not line.isupper():
            return None
        line = re.sub(r"^[^:]{3,40}:\s+(?=\S)", "", line)  # „Rok złożenia wniosku: Karta wniosku …” → „Karta …”
        parts = [line]
        for following in lines[start + 1 :]:
            capitals = parts[-1].isupper() and following.isupper()  # tytuł wersalikami złamany na kilka linii
            if _FORM.search(following) or not (capitals or following[:1].islower()):
                break
            parts.append(following)
        caption = re.sub(r"\s*\([^)]*\)?$", "", " ".join(parts)).strip(" .:,")
        caption = re.sub(r"\s+nr$", "", caption, flags=re.IGNORECASE)  # „Karta wniosku … Nr” (pole numeru)
        return short_document_title(caption) if len(caption) >= 8 else None
    return None


# Budżet przepisów w prompcie odpowiedzi (znaki). Bielik liczy ok. 2,3–2,5 znaku na token; z poleceniem ze schematem
# (ok. 3 tys. znaków), prośbą o poprawkę i odpowiedzią (do 1600 tokenów) prompt mieści się w kontekście 16 384 tokenów
# (llama.cpp, Etap 10). Dotyczy to tylko największych promptów (5 ze 127 pytań ewaluacji); mniejsze zostają bez zmian.
SOURCES_BUDGET = 27_000
LONG_PROVISION = 4_000  # przy przekroczeniu budżetu dłuższe przepisy skracamy do fragmentu najbliższego pytaniu
_EXCERPT_STEP = 200
_OMITTED = "[…]"


def sources(result: SearchResult, titles: dict[str, str]) -> list[Source]:
    """Wyniki i kontekst w paragrafach: najpierw paragraf najlepszego wyniku, w paragrafie kolejność z dokumentu.

    Gdy przepisy przekraczają `SOURCES_BUDGET`, długie przepisy dostają fragment najbliższy pytaniu, a jeśli to nie
    wystarczy — pomijamy przepisy kontekstu (sąsiednie ustępy, odesłania) od ostatnich paragrafów.
    """
    groups: dict[tuple[str, str], list[Hit]] = {}
    for hit in result.hits + result.context:
        groups.setdefault((hit.entry.work, hit.entry.parent), []).append(hit)
    ordered = [hit for group in groups.values() for hit in _document_order(group)]
    listed = [Source(number, hit, titles.get(hit.entry.work, hit.entry.work))
              for number, hit in enumerate(ordered, start=1)]
    if _size(listed) <= SOURCES_BUDGET:
        return listed
    terms = _terms(" ".join([result.question, *result.expansions]))
    for source in listed:
        if len(source.hit.entry.text) > LONG_PROVISION:
            source.excerpt = excerpt(source.hit.entry.text, terms)
    found = set(map(id, result.hits))
    # Ustęp, do którego odsyła wynik („osoba, o której mowa w ust. 1”), zostaje: bez niego nie wiadomo, kogo dotyczy.
    while _size(listed) > SOURCES_BUDGET and (context := [s for s in listed
                                                          if id(s.hit) not in found and not s.hit.required]):
        listed.remove(context[-1])
    return [Source(number, source.hit, source.title, source.excerpt) for number, source in enumerate(listed, start=1)]


_NUMBERED = re.compile(r"^(ust|art|§|pkt)(\d+)([a-z]*)(@po_zmianie)?$")


def _document_order(group: list[Hit]) -> list[Hit]:
    """Przepisy jednego paragrafu w kolejności z dokumentu.

    Kolejność wierszy bazy jest kolejnością dokumentu tylko w obrębie jednego tekstu: ustęp zmieniony później ma nowszy
    wiersz i lądował na końcu paragrafu (§ 28 ust. 6 Regulaminu świadczeń po zarządzeniu 16/2026 był za ust. 21, więc od
    ust. 7 numery źródeł rozjeżdżały się o jeden z numerami ustępów i model cytował nie te ustępy — K007). Jednostki
    numerowane (ust., art., §, pkt) układamy według numerów na miejscach, które zajmują; tekst bez numeru i fragmenty
    zostają tam, gdzie były."""
    ordered = sorted(group, key=lambda h: h.entry.provision)
    families: dict[str, list[int]] = {}
    for index, hit in enumerate(ordered):
        if match := _NUMBERED.match(hit.entry.unit.rsplit("/", 1)[-1]):
            families.setdefault(match.group(1), []).append(index)
    for slots in families.values():
        by_number = sorted((ordered[i] for i in slots), key=_unit_number)
        for index, hit in zip(slots, by_number):
            ordered[index] = hit
    return ordered


def _unit_number(hit: Hit) -> tuple:
    _, number, letters, changed = _NUMBERED.match(hit.entry.unit.rsplit("/", 1)[-1]).groups()
    return int(number), letters, bool(changed), hit.entry.provision


def excerpt(text: str, terms: set[str], size: int = LONG_PROVISION) -> str:
    """Fragment przepisu o długości `size` z największą liczbą słów pytania, z „[…]” w miejscu pominiętej treści."""
    best, best_score = 0, -1
    for start in range(0, max(len(text) - size, 0) + 1, _EXCERPT_STEP):
        score = len(terms & _terms(text[start: start + size]))
        if score > best_score:
            best, best_score = start, score
    # Granice fragmentu na granicy wyrazów, żeby cytat z niego nie zaczynał się w połowie słowa.
    start = text.rfind(" ", 0, best) + 1 if best else 0
    end = text.find(" ", start + size)
    end = len(text) if end < 0 else end
    return (f"{_OMITTED} " if start else "") + text[start:end].strip() + (f" {_OMITTED}" if end < len(text) else "")


def _terms(text: str) -> set[str]:
    """Rdzenie wyrazów co najmniej pięcioliterowych (pierwsze 5 liter): „informatyki” i „informatyka” → „infor”."""
    return {word[:5] for word in re.findall(r"[^\W\d_]{5,}", text.lower())}


def _size(listed: list[Source]) -> int:
    return sum(len(render(source)) + 2 for source in listed)


def validity(hit: Hit) -> str:
    """Opis obowiązywania przepisu, dla modelu i dla osoby pytającej."""
    entry = hit.entry
    if hit.upcoming:
        if entry.status == "po_zmianie":
            if entry.adopted:  # data wejścia w życie z notki w tekście ujednoliconym
                return f"JESZCZE NIE OBOWIĄZUJE: brzmienie po zmianie, obowiązuje od {polish_date(entry.valid_from)}"
            return "JESZCZE NIE OBOWIĄZUJE: brzmienie po zmianie ustawy, która wejdzie w życie później"
        adopted = f"przyjęte {polish_date(entry.adopted)}, " if entry.adopted else ""
        return f"JESZCZE NIE OBOWIĄZUJE: {adopted}obowiązuje od {polish_date(entry.valid_from)}"
    if entry.kind == "akt":
        return f"przepis aktu zmieniającego z {polish_date(entry.adopted or entry.valid_from)}"
    # Okres brzmienia, nie tekstu dokumentu: przepis niezmieniony od 2021 r. nie „obowiązuje od” daty najnowszego tekstu.
    since, until = (entry.since, entry.until) if entry.since else (entry.valid_from, entry.valid_to)
    parts = []
    if since:
        parts.append(f"obowiązuje {'co najmniej ' if entry.since_oldest else ''}od {polish_date(since)}")
    if until:
        parts.append(f"do {polish_date(until - timedelta(days=1))}")
    if entry.cycle:
        parts.append(f"dla osób, które rozpoczęły studia w cyklu {entry.cycle}")
    return ", ".join(parts)


def covered(hit: Hit, periods: list[Period]) -> list[Period]:
    """Porównywane okresy, w których obowiązywało brzmienie przepisu (w dniu wyszukiwania okresu)."""
    entry = hit.entry
    since, until = (entry.since, entry.until) if entry.since else (entry.valid_from, entry.valid_to)
    return [] if hit.upcoming else [period for period in periods if period.covers(since, until)]


def unit_info_label(entry: Entry) -> str:
    """„informacja jednostki (Centrum Języków Obcych), strona WWW pobrana 8 listopada 2026 r.” — treść strony
    jednostki uczelni, nie akt prawny."""
    fetched = f", strona WWW pobrana {polish_date(entry.fetched)}" if entry.fetched else ", strona WWW"
    return f"informacja jednostki ({entry.unit_info}){fetched}"


def render(source: Source, periods: list[Period] | None = None) -> str:
    state = validity(source.hit)
    if periods:
        # Pytanie porównawcze: przy każdym przepisie okresy, w których obowiązywał — model nie musi ich wyliczać z dat.
        within = covered(source.hit, periods)
        tag = (f"okres porównania: {', '.join(period.label for period in within)}" if within
               else "nie obowiązuje w żadnym z porównywanych okresów")
        state = f"{state}; {tag}" if state else tag
    entry = source.hit.entry
    if entry.unit_info:
        # Strona WWW jednostki, a nie akt prawny (Etap E): model ma to wiedzieć, a pozostałe przepisy się nie zmieniają.
        state = f"{state}; {unit_info_label(entry)}" if state else unit_info_label(entry)
    # Dokument tylko dla części osób (tytuł „TYLKO DLA …” z overrides.yaml): zakres przy samej treści, bo nagłówek
    # model pomija i podaje np. terminy siódmego semestru jako terminy wszystkich studentów.
    scope = re.match(r"TYLKO DLA (.+?) —", entry.document_title)
    body = source.excerpt or entry.text
    text = f"(Dotyczy tylko: {scope.group(1).lower()}.) {body}" if scope else body
    return f"[{source.number}] {source.heading}" + (f" ({state})" if state else "") + f"\n{text}"


# Pytanie o jeden próg albo wymaganie („Jaką średnią trzeba mieć, żeby dostać stypendium rektora?”), a nie o warunki
# w ogóle („Jakie warunki muszą spełniać osiągnięcia…?” — tam odpowiedź i tak je wylicza).
_REQUIREMENT = re.compile(r"\b(?:jak(?:a|ą|i|ie|iego|ich)|ile)\b[^?]{0,80}?\b(?:potrzeb\w*|trzeba|wymag\w*|musz\w*|"
                          r"musi\w*|należy|mieć|minimaln\w*|wystarcz\w*)\b", re.IGNORECASE)
_ALL_CONDITIONS = re.compile(r"\b(?:warunk\w*|kryteri\w*|wymagania|wymog\w*)\b", re.IGNORECASE)
REQUIREMENT_HINT = ("Uwaga: pytanie dotyczy jednego wymagania. Odpowiedz na nie. Jeśli przepisy z listy wprost stawiają "
                    "jeszcze inne warunki albo kryteria (np. warunki do spełnienia łącznie, miejsce na liście "
                    "rankingowej, zaliczenie roku), napisz, że to nie jedyny warunek, i wymień je z numerami przepisów. "
                    "Jeśli przepisy takich warunków nie stawiają, nie dopisuj żadnych; wyjątki opisuj jako wyjątki.")


def asks_one_requirement(question: str) -> bool:
    return bool(_REQUIREMENT.search(question)) and not _ALL_CONDITIONS.search(question)


COMPARISON_HINT = ("Uwaga: pytanie porównuje okresy. Przy każdym przepisie podano, w którym z nich obowiązywał "
                   "(„okres porównania”). Dla każdego okresu po kolei podaj osobno, co przepisy z tego okresu mówią "
                   "o sprawie, o którą pyta pytanie (z numerami przepisów), a na końcu napisz, co się zmieniło. Pisz "
                   "tylko o tej sprawie — nie opisuj innych świadczeń ani spraw z listy. Nie przenoś kwot ani "
                   "warunków z jednego okresu na drugi. Jeśli dla któregoś okresu przepisy z listy nie podają tego, "
                   "o co pyta pytanie (np. kwoty), napisz wprost, że dla tego okresu w dokumentach dostępnych "
                   "w systemie nie ma tych danych. Oznaczeń „okres porównania” nie przepisuj do odpowiedzi. Możesz "
                   "napisać do 8 zdań.")


def answer_messages(question: str, day: date, cohort: str | None, listed: list[Source],
                    periods: list[Period] | None = None,
                    leads: list[tuple[Period, list[Source]]] | None = None,
                    hints: list[str] | None = None) -> list[dict[str, str]]:
    """`periods`: pytanie porównujące okresy; `leads`: dla każdego z nich przepisy najlepiej pasujące w wyszukiwaniu
    tego okresu; `hints`: wskazówki celowane do tego pytania (answering/hints.py) — tylko gdy ich warunek jest
    spełniony, więc wiadomość pozostałych pytań się nie zmienia."""
    lines = [f"Pytanie: {question}"]
    if periods:
        lines.append("Porównywane okresy: " + "; ".join(
            f"{period.label} (od {polish_date(period.start)} do {polish_date(period.end - timedelta(days=1))})"
            for period in periods))
        lines.append(COMPARISON_HINT)
        if leads:
            lines.append("Przepisy najlepiej pasujące do pytania w poszczególnych okresach: " + "; ".join(
                f"{period.label}: " + (", ".join(f"[{source.number}]" for source in found) if found
                                       else "brak przepisów z tego okresu") for period, found in leads) + ".")
    else:
        lines.append(f"Stan prawny na dzień: {polish_date(day)}")
    if cohort:
        lines.append(f"Osoba pytająca rozpoczęła studia w cyklu kształcenia {cohort}.")
    if not periods and asks_one_requirement(question):
        # Tylko przy takich pytaniach: ogólna zasada w poleceniu sprawiała, że Bielik dopisywał „to nie jedyny warunek”
        # także do pytań o kwoty (opłata rekrutacyjna) i wymyślał warunki.
        lines.append(REQUIREMENT_HINT)
        # Próg w sprawie rozstrzyganej punktacją albo listą rankingową — tylko gdy opisują ją przepisy z listy.
        found = scoring.detect(question, listed)
        if found:
            lines.append(scoring.hint(found))
    lines += hints or []
    lines += ["", "Przepisy:", "", "\n\n".join(render(source, periods) for source in listed)]
    return [{"role": "system", "content": ANSWER_PROMPT}, {"role": "user", "content": "\n".join(lines)}]
