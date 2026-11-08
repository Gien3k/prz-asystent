"""Składanie brzmień z aktów zmieniających (Etap 4b): okresy bez tekstu jednolitego.

Akt zmieniający PRz wylicza zmiany po „wprowadza się następujące zmiany:”, np.
  1) w § 15 ust. 2 otrzymuje brzmienie: „2. …”;
  2) w § 42 po ust. 6 dodaje się ust. 6a w brzmieniu: „6a. …”;
  3) w § 55 uchyla się ust. 2 i 3;
  4) zmianie ulega załącznik nr 6 do Regulaminu i otrzymuje brzmienie określone w załączniku nr 1 do zarządzenia.
Zmieniany paragraf składamy z przepisów bieżącego stanu, nanosimy zmianę i przepuszczamy przez ten sam parser co teksty
jednolite — oznaczenia przepisów („§15/ust2”) są wtedy takie same jak w tekstach oficjalnych. Zmiany, których nie
umiemy nanieść (np. tiret, zmiany bez cudzysłowu), zostają w `problems`: stan jest wtedy nadal przybliżony.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import date, timedelta

from ..structure.lines import Line
from ..structure.parser import Chunk, chunks, parse

# Bez odesłań w adresie zmiany: „w pkt 1 ppkt 3) załącznika nr 2 … litera a) otrzymuje brzmienie” to jeden punkt.
# Spacja po numerze bywa zgubiona („10)załącznik nr 3 do Regulaminu …”, zarządzenie 17/2026): numer punktu przed literą
# też otwiera punkt — bez tego cztery zmiany sklejały się z poprzednim punktem i przepadały bez komunikatu.
_ITEM = re.compile(r"(?:^|(?<=\s))(?<!pkt )(?<!pkt\.\s)(?<!lit\. )(?<!litera )(\d+|[a-z])\)(?:\s|(?=[^\W\d_]))")
_PARAGRAPH = r"§\s*(\d+[a-z]*)"
_NUMBERS = r"(\d+[a-z]*)(?:\s*[-–]\s*(\d+[a-z]*))?((?:\s*(?:,|\bi\b|\boraz\b)\s*\d+[a-z]*)*)"
_UST = re.compile(r"\bust(?:\.|ęp\w*)?\s*" + _NUMBERS)
_PKT = re.compile(r"\b(?:pkt\.?|punkt\w*|punkci\w*)\s*" + _NUMBERS)
_PAR = re.compile(r"§\s*" + _NUMBERS)
_ART = re.compile(r"\bart\.\s*" + _NUMBERS, re.IGNORECASE)
# „nr” bywa pominięte: „ustala się treść załącznika 7a, który otrzymuje brzmienie określone w załączniku nr 4 …”
# (zarządzenie 2/2024) — bez tego celem był załącznik nr 4 (źródło nowego brzmienia).
_ATTACHMENT = re.compile(r"załącznik\w*\s+(?:do\s+Regulaminu\s+)?(?:nr\s*)?(\d+[a-z]*)\b", re.IGNORECASE)
_REPLACE = re.compile(r"otrzymuj[eą]\s+(?:następujące\s+)?(?:nowe\s+)?brzmienie")
_ADD = re.compile(r"dodaje\s+się\s+(ust(?:\.|ęp\w*)?|pkt\.?|punkt\w*|§|art\.|lit\.)\s*(\d+[a-z]*|[a-z]{1,2}\b)")
_AFTER = re.compile(r"\bpo\s+(ust(?:\.|ęp\w*)?|pkt\.?|punkcie|§|art\.|lit\.)\s*(\d+[a-z]*|[a-z]{1,2}\b)")
_LIT = re.compile(r"\blit\.\s*([a-z]{1,2})\b(?:\s*(?:[-–]|\bi\b|,)\s*([a-z]{1,2})\b)?")
_INTRODUCTION = re.compile(r"wprowadzeni\w*\s+do\s+wyliczenia")
_REPEAL = re.compile(r"\b(?:uchyla|skreśla)\s+się\b")
# „… otrzymuje brzmienie określone w załączniku nr 1 do niniejszego zarządzenia” (numer bywa pominięty).
_FROM_ATTACHMENT = re.compile(r"brzmieni\w*\s+określon\w*\s+w\s+załączniku(?:\s+nr\s*(\d+[a-z]*))?\s+do\s+niniejsz")
INTRO = r"wprowadza\s+się\s+następując\w+\s+zmian\w*\s*:"  # „… wprowadza się następujące zmiany:” (zmianę)
_INTRO = re.compile(INTRO)
_NEW_TEXT = re.compile(r"brzmieni\w*\s*:")
_NO_OP = re.compile(r"spis\s+treści|\btytuł\w*\b.*zastępuje\s+się\s+tytułem", re.IGNORECASE)
_PERIOD_TO_SEMICOLON = re.compile(r"kropkę\s+zastępuje\s+się\s+średnikiem")
_WORDS = re.compile(r"wyraz\w*\s+(Q\d+)\s+zastępuje\s+się\s+(?:użyty\w*\s+w\s+odpowiedni\w*\s+(?:liczbie\s+i\s+"
                    r"odpowiedni\w*\s+)?przypadku\s+)?wyraz\w*\s+(Q\d+)")
_WORDS_AFTER = re.compile(r"\bpo\s+wyraz\w*\s+(Q\d+)\s+dodaje\s+się\s+(przecinek\s+i\s+)?wyraz\w*\s+(Q\d+)")
_WORDS_DELETED = re.compile(r"\bskreśla\s+się\s+wyraz\w*\s+(Q\d+)")
# „w różnym przypadku”, „użytymi w odpowiednim przypadku” — wyrazy także w odmienionych formach
_INFLECTED = re.compile(r"(?:różn|odpowiedni)\w*\s+(?:liczbie|przypadku)")
_FUNCTION_WORDS = {"i", "lub", "albo", "oraz", "a", "w", "we", "z", "ze", "do", "na", "o", "od", "po", "przez", "dla"}
_QUOTE = re.compile(r"Q(\d+)")
# Załącznik do załącznika: „… załącznik nr 3 do umowy …, stanowiącej załącznik nr 4 do Regulaminu”.
_NESTED_ATTACHMENT = re.compile(r"stanowiąc\w*\s+załącznik\w*\s+nr\s*(\d+[a-z]*)", re.IGNORECASE)
# Część przepisu: „zdanie drugie”, „w zdaniu pierwszym”; „w części wspólnej” (tekst po wyliczeniu, od „–”).
_ORDINALS = {"pierwsz": 1, "drug": 2, "trzec": 3, "czwart": 4, "piąt": 5, "szóst": 6, "siódm": 7, "ósm": 8}
_SENTENCE = re.compile(r"\bzda(?:nie|niu|nia)\s+(" + "|".join(_ORDINALS) + r")\w*")
_COMMON = re.compile(r"częś\w+\s+wspóln")
_ADD_SENTENCE = re.compile(r"dodaje\s+się\s+zda(?:nie|nia)\b")
# Odesłanie do dziennika urzędowego; teksty jednolite uaktualniają je redakcyjnie („(Dz. U. z 2021 r. poz. 372)”).
_JOURNAL = r"\(Dz\.\s*U\.[^()]*(?:\([^()]*\)[^()]*)*\)"
# Ta sama zmiana wyrazów w kilku przepisach: „w art. 264 w zdaniu pierwszym oraz w art. 271 w ust. 4 …”,
# „w art. 226a w ust. 1, w ust. 2 we wprowadzeniu do wyliczenia i w ust. 3 …”.
_MANY = re.compile(r"(?:,|\s+oraz|\s+i)\s+(?=w\s+(?:art\.|§)\s*\d)")
_MANY_UST = re.compile(r"(?:,|\s+oraz|\s+i)\s+(?=w\s+ust\.\s*\d)")
# Skróty, po których kropka nie kończy zdania.
_NOT_END = {"art", "ust", "pkt", "lit", "poz", "nr", "r", "Dz", "U", "Urz", "tj", "np", "ok", "zm", "późn", "im",
            "prof", "dr", "św", "tzw", "str", "t", "rozdz", "zał", "in", "m", "godz", "proc"}


@dataclass(frozen=True)
class Top:
    """Jednostka najwyższego poziomu zmienianego aktu: paragraf (akty PRz, rozporządzenie) albo artykuł (ustawa)."""

    address: re.Pattern[str]  # „§ 15”, „art. 77” (z zakresami i wyliczeniami numerów)
    key: str  # przedrostek identyfikatora przepisu: „§15”, „art77”
    header: str  # nagłówek do ponownego parsowania: „§ 15.”, „Art. 77.”
    heading: str  # nagłówek na początku nowego brzmienia (do odcięcia)
    end: str  # koniec wyliczenia zmian: następny paragraf albo artykuł aktu zmieniającego


PARAGRAPHS = Top(_PAR, "§", "§ {}.", r"§\s*{}\b\.?", r"(?m)^\s*§\s*2\b")
ARTICLES = Top(_ART, "art", "Art. {}.", r"Art\.\s*{}\b\.?", r"(?m)^\s*Art\.\s*\d+[a-z]*\.\s")


@dataclass
class State:
    """Brzmienie dzieła: przepisy w kolejności z dokumentu i dokument, z którego pochodzi każdy z nich."""

    chunks: dict[str, Chunk]
    documents: dict[str, str]

    def copy(self) -> State:
        return State(dict(self.chunks), dict(self.documents))


@dataclass
class Result:
    state: State
    applied: int = 0
    problems: list[str] = field(default_factory=list)
    # Przepisy, których dotyczą nienaniesione zmiany („zal8/”, „§29”); None — nie wiadomo (np. brak wyliczenia zmian).
    scopes: list[str | None] = field(default_factory=list)
    top: Top = PARAGRAPHS
    absent: bool = False  # akt nie wymienia dzieła — nie ma w nim czego nanosić
    skipped: int = 0  # punkty pominięte, bo wchodzą w życie w innym dniu


def amend(state: State, text: str, document: str, attachments: dict[str, list[Chunk]], top: Top = PARAGRAPHS,
          anchor: str | None = None, points: set[str] | None = None, skip: frozenset[str] = frozenset()) -> Result:
    """Nanosi zmiany z treści aktu zmieniającego `text` (linie z PDF) na kopię stanu. `attachments`: fragmenty
    załączników samego aktu („zal1” → …), gdy załącznik regulaminu „otrzymuje brzmienie określone w załączniku”.
    `anchor`: początek części aktu dotyczącej zmienianego dzieła — ustawa zmieniająca zmienia zwykle kilka ustaw
    („Art. 5. W ustawie z dnia 20 lipca 2018 r. – Prawo o szkolnictwie wyższym i nauce … wprowadza się …”)."""
    result = Result(state.copy(), top=top)
    if anchor is not None:
        found = re.search(anchor, text)
        if found is None:
            # Akt w ogóle nie wymienia dzieła (ELI wiąże go z ustawą z innego powodu): nic nie zmienia w jego tekście.
            if re.search(re.sub(r"^W\\s\+\w+\\s\+", "", anchor), text, re.IGNORECASE) is None:
                result.absent = True
                return result
            result.problems.append("w akcie nie ma zmian tego dzieła")
            result.scopes.append(None)
            return result
        # Tylko artykuł aktu zmieniającego, który dotyczy dzieła: następny artykuł zmienia już inną ustawę. Granicę
        # szukamy w tekście bez cytatów, bo nowe brzmienia bywają całymi artykułami („„Art. 77a. …”).
        plain, quotes = _mask_quotes(text[found.end():])
        stop = re.search(top.end, plain)
        section = plain[: stop.start()] if stop else plain
        intro = _INTRO.search(section)
        if intro is None:
            # Jedna zmiana bez wyliczenia: „W ustawie … (Dz. U. …) w art. 107 ust. 2 otrzymuje brzmienie: „…”.”
            if (points is None or "1" in points) and "1" not in skip:
                _apply_item(result, re.sub(r"^\s*\([^)]*\)\s*", "", section), quotes, document, attachments)
            return result
        common = re.search(r"\bw\s+((?:§|art\.)\s*\d+[a-z]*)\s*$", section[max(0, intro.start() - 40): intro.start()])
        _apply_items(result, _split(section[intro.end():], numbered=True), common, quotes, document, attachments,
                     points, skip)
        return result
    intro = _INTRO.search(text)
    if intro is None:
        # Jedna zmiana bez wyliczenia: „§ 1 W zarządzeniu nr 70/2025 … zmianie ulega załącznik nr 4 …”.
        plain, quotes = _mask_quotes(text)
        # „§ 1 W zarządzeniu nr 70/2025 … zmianie ulega …” albo „§ 1 Załącznik nr 14 do Regulaminu … otrzymuje
        # brzmienie określone w załączniku do niniejszego zarządzenia.” (zarządzenie 117/2021).
        single = re.search(r"§\s*1\.?\s+((?:W\s+(?:zarządzeniu|uchwale|[Rr]egulaminie)|Załącznik\s+nr\s*\d+[a-z]*\s+do"
                           r"\s+[Rr]egulaminu)\b.*?)(?=§\s*2\b|\Z)", plain, re.S)
        if single and (_verb(single.group(1)) or _FROM_ATTACHMENT.search(single.group(1))):
            if (points is None or "1" in points) and "1" not in skip:
                _apply_item(result, single.group(1), quotes, document, attachments)
            return result
        result.problems.append("brak wyliczenia zmian („wprowadza się następujące zmiany:”)")
        result.scopes.append(None)
        return result
    # „…, w § 25 wprowadza się następujące zmiany: 1) w ust. 3 …” — paragraf albo artykuł wspólny dla punktów.
    before = text[max(0, intro.start() - 40): intro.start()].strip()
    common = re.search(r"\bw\s+((?:§|art\.)\s*\d+[a-z]*)\s*$", before)
    plain, quotes = _mask_quotes(text[intro.end():])
    end = re.search(_end_of_changes(text[: intro.start()], top), plain)
    plain = plain[: end.start()] if end else plain
    _apply_items(result, _split(plain, numbered=True) or [plain], common, quotes, document, attachments, points, skip)
    return result


def _end_of_changes(before_intro: str, top: Top) -> str:
    """Koniec wyliczenia zmian: następny paragraf aktu po tym, w którym stoi „wprowadza się następujące zmiany:” —
    zwykle § 2, ale w zarządzeniu 81/2025 zmiany są w § 3 (bez tego punkty z § 5 „3) kanclerzowi …” były zmianami)."""
    if top.key == "§" and (paragraphs := re.findall(r"(?m)^\s*§\s*(\d+)\b", before_intro)):
        return rf"(?m)^\s*§\s*{int(paragraphs[-1]) + 1}\b"
    return top.end


def _apply_items(result: Result, items: list[str], common: re.Match[str] | None, quotes: list[str], document: str,
                 attachments: dict[str, list[Chunk]], points: set[str] | None = None,
                 skip: frozenset[str] = frozenset()) -> None:
    """`points`/`skip`: tylko te punkty wyliczenia zmian albo bez tych (akt wchodzący w życie etapami); „9/a” to
    litera a w punkcie 9."""
    for number, item in enumerate(items, start=1):
        key = str(number)
        letters = {point.split("/")[1] for point in points or () if point.startswith(key + "/")}
        if (points is not None and key not in points and not letters) or key in skip:
            result.skipped += 1
            continue
        if common and not result.top.address.search(item):
            item = f"w {common.group(1)} {item}"
        only = letters if points is not None and key not in points else None
        without = frozenset(point.split("/")[1] for point in skip if point.startswith(key + "/"))
        _apply_item(result, item, quotes, document, attachments, only, without)


@dataclass
class Schedule:
    """Terminy wejścia w życie zmian dzieła, gdy akt zmieniający wchodzi w życie etapami."""

    # Dzień → punkty wyliczenia zmian („12”, z literą: „9/a”), także wcześniejszy niż dzień wejścia w życie aktu.
    later: dict[date, set[str]] = field(default_factory=dict)
    whole: date | None = None  # cała część aktu dotycząca dzieła wchodzi w życie tego dnia
    unclear: list[str] = field(default_factory=list)  # wyjątki, których nie umiemy przypisać do punktów
    # Punkty wchodzące w życie „z dniem określonym w komunikacie” (dnia nie znamy); `unknown_whole` — cała część aktu.
    unknown: set[str] = field(default_factory=set)
    unknown_whole: bool = False

    def __bool__(self) -> bool:
        return bool(self.later or self.whole or self.unclear or self.unknown or self.unknown_whole)


def schedule(text: str, anchor: str) -> Schedule:
    """Wyjątki z przepisu o wejściu w życie aktu zmieniającego, które dotyczą części zmieniającej dzieło, np.
    „z wyjątkiem: … 2) art. 13 pkt 12–15, 17 i 18, które wchodzą w życie z dniem 1 października 2023 r.”, „art. 1
    pkt 9 lit. a, który wchodzi w życie z dniem następującym po dniu ogłoszenia” (dzień ogłoszenia z nagłówka
    Dziennika Ustaw). Niejasne są wyjątki dla ustępów i zdań artykułu zmieniającego."""
    result = Schedule()
    found = re.search(anchor, text)
    flat = " ".join(text.split())
    if found is None:
        return result
    issued = published(flat)
    head = " ".join(text[max(0, found.start() - 200): found.start()].split())
    unit = re.findall(r"(Art\.|§)\s*(\d+[a-z]*)\.?", head)
    clauses = list(re.finditer(r"(?:Ustawa|Rozporządzenie|Zarządzenie|Uchwała)\s+wchodzi\s+w\s+życie", flat))
    if not unit or not clauses:
        return result
    word, number = unit[-1]
    tail = re.split(r"\s(?:Prezydent|Marszałek|Minister|Rektor)\b", flat[clauses[-1].start():])[0]
    if "wyjątkiem" not in tail:
        return result
    mark = re.escape("art." if word == "Art." else "§")
    for part in re.split(r";\s*(?=\d+\)\s)", tail.split("wyjątkiem", 1)[1]):
        own = re.search(rf"{mark}\s*{re.escape(number)}(?![\da-z–-])(.*?)"
                        rf"(?=,?\s+któr|(?:,|\s+oraz|\s+i)\s*{mark}\s*\d|$)", part)
        in_range = number.isdigit() and any(int(low) <= int(number) <= int(high) for low, high in
                                            re.findall(rf"{mark}\s*(\d+)[a-z]*\s*[–-]\s*(\d+)", part))
        if own is None and not in_range:
            continue
        day = _day(part, issued)
        announced = re.search(r"dniem\s+określonym\s+w\s+komunikacie", part)
        scope = own.group(1).strip(" ,") if own else ""
        if (day is None and not announced) or re.search(r"\bust\.|\bzdani", re.sub(r"w\s+zakresie\s+[^,]*", "", scope)):
            result.unclear.append(part.strip())
        elif announced:
            if scope:
                result.unknown.update(_numbers(scope))
            else:
                result.unknown_whole = True
        elif not scope:
            result.whole = day
        else:
            result.later.setdefault(day, set()).update(_numbers(scope))
    return result


_MONTHS = ["stycznia", "lutego", "marca", "kwietnia", "maja", "czerwca", "lipca", "sierpnia", "września",
           "października", "listopada", "grudnia"]
_COUNTS = {"jednego": 1, "dwóch": 2, "trzech": 3, "czterech": 4, "pięciu": 5, "sześciu": 6, "dziewięciu": 9,
           "dwunastu": 12}


def published(text: str) -> date | None:
    """Dzień ogłoszenia z nagłówka Dziennika Ustaw: „DZIENNIK USTAW … Warszawa, dnia 31 stycznia 2023 r. Poz. 212”."""
    found = re.search(r"Warszawa,\s+dnia\s+(\d{1,2})\s+(\w+)\s+(\d{4})", " ".join(text[:800].split()))
    if found is None or found.group(2) not in _MONTHS:
        return None
    return date(int(found.group(3)), _MONTHS.index(found.group(2)) + 1, int(found.group(1)))


def _day(text: str, issued: date | None = None) -> date | None:
    """„… wchodzą w życie z dniem 1 października 2023 r.” (także „z dnia”), a znając dzień ogłoszenia także terminy
    względne: „z dniem następującym po dniu ogłoszenia”, „po upływie 3 miesięcy od dnia ogłoszenia”, „pierwszego dnia
    miesiąca następującego po upływie miesiąca od dnia ogłoszenia”. Termin biegnie od dnia po ogłoszeniu, a akt
    wchodzi w życie następnego dnia po jego upływie."""
    found = re.search(r"z\s+dni(?:em|a)\s+(\d{1,2})\s+(\w+)\s+(\d{4})", text)
    if found is not None and found.group(2) in _MONTHS:
        return date(int(found.group(3)), _MONTHS.index(found.group(2)) + 1, int(found.group(1)))
    if issued is None:
        return None
    if re.search(r"z\s+dniem\s+następującym\s+po\s+dniu\s+ogłoszenia", text):
        return issued + timedelta(days=1)
    if re.search(r"z\s+dniem\s+ogłoszenia", text):
        return issued
    if found := re.search(r"po\s+upływie\s+(\d+)\s+dni\s+od\s+dnia\s+ogłoszenia", text):
        return issued + timedelta(days=int(found.group(1)) + 1)
    found = re.search(r"(pierwszego\s+dnia\s+miesiąca\s+następującego\s+)?po\s+upływie\s+(?:(\w+)\s+)?miesi\w*\s+"
                      r"od\s+dnia\s+ogłoszenia", text)
    if found is None:
        return None
    count = found.group(2) or "1"
    end = _add_months(issued, int(count) if count.isdigit() else _COUNTS.get(count, 0))
    if end == issued:
        return None
    if found.group(1):
        return date(end.year + end.month // 12, end.month % 12 + 1, 1)
    return end + timedelta(days=1)


def _add_months(day: date, months: int) -> date:
    month = day.month - 1 + months
    year, month = day.year + month // 12, month % 12 + 1
    last = (date(year + month // 12, month % 12 + 1, 1) - timedelta(days=1)).day
    return date(year, month, min(day.day, last))


def _numbers(scope: str) -> set[str]:
    """„pkt 12–15, 17 i 18” → {12, 13, 14, 15, 17, 18}; „pkt 9 lit. a, pkt 45 lit. a i lit. b” → {9/a, 45/a, 45/b}.
    Część litery („lit. b w zakresie dodawanego ust. 9b”) liczymy jak całą literę."""
    numbers: set[str] = set()
    scope = re.sub(r"\s+w\s+zakresie\s+[^,]*", "", scope).replace("pkt", " ")
    letters = r"(?:\s*(?:,|\bi\b|\boraz\b)?\s*lit\.\s*[a-z]\b(?:\s*(?:,|\bi\b|\boraz\b)\s*(?:lit\.\s*)?[a-z]\b)*)"
    for found in re.finditer(rf"(\d+[a-z]*)(?:\s*[–-]\s*(\d+[a-z]*))?({letters})?", scope):
        first, last, marked = found.groups()
        if marked:
            numbers.update(f"{first}/{letter}" for letter in
                           re.findall(r"(?:lit\.\s*|(?:,|\bi\b|\boraz\b)\s*(?:lit\.\s*)?)([a-z])\b", marked))
        elif last and first.isdigit() and last.isdigit():
            numbers.update(str(value) for value in range(int(first), int(last) + 1))
        else:
            numbers.update(item for item in (first, last) if item)
    return numbers


def _mask_quotes(text: str) -> tuple[str, list[str]]:
    """Zastępuje treść w cudzysłowach znacznikami Q0, Q1, …: wyliczenie zmian czytamy bez cytowanych brzmień.

    W wielu aktach brakuje cudzysłowu zamykającego; cytat kończy się wtedy przed linią, która zaczyna następny punkt
    wyliczenia zmian („3) w § 30 …”) albo kolejny paragraf aktu („§ 2”)."""
    out, quotes, current = [], [], []
    opened: list[str] = []  # otwarte cudzysłowy; w „…” prosty cudzysłów to treść („SZPiT "Połoniny"”)
    expected = 1  # numer następnego punktu wyliczenia zmian

    def close() -> None:
        out.append(f" Q{len(quotes)} ")
        quotes.append("".join(current).strip())

    for line in text.splitlines(keepends=True):
        if opened and (_starts_item(line, expected) or re.match(r"\s*§\s*2\s*$", line)):
            close()
            out.append("\n")  # linia zamykająca („§ 2”, „3) …”) zostaje na początku linii
            opened = []
        start = len(out)
        for char in line:
            closes = opened and (char == '"' if opened[-1] == '"' else char in "”“")
            if closes:
                opened.pop()
                if opened:
                    current.append(char)
                else:
                    close()
            elif char == "„" or (char == '"' and not opened):
                if opened:
                    current.append(char)
                else:
                    current = []
                opened.append(char)
            else:
                (current if opened else out).append(char)
        for number in re.findall(r"(?:^|\s)(\d+)\)\s", "".join(out[start:])):
            if int(number) == expected:
                expected += 1
    if opened:
        close()
    return "".join(out), quotes


def _starts_item(line: str, number: int) -> bool:
    """Linia zaczyna kolejny punkt wyliczenia zmian albo podpunkt „c) uchyla się ust. 8”."""
    return bool(re.match(rf"\s*{number}\)\s+(?:w\s+§|w\s+załącznik|w\s+ust|po\s+§|§\s*\d|uchyla\s+się|skreśla\s+się|"
                         rf"dodaje\s+się|zmianie\s+ulega|tytuł|spis\s+treści|załącznik|ust\.\s*\d+[a-z]*\s+otrzymuj|"
                         rf"po\s+ust)", line)
                or re.match(r"\s*[b-z]\)\s+(?:w\s+ust|w\s+pkt|ust\.|pkt|po\s+ust|po\s+pkt|uchyla\s+się|skreśla\s+się|"
                            r"dodaje\s+się)", line))


def _split(text: str, numbered: bool) -> list[str]:
    """Punkty wyliczenia: „1) … 2) …” (tylko kolejne numery, żeby nie ciąć wyliczeń zagnieżdżonych) albo „a) … b) …"."""
    items, expected, last = [], "1" if numbered else "a", None
    for match in _ITEM.finditer(text):
        label = match.group(1)
        if label != expected:
            continue
        if last is not None:
            items.append(text[last: match.start()])
        last = match.end()
        expected = str(int(label) + 1) if label.isdigit() else chr(ord(label) + 1)
    if last is not None:
        items.append(text[last:])
    return items


