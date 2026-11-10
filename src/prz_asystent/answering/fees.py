"""Opłata za powtarzanie zajęć liczona w kodzie (audyt pokrycia 4.4a).

Zasady pobierania opłat, § 16: opłata = liczba godzin powtarzanych zajęć × stawka godzinowa ustalona dla cyklu
kształcenia i formy studiów (zarządzenie o wysokości opłat, zał. 4 — tylko studia stacjonarne, stawka wydziału).
Nie zależy od punktów ECTS. Wysokość indywidualnej opłaty określa dziekan (§ 18a ust. 1). Cykle 2019/2020
i 2020/2021 mają inny wzór (opłata za semestr proporcjonalnie do godzin — „Zasady ustalania opłat za powtarzanie
zajęć”), więc dla nich kod nie liczy kwoty.

Godziny przedmiotu bierzemy z magazynu programów (tabela `courses`) tylko dla programu z cyklu osoby pytającej.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace

from ..programs.match import Studies, asked_form, matching_courses, programs_for
from ..studia.store import CourseRow, ProgramRow, Studia as Programs
from ..retrieval.catalog import Catalog, Entry

# Pytanie o opłatę za powtarzanie: słowo powtarzania (albo warunku, niezaliczenia) i słowo opłaty. Bez „warunki”
# i „złożenia”: same te wyrazy nie mówią o powtarzaniu ani o złotówkach.
_REPEAT = re.compile(r"\bpowtarza\w*|\bpowtórz\w*|\bpowtór(?:k|ek)\w*|\bwarun(?:ek|ku|kiem)?\s+z\b|\bwarun\b|\bniezdan\w*|\bnie\s+zda\w*"
                     r"|\bniezalicz\w*|\bnie\s+zalicz\w*|\bdług\w*\s+(?:ECTS|dopuszczaln\w*)", re.IGNORECASE)
_FEE = re.compile(r"\bopłat\w*|\bzapłac\w*|\bpłac\w*|\bkoszt\w*|\bzł\b|\bzłotych\b", re.IGNORECASE)
# Pytanie o kwotę („ile zapłacę”, „jaki koszt”), a nie o sposób liczenia („jak oblicza się opłatę”).
_AMOUNT = re.compile(r"\bile\b|\bkwot\w*|\bjaki\w*\s+koszt|\bkosztuj\w*|\bzapłac\w*", re.IGNORECASE)
_ECTS = re.compile(r"\bECTS\b|\bpunkt\w*\s+ECTS", re.IGNORECASE)
_HOURS = re.compile(r"\b(\d{1,3})\s*(?:godz\w*|h)\b", re.IGNORECASE)  # „30 godzin wykładów”, „45 h”
_RATE = re.compile(r"(Wydział\s+[^\d]+?)\s+(\d+,\d{2})")
_UNIVERSITY = re.compile(r"STAWKA GODZINOWA UCZELNIANA\s+(\d+,\d{2})", re.IGNORECASE)
OLD_CYCLES = ("2019/2020", "2020/2021")
OLD_FORMULA = ("opłata za semestr × liczba godzin powtarzanych zajęć / łączna liczba godzin zajęć w tym semestrze "
               "(proporcjonalnie)")


def asks_repeat_fee(question: str) -> bool:
    return bool(_REPEAT.search(question) and _FEE.search(question))


def asks_amount(question: str) -> bool:
    return bool(_AMOUNT.search(question))


def money(value: float) -> str:
    """1620.0 → „1620”, 27.5 → „27,50” (jak kwoty w zarządzeniach)."""
    return f"{value:.0f}" if value == int(value) else f"{value:.2f}".replace(".", ",")


@dataclass
class Rates:
    cycle: str
    entry: Entry  # zał. 4 zarządzenia o wysokości opłat dla tego cyklu
    university: float | None
    faculties: dict[str, float]

    def of(self, faculty: str | None) -> float | None:
        if not faculty:
            return None
        wanted = _faculty_key(faculty)
        return next((rate for name, rate in self.faculties.items() if _faculty_key(name) == wanted), None)


def _faculty_key(name: str) -> str:
    return " ".join(re.findall(r"\w+", name.lower().replace("-", " ")))


def rates(catalog: Catalog, cycle: str) -> Rates | None:
    """Stawki godzinowe za powtarzanie zajęć na studiach stacjonarnych w cyklu (zał. 4); None, gdy cykl ich nie ma."""
    for entry in catalog.entries:
        if entry.work != "wysokosc-oplat" or entry.cycle != cycle or "zal4" not in entry.unit:
            continue
        text = " ".join(entry.text.split())
        if "Stawka" not in text and "STAWKA" not in text:
            continue
        # „Wydział Stawka w zł Wydział Budownictwa, …” — nagłówek kolumny przed pierwszym wierszem: od ostatniego
        # „Wydział”; „Mechaniczno -Technologiczny” (2022/2023) jak w innych latach.
        faculties = {"Wydział " + re.sub(r"\s*-\s*", "-", name.rsplit("Wydział", 1)[-1].strip()):
                     float(value.replace(",", ".")) for name, value in _RATE.findall(text)}
        university = _UNIVERSITY.search(text)
        if faculties:
            return Rates(cycle, entry, float(university.group(1).replace(",", ".")) if university else None,
                         faculties)
    return None


OLD_RULE = {"§1", "§2/ust1"}  # zasady ustalania opłat za powtarzanie zajęć (cykle 2019/2020 i 2020/2021)


def rule_entries(catalog: Catalog, day_mask, old: bool = False) -> list[Entry]:
    """Przepisy z zasadą liczenia: § 16 i § 18a ust. 1 zasad pobierania opłat (obowiązujące w dniu `day_mask`), a gdy
    cykl jest nieznany albo to 2019/2020 lub 2020/2021 (`old`) — także § 1 i § 2 ust. 1 zasad ustalania opłat za
    powtarzanie zajęć."""
    wanted = {("zasady-oplat", "§16"), ("zasady-oplat", "§18a/ust1")}
    if old:
        wanted |= {("oplaty-powtarzanie", unit) for unit in OLD_RULE}
    return [entry for index, entry in enumerate(catalog.entries)
            if (entry.work, entry.unit) in wanted and day_mask[index]]


@dataclass
class FeeCase:
    """Co wiadomo i co wyliczono; `text` trafia jako wskazówka do wiadomości dla modelu."""

    cycle: str | None
    form: str | None
    faculty: str | None
    rate: float | None = None
    rates: Rates | None = None
    program: ProgramRow | None = None
    courses: list[tuple[CourseRow, float]] = field(default_factory=list)  # przedmiot i jego opłata
    ects_in_question: bool = False
    asked_hours: int | None = None  # liczba godzin podana w pytaniu („30 godzin wykładów”)
    text: str = ""
    allowed: set[str] = field(default_factory=set)  # kwoty, które odpowiedź może podać (wyliczenie, stawki)
    expected: list[str] = field(default_factory=list)  # kwoty, które odpowiedź musi podać
    named: bool = False  # przedmiot z pytania jest w planie kierunku (w którymś cyklu), choć cyklu nie znamy

    @property
    def missing(self) -> list[str]:
        """Czego brakuje do wyliczenia kwoty (do dopytania za jednym razem)."""
        found = []
        if not self.cycle:
            found.append("rok rozpoczęcia studiów (cykl kształcenia), np. „2024/2025”")
        if not self.faculty and self.form != "niestacjonarne":
            found.append("wydział albo kierunek studiów")
        if not self.courses and not self.named:
            found.append("nazwę przedmiotu albo liczbę jego godzin z planu studiów")
        return found


# Wydziały: skrót albo charakterystyczne słowa nazwy w pytaniu → nazwa z zał. 4.
FACULTIES = {
    "Wydział Budownictwa, Inżynierii Środowiska i Architektury": r"\bWBIŚiA\b|\bbudownictw\w*,?\s+inżynierii\s+środ",
    "Wydział Budowy Maszyn i Lotnictwa": r"\bWBMiL\b|\bbudowy\s+maszyn\s+i\s+lotnictw",
    "Wydział Chemiczny": r"\bWCh\b|\bwydzia\w+\s+chemiczn",
    "Wydział Elektrotechniki i Informatyki": r"\bWEiI\b|\belektrotechniki\s+i\s+informatyki",
    "Wydział Matematyki i Fizyki Stosowanej": r"\bWMiFS\b|\bmatematyki\s+i\s+fizyki",
    "Wydział Mechaniczno-Technologiczny w Stalowej Woli": r"\bWMT\b|\bmechaniczno-technologiczn|\bstalow\w+\s+wol",
    "Wydział Zarządzania": r"\bWZ\b|\bwydzia\w+\s+zarządzania",
}


def asked_faculty(question: str) -> str | None:
    return next((name for name, pattern in FACULTIES.items() if re.search(pattern, question, re.IGNORECASE)), None)


def fee_case(question: str, catalog: Catalog, programs: Programs, found: Studies,
             courses: list[CourseRow] | None = None) -> FeeCase:
    """Wyliczenie opłaty za powtarzanie dla pytania i znanych studiów (pytanie ma pierwszeństwo przed profilem).
    `courses`: przedmioty wskazane w rozmowie („jak go nie zdam”) — zamiast dopasowania po słowach pytania."""
    form = asked_form(question) or found.form  # forma z pytania ma pierwszeństwo przed profilem
    if form != found.form:
        found = replace(found, form=form)
    hours = _HOURS.search(question)
    case = FeeCase(found.cycle, form, asked_faculty(question) or found.faculty,
                   ects_in_question=bool(_ECTS.search(question)), asked_hours=int(hours.group(1)) if hours else None)
    candidates = programs_for(found, programs)
    if not case.faculty and found.name:
        # Wydział kierunku nie zależy od cyklu: także z programu innego cyklu niż cykl osoby pytającej.
        case.faculty = next((program.faculty for program in programs.find(found.name) if program.faculty), None)
    if candidates:
        case.faculty = case.faculty or candidates[0].faculty
        if case.faculty and " " not in case.faculty:
            # Skrót wydziału z rozmowy („WEiI”) — nazwa jak w tabeli stawek.
            case.faculty = asked_faculty(case.faculty) or candidates[0].faculty
        if not form and len({program.form for program in candidates}) == 1:
            case.form = form = candidates[0].form
    stationary = form in (None, "stacjonarne")
    if found.cycle and found.cycle not in OLD_CYCLES:
        case.rates = rates(catalog, found.cycle)
        # Zał. 4 podaje stawki tylko dla studiów stacjonarnych: na niestacjonarnych kwotę ustala dziekan.
        case.rate = case.rates.of(case.faculty) if case.rates and stationary else None
    if case.rate and stationary:
        for program in candidates if found.cycle else []:
            if program.form != "stacjonarne":
                continue
            # Specjalność z profilu: bez przedmiotów o tej nazwie z innych specjalności (inne godziny).
            chosen = ([own for own in program.courses if any((own.mk and own.mk == given.mk) or own.name == given.name
                                                             for given in courses)] if courses is not None
                      else matching_courses(question, program, exclude=found.name, block=found.block))
            for course in chosen:
                case.courses.append((course, course.hours * case.rate))
                case.program = program
    if not found.cycle:
        # Bez cyklu nie liczymy kwoty, ale przedmiotu z pytania nie trzeba już podawać (dopytanie tylko o cykl).
        case.named = bool(courses) or any(matching_courses(question, program, exclude=found.name)
                                          for program in candidates)
    case.text, case.allowed, case.expected = _describe(case, found)
    return case


def _course_line(course: CourseRow, fee: float, rate: float) -> str:
    parts = [f"{label} {hours}" for label, hours in (("wykład", course.lecture), ("ćwiczenia", course.exercises),
                                                       ("laboratorium", course.laboratory),
                                                       ("projekt/seminarium", course.project)) if hours]
    return (f"„{course.name}” (semestr {course.semester}): {course.hours} godz. ({', '.join(parts)}) × "
            f"{money(rate)} zł = {money(fee)} zł")


def calculation(case: FeeCase) -> list[str]:
    """Wyliczenie dla każdego dopasowanego przedmiotu: godziny z planu × stawka = kwota."""
    return [_course_line(course, fee, case.rate) for course, fee in case.courses] if case.rate else []


def _describe(case: FeeCase, found: Studies) -> tuple[str, set[str], list[str]]:
    rule = ("Zasada (zasady pobierania opłat, § 16): opłata za powtarzanie zajęć = liczba godzin powtarzanych zajęć × "
            "stawka godzinowa ustalona dla cyklu kształcenia i formy studiów; nie zależy od liczby punktów ECTS. "
            "Wysokość indywidualnej opłaty określa dziekan (§ 18a ust. 1).")
    lines = [f"Wyliczenie systemu (opłata za powtarzanie zajęć). {rule}"]
    allowed: set[str] = set()
    expected: list[str] = []
    if case.ects_in_question:
        lines.append("Pytanie podaje punkty ECTS — napisz wprost, że opłata nie zależy od punktów ECTS, tylko od "
                     "liczby godzin zajęć.")
    if case.cycle in OLD_CYCLES:
        lines.append(f"Dla cyklu {case.cycle} opłatę ustala się według zasad ustalania opłat za powtarzanie zajęć "
                     f"(§ 1 i § 2 ust. 1): {OLD_FORMULA} — bez stawki godzinowej.")
    elif case.form == "niestacjonarne":
        lines.append("Na studiach niestacjonarnych zarządzenie o wysokości opłat nie podaje stawki godzinowej za "
                     "powtarzanie zajęć (zał. 4 dotyczy studiów stacjonarnych) — kwotę ustala dziekan.")
    elif case.rates is not None:
        stated = f"zał. 4 do zarządzenia o wysokości opłat dla cyklu {case.cycle}"
        if case.rate is not None:
            allowed.add(money(case.rate))
            lines.append(f"Stawka godzinowa: {case.faculty} — {money(case.rate)} zł za godzinę ({stated}).")
            if case.asked_hours:
                # Pytanie podaje liczbę powtarzanych godzin (np. same wykłady): ta kwota jest odpowiedzią.
                amount = money(case.asked_hours * case.rate)
                allowed |= {str(case.asked_hours), amount}
                expected.append(amount)
                lines.append(f"Pytanie podaje liczbę powtarzanych godzin: {case.asked_hours} godz. × "
                             f"{money(case.rate)} zł = {amount} zł — podaj tę kwotę.")
            if case.courses:
                rate = case.rate
                lines += calculation(case)
                for course, fee in case.courses:
                    allowed |= {money(fee), str(course.hours)}
                    for hours in (course.lecture, course.exercises, course.laboratory, course.project):
                        if hours:
                            allowed |= {str(hours), money(hours * rate)}
                # Godziny z pytania (część zajęć) mają pierwszeństwo: kwoty całych przedmiotów są wtedy tylko dozwolone.
                expected = expected or [money(fee) for _, fee in case.courses]
                lines.append(f"Godziny z programu studiów: {case.program.name}, {case.program.level}, "
                             f"{case.program.form}, cykl {case.program.cycle} ({case.program.resolution}). Gdy "
                             "powtarza się tylko część zajęć (np. same ćwiczenia), liczy się godziny tej części × "
                             "stawka. " + ("Pasuje kilka przedmiotów — podaj kwotę każdego i poproś o wskazanie, "
                                           "o który chodzi." if len(case.courses) > 1 else ""))
            else:
                lines.append("Liczby godzin przedmiotu nie znamy — podaj stawkę i wzór, i napisz, że trzeba ją "
                             "pomnożyć przez liczbę godzin powtarzanego przedmiotu z planu studiów (karta przedmiotu "
                             "albo USOS).")
        else:
            listing = "; ".join(f"{name} — {money(rate)} zł" for name, rate in case.rates.faculties.items())
            allowed |= {money(rate) for rate in case.rates.faculties.values()}
            lines.append(f"Wydziału nie znamy. Stawki za godzinę w cyklu {case.cycle} ({stated}): {listing}. "
                         "Napisz, że kwota to liczba godzin przedmiotu × stawka wydziału.")
    elif case.cycle:
        lines.append(f"Dla cyklu {case.cycle} w bazie nie ma stawek godzinowych.")
    else:
        lines.append("Cyklu kształcenia nie znamy, więc nie podawaj kwot — wyjaśnij zasadę. Osób przyjętych w latach "
                     "2019/2020 i 2020/2021 dotyczy inna zasada (zasady ustalania opłat za powtarzanie zajęć, § 1 i "
                     f"§ 2 ust. 1): {OLD_FORMULA} — wspomnij o niej w jednym zdaniu.")
    return " ".join(line for line in lines if line), allowed, expected


def fee_question(case: FeeCase) -> str:
    """Dopytanie o wszystkie brakujące dane naraz (pytanie o kwotę bez cyklu kształcenia)."""
    return ("Opłata za powtarzanie zajęć to liczba godzin powtarzanych zajęć × stawka godzinowa wydziału ustalona dla "
            "cyklu kształcenia (zasady pobierania opłat, § 16) — nie zależy od punktów ECTS. Żeby ją policzyć, podaj, "
            "proszę: " + "; ".join(case.missing) + ".")
