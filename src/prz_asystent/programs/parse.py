"""Parser programu studiów z uchwały Senatu (wzór uczelniany): część 1 „Podstawowe informacje o kierunku”, parametry
praktyk i plan studiów (wykaz zajęć z godzinami i punktami ECTS) dla każdej formy studiów.

Wykaz zajęć ma kolumny: semestr, jednostka (kod, np. „EA”), nazwa zajęć, wykład, ćwiczenia/lektorat, laboratorium,
projekt/seminarium, suma godzin, punkty ECTS, egzamin (T/N). Tekst z PDF łamie wiersze nieregularnie: nazwa na kilku
liniach, liczby w osobnych liniach, rozbity kod jednostki („Z” / „C”). Dlatego wiersze odczytujemy ze strumienia słów
całej części i przyjmujemy dopiero wtedy, gdy godziny form zajęć sumują się do „sumy godzin”.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

FORMS = ("stacjonarne", "niestacjonarne")


@dataclass
class Course:
    semester: int
    name: str
    hours: int  # suma godzin
    lecture: int  # wykład
    exercises: int  # ćwiczenia / lektorat
    laboratory: int
    project: int  # projekt / seminarium
    ects: float
    exam: bool  # kończy się egzaminem (T), inaczej zaliczeniem
    block: str | None = None  # blok tematyczny (specjalność) albo None — przedmiot wspólny
    unit: str = ""  # kod jednostki prowadzącej


@dataclass
class FormPlan:
    form: str  # stacjonarne | niestacjonarne
    semesters: int | None = None
    hours: int | None = None  # łączna liczba godzin zajęć
    practice_hours: int | None = None
    practice_ects: float | None = None
    practice_semesters: list[int] = field(default_factory=list)
    courses: list[Course] = field(default_factory=list)


@dataclass
class Program:
    name: str  # nazwa kierunku, np. „Informatyka”
    level: str  # pierwszego stopnia | drugiego stopnia | jednolite magisterskie
    profile: str | None
    ects: int | None  # punkty ECTS wymagane do ukończenia studiów
    title: str | None  # tytuł zawodowy
    forms: list[FormPlan]
    warnings: list[str] = field(default_factory=list)


def flat(text: str) -> str:
    return " ".join(text.split())


_NAME = re.compile(r"Nazwa kierunku studiów\s+(.+?)\s+Poziom studiów", re.IGNORECASE)
_LEVEL = re.compile(r"Poziom studiów\s+(pierwszego stopnia|drugiego stopnia|jednolite\s+(?:studia\s+)?magisterskie)",
                    re.IGNORECASE)
_PROFILE = re.compile(r"Profil studiów\s+(ogólnoakademicki|praktyczny)", re.IGNORECASE)
_ECTS = re.compile(r"Liczba punktów ECTS wymagana do ukończenia studiów\s+(\d+)", re.IGNORECASE)
_TITLE = re.compile(r"tytuł zawodowy\s+(.+?)\s+(?:Sylwetka|Możliwość|Absolwent|Zatrudnienie|$)", re.IGNORECASE)
# „Liczba semestrów studia stacjonarne: 7 studia niestacjonarne: 8”, „… studia stacjonarne i studia niestacjonarne: 6”,
# „Liczba semestrów 7”.
_SEMESTERS = re.compile(r"Liczba semestrów\s+(.{0,90}?)\s+Liczba punktów ECTS", re.IGNORECASE)
_HOURS = re.compile(r"Łączna liczba godzin zajęć\s+(.{0,120}?)\s+Wymagania wstępne", re.IGNORECASE)
_PER_FORM = re.compile(r"studia\s+(stacjonarne|niestacjonarne)(?:\s+i\s+studia\s+(niestacjonarne))?\s*:\s*(\d+)",
                       re.IGNORECASE)
# Nagłówek części z wykazem zajęć jednej formy: „3. Wykaz zajęć, parametry programu studiów, … treści programowe-
# studia stacjonarne”; bez formy w nagłówku — jedna forma (stacjonarna).
_SECTION = re.compile(r"(?<!\.)\b(\d)\.\s+Wykaz zajęć, parametry programu studiów.{0,160}?treści\s+programowe"
                      r"(?:\s*-\s*studia\s+(stacjonarne|niestacjonarne))?", re.IGNORECASE)
_BLOCK = re.compile(r"\b\d\.\d\.\d+\.\s+Blok tematyczny:\s+(.+?)\s+Przedmioty realizowane po wyborze", re.IGNORECASE)
_COMMON = re.compile(r"\b\d\.1\s+(?:Przedmioty wspólne|Wykaz zajęć)", re.IGNORECASE)
# „3.2 Przedmioty wybierane w ramach programu studiów, w tym języki obce” — możliwości do wyboru, nie blok.
# Także „Przedmioty dodatkowo wybierane w ramach programu studiów … w tym języki obce” na końcu bloku (WBMiL).
_ELECTIVE = re.compile(r"(?:\b\d\.2\s+Przedmioty wybierane|Przedmioty dodatkowo wybierane) w ramach programu",
                       re.IGNORECASE)
ELECTIVE = "przedmioty do wyboru"
_PRACTICE_HOURS = re.compile(r"Wymiar praktyk zawodowych.{0,80}?\)\.?\s+(\d+)\s*godz", re.IGNORECASE)
_PRACTICE_ECTS = re.compile(r"praktykom zawodowym.{0,80}?\)\.?\s+(\d+(?:[,.]\d+)?)\s*ECTS", re.IGNORECASE)
_CODE = re.compile(r"[A-ZŁŚŻĆ]{1,3}")
_INT = re.compile(r"\d{1,4}")
_ECTS_VALUE = re.compile(r"\d{1,2}(?:[,.]\d)?")


def parse_program(text: str) -> Program:
    body = flat(text)
    name = _NAME.search(body)
    level = _LEVEL.search(body)
    profile = _PROFILE.search(body)
    ects = _ECTS.search(body)
    title = _TITLE.search(body)
    program = Program(
        name=name.group(1).strip() if name else "",
        level=_level(level.group(1)) if level else "",
        profile=profile.group(1).lower() if profile else None,
        ects=int(ects.group(1)) if ects else None,
        title=title.group(1).strip(" .") if title else None,
        forms=[],
    )
    semesters = _per_form(_SEMESTERS.search(body))
    hours = _per_form(_HOURS.search(body))
    sections = list(_SECTION.finditer(body))
    if not sections:
        program.warnings.append("brak wykazu zajęć")
        return program
    for index, section in enumerate(sections):
        form = (section.group(2) or "stacjonarne").lower()
        end = sections[index + 1].start() if index + 1 < len(sections) else len(body)
        part = body[section.end(): end]
        plan = FormPlan(form, semesters.get(form), hours.get(form))
        plan.courses = parse_courses(part)
        practice = _PRACTICE_HOURS.search(part)
        plan.practice_hours = int(practice.group(1)) if practice else None
        practice_ects = _PRACTICE_ECTS.search(part)
        plan.practice_ects = float(practice_ects.group(1).replace(",", ".")) if practice_ects else None
        practices = [course for course in plan.courses if re.match(r"praktyk", course.name, re.IGNORECASE)]
        plan.practice_semesters = sorted({course.semester for course in practices})
        if plan.practice_ects is None and practices:
            # Bez parametru „praktykom zawodowym … ECTS” (Inżynieria w medycynie): punkty z wiersza praktyki.
            plan.practice_ects = sum(course.ects for course in practices if course.block in (None, ELECTIVE))
        if not plan.courses:
            program.warnings.append(f"{form}: brak wierszy wykazu zajęć")
        program.forms.append(plan)
    # Forma wymieniona w części 1, ale bez osobnego wykazu (wspólny wykaz dla obu form): nie zgadujemy jej planu.
    return program


def _level(value: str) -> str:
    value = flat(value).lower()
    return "jednolite magisterskie" if value.startswith("jednolite") else value


def _per_form(match: re.Match[str] | None) -> dict[str, int]:
    """„studia stacjonarne: 7 studia niestacjonarne: 8” → {stacjonarne: 7, niestacjonarne: 8}; sama liczba — obie."""
    if match is None:
        return {}
    text = match.group(1)
    found: dict[str, int] = {}
    for form, both, value in _PER_FORM.findall(text):
        found[form.lower()] = int(value)
        if both:
            found[both.lower()] = int(value)
    if not found and (number := re.search(r"\d+", text)):
        found = {form: int(number.group(0)) for form in FORMS}
    return found


def parse_courses(part: str) -> list[Course]:
    """Wiersze wykazu zajęć z tekstu jednej części (formy studiów), z blokiem tematycznym, w którym stoją."""
    marks = sorted([(m.start(), flat(m.group(1))) for m in _BLOCK.finditer(part)]
                   + [(m.start(), None) for m in _COMMON.finditer(part)]
                   + [(m.start(), ELECTIVE) for m in _ELECTIVE.finditer(part)])
    tokens = [(m.start(), m.group(0)) for m in re.finditer(r"\S+", part)]
    courses: list[Course] = []
    index = 0
    while index < len(tokens):
        found = _course_at(tokens, index)
        if found is None:
            index += 1
            continue
        course, following = found
        position = tokens[index][0]
        course.block = next((block for start, block in reversed(marks) if start <= position), None)
        courses.append(course)
        index = following
    return courses


_MAX_NAME_TOKENS = 40


def _course_at(tokens: list[tuple[int, str]], index: int) -> tuple[Course, int] | None:
    """Wiersz zaczynający się od słowa `index` (semestr): kod jednostki, nazwa i liczby — albo None."""
    words = [token for _, token in tokens]
    if not (_INT.fullmatch(words[index]) and 1 <= int(words[index]) <= 12):
        return None
    semester = int(words[index])
    cursor = index + 1
    # Kod jednostki: jedno słowo z 1–3 wielkich liter albo rozbite na pojedyncze litery („Z”, „C”).
    if cursor >= len(words) or not _CODE.fullmatch(words[cursor]):
        return None
    code = words[cursor]
    cursor += 1
    while len(code) < 3 and cursor < len(words) and len(words[cursor]) == 1 and _CODE.fullmatch(words[cursor]):
        code += words[cursor]
        cursor += 1
    start = cursor
    for end in range(start + 1, min(start + _MAX_NAME_TOKENS, len(words) - 7) + 1):
        numbers = words[end: end + 5]
        if not all(_INT.fullmatch(value) for value in numbers):
            continue
        ects, flag = words[end + 5], words[end + 6]
        if not (_ECTS_VALUE.fullmatch(ects) and flag in ("T", "N")):
            continue
        lecture, exercises, laboratory, project, total = map(int, numbers)
        if lecture + exercises + laboratory + project != total:
            continue
        name = _clean_name(" ".join(words[start:end]))
        if not re.search(r"[A-Za-zĄĆĘŁŃÓŚŹŻąćęłńóśźż]{2}", name):
            return None
        return Course(semester, name, total, lecture, exercises, laboratory, project,
                      float(ects.replace(",", ".")), flag == "T", unit=code), end + 7
    return None


def _clean_name(name: str) -> str:
    """Nazwa zajęć bez przenosin z PDF („humanistyczno￾społeczne” — znak łącznika zastępczego, „społeczne -” …)."""
    name = name.replace("￾", "-").replace("­", "")
    name = re.sub(r"(\w)- (\w)", r"\1-\2", name)
    return name.strip(" ,;")
