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
from collections import Counter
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
                         r"(?:dr|prof|mgr|doc)\b|\b(?:jakie|które)\s+(?:zajęcia|przedmioty)\s+(?:ma|prowadzi|uczy)\b"
                         r"|\bkonsultacj\w*|\bdyżur\w*",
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
    mk: str | None = None  # karta przedmiotu (najnowszy cykl) — otwierana kliknięciem w aplikacji
    cycle: str | None = None
    now: bool = False  # w bieżącym semestrze kalendarza któregoś rocznika (semestr planu = semestr rocznika)


@dataclass
class PersonCourses:
    name: str  # imię i nazwisko
    full: str  # z tytułami, jak na karcie
    courses: list[Taught] = field(default_factory=list)
    count: int = 0  # wszystkie przedmioty w zakresie z pytania (lista na karcie ma najwyżej MAX_COURSES)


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
    term: str | None = None  # „semestr zimowy 2026/27” — pytanie o zajęcia w semestrze (lista zawężona)
    where: str | None = None  # „na kierunku Informatyka” — lista zawężona do kierunku (z pytania albo profilu)
    totals: dict[str, int] = field(default_factory=dict)  # osoba → liczba wszystkich przedmiotów w kartach
    in_terms: dict[str, dict[str, int]] = field(default_factory=dict)  # osoba → {semestr kalendarza: liczba}
    coverage: list[str] = field(default_factory=list)  # wydziały z niepełnymi kartami („WBMiL: 4471 z 4866”)
    ambiguous: list[tuple[str, str, str]] = field(default_factory=list)  # kilka osób o nazwisku z pytania
    consultations: list[str] = field(default_factory=list)  # godziny konsultacji albo strona z nimi (z kart)


def asks_person_courses(question: str) -> bool:
    return bool(_PERSON_ASK.search(question))


_NOW = re.compile(r"\bw\s+(?:tym|bieżącym|obecnym)\s+semestrze|\bteraz\b|\bobecnie\b|\baktualnie\b", re.IGNORECASE)
_WINTER = re.compile(r"\bzimow\w*", re.IGNORECASE)
_SUMMER = re.compile(r"\bletni\w*|\b(?:w\s+)?(?:przyszłym|następnym|kolejnym)\s+semestrze|\bw\s+lecie\b", re.IGNORECASE)
_MINE = re.compile(r"\bu\s+mnie\b|\bmo(?:im|jego|jej)\s+kierunk\w*|\bna\s+moich\s+studiach", re.IGNORECASE)
_OTHERS = re.compile(r"\binnych\s+kierunk\w*|\bpoza\s+moim\s+kierunk\w*|\bgdzie\s+jeszcze\b", re.IGNORECASE)
_ALL = re.compile(r"\bwe?\s+wszystkich\s+semestr\w*|\bw\s+całym\s+roku\b|\bogółem\b|\błącznie\b|\bw\s+ogóle\b"
                  r"|\bwszystkie\b|\bnic\s+więcej\b|\btylko\s+tyle\b|\bcoś\s+więcej\b|\bwięcej\b", re.IGNORECASE)
_ROMAN_NAME = {"I": "1", "II": "2", "III": "3", "IV": "4", "V": "5", "VI": "6", "VII": "7", "VIII": "8"}


_VARIANT = re.compile(r"\s*\((?:[A-ZĄĆĘŁŃÓŚŹŻ]{1,4}\d?)\)$")  # „(T)”, „(C)”, „(OZ)” — wariant tej samej karty


def course_key(name: str) -> str:
    """Nazwa przedmiotu do scalania: numeracja rzymska jak arabska („Sieci komputerowe II” = „Sieci komputerowe 2”),
    bez oznaczenia wariantu w nawiasie („(T)”, „(OZ)”), wielkości liter i nadmiarowych spacji."""
    name = re.sub(r"\b(VIII|VII|VI|IV|V|III|II|I)\b", lambda match: _ROMAN_NAME[match.group(1)], _VARIANT.sub("", name))
    return " ".join(name.lower().split())


