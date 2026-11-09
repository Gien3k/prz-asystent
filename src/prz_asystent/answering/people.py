"""Karta „Prowadzący”: koordynatorzy i prowadzący z kart przedmiotów KRK (tabela `prowadzacy` magazynu studiów).

Dwa rodzaje pytań:
- o osobę — „Jakie przedmioty prowadzi dr Strzałka?”, „Czego uczy prof. Górnicki?”: nazwisko z pytania dopasowane
  w odmianie („dr Strzałki”, „prof. Górnickiego”) do osób z kart, lista przedmiotów z rolą, kierunkami i semestrami;
- o przedmiot bez znanego kierunku — „Kto prowadzi historię matematyki?”: karty o tej nazwie ze wszystkich kierunków
  (z kierunkiem z pytania albo profilu odpowiada karta „Karta przedmiotu” z answering/subjects.py).

Dane z kart to nie przepis: model dostaje je jako wskazówkę, a aplikacja pokazuje osobną kartę.
"""

from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass, field
from datetime import date

from ..programs.match import Studies, without_program, without_study_period
from ..studia import osoby
from ..studia.store import ProgramRow, Studia, _connect
from .hints import Hint

# Pytanie o zajęcia osoby: „jakie przedmioty prowadzi dr X”, „czego uczy prof. X”, „z czym ma zajęcia mgr X”,
# „zajęcia dr X”, „kim jest dr X i co prowadzi”.
_PERSON_ASK = re.compile(r"\b(?:jakie|które|co|czego|z\s+czym|jakich|ile)\b[^?]{0,60}?\b(?:prowadzi|uczy|wykłada"
                         r"|koordynuje|ma\s+zajęcia|ma\s+przedmiot)\w*|\b(?:zajęcia|przedmioty|kursy)\s+(?:z\s+|u\s+)?"
                         r"(?:dr|prof|mgr|doc)\b|\b(?:jakie|które)\s+(?:zajęcia|przedmioty)\s+(?:ma|prowadzi|uczy)\b",
                         re.IGNORECASE)
# „Kto prowadzi …?”, „kto jest koordynatorem …?”, „kto uczy …?”
_WHO = re.compile(r"\bkto\s+(?:prowadzi|uczy|wykłada|ma\s+zajęcia|jest\s+koordynator\w*|koordynuje)"
                  r"|\bkoordynator\w*\s+(?:przedmiotu\s+)?\w", re.IGNORECASE)
_TITLES = {"prof", "dr", "mgr", "hab", "inż", "doc", "lic", "arch"}
_TITLE = r"(?i:prof|dr|mgr|hab|inż|doc|lic|arch)\.?"
_CAPITAL = r"[A-ZĄĆĘŁŃÓŚŹŻ][a-ząćęłńóśźż]+(?:-[A-ZĄĆĘŁŃÓŚŹŻ][a-ząćęłńóśźż]+)?"
# Wyrazy z wielkiej litery, które nie są nazwiskami (początek zdania, skróty, nazwy uczelni i wydziałów).
_NOT_NAMES = {"jakie", "które", "kto", "co", "czego", "czy", "jaki", "jaka", "ile", "gdzie", "kiedy", "jak", "prz",
              "politechnika", "politechniki", "rzeszowska", "rzeszowskiej", "wydział", "wydziału", "katedra",
              "zakład", "pan", "pani", "pana", "panią", "panem", "doktor", "doktora", "profesor", "profesora",
              "magister", "na", "w", "z", "u", "a", "i", "oraz", "albo", "proszę", "podaj", "powiedz"}
MAX_PEOPLE = 3
MAX_COURSES = 25


@dataclass
class Taught:
    """Przedmiot osoby: nazwa z karty, role (koordynator, prowadzący), kierunki z planów i semestry."""

    name: str
    roles: list[str] = field(default_factory=list)
    programmes: list[str] = field(default_factory=list)
    semesters: list[int] = field(default_factory=list)
    cycles: list[str] = field(default_factory=list)
    mine: bool = False  # na kierunku osoby pytającej
    now: bool = False  # w bieżącym semestrze kalendarza któregoś rocznika (semestr planu = semestr rocznika)


