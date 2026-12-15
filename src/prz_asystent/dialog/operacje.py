"""Operacje rozmowy (reports/plan-prawdziwe-ai.md, 6.1): rejestr zamiast gałęzi na nazwach intencji (zasada A7).

Każda operacja dostaje zadanie po ugruntowaniu (`ZadanieU`: rama, podmiot, encje z linkera albo z odwołania, czas)
i zwraca `Wynik`: status (`ok`, `brak`, `dopytanie`), karty z magazynu studiów, fakty dla redakcji (jedyne źródło
treści odpowiedzi), założenia, informację o braku z najbliższymi trafieniami i przyciski. Operacje wołają istniejące
funkcje kart z argumentami typowanymi — nie czytają tekstu wiadomości (wzmianki połączył już linker).

„przepisy” i opis sekcji karty przedmiotu przez model idą dotychczasową drogą prawną (`answering/prawo.py`).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import date
from typing import Any, Literal

from ..answering import fees, tools
from ..answering.clarify import (Choice, Clarification, course_clarification, form_choices, person_clarification,
                                 semester_clarification, speciality_choices, variant_clarification, variant_switches)
from ..answering.faculty import FormsCard, TopicsCard, faculty_of, forms_for, programme_code, topics_for
from ..answering.people import TeachersCard, teachers_card
from ..answering.studies import ProgramCard, cohort_on_semester, current_semester, program_card
from ..answering.subjects import Subjects, subject_cards
from ..programs.match import Studies, programs_for
from . import czas
from .linker import Brak, Kilka, Pewne, Trafienie, prepare
from .plan import ZadanieU, Zalozenie
from .state import course_key, find_course

Status = Literal["ok", "brak", "dopytanie"]
MAX_PROGRAMMES = 4  # kilka trafień w różnych programach zakresu: do tylu — odpowiedź o wszystkich (plan 5.1)
LIST_ALL = 40  # program z najwyżej tyloma przedmiotami: karta programu pokazuje wszystkie
PARTS = 2  # części jednego przedmiotu bez numeru we wzmiance: do tylu — karty wszystkich, więcej — dopytanie
SECTIONS = {"zaliczenie": ["zaliczenie"], "literatura": ["literatura"], "tresci": ["treści"],
            "wymagania": ["wymagania"], "ects": []}
MODEL_ASPECTS = ("zaliczenie", "literatura", "tresci", "wymagania")  # opis sekcji karty pisze model z kontrolami
TERMS = {"teraz": "teraz", "zimowy": "zimowy", "letni": "letni", "caly": "wszystkie"}


@dataclass
class Karty:
    program: ProgramCard | None = None
    subjects: Subjects | None = None
    teachers: TeachersCard | None = None
    forms: FormsCard | None = None
    topics: TopicsCard | None = None
    fee: Any = None
    tool: dict[str, Any] | None = None

    @property
    def puste(self) -> bool:
        return all(getattr(self, name) is None for name in ("program", "subjects", "teachers", "forms", "topics",
                                                             "fee", "tool"))


@dataclass(frozen=True)
class Fakt:
    rodzaj: str  # kierunek | semestr | przedmiot | osoba | liczba | tytul | rocznik | konsultacje | tekst
    etykieta: str
    wartosc: str
    kluczowy: bool = False  # fakt, który tekst odpowiedzi musi zawierać (kontrola wierności narratora)


@dataclass
class BrakInfo:
    czego: str  # „przedmiotu „kwantową teorię pola””
    gdzie: str | None = None  # zakres szukania
    najblizsze: list[str] = field(default_factory=list)
    powod: str | None = None  # „pierwszy rocznik tych studiów w planach to 2025/2026”
    dostepne: list[str] = field(default_factory=list)  # roczniki do przycisków
    nazwa: str | None = None  # encja, której dotyczy brak („Pracownia problemowa II”)
    kiedy: str | None = None  # przesunięcie w czasie („rok wcześniej”)
    dodatkowo: str | None = None  # zdanie o dostępnym roczniku („koordynatorem jest tam …”)
    karta: str | None = None  # rocznik karty dołączonej mimo braku (druga interpretacja czasu)


@dataclass
class Wynik:
    co: str
    status: Status
    karty: Karty = field(default_factory=Karty)
    fakty: list[Fakt] = field(default_factory=list)
    zalozenia: list[Zalozenie] = field(default_factory=list)
    brak: BrakInfo | None = None
    przyciski: list[Choice] = field(default_factory=list)
    dopytanie: Clarification | None = None
    tekst: str | None = None  # tekst z funkcji danych (narzędzia, opłata) albo z drogi prawnej
    odpowiedz: Any = None  # Response drogi prawnej (cytaty, rozumowanie)
    tekst_modelu: bool = False
    zadanie: ZadanieU | None = None
    notatki: list[str] = field(default_factory=list)  # do „Pokaż rozumowanie”
    zrodla: list[Any] = field(default_factory=list)  # Citation (kalkulator, opłata)


@dataclass
class Zasoby:
    """Co operacje dostają z tury: asystent (magazyn, katalog, model, droga prawna), dzień, konto osoby pytającej."""

    asystent: Any
    dzien: date
    profil: Any = None  # Profile z USOS (konto) albo None
    mine: Studies | None = None  # studia z profilu rozwiązane w magazynie
    historia: list[Any] | None = None
    postep: Callable[[str, dict[str, Any]], None] | None = None
    stan: Any = None  # stan rozmowy przed turą
    rocznik: str | None = None  # rocznik wybrany w aplikacji
    wiadomosc: str = ""  # wiadomość osoby (albo napis przycisku)
    rozumiem: str | None = None  # pełne przeformułowanie od modelu
    wczesna: Any = None  # analiza pytania prawnego uruchomiona razem z rozumieniem (Future)

    @property
    def store(self) -> Any:
        return self.asystent.programs

    @property
    def catalog(self) -> Any:
        return self.asystent.searcher.catalog


@dataclass(frozen=True)
class Operacja:
    nazwa: str
    argument: str | None  # przedmiot | osoba | sprawa | None — encja, o którą dopytać, gdy jej brak
    rodzaj: str  # program | encja | osoba | sprawa | narzedzie | prawo
    etykieta: str  # opis w bloku kontekstu modelu („Poprzednio: … → kto_prowadzi (…)”)
    wykonaj: Callable[[ZadanieU, Zasoby], Wynik]
    rama: bool = False  # operacja o programie: powtarzana w nowej ramie („a na 3?”, „a u mnie?”)
    argument_wymagany: bool = True
    semestr: bool = False  # operacja o jednym semestrze planu (czas: semestr przesunięty, 1. semestr domyślnie)
    zbiorcza: bool = False  # kilka zadań tej operacji w jednej wiadomości to jedno wyliczenie dla kilku przedmiotów
    godziny: bool = False  # wzmianka przedmiotu może nieść liczbę godzin („30 godzin wykładu”) zamiast nazwy


# --- pomocnicze

def studies_of(z: ZadanieU, zs: Zasoby) -> Studies:
    """Studia z ramy zadania (z profilu — z id USOS, początkiem studiów i specjalnością)."""
    return z.rama.to_studies(zs.mine if z.podmiot.mode == "self" else None)


def row_studies(row: Any, store: Any, block: str | None = None) -> Studies:
    short = (getattr(store, "faculty_of", {}) or {}).get(row.code) if row.code else None
    return Studies(name=row.name, level=row.level, form=row.form, cycle=row.cycle, faculty=short, code=row.code,
                   block=block)


def _ask(z: ZadanieU, text: str, choices: list[Choice] | None = None, reason: str = "argument") -> Wynik:
    return Wynik(z.co, "dopytanie", dopytanie=Clarification(text, choices or [], reason), zadanie=z)


def _missing(z: ZadanieU, what: str) -> Wynik:
    texts = {"przedmiot": "O który przedmiot chodzi? Napisz jego nazwę albo wybierz z listy pokazanej wyżej.",
             "osoba": "O którą osobę chodzi? Napisz nazwisko prowadzącego.",
             "sprawa": "W jakiej sprawie potrzebujesz formularza (np. urlop, IOS, wznowienie studiów)?",
             "kierunek": "O który kierunek chodzi? Napisz jego nazwę (i stopień, jeśli kierunek ma kilka)."}
    return _ask(z, texts.get(what, "Doprecyzuj, proszę, o co chodzi."), reason=what)


def _not_found(z: ZadanieU, what: str, found: Brak, where: str | None, intent: str) -> Wynik:
    """Wzmianki nie da się połączyć z magazynem: brak z najbliższymi trafieniami (przyciski), bez podstawiania."""
    choices = []
    for hit in found.najblizsze[:3]:
        if hit.rodzaj == "przedmiot" and hit.program is not None:
            action = {"typ": "encja", "rodzaj": "przedmiot", "klucz": hit.klucz, "intencja": intent}
            choices.append(Choice(f"„{hit.nazwa}” ({hit.program.name})", hit.nazwa, action))
        elif hit.rodzaj == "osoba":
            choices.append(Choice(hit.nazwa, hit.nazwa, {"typ": "encja", "rodzaj": "osoba", "klucz": hit.klucz,
                                                          "intencja": intent}))
    info = BrakInfo(f"{what} „{found.wzmianka}”", where, [hit.nazwa for hit in found.najblizsze[:3]])
    facts = [Fakt("wzmianka", what, found.wzmianka, True)] + [Fakt("najblizsze", "najbliższe", hit.nazwa)
                                                              for hit in found.najblizsze[:3]]
    return Wynik(z.co, "brak", fakty=facts, brak=info, przyciski=choices, zadanie=z)


def _representative(hits: list[Trafienie], store: Any, day: date) -> list[Trafienie]:
    """Jedno trafienie na kierunek (program): stacjonarne, rocznik, który teraz jest na semestrze przedmiotu, a bez
    niego najnowszy (edycja poza własnym programem — `cohort_on_semester`)."""
    by_programme: dict[tuple[str, str], list[Trafienie]] = {}
    for hit in hits:
        by_programme.setdefault((hit.program.name, hit.program.level), []).append(hit)
    chosen = []
    for group in by_programme.values():
        stationary = [hit for hit in group if hit.program.form == "stacjonarne"] or group
        semester = stationary[0].kurs.semester or 1
        cohort = czas.rocznik_na_semestrze(store, stationary[0].program, semester, day)
        same = [hit for hit in stationary if hit.program.cycle == cohort]
        pool = same or sorted(stationary, key=lambda hit: hit.program.cycle, reverse=True)
        names = list(dict.fromkeys(hit.nazwa for hit in pool if hit.program.cycle == pool[0].program.cycle))
        chosen += [next(hit for hit in pool if hit.nazwa == name and hit.program.cycle == pool[0].program.cycle)
                   for name in names]
    return chosen


def courses_of(z: ZadanieU, zs: Zasoby, intent: str) -> tuple[list[tuple[Any, Any]], Wynik | None]:
    """(program, przedmiot) zadania: z odwołania (numery, `to_samo`) albo z linkera. Kilka przedmiotów jednego
    programu — dopytanie z przyciskami; kilka programów zakresu (do MAX_PROGRAMMES) — wszystkie; brak — wynik
    „nie znaleziono” z najbliższymi."""
    store = zs.store
    if z.odwolanie:
        pairs = [found for entity in z.odwolanie if entity.kind == "przedmiot"
                 and (found := find_course(store, entity.key, z.rama)) is not None]
        if pairs:
            return pairs, None
    matched = z.przedmioty
    if matched is None:
        return [], _missing(z, "przedmiot")
    where = z.zakres.opis if z.zakres is not None else None
    if isinstance(matched, Brak):
        return [], _not_found(z, "przedmiotu", matched, where, intent)
    hits = matched.trafienia if isinstance(matched, Pewne) else matched.kandydaci
    if all(hit.poza_zakresem for hit in hits) and (english := _english_pairs(z, zs)):
        return english, None
    programmes = {(hit.program.name, hit.program.level) for hit in hits}
    if isinstance(matched, Pewne) or len(programmes) > 1:
        chosen = _frame_hits(hits, z) if len(programmes) == 1 else _representative(hits, store, zs.dzien)
        return _in_programmes(chosen, z, intent)
    return _one_programme(hits, z, zs, intent)


def _english_pairs(z: ZadanieU, zs: Zasoby) -> list[tuple[Any, Any]]:
    """Program ramy po angielsku (Civil engineering, Clean Energy): przedmioty, w których kartach są wyrazy polskiej
    wzmianki („mechanikę budowli”) — zamiast przedmiotu o polskiej nazwie z innego kierunku."""
    found = studies_of(z, zs)
    rows = programs_for(found, zs.store) if found.name and z.wzmianka else []
    row = next((row for row in rows if row.form == "stacjonarne"), rows[0]) if rows else None
    course = next((course for course in row.courses if course.mk), None) if row is not None else None
    card = zs.store.card(course.mk, row.cycle, course.card_format, fetch=False) if course is not None else None
    if card is None or not (card.language or "").startswith("angiel"):
        return []
    from .linker import linker_for

    hits = linker_for(zs.store).czesciowe(z.wzmianka, (row,))
    chosen = list({hit.nazwa: hit for hit in hits}.values())[:2]
    return [(hit.program, hit.kurs) for hit in chosen]


def _in_programmes(chosen: list[Trafienie], z: ZadanieU, intent: str) -> tuple[list[tuple[Any, Any]], Wynik | None]:
    """Przedmiot w kilku programach zakresu: do MAX_PROGRAMMES — wszystkie, więcej — dopytanie o kierunek."""
    if len({(hit.program.name, hit.program.level) for hit in chosen}) <= MAX_PROGRAMMES:
        return [(hit.program, hit.kurs) for hit in chosen], None
    names = sorted({hit.program.name for hit in chosen})
    return [], _ask(z, f"„{z.wzmianka or 'Ten przedmiot'}” jest na wielu kierunkach ({', '.join(names[:6])}"
                       f"{', …' if len(names) > 6 else ''}). Na którym?",
                    [Choice(name, name, {"typ": "sloty", "ustaw": {"kierunek": name}, "intencja": intent})
                     for name in names[:6]], "kierunek")


def _one_programme(hits: list[Trafienie], z: ZadanieU, zs: Zasoby,
                   intent: str) -> tuple[list[tuple[Any, Any]], Wynik | None]:
    """Kilka różnych przedmiotów jednego programu: dwie części jednego przedmiotu („Mechanika lotu 1” i „2”) — obie
    karty; więcej części („sieci komputerowe” — I, II, III) albo różne przedmioty — dopytanie."""
    chosen = _frame_hits(hits, z) if z.rama.cycle else _representative(hits, zs.store, zs.dzien)
    unique = list({hit.nazwa: hit for hit in chosen}.values())
    if 1 < len(unique) <= PARTS and len({prepare(hit.nazwa).wyrazy for hit in unique}) == 1:
        return [(hit.program, hit.kurs) for hit in unique], None
    which = course_clarification([hit.kurs for hit in unique], unique[0].program, intent,
                                 z.aspekt if z.aspekt in MODEL_ASPECTS else None)
    if which is None:
        return [(unique[0].program, unique[0].kurs)], None
    return [], Wynik(z.co, "dopytanie", dopytanie=which, zadanie=z)


def _frame_hits(hits: list[Trafienie], z: ZadanieU) -> list[Trafienie]:
    """Trafienia w programie ramy: rocznik i forma ramy, a bez nich — stacjonarne, najnowszy rocznik."""
    frame = z.rama
    exact = [hit for hit in hits if (not frame.cycle or hit.program.cycle == frame.cycle)
             and (not frame.form or hit.program.form == frame.form)]
    pool = exact or hits
    stationary = [hit for hit in pool if hit.program.form == "stacjonarne"] or pool
    latest = max(hit.program.cycle for hit in stationary)
    in_cycle = [hit for hit in stationary if hit.program.cycle == latest] if not frame.cycle else stationary
    return list({hit.nazwa: hit for hit in in_cycle}.values())


def people_of(z: ZadanieU, zs: Zasoby, intent: str) -> tuple[list[tuple[str, str, str]], Wynik | None]:
    if z.odwolanie:
        known = {full: (first, last, full) for first, last, full in zs.store.people()} if hasattr(
            zs.store, "people") else {}
        people = [known[entity.key] for entity in z.odwolanie if entity.kind == "osoba" and entity.key in known]
        if people:
            return people, None
    matched = z.osoby
    if matched is None:
        return [], _missing(z, "osoba")
    if isinstance(matched, Brak):
        return [], _not_found(z, "osoby", matched, None, intent)
    if isinstance(matched, Kilka):
        people = [hit.osoba for hit in matched.kandydaci if hit.osoba]
        which = person_clarification(people, intent, TERMS.get(z.okres or ""))
        if which is not None:
            return [], Wynik(z.co, "dopytanie", dopytanie=which, zadanie=z)
    return [hit.osoba for hit in matched.trafienia if hit.osoba], None


def _program_facts(card: ProgramCard, exams: bool) -> list[Fakt]:
    row = card.program
    facts = [Fakt("kierunek", "kierunek", row.name, True), Fakt("stopien", "stopień", row.level),
             Fakt("forma", "forma", row.form), Fakt("rocznik", "rocznik", row.cycle)]
    if card.semester:
        facts.append(Fakt("semestr", "semestr", f"{card.semester}. semestr", True))
        names = list(dict.fromkeys(course.name for course in card.courses))
        facts.append(Fakt("liczba", "przedmiotów", str(len(names))))
        if card.plan is not None:
            facts += [Fakt("liczba", "godzin", str(card.plan.hours)), Fakt("liczba", "ECTS", f"{card.plan.ects:g}")]
        facts += [Fakt("przedmiot", "egzamin" if course.assessment == "egzamin" else "przedmiot", course.name,
                       exams and course.assessment == "egzamin") for course in card.courses]
    else:
        for label, value in (("semestrów", row.semesters), ("ECTS", row.ects), ("godzin", row.hours),
                             ("tytuł zawodowy", row.title), ("godzin praktyki", row.practice_hours)):
            if value:
                facts.append(Fakt("liczba" if isinstance(value, (int, float)) else "tytul", label, f"{value}"))
    return facts


def _subject_facts(subjects: Subjects, who: bool) -> list[Fakt]:
    facts = []
    for item in subjects.cards:
        course = item.course
        facts += [Fakt("przedmiot", "przedmiot", course.name, True), Fakt("kierunek", "kierunek", item.program.name),
                  Fakt("semestr", "semestr", f"{course.semester}. semestr"), Fakt("liczba", "ECTS", f"{course.ects:g}"),
                  Fakt("tekst", "zaliczenie", course.assessment or ""), Fakt("rocznik", "rocznik", item.program.cycle)]
        card = item.card
        if card is not None and card.coordinator:
            facts.append(Fakt("osoba", "koordynator", card.coordinator, who))
        if card is not None:
            facts += [Fakt("osoba", "prowadzący", line) for line in card.teachers[:8]]
    return facts


def _teacher_facts(card: TeachersCard) -> list[Fakt]:
    facts = []
    for person in card.people:
        facts += [Fakt("osoba", "osoba", person.full, True), Fakt("liczba", "przedmiotów", str(person.count))]
        facts += [Fakt("przedmiot", "przedmiot", item.name) for item in person.courses[:12]]
    facts += [Fakt("konsultacje", "konsultacje", line) for line in card.consultations[:3]]
    return facts


# --- operacje o programie

def _plan_question(z: ZadanieU, zs: Zasoby, found: Any, semester: int | None) -> Wynik | None:
    """Dopytanie przed planem cudzych studiów: wariant kierunku, a bez semestru i rocznika — semestr."""
    if found.from_profile:
        return None
    variant = variant_clarification(found, zs.store, profile_used=zs.profil is not None)
    if variant is not None:
        return Wynik(z.co, "dopytanie", dopytanie=variant, zadanie=z)
    explicit_cycle = z.rama.origin.get("cycle") in ("pytanie", "wybor") or bool(zs.rocznik)
    if semester or explicit_cycle:
        return None
    rows = programs_for(found, zs.store) or (programs_for(replace(found, cycle=None), zs.store) if found.cycle else [])
    row = next((row for row in rows if row.form == "stacjonarne"), rows[0]) if rows else None
    which = semester_clarification(row) if row is not None else None
    return Wynik(z.co, "dopytanie", dopytanie=which, zadanie=z) if which is not None else None


def _plan_card(z: ZadanieU, zs: Zasoby, found: Any, semester: int | None, source: str | None,
               notes: list[str]) -> Any:
    """Karta planu semestru; rocznik bez podanego w pytaniu — ten, który jest teraz na tym semestrze."""
    derived = False
    if semester and not found.cycle:
        if on := cohort_on_semester(found, zs.store, semester, zs.dzien):
            found, derived = replace(found, cycle=on), True
            notes.append(f"Rocznik {on} — ten rocznik jest teraz na {semester}. semestrze albo najbliżej niego "
                         "(pytanie nie podaje rocznika).")
    if not semester:
        semester, source = current_semester(found, zs.store, zs.dzien)
    card = program_card("", zs.store, found, semester=semester, semester_list=True, semester_source=source)
    if card is not None and derived:
        card.assumed_cycle = True
    return card


def _plan(z: ZadanieU, zs: Zasoby, exams: bool = False) -> Wynik:
    if z.brak_czasu:
        return Wynik(z.co, "brak", brak=BrakInfo("planu", powod=z.brak_czasu),
                     fakty=[Fakt("tekst", "powód", z.brak_czasu, True)], zadanie=z)
    found = studies_of(z, zs)
    if not found.name:
        return _missing(z, "kierunek")
    origin = z.rama.origin.get("semester")
    semester, source = (z.rama.semester, "pytanie") if z.rama.semester and origin != "profil" else (None, None)
    asked = _plan_question(z, zs, found, semester)
    if asked is not None:
        return asked
    notes: list[str] = []
    card = _plan_card(z, zs, found, semester, source, notes)
    if card is None:
        return Wynik(z.co, "brak", brak=BrakInfo(f"planu kierunku „{found.name}”"), zadanie=z,
                     fakty=[Fakt("kierunek", "kierunek", found.name, True)])
    if card.semester_unknown and (which := semester_clarification(card.program, own=True)) is not None:
        return Wynik(z.co, "dopytanie", Karty(program=card), dopytanie=which, zadanie=z)
    choices = []
    if card.plan is not None and not card.plan.complete and not card.block:
        choices = speciality_choices(card.program)
    return Wynik(z.co, "ok", Karty(program=card), _program_facts(card, exams), list(z.zalozenia), przyciski=choices,
                 zadanie=z, notatki=notes)


def _exams(z: ZadanieU, zs: Zasoby) -> Wynik:
    return _plan(z, zs, exams=True)


def _program(z: ZadanieU, zs: Zasoby) -> Wynik:
    store = zs.store
    found = studies_of(z, zs)
    if not found.name:
        return _missing(z, "kierunek")
    card = program_card("", store, found)
    if card is not None and not card.courses:
        names = list(dict.fromkeys(course.name for course in card.program.courses))
        if 0 < len(names) <= LIST_ALL:
            # „Jakie przedmioty są w programie Szkoły Doktorskiej?” — mały program: lista wszystkich przedmiotów.
            card = program_card("", store, found, card.program.courses) or card
    if card is None:
        return Wynik(z.co, "brak", brak=BrakInfo(f"programu kierunku „{found.name}”"), zadanie=z,
                     fakty=[Fakt("kierunek", "kierunek", found.name, True)])
    choices = []
    if not found.from_profile:
        choices = variant_switches(found, store, card.program) + form_choices(found, store, card.program)
    return Wynik(z.co, "ok", Karty(program=card), _program_facts(card, False), list(z.zalozenia), przyciski=choices,
                 zadanie=z)


# --- operacje o przedmiocie

def _editions(pairs: list[tuple[Any, Any]], z: ZadanieU, zs: Zasoby) -> tuple[list[tuple[Any, Any]], Wynik | None]:
    """„Rok wcześniej”, „dwa lata temu”: ten sam przedmiot w roczniku przesuniętym o `rok` (czas.poprzednia_edycja)."""
    if not z.rok:
        return pairs, None
    moved = []
    for row, course in pairs:
        edition = czas.poprzednia_edycja(zs.store, row, course, z.rok)
        if edition.wartosc is None:
            facts = [Fakt("przedmiot", "przedmiot", course.name, True), Fakt("rocznik", "rocznik osoby", row.cycle),
                     Fakt("tekst", "powód", edition.powod or "", True)]
            facts += [Fakt("rocznik", "dostępny rocznik", cycle) for cycle in edition.dostepne]
            choices, extra = [], None
            for cycle in edition.dostepne[:3]:
                other = next((czas.ten_sam_przedmiot(other_row.courses, course) for other_row in zs.store.rows
                              if other_row.name == row.name and other_row.level == row.level
                              and other_row.form == row.form and other_row.cycle == cycle), None)
                if other is not None:
                    choices.append(Choice(f"Rocznik {cycle}", f"„{course.name}” — rocznik {cycle}",
                                          {"typ": "encja", "rodzaj": "przedmiot", "intencja": z.co,
                                           "klucz": course_key(other.mk, other.name, cycle)}))
                    card = zs.store.card(other.mk, cycle, other.card_format, fetch=False) if other.mk else None
                    if extra is None and card is not None and card.coordinator:
                        extra = f"w roczniku {cycle} koordynatorem jest {card.coordinator}"
                        facts.append(Fakt("osoba", "koordynator", card.coordinator))
            when = "rok wcześniej" if z.rok == -1 else "rok później" if z.rok == 1 else (
                f"{abs(z.rok)} lata {'wcześniej' if z.rok < 0 else 'później'}")
            info = BrakInfo(f"przedmiotu „{course.name}” {when}", powod=edition.powod, dostepne=edition.dostepne,
                            nazwa=course.name, kiedy=when, dodatkowo=extra)
            return [], Wynik(z.co, "brak", fakty=facts, brak=info, przyciski=choices, zadanie=z, karty=Karty())
        moved.append(edition.wartosc)
    return moved, None


def _subjects(pairs: list[tuple[Any, Any]], zs: Zasoby, intents: list[str], block: str | None) -> Subjects | None:
    merged: Subjects | None = None
    for row, course in pairs:
        made = subject_cards("", zs.store, row_studies(row, zs.store, block), courses=[course], intents=intents,
                             fetch=True)
        if made is None:
            continue
        if merged is None:
            merged = made
        else:
            merged = replace(merged, cards=merged.cards + made.cards)
    return merged


def _subject_op(z: ZadanieU, zs: Zasoby, who: bool) -> Wynik:
    pairs, early = courses_of(z, zs, z.co)
    if early is not None:
        return early
    intents = ["prowadzący"] if who else SECTIONS.get(z.aspekt or "", [])
    asked, (pairs, early) = pairs, _editions(pairs, z, zs)
    if early is not None:
        # Druga interpretacja czasu względnego (decyzja 3): bez edycji przesuniętej — karta edycji z rocznika ramy
        # („w tamtym semestrze” = gdy przedmiot był w Twoim roczniku), nazwana w tekście braku.
        own = _subjects(asked, zs, intents, z.rama.speciality)
        if own is not None and own.cards and early.brak is not None:
            early.karty = Karty(subjects=own)
            early.brak = replace(early.brak, karta=own.cards[0].program.cycle)
        return early
    subjects = _subjects(pairs, zs, intents, z.rama.speciality)
    if subjects is None or not subjects.cards:
        names = ", ".join(f"„{course.name}”" for _, course in pairs)
        return Wynik(z.co, "brak", brak=BrakInfo(f"karty przedmiotu {names}"), zadanie=z,
                     fakty=[Fakt("przedmiot", "przedmiot", course.name, True) for _, course in pairs])
    assumed = list(z.zalozenia)
    if z.rok:
        cycle = subjects.cards[0].program.cycle
        other = "w bieżącej edycji"
        assumed.append(Zalozenie("znaczenie", cycle, f"„{'rok wcześniej' if z.rok < 0 else 'rok później'}” rozumiem "
                                                    f"jako {'poprzednią' if z.rok < 0 else 'kolejną'} edycję "
                                                    f"przedmiotu: rocznik {cycle}.",
                                 {"typ": "encja", "rodzaj": "przedmiot", "intencja": z.co,
                                  "klucz": course_key(pairs[0][1].mk, pairs[0][1].name, z.rama.cycle or cycle)},
                                 f"Pokaż {other}"))
    model = not who and z.aspekt in MODEL_ASPECTS
    return Wynik(z.co, "ok", Karty(subjects=subjects), _subject_facts(subjects, who), assumed, zadanie=z,
                 tekst_modelu=model)


def _subject(z: ZadanieU, zs: Zasoby) -> Wynik:
    made = _subject_op(z, zs, who=False)
    if made.tekst_modelu and made.status == "ok":
        return zs.asystent.opis_karty(made, z, zs)
    return made


def _who_teaches(z: ZadanieU, zs: Zasoby) -> Wynik:
    return _subject_op(z, zs, who=True)


# --- operacje o osobie

def _person_op(z: ZadanieU, zs: Zasoby, consultations: bool) -> Wynik:
    people, early = people_of(z, zs, z.co)
    if early is not None:
        return early
    day = zs.dzien
    if z.rok:
        try:
            day = day.replace(year=day.year + z.rok)
        except ValueError:  # 29 lutego
            day = day.replace(year=day.year + z.rok, day=28)
    term = TERMS.get(z.okres or "") or ("wszystkie" if z.rok and not z.okres else None)
    found = studies_of(z, zs) if not z.rama.empty else None
    card = teachers_card("", zs.store, found, day, people=people, term=term, programme=z.gdzie, level=z.gdzie_stopien,
                         skip=z.poza)
    if card is None or not card.people:
        return Wynik(z.co, "brak", brak=BrakInfo("zajęć osoby " + ", ".join(full for _, _, full in people)),
                     zadanie=z, fakty=[Fakt("osoba", "osoba", full, True) for _, _, full in people])
    assumed = list(z.zalozenia)
    if z.rok:
        year = czas.nazwa_roku(czas.rok_osoby(zs.dzien, z.rok))
        assumed.append(Zalozenie("znaczenie", year, f"Zajęcia w roku akademickim {year}.", None, None))
    return Wynik(z.co, "ok", Karty(teachers=card), _teacher_facts(card), assumed, zadanie=z)


def _teacher_courses(z: ZadanieU, zs: Zasoby) -> Wynik:
    return _person_op(z, zs, consultations=False)


def _consultations(z: ZadanieU, zs: Zasoby) -> Wynik:
    return _person_op(z, zs, consultations=True)


# --- formularze, zagadnienia, narzędzia, opłata

def _forms(z: ZadanieU, zs: Zasoby) -> Wynik:
    matched = z.sprawy
    if matched is None:
        return _missing(z, "sprawa")
    if isinstance(matched, Brak):
        return Wynik(z.co, "brak", brak=BrakInfo(f"formularza w sprawie „{matched.wzmianka}”"), zadanie=z,
                     fakty=[Fakt("wzmianka", "sprawa", matched.wzmianka, True)])
    hits = matched.trafienia if isinstance(matched, Pewne) else matched.kandydaci
    found = studies_of(z, zs)
    # Wydział z wiadomości, z kierunku ramy (kod KRK), a bez kierunku — z ramy albo z profilu (skrót jak na stronach
    # wydziałów).
    faculty = z.wydzial or faculty_of("", found, zs.store) or faculty_of("", replace(found, faculty=z.rama.faculty),
                                                                         zs.store)
    card = forms_for(zs.store, faculty, [hit.klucz for hit in hits], programme_code(found, zs.store), found.level)
    if card is None or not card.forms:
        return Wynik(z.co, "brak", brak=BrakInfo(f"formularza w sprawie „{hits[0].nazwa}”", faculty), zadanie=z,
                     fakty=[Fakt("tekst", "sprawa", hits[0].nazwa, True)])
    facts = [Fakt("tytul", "formularz", form.shown, number == 0) for number, form in enumerate(card.forms[:6])]
    facts.append(Fakt("tekst", "wydział", card.faculty or "uczelnia"))
    return Wynik(z.co, "ok", Karty(forms=card), facts, list(z.zalozenia), zadanie=z)


def _topics(z: ZadanieU, zs: Zasoby) -> Wynik:
    found = studies_of(z, zs)
    if not found.name:
        return _missing(z, "kierunek")
    card = topics_for(zs.store, found, found.level)
    if card is None or not card.topics:
        return Wynik(z.co, "brak", brak=BrakInfo(f"zagadnień na egzamin dyplomowy kierunku „{found.name}”"),
                     zadanie=z, fakty=[Fakt("kierunek", "kierunek", found.name, True)])
    facts = [Fakt("kierunek", "kierunek", card.programme, True), Fakt("liczba", "zagadnień", str(len(card.topics)))]
    return Wynik(z.co, "ok", Karty(topics=card), facts, list(z.zalozenia), zadanie=z)


def _tool(z: ZadanieU, zs: Zasoby, tool: str, topic: str = "", chosen: set[str] | None = None,
          semester: int | None = None) -> Wynik:
    found = studies_of(z, zs)
    if tool != "tresci" and not found.name:
        return _missing(z, "kierunek")
    made = tools.answer(topic, zs.store, zs.catalog, found, zs.dzien, tool=tool, semester=semester, chosen=chosen)
    if made is None:
        return Wynik(z.co, "brak", brak=BrakInfo({"kalkulator": "danych do kalkulatora",
                                                  "specjalnosci": "specjalności do porównania",
                                                  "tresci": f"tematu „{topic}”"}[tool]), zadanie=z,
                     fakty=[Fakt("tekst", "temat", topic or tool, True)])
    citations = list(made.entries)
    facts = [Fakt("tekst", "wynik", made.text, True)]
    return Wynik(z.co, "ok", Karty(tool=made.data), facts, list(z.zalozenia), tekst=made.text, zadanie=z,
                 zrodla=citations)


def _calculator(z: ZadanieU, zs: Zasoby) -> Wynik:
    if not studies_of(z, zs).name:
        return _fee(z, zs)  # bez kierunku nie ma planu do kalkulatora — zasada opłaty i to, czego brakuje
    chosen, pairs = None, []
    if z.przedmioty is not None or z.odwolanie:
        pairs, early = courses_of(z, zs, z.co)
        if early is not None and early.status != "dopytanie":
            return early
        chosen = {course.name for _, course in pairs} or None
    # Semestr wybranych przedmiotów (jeden), a bez nich — semestr ramy z rozmowy; z profilu — bieżący.
    semesters = {course.semester for _, course in pairs if course.semester}
    semester = (semesters.pop() if len(semesters) == 1 else
                z.rama.semester if z.rama.origin.get("semester") not in (None, "profil") else None)
    made = _tool(z, zs, "kalkulator", chosen=chosen, semester=semester)
    if pairs and made.status == "ok":
        _with_fee(made, z, zs, [course for _, course in pairs])
    return made


def _with_fee(made: Wynik, z: ZadanieU, zs: Zasoby, courses: list[Any]) -> None:
    """Kalkulator z przedmiotem („ile zapłacę, jak go nie zdam?”): wyliczenie opłaty za powtarzanie obok długu ECTS."""
    fee = fees.fee_case("", zs.catalog, zs.store, studies_of(z, zs), courses=courses)
    if not fee.expected:
        return
    made.tekst = (made.tekst or "") + "\n\nOpłata za powtarzanie: " + "; ".join(fees.calculation(fee)) + "."
    made.karty = replace(made.karty, fee=fee)
    made.fakty += [Fakt("liczba", "kwota", amount, True) for amount in fee.expected]


def _content(z: ZadanieU, zs: Zasoby) -> Wynik:
    if not z.temat:
        return _ask(z, "Jakiego tematu szukasz w programie (np. uczenie maszynowe, SAP, sieci neuronowe)?", reason="temat")
    made = _tool(z, zs, "tresci", topic=z.temat)
    found = studies_of(z, zs)
    if made.status == "ok" and found.name:
        pairs = _content_pairs(made.karty.tool or {}, zs)
        subjects = _subjects(pairs, zs, [], z.rama.speciality) if pairs else None
        if subjects is not None and subjects.cards:
            made.karty = replace(made.karty, subjects=replace(subjects, searched=True))
    return made


def _content_pairs(data: dict[str, Any], zs: Zasoby, limit: int = 2) -> list[tuple[Any, Any]]:
    """(program, przedmiot) z wyników wyszukiwania treści (kod karty i rocznik) — karty obok listy."""
    pairs = []
    for item in data.get("wyniki", [])[:limit]:
        found = find_course(zs.store, course_key(item.get("mk"), item.get("nazwa", ""), item.get("cykl", "")))
        if found is not None:
            pairs.append(found)
    return pairs


def _specialities(z: ZadanieU, zs: Zasoby) -> Wynik:
    return _tool(z, zs, "specjalnosci", topic=z.temat or "")


def _fee(z: ZadanieU, zs: Zasoby) -> Wynik:
    """Opłata za powtarzanie: godziny przedmiotu z planu (albo podane w wiadomości) × stawka wydziału z zał. 4.
    Dopytanie tylko bez rocznika (bez niego nie ma stawek); bez kwoty — zasada i stawki, jak w odpowiedzi."""
    pairs: list[tuple[Any, Any]] = []
    missing = None
    if z.przedmioty is not None or z.odwolanie:
        pairs, early = courses_of(z, zs, z.co)
        if early is not None and early.status == "dopytanie" and not z.godziny:
            return early
        # Liczba godzin z wiadomości wystarcza do wyliczenia; nieznany przedmiot — zasada i stawka z dopiskiem.
        missing = early.brak if early is not None and early.status == "brak" else None
        pairs = pairs if early is None else []
    found = studies_of(z, zs)
    fee = fees.fee_case("", zs.catalog, zs.store, found, courses=[course for _, course in pairs] or None,
                        asked_hours=z.godziny, ects=z.aspekt == "ects")
    if not fee.cycle:
        return Wynik(z.co, "dopytanie", Karty(fee=fee), dopytanie=Clarification(fees.fee_question(fee), [], "oplata"),
                     zadanie=z, fakty=[Fakt("tekst", "brakuje", item) for item in fee.missing])
    made = zs.asystent.odpowiedz_oplata(fee, zs.dzien)
    facts = [Fakt("liczba", "kwota", amount, True) for amount in fee.expected] + [
        Fakt("przedmiot", "przedmiot", course.name) for course, _ in fee.courses]
    if not fee.expected and fee.rate:
        facts.append(Fakt("liczba", "stawka za godzinę", fees.money(fee.rate), True))
    text = made.text
    # Godziny przedmiotów z wyliczenia na karcie „Program studiów” (API nie ma osobnej karty opłaty).
    card = program_card("", zs.store, found, [course for course, _ in fee.courses]) if fee.courses else None
    if missing is not None and not z.godziny:
        text = f"Nie znalazłem przedmiotu „{z.wzmianka}” w planie — podaję zasadę i stawkę.\n\n{text}"
    return Wynik(z.co, "ok", Karty(program=card, fee=fee), facts, list(z.zalozenia), tekst=text, odpowiedz=made,
                 zadanie=z, zrodla=list(made.citations), brak=missing)


def _legal(z: ZadanieU, zs: Zasoby) -> Wynik:
    made = zs.asystent.odpowiedz_przepisy(z, zs)
    status: Status = "ok" if made.kind == "odpowiedz" else "dopytanie" if made.kind == "dopytanie" else "brak"
    # Dopytanie drogi prawnej (rocznik przy przepisach zależnych od cyklu) — z jej tekstem i przyciskami.
    asked = Clarification(made.text, list(made.choices), made.clarify_reason or "rocznik") if status == "dopytanie"         else None
    return Wynik(z.co, status, tekst=made.text, odpowiedz=made, zadanie=z, tekst_modelu=True, dopytanie=asked,
                 fakty=[Fakt("tekst", "odpowiedź z przepisów", made.text, True)])


REJESTR: dict[str, Operacja] = {op.nazwa: op for op in (
    Operacja("plan", None, "program", "plan semestru", _plan, rama=True, semestr=True),
    Operacja("egzaminy", None, "program", "egzaminy semestru", _exams, rama=True, semestr=True),
    Operacja("program", None, "program", "program studiów", _program, rama=True),
    Operacja("przedmiot", "przedmiot", "encja", "karta przedmiotu", _subject),
    Operacja("kto_prowadzi", "przedmiot", "encja", "prowadzący przedmiot", _who_teaches),
    Operacja("zajecia_osoby", "osoba", "osoba", "zajęcia prowadzącego", _teacher_courses),
    Operacja("konsultacje", "osoba", "osoba", "konsultacje prowadzącego", _consultations),
    Operacja("formularz", "sprawa", "sprawa", "formularz", _forms),
    Operacja("oplata", "przedmiot", "encja", "opłata za powtarzanie", _fee, argument_wymagany=False,
             zbiorcza=True, godziny=True),
    Operacja("kalkulator", "przedmiot", "encja", "kalkulator niezdania", _calculator,
             argument_wymagany=False, zbiorcza=True),
    Operacja("zagadnienia", None, "program", "zagadnienia dyplomowe", _topics, rama=True),
    Operacja("gdzie_temat", "temat", "narzedzie", "treści kształcenia", _content),
    Operacja("specjalnosci", None, "program", "porównanie specjalności", _specialities, rama=True),
    Operacja("przepisy", None, "prawo", "przepisy", _legal),
)}

# Dawne nazwy intencji w akcjach przycisków (aplikacja, historia rozmów) → operacje.
DAWNE = {"plan_semestru": "plan", "prowadzacy": "kto_prowadzi", "przedmioty_osoby": "zajecia_osoby",
         "oplata_powtarzanie": "oplata", "kalkulator_niezdania": "kalkulator", "zagadnienia_dyplomowe": "zagadnienia",
         "tresci": "gdzie_temat"}


def operacja(name: str | None) -> Operacja | None:
    return REJESTR.get(DAWNE.get(name or "", name or ""))