def _apply_item(result: Result, item: str, quotes: list[str], document: str, attachments: dict[str, list[Chunk]],
                only: set[str] | None = None, without: frozenset[str] = frozenset()) -> None:
    """`item`: punkt wyliczenia z podziałem na linie (potrzebnym, gdy nowe brzmienie nie jest w cudzysłowie).
    `only`/`without`: tylko te litery punktu albo bez tych (wchodzące w życie w innym dniu)."""
    item = item.strip(" \n;.,")
    prefix = ""
    address = _address(item)
    if (found := _ATTACHMENT.search(address)) and not _FROM_ATTACHMENT.search(item) and _PAR.search(address):
        prefix = f"zal{found.group(1)}/"  # „w załączniku nr 3 do Regulaminu … w § 4 ust. 2 …”
    subs, head, lettered = _nested(item)
    if (only is not None or without) and not lettered:
        result.problems.append(f"{' '.join(item.split())[:160]} — litery z przepisu o wejściu w życie, a punkt "
                               f"nie ma liter")
        result.scopes.append(_scope(item, prefix, result.top))
        return
    for index, sub in enumerate(subs):
        letter = chr(ord("a") + index)
        if (only is None or letter in only) and letter not in without:
            _apply_item(result, f"{head} {sub}", quotes, document, attachments)
    if subs:
        return
    if len(targets := _targets(item)) > 1:
        for target in targets:
            _apply_item(result, target, quotes, document, attachments)
        return
    try:
        _apply_statement(result, item, quotes, document, attachments, prefix)
    except _Unsupported as exc:
        result.problems.append(f"{' '.join(item.split())[:160]} — {exc}")
        result.scopes.append(_scope(item, prefix, result.top))