@dataclass
class PersonCourses:
    name: str  # imię i nazwisko
    full: str  # z tytułami, jak na karcie
    courses: list[Taught] = field(default_factory=list)


@dataclass
class CourseTeachers:
    """Kto prowadzi przedmiot (kierunek nieznany): karta z kierunkiem, koordynator i prowadzący."""

    name: str
    programme: str
    cycle: str
    coordinators: list[str] = field(default_factory=list)
    teachers: list[str] = field(default_factory=list)  # „semestr 2: mgr inż. Joanna Rysz”


@dataclass
class TeachersCard:
    asked: list[str] = field(default_factory=list)  # nazwiska z pytania
    people: list[PersonCourses] = field(default_factory=list)
    courses: list[CourseTeachers] = field(default_factory=list)
    term: str | None = None  # „Semestr zimowy 2026/27” — pytanie o zajęcia w bieżącym semestrze (lista zawężona)


def asks_person_courses(question: str) -> bool:
    return bool(_PERSON_ASK.search(question))


_NOW = re.compile(r"\bw\s+(?:tym|bieżącym|obecnym)\s+semestrze|\bteraz\b|\bobecnie\b|\baktualnie\b", re.IGNORECASE)


def asks_who_teaches(question: str) -> bool:
    return bool(_WHO.search(question))


def asked_names(question: str) -> list[str]:
    """Wyrazy z pytania, które mogą być imieniem albo nazwiskiem: po tytule („dr hab. Strzałki”) i inne wyrazy
    z wielkiej litery poza początkiem zdania i wyrazami pytania."""
    found: list[str] = []
    for match in re.finditer(rf"(?:{_TITLE}\s+)+((?:{_CAPITAL}\s*){{1,3}})", question):
        found += re.findall(_CAPITAL, match.group(1))
    sentences = re.split(r"(?<=[.?!])\s+", question.strip())
    for sentence in sentences:
        words = list(re.finditer(_CAPITAL, sentence))
        for match in words:
            if match.start() == 0 and match.group() not in found:
                continue  # pierwszy wyraz zdania („Jakie…”) — chyba że po tytule
            found.append(match.group())
    names = []
    for word in found:
        if word.lower() not in _NOT_NAMES and word.lower() not in _TITLES and word not in names:
            names.append(word)
    return names


def _people(question: str, store: Studia) -> tuple[list[str], list[tuple[str, str, str]]]:
    """Osoby z kart pasujące do nazwisk z pytania; przy kilku osobach o tym nazwisku — zawężenie imieniem."""
    words = asked_names(question)
    if not words:
        return words, []
    matched = [(first, last, full) for first, last, full in store.people()
               if any(osoby.same_surname(word, last) for word in words)]
    with_first = [(first, last, full) for first, last, full in matched
                  if any(osoby.fold(osoby.stem(word)) == osoby.fold(osoby.stem(first)) for word in words)]
    matched = with_first or matched
    # Tytuł z pytania („dr hab. Strzałka”, „prof. Górnicki”, „mgr Rysz”) zawęża osoby o tym samym nazwisku.
    titles = [title for title, pattern in (("dr hab", r"\bdr\s+hab\b"), ("prof", r"\bprof\b"), ("mgr", r"\bmgr\b"),
                                           ("dr", r"\bdr\b(?!\s+hab)")) if re.search(pattern, question, re.IGNORECASE)]
    if titles and len(matched) > 1:
        titled = [person for person in matched
                  if all(re.search(rf"\b{re.escape(title)}\b", person[2], re.IGNORECASE) for title in titles)]
        matched = titled or matched
    return words, matched


def _programme_label(row: ProgramRow) -> str:
    level = {"pierwszego stopnia": "I st.", "drugiego stopnia": "II st."}.get(row.level, row.level)
    return f"{row.name} ({level}, {row.form})"


def _merged(labels: list[str]) -> list[str]:
    """„Informatyka (I st., stacjonarne)”, „Informatyka (I st., niestacjonarne)” → „Informatyka (I st., stacjonarne
    i niestacjonarne)”."""
    forms: dict[tuple[str, str], list[str]] = {}
    for label in labels:
        match = re.match(r"^(.*) \((.*?), (.*)\)$", label)
        key, form = ((match.group(1), match.group(2)), match.group(3)) if match else ((label, ""), "")
        forms.setdefault(key, [])
        if form and form not in forms[key]:
            forms[key].append(form)
    return [f"{name} ({level}, {' i '.join(found)})" if found else name for (name, level), found in forms.items()]


