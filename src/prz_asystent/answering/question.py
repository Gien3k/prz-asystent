"""Analiza pytania przed wyszukiwaniem: dzień stanu prawnego, rocznik osoby pytającej i podział na podpytania.

Bielik wskazuje dosłowne fragmenty pytania („w 2020 roku”, „zaczynam studia w tym roku”), a znaczenie ustalają
reguły poniżej — ta sama zasada co przy datach wejścia w życie (Etap 2): model dobrze wskazuje właściwe zdanie,
ale myli się przy przeliczaniu dat. Fragment, którego nie ma w pytaniu, jest pomijany.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date

from pydantic import BaseModel, Field

from ..corpus.acts import MONTHS, first_date
from ..llm import LLMClient

_MONTHS_LOCATIVE = {
    "styczniu": 1, "lutym": 2, "marcu": 3, "kwietniu": 4, "maju": 5, "czerwcu": 6,
    "lipcu": 7, "sierpniu": 8, "wrześniu": 9, "październiku": 10, "listopadzie": 11, "grudniu": 12,
}
_ALL_MONTHS = {**MONTHS, **_MONTHS_LOCATIVE}
_MONTH_YEAR = re.compile(rf"\b({'|'.join(_ALL_MONTHS)})\s+((?:19|20)\d{{2}})\b", re.IGNORECASE)
_CYCLE = re.compile(r"\b((?:19|20)\d{2})\s*/\s*((?:19|20)?\d{2})\b")
_YEAR = re.compile(r"\b((?:19|20)\d{2})\b")
_ORDINAL = re.compile(r"\bna\s+(pierwszym|drugim|trzecim|czwartym|piątym)\s+roku\b", re.IGNORECASE)
_ORDINALS = {"pierwszym": 1, "drugim": 2, "trzecim": 3, "czwartym": 4, "piątym": 5}
_RELATIVE = re.compile(r"\b(zeszł\w*|ubiegł\w*|poprzedni\w*|tym|bieżąc\w*|obecn\w*|przyszł\w*|następn\w*)\s+rok",
                       re.IGNORECASE)
_SHIFTS = {"zeszł": -1, "ubiegł": -1, "poprzedni": -1, "tym": 0, "bieżąc": 0, "obecn": 0, "przyszł": 1, "następn": 1}
_STARTING_NOW = re.compile(r"\b(?:zaczyna\w*|rozpoczyna\w*)\b", re.IGNORECASE)
_ACT_EVENT = re.compile(r"\b(?:przyj|uchwal|podj|wyda|ogłos|wprowadz|zatwierdz)\w*", re.IGNORECASE)
_WORD = re.compile(r"\w+(?:/\w+)?")

ANALYSIS_PROMPT = (
    "Analizujesz pytanie dotyczące studiów na Politechnice Rzeszowskiej, zanim system wyszuka przepisy. "
    "Nie odpowiadasz na pytanie. Fragmenty przepisujesz z pytania dosłownie, bez zmian."
)


class Analysis(BaseModel):
    data_stanu_prawnego: str | None = Field(None, description=(
        "dosłowny fragment pytania mówiący, według jakiego dnia, miesiąca, roku albo roku akademickiego osoba "
        "pytająca chce poznać przepisy (np. „w 2020 roku”, „w roku akademickim 2021/2022”); null, gdy pytanie "
        "dotyczy obecnych przepisów, gdy data opisuje coś innego (np. kiedy uchwalono zmiany) albo gdy mówi tylko "
        "o tym, kiedy osoba pytająca zaczęła studia"))
    rozpoczecie_studiow: str | None = Field(None, description=(
        "dosłowny fragment pytania o tym, kiedy osoba pytająca zaczęła albo zaczyna studia lub na którym jest roku "
        "(np. „zaczynam studia w tym roku”, „studiuję od 2024 roku”, „rocznik 2026/2027”, „jestem na drugim "
        "roku”); null, gdy pytanie o tym nie mówi"))
    podpytania: list[str] = Field(default_factory=list, max_length=3, description=(
        "gdy pytanie dotyczy dwóch lub trzech odrębnych spraw: każda jako osobne krótkie pytanie (do 15 słów); "
        "w przeciwnym razie pusta lista"))


FOLLOW_UP_PROMPT = (
    "Dostajesz fragment rozmowy o studiach na Politechnice Rzeszowskiej i nowe pytanie. Przepisz nowe pytanie tak, "
    "żeby było zrozumiałe bez wcześniejszej rozmowy: uzupełnij, czego dotyczy. Jeśli już jest samodzielne, przepisz "
    "je bez zmian. Nie odpowiadaj na nie."
)
# Dopisek, gdy osoba pytająca zmieniła w aplikacji dzień stanu prawnego od poprzedniego pytania.
NEW_DAY_NOTE = (
    " Osoba pytająca zmieniła dzień, według którego chce poznać przepisy, więc nie przenoś do nowego pytania dat, "
    "semestrów ani lat akademickich z wcześniejszej rozmowy."
)


class Standalone(BaseModel):
    pytanie: str = Field(description="nowe pytanie zrozumiałe bez wcześniejszej rozmowy")


@dataclass
class Turn:
    """Wcześniejsza wymiana w rozmowie: pytanie, rodzaj odpowiedzi i jej tekst."""

    question: str
    kind: str = "odpowiedz"
    answer: str = ""
    day: date | None = None  # dzień stanu prawnego wybrany w aplikacji przy tym pytaniu


def standalone(llm: LLMClient, question: str, history: list[Turn], new_day: bool = False) -> str:
    """Pytanie uzupełniające („A ile to kosztuje?”) przepisane na samodzielne na podstawie dwóch ostatnich wymian;
    `new_day`: osoba pytająca zmieniła dzień stanu prawnego, więc okresy z rozmowy nie przechodzą do pytania."""
    talk = "\n\n".join(f"Pytanie: {turn.question}\nOdpowiedź: {turn.answer[:500]}" for turn in history[-2:])
    rewritten = llm.structured(
        [{"role": "system", "content": FOLLOW_UP_PROMPT + (NEW_DAY_NOTE if new_day else "")},
         {"role": "user", "content": f"Rozmowa:\n{talk}\n\nNowe pytanie: {question}"}],
        Standalone, max_tokens=200,
    ).pytanie.strip()
    return rewritten or question


@dataclass
class QuestionInfo:
    day: date | None = None  # dzień stanu prawnego wynikający z pytania
    moment: str | None = None  # fragment pytania, z którego wynika ten dzień
    cohort: str | None = None  # cykl kształcenia osoby pytającej, np. „2024/2025”
    subquestions: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)  # co przyjęto na podstawie pytania (pokazywane pod odpowiedzią)


def analyze(llm: LLMClient, question: str, today: date) -> QuestionInfo:
    analysis = llm.structured(
        [{"role": "system", "content": ANALYSIS_PROMPT}, {"role": "user", "content": f"Pytanie: {question}"}],
        Analysis, max_tokens=600,
    )
    return interpret(analysis, question, today)


def interpret(analysis: Analysis, question: str, today: date) -> QuestionInfo:
    """Znaczenie fragmentów wskazanych przez model; fragmentu spoza pytania nie bierzemy pod uwagę."""
    info = QuestionInfo()
    start = _quoted(analysis.rozpoczecie_studiow, question)
    if start:
        info.cohort = cohort_of(start, today)
        if info.cohort:
            info.notes.append(f"Przyjęty rocznik (cykl kształcenia): {info.cohort} — z fragmentu „{start}”.")
    moment = _quoted(analysis.data_stanu_prawnego, question)
    if moment and not (start and (moment in start or start in moment)) and not _describes_act(question, moment):
        info.day = legal_day(moment, today)
        if info.day:
            info.moment = moment
            info.notes.append(f"Stan prawny na {polish_date(info.day)} — z fragmentu „{moment}”.")
    subquestions = [q.strip() for q in analysis.podpytania if q.strip()]
    info.subquestions = subquestions[:3] if len(subquestions) > 1 else []
    return info


def legal_day(fragment: str, today: date) -> date | None:
    """Dzień stanu prawnego: dokładna data, początek roku akademickiego, połowa miesiąca albo 1 lipca danego roku."""
    if exact := first_date(fragment):
        return exact
    if cycle := _CYCLE.search(fragment):
        # „rekrutacja na rok 2026/2027” trwa przed tym rokiem (nabór do 30 września): stan na lipiec, nie na październik.
        if re.search(r"rekrutac|nab[oó]r|przyjęci\w*\s+na\s+studia", fragment, re.IGNORECASE):
            return date(int(cycle.group(1)), 7, 1)
        # „w semestrze letnim 2025/2026” to wiosna drugiego roku: porozumienia na semestr letni obowiązują od 1 marca.
        if re.search(r"semestr\w*\s+letni|letni\w*\s+semestr", fragment, re.IGNORECASE):
            return date(int(cycle.group(1)) + 1, 3, 1)
        return date(int(cycle.group(1)), 10, 1)
    if month_year := _MONTH_YEAR.search(fragment):
        return date(int(month_year.group(2)), _ALL_MONTHS[month_year.group(1).lower()], 15)
    if year := _YEAR.search(fragment):
        return date(int(year.group(1)), 7, 1)
    if relative := _RELATIVE.search(fragment):
        shift = _shift(relative.group(1))
        if not shift:
            return None  # „w tym roku”: obowiązuje dzień wybrany w aplikacji
        if "akademick" in fragment.lower():
            return date(academic_year(today) + shift, 10, 1)
        return date(today.year + shift, 7, 1)
    return None


def cohort_of(fragment: str, today: date) -> str | None:
    """Cykl kształcenia z wypowiedzi o rozpoczęciu studiów, np. „od 2024 roku” → „2024/2025”."""
    if cycle := _CYCLE.search(fragment):
        first = int(cycle.group(1))
        return f"{first}/{first + 1}"
    if ordinal := _ORDINAL.search(fragment):
        return _cycle(academic_year(today) - (_ORDINALS[ordinal.group(1).lower()] - 1))
    if month_year := _MONTH_YEAR.search(fragment):
        year, month = int(month_year.group(2)), _ALL_MONTHS[month_year.group(1).lower()]
        # Studia zaczynające się w semestrze letnim (luty–czerwiec) należą do cyklu z poprzedniego roku.
        return _cycle(year - 1 if 2 <= month <= 6 else year)
    if year := _YEAR.search(fragment):
        return _cycle(int(year.group(1)))
    if relative := _RELATIVE.search(fragment):
        return _cycle(academic_year(today) + _shift(relative.group(1)))
    if _STARTING_NOW.search(fragment):
        return _cycle(academic_year(today))
    return None


def academic_year(day: date) -> int:
    """Rok, w którym zaczął się rok akademicki trwający w dniu `day` (od 1 października)."""
    return day.year if day.month >= 10 else day.year - 1


def polish_date(day: date) -> str:
    month = next(name for name, number in MONTHS.items() if number == day.month)
    return f"{day.day} {month} {day.year} r."


def _cycle(first_year: int) -> str:
    return f"{first_year}/{first_year + 1}"


def _shift(word: str) -> int:
    lowered = word.lower()
    return next(shift for prefix, shift in _SHIFTS.items() if lowered.startswith(prefix))


def _describes_act(question: str, fragment: str) -> bool:
    """Data tuż po słowach o przyjęciu aktu („zmiany, które Senat przyjął w kwietniu 2026”) mówi, kiedy akt
    przyjęto, a nie według jakiego dnia odpowiadać. Model pomijał to mimo polecenia."""
    text, part = _norm(question), _norm(fragment)
    position = text.find(part)
    return bool(_ACT_EVENT.search(text[max(0, position - 40) : position] + " " + part))


def said(fragment: str, question: str) -> bool:
    """Czy fragment (np. okres wskazany w pytaniu przepisanym z rozmowy) padł w słowach osoby pytającej."""
    return _quoted(fragment, question) is not None


def _quoted(fragment: str | None, question: str) -> str | None:
    """Fragment pytania wskazany przez model. Model cytuje niedokładnie („studiuję od 2024 roku” zamiast „Studiuję
    zaocznie budownictwo … od 2024 roku”, „rocznik” zamiast „rocznika”), więc wystarczy, że jego wyrazy występują
    w pytaniu w tej samej kolejności (także w innej formie). Zwraca odpowiadający fragment samego pytania."""
    words = _WORD.findall((fragment or "").lower())
    if not words:
        return None
    tokens = [(match.group(0).lower(), match.start(), match.end()) for match in _WORD.finditer(question)]
    position, start, end = 0, None, 0
    for word in words:
        while position < len(tokens) and not _same_word(tokens[position][0], word):
            position += 1
        if position == len(tokens):
            return None
        start = tokens[position][1] if start is None else start
        end = tokens[position][2]
        position += 1
    span = question[start:end]
    return span if len(_WORD.findall(span)) <= len(words) + 6 else None  # wyrazy rozrzucone po całym pytaniu


def _same_word(token: str, word: str) -> bool:
    return token == word or (len(word) >= 3 and token.startswith(word)) or (len(token) >= 3 and word.startswith(token))


def _norm(text: str) -> str:
    return " ".join(text.lower().split())