def _scope(item: str, prefix: str, top: Top) -> str | None:
    """Przepis, którego dotyczy zmiana: paragraf albo artykuł („§29”, „zal3/§1”, „art77”) albo cały załącznik."""
    address = _address(item)
    if paragraph := top.address.search(address) or top.address.search(item):
        return f"{prefix}{top.key}{paragraph.group(1)}"
    if nested := _NESTED_ATTACHMENT.search(item):
        return f"zal{nested.group(1)}/"
    if attachment := _ATTACHMENT.search(address) or _ATTACHMENT.search(item):
        return f"zal{attachment.group(1)}/"
    return None


def _address(item: str) -> str:
    """Część punktu przed nowym brzmieniem: adres zmiany. Brzmienie bez cudzysłowu bywa pełne odesłań
    („… według wzoru określonego w załączniku nr 10”), które nie mówią, co się zmienia."""
    colon = _NEW_TEXT.search(item)
    return item[: colon.start()] if colon else item


def _nested(item: str) -> tuple[list[str], str, bool]:
    """Podpunkty „w § 33 a) ust. 3 …, b) ust. 6 …”, „w § 55: 1) …; 2) …” (numeracja od nowa) albo „w art. 421
    w ust. 2: – uchyla się pkt 3, – w pkt 4 …”, ich wspólny początek i czy są literami; pusta lista, gdy punkt jest
    pojedynczą zmianą."""
    for pattern, numbered in ((r"(?:^|\s)a\)\s", False), (r":\s*1\)\s", True)):
        found = re.search(pattern, item)
        if found is None or _verb(item[: found.start()]):
            continue
        return _split(item[found.start():].lstrip(" :"), numbered), item[: found.start()].rstrip(" :"), not numbered
    found = re.search(r":\s*[–—-]\s+", item)
    if found is not None and not _verb(item[: found.start()]):
        return re.split(r"[,;]\s*[–—-]\s+", item[found.end():]), item[: found.start()], False
    return [], item, False