def teachers_card(question: str, store: Studia, found: Studies | None = None,
                  day: date | None = None) -> TeachersCard | None:
    """Karta „Prowadzący” dla pytania o zajęcia osoby; None — pytanie nie o to albo nikt nie pasuje. „W tym
    semestrze” (z dniem `day`): tylko przedmioty, które w bieżącym semestrze kalendarza ma któryś rocznik (semestr
    planu równy semestrowi rocznika; II stopień od lata — jak w planie semestru osoby)."""
    if not asks_person_courses(question) or not getattr(store, "rows", None):
        return None
    words, people = _people(question, store)
    if not people:
        return None
    card = TeachersCard(asked=words)
    now = day is not None and bool(_NOW.search(question)) and hasattr(store, "semester_of")
    if now:
        term = store.current_term(day)
        card.term = term.name if term is not None else None
    current: dict[tuple[str, int], int | None] = {}  # (cykl, lato) → semestr rocznika w dniu `day`
    mine = found.name if found is not None else None
    by_mk: dict[tuple[str, str], list[ProgramRow]] = {}
    for row in store.rows:
        for course in row.courses:
            if course.mk:
                by_mk.setdefault((course.mk, row.cycle), []).append(row)
    for first, last, full in people[:MAX_PEOPLE]:
        taught: dict[str, Taught] = {}
        for mk, cycle, role, semester, name in store.taught_by(first, last):
            item = taught.setdefault(name, Taught(name))
            if role not in item.roles:
                item.roles.append(role)
            if cycle not in item.cycles:
                item.cycles.append(cycle)
            for row in by_mk.get((mk, cycle), []):
                label = _programme_label(row)
                if label not in item.programmes:
                    item.programmes.append(label)
                item.mine = item.mine or (mine is not None and row.name == mine)
                if now:
                    key = (row.cycle, int(row.summer_start))
                    if key not in current:
                        current[key] = store.semester_of(row.cycle, day, summer=row.summer_start)
                for course in row.courses:
                    if course.mk == mk and course.semester not in item.semesters:
                        item.semesters.append(course.semester)
                    if now and course.mk == mk and course.semester == current[(row.cycle, int(row.summer_start))]:
                        item.now = True
            if semester and semester not in item.semesters:
                item.semesters.append(semester)
        for item in taught.values():
            item.programmes = _merged(item.programmes)
        courses = sorted((item for item in taught.values() if item.now or not now),
                         key=lambda item: (not item.mine, item.name))
        card.people.append(PersonCourses(f"{first} {last}", full, courses[:MAX_COURSES]))
    return card


