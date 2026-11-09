"""Wskazówki celowane przy pytaniu i dane do ich kontroli (Etap E, audyt pokrycia 4.2–4.4).

Stałe polecenie dla modelu (prompt.ANSWER_PROMPT) się nie zmienia — inaczej pamięć podręczna odpowiedzi przestałaby
działać dla wszystkich pytań ewaluacji. Wskazówka trafia do wiadomości z pytaniem tylko wtedy, gdy przepisy z listy
i sytuacja z pytania jej wymagają:
- wyjątek: przepis ma osobną zasadę dla sytuacji z pytania („zaś w przypadku absolwentów studiów pierwszego stopnia
  – do dnia 31 października”), a model zaczynał od reguły ogólnej („legitymacja traci ważność z dniem ukończenia”);
- „spełni odpowiednio następujące warunki: 1) … 2) …”: punkty dotyczą różnych sytuacji (lat studiów), a model łączył
  je spójnikiem „oraz” jak warunki łączne; wskazujemy punkt dla sytuacji z pytania;
- dwie grupy osób: pytanie bez wskazania grupy, a sprawę regulują osobno regulamin studiów i Szkoły Doktorskiej
  („Czy mogę zmienić promotora?”);
- przedział dochodu: kwota dochodu z pytania i tabela progów z porozumienia — kwotę stypendium wyliczamy w kodzie.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Literal

from ..retrieval.query import STUDENTS
from ..retrieval.search import SearchResult
from .prompt import Source

# profil — opis profilu studiów z USOS; oplata — wyliczenie opłaty za powtarzanie (answering/fees.py); program — dane
# z magazynu programów (answering/studies.py).
Kind = Literal["wyjatek", "odpowiednio", "grupy", "dochod", "profil", "oplata", "program", "przedmiot",
               "formularz", "zagadnienia", "wydzial", "prowadzacy"]


@dataclass
class Hint:
    kind: Kind
    text: str  # wskazówka dla modelu (w wiadomości z pytaniem)
    number: int  # przepis z listy, którego dotyczy
    expected: list[str] = field(default_factory=list)  # co odpowiedź ma zawierać (klauzula, punkt, kwota)
    avoid: list[str] = field(default_factory=list)  # czego nie podawać jako warunku (pozostałe punkty)
    lead: str = ""  # wstęp przepisu z wyliczeniem (kontrola pokrycia punktów)
    numbers: list[int] = field(default_factory=list)  # pozostałe przepisy wskazówki (grupy: przepis dla doktorantów)
    allowed: list[str] = field(default_factory=list)  # kwoty, które odpowiedź może podać (wyliczenie opłaty, stawki)
    ects: bool = False  # pytanie liczy w punktach ECTS (opłata od nich nie zależy)
    basis: str = ""  # same dane wskazówki bez polecenia dla modelu (karta przedmiotu: kontrola zasad bez podstawy)
    programme: str = ""  # kierunek karty „Program studiów” (kontrola sprzeczności nazwy kierunku w odpowiedzi)
    rivals: list[str] = field(default_factory=list)  # inne kierunki, którym odpowiedź nie może przypisać tych danych


# Sytuacja z pytania i jej opis w przepisach. Pytanie: wyrażenie na treści pytania; przepis: na treści klauzuli
# wyjątku albo punktu wyliczenia.
@dataclass(frozen=True)
class Situation:
    name: str
    question: re.Pattern[str]
    provision: re.Pattern[str]


# „inżynierka” / „po inżynierce”, „magisterka” / „na magisterce”, „licencjat” / „po licencjacie”.
_FIRST_DEGREE = r"(?:inżynier[kc]\w*|licencja[tc]\w*|studi\w*\s+(?:pierwszego|I)\s+stopnia|(?:pierwszego|I)\s+stopnia)"
_SECOND_DEGREE = r"(?:magister[kc]\w*|magistersk\w*|studi\w*\s+(?:drugiego|II)\s+stopnia|(?:drugiego|II)\s+stopnia)"
_FINISHED = r"(?:po\s+(?:obronie|ukończeniu|skończeniu|zakończeniu)|obroni\w*|ukończ\w*|skończ\w*|absolwent\w*|po)"
SITUATIONS = [
    Situation(
        "pierwszy rok studiów drugiego stopnia",
        re.compile(rf"\b{_FINISHED}\s+(?:\w+\s+){{0,2}}{_FIRST_DEGREE}\b.{{0,80}}\b{_SECOND_DEGREE}"
                   rf"|\b(?:pierwsz\w+|1\.?)\s+rok\w*\s+(?:na\s+)?{_SECOND_DEGREE}"
                   rf"|\b{_SECOND_DEGREE}.{{0,60}}\bpo\s+(?:\w+\s+){{0,2}}{_FIRST_DEGREE}", re.IGNORECASE),
        re.compile(r"pierwsz\w+\s+rok\w*\s+studiów\s+drugiego\s+stopnia", re.IGNORECASE),
    ),
    Situation(
        "absolwent studiów pierwszego stopnia",
        re.compile(rf"\b{_FINISHED}\s+(?:\w+\s+){{0,2}}{_FIRST_DEGREE}|\b{_FIRST_DEGREE}\b.{{0,40}}"
                   r"\b(?:obron\w*|ukończ\w*|skończ\w*|zakończ\w*)", re.IGNORECASE),
        re.compile(r"absolwent\w*\s+studiów\s+pierwszego\s+stopnia|ukończeni\w*\s+studiów\s+pierwszego\s+stopnia",
                   re.IGNORECASE),
    ),
    Situation(
        "wyższe lata studiów",
        re.compile(r"\b(?:drugi|trzeci|czwart|piąt)\w*\s+rok|\bwyższ\w*\s+lat|\b[2-5]\.?\s+rok", re.IGNORECASE),
        re.compile(r"wyższych\s+latach", re.IGNORECASE),
    ),
]

# Klauzula wyjątku w przepisie: „…, zaś w przypadku absolwentów studiów pierwszego stopnia – do dnia 31 października …”.
_EXCEPTION = re.compile(r"(?:,\s*)?\b(?:zaś|a)\s+w\s+przypadku\s+[^.;]+|\bz\s+wyjątkiem\s+[^.;]+", re.IGNORECASE)
_RESPECTIVE = re.compile(r"spełni\w*\s+odpowiednio\s+(?:następując\w*\s+)?(?:warunk|wymaga)\w*:", re.IGNORECASE)
_SITUATIONAL = re.compile(r"pierwsz\w+\s+rok|wyższych\s+lat|(?:pierwszego|drugiego)\s+stopnia", re.IGNORECASE)
_POINT = re.compile(r"(?:^|\n|(?<=[:;]))\s*(\d+)\)\s+")


def targeted(question: str, listed: list[Source], result: SearchResult | None = None,
             of_work: dict[str, str] | None = None) -> list[Hint]:
    """Wskazówki do pytania: najwyżej jedna każdego rodzaju (pierwszy pasujący przepis z listy). `of_work`: grupa
    osób każdego dzieła (corpus/grupy.yaml)."""
    found: list[Hint] = []
    for make in (exception_hint, respective_hint):
        hint = make(question, listed)
        if hint:
            found.append(hint)
    if result is not None and (hint := group_hint(result, listed, of_work or {})):
        found.append(hint)
    if hint := income_hint(question, listed):
        found.append(hint)
    return found


def situations(question: str) -> list[Situation]:
    return [situation for situation in SITUATIONS if situation.question.search(question)]


def exception_hint(question: str, listed: list[Source]) -> Hint | None:
    """Przepis z klauzulą wyjątku dla sytuacji z pytania (pyt. 14 audytu: legitymacja po obronie inżynierki)."""
    asked = situations(question)
    for source in listed:
        for clause in _EXCEPTION.finditer(source.hit.entry.text):
            situation = next((s for s in asked if s.provision.search(clause.group(0))), None)
            if situation is None:
                continue
            words = " ".join(clause.group(0).strip(" ,").split())
            return Hint("wyjatek", (
                f"Uwaga: przepis [{source.number}] ma osobną zasadę dla sytuacji z pytania ({situation.name}): "
                f"„{words}”. Zacznij odpowiedź od tej zasady, z odwołaniem [{source.number}]; regułę ogólną z tego "
                "przepisu podaj najwyżej jako uzupełnienie i nie przedstawiaj jej jako odpowiedzi na pytanie."),
                source.number, expected=[words])
    return None


def respective_hint(question: str, listed: list[Source]) -> Hint | None:
    """Przepis „… spełni odpowiednio następujące warunki: 1) … 2) …” z punktem dla sytuacji z pytania (pyt. 8 audytu:
    stypendium rektora na pierwszym roku studiów drugiego stopnia po inżynierce — pkt 2, nie pkt 1)."""
    asked = situations(question)
    if not asked:
        return None
    for source in listed:
        text = source.hit.entry.text
        lead = _RESPECTIVE.search(text)
        if lead is None:
            continue
        parts = _POINT.split(text[lead.end():])
        points = {number: body.strip(" ;.\n") for number, body in zip(parts[1::2], parts[2::2])}
        for situation in asked:
            matching = [number for number, body in points.items() if situation.provision.search(body)]
            if len(matching) != 1:
                continue
            chosen = matching[0]
            # Do pominięcia tylko punkty innych sytuacji (lat i stopni studiów); punkt wspólny dla wszystkich
            # („zostanie zarejestrowany na kolejny rok studiów”) dotyczy też sytuacji z pytania.
            others = [body for number, body in points.items() if number != chosen and _SITUATIONAL.search(body)]
            return Hint("odpowiednio", (
                f"Uwaga: przepis [{source.number}] wymienia warunki „odpowiednio” — każdy punkt dotyczy innej "
                f"sytuacji. W sytuacji z pytania ({situation.name}) stosuje się pkt {chosen}: „{points[chosen]}”. "
                "Podaj ten warunek i wstęp przepisu (np. miejsce na liście rankingowej), z odwołaniem "
                f"[{source.number}]. Pozostałych punktów nie wymieniaj jako warunków i nie łącz punktów spójnikiem "
                "„oraz”."), source.number, expected=[points[chosen]], avoid=others, lead=text[: lead.end()])
    return None


def group_hint(result: SearchResult, listed: list[Source], of_work: dict[str, str]) -> Hint | None:
    """Pytanie bez wskazania grupy, a sprawę regulują osobno przepisy dla studentów i dla doktorantów (wyszukiwanie
    oznacza wtedy przepis Szkoły Doktorskiej jako równie trafny: `SearchResult.rivals`)."""
    if not result.rivals:
        return None
    by_wording = {(s.hit.entry.work, s.hit.entry.unit): s for s in listed}
    doctoral = [by_wording[key].number for hit in result.rivals
                if (key := (hit.entry.work, hit.entry.unit)) in by_wording]
    student = next((s for s in listed if of_work.get(s.hit.entry.work) == STUDENTS
                    and s.hit.reason.startswith("wyszukiwanie")), None)
    if not doctoral or student is None:
        return None
    marks = ", ".join(f"[{n}]" for n in doctoral)
    return Hint("grupy", (
        "Uwaga: pytanie nie mówi, czy dotyczy studenta, czy doktoranta, a przepisy z listy regulują tę sprawę osobno "
        f"— dla studentów (np. [{student.number}]) i dla doktorantów (np. {marks}). Odpowiedz krótko osobno dla "
        "każdej z tych grup, zaczynając od studentów, z numerami przepisów."), student.number, numbers=doctoral)


# Kwota dochodu na osobę z pytania („dochód na osobę to 1800 zł”, „1 800,50 zł”).
_INCOME_QUESTION = re.compile(r"dochod|dochód|zarabia", re.IGNORECASE)
_SOCIAL = re.compile(r"socjal|stypendi", re.IGNORECASE)
_AMOUNT = re.compile(r"(\d{1,3}(?:[  ]\d{3})+|\d+)(?:[,.](\d{1,2}))?\s*(?:zł|złotych|PLN)", re.IGNORECASE)
# Wiersz tabeli progów: „823,01 –2099,7- 1480 zł” (od – do – kwota stypendium).
_BRACKET = re.compile(r"(\d[\d ]*[,.]\d+)\s*[–-]\s*(\d[\d ]*[,.]\d+)\s*-\s*(\d[\d ]*(?:[,.]\d+)?)\s*zł")
_INCREASED = re.compile(r"w\s+zwiększonej\s+wysokości", re.IGNORECASE)


def _number(text: str) -> float:
    return float(re.sub(r"[  ]", "", text).replace(",", "."))


def _money(value: float) -> str:
    return (f"{value:.2f}".rstrip("0").rstrip(".")).replace(".", ",")


def brackets(text: str) -> dict[str, list[tuple[float, float, str]]]:
    """Przedziały dochodu i kwoty stypendium z tabeli progów porozumienia: „socjalne” i „zwiększone” (stypendium
    socjalne w zwiększonej wysokości). Pusty słownik, gdy tekst nie ma tabeli."""
    start = text.find("Progi dochodowości")
    if start < 0:
        return {}
    body = text[start:]
    increased = _INCREASED.search(body)
    found: dict[str, list[tuple[float, float, str]]] = {}
    for match in _BRACKET.finditer(body):
        kind = "zwiększone" if increased and match.start() > increased.start() else "socjalne"
        found.setdefault(kind, []).append((_number(match.group(1)), _number(match.group(2)),
                                           match.group(3).strip()))
    return found if "socjalne" in found else {}


def asks_income(question: str) -> bool:
    """Pytanie o stypendium socjalne z kwotą dochodu („Mój dochód na osobę to 1800 zł, czy łapię się na socjal?”)."""
    return bool(_INCOME_QUESTION.search(question) and _SOCIAL.search(question) and _AMOUNT.search(question))


def income_hint(question: str, listed: list[Source]) -> Hint | None:
    """Przedział dochodu z pytania w tabeli progów porozumienia z listy i przypisana mu kwota stypendium socjalnego
    (pyt. 4 audytu: 1800 zł mieści się w przedziale 823,01–2099,7 zł → 1480 zł miesięcznie)."""
    if not asks_income(question):
        return None
    amount = _AMOUNT.search(question)
    income = _number(amount.group(1) + ("," + amount.group(2) if amount.group(2) else ""))
    for source in listed:
        table = brackets(source.hit.entry.text)
        if not table:
            continue
        social = next(((low, high, value) for low, high, value in table["socjalne"] if low <= income <= high), None)
        top = max(high for _, high, _ in table["socjalne"])
        increased = next(((low, high, value) for low, high, value in table.get("zwiększone", [])
                          if low <= income <= high), None)
        row = None
        if social:
            low, high, value = social
            row = _row_text(source.hit.entry.text, low, high)
            text = (f"Wyliczenie systemu z tabeli progów w przepisie [{source.number}]: dochód {_money(income)} zł na "
                    f"osobę mieści się w przedziale {_money(low)}–{_money(high)} zł, któremu odpowiada stypendium "
                    f"socjalne w wysokości {value} zł miesięcznie.")
            if increased:
                text += f" Stypendium socjalne w zwiększonej wysokości w tym przedziale: {increased[2]} zł."
            elif table.get("zwiększone"):
                limit = max(high for _, high, _ in table["zwiększone"])
                text += (f" Stypendium socjalne w zwiększonej wysokości przysługuje tylko przy dochodzie do "
                         f"{_money(limit)} zł.")
            expected = [value]
        else:
            text = (f"Wyliczenie systemu z tabeli progów w przepisie [{source.number}]: dochód {_money(income)} zł "
                    f"na osobę przekracza najwyższy próg {_money(top)} zł, więc stypendium socjalne według tej "
                    "tabeli nie przysługuje.")
            expected = [_money(top)]
        text += f" Podaj tę kwotę w odpowiedzi, z odwołaniem [{source.number}]."
        if row:
            # Inne dokumenty o stypendium socjalnym zaczynają się tymi samymi słowami („Progi dochodowości oraz
            # przyporządkowane im wysokości…”) i model brał z nich cytat — kontrola przypisywała go wtedy innemu
            # przepisowi i kwota traciła podstawę.
            text += f" Jako cytat z przepisu [{source.number}] przepisz dosłownie wiersz tabeli: „{row}”."
        return Hint("dochod", text, source.number, expected=expected, lead=row or "")
    return None


def _row_text(text: str, low: float, high: float) -> str | None:
    """Wiersz tabeli progów z danym przedziałem, tak jak w tekście przepisu („823,01 –2099,7- 1480 zł”)."""
    body = text[max(text.find("Progi dochodowości"), 0):]
    return next((" ".join(match.group(0).split()) for match in _BRACKET.finditer(body)
                 if (_number(match.group(1)), _number(match.group(2))) == (low, high)), None)