def _targets(item: str) -> list[str]:
    """Zmiana wyrazów wskazana w kilku przepisach naraz („w art. 282 w pkt 3 i w art. 283 w ust. 5 po wyrazach „A”
    dodaje się …”) jako osobne zmiany, po jednej na przepis."""
    words = re.search(r"(?:\bpo\s+)?\bwyraz\w*\s+Q\d+|\bskreśla\s+się\s+wyraz", item)
    if words is None:
        return [item]
    parts = _MANY.split(re.sub(r"^\s*użyte\s+", "", item[: words.start()]))
    # Wspólny początek („w załączniku nr 3 do Regulaminu … w § 1 …, w § 2 …”) dotyczy każdego z przepisów.
    first = re.search(r"\bw\s+(?:art\.|§)\s*\d", parts[0])
    common = parts[0][: first.start()] if first else ""
    targets = []
    for index, part in enumerate(parts):
        part = ("" if index == 0 else common) + part.strip(" ,")
        pieces = _MANY_UST.split(part)
        top = re.match(r".*?(?:art\.|§)\s*\d+[a-z]*", pieces[0])
        targets += [piece if number == 0 or top is None else f"{top.group(0)} {piece}"
                    for number, piece in enumerate(pieces)]
    return [f"{target.strip(' ,')} {item[words.start():]}" for target in targets] if len(targets) > 1 else [item]


def _verb(text: str) -> bool:
    return bool(_REPLACE.search(text) or _ADD.search(text) or _REPEAL.search(text) or _WORDS.search(text)
                or _WORDS_AFTER.search(text) or _PERIOD_TO_SEMICOLON.search(text))


class _Unsupported(Exception):
    pass


