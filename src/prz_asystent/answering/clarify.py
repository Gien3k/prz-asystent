"""Dopytanie przy niejednoznaczności: krótkie pytanie z przyciskami wyboru zamiast zgadywania.

Asystent nie zgaduje i nie bierze po cichu danych z profilu USOS, gdy pytanie dotyczy innej osoby albo innego
kierunku. Gdy brakuje parametru, od którego zależy odpowiedź, dopytuje (rodzaj odpowiedzi „dopytanie”, bez modelu):
- kierunek prowadzony na dwóch wydziałach (Mechanika i budowa maszyn, Zarządzanie i inżynieria produkcji: WBMiL
  w Rzeszowie i WMT w Stalowej Woli) albo w kilku stopniach — wybór wariantu;
- semestr innej osoby („jakie zajęcia ma w tym semestrze mój współlokator…”) — wybór numeru semestru;
- kilka osób o nazwisku z pytania (Nowak: pięć osób w kartach KRK) — wybór osoby;
- kilka przedmiotów pasujących do słowa z pytania („jak zaliczyć matematykę?”) — wybór przedmiotu;
- dwuznaczna kontynuacja po pytaniu o prowadzącego („a u mojego współlokatora na mechanice?”) — dwie interpretacje.

Przy odpowiedzi z planem semestru bez wybranej specjalności i przy formie studiów przyjętej domyślnie przyciski stoją
pod odpowiedzią (przełączenie specjalności albo formy).

Każdy przycisk niesie pełne, samodzielne pytanie (`Choice.question`): aplikacja wysyła je jako wybór (bez przepisywania
przez model), więc wynik nie zależy od rozmowy.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from ..programs.match import Studies, asked_level, mentioned_programs, other_person, same_faculty, speciality_core
from ..studia.store import ProgramRow, Studia

MAX_CHOICES = 8
PLACES = {"WBMiL": "Rzeszów", "WMT": "Stalowa Wola"}
LEVELS = {"pierwszego stopnia": "I stopień", "drugiego stopnia": "II stopień", "jednolite magisterskie": "jednolite"}


@dataclass
class Choice:
    label: str  # napis na przycisku
    question: str  # pełne pytanie wysyłane po kliknięciu


@dataclass
class Clarification:
    text: str
    choices: list[Choice] = field(default_factory=list)
    reason: str = ""  # wariant | semestr | osoba | przedmiot | intencja


def with_choice(asked: str, addition: str) -> str:
    """Pytanie z dopisanym wyborem: „Jakie zajęcia są na 2 semestrze? (kierunek …, WBMiL, …)”."""
    return f"{asked.strip().rstrip(' ?.!')} ({addition})?"


def faculty_short(row: ProgramRow, programs: Studia) -> str:
    return getattr(programs, "faculty_of", {}).get(row.code) or row.faculty


def _level_order(level: str) -> int:
    return {"pierwszego stopnia": 0, "drugiego stopnia": 1}.get(level, 2)


def _faculty_label(short: str) -> str:
    place = PLACES.get(short)
    return f"{short} ({place})" if place else short


def variant_clarification(asked: str, found: Studies, programs: Studia, profile_used: bool = False,
                          need_level: bool = True) -> Clarification | None:
    """Kierunek z pytania na kilku wydziałach albo w kilku stopniach, a pytanie (ani profil — pytanie o inną osobę
    albo inny kierunek) nie wskazuje wariantu: przyciski z wariantami (wydział, stopień, a gdy forma nieznana — też
    forma). `need_level`: stopień rozstrzyga odpowiedź (plan semestru, lista przedmiotów)."""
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
    if len(variants) > MAX_CHOICES:  # bez formy: forma domyślnie stacjonarna (przełącznik pod odpowiedzią)
        variants = {(short, level, ""): None for short, level, _ in variants}
    choices = []
    for short, level, form in variants:
        label = ", ".join(part for part in (_faculty_label(short) if short else "",
                                            LEVELS.get(level, level) if level else "", form) if part)
        addition = ", ".join(part for part in (f"kierunek {found.name}", short,
                                               f"studia {level}" if level else "", form) if part)
        choices.append(Choice(label, with_choice(asked, addition)))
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


def variant_switches(asked: str, found: Studies, programs: Studia, shown: ProgramRow) -> list[Choice]:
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
        addition = ", ".join(part for part in (f"kierunek {found.name}", short, f"studia {level}" if level else "",
                                               found.form or "") if part)
        if label:
            choices[variant] = Choice(label, with_choice(asked, addition))
    return list(choices.values())[:MAX_CHOICES]


def semester_clarification(asked: str, row: ProgramRow) -> Clarification | None:
    """Pytanie o zajęcia semestru innej osoby bez numeru semestru: przyciski z semestrami planu."""
    from .studies import with_semester

    semesters = row.plan_semesters or row.semesters
    if not semesters:
        return None
    choices = [Choice(f"{number}. semestr", with_semester(asked, number)) for number in range(1, semesters + 1)]
    level = LEVELS.get(row.level, row.level)
    return Clarification(f"Na którym semestrze jest ta osoba? Kierunek „{row.name}” ({level}, {row.form}) ma "
                         f"{semesters} semestrów, a każdy ma inny plan zajęć.", choices[:12], "semestr")


def speciality_choices(asked: str, row: ProgramRow) -> list[Choice]:
    """Przyciski specjalności pod listą zajęć semestru bez wybranej specjalności."""
    names = sorted({speciality_core(name) for name in row.specialities.values()})
    return [Choice(name, with_choice(asked, f"specjalność: {name}")) for name in names][:MAX_CHOICES]


def form_choices(asked: str, found: Studies, programs: Studia, row: ProgramRow) -> list[Choice]:
    """Przełącznik formy pod odpowiedzią: forma przyjęta domyślnie (stacjonarne), a kierunek ma też drugą."""
    if found.form:
        return []
    others = {other.form for other in programs.find(row.name, row.level, cycle=row.cycle, code=row.code or None)
              if other.form != row.form}
    return [Choice(f"Studia {form}", with_choice(asked, f"studia {form}")) for form in sorted(others)]


def person_clarification(asked: str, people: list[tuple[str, str, str]]) -> Clarification | None:
    """Kilka osób o nazwisku z pytania (bez imienia, które by je rozróżniło): przyciski z osobami."""
    if len(people) < 2:
        return None
    from .people import teacher_phrase

    surnames = sorted({last for _, last, _ in people})
    count = len(people)
    many = f"jest {count} osób" if count >= 5 else f"są {count} osoby"
    text = (f"W kartach przedmiotów KRK {many} o nazwisku {', '.join(surnames)}: "
            + "; ".join(full for _, _, full in people[:MAX_CHOICES]) + ". O którą osobę chodzi?")
    phrase = teacher_phrase(asked)

    def chosen(full: str, first: str, last: str) -> str:
        # Osoba z pytania („dr Trybus”) zastąpiona pełnym zapisem z karty („dr inż. Bartosz Trybus”) — kontynuacje
        # rozmowy („a w semestrze letnim?”) przenoszą wtedy imię.
        if phrase and phrase in asked:
            return asked.replace(phrase, full, 1)
        return with_choice(asked, f"{first} {last}")

    return Clarification(text, [Choice(full, chosen(full, first, last)) for first, last, full in people[:MAX_CHOICES]],
                         "osoba")


def course_clarification(asked: str, names: list[tuple[str, int]], programme: str) -> Clarification | None:
    """Kilka przedmiotów kierunku pasujących do słowa z pytania: przyciski z przedmiotami (nazwa, semestr)."""
    if len(names) < 2:
        return None
    choices = [Choice(f"{name} (sem. {semester})", with_choice(asked, f"przedmiot: „{name}”"))
               for name, semester in names[:MAX_CHOICES]]
    return Clarification(f"Na kierunku „{programme}” do pytania pasuje kilka przedmiotów: "
                         + ", ".join(f"„{name}”" for name, _ in names[:MAX_CHOICES]) + ". O który chodzi?",
                         choices, "przedmiot")


# Kontynuacja bez własnej treści: „a u mojego współlokatora na mechanice?”, „a na budownictwie?”, „a u kolegi?”.
_INTENT = re.compile(r"\bzaj[eę]ci\w*|\bzajęć\b|\bprzedmio\w*|\bplan\w*|\bprowadz\w*|\buczy\b|\bwykład\w*|\begzamin\w*"
                     r"|\bsemestr\w*|\bopłat\w*|\bile\b|\bkiedy\b|\bjak\b|\bgdzie\b|\bco\b|\bczy\b|\bkto\b|\bjakie\b"
                     r"|\bktóre\b|\bzaliczen\w*|\bkoszt\w*|\btrwa\w*", re.IGNORECASE)
_SHORT_FOLLOW = re.compile(r"^\W*(?:a|i|oraz|no|to)\b", re.IGNORECASE)


def intent_clarification(question: str, teacher: str | None, programs: Studia) -> Clarification | None:
    """Po pytaniu o prowadzącego (`teacher`: „dr Kowalik”) krótka kontynuacja z kierunkiem albo inną osobą, bez
    pytania o coś konkretnego („a u mojego współlokatora na mechanice?”): dwie interpretacje do wyboru."""
    if not teacher or not _SHORT_FOLLOW.search(question) or len(question.split()) > 10 or _INTENT.search(question):
        return None
    names = mentioned_programs(question, programs)
    if not names and not other_person(question + " zajęcia"):
        return None
    programme = names[0] if names else None
    where = f"na kierunku {programme}" if programme else "na kierunku tej osoby"
    who = "mój współlokator" if re.search(r"współlokator|wsp[oó]l", question, re.IGNORECASE) else (
        "ta osoba" if other_person(question + " zajęcia") else "studenci")
    level = asked_level(question)
    extra = f", studia {level}" if level else ""
    first = Choice(f"Czy {teacher} prowadzi zajęcia {where}?",
                   f"Jakie przedmioty prowadzi {teacher} {where}{extra}?")
    second = Choice(f"Plan zajęć: {who} {where}",
                    f"Jakie zajęcia ma w tym semestrze {who} {where}{extra}?")
    return Clarification("Pytanie można zrozumieć na dwa sposoby — wybierz, o który chodzi:", [first, second],
                         "intencja")


def strip_choice(question: str) -> str:
    """Pytanie bez dopisanego wyboru w nawiasie (do opisu pytania w aplikacji)."""
    return re.sub(r"\s*\([^()]*\)\?$", "?", question)


__all__ = ["Choice", "Clarification", "course_clarification", "form_choices", "intent_clarification",
           "person_clarification", "semester_clarification", "speciality_choices", "strip_choice",
           "variant_clarification", "with_choice"]