def _arabic(name: str) -> str:
    """Nazwa do pokazania: numer arabski zamiast rzymskiego na końcu, bez oznaczenia wariantu w nawiasie."""
    return re.sub(r"(?<=\s)(VIII|VII|VI|IV|V|III|II|I)$", lambda match: _ROMAN_NAME[match.group(1)],
                  _VARIANT.sub("", name))


def teacher_phrase(question: str) -> str | None:
    """Osoba z pytania w jego brzmieniu („dr Kowalik”, „dr. hab. Strzałki”, „Paszkiewicz”)."""
    match = re.search(rf"(?:{_TITLE}\s+)+(?:{_CAPITAL}(?:\s+|$|(?=[?.,!]))){{1,3}}", question)
    if match:
        return match.group(0).strip()
    names = asked_names(question)
    return " ".join(names[:2]) if names else None


# Kontynuacja po pytaniu o prowadzącego: „to tylko tyle?”, „nie prowadzi nic więcej?”, „a w semestrze letnim co
# prowadzi?”, „a które z nich są u mnie na kierunku?”, „a na innych kierunkach?”, „a w całym roku?”.
_TEACHER_FOLLOW = re.compile(
    r"\btylko\s+tyle\b|\bnic\s+więcej\b|\bwięcej\b|\bco\s+jeszcze\b|\bjeszcze\s+coś\b|\bletni\w*|\bzimow\w*"
    r"|\bw\s+tym\s+semestrze\b|\bteraz\b|\bobecnie\b|\bw\s+całym\s+roku\b|\bwe?\s+wszystkich\b|\bogółem\b|\błącznie\b"
    r"|\bu\s+mnie\b|\bmoim\s+kierunk\w*|\binnych\s+kierunk\w*|\bgdzie\s+jeszcze\b|\bktóre\s+z\s+nich\b|\bz\s+tego\b"
    r"|\bw\s+(?:przyszłym|następnym|kolejnym)\s+semestrze\b|\bco\s+prowadzi\b|\bprowadzi\b", re.IGNORECASE)
_TIME_WORDS = (("w semestrze letnim", _SUMMER), ("w semestrze zimowym", _WINTER), ("w tym semestrze", _NOW),
               ("we wszystkich semestrach", _ALL))
_WHERE_WORDS = (("na moim kierunku", _MINE), ("na innych kierunkach", _OTHERS))


def follow_up_teacher(question: str, previous: list[str], store: Studia | None = None) -> str | None:
    """Krótka kontynuacja rozmowy o prowadzącym — pytanie o tę samą osobę z nowym zakresem („Jakie przedmioty prowadzi
    dr Kowalik w semestrze letnim?”); None — wiadomość nie jest taką kontynuacją. Zakres czasu bez nowego („a które
    z nich są u mnie na kierunku?”) — z poprzedniego pytania."""
    from ..programs.match import mentioned_programs, other_person

    text = question.strip()
    if len(text.split()) > 12 or not _TEACHER_FOLLOW.search(text) or asked_names(text):
        return None
    if other_person(text) or (store is not None and mentioned_programs(text, store)):
        return None  # nowy temat: zajęcia innej osoby albo kierunku
    if re.search(r"\bkto\b", text, re.IGNORECASE):
        return None  # „a kto prowadzi ten trzeci przedmiot?” — pytanie o przedmiot, nie o osobę z rozmowy
    for asked in reversed(previous[-4:]):
        if not asks_person_courses(asked):
            continue
        phrase = teacher_phrase(asked)
        if not phrase:
            continue
        time = next((words for words, pattern in _TIME_WORDS if pattern.search(text)), None)
        where = next((words for words, pattern in _WHERE_WORDS if pattern.search(text)), None)
        if time is None and (where is not None or re.search(r"\bz\s+nich\b|\bz\s+tego\b", text, re.IGNORECASE)):
            time = next((words for words, pattern in _TIME_WORDS[:3] if pattern.search(asked)), None)
        if where is None and time is not None and time != "we wszystkich semestrach":
            where = next((words for words, pattern in _WHERE_WORDS if pattern.search(asked)), None)
        scope = " ".join(part for part in (time or "we wszystkich semestrach", where) if part)
        return f"Jakie przedmioty prowadzi {phrase} {scope}?"
    return None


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