def _apply_statement(result: Result, item: str, quotes: list[str], document: str,
                     attachments: dict[str, list[Chunk]], prefix: str) -> None:
    state, top = result.state, result.top
    verb = _REPLACE.search(item)
    if _NO_OP.search(item) or (verb and re.search(r"\btytuł", item[: verb.start()])):
        result.applied += 1  # spis treści i tytuły („tytuł § 30 otrzymuje brzmienie „Nagrody””) nie są przepisami
        return
    if "tiret" in item:
        raise _Unsupported("zmiana tiret")
    inflected = bool(_INFLECTED.search(item))
    if inflected and not _WORDS.search(item):
        raise _Unsupported("zmiana wyrazów w odmienionych formach („w różnym przypadku”)")
    # Część przepisu: zdanie albo część wspólna. Bez tego nowe brzmienie zdania zastąpiłoby cały ustęp lub punkt.
    part = _part(_address(item))
    if part is None and re.search(r"\bzda(?:nie|niu|nia)\b|\bzdań\b", _address(item)):
        raise _Unsupported("zmiana zdań, których numerów nie rozpoznano")
    if _NESTED_ATTACHMENT.search(item):
        # „załącznik nr 3 do umowy …, stanowiącej załącznik nr 4 do Regulaminu” — nie załącznik nr 3 Regulaminu.
        raise _Unsupported("zmiana załącznika do umowy albo innego załącznika")
    if (source := _FROM_ATTACHMENT.search(item)) and (target := _ATTACHMENT.search(item)):
        # Jedyny załącznik aktu bywa w PDF bez numeru (segment „zal”); część załączników to osobne pliki na BIP.
        new = attachments.get(f"zal{source.group(1)}") if source.group(1) else None
        if new is None and (source.group(1) or "1") == "1":
            unnumbered = attachments.get("zal", [])
            # W segmencie bez numeru bywa sam rozdzielnik („Otrzymują: wszystkie jednostki…”), a treść załącznika
            # jest w osobnym pliku na BIP.
            new = unnumbered if sum(len(chunk.text) for chunk in unnumbered) >= 300 else None
        if not new:
            raise _Unsupported(f"brak załącznika {source.group(1) or ''} w pliku aktu".replace("  ", " "))
        _drop(state, f"zal{target.group(1)}/")
        for chunk in new:
            unit = f"zal{target.group(1)}/" + chunk.id.split("/", 1)[1] if "/" in chunk.id else f"zal{target.group(1)}"
            state.chunks[unit] = replace(chunk, id=unit, segment=f"zal{target.group(1)}")
            state.documents[unit] = document
        result.applied += 1
        return
    if _REPEAL.search(item) and "załącznik" in item.lower() and not top.address.search(item):
        for number in _attachment_numbers(item):
            _drop(state, f"zal{number}/")
        result.applied += 1
        return
    if chapter := re.search(r"dodaje\s+się\s+(?:rozdział|oddział)\s+\w+", item):
        _add_chapter(state, _content(item, quotes, chapter.start()), document, top)
        result.applied += 1
        return
    paragraph = top.address.search(_address(item)) or top.address.search(item)
    if paragraph is None:
        raise _Unsupported("nie wskazano paragrafu ani artykułu")
    key = prefix + top.key + paragraph.group(1)
    target = _target(_address(item))
    if (words := _WORDS.search(item)):
        old, new = quotes[int(words.group(1)[1:])], quotes[int(words.group(2)[1:])]
        _edit_paragraph(state, key, document,
                        lambda blocks: _substitute(blocks, target, old, new, part, inflected), top)
    elif (words := _WORDS_AFTER.search(item)):  # „po wyrazach „A” dodaje się (przecinek i) wyrazy „B””
        old, new = quotes[int(words.group(1)[1:])], quotes[int(words.group(3)[1:])]
        joined = old + (", " if words.group(2) else "" if re.match(r"[,.;:)]", new) else " ") + new
        _edit_paragraph(state, key, document, lambda blocks: _substitute(blocks, target, old, joined, part), top)
    elif (words := _WORDS_DELETED.search(item)):  # „skreśla się wyrazy „A””
        old = quotes[int(words.group(1)[1:])]
        _edit_paragraph(state, key, document, lambda blocks: _substitute(blocks, target, old, "", part), top)
    elif part is not None:
        _apply_to_part(result, item, quotes, document, key, target, part)
        return
    elif _PERIOD_TO_SEMICOLON.search(item) and not _ADD.search(item):
        _edit_paragraph(state, key, document, lambda blocks: _period(blocks, _target(item)), top)
    elif (added := _ADD.search(item)):
        content = _content(item, quotes, added.start())
        if added.group(1).startswith(("§", "art")):
            _insert_paragraph(state, prefix + top.key + added.group(2), content, document, key, top)
        else:
            kind = "ust" if added.group(1).startswith("ust") else "lit" if added.group(1).startswith("lit") else "pkt"
            after = _AFTER.search(item[: added.start()])
            period = bool(_PERIOD_TO_SEMICOLON.search(item))
            _edit_paragraph(state, key, document, lambda blocks: _add(blocks, kind, added.group(2), content,
                                                                      _target(item[: added.start()]), after, period),
                            top)
    elif _REPLACE.search(item):
        content = _content(item, quotes, _REPLACE.search(item).start())
        target = _target(item[: _REPLACE.search(item).start()])
        if not any(target.values()):
            _replace_paragraph(state, key, content, document, top)
        else:
            _edit_paragraph(state, key, document, lambda blocks: _replace_units(blocks, target, content), top)
    elif _REPEAL.search(item):
        after_verb = item[_REPEAL.search(item).end():]
        whole = top.address.search(after_verb)
        paragraphs = _range(whole) if whole and not _UST.search(after_verb) and not _PKT.search(after_verb) else []
        if paragraphs:
            for number in paragraphs:
                _replace_paragraph(state, prefix + top.key + number, top.header.format(number) + " (uchylony)",
                                   document, top)
        else:
            target = _target(item)
            if not any(target.values()):
                _replace_paragraph(state, key, top.header.format(paragraph.group(1)) + " (uchylony)", document, top)
            else:
                _edit_paragraph(state, key, document, lambda blocks: _repeal(blocks, target), top)
    else:
        raise _Unsupported("nieznany rodzaj zmiany")
    result.applied += 1


Part = tuple[str, int]  # („zdanie”, numer) albo („wspolna”, 0)


def _part(address: str) -> Part | None:
    """Część przepisu wskazana w adresie zmiany; None też dla kilku zdań naraz („zdania drugie i trzecie”)."""
    if sentence := _SENTENCE.search(address):
        if re.match(r"\w*\s+(?:i|oraz|[-–])\s+\w", address[sentence.end(1):]):
            return None
        return "zdanie", _ORDINALS[sentence.group(1)]
    return ("wspolna", 0) if _COMMON.search(address) else None


def _apply_to_part(result: Result, item: str, quotes: list[str], document: str, key: str,
                   target: dict[str, list[str]], part: Part) -> None:
    """Nowe brzmienie, dodanie albo uchylenie zdania („w ust. 1 zdanie drugie otrzymuje brzmienie: …”, „dodaje się
    zdanie drugie w brzmieniu: …”) i nowe brzmienie części wspólnej."""
    kind, number = part

    def edit(blocks: Blocks) -> Blocks:
        def change(text: str) -> str:
            if kind == "wspolna":
                if not _REPLACE.search(item):
                    raise _Unsupported("nieznana zmiana części wspólnej")
                lines = text.split("\n")
                index = max((i for i, line in enumerate(lines) if re.match(r"[–—-]\s", line)), default=None)
                if index is None:
                    raise _Unsupported("brak części wspólnej")
                content = " ".join(_content(item, quotes, _REPLACE.search(item).start()).split())
                return "\n".join(lines[:index] + [content if re.match(r"[–—-]\s", content) else f"– {content}"])
            if "\n" in text:
                raise _Unsupported("zmiana zdania w przepisie z wyliczeniem")
            spans = _sentence_spans(text)
            if _ADD_SENTENCE.search(item):
                if len(spans) != number - 1:
                    raise _Unsupported(f"przepis ma {len(spans)} zdań, a dodawane jest zdanie {number}")
                content = _finished(" ".join(_content(item, quotes, _ADD_SENTENCE.search(item).start()).split()))
                end = spans[-1][1]
                return text[:end] + " " + content + text[end:]
            if len(spans) < number:
                raise _Unsupported(f"brak zdania {number}")
            start, end = spans[number - 1]
            if _REPLACE.search(item):
                content = _finished(" ".join(_content(item, quotes, _REPLACE.search(item).start()).split()))
                return text[:start] + content + text[end:]
            if _REPEAL.search(item):
                return (text[:start] + text[end:].lstrip(" ")).rstrip()
            raise _Unsupported("nieznana zmiana zdania")

        index = _find_block(blocks, target["ust"][0]) if target["ust"] else 0
        if not target["ust"] and len(blocks) > 1:
            raise _Unsupported("zmiana zdania bez wskazania ustępu")
        label, text = blocks[index]
        lines = text.split("\n")
        if target["pkt"]:
            low, high = _point_span(lines, target["pkt"][0])
            lines[low:high] = change("\n".join(lines[low:high])).split("\n")
            return blocks[:index] + [(label, "\n".join(lines))] + blocks[index + 1:]
        return blocks[:index] + [(label, change(text))] + blocks[index + 1:]

    _edit_paragraph(result.state, key, document, edit, result.top)
    result.applied += 1


