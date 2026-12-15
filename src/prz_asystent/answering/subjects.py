"""Karta „Karta przedmiotu”: pytania o przedmiot z planu studiów — zaliczenie i ocenianie, egzamin, literatura,
koordynator i prowadzący, wymagania wstępne, treści, efekty, nakład pracy — oraz pytania przekrojowe („na którym
przedmiocie są sieci neuronowe?”).

Program bierzemy z pytania albo profilu (z blokiem/specjalnością), przedmiot dopasowujemy po nazwie w planie, a kartę
czytamy z magazynu studiów (albo pobieramy w locie z KRK). Karta to nie przepis: model dostaje jej sekcje jako
wskazówkę, a aplikacja pokazuje osobną kartę z odnośnikiem do KRK.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace

from ..programs.match import Studies, programs_for, without_program
from .hints import Hint
from ..studia.karta import SECTION_NAMES
from ..studia.store import CardRow, CourseRow, ProgramRow, Studia

DEFAULT_SECTIONS = ("cel", "ocenianie", "prowadzacy")
# Słowa pytania o przedmiot, które nie są nazwą ani treścią przedmiotu.
_ASKING = {"przed", "zajęć", "zajęc", "koord", "prowa", "wykła", "konsu", "liter", "podrę", "lektu", "książ", "bibli",
           "wymag", "wstęp", "efekt", "uczen", "nakła", "pracy", "treśc", "temat", "uczy", "czego", "czym", "zajmu",
           "zalic", "zdać", "ocena", "oceny", "ocen", "kolok", "egzam", "warun", "punkt", "obecn", "mater", "pomoc",
           "karta", "karty", "sylab", "jakim", "który", "którym", "jakie", "jaki", "które", "ramac", "kto", "jest",
           "będzi", "trzeb", "umieć", "znać", "musz", "mogę", "można", "chcę", "zakre", "którą", "jaką", "studi",
           "kieru", "semes", "godzi", "ects", "dużo", "ile"}
MAX_CARDS = 2
SECTION_LIMIT = 1600


@dataclass
class SubjectCard:
    """Przedmiot z planu i jego karta (albo brak karty — wtedy same dane z planu)."""

    program: ProgramRow
    course: CourseRow
    card: CardRow | None
    sections: list[str]
    snippet: str | None = None  # fragment z wyszukiwania (pytanie przekrojowe)


@dataclass
class Subjects:
    cards: list[SubjectCard] = field(default_factory=list)
    intents: list[str] = field(default_factory=list)
    searched: bool = False  # pytanie przekrojowe (wyszukiwanie w kartach programu)
    program: ProgramRow | None = None
    ambiguous: list[tuple[str, int]] = field(default_factory=list)  # kilka różnych przedmiotów pasuje (nazwa, semestr)
    ambiguous_rows: list[CourseRow] = field(default_factory=list)  # te same przedmioty (do przycisków z kluczem)


def _content_words(question: str, exclude: str | None) -> list[str]:
    text = without_program(question, exclude)
    words = []
    for word in re.findall(r"[^\W\d_]{4,}", text.lower()):
        if word[:5] in _ASKING or word in _ASKING or word[:4] in _ASKING:
            continue
        words.append(word)
    return words


def _program(store: Studia, found: Studies) -> ProgramRow | None:
    rows = programs_for(found, store)
    if not rows:
        return None
    return next((row for row in rows if row.form == "stacjonarne"), rows[0])


# Sekcje karty dla części, o którą pyta operacja „przedmiot” (aspekt) albo „kto_prowadzi”.
SECTIONS_OF = {"prowadzący": ("prowadzacy",), "literatura": ("literatura",), "wymagania": ("wymagania",),
               "efekty": ("efekty",), "nakład": ("naklad",), "treści": ("tresci", "cel"),
               "zaliczenie": ("ocenianie", "zadania")}


def subject_cards(question: str, store: Studia, found: Studies, fetch: bool = True,
                  courses: list[CourseRow] | None = None, intents: list[str] | None = None) -> Subjects | None:
    """Karty przedmiotów wskazanych przez operację rozmowy (`courses` z linkera albo z odwołania, `intents` — części
    karty): program z ramy, w którym jest przedmiot. Pytanie o jeden przedmiot bierze kartę rocznika — kartę pożyczoną
    z innego cyklu magazyn pobiera wtedy w locie (`Studia.card(..., people=True)`). `question` zostaje dla zgodności;
    przedmiotu po słowach pytania karta już nie szuka (rozumie model, łączy linker)."""
    if courses is None:
        return None
    return _given_cards(store, found, courses, intents or [], fetch)


def _given_cards(store: Studia, found: Studies, courses: list[CourseRow], intents: list[str],
                 fetch: bool) -> Subjects | None:
    """Karty przedmiotów wskazanych w rozmowie: program z ramy, w którym jest przedmiot (po mk albo nazwie)."""
    if not courses:
        return None
    if not found.cycle and found.name:
        cycles = sorted({row.cycle for row in store.find(found.name, code=found.code)})
        found = replace(found, cycle=cycles[-1]) if cycles else found
    rows = programs_for(found, store) if found.name else []
    sections: list[str] = []
    for name, keys in SECTIONS_OF.items():
        if name in intents:
            sections += [key for key in keys if key not in sections]
    result = Subjects(intents=list(intents), program=None)
    people = len(courses) == 1
    for course in courses[:MAX_CARDS]:
        program = next((row for row in rows if any(own is course or (own.mk and own.mk == course.mk)
                                                   or own.name == course.name for own in row.courses)), None)
        if program is None:
            program = next((row for row in store.rows if any(own is course for own in row.courses)), None)
        if program is None:
            continue
        own = next((item for item in program.courses if item is course or (item.mk and item.mk == course.mk)),
                   course)
        card = store.card(own.mk, program.cycle, own.card_format, fetch=fetch, people=people) if own.mk else None
        result.cards.append(SubjectCard(program, own, card, sections or list(DEFAULT_SECTIONS)))
        result.program = result.program or program
    return result if result.cards else None


def _hours(course: CourseRow) -> str:
    parts = [f"{label} {hours}" for label, hours in (("wykład", course.lecture), ("ćwiczenia", course.exercises),
                                                       ("laboratorium", course.laboratory),
                                                       ("projekt/seminarium", course.project)) if hours]
    return f"{course.hours} godz. ({', '.join(parts) or 'bez godzin'})"


SUBJECT_INSTRUCTION = (
    "Jeśli te dane odpowiadają na pytanie, oprzyj na nich odpowiedź (nazwiska, formy zaliczenia, tytuły książek, "
    "semestr z planu studiów — dokładnie jak w karcie) i nie dopisuj przepisów z listy, które o nich nie mówią. Nie "
    "dodawaj zasad z regulaminu studiów (terminy egzaminów, poprawki, wgląd do prac), których nie ma w karcie — chyba "
    "że cytujesz je z przepisu z listy z jego numerem. Gdy odpowiedź wynika tylko z karty, zostaw listę przepisów "
    "pustą, a podstawę oznacz jako pełną.")


def subject_text(subjects: Subjects) -> str:
    """Wskazówka dla modelu: dane z planu i wybrane sekcje kart (bez numeru przepisu) i polecenie, jak ich użyć."""
    return subject_data(subjects) + "\n" + SUBJECT_INSTRUCTION


def subject_hint(subjects: Subjects) -> Hint:
    """Wskazówka „przedmiot”: kontrola zasad regulaminowych porównuje odpowiedź z samymi danymi karty — polecenie
    wymienia „poprawki” i „wgląd do prac”, więc z nim każda taka zasada wyglądałaby na podaną w karcie."""
    return Hint("przedmiot", subject_text(subjects), 0, basis=subject_data(subjects))


def subject_data(subjects: Subjects) -> str:
    """Dane z planu studiów i wybrane sekcje kart przedmiotów."""
    lines = ["Dane z karty przedmiotu w KRK (to nie przepis z listy: nie wskazuj ich numerem przepisu; aplikacja pokaże "
             "osobną kartę „Karta przedmiotu” z odnośnikiem do KRK)."]
    if subjects.searched:
        lines.append("Pytanie: który przedmiot programu tego dotyczy — wyniki wyszukiwania w kartach przedmiotów "
                     "programu osoby (najlepiej pasujące najpierw):")
    for item in subjects.cards:
        course, program, card = item.course, item.program, item.card
        lines.append(f"„{course.name}” — {program.name}, studia {program.level}, {program.form}, cykl {program.cycle}; "
                     f"w planie studiów: semestr {course.semester}, {_hours(course)}, {course.ects:g} ECTS, "
                     f"{course.assessment}" + (f", blok: {course.block}" if course.block else "") + ".")
        if card is None:
            lines.append("Karty tego przedmiotu nie udało się pobrać z KRK — podaj dane z planu i napisz, że "
                         "szczegóły (zaliczenie, literatura, prowadzący) są w karcie przedmiotu w KRK.")
            continue
        if card.unit:
            lines.append(f"Jednostka prowadząca: {card.unit}.")
        if (card.language or "").startswith("angiel"):
            # Kierunki anglojęzyczne (Civil engineering, Clean Energy…): karta po angielsku, odpowiedź po polsku.
            lines.append("Karta jest po angielsku (zajęcia w języku angielskim): odpowiedz po polsku, nazwę przedmiotu "
                         "podaj w oryginale, a treść karty przetłumacz.")
        if item.snippet:
            lines.append(f"Dopasowany fragment karty: {item.snippet}")
        for section in item.sections:
            text = card.sections.get(section)
            if not text:
                continue
            if len(text) > SECTION_LIMIT:
                text = text[:SECTION_LIMIT].rsplit("\n", 1)[0] + "\n…"
            lines.append(f"[{SECTION_NAMES.get(section, section)}]\n{text}")
    return "\n".join(lines)