def _people(question: str, store: Studia) -> tuple[list[str], list[tuple[str, str, str]], bool]:
    """Osoby z kart pasujące do nazwisk z pytania; przy kilku osobach o tym nazwisku — zawężenie imieniem i tytułem.
    Trzeci element: czy imię albo tytuł z pytania zawęziły wybór (bez tego kilka osób to niejednoznaczność)."""
    words = asked_names(question)
    if not words:
        return words, [], False
    matched = [(first, last, full) for first, last, full in store.people()
               if any(osoby.same_surname(word, last) for word in words)]
    with_first = [(first, last, full) for first, last, full in matched
                  if any(osoby.fold(osoby.stem(word)) == osoby.fold(osoby.stem(first)) for word in words)]
    narrowed = bool(with_first) and len(with_first) < len(matched)
    matched = with_first or matched
    # Tytuł z pytania („dr hab. Strzałka”, „prof. Górnicki”, „mgr Rysz”) zawęża osoby o tym samym nazwisku.
    titles = [title for title, pattern in (("dr hab", r"\bdr\.?\s+hab\b"), ("prof", r"\bprof\b"), ("mgr", r"\bmgr\b"),
                                           ("dr", r"\bdr\b\.?(?!\s+hab)")) if re.search(pattern, question, re.IGNORECASE)]
    if titles and len(matched) > 1:
        titled = [person for person in matched
                  if all(re.search(rf"\b{re.escape(title)}\b", person[2], re.IGNORECASE) for title in titles)]
        narrowed = narrowed or (bool(titled) and len(titled) < len(matched))
        matched = titled or matched
    return words, matched, narrowed or len(matched) == 1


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


def _term(question: str, store: Studia, day: date | None) -> tuple[str, str] | None:
    """Semestr kalendarza z pytania: „w semestrze letnim” — letni bieżącego roku akademickiego, „zimowym” — zimowy,
    „w tym semestrze”, „teraz” — trwający; None — bez zawężenia (wszystkie semestry)."""
    if day is None or not hasattr(store, "term_of_year"):
        return None
    if _SUMMER.search(question):
        return store.term_of_year(day, "L")
    if _WINTER.search(question):
        return store.term_of_year(day, "Z")
    if _NOW.search(question):
        current = store.current_term(day)
        if current is not None and re.match(r"\d{4}/\d{2}-[ZL]$", current.id):
            return current.id, f"semestr {'zimowy' if current.id.endswith('Z') else 'letni'} {current.id[:7]}"
        return store.term_of_year(day, "Z" if day.month >= 10 or day.month <= 1 else "L")
    return None


