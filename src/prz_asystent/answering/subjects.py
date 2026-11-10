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

from ..programs.match import (Studies, best_programme, expand_course_aliases, matching_courses, numbered_match,
                              programs_for, without_program)
from .hints import Hint
from ..studia.karta import SECTION_NAMES
from ..studia.store import CardRow, CourseRow, Hit, ProgramRow, Studia

# Co pytanie chce wiedzieć o przedmiocie → sekcje karty (pierwsza pasująca grupa wygrywa kolejnością w tekście).
INTENTS: list[tuple[str, re.Pattern[str], tuple[str, ...]]] = [
    ("prowadzący", re.compile(r"\bkoordynator\w*|\bprowadz(?:i|ą|ący|ącego|ącym|ąca|ące)\b|\bwykładow\w*"
                              r"|\bkto\s+(?:uczy|wykłada|prowadzi|ma\s+zajęcia)|\bkonsultacj\w*", re.I),
     ("prowadzacy",)),
    ("literatura", re.compile(r"\bliteratur\w*|\bpodręcznik\w*|\blektur\w*|\bksiąż\w*|\bbibliografi\w*", re.I),
     ("literatura",)),
    ("wymagania", re.compile(r"\bwymagani\w*\s+wstępn\w*|\bco\s+trzeba\s+(?:umieć|znać)\s+przed", re.I), ("wymagania",)),
    ("efekty", re.compile(r"\befekt\w*\s+uczenia", re.I), ("efekty",)),
    ("nakład", re.compile(r"\bnakład\w*\s+pracy|\bile\s+(?:czasu|godzin)\s+(?:nauki|pracy\s+własnej)", re.I),
     ("naklad",)),
    ("treści", re.compile(r"\btreści\b|\btemat\w*|\bczego\s+(?:się\s+)?uczy|\bo\s+czym\s+(?:jest|są)|\bczym\s+się\s+"
                          r"zajmuj|\bco\s+(?:jest|będzie)\s+na\b|\bzakres\w*\s+materiał", re.I), ("tresci", "cel")),
    ("zaliczenie", re.compile(r"\bzalicz\w*|\bzdać\b|\bzda(?:m|ję|nie)\b|\bocen\w*|\bkolokwi\w*|\begzamin\w*"
                              r"|\bwarunk\w*\s+zaliczeni|\bpunktacj\w*|\bobecnoś\w*|\bmateriał\w*\s+pomocnicz", re.I),
     ("ocenianie", "zadania")),
]
DEFAULT_SECTIONS = ("cel", "ocenianie", "prowadzacy")
# Pytanie przekrojowe: który przedmiot uczy danej rzeczy (wyszukiwanie w kartach programu).
_WHICH = re.compile(r"\bna\s+(?:jakim|którym|jakich|których)\s+przedmio\w*|\b(?:jaki|który|które|jakie)\s+przedmio\w*"
                    r"|\bw\s+ramach\s+(?:jakiego|którego)\s+przedmiotu", re.I)
_TRIGGER = re.compile(r"\bprzedmio\w*|\bkart\w*\s+przedmiotu|\bsylabus\w*|\bzajęci\w*\s+z\b", re.I)
# Słowa pytania o przedmiot, które nie są nazwą ani treścią przedmiotu.
_ASKING = {"przed", "zajęć", "zajęc", "koord", "prowa", "wykła", "konsu", "liter", "podrę", "lektu", "książ", "bibli",
           "wymag", "wstęp", "efekt", "uczen", "nakła", "pracy", "treśc", "temat", "uczy", "czego", "czym", "zajmu",
           "zalic", "zdać", "ocena", "oceny", "ocen", "kolok", "egzam", "warun", "punkt", "obecn", "mater", "pomoc",
           "karta", "karty", "sylab", "jakim", "który", "którym", "jakie", "jaki", "które", "ramac", "kto", "jest",
           "będzi", "trzeb", "umieć", "znać", "musz", "mogę", "można", "chcę", "zakre", "którą", "jaką", "studi",
           "kieru", "semes", "godzi", "ects", "dużo", "ile"}
MAX_CARDS = 2
SECTION_LIMIT = 1600


def asks_course(question: str) -> bool:
    """Pytanie o przedmiot: o jego zaliczenie, prowadzącego, literaturę, treści… albo który przedmiot czegoś uczy.
    Przedmioty maturalne i rekrutacja to nie przedmioty planu studiów."""
    if re.search(r"\bmatur\w*|\brekrutac\w*|\bkandyd\w*", question, re.IGNORECASE):
        return False
    return bool(_WHICH.search(question) or _TRIGGER.search(question)
                or any(pattern.search(question) for _, pattern, _ in INTENTS))


