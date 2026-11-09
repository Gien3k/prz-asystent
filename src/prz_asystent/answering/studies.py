"""Karta „Program studiów”: parametry programu (semestry, ECTS, godziny, praktyka) i przedmioty z pytania, z magazynu
programów (prz_asystent.programs) — tylko dla pytań o parametry programu i po kluczu (kierunek, stopień, forma, cykl).

Program to nie przepis: model dostaje jego dane jako wskazówkę przy pytaniu (bez numeru przepisu), a aplikacja
pokazuje je na osobnej karcie z odnośnikiem do uchwały Senatu w BIP.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace

from ..programs.match import Studies, matching_courses, programs_for
from ..studia.store import CourseRow, ProgramRow, Studia as Programs

# Pytanie o parametr programu: liczba godzin, ECTS, semestrów, wymiar praktyki, czas trwania studiów, plan studiów.
_PROGRAM = re.compile(r"\bile\s+(?:godzin|semestr\w*|punkt\w*|ECTS|trwa\w*)|\bliczb\w+\s+(?:godzin|semestr\w*|punkt\w*)"
                      r"|\bwymiar\w*\s+(?:praktyk\w*|godzin)|\bpraktyk\w*\s+zawodow\w*|\bjak\s+długo\s+trwa\w*"
                      r"|\bplan\w*\s+studiów|\bw\s+którym\s+semestrze|\btytuł\w*\s+zawodow\w*|\bgodzin\w*\s+ma\b",
                      re.IGNORECASE)
MAX_COURSES = 6
MAX_SEMESTER = 16  # przedmioty bieżącego semestru („jakie mam przedmioty w tym semestrze?”)
# Pytanie o bieżący semestr osoby: przedmioty „w tym semestrze”, „teraz”.
_CURRENT = re.compile(r"\b(?:w|na|o)\s+(?:tym|bieżącym|obecnym|aktualnym|tegorocznym)\s+semestr\w*|\bteraz\s+mam\b"
                      r"|\bmam\s+teraz\b|\bco\s+mam\s+w\s+tym\s+semestrze|\bktóry\s+(?:to\s+)?(?:mam\s+)?semestr",
                      re.IGNORECASE)


def asks_program(question: str) -> bool:
    return bool(_PROGRAM.search(question))


def asks_current_semester(question: str) -> bool:
    return bool(_CURRENT.search(question))


# Pytanie o listę przedmiotów programu („jakie są przedmioty w szkole doktorskiej?”): pełna lista tylko dla małych
# programów (Szkoła Doktorska ma 13 przedmiotów; kierunek — kilkadziesiąt, wtedy sama karta programu).
_LIST = re.compile(r"\bjakie\s+(?:są\s+|mam\s+|będą\s+)?(?:przedmio\w*|zaj[eę]ci\w*)|\bco\s+(?:jest\s+)?w\s+programie"
                   r"|\bwykaz\w*\s+(?:zajęć|przedmiotów)|\blist\w*\s+przedmiot\w*|\bplan\w*\s+(?:zajęć|kształcenia)",
                   re.IGNORECASE)
MAX_LISTED = 30


_ADMISSION = re.compile(r"\bmatur\w*|\brekrutac\w*|\bkandyd\w*", re.IGNORECASE)


def asks_course_list(question: str) -> bool:
    """„Jakie przedmioty są w programie…” — ale nie „jakie przedmioty maturalne” (rekrutacja, ewaluacja: G005)."""
    return bool(_LIST.search(question)) and not _ADMISSION.search(question)


@dataclass
class ProgramCard:
    program: ProgramRow
    courses: list[CourseRow] = field(default_factory=list)
    assumed_cycle: bool = False  # cykl nieznany — najnowszy w magazynie
    semester: int | None = None  # bieżący semestr osoby (przedmioty tego semestru)


def program_card(question: str, programs: Programs, found: Studies,
                 courses: list[CourseRow] | None = None, semester: int | None = None) -> ProgramCard | None:
    """Program z magazynu dla studiów z pytania albo profilu. Bez cyklu (brak profilu, pytanie go nie podaje) —
    najnowszy cykl w magazynie, wyraźnie podany na karcie; bez kierunku — nic."""
    if not found.name:
        return None
    assumed = False
    if not found.cycle:
        cycles = sorted({row.cycle for row in programs.find(found.name)})
        if not cycles:
            return None
        found, assumed = replace(found, cycle=cycles[-1]), True
    rows = programs_for(found, programs)
    if not rows:
        return None
    # Bez formy w pytaniu i profilu — studia stacjonarne (każdy kierunek je ma); bez stopnia — pierwszy znaleziony.
    row = next((row for row in rows if row.form == "stacjonarne"), rows[0])
    if semester:
        current = [course for course in row.courses_in(found.block) if course.semester == semester]
        return ProgramCard(row, current[:MAX_SEMESTER], assumed, semester)
    chosen = courses if courses is not None else matching_courses(question, row, exclude=found.name)
    if not chosen and asks_course_list(question):
        unique: dict[str, CourseRow] = {}
        for course in row.courses_in(found.block):
            unique.setdefault(course.name, course)
        if len(unique) <= MAX_LISTED:
            return ProgramCard(row, list(unique.values()), assumed)
    return ProgramCard(row, chosen[:MAX_COURSES], assumed)


def course_text(course: CourseRow) -> str:
    forms = [f"{label} {hours}" for label, hours in (("wykład", course.lecture), ("ćwiczenia", course.exercises),
                                                       ("laboratorium", course.laboratory),
                                                       ("projekt/seminarium", course.project)) if hours]
    block = f", blok: {course.block}" if course.block else ""
    return (f"„{course.name}” — semestr {course.semester}, {course.hours} godz. ({', '.join(forms) or 'bez godzin'}), "
            f"{course.ects:g} ECTS, {course.assessment}{block}")


def program_text(card: ProgramCard) -> str:
    """Wskazówka dla modelu z danymi programu (liczby z niej może podać odpowiedź)."""
    row = card.program
    parts = [f"{row.semesters} semestrów" if row.semesters else "", f"{row.ects} ECTS" if row.ects else "",
             f"{row.hours} godzin zajęć" if row.hours else "", f"tytuł zawodowy: {row.title}" if row.title else ""]
    if row.practice_hours or row.practice_ects or row.practice_semester:
        practice = ", ".join(part for part in (f"{row.practice_hours} godz." if row.practice_hours else "",
                                               f"{row.practice_ects:g} ECTS" if row.practice_ects else "",
                                               f"semestr {row.practice_semester}" if row.practice_semester else "")
                             if part)
        parts.append(f"praktyka zawodowa: {practice}")
    profile = f", profil {row.profile}" if row.profile else ""
    text = (f"Dane z programu studiów (to nie przepis z listy: nie wskazuj ich numerem przepisu, aplikacja pokaże je "
            f"na osobnej karcie „Program studiów”): {row.name}, studia {row.level}, {row.form}{profile}, cykl "
            f"kształcenia {row.cycle}, {row.faculty} ({row.resolution}): " + ", ".join(part for part in parts if part)
            + ".")
    if card.assumed_cycle:
        text += (f" Pytanie nie podaje rocznika — to program dla cyklu {row.cycle}; napisz, że dla innego rocznika "
                 "program może się różnić.")
    if card.semester:
        text += (f" Bieżący semestr osoby: {card.semester} (z profilu USOS albo z rocznika i kalendarza semestrów "
                 f"USOS). Przedmioty semestru {card.semester}: " + ("; ".join(course_text(course) for course in
                                                                     card.courses) or "brak w planie") + ".")
    elif card.courses:
        text += " Przedmioty z pytania: " + "; ".join(course_text(course) for course in card.courses) + "."
    if row.code == "SD":
        # Szkoła Doktorska: czas kształcenia, oceny i obowiązki określa regulamin — program tylko je uzupełnia
        # (ewaluacja: E002 „Ile semestrów trwa kształcenie w Szkole Doktorskiej?” — z cytatem § 14 ust. 1).
        return text + (" Zasady Szkoły Doktorskiej (czas kształcenia, ocena śródokresowa, obowiązki doktoranta) podawaj "
                       "z przepisów z listy z ich numerami; dane programu (przedmioty, godziny) uzupełniają odpowiedź.")
    return text + (" Jeśli te dane odpowiadają na pytanie, oprzyj na nich odpowiedź i nie dopisuj przepisów z listy, "
                   "które o nich nie mówią (np. wymagań dla innego profilu studiów). Gdy odpowiedź wynika tylko z tych "
                   "danych, zostaw listę przepisów pustą, a podstawę oznacz jako pełną.")