def teachers_card(question: str, store: Studia, found: Studies | None = None,
                  day: date | None = None) -> TeachersCard | None:
    """Karta „Prowadzący” dla pytania o zajęcia osoby; None — pytanie nie o to albo nikt nie pasuje.

    Zakres czasu z pytania („w tym semestrze”, „w semestrze letnim”): tylko przedmioty, które w tym semestrze
    kalendarza ma któryś rocznik na którymkolwiek kierunku (semestr planu równy semestrowi rocznika; II stopień od lata
    — jak w planie semestru osoby), z kierunkami i semestrami tylko tych roczników. Kierunek z pytania („na kierunku
    MiBM”) albo „u mnie na kierunku” (profil) zawęża listę; „na innych kierunkach” — bez kierunku osoby pytającej.
    Przedmioty różniące się tylko numeracją rzymską i arabską („Sieci komputerowe II” i „2”) są jednym wierszem.
    Liczby przedmiotów (wszystkie, w semestrze zimowym i letnim) i niepełne karty wydziałów są w karcie zawsze."""
    from ..programs.match import asked_level, mentioned_programs

    if not asks_person_courses(question) or not getattr(store, "rows", None):
        return None
    words, people, _ = _people(question, store)
    if not people:
        return None
    card = TeachersCard(asked=words)
    if len(people) > 1:
        card.ambiguous = people  # kilka osób o tym nazwisku, a imię ani tytuł z pytania ich nie rozróżniają
    term = _term(question, store, day)
    card.term = term[1] if term else None
    named = mentioned_programs(question, store) if hasattr(store, "names") else []
    mine = found.name if found is not None else None
    only = named[0] if named else (mine if _MINE.search(question) else None)
    # „U mnie na kierunku” — kierunek i stopień osoby pytającej (I i II stopień to różne plany); kierunek z pytania —
    # stopień tylko, gdy pytanie go podaje.
    level = asked_level(question) if named else (found.level if only and found is not None else None)
    skip = mine if _OTHERS.search(question) and not named else None
    short = {"pierwszego stopnia": "I st.", "drugiego stopnia": "II st."}.get(level or "", level)
    card.where = (f"na kierunku {only}" + (f" ({short})" if short else "") if only
                  else f"poza kierunkiem {skip}" if skip else None)
    terms = {kind: store.term_of_year(day, kind) for kind in ("Z", "L")} if day is not None and hasattr(
        store, "term_of_year") else {}
    by_mk: dict[tuple[str, str], list[ProgramRow]] = {}
    for row in store.rows:
        for course in row.courses:
            if course.mk:
                by_mk.setdefault((course.mk, row.cycle), []).append(row)
    for first, last, full in people[:MAX_PEOPLE]:
        taught: dict[str, Taught] = {}
        counted: dict[str, set[str]] = {name: set() for _, name in terms.values()}
        for mk, cycle, role, semester, name in store.taught_by(first, last):
            item = taught.setdefault(course_key(name), Taught(name, mk=mk, cycle=cycle))
            if item.name != name and _arabic(name) == name:
                item.name = name  # z kilku zapisów — nazwa z kart z numerem arabskim i bez oznaczenia wariantu
            if role not in item.roles:
                item.roles.append(role)
            if cycle not in item.cycles:
                item.cycles.append(cycle)
            for row in by_mk.get((mk, cycle), []):
                if only and (row.name != only or level and row.level != level) or skip and row.name == skip:
                    continue
                running = {label for ident, label in terms.values() for course in row.courses
                           if course.mk == mk and course.semester == store.semester_at(row.cycle, ident,
                                                                                       row.summer_start)}
                for label in running:
                    counted[label].add(course_key(name))
                if term and term[1] not in running:
                    continue  # w semestrze z pytania ten rocznik nie ma tego przedmiotu
                item.now = item.now or bool(term)
                label = _programme_label(row)
                if label not in item.programmes:
                    item.programmes.append(label)
                item.mine = item.mine or (mine is not None and row.name == mine)
                for course in row.courses:
                    if course.mk == mk and course.semester not in item.semesters:
                        item.semesters.append(course.semester)
            if semester and semester not in item.semesters and not term and not only and not skip:
                item.semesters.append(semester)
        for item in taught.values():
            item.programmes = _merged(item.programmes)
        # Bez zakresu czasu i kierunku — wszystkie przedmioty z kart (także bez planu w magazynie).
        kept = [item for item in taught.values() if (item.now if term else True) and (item.programmes or not (only or skip))]
        courses = sorted(kept, key=lambda item: (not item.mine, item.name))
        card.people.append(PersonCourses(f"{first} {last}", full, courses[:MAX_COURSES], len(courses)))
        card.totals[full] = len(taught)
        card.in_terms[full] = {label: len(names) for label, names in counted.items()}
    if len(people) == 1 and hasattr(store, "consultations"):
        card.consultations = store.consultations(*people[0][:2])
    if hasattr(store, "card_coverage"):
        card.coverage = [f"{short}: {have} z {total}" for short, (have, total) in sorted(store.card_coverage().items())
                         if total and have < total]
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
    "nazwy przedmiotów jak w kartach) i nie dopisuj przepisów z listy. Gdy odpowiedź wynika tylko z tych danych, zostaw "
    "listę przepisów pustą, a podstawę oznacz jako pełną.")
