"""Dopytanie przy niejednoznaczności: krótkie pytanie z przyciskami wyboru zamiast zgadywania.

Asystent nie zgaduje i nie bierze po cichu danych z profilu USOS, gdy pytanie dotyczy innej osoby albo innego
kierunku. Gdy brakuje parametru, od którego zależy odpowiedź, dopytuje (rodzaj odpowiedzi „dopytanie”, bez modelu):
- kierunek prowadzony na dwóch wydziałach (Mechanika i budowa maszyn, Zarządzanie i inżynieria produkcji: WBMiL
  w Rzeszowie i WMT w Stalowej Woli) albo w kilku stopniach — wybór wariantu;
- semestr osoby, gdy nie da się go ustalić — wybór numeru semestru;
- kilka osób o nazwisku z pytania (Nowak: pięć osób w kartach KRK) — wybór osoby;
- kilka przedmiotów pasujących do słowa z pytania („jak zaliczyć matematykę?”) — wybór przedmiotu.

Przy odpowiedzi z planem semestru bez wybranej specjalności i przy wariancie przyjętym domyślnie przyciski stoją pod
odpowiedzią (przełączenie specjalności albo wariantu).

Każdy przycisk niesie akcję na stanie rozmowy (`Choice.action`, zasada Z7): łatkę slotów („sloty”) albo wskazanie
encji („encja”). Napis przycisku jest pełnym zwrotem — nic nie powstaje przez doklejanie fragmentów pytania.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..programs.match import Studies, same_faculty, speciality_core
from ..studia.store import CourseRow, ProgramRow, Studia

MAX_CHOICES = 8
PLACES = {"WBMiL": "Rzeszów", "WMT": "Stalowa Wola"}
LEVELS = {"pierwszego stopnia": "I stopień", "drugiego stopnia": "II stopień", "jednolite magisterskie": "jednolite"}


@dataclass
class Choice:
    label: str  # napis na przycisku
    question: str  # napis w dymku osoby pytającej po kliknięciu
    action: dict[str, Any] | None = None  # akcja na stanie rozmowy (wysyłana zamiast tekstu)


@dataclass
class Clarification:
    text: str
    choices: list[Choice] = field(default_factory=list)
    reason: str = ""  # wariant | semestr | osoba | przedmiot | intencja | odwolanie


def faculty_short(row: ProgramRow, programs: Studia) -> str:
    return getattr(programs, "faculty_of", {}).get(row.code) or row.faculty


def _level_order(level: str) -> int:
    return {"pierwszego stopnia": 0, "drugiego stopnia": 1}.get(level, 2)


def _faculty_label(short: str) -> str:
    place = PLACES.get(short)
    return f"{short} ({place})" if place else short


def _slots(name: str, short: str, level: str, form: str) -> dict[str, Any]:
    slots = {"kierunek": name}
    if short:
        slots["wydzial"] = short
    if level:
        slots["stopien"] = level
    if form:
        slots["forma"] = form
    return {"typ": "sloty", "ustaw": slots}


def variant_clarification(found: Studies, programs: Studia, profile_used: bool = False,
                          need_level: bool = True) -> Clarification | None:
    """Kierunek na kilku wydziałach albo w kilku stopniach, a pytanie (ani profil — pytanie o inną osobę albo inny
    kierunek) nie wskazuje wariantu: przyciski z wariantami (wydział, stopień, a gdy forma nieznana — też forma).
    `need_level`: stopień rozstrzyga odpowiedź (plan semestru, lista przedmiotów)."""
    if not found.name:
        return None
    rows = programs.find(found.name, found.level, found.form, found.cycle, code=found.code)
    if not rows and found.cycle:
        rows = programs.find(found.name, found.level, found.form, code=found.code)
    if found.faculty and not found.code:
        rows = [row for row in rows if same_faculty(row, found.faculty, programs)] or rows
    faculties = sorted({faculty_short(row, programs) for row in rows})
    levels = sorted({row.level for row in rows}, key=_level_order)
    many_faculties = len(faculties) > 1
    many_levels = need_level and len(levels) > 1
    if not many_faculties and not many_levels:
        return None
    variants: dict[tuple[str, str, str], None] = {}
    for row in sorted(rows, key=lambda row: (faculty_short(row, programs), _level_order(row.level),
                                             row.form != "stacjonarne")):
        level = row.level if many_levels or found.level else ""
        form = row.form if not found.form else ""
        variants.setdefault((faculty_short(row, programs) if many_faculties else "", level, form), None)
    if len(variants) > MAX_CHOICES:  # bez formy: forma domyślnie stacjonarna (przełącznik nad tabelą)
        variants = {(short, level, ""): None for short, level, _ in variants}
    choices = []
    for short, level, form in variants:
        label = ", ".join(part for part in (_faculty_label(short) if short else "",
                                            LEVELS.get(level, level) if level else "", form) if part)
        choices.append(Choice(label, label, _slots(found.name, short, level, form)))
    reasons = []
    if many_faculties:
        reasons.append(f"jest prowadzony na dwóch wydziałach: {' i '.join(_faculty_label(short) for short in faculties)}")
    if many_levels:
        reasons.append("ma studia " + " i ".join(levels))
    text = (f"Kierunek „{found.name}” {' oraz '.join(reasons)}, a plan zajęć zależy od wariantu. ")
    if profile_used:
        text += ("Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia "
                 "ani formy studiów z profilu. ")
    text += "Wybierz, o który wariant chodzi:"
    return Clarification(text, choices, "wariant")


def variant_switches(found: Studies, programs: Studia, shown: ProgramRow) -> list[Choice]:
    """Przełączniki pod odpowiedzią z programem przyjętym domyślnie (pytanie o parametr kierunku albo o przedmiot bez
    wydziału czy stopnia): inne warianty kierunku — wydział i stopień — niż pokazany."""
    if not found.name:
        return []
    rows = programs.find(found.name, found.level, found.form, code=found.code)
    if found.faculty and not found.code:
        rows = [row for row in rows if same_faculty(row, found.faculty, programs)] or rows
    current = (faculty_short(shown, programs), shown.level)
    faculties = {faculty_short(row, programs) for row in rows}
    choices: dict[tuple[str, str], Choice] = {}
    for row in sorted(rows, key=lambda row: (faculty_short(row, programs), _level_order(row.level))):
        variant = (faculty_short(row, programs), row.level)
        if variant == current or variant in choices:
            continue
        short = variant[0] if len(faculties) > 1 else ""
        level = row.level if not found.level else ""
        label = ", ".join(part for part in (_faculty_label(short) if short else "",
                                            LEVELS.get(level, level) if level else "") if part)
        if label:
            choices[variant] = Choice(label, label, _slots(found.name, short, level, found.form or ""))
    return list(choices.values())[:MAX_CHOICES]


def semester_clarification(row: ProgramRow, own: bool = False) -> Clarification | None:
    """Semestru osoby nie da się ustalić: przyciski z semestrami planu. `own`: semestr osoby pytającej (brak rocznika
    w profilu albo studia poza planem)."""
    semesters = row.plan_semesters or row.semesters
    if not semesters:
        return None
    choices = [Choice(f"{number}. semestr", f"{number}. semestr", {"typ": "sloty", "ustaw": {"semestr": number}})
               for number in range(1, semesters + 1)]
    level = LEVELS.get(row.level, row.level)
    facts = f"Kierunek „{row.name}” ({level}, {row.form}) ma {semesters} semestrów, a każdy ma inny plan zajęć."
    if own:
        text = ("Nie mogę ustalić Twojego bieżącego semestru (brak rocznika albo studia poza planem). " + facts
                + " Wybierz semestr albo ustaw go w „Twoje studia”.")
    else:
        text = "Na którym semestrze jest ta osoba? " + facts
    return Clarification(text, choices[:12], "semestr")


def speciality_choices(row: ProgramRow) -> list[Choice]:
    """Przyciski specjalności pod listą zajęć semestru bez wybranej specjalności."""
    by_core: dict[str, str] = {}
    for ident, name in sorted(row.specialities.items(), key=lambda item: speciality_core(item[1])):
        by_core.setdefault(speciality_core(name), ident)
    return [Choice(name, f"Specjalność: {name}", {"typ": "sloty", "ustaw": {"specjalnosc": ident}})
            for name, ident in sorted(by_core.items())][:MAX_CHOICES]


def form_choices(found: Studies, programs: Studia, row: ProgramRow) -> list[Choice]:
    """Przełącznik formy pod odpowiedzią: forma przyjęta domyślnie (stacjonarne), a kierunek ma też drugą."""
    if found.form:
        return []
    others = {other.form for other in programs.find(row.name, row.level, cycle=row.cycle, code=row.code or None)
              if other.form != row.form}
    return [Choice(f"Studia {form}", f"Studia {form}", {"typ": "sloty", "ustaw": {"forma": form}})
            for form in sorted(others)]


def person_clarification(people: list[tuple[str, str, str]], intent: str = "przedmioty_osoby",
                         term: str | None = None) -> Clarification | None:
    """Kilka osób o nazwisku z pytania (bez imienia, które by je rozróżniło): przyciski z osobami."""
    if len(people) < 2:
        return None
    surnames = sorted({last for _, last, _ in people})
    count = len(people)
    many = f"jest {count} osób" if count >= 5 else f"są {count} osoby"
    text = (f"W kartach przedmiotów KRK {many} o nazwisku {', '.join(surnames)}: "
            + "; ".join(full for _, _, full in people[:MAX_CHOICES]) + ". O którą osobę chodzi?")
    choices = []
    for _, _, full in people[:MAX_CHOICES]:
        action = {"typ": "encja", "rodzaj": "osoba", "klucz": full, "intencja": intent}
        if term:
            action["okres"] = term
        choices.append(Choice(full, full, action))
    return Clarification(text, choices, "osoba")


def course_clarification(rows: list[CourseRow], programme: ProgramRow, intent: str = "przedmiot",
                         topic: str | None = None) -> Clarification | None:
    """Kilka przedmiotów kierunku pasujących do słowa z pytania: przyciski z przedmiotami (nazwa, semestr)."""
    if len(rows) < 2:
        return None
    from ..dialog.state import course_key

    choices = []
    for course in rows[:MAX_CHOICES]:
        action = {"typ": "encja", "rodzaj": "przedmiot", "klucz": course_key(course.mk, course.name, programme.cycle),
                  "intencja": intent}
        if topic:
            action["temat"] = topic
        choices.append(Choice(f"{course.name} (sem. {course.semester})", course.name, action))
    return Clarification(f"Na kierunku „{programme.name}” do pytania pasuje kilka przedmiotów: "
                         + ", ".join(f"„{course.name}”" for course in rows[:MAX_CHOICES]) + ". O który chodzi?",
                         choices, "przedmiot")


__all__ = ["Choice", "Clarification", "course_clarification", "form_choices", "person_clarification",
           "semester_clarification", "speciality_choices", "variant_clarification", "variant_switches"]
