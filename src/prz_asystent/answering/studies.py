"""Karta „Program studiów”: parametry programu (semestry, ECTS, godziny, praktyka) i przedmioty z pytania, z magazynu
programów (prz_asystent.programs) — tylko dla pytań o parametry programu i po kluczu (kierunek, stopień, forma, cykl).

Program to nie przepis: model dostaje jego dane jako wskazówkę przy pytaniu (bez numeru przepisu), a aplikacja
pokazuje je na osobnej karcie z odnośnikiem do uchwały Senatu w BIP.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from datetime import date

from ..programs.match import Studies, programs_for
from ..studia.store import CourseRow, ProgramRow, SemesterPlan, Studia as Programs

MAX_COURSES = 6
MAX_SEMESTER = 45  # przedmioty semestru („jakie mam przedmioty w tym semestrze?”) — pełna lista (bez specjalności: wszystkich)
MAX_OPTIONS = 24  # warianty do wyboru w semestrze


EXAM_TAIL = " — z których przedmiotów jest egzamin?"


def current_semester(found: Studies, programs: Programs, day: date) -> tuple[int | None, str | None]:
    """Bieżący semestr osoby i jego źródło: semestr z profilu (ustawiony w „Twoje studia” albo etap z USOS), a bez
    niego — z rocznika i kalendarza semestrów USOS. Studia II stopnia o nieparzystej liczbie semestrów zaczynają się
    w semestrze letnim (data przyjęcia z USOS ma pierwszeństwo). Semestr spoza planu (studia jeszcze się nie zaczęły
    albo już skończyły) — None."""
    if found.semester:
        return found.semester, "profil"
    if not found.cycle or not hasattr(programs, "semester_of"):
        return None, None
    rows = programs_for(found, programs)
    row = next((row for row in rows if row.form == "stacjonarne"), rows[0]) if rows else None
    summer = found.start == "L" if found.start else bool(row is not None and row.summer_start)
    number = programs.semester_of(found.cycle, day, summer=summer)
    limit = row.plan_semesters if row is not None else None
    if number is None or (limit and number > limit):
        return None, None
    return number, "kalendarz"


def cohort_on_semester(found: Studies, programs: Programs, semester: int, day: date) -> str | None:
    """Rocznik, który w dniu `day` jest na semestrze `semester` (pytanie o zajęcia innej osoby z numerem semestru, bez
    rocznika): najpierw dokładnie ten semestr, potem najbliższy; przy remisie — nowszy cykl."""
    if not hasattr(programs, "semester_of"):
        return None
    rows = programs_for(replace(found, cycle=None), programs)
    best: tuple[int, str] | None = None
    for row in rows:
        number = programs.semester_of(row.cycle, day, summer=row.summer_start)
        if number is None or (row.plan_semesters and semester > row.plan_semesters):
            continue
        score = abs(number - semester)
        if best is None or (score, -int(row.cycle[:4])) < (best[0], -int(best[1][:4])):
            best = (score, row.cycle)
    return best[1] if best is not None else None


@dataclass
class ProgramCard:
    program: ProgramRow
    courses: list[CourseRow] = field(default_factory=list)
    assumed_cycle: bool = False  # cykl nieznany — najnowszy w magazynie
    semester: int | None = None  # semestr osoby albo z pytania (pełna lista przedmiotów tego semestru)
    options: list[CourseRow] = field(default_factory=list)  # warianty do wyboru w tym semestrze
    plan: SemesterPlan | None = None
    semester_source: str | None = None  # pytanie | profil | kalendarz
    semester_unknown: bool = False  # pytanie o zajęcia semestru, ale semestru nie da się ustalić
    block: str | None = None  # specjalność osoby (S), gdy wybrana


def program_card(question: str, programs: Programs, found: Studies,
                 courses: list[CourseRow] | None = None, semester: int | None = None,
                 semester_list: bool = False, semester_source: str | None = None) -> ProgramCard | None:
    """Program z magazynu dla studiów z pytania albo profilu. Bez cyklu (brak profilu, pytanie go nie podaje) —
    najnowszy cykl w magazynie, wyraźnie podany na karcie; bez kierunku — nic. `semester_list`: pytanie o zajęcia
    semestru — pełna lista semestru (`semester`), a bez numeru semestru żadna (nigdy przedmioty dopasowane po słowach
    pytania)."""
    if not found.name:
        return None
    assumed = False
    if not found.cycle:
        cycles = sorted({row.cycle for row in programs.find(found.name)})
        if not cycles:
            return None
        found, assumed = replace(found, cycle=cycles[-1]), True
    rows = programs_for(found, programs)
    if not rows and found.cycle and not found.from_profile:
        # Inny kierunek niż w profilu bez programu w roczniku z profilu (np. kierunek uruchomiony później): najbliższy
        # cykl w magazynie, wyraźnie zaznaczony na karcie.
        cycles = sorted({row.cycle for row in programs_for(replace(found, cycle=None), programs)},
                        key=lambda cycle: (abs(int(cycle[:4]) - int(found.cycle[:4])), -int(cycle[:4])))
        if cycles:
            found, assumed = replace(found, cycle=cycles[0]), True
            rows = programs_for(found, programs)
    if not rows:
        return None
    # Bez formy w pytaniu i profilu — studia stacjonarne (każdy kierunek je ma); bez stopnia — pierwszy znaleziony.
    row = next((row for row in rows if row.form == "stacjonarne"), rows[0])
    if semester:
        plan = row.semester_plan(found.block, semester)
        return ProgramCard(row, plan.courses[:MAX_SEMESTER], assumed, semester, plan.options[:MAX_OPTIONS], plan,
                           semester_source, block=row.speciality(found.block))
    if semester_list:
        return ProgramCard(row, [], assumed, semester_unknown=True, block=row.speciality(found.block))
    # Metryczka kierunku (operacja „program”) albo przedmioty wskazane wprost (wyliczenie opłaty) — przedmiotów po
    # słowach pytania karta już nie dobiera (`question` zostaje dla zgodności).
    return ProgramCard(row, list(courses or [])[:MAX_COURSES], assumed)


def course_text(course: CourseRow) -> str:
    forms = [f"{label} {hours}" for label, hours in (("wykład", course.lecture), ("ćwiczenia", course.exercises),
                                                       ("laboratorium", course.laboratory),
                                                       ("projekt/seminarium", course.project)) if hours]
    block = f", blok: {course.block}" if course.block else ""
    return (f"„{course.name}” — semestr {course.semester}, {course.hours} godz. ({', '.join(forms) or 'bez godzin'}), "
            f"{course.ects:g} ECTS, {course.assessment}{block}")


_SOURCES = {"pytanie": "podany w pytaniu", "profil": "z profilu (USOS albo „Twoje studia”)",
            "kalendarz": "wyliczony z rocznika i kalendarza semestrów USOS"}


BRIEF_NOTE = (" Pod odpowiedzią jest tabela z godzinami, punktami ECTS i formą zaliczenia każdego przedmiotu: NIE "
              "wypisuj tych liczb przy przedmiotach i nie powtarzaj pełnej metryczki (wydział, forma, cykl) — wystarczy "
              "kierunek i semestr. Odpowiedz w 2–4 zdaniach.")


def semester_text(card: ProgramCard, brief: bool = False) -> str:
    """Pełna lista zajęć semestru dla modelu: obowiązkowe z sumą godzin i ECTS, warianty do wyboru osobno; bez
    wybranej specjalności — przedmioty wspólne osobno od przedmiotów poszczególnych specjalności."""
    source = _SOURCES.get(card.semester_source or "", "")
    text = f" Semestr {card.semester}" + (f" ({source})" if source else "") + "."
    common = [course for course in card.courses if not course.block]
    if card.plan is not None and not card.plan.complete and len(common) < len(card.courses):
        by_speciality: dict[str, list[CourseRow]] = {}
        for course in card.courses:
            if course.block:
                by_speciality.setdefault(course.block, []).append(course)
        text += (f" Przedmioty wspólne semestru {card.semester} (każda specjalność; wymień wszystkie): "
                 + ("; ".join(course_text(course) for course in common) or "brak") + ". Przedmioty specjalności "
                 "(osoba ma tylko te ze swojej specjalności, której nie znamy — nie pisz, że ma je wszystkie; wymień "
                 "przedmioty wspólne, a o specjalność dopytaj — przyciski wyboru specjalności są pod odpowiedzią, "
                 "można ją też ustawić w „Twoje studia”; bez sumy godzin i ECTS): "
                 + "; ".join(f"{name}: " + ", ".join(f"„{course.name}”" for course in courses)
                             for name, courses in by_speciality.items()) + ".")
    else:
        listed = ("; ".join(f"„{course.name}” ({course.assessment})" if brief else course_text(course)
                            for course in card.courses) or "brak w planie")
        text += f" Przedmioty obowiązkowe semestru {card.semester} — pełna lista z planu (wymień wszystkie): {listed}."
        if card.plan is not None and card.courses and card.plan.complete:
            text += f" Razem: {card.plan.hours} godz., {card.plan.ects:g} ECTS (bez wariantów do wyboru)."
    if card.options:
        groups: dict[str, list[str]] = {}
        for option in card.options:
            slot = card.plan.slot(option) if card.plan is not None else None
            label = option.name[len(slot):].strip(" -–:") if slot else option.name
            groups.setdefault(slot or "", []).append(f"„{label}” ({option.hours} godz., {option.ects:g} ECTS)")
        parts = [f"w miejsce pozycji „{slot}” — jeden z: {', '.join(names)}" if slot else ", ".join(names)
                 for slot, names in groups.items()]
        text += (f" Przedmioty do wyboru w semestrze {card.semester} (osoba realizuje jeden wariant, nie wszystkie; "
                 f"opisz je jako opcje do wyboru, nie jako zajęcia, które osoba ma na pewno): " + "; ".join(parts) + ".")
    return text


def programme_rivals(row: ProgramRow, names: list[str], asked: list[str]) -> list[str]:
    """Kierunki, którym odpowiedź nie może przypisać zajęć z karty programu `row`: wszystkie inne niż on, bez kierunków
    z pytania i bez nazw pasujących do bloków (specjalności) albo przedmiotów tego programu („Automatyzacja i robotyka
    procesów technologicznych” na MiBM to specjalność, nie kierunek „Automatyka i robotyka”)."""
    from ..programs.match import name_pattern
    from ..studia.store import key

    # Nazwa wydziału („Wydział Budownictwa, Inżynierii Środowiska i Architektury”) też nie jest wzmianką o kierunku.
    texts = [row.name, row.faculty or "", *row.blocks.values(), *{course.name for course in row.courses}]
    named = {key(name) for name in asked}
    found = []
    for name in names:
        if key(name) == key(row.name) or key(name) in named:
            continue
        pattern = re.compile(rf"\b{name_pattern(name)}\b", re.IGNORECASE)
        if not any(pattern.search(text) for text in texts):
            found.append(name)
    return found


def program_summary(card: ProgramCard, exams: bool = False) -> str:
    """Odpowiedź bez modelu z danych karty „Program studiów” (gdy tekst modelu był odmową, pomijał przedmioty albo
    przypisywał zajęcia innemu kierunkowi); `exams` — pytanie o egzaminy semestru."""
    row = card.program
    head = f"Kierunek {row.name}, studia {row.level}, {row.form}, cykl kształcenia {row.cycle} ({row.faculty})"
    if card.semester and card.courses and exams:
        with_exam = [course.name for course in card.courses if course.assessment == "egzamin"]
        names = ", ".join(f"„{name}”" for name in with_exam) or "żaden przedmiot obowiązkowy"
        return (f"{head}: na {card.semester}. semestrze egzaminem kończą się: {names}; pozostałe przedmioty — "
                "zaliczeniem. Forma zaliczenia każdego przedmiotu jest w tabeli „Program studiów” poniżej.")
    if card.semester and card.courses:
        common = [course for course in card.courses if not course.block] or card.courses
        names = ", ".join(f"„{course.name}”" for course in common)
        text = f"{head}: na {card.semester}. semestrze w planie są {names}."
        if len(common) < len(card.courses):
            text += " Pozostałe przedmioty zależą od specjalności."
        if card.options:
            text += " W semestrze są też przedmioty do wyboru (jeden wariant w miejsce pozycji planu)."
        return text + " Pełna lista z godzinami, punktami ECTS i formą zaliczenia jest w tabeli „Program studiów” poniżej."
    if card.semester_unknown:
        return f"{head}. Podaj numer semestru, żeby zobaczyć listę zajęć."
    return f"{head}. Dane programu są w tabeli „Program studiów” poniżej."


def program_text(card: ProgramCard, brief: bool = False) -> str:
    """Wskazówka dla modelu z danymi programu (liczby z niej może podać odpowiedź). `brief`: lista semestru bez godzin
    i ECTS przedmiotów (są w tabeli karty) — wersja dla modelu; pełna służy kontroli liczb."""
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
    if card.block:
        text += f" Specjalność osoby: {row.blocks.get(card.block, card.block)}."
    elif len(row.specialities) > 1:
        text += (" Specjalność osoby nie jest znana — przedmioty specjalności mają w nawiasie nazwę bloku; osoba może "
                 "wybrać specjalność w „Twoje studia”.")
    if card.semester:
        text += semester_text(card, brief) + (BRIEF_NOTE if brief else "")
    elif card.semester_unknown:
        text += (" Pytanie dotyczy zajęć bieżącego semestru, ale semestru osoby nie da się ustalić (brak rocznika albo "
                 "studia poza planem): poproś o numer semestru albo o ustawienie semestru w „Twoje studia” i nie "
                 "wymieniaj przedmiotów.")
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