SUMMARY_LIMIT = 6  # więcej przedmiotów — w tekście krótkie podsumowanie, pełna lista w tabeli karty
MODEL_LINES = 12  # tyle przedmiotów osoby trafia do wiadomości dla modelu (wszystkie są na karcie i w kontroli liczb)


def courses_word(count: int) -> str:
    """Odmiana po liczebniku: 1 przedmiot, 2–4 przedmioty (bez 12–14), 5 i więcej przedmiotów."""
    if count == 1:
        return "przedmiot"
    if count % 10 in (2, 3, 4) and count % 100 not in (12, 13, 14):
        return "przedmioty"
    return "przedmiotów"


def _counts(card: TeachersCard, person: PersonCourses) -> str:
    total = card.totals.get(person.full)
    if total is None:
        return ""
    terms = card.in_terms.get(person.full, {})
    parts = [f"{label}: {number}" for label, number in terms.items()]
    return (f"Liczby z pobranych kart KRK: łącznie {total} {courses_word(total)} we wszystkich semestrach i cyklach"
            + (f"; w planach roczników — {'; '.join(parts)}" if parts else "") + ".")


def teachers_data(card: TeachersCard, limit: int | None = None) -> str:
    """Dane karty „Prowadzący” dla modelu (`limit` — najwięcej przedmiotów osoby w wiadomości) i do kontroli liczb."""
    lines = ["Dane z kart przedmiotów w KRK — koordynatorzy i prowadzący (to nie przepis z listy: nie wskazuj ich "
             "numerem przepisu; aplikacja pokaże osobną kartę „Prowadzący”)."]
    if card.term:
        lines.append(f"Pytanie o {card.term}: lista obejmuje tylko przedmioty, które w tym semestrze mają roczniki "
                     "według planów studiów (wszystkie kierunki), z kierunkami i semestrami tych roczników; pusta "
                     "lista — w tym semestrze osoba nie ma zajęć w planach. Nie wymieniaj przedmiotów z innych semestrów.")
    if card.where:
        lines.append(f"Lista zawężona {card.where}.")
    if card.people and len(card.people) > 1:
        lines.append(f"Nazwisko z pytania pasuje do {len(card.people)} osób:")
    for person in card.people:
        shown = person.courses if limit is None else person.courses[:limit]
        more = len(person.courses) - len(shown)
        lines.append(f"{person.full} — przedmioty z kart ({len(person.courses)}"
                     + (", poniżej pierwsze " + str(len(shown)) if more else "") + "):")
        for item in shown:
            roles = " i ".join(item.roles)
            where = "; ".join(item.programmes[:3]) or "kierunek nieznany"
            semesters = ", ".join(str(number) for number in sorted(item.semesters))
            lines.append(f"- „{item.name}” — {roles}; {where}" + (f"; semestr {semesters}" if semesters else "")
                         + f"; cykle {', '.join(sorted(item.cycles))}")
        if counts := _counts(card, person):
            lines.append(counts)
    if card.coverage and card.people:
        lines.append("Karty przedmiotów części wydziałów są jeszcze pobierane na żądanie (" + "; ".join(card.coverage)
                     + " kart): lista może być niepełna — napisz to jednym zdaniem.")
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
    """Wskazówka dla modelu: dane karty i polecenie; przy długiej liście — krótkie podsumowanie zamiast przepisywania
    tabeli (odpowiedź z 24 wierszami trwała ponad minutę)."""
    instruction = TEACHERS_INSTRUCTION
    if any(len(person.courses) > SUMMARY_LIMIT for person in card.people):
        instruction += (f" Lista ma więcej niż {SUMMARY_LIMIT} przedmiotów, więc dostajesz tylko podsumowanie: NIE "
                        "wypisuj listy. Napisz 2–3 krótkie zdania: ile przedmiotów osoba ma w zakresie z pytania "
                        "(i łącznie w kartach), na jakich kierunkach i 3–5 przykładowych przedmiotów z podsumowania, "
                        "a na końcu, że pełna lista z semestrami jest w tabeli „Prowadzący” poniżej.")
        return Hint("prowadzacy", teachers_brief(card) + "\n" + instruction, 0)
    return Hint("prowadzacy", teachers_data(card, MODEL_LINES) + "\n" + instruction, 0)