def _sentence_spans(text: str) -> list[tuple[int, int]]:
    """Zdania przepisu jako [początek, koniec) — bez numeru ustępu („2. ”) albo punktu („3) ”) na początku. Zdanie
    kończy kropka, po której zaczyna się wielka litera, chyba że kropka zamyka skrót („art. 5”, „Dz. U.”)."""
    start = re.match(r"\s*(?:\d+[a-z]*[.)]\s+)?", text).end()
    spans = []
    for match in re.finditer(r"\.(?=\s+[A-ZĄĆĘŁŃÓŚŹŻ„])", text):
        if match.start() < start:
            continue
        word = re.search(r"(\w+)$", text[start: match.start()])
        if word and word.group(1) in _NOT_END:
            continue
        spans.append((start, match.end()))
        start = match.end() + len(text[match.end():]) - len(text[match.end():].lstrip())
    if text[start:].strip():
        spans.append((start, len(text.rstrip())))
    return spans


def _attachment_numbers(item: str) -> list[str]:
    tail = item[re.search(r"nr", item).end():] if re.search(r"nr", item) else ""
    return re.findall(r"\d+[a-z]*", tail.split("do Regulaminu")[0] if "do Regulaminu" in tail else tail)


def _content(item: str, quotes: list[str], position: int) -> str:
    """Nowe brzmienie po „(w) brzmieniu:”: cytat, a gdy go nie ma — reszta punktu. Cudzysłów zaraz po czasowniku
    bywa tytułem („dodaje się § 45a „Przepisy epizodyczne” w brzmieniu: …”)."""
    colon = _NEW_TEXT.search(item, position)
    if colon is None:
        found = _QUOTE.search(item, position)
        if found is None:
            raise _Unsupported("nie znaleziono nowego brzmienia")
        return _units_unquoted(quotes[int(found.group(1))])
    rest = item[colon.end():]
    if quoted := re.match(r"\s*Q(\d+)", rest):
        return _units_unquoted(quotes[int(quoted.group(1))])
    text = _QUOTE.sub(lambda match: f"„{quotes[int(match.group(1))]}”", rest).strip(" \n;.")
    if not text:
        raise _Unsupported("puste nowe brzmienie")
    return text


def _units_unquoted(text: str) -> str:
    """Ustępy (punkty) cytowane każdy osobno, gdy pierwszemu brakuje cudzysłowu zamykającego: „1. …\\n„2. ….”; —
    cudzysłów przed numerem i jego zamknięcie na końcu nie należą do brzmienia."""
    return re.sub(r"(?m)^„((?:§\s*)?\d+[a-z]*[.)]\s[^„”]*?)”[;,.]?[ \t]*(?=\n|\Z)", r"\1", text)


def _range(match: re.Match[str] | None) -> list[str]:
    """„2–4” → [2, 3, 4]; „2 i 3” → [2, 3]; „5a” → [5a]."""
    if match is None:
        return []
    first, last, rest = match.groups()
    numbers = [first]
    if last and first.isdigit() and last.isdigit():
        numbers = [str(n) for n in range(int(first), int(last) + 1)]
    elif last:
        numbers = [first, last]
    return numbers + re.findall(r"\d+[a-z]*", rest or "")


def _target(text: str) -> dict[str, list[str]]:
    """Ustępy, punkty i litery wskazane w zmianie (bez paragrafu); „intro” — wprowadzenie do wyliczenia."""
    letters = _LIT.search(text)
    return {"ust": _range(_UST.search(text)), "pkt": _range(_PKT.search(text)),
            "lit": [letter for letter in letters.groups() if letter] if letters else [],
            "intro": ["tak"] if _INTRODUCTION.search(text) else []}


# --- paragraf jako bloki: wstęp i ustępy (w każdym bloku punkty w osobnych liniach) ---

Blocks = list[tuple[str, str]]  # (numer ustępu albo „” dla wstępu, tekst)


def _paragraph_units(state: State, key: str) -> list[str]:
    """Przepisy paragrafu (artykułu) w obecnym brzmieniu; przyszłe brzmienia z tekstu jednolitego („art345/ust4@po_
    zmianie”, z datą w przypisie) zostają nietknięte."""
    return [unit for unit in state.chunks if (unit == key or unit.startswith(key + "/")) and "@" not in unit]


def _blocks(state: State, key: str) -> Blocks:
    units = _paragraph_units(state, key)
    if not units:
        raise _Unsupported(f"w bieżącym brzmieniu nie ma {key}")
    return [(unit.rsplit("/ust", 1)[1] if "/ust" in unit else "", state.chunks[unit].text) for unit in units]


def _edit_paragraph(state: State, key: str, document: str, edit, top: Top) -> None:
    blocks = edit(_blocks(state, key))
    _store(state, key, "\n".join(text for _, text in blocks), document, top)


def _split_key(key: str, top: Top) -> tuple[str, str]:
    """„zal3/§12” → („zal3/”, „12”); „art77a” → („”, „77a”)."""
    found = re.fullmatch(rf"(.*/)?{re.escape(top.key)}(\d+[a-z]*)", key)
    if found is None:
        raise _Unsupported(f"nieoczekiwany przepis {key}")
    return found.group(1) or "", found.group(2)


def _body(content: str, number: str, top: Top) -> str:
    """Nowe brzmienie bez nagłówka („§ 15”, „Art. 77.”) i poprzedzających go tytułów. Nagłówek bywa w akcie bez
    znaku paragrafu („po § 33 dodaje się § 33a w brzmieniu: „33a / 1. …”, zarządzenie 50/2019)."""
    heading = top.heading.format(re.escape(number))
    body, found = re.subn(rf"^\s*(?:[^\n]*\n)*?{heading}", "", content, count=1)
    if not found:
        body = re.sub(rf"^\s*{re.escape(number)}\.?[ \t]*\n", "", body, count=1)
    return body.strip()


def _replace_paragraph(state: State, key: str, content: str, document: str, top: Top) -> None:
    body = _body(content, _split_key(key, top)[1], top)
    if not _paragraph_units(state, key) and not body:
        raise _Unsupported(f"brak {key}")
    _store(state, key, _finished(body or content), document, top)


def _insert_paragraph(state: State, key: str, content: str, document: str, after: str, top: Top) -> None:
    body = _body(content, _split_key(key, top)[1], top)
    _store(state, key, body or content, document, top, after=after)


def _add_chapter(state: State, content: str, document: str, top: Top) -> None:
    """Nowy rozdział z artykułami („w dziale V po rozdziale 3 dodaje się rozdział 3a w brzmieniu: „Rozdział 3a …
    Art. 226a. …””): artykuły trafiają za artykuł o poprzedzającym numerze, w dziale tego artykułu."""
    lines = [Line(line.strip(), 1) for line in content.splitlines() if line.strip()]
    fresh = [chunk for chunk in chunks(parse(lines)) if re.match(rf"{re.escape(top.key)}\d", chunk.id)]
    if not fresh:
        raise _Unsupported("nie udało się odczytać nowego rozdziału")

    def number(unit: str) -> tuple[int, str] | None:
        found = re.fullmatch(rf"{re.escape(top.key)}(\d+[a-z]*)", unit.split("/")[0].split("@")[0])
        return _order(found.group(1)) if found else None

    first = number(fresh[0].id)
    items = list(state.chunks.items())
    before = [i for i, (unit, _) in enumerate(items) if (own := number(unit)) is not None and own < first]
    position = before[-1] + 1 if before else len(items)
    template = items[position - 1][1] if before else None
    base = template.path if template else []
    if base and re.match(r"(?:Rozdział|Oddział)\b", base[-1]):
        base = base[:-1]  # nowy rozdział zastępuje rozdział sąsiada w ścieżce nagłówków
    added = [(chunk.id, replace(chunk, path=base + chunk.path, page=template.page if template else 1)) for chunk in fresh]
    for unit, _ in added:
        state.documents[unit] = document
    state.chunks = dict(items[:position] + added + [item for item in items[position:] if item[0] not in dict(added)])