def wanted_sections(question: str) -> tuple[list[str], list[str]]:
    """(sekcje karty, nazwy intencji) dla pytania; bez wskazówki — cel, ocenianie i prowadzący."""
    found: list[tuple[int, str, tuple[str, ...]]] = []
    for name, pattern, sections in INTENTS:
        match = pattern.search(question)
        if match:
            found.append((match.start(), name, sections))
    if not found:
        return list(DEFAULT_SECTIONS), []
    sections: list[str] = []
    for _, _, keys in sorted(found):
        sections += [key for key in keys if key not in sections]
    return sections, [name for _, name, _ in sorted(found)]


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


# Przedmiot wybrany przyciskiem pod dopytaniem: „(przedmiot: „Matematyka dyskretna”)”.
_CHOSEN = re.compile(r"\bprzedmio\w*:?\s*[„\"]([^”\"]+)[”\"]", re.IGNORECASE)
MAX_AMBIGUOUS = 8


def _base(name: str) -> str:
    """Nazwa bez numeru części („Fizyka 2”, „Analiza matematyczna II” → „fizyka”, „analiza matematyczna”)."""
    return re.sub(r"\s+(?:\d+|I{1,3}|IV|V|VI)$", "", name.strip()).lower()


def _covered(question: str, course: CourseRow, exclude: str | None) -> bool:
    """Wszystkie wyrazy nazwy przedmiotu (od 3 liter, bez numerów) są w pytaniu — pytanie wskazuje ten przedmiot."""
    asked = {word[:5] for word in _content_words(question, exclude)}
    asked |= {word for word in re.findall(r"\b[A-ZĄĆĘŁŃÓŚŹŻ]{2,4}\b", question)}  # skróty („AI”, „IoT”)
    own = {word[:5] for word in re.findall(r"[^\W\d_]{3,}", course.name.lower())} - {"oraz", "dla", "the", "and"}
    acronyms = set(re.findall(r"\b[A-ZĄĆĘŁŃÓŚŹŻ][A-Za-z]{0,3}[A-Z]\b|\b[A-Z]{2}\b", course.name))
    return bool(own) and acronyms <= asked and all(any(word.startswith(other) or other.startswith(word)
                                                       for other in asked if len(other) >= 3) for word in own)


def ambiguous_courses(question: str, program: ProgramRow, block: str | None, exclude: str | None) -> list[CourseRow]:
    """Różne przedmioty programu pasujące do pytania, z których żadnego pytanie nie wskazuje w całości („jak zaliczyć
    matematykę?” na informatyce: „Analiza matematyczna i algebra liniowa”, „Matematyka dyskretna”); części jednego
    przedmiotu („Fizyka 1”, „Fizyka 2”) to nie niejednoznaczność. Puste — pytanie wskazuje jeden przedmiot."""
    own = program.courses_in(block)
    expanded = expand_course_aliases(without_program(question, exclude), own)
    candidates = matching_courses(question, replace(program, courses=own), exclude=exclude, single_limit=None)
    if not candidates or numbered_match(question, candidates):
        return []
    # Kandydat zawiera wszystkie słowa treści pytania („historię architektury” — „Historia architektury polskiej”),
    # a nie tylko jedno ogólne („rysunek techniczny” — „Czynnik ludzki w technice” to nie wybór, tylko brak przedmiotu).
    asked = {word[:5] for word in _content_words(expanded, exclude)}
    candidates = [course for course in candidates
                  if all(any(word.startswith(stem) or stem.startswith(word)
                             for word in {own_word[:5] for own_word in re.findall(r"[^\W\d_]{3,}", course.name.lower())})
                         for stem in asked)]
    if not candidates:
        return []
    covered = [course for course in candidates if _covered(expanded, course, exclude)]
    chosen = covered or candidates
    if len({_base(course.name) for course in chosen}) < 2:
        return []
    unique: dict[str, CourseRow] = {}
    for course in sorted(chosen, key=lambda course: (course.semester, course.name)):
        unique.setdefault(course.name, course)
    return list(unique.values())[:MAX_AMBIGUOUS]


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