def teachers_brief(card: TeachersCard) -> str:
    """Podsumowanie długiej listy dla modelu: liczby, kierunki z liczbą przedmiotów i kilka przykładów (pełna lista
    jest na karcie i w kontroli liczb) — odpowiedź z kilkunastoma wierszami trwała ponad 25 s."""
    lines = ["Dane z kart przedmiotów w KRK (to nie przepis z listy: nie wskazuj ich numerem przepisu; aplikacja pokaże "
             "pełną listę w tabeli „Prowadzący”)."]
    if card.term:
        lines.append(f"Zakres z pytania: {card.term} (tylko przedmioty, które w tym semestrze mają roczniki według "
                     "planów; nie wymieniaj przedmiotów z innych semestrów).")
    if card.where:
        lines.append(f"Lista zawężona {card.where}.")
    for person in card.people:
        programmes: Counter[str] = Counter()
        for item in person.courses:
            for label in item.programmes[:3]:
                programmes[re.sub(r"\s+\(.*$", "", label)] += 1
        where = "; ".join(f"{name}: {count}" for name, count in programmes.most_common(5))
        examples = ", ".join(f"„{item.name}”" for item in person.courses[:5])
        count = person.count or len(person.courses)
        scope = " ".join(part for part in (in_term(card.term) if card.term else "", card.where or "") if part)
        lines.append(f"{person.full} — {count} {courses_word(count)}" + (f" {scope}" if scope else " w kartach (wszystkie "
                     "semestry i cykle)") + f". Kierunki (liczba przedmiotów): {where or 'brak w planach'}. "
                     f"Przykłady: {examples}.")
        lines.append(f"Zacznij odpowiedź zdaniem: „{person.full} prowadzi" + (f" {scope}" if scope else "")
                     + f" {count} {courses_word(count)} według kart przedmiotów KRK”.")
        if counts := _counts(card, person):
            lines.append(counts)
    if card.coverage and card.people:
        lines.append("Karty przedmiotów części wydziałów są jeszcze pobierane na żądanie (" + "; ".join(card.coverage)
                     + " kart): lista może być niepełna — napisz to jednym zdaniem.")
    return "\n".join(lines)


def in_term(term: str) -> str:
    """„semestr zimowy 2026/27” → „w semestrze zimowym 2026/27”."""
    return "w " + term.replace("semestr zimowy", "semestrze zimowym").replace("semestr letni", "semestrze letnim")


def teachers_summary(card: TeachersCard) -> str:
    """Odpowiedź bez modelu z danych karty (gdy tekst modelu był odmową albo przeczył karcie)."""
    parts = []
    for person in card.people:
        scope = " ".join(part for part in (in_term(card.term) if card.term else "", card.where or "") if part)
        names = ", ".join(f"„{item.name}”" for item in person.courses[:5])
        more = f" i {len(person.courses) - 5} innych" if len(person.courses) > 5 else ""
        total = card.totals.get(person.full)
        count = person.count or len(person.courses)
        parts.append(f"{person.full} prowadzi{(' ' + scope) if scope else ''} {count} {courses_word(count)} według "
                     f"kart przedmiotów KRK" + (f": {names}{more}" if names else "")
                     + (f" (łącznie w kartach: {total})" if total is not None and total != count else "")
                     + ".")
    for course in card.courses[:3]:
        who = ", ".join(course.coordinators + course.teachers) or "karta nie podaje osób"
        parts.append(f"„{course.name}” ({course.programme}): {who}.")
    return " ".join(parts) + " Pełna lista jest w tabeli „Prowadzący” poniżej."