def _store(state: State, key: str, body: str, document: str, top: Top, after: str | None = None) -> None:
    """Parsuje paragraf (artykuł) na nowo i zapisuje jego przepisy w miejscu starych (albo po `after`)."""
    prefix, number = _split_key(key, top)
    lines = [Line(top.header.format(number), 1)]
    lines += [Line(line.strip(), 1) for line in body.splitlines() if line.strip()]
    own = f"{top.key}{number}"
    fresh = [chunk for chunk in chunks(parse(lines)) if chunk.id == own or chunk.id.startswith(own + "/")]
    if not fresh:
        raise _Unsupported(f"nie udało się odczytać nowego brzmienia {key}")
    old_units = _paragraph_units(state, key)
    template = state.chunks[old_units[0]] if old_units else (state.chunks.get(after) if after else None)
    path, page = (template.path, template.page) if template else ([], 1)
    old = {unit: state.chunks[unit] for unit in old_units}
    items = list(state.chunks.items())
    if old_units:
        position = next(i for i, (unit, _) in enumerate(items) if unit == old_units[0])
    elif after is not None and _paragraph_units(state, after):
        position = max(i for i, (unit, _) in enumerate(items) if unit == after or unit.startswith(after + "/")) + 1
    else:
        position = len(items)
    kept = [(unit, chunk) for unit, chunk in items if unit not in old]
    new_items = []
    for chunk in fresh:
        unit = prefix + chunk.id
        label = (prefix.rstrip("/") + " " if prefix else "") + chunk.unit
        new_items.append((unit, replace(chunk, id=unit, unit=label, segment=prefix.rstrip("/"), path=path,
                                        page=old[unit].page if unit in old else page)))
        if unit not in old or old[unit].text != chunk.text:
            state.documents[unit] = document
    for unit in old.keys() - {unit for unit, _ in new_items}:
        state.documents.pop(unit, None)
    state.chunks = dict(kept[:position] + new_items + kept[position:])


def _finished(text: str, ending: str = ".") -> str:
    """Kropka kończąca nowe brzmienie stoi w aktach PRz za cudzysłowem („… członkiem”.); dopisujemy ją."""
    # Punkt wyliczenia kończący się spójnikiem („… ust. 1 oraz”, „… 4 lata, albo”) nie ma znaku na końcu.
    finished = re.search(r"(?:[.;:,!?)]|\b(?:oraz|albo|lub|i|bądź|a\s+także))$", text.rstrip())
    return text if finished or not text.strip() else text.rstrip() + ending


def _order(number: str) -> tuple[int, str]:
    found = re.match(r"(\d+)([a-z]*)", number)
    return (int(found.group(1)), found.group(2)) if found else (0, number)


def _lines(text: str) -> list[str]:
    return text.split("\n")


def _find_block(blocks: Blocks, ust: str) -> int:
    for index, (number, _) in enumerate(blocks):
        if number == ust:
            return index
    raise _Unsupported(f"brak ust. {ust}")


def _replace_units(blocks: Blocks, target: dict[str, list[str]], content: str) -> Blocks:
    if target["intro"]:
        return _edit_points(blocks, target["ust"][:1], lambda lines: _replace_intro(lines, target["pkt"][:1], content))
    if target["lit"]:
        if not target["pkt"]:
            raise _Unsupported("litera bez wskazania punktu")
        return _edit_points(blocks, target["ust"][:1],
                            lambda lines: _replace_letters(lines, target["pkt"][0], target["lit"], content))
    if target["pkt"]:
        return _edit_points(blocks, target["ust"][:1], lambda lines: _replace_points(lines, target["pkt"], content))
    positions = [_find_block(blocks, ust) for ust in target["ust"]]
    first, last = min(positions), max(positions)
    text = _finished(content.strip())
    if not re.match(rf"{re.escape(target['ust'][0])}\.", text):
        text = f"{target['ust'][0]}. {text}"
    return blocks[:first] + [(target["ust"][0], text)] + blocks[last + 1:]


def _add(blocks: Blocks, kind: str, number: str, content: str, target: dict[str, list[str]],
         after: re.Match[str] | None, period: bool) -> Blocks:
    text = content.strip()
    if kind == "ust":
        text = _finished(text)
        if not re.match(rf"{re.escape(number)}\.", text):
            text = f"{number}. {text}"
        if after:
            index = _find_block(blocks, after.group(2))
        else:  # bez „po ust. …”: według numeracji (8a po 8, a nie na końcu paragrafu)
            index = max((i for i, (ust, _) in enumerate(blocks) if ust and _order(ust) < _order(number)), default=0)
        return blocks[: index + 1] + [(number, text)] + blocks[index + 1:]
    if not re.match(rf"{re.escape(number)}\)", text):
        text = f"{number}) {text}"

    def insert(lines: list[str]) -> list[str]:
        anchor = after.group(2) if after else None
        if kind == "lit":  # litera w punkcie: po wskazanej literze albo na końcu punktu
            if not target["pkt"]:
                raise _Unsupported("litera bez wskazania punktu")
            point_end = _point_span(lines, target["pkt"][0])[1]
            index = _letter_span(lines, target["pkt"][0], anchor)[1] if anchor else point_end
            new = _finished(text, "." if index == len(lines) else ";")
            return lines[:index] + new.splitlines() + lines[index:]
        index = _point_end(lines, anchor) if anchor else len(lines)
        if period and index > 0:
            lines[index - 1] = re.sub(r"\.\s*$", ";", lines[index - 1])
        new = _finished(text, "." if index == len(lines) else ";")
        return lines[:index] + new.splitlines() + lines[index:]

    return _edit_points(blocks, target["ust"][:1], insert)


def _repeal(blocks: Blocks, target: dict[str, list[str]]) -> Blocks:
    if target["lit"] and target["pkt"]:
        def repeal_letters(lines: list[str]) -> list[str]:
            for letter in target["lit"]:
                start, end = _letter_span(lines, target["pkt"][0], letter)
                lines = lines[:start] + [f"{letter}) (uchylona);"] + lines[end:]
            return lines
        return _edit_points(blocks, target["ust"][:1], repeal_letters)
    if target["pkt"]:
        def repeal_points(lines: list[str]) -> list[str]:
            for point in target["pkt"]:
                start, end = _point_span(lines, point)
                lines = lines[:start] + [f"{point}) (uchylony);"] + lines[end:]
            return lines
        return _edit_points(blocks, target["ust"][:1], repeal_points)
    for ust in target["ust"]:
        index = _find_block(blocks, ust)
        blocks = blocks[:index] + [(ust, f"{ust}. (uchylony)")] + blocks[index + 1:]
    return blocks


def _substitute(blocks: Blocks, target: dict[str, list[str]], old: str, new: str, part: Part | None = None,
                inflected: bool = False) -> Blocks:
    """Zmiana wyrazów we wskazanym ustępie (punkcie, literze, zdaniu, wprowadzeniu do wyliczenia, części wspólnej);
    podział na linie (punkty) zostaje, odstępy w starych wyrazach mogą być dowolne (także przełamanie linii).
    `inflected`: wyrazy zmienia się także w odmienionych formach („w różnym przypadku”)."""
    indexes = [_find_block(blocks, ust) for ust in target["ust"]] or list(range(len(blocks)))
    # Najpierw dosłownie, potem z uaktualnionymi odesłaniami do Dziennika Ustaw, potem w odmienionych formach.
    for pattern, replacement in [_words_pattern(old, new, loose) for loose in (False, True)] + (
            [_inflected_pattern(old, new)] if inflected else []):
        changed = False
        for index in indexes:
            number, text = blocks[index]
            lines = text.split("\n")
            if target["pkt"] and target["lit"]:
                spans = [_letter_span(lines, target["pkt"][0], target["lit"][0])]
            elif target["pkt"]:  # „w pkt 2 i 4”: w każdym ze wskazanych punktów
                spans = [_point_span(lines, point) for point in target["pkt"]]
            else:
                spans = [(0, len(lines))]
            for start, end in sorted(spans, reverse=True):  # od końca: zmiana liczby linii nie przesuwa wcześniejszych
                scope = "\n".join(lines[start:end])
                low, high = _part_span(scope, part, bool(target["intro"]))
                edited, count = pattern.subn(replacement if callable(replacement) else lambda match: replacement,
                                             scope[low:high])
                if count:
                    if not replacement:
                        edited = re.sub(r"[ \t]{2,}", " ", re.sub(r"[ \t]+([,.;:)])", r"\1", edited))
                    scope = scope[:low] + edited + scope[high:]
                    lines = lines[:start] + scope.split("\n") + lines[end:]
                    changed = True
            blocks[index] = (number, "\n".join(lines))
        if changed:
            return blocks
    raise _Unsupported(f"nie znaleziono wyrazów „{old[:40]}”")