def course_teachers_card(question: str, store: Studia, found: Studies | None = None) -> TeachersCard | None:
    """Kto prowadzi przedmiot, gdy kierunek jest nieznany: karty o nazwie z pytania (wszystkie wyrazy nazwy) w
    najnowszym cyklu każdego kierunku."""
    if not asks_who_teaches(question) or not store.path.exists():
        return None
    text = without_study_period(without_program(question, found.name if found else None))
    text = re.sub(r"\bkto\s+(?:prowadzi|uczy|wykłada|ma\s+zajęcia|jest\s+koordynator\w*|koordynuje)\b|\bkoordynator\w*"
                  r"|\bprzedmio\w*|\bzajęci\w*|\bna\s+kierunku\b", " ", text, flags=re.IGNORECASE)
    words = [word for word in re.findall(r"[^\W\d_]{4,}", text.lower())]
    if not words:
        return None
    terms = " AND ".join(f'nazwa : "{word[:6]}"*' for word in words)
    db = _connect(store.path)
    try:
        rows = db.execute(f"SELECT DISTINCT k.mk, k.cykl, k.nazwa FROM karty_fts f JOIN karty k ON k.mk = f.mk "
                          f"AND k.zrodlo_cykl = f.cykl WHERE karty_fts MATCH ? ORDER BY k.cykl DESC LIMIT 60",
                          (terms,)).fetchall()
        card = TeachersCard()
        seen: set[tuple[str, str]] = set()
        # Najpierw karty o nazwie dokładnie z pytania („Bazy danych”, wariant „… - Historia matematyki”), a gdy są —
        # tylko one (bez „Technologie internetowe i bazy danych”).
        asked = {word[:5] for word in words}

        def exact(name: str) -> bool:
            own = re.split(r"\s+[-–:]\s+|:\s*", name)[-1]
            return {word[:5] for word in re.findall(r"[^\W\d_]{4,}", own.lower())} == asked

        if any(exact(name) for _, _, name in rows):
            rows = [row for row in rows if exact(row[2])]
        for mk, cycle, name in rows:
            # Nazwa karty z wszystkimi wyrazami pytania i nie dłuższa niż dwa razy (nie „… historia … w matematyce”).
            if len(re.findall(r"\w+", name)) > 2 * len(words) + 2:
                continue
            programmes = store.programmes_of(mk, cycle)
            label = _programme_label(programmes[0]) if programmes else "kierunek nieznany"
            if (name, label) in seen:
                continue
            seen.add((name, label))
            people = db.execute("SELECT rola, osoba, semestr FROM prowadzacy WHERE mk = ? AND cykl = ? ORDER BY rowid",
                                (mk, cycle)).fetchall()
            card.courses.append(CourseTeachers(
                name, label, cycle, [full for role, full, _ in people if role == osoby.COORDINATOR],
                [f"semestr {semester}: {full}" if semester else full for role, full, semester in people
                 if role == osoby.TEACHER]))
            if len(card.courses) >= 6:
                break
    except sqlite3.Error:
        return None
    finally:
        db.close()
    return card if card.courses else None


TEACHERS_INSTRUCTION = (
    "Jeśli te dane odpowiadają na pytanie, oprzyj na nich odpowiedź (imiona, nazwiska i tytuły dokładnie jak w danych, "
    "nazwy przedmiotów jak w kartach) i nie dopisuj przepisów z listy. Gdy pasuje kilka osób o tym samym nazwisku, "
    "wymień je i poproś o imię. Gdy odpowiedź wynika tylko z tych danych, zostaw listę przepisów pustą, a podstawę "
    "oznacz jako pełną.")


def teachers_data(card: TeachersCard) -> str:
    lines = ["Dane z kart przedmiotów w KRK — koordynatorzy i prowadzący (to nie przepis z listy: nie wskazuj ich "
             "numerem przepisu; aplikacja pokaże osobną kartę „Prowadzący”)."]
    if card.term:
        lines.append(f"Pytanie o bieżący semestr ({card.term}): lista obejmuje tylko przedmioty, które w tym semestrze "
                     "mają roczniki według planów studiów; pusta lista — w tym semestrze osoba nie ma zajęć w planach.")
    if card.people and len(card.people) > 1:
        lines.append(f"Nazwisko z pytania pasuje do {len(card.people)} osób:")
    for person in card.people:
        lines.append(f"{person.full} — przedmioty z kart ({len(person.courses)}):")
        for item in person.courses:
            roles = " i ".join(item.roles)
            where = "; ".join(item.programmes[:3]) or "kierunek nieznany"
            semesters = ", ".join(str(number) for number in sorted(item.semesters))
            lines.append(f"- „{item.name}” — {roles}; {where}" + (f"; semestr {semesters}" if semesters else "")
                         + f"; cykle {', '.join(sorted(item.cycles))}")
    for course in card.courses:
        people = []
        if course.coordinators:
            people.append("koordynator: " + ", ".join(course.coordinators))
        if course.teachers:
            people.append("prowadzący: " + "; ".join(course.teachers))
        lines.append(f"- „{course.name}” — {course.programme}, cykl {course.cycle}: "
                     + ("; ".join(people) or "karta nie podaje osób"))
    if card.courses:
        lines.append("Pytanie nie wskazuje kierunku: jeśli przedmiot o tej nazwie jest na kilku kierunkach, podaj osoby "
                     "dla każdego i zaznacz, że dla Twojego kierunku mogą być inne.")
    return "\n".join(lines)


def teachers_hint(card: TeachersCard) -> Hint:
    return Hint("prowadzacy", teachers_data(card) + "\n" + TEACHERS_INSTRUCTION, 0)
