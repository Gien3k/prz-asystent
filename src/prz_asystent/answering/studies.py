"""Karta „Program studiów”: parametry programu (semestry, ECTS, godziny, praktyka) i przedmioty z pytania, z magazynu
programów (prz_asystent.programs) — tylko dla pytań o parametry programu i po kluczu (kierunek, stopień, forma, cykl).

Program to nie przepis: model dostaje jego dane jako wskazówkę przy pytaniu (bez numeru przepisu), a aplikacja
pokazuje je na osobnej karcie z odnośnikiem do uchwały Senatu w BIP.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from datetime import date

from ..programs.match import Studies, best_programme, matching_courses, numbered_match, programs_for
from ..studia.store import CourseRow, ProgramRow, SemesterPlan, Studia as Programs

# Pytanie o parametr programu: liczba godzin, ECTS, semestrów, wymiar praktyki, czas trwania studiów, plan studiów.
_PROGRAM = re.compile(r"\bile\s+(?:godzin|semestr\w*|punkt\w*|ECTS|trwa\w*)|\bliczb\w+\s+(?:godzin|semestr\w*|punkt\w*)"
                      r"|\bwymiar\w*\s+(?:praktyk\w*|godzin)|\bpraktyk\w*\s+zawodow\w*|\bjak\s+długo\s+trwa\w*"
                      r"|\bplan\w*\s+studiów|\bw\s+którym\s+semestrze|\btytuł\w*\s+zawodow\w*|\bgodzin\w*\s+ma\b",
                      re.IGNORECASE)
MAX_COURSES = 6
MAX_SEMESTER = 45  # przedmioty semestru („jakie mam przedmioty w tym semestrze?”) — pełna lista (bez specjalności: wszystkich)
MAX_OPTIONS = 24  # warianty do wyboru w semestrze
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
_HAVE = (r"(?:są|były|będą|mam|ma|mają|masz|miał\w*|mieli\w*|będę\s+mi\w+|będzie\s+mi\w+|będą\s+mi\w+|czekają\s+mnie"
         r"|mnie\s+czekają|trzeba\s+zaliczyć|muszę\s+zaliczyć|realizuj\w+)")
_LIST = re.compile(rf"\b(?:jakie|które|jakich)\s+(?:{_HAVE}\s+)?(?:przedmio\w*|zaj[eę]ci\w*)|\bco\s+(?:jest\s+)?w\s+programie"
                   r"|\bwykaz\w*\s+(?:zajęć|przedmiotów)|\blist\w*\s+przedmiot\w*|\bplan\w*\s+(?:zajęć|kształcenia)",
                   re.IGNORECASE)
MAX_LISTED = 30


_ADMISSION = re.compile(r"\bmatur\w*|\brekrutac\w*|\bkandyd\w*", re.IGNORECASE)


def asks_course_list(question: str) -> bool:
    """„Jakie przedmioty są w programie…” — ale nie „jakie przedmioty maturalne” (rekrutacja, ewaluacja: G005)."""
    return bool(_LIST.search(question)) and not _ADMISSION.search(question)


_ORDINALS = {"pierwsz": 1, "drug": 2, "trzec": 3, "czwart": 4, "piąt": 5, "szóst": 6, "siódm": 7, "ósm": 8,
             "dziewiąt": 9, "dziesiąt": 10}
_ROMAN = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6, "VII": 7, "VIII": 8, "IX": 9, "X": 10}
_ORDINAL = r"(pierwsz|drug|trzec|czwart|piąt|szóst|siódm|ósm|dziewiąt|dziesiąt)\w*"
_NUMBER = r"(\d{1,2}|(?-i:[IVX]{1,4}))"
# Numer semestru w pytaniu: „na 2 semestrze”, „2. semestr”, „2-gim semestrze”, „semestr II”, „w semestrze 3”,
# „na drugim semestrze”.
_SEMESTER_NUMBER = re.compile(rf"\b{_NUMBER}\s*\.?\s*(?:-\s*[a-ząęó]{{1,4}}\s+)?semestr\w*"
                              rf"|\bsemestr\w*\s+(?:nr\s+)?{_NUMBER}\b|\b{_ORDINAL}\s+semestr\w*", re.IGNORECASE)
# Krótka korekta semestru w rozmowie: „ja jestem na 2 semestrze”, „chodzi o 2 semestr”, „a na pierwszym?”,
# „a dla 3?”, „mam drugi semestr”.
_CORRECTION = re.compile(rf"^\W*(?:a\s+|ale\s+|nie,?\s+)?(?:ja\s+)?(?:jestem\s+(?:teraz\s+)?(?:na|w)\s+|chodzi\s+(?:mi\s+)?o\s+"
                         rf"|mam\s+|(?:na|w|dla|o)\s+)?(?:{_NUMBER}\s*\.?\s*(?:-\s*[a-ząęó]{{1,4}})?|{_ORDINAL})"
                         rf"(?:\s+semestr\w*)?(?:\s+(?:semestr\w*|teraz|obecnie))?\W*$", re.IGNORECASE)
# Pytanie o własne zajęcia bez wskazania semestru („jakie mam zajęcia?”) — zajęcia bieżącego semestru.
_MINE = re.compile(r"\bjakie\s+(?:mam\s+(?:teraz\s+)?(?:zaj[eę]ci\w*|przedmio\w*)|(?:zaj[eę]ci\w*|przedmio\w*)\s+"
                   r"(?:teraz\s+)?mam)\b", re.IGNORECASE)
_WHOLE = re.compile(r"\bw\s+(?:całym\s+)?programie|\bna\s+(?:całych\s+)?studiach|\bwszystkie|\bprzez\s+całe", re.IGNORECASE)


# Rok studiów z porą semestru: „na pierwszym roku w semestrze zimowym”, „2 rok, semestr letni”, „zimowy semestr III roku”.
_YEAR_TERM = re.compile(rf"\b(?:{_NUMBER}|{_ORDINAL})\s*\.?\s*rok\w*\b[^?.]{{0,25}}?\b(?:zimow|letni)\w*"
                        rf"|\b(?:zimow|letni)\w*\s+semestr\w*\s+(?:{_NUMBER}|{_ORDINAL})\s*\.?\s*rok\w*", re.IGNORECASE)


def _number(match: re.Match[str]) -> int | None:
    for value in match.groups():
        if not value:
            continue
        if value.isdigit():
            return int(value)
        if value.upper() in _ROMAN and value == value.upper():
            return _ROMAN[value]
        stem = next((key for key in _ORDINALS if value.lower().startswith(key)), None)
        if stem:
            return _ORDINALS[stem]
    return None


def asked_semester(question: str) -> int | None:
    """Numer semestru podany w pytaniu („na 2 semestrze”, „semestr II”, „drugim semestrze”); None — nie podaje."""
    match = _SEMESTER_NUMBER.search(question)
    number = _number(match) if match else None
    if year := _YEAR_TERM.search(question):  # rok z porą semestru ma pierwszeństwo („zimowy semestr III roku” → 5)
        # „Na pierwszym roku w semestrze zimowym” → semestr 1, „na 2 roku w letnim” → semestr 4.
        which = _number(year)
        winter = bool(re.search(r"zimow", year.group(0), re.IGNORECASE))
        number = (which - 1) * 2 + (1 if winter else 2) if which else None
    return number if number and 1 <= number <= 12 else None


def semester_correction(question: str) -> int | None:
    """Krótka wiadomość, która tylko podaje albo poprawia semestr („jestem na 2 semestrze”, „a na pierwszym?”)."""
    match = _CORRECTION.match(question.strip())
    number = _number(match) if match else None
    return number if number and 1 <= number <= 12 else None


_STUDY_SUBJECT = re.compile(r"\bzaj[eę]ci\w*|\bzajęć\b|\bprzedmio\w*|\bplan\w*|\begzamin\w*|\bsesj\w*|\bkolokwi\w*"
                            r"|\b(?:mam|ma|masz|mają|miał\w*|mieli\w*)\b|\bktóry\b", re.IGNORECASE)


def asks_semester_list(question: str) -> bool:
    return semester_request(question)[0]


def semester_request(question: str) -> tuple[bool, int | None]:
    """(czy pytanie o zajęcia semestru, numer semestru z pytania — None: bieżący semestr osoby). Pytanie o listę
    zajęć z numerem semestru („jakie zajęcia są na 2 semestrze?”) i o własne zajęcia („jakie mam zajęcia w tym
    semestrze?”, „jakie mam przedmioty?”) daje pełną listę semestru — nigdy dopasowanie pojedynczych przedmiotów po
    słowach pytania."""
    number = asked_semester(question)
    # „W tym semestrze” samo nie wystarcza („Ile wynosi stypendium rektora w tym semestrze?”): pytanie musi dotyczyć
    # zajęć, przedmiotów, planu albo egzaminów, albo tego, co osoba „ma”.
    if asks_current_semester(question) and _STUDY_SUBJECT.search(question):
        return True, number
    # „co mam na 2 semestrze?”, „co jest na 3 semestrze?”, „jestem na 2 semestrze”, „chodzi o 2 semestr”.
    if number and (asks_course_list(question) or re.search(
            r"\bjestem\s+na\b|\bjest\s+na\b|\bchodzi\s+(?:mi\s+)?o\b"
            r"|\bco\s+(?:mam|ma|mają|masz|miał\w*|mieli\w*|było|były|będę\s+mi\w*|będzie\s+mi\w*|jest|będzie|są"
            r"|się\s+dzieje|mnie\s+czeka)\b",
            question, re.IGNORECASE)):
        return True, number
    if _MINE.search(question) and not _WHOLE.search(question) and not _ADMISSION.search(question):
        return True, None
    return False, None


def follow_up_semester(question: str, previous: list[str]) -> tuple[str, int] | None:
    """Korekta semestru w rozmowie: (pytanie o zajęcia semestru, nowy semestr) — gdy nowa wiadomość tylko podaje
    semestr, a wcześniejsze pytanie (albo pytanie sprzed wcześniejszych korekt) pytało o zajęcia semestru."""
    number = semester_correction(question)
    if number is None:
        return None
    for asked in reversed(previous[-4:]):
        if semester_correction(asked) is not None:
            continue  # wcześniejsza korekta („ja jestem na 2 semestrze”) — pytanie jest dalej
        return (with_semester(asked, number), number) if asks_semester_list(asked) else None
    return None


# Kontynuacja po liście zajęć semestru: „a z czego mam egzamin?”, „które kończą się egzaminem?”, „z jakich
# przedmiotów są egzaminy?”.
_EXAM_FOLLOW = re.compile(r"^\W*(?:a|i|oraz|no)?\s*(?:z\s+(?:czego|jakich|których)|któr\w*|jaki\w*|co)\b[^?]{0,40}?"
                          r"\begzamin\w*", re.IGNORECASE)
EXAM_TAIL = " — z których przedmiotów jest egzamin?"


def follow_up_exams(question: str, previous: list[str]) -> str | None:
    """„A z czego mam egzamin?” po pytaniu o zajęcia semestru: to samo pytanie (pełna lista semestru z formą
    zaliczenia) z dopiskiem o egzaminach."""
    if len(question.split()) > 10 or not _EXAM_FOLLOW.search(question):
        return None
    for asked in reversed(previous[-3:]):
        if asks_semester_list(asked):
            base = asked.split(EXAM_TAIL)[0].rstrip(" ?.")
            return base + EXAM_TAIL
    return None


_ORDINAL_REF = re.compile(r"\b(pierwsz|drug|trzec|czwart|piąt|szóst|siódm|ósm|dziewiąt|dziesiąt|ostatni)\w*"
                          r"(?:\s+(?:z\s+nich|z\s+listy|przedmiot\w*|pozycj\w*))?", re.IGNORECASE)
_ORDINAL_NUMBER = {"pierwsz": 1, "drug": 2, "trzec": 3, "czwart": 4, "piąt": 5, "szóst": 6, "siódm": 7, "ósm": 8,
                   "dziewiąt": 9, "dziesiąt": 10, "ostatni": -1}
_REFERENCE = re.compile(r"\b(?:ten|tego|tym|ta|tej|tą)\b\s+\w*\s*(?:przedmiot\w*|pozycj\w*)|\bz\s+nich\b|\bz\s+listy\b",
                        re.IGNORECASE)
_PRONOUN = re.compile(r"\b(?:go|niego|ten\s+przedmiot|tego\s+przedmiotu|ten|tego|z\s+niego|jego)\b", re.IGNORECASE)
_FEE_WORDS = re.compile(r"\bzapłac\w*|\bpłac\w*|\bkoszt\w*|\bopłat\w*|\bile\s+(?:to\s+)?będzie\b", re.IGNORECASE)
_QUOTED_COURSE = re.compile(r"przedmio\w*:?\s*[„\"]([^”\"]{3,120})[”\"]", re.IGNORECASE)


def ordinal_reference(question: str) -> int | None:
    """Numer pozycji z listy w pytaniu („ten trzeci przedmiot”, „drugi z nich”, „ostatni”); None — bez odwołania."""
    if not _REFERENCE.search(question) and not re.search(r"\bprzedmiot\w*\b", question, re.IGNORECASE):
        return None
    match = _ORDINAL_REF.search(question)
    if not match:
        return None
    return next((number for stem, number in _ORDINAL_NUMBER.items() if match.group(1).lower().startswith(stem)), None)


def nth_course(answer: str, courses: list[CourseRow], number: int) -> CourseRow | None:
    """Przedmiot z pozycji `number` w poprzedniej odpowiedzi: kolejność pierwszych wzmianek nazw przedmiotów listy
    w jej tekście (bez wzmianek — kolejność listy z karty); -1 — ostatni."""
    lowered = answer.lower()
    unique: dict[str, CourseRow] = {}
    for course in courses:
        unique.setdefault(course.name, course)
    mentioned = sorted((position, course) for course in unique.values()
                       if (position := lowered.find(course.name.lower())) >= 0) if answer else []
    order = [course for _, course in mentioned] or list(unique.values())
    if not order:
        return None
    index = len(order) - 1 if number == -1 else number - 1
    return order[index] if 0 <= index < len(order) else None


def course_question(question: str, name: str, programme: str | None = None) -> str:
    """Pytanie o przedmiot wskazany w rozmowie („a kto prowadzi ten trzeci przedmiot?” → „Kto prowadzi przedmiot
    „Statystyka wielowymiarowa”?”)."""
    where = f" na kierunku {programme}" if programme else ""
    if re.search(r"\bkto\b|\bprowadz\w*|\bkoordyn\w*|\buczy\b", question, re.IGNORECASE):
        return f"Kto prowadzi przedmiot „{name}”{where}?"
    if _FEE_WORDS.search(question) or re.search(r"\bpowtarza\w*|\bnie\s+zdam\b|\bobl\w*", question, re.IGNORECASE):
        return f"Ile zapłacę za powtarzanie przedmiotu „{name}”{where}?"
    if re.search(r"\bzalicz\w*|\bzda\w*|\begzamin\w*|\bkolokw\w*", question, re.IGNORECASE):
        return f"Jak zaliczyć przedmiot „{name}”{where}?"
    if re.search(r"\bliteratur\w*|\bksiąż\w*|\bpodręcz\w*", question, re.IGNORECASE):
        return f"Jaka jest literatura do przedmiotu „{name}”{where}?"
    return f"{question.strip().rstrip(' ?.')} (przedmiot „{name}”{where})?"


def follow_up_pronoun_course(question: str, previous: list[str]) -> str | None:
    """„Ile zapłacę, jak go nie zdam i będę powtarzać?” po pytaniu o przedmiot wskazany w cudzysłowie: pytanie o ten
    przedmiot."""
    if len(question.split()) > 14 or not _PRONOUN.search(question):
        return None
    for asked in reversed(previous[-2:]):
        if match := _QUOTED_COURSE.search(asked):
            programme = re.search(r"„[^”]+”\s+na\s+kierunku\s+([^?]+)\?", asked)
            return course_question(question, match.group(1), programme.group(1).strip() if programme else None)
    return None


def with_semester(question: str, number: int) -> str:
    """Pytanie o zajęcia z podanym semestrem: „Jakie zajęcia mam w tym semestrze?” → „Jakie zajęcia mam na 2.
    semestrze?”."""
    replaced = _CURRENT.sub(f"na {number}. semestrze", question, count=1)
    if replaced != question:
        return replaced
    replaced = _SEMESTER_NUMBER.sub(f"{number}. semestrze", question, count=1)
    if replaced != question:
        return replaced
    return f"{question.rstrip(' ?.')} na {number}. semestrze?"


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
    chosen = courses if courses is not None else matching_courses(question, row, exclude=found.name)
    if courses is None and not found.level and len(rows) > 1 and not numbered_match(question, chosen):
        # Bez stopnia w pytaniu: program kierunku, w którego planie jest przedmiot z pytania („fizyka 1 na LiK” —
        # na I stopniu, a nie na II, który ma tylko „Fizykę współczesną”).
        best = best_programme(question, rows, lambda candidate: matching_courses(question, candidate,
                                                                                exclude=found.name))
        if best is not None and (not chosen or numbered_match(question, best[1])):
            row, chosen = best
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