def _words_pattern(old: str, new: str, loose: bool) -> tuple[re.Pattern[str], str]:
    """Wzorzec starych wyrazów i ich zastępstwo. `loose`: odesłanie „(Dz. U. …)” pasuje do każdego innego, a znak
    interpunkcyjny na końcu cytatu jest nieobowiązkowy (w tekście jednolitym bywa tam średnik zamiast przecinka)."""
    def words(text: str) -> str:
        return r"\s+".join(re.escape(word) for word in text.split())

    if not loose:
        return re.compile(words(old)), new
    ending = re.search(r"[,;.]$", old.rstrip())
    if ending and new.rstrip().endswith(ending.group(0)):
        new = new.rstrip()[:-1]
    old = old.rstrip()[:-1] if ending else old
    pieces = [words(piece) for piece in re.split(_JOURNAL, old)]
    pattern = pieces[0]
    for previous, piece in zip(pieces, pieces[1:]):
        pattern += (r"\s*" if previous else "") + _JOURNAL + (r"\s*" if piece else "") + piece
    return re.compile(pattern), new


def _inflected_pattern(old: str, new: str) -> tuple[re.Pattern[str], str | Callable[[re.Match[str]], str]]:
    """Stare wyrazy w dowolnej formie („instytut badawczy lub instytut międzynarodowy” znajduje też „instytucie
    badawczym lub instytucie międzynarodowym”) i nowe w tej samej formie: wyrazy obecne w starych bierzemy z tekstu,
    a dopisane muszą być nieodmienne (skróty, spójniki, przecinki), np. „…, instytucie międzynarodowym lub CMKP”."""
    tokens = re.findall(r"\w+|[^\w\s]", old)
    added = [token for token in re.findall(r"\w+|[^\w\s]", new) if token not in tokens]
    if any(token.isalpha() and token.lower() not in _FUNCTION_WORDS and not token.isupper() for token in added):
        raise _Unsupported("zmiana wyrazów w odmienionych formach („w różnym przypadku”)")

    def stem(token: str) -> str:
        if not token.isalpha() or token.lower() in _FUNCTION_WORDS or token.isupper() or len(token) <= 3:
            return re.escape(token)
        base = re.sub(r"[aeiouyąęó]+$", "", token)  # „badawczy” → „badawcz”; ostatnia spółgłoska też się zmienia
        return re.escape(base[:-1] if len(base) > 5 else base) + r"\w*"  # („instytut” → „instytucie”)

    regex = ""
    for previous, token in zip([""] + tokens, tokens):
        if previous:
            regex += r"\s+" if previous.isalnum() and token.isalnum() else r"\s*"
        regex += f"({stem(token)})" if token.isalnum() else re.escape(token)
    words = [token for token in tokens if token.isalnum()]

    def replacement(match: re.Match[str]) -> str:
        found, used, out, previous = list(match.groups()), set(), "", ""
        for token in re.findall(r"\w+|[^\w\s]", new):
            index = next((i for i, word in enumerate(words) if word == token and i not in used), None)
            if index is not None:
                used.add(index)
                token = found[index]
            attached = not out or previous in ("„", "(") or (not token.isalnum() and token not in ("„", "("))
            out += ("" if attached else " ") + token
            previous = token
        return out

    return re.compile(regex), replacement


def _part_span(text: str, part: Part | None, intro: bool) -> tuple[int, int]:
    """Zakres zmiany wyrazów w tekście ustępu (punktu): zdanie, wprowadzenie do wyliczenia (pierwsza linia), część
    wspólna (od linii „– …”) albo całość."""
    if part is not None and part[0] == "zdanie":
        spans = _sentence_spans(text)
        if len(spans) < part[1]:
            raise _Unsupported(f"brak zdania {part[1]}")
        return spans[part[1] - 1]
    if part is not None:  # część wspólna
        found = list(re.finditer(r"(?m)^[–—-]\s", text))
        if not found:
            raise _Unsupported("brak części wspólnej")
        return found[-1].start(), len(text)
    if intro:
        return 0, text.find("\n") if "\n" in text else len(text)
    return 0, len(text)


def _period(blocks: Blocks, target: dict[str, list[str]]) -> Blocks:
    def edit(lines: list[str]) -> list[str]:
        start, end = _point_span(lines, target["pkt"][0])
        lines[end - 1] = re.sub(r"\.\s*$", ";", lines[end - 1])
        return lines
    if not target["pkt"]:
        raise _Unsupported("zamiana kropki bez wskazania punktu")
    return _edit_points(blocks, target["ust"][:1], edit)


def _edit_points(blocks: Blocks, ust: list[str], edit) -> Blocks:
    index = _find_block(blocks, ust[0]) if ust else 0
    number, text = blocks[index]
    return blocks[:index] + [(number, "\n".join(edit(_lines(text))))] + blocks[index + 1:]


def _point_span(lines: list[str], point: str) -> tuple[int, int]:
    """Linie punktu (z jego literami) w tekście ustępu: [początek, koniec)."""
    start = next((i for i, line in enumerate(lines) if re.match(rf"{re.escape(point)}\)\s", line)), None)
    if start is None:
        raise _Unsupported(f"brak pkt {point}")
    end = start + 1
    while end < len(lines) and re.match(r"[a-z]\)\s|[–-]\s", lines[end]):
        end += 1
    return start, end


def _point_end(lines: list[str], point: str) -> int:
    return _point_span(lines, point)[1]


def _letter_span(lines: list[str], point: str, letter: str) -> tuple[int, int]:
    """Linia litery w punkcie: [początek, koniec)."""
    start, end = _point_span(lines, point)
    found = next((i for i in range(start + 1, end) if re.match(rf"{re.escape(letter)}\)\s", lines[i])), None)
    if found is None:
        raise _Unsupported(f"brak lit. {letter} w pkt {point}")
    return found, found + 1


def _replace_letters(lines: list[str], point: str, letters: list[str], content: str) -> list[str]:
    start, _ = _letter_span(lines, point, letters[0])
    _, end = _letter_span(lines, point, letters[-1])
    ending = re.search(r"[.;,:]$", lines[end - 1].rstrip())
    text = _finished(content.strip(), ending.group(0) if ending else ";")
    if not re.match(rf"{re.escape(letters[0])}\)", text):
        text = f"{letters[0]}) {text}"
    return lines[:start] + text.splitlines() + lines[end:]


def _replace_intro(lines: list[str], point: list[str], content: str) -> list[str]:
    """Wprowadzenie do wyliczenia: tekst ustępu (albo punktu) przed pierwszym punktem (literą)."""
    index = _point_span(lines, point[0])[0] if point else 0
    number = re.match(r"(\d+[a-z]*[.)])\s*", lines[index])
    text = " ".join(content.split())
    lines[index] = f"{number.group(1)} {text}" if number else text
    return lines


def _replace_points(lines: list[str], points: list[str], content: str) -> list[str]:
    start, _ = _point_span(lines, points[0])
    _, end = _point_span(lines, points[-1])
    ending = re.search(r"[.;,:]$", lines[end - 1].rstrip())
    text = _finished(content.strip(), ending.group(0) if ending else ";")
    if not re.match(rf"{re.escape(points[0])}\)", text):
        text = f"{points[0]}) {text}"
    return lines[:start] + text.splitlines() + lines[end:]


def _drop(state: State, prefix: str) -> None:
    for unit in [unit for unit in state.chunks if unit.startswith(prefix)]:
        del state.chunks[unit]
        state.documents.pop(unit, None)


def apply_manual(result: Result, changes: list[dict[str, str]], document: str) -> None:
    """Zmiany naniesione ręcznie (corpus/zmiany_reczne.yaml), gdy składanie ich nie rozumie: w przepisie `przepis`
    dosłowny fragment `bylo` (odstępy bez znaczenia) dostaje brzmienie `jest`. Brak fragmentu to problem do raportu,
    a przepis zostaje w zakresie nienaniesionych zmian."""
    for change in changes:
        unit, old, new = change["przepis"], change["bylo"], change["jest"]
        chunk = result.state.chunks.get(unit)
        found = re.search(r"\s+".join(map(re.escape, old.split())), chunk.text) if chunk else None
        if found is None:
            result.problems.append(f"zmiana ręczna w {unit}: brak fragmentu „{' '.join(old.split())[:80]}”")
            result.scopes.append(unit.split("/")[0] + "/" if unit.startswith("zal") else unit.split("/")[0])
            continue
        text = chunk.text[: found.start()] + " ".join(new.split()) + chunk.text[found.end():]
        result.state.chunks[unit] = replace(chunk, text=text)
        result.state.documents[unit] = document
        result.applied += 1