def subject_cards(question: str, store: Studia, found: Studies, fetch: bool = True,
                  courses: list[CourseRow] | None = None, intents: list[str] | None = None) -> Subjects | None:
    """Karty przedmiotów dla pytania; None, gdy pytanie nie dotyczy przedmiotu z programu. `courses`, `intents`:
    przedmioty i sekcje wskazane w rozmowie (resolver: „ten pierwszy”, przycisk) — bez dopasowania po słowach.
    Pytanie o jeden przedmiot (zaliczenie, literatura, prowadzący) bierze kartę rocznika: kartę pożyczoną z innego
    cyklu magazyn pobiera wtedy w locie (`Studia.card(..., people=True)`)."""
    if courses is not None:
        return _given_cards(store, found, courses, intents or [], fetch)
    if not asks_course(question) or not found.name:
        return None
    if not found.cycle:
        cycles = sorted({row.cycle for row in store.find(found.name, code=found.code)})
        if not cycles:
            return None
        found = replace(found, cycle=cycles[-1])
    program = _program(store, found)
    if program is None:
        return None
    sections, intents = wanted_sections(question)
    courses = program.courses_in(found.block)
    result = Subjects(intents=intents, program=program)
    if _WHICH.search(question):
        words = _content_words(question, found.name)
        hits: list[Hit] = store.search(words, courses, program.cycle, limit=3) if words else []
        by_mk = {course.mk: course for course in courses if course.mk}
        for hit in hits:
            course = by_mk.get(hit.mk)
            if course is not None:
                result.cards.append(SubjectCard(program, course, store.card(hit.mk, program.cycle, fetch=False),
                                                ["cel", "tresci"], hit.snippet))
        result.searched = True
        return result if result.cards else None
    def strong_matches(candidate: ProgramRow) -> list[CourseRow]:
        own = candidate.courses_in(found.block)
        # Nazwy potoczne ze słownika („bazki”, „AiSD”) zamienione na nazwy z planu — także do kontroli pewności.
        expanded = expand_course_aliases(without_program(question, found.name), own)
        return [course for course in matching_courses(question, replace(candidate, courses=own), exclude=found.name)
                if _strong(expanded, course, found.name)]

    if chosen := _CHOSEN.search(question):
        # Przedmiot wybrany przyciskiem — dokładnie ta nazwa z planu.
        wanted = chosen.group(1).strip().lower()
        picked = [course for course in courses if course.name.lower() == wanted]
        if picked:
            for course in picked[:1]:
                card = store.card(course.mk, program.cycle, course.card_format, fetch=fetch) if course.mk else None
                result.cards.append(SubjectCard(program, course, card, sections))
            return result
    matched = strong_matches(program)
    if not found.level and not numbered_match(question, matched):
        # Bez stopnia w pytaniu: program kierunku, w którego planie jest przedmiot („fizyka 1 na MiBM” — I stopień,
        # a nie II z „Fizyką współczesną”).
        best = best_programme(question, programs_for(found, store), strong_matches)
        if best is not None and (not matched or numbered_match(question, best[1])):
            program, matched = best
            result.program = program
    if many := ambiguous_courses(question, program, found.block, found.name):
        # Kilka różnych przedmiotów pasuje do słowa z pytania: dopytanie zamiast zgadywania (answering/clarify.py).
        result.ambiguous = [(course.name, course.semester) for course in many]
        result.ambiguous_rows = list(many)
        return result
    if not matched:
        return None
    unique: dict[str, CourseRow] = {}
    for course in matched:
        unique.setdefault(course.mk or course.name, course)
    people = len(unique) == 1  # jeden przedmiot: karta rocznika (osoby i zasady z właściwej strony KRK)
    for course in list(unique.values())[:MAX_CARDS]:
        card = store.card(course.mk, program.cycle, course.card_format, fetch=fetch, people=people) \
            if course.mk else None
        result.cards.append(SubjectCard(program, course, card, sections))
    return result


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
    for name, _, keys in INTENTS:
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


def _strong(question: str, course: CourseRow, exclude: str | None) -> bool:
    """Dopasowanie po nazwie wystarczająco pewne na kartę: co najmniej połowa wyrazów nazwy przedmiotu w pytaniu
    albo dwa wspólne wyrazy (pojedyncze słowa intencji — „egzamin”, „prowadzący” — się nie liczą)."""
    asked = {word[:5] for word in _content_words(question, exclude)}
    own = {word[:5] for word in re.findall(r"[^\W\d_]{3,}", course.name.lower()) if len(word) >= 3}
    own -= {"oraz", "dla", "the", "and"}
    if not own:
        return False
    common = {word for word in own if any(word.startswith(other) or other.startswith(word) for other in asked
                                          if len(other) >= 3)}
    return len(common) >= 2 or len(common) / len(own) >= 0.5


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
