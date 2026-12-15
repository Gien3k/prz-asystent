"""Magazyn studiów data/studia.sqlite: kierunki, programy (kierunek, stopień, forma, cykl), bloki (specjalności), plany
i karty przedmiotów z KRK, część 1 programów z uchwał Senatu (2026/2027) i słownik programów USOS.

Poza indeksem wyszukiwania przepisów: programy i plany odpytujemy po kluczu, a karty — pełnotekstowo (FTS5), tylko
w obrębie kart programu osoby. Kartę, której nie ma jeszcze w magazynie, pobieramy w trakcie odpowiedzi (`card`):
jeden plik z KRK, zapisany w data/raw/krk/karty i w bazie na stałe.

Karty per rocznik: wiersz `karty(mk, cykl)` ma `osoby_cykl` — cykl strony KRK, z której są koordynator, prowadzący
i konsultacje. Karta jest pożyczona, gdy `osoby_cykl != cykl` (strony tego rocznika jeszcze nie pobrano, a plan
przedmiotu jest taki sam jak w innym cyklu). Pytanie o prowadzącego jednego przedmiotu pobiera wtedy w locie stronę
z `C=` rocznika pytania (`card(..., people=True)`); odnośnik do KRK zawsze ma `C=` rocznika wiersza.
"""

from __future__ import annotations

import logging
import re
import sqlite3
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

from . import bloki, osoby
from .karta import Card, parse_card

log = logging.getLogger(__name__)

STUDIA_PATH = Path("data/studia.sqlite")
KRK_PLAN = "https://krk.prz.edu.pl/plany.pl"
KRK_CARD = "https://krk.prz.edu.pl/karta.pl"

SCHEMA = """
CREATE TABLE meta (klucz TEXT PRIMARY KEY, wartosc TEXT);
CREATE TABLE wydzialy (kod TEXT PRIMARY KEY, skrot TEXT, nazwa TEXT, strona TEXT);
CREATE TABLE kierunki (kod TEXT PRIMARY KEY, wydzial TEXT, nazwa TEXT);
CREATE TABLE programy (id INTEGER PRIMARY KEY, kierunek TEXT, nazwa TEXT, stopien TEXT, forma TEXT, cykl TEXT,
                       wydzial TEXT, profil TEXT, semestry INTEGER, ects REAL, godziny INTEGER, tytul TEXT,
                       praktyka_semestr TEXT, praktyka_godziny INTEGER, praktyka_ects REAL, uchwala TEXT, url TEXT,
                       zrodlo TEXT, UNIQUE (kierunek, stopien, forma, cykl));
CREATE TABLE bloki (blok TEXT, cykl TEXT, program INTEGER, nazwa TEXT, godziny INTEGER, ects REAL, url TEXT,
                    PRIMARY KEY (blok, cykl));
CREATE TABLE plan (blok TEXT, cykl TEXT, semestr INTEGER, mk TEXT, nazwa TEXT, jednostka TEXT, jednostka_nazwa TEXT,
                   godziny_w INTEGER, godziny_c INTEGER, godziny_l INTEGER, godziny_p INTEGER, godziny INTEGER,
                   ects REAL, egzamin INTEGER, oblig TEXT, format TEXT);
CREATE INDEX plan_blok ON plan (blok, cykl);
CREATE INDEX plan_mk ON plan (mk, cykl);
CREATE TABLE karty (mk TEXT, cykl TEXT, zrodlo_cykl TEXT, nazwa TEXT, jednostka TEXT, status TEXT, formy TEXT,
                    jezyk TEXT, koordynator TEXT, konsultacje TEXT, prowadzacy TEXT, tytul TEXT, url TEXT,
                    pobrano TEXT, osoby_cykl TEXT, PRIMARY KEY (mk, cykl));
CREATE TABLE karty_sekcje (mk TEXT, cykl TEXT, sekcja TEXT, tekst TEXT, PRIMARY KEY (mk, cykl, sekcja));
CREATE TABLE prowadzacy (mk TEXT, cykl TEXT, rola TEXT, osoba TEXT, imie TEXT, nazwisko TEXT, semestr INTEGER);
CREATE INDEX prowadzacy_mk ON prowadzacy (mk, cykl);
CREATE INDEX prowadzacy_nazwisko ON prowadzacy (nazwisko);
CREATE VIRTUAL TABLE karty_fts USING fts5(mk UNINDEXED, cykl UNINDEXED, sekcja UNINDEXED, nazwa, tekst,
                                          tokenize = 'unicode61 remove_diacritics 2');
CREATE TABLE efekty_kierunkowe (blok TEXT, cykl TEXT, symbol TEXT, tresc TEXT, prk TEXT);
CREATE INDEX efekty_blok ON efekty_kierunkowe (blok, cykl);
CREATE TABLE formularze (wydzial TEXT, tytul TEXT, sprawa TEXT, kategoria TEXT, plik TEXT, format TEXT, url TEXT,
                         strona TEXT, kierunek TEXT, stopien TEXT, uczelniany INTEGER, tytul_wyswietlany TEXT);
CREATE TABLE zagadnienia (kierunek TEXT, stopien TEXT, blok TEXT, sekcja TEXT, numer INTEGER, tresc TEXT, wydzial TEXT,
                          tytul TEXT, url TEXT, strona TEXT, zrodlo TEXT, mk TEXT);
CREATE INDEX zagadnienia_kierunek ON zagadnienia (kierunek, stopien);
CREATE TABLE terminy (id TEXT PRIMARY KEY, nazwa TEXT, od TEXT, koniec_zajec TEXT, koniec TEXT);
CREATE TABLE usos_programy (id TEXT PRIMARY KEY, nazwa TEXT, kierunek TEXT, stopien TEXT, forma TEXT, wydzial TEXT,
                            uwagi TEXT);
"""


def key(name: str) -> str:
    """Klucz nazwy kierunku: małe litery, same wyrazy („Inżynieria i analiza danych” → „inżynieria i analiza danych”)."""
    return " ".join(re.findall(r"\w+", name.lower()))


def cycle_name(year: str | int) -> str:
    return f"{year}/{int(year) + 1}"


def plan_url(faculty: str, programme: str, block: str, cycle: str) -> str:
    return (f"{KRK_PLAN}?lng=PL&W={faculty}&K={programme}&KW=&TK=html&S={block}&P=&C={cycle[:4]}&erasmus=&O=")


def card_url(mk: str, cycle: str, card_format: str | None = None) -> str:
    return f"{KRK_CARD}?mk={mk}&format={card_format or 'v1_html'}&C={cycle[:4]}"


@dataclass
class CourseRow:
    """Przedmiot programu (wiersz planu z KRK): `block` — nazwy bloków, gdy przedmiot nie jest wspólny dla wszystkich;
    `blocks` — identyfikatory bloków (S) z KRK; `mk` — kod karty przedmiotu."""

    semester: int
    name: str
    hours: int
    lecture: int
    exercises: int
    laboratory: int
    project: int
    ects: float
    assessment: str  # egzamin | zaliczenie
    block: str | None = None
    mk: str | None = None
    unit: str | None = None
    blocks: tuple[str, ...] = ()
    card_format: str | None = None
    choice: bool = False  # wariant z grupy przedmiotów do wyboru (nie ma go w planie wspólnym ani specjalności)


@dataclass
class SemesterPlan:
    """Przedmioty semestru w planie osoby: obowiązkowe (plan wspólny i specjalność, z pozycjami „Przedmiot wybieralny
    II” itp.) i warianty do wyboru z grup wybieralnych — osoba realizuje jeden wariant w miejsce pozycji planu."""

    semester: int
    courses: list[CourseRow] = field(default_factory=list)
    options: list[CourseRow] = field(default_factory=list)
    complete: bool = True  # jedna ścieżka planu (bez specjalności albo z wybraną) — suma godzin i ECTS ma sens

    @property
    def hours(self) -> int:
        return sum(course.hours for course in self.courses)

    @property
    def ects(self) -> float:
        return sum(course.ects for course in self.courses)

    def slot(self, option: CourseRow) -> str | None:
        """Pozycja planu, w miejsce której wybiera się wariant: „Przedmiot wybieralny II - Historia matematyki” →
        „Przedmiot wybieralny II”, „Język obcy - lektorat z języka angielskiego I” → „Język obcy”."""
        names = sorted({course.name for course in self.courses}, key=len, reverse=True)
        return next((name for name in names if option.name.lower().startswith(name.lower())
                     and option.name[len(name):len(name) + 3].strip()[:1] in ("-", ":", "–", ".")), None)


@dataclass
class ProgramRow:
    id: int
    name: str
    level: str
    form: str
    cycle: str
    faculty: str
    profile: str | None
    semesters: int | None
    ects: float | None
    hours: int | None
    title: str | None
    practice_semester: str | None
    practice_hours: int | None
    practice_ects: float | None
    resolution: str
    url: str
    courses: list[CourseRow] = field(default_factory=list)
    code: str = ""  # kod kierunku w KRK (wydział + kierunek, np. EF)
    blocks: dict[str, str] = field(default_factory=dict)  # S → nazwa bloku (wszystkie bloki ze spisu KRK)
    source: str = ""
    kinds: dict[str, str] = field(default_factory=dict)  # S → rodzaj bloku (studia.bloki)
    aliases: dict[str, str] = field(default_factory=dict)  # S bloku-duplikatu → S specjalności o tej samej nazwie

    @property
    def specialities(self) -> dict[str, str]:
        """Specjalności do wyboru (S → nazwa); puste — kierunek bez specjalności (jeden plan wspólny)."""
        return {ident: self.blocks[ident] for ident, kind in self.kinds.items() if kind == bloki.SPECIALITY}

    @property
    def base(self) -> set[str]:
        """Bloki planu wspólnego (przedmioty obowiązkowe każdej osoby na kierunku)."""
        return {ident for ident, kind in self.kinds.items() if kind == bloki.PLAN}

    @property
    def base_name(self) -> str | None:
        return next((self.blocks[ident] for ident in sorted(self.base)), None)

    @property
    def electives(self) -> set[str]:
        return {ident for ident, kind in self.kinds.items() if kind == bloki.ELECTIVE}

    def speciality(self, block: str | None) -> str | None:
        """Specjalność osoby z wybranego bloku (duplikat w spisie KRK — ta sama specjalność); inny blok — żadna."""
        block = self.aliases.get(block or "", block)
        return block if block in self.specialities else None

    def main_blocks(self, block: str | None) -> set[str] | None:
        """Bloki z przedmiotami obowiązkowymi osoby: plan wspólny i jej specjalność; bez wybranej specjalności —
        wszystkie specjalności (przedmioty specjalności mają wtedy nazwę bloku). None — program bez rodzajów bloków
        (wszystkie przedmioty obowiązkowe)."""
        if not self.kinds:
            return None
        chosen = self.speciality(block)
        return self.base | ({chosen} if chosen else set(self.specialities))

    def is_main(self, course: CourseRow, main: set[str] | None) -> bool:
        return main is None or not course.blocks or bool(set(course.blocks) & main)

    @property
    def plan_semesters(self) -> int | None:
        """Liczba semestrów z planu (plan wspólny i specjalności, bez grup wyboru i bloków roboczych)."""
        main = self.main_blocks(None)
        found = [course.semester for course in self.courses if self.is_main(course, main)]
        return max(found) if found else self.semesters

    @property
    def summer_start(self) -> bool:
        """Studia zaczynają się w semestrze letnim: II stopień o nieparzystej liczbie semestrów (3 semestry po
        7-semestralnych studiach inżynierskich) — cykl Y/(Y+1) startuje w lutym roku Y+1."""
        semesters = self.plan_semesters
        return self.level == "drugiego stopnia" and bool(semesters) and semesters % 2 == 1

    def courses_in(self, block: str | None) -> list[CourseRow]:
        """Przedmioty programu dla osoby z blokiem `block`: bez przedmiotów wyłącznie innych specjalności (plan wspólny,
        warianty do wyboru i bloki robocze zostają — wyszukiwanie przedmiotu po nazwie); bez specjalności —
        wszystkie."""
        chosen = self.speciality(block)
        if not chosen:
            return self.courses
        others = set(self.specialities) - {chosen}
        mine = self.base | self.electives | {chosen}
        return [course for course in self.courses
                if set(course.blocks) & mine or not set(course.blocks) & others]

    def semester_plan(self, block: str | None, semester: int) -> SemesterPlan:
        """Pełna lista przedmiotów semestru osoby: obowiązkowe z planu wspólnego i specjalności oraz warianty do
        wyboru (bez powtórzeń nazw i bez wariantów, które są już w planie obowiązkowym)."""
        main = self.main_blocks(block)
        courses = [course for course in self.courses if course.semester == semester and self.is_main(course, main)]
        names = {course.name for course in courses}
        options: dict[str, CourseRow] = {}
        for course in self.courses:
            if course.semester == semester and course.choice and course.name not in names:
                options.setdefault(course.name, course)
        complete = bool(self.speciality(block)) or len(self.specialities) < 2
        return SemesterPlan(semester, courses, list(options.values()), complete)


@dataclass
class CardRow:
    """Karta przedmiotu z magazynu (sekcje: informacje, prowadzacy, cel, literatura, wymagania, efekty, tresci,
    naklad, ocenianie, zadania, badania)."""

    mk: str
    cycle: str
    source_cycle: str
    name: str
    unit: str | None
    status: str | None
    forms: str | None
    language: str | None
    coordinator: str | None
    consultations: str | None
    teachers: list[str]
    title: str | None
    url: str
    fetched: str | None
    sections: dict[str, str] = field(default_factory=dict)
    people_cycle: str | None = None  # cykl strony KRK, z której są koordynator, prowadzący i konsultacje

    @property
    def borrowed(self) -> bool:
        """Osoby z karty innego rocznika (strony tego rocznika nie pobrano)."""
        return bool(self.people_cycle) and self.people_cycle != self.cycle

    @property
    def link(self) -> str:
        """Odnośnik do KRK z `C=` rocznika wiersza (nie strony, z której pochodzi treść)."""
        found = re.search(r"[?&]format=([^&]+)", self.url or "")
        return card_url(self.mk, self.cycle, found.group(1) if found else None)


@dataclass
class FormRow:
    """Formularz z wykazu (decyzja 3): tytuł, wydział (skrót albo „PRz”), kategoria sprawy i link do pliku."""

    faculty: str
    title: str
    matter: str
    kind: str
    filename: str
    format: str
    url: str
    page: str
    programme: str | None
    level: str | None
    shared: bool
    display: str | None = None  # tytuł do wyświetlania (corpus/formularze-tytuly.yaml, reports/plan-prawdziwe-ai.md 7.2)

    @property
    def shown(self) -> str:
        return self.display or self.title


@dataclass
class TopicRow:
    """Zagadnienie na egzamin dyplomowy: kierunek (kod KRK), stopień, blok, sekcja (przedmiot), treść i źródło."""

    programme: str
    level: str | None
    block: str | None
    section: str | None
    number: int
    text: str
    faculty: str
    title: str
    url: str | None
    page: str
    source: str
    mk: str | None


@dataclass
class TermRow:
    """Semestr z kalendarza USOS („2026/27-Z”): początek, koniec zajęć i koniec rozliczenia."""

    id: str
    name: str
    start: date
    classes_end: date
    end: date


@dataclass
class Hit:
    mk: str
    cycle: str
    section: str
    name: str
    snippet: str
    rank: float


def _label(program: ProgramRow) -> None:
    """Przedmioty specjalności dostają nazwy swoich specjalności (gdy jest kilka do wyboru), a warianty z grup
    wybieralnych — znacznik `choice`."""
    specialities = program.specialities
    base = program.base
    main = base | set(specialities)
    for course in program.courses:
        blocks = set(course.blocks)
        own = [ident for ident in course.blocks if ident in specialities]
        course.block = (", ".join(specialities[ident] for ident in own)
                        if len(specialities) > 1 and own and len(set(own)) < len(specialities) and not blocks & base
                        else None)
        course.choice = bool(program.kinds) and not blocks & main and bool(blocks & program.electives)


def _connect(path: Path, write: bool = False) -> sqlite3.Connection:
    if write:
        return sqlite3.connect(path, timeout=10)
    return sqlite3.connect(f"file:{path.resolve().as_posix()}?mode=ro", uri=True, timeout=10)


def card_row_values(mk: str, cycle: str, source: str, card: Card, card_format: str | None,
                    fetched: str | None, people: str | None = None) -> tuple:
    """Wiersz tabeli `karty`. Odnośnik ma `C=` cyklu wiersza (rocznika), a nie strony, z której wzięto treść;
    `people` — cykl strony z osobami (domyślnie `source`)."""
    return (mk, cycle, source, card.title, card.unit, card.field("Status zajęć"), card.field("Formy zajęć"),
            card.field("Język wykładowy"), card.coordinator, card.consultations, "\n".join(card.teachers),
            card.degree_title, card_url(mk, cycle, card_format), fetched, people or source)


def ensure_schema(db: sqlite3.Connection) -> bool:
    """Magazyn sprzed kart per rocznik: kolumna `osoby_cykl` (= `zrodlo_cykl`) i odnośniki z `C=` rocznika wiersza.
    True — schemat zmieniony."""
    columns = {row[1] for row in db.execute("PRAGMA table_info(karty)")}
    if not columns or "osoby_cykl" in columns:
        return False
    db.execute("ALTER TABLE karty ADD COLUMN osoby_cykl TEXT")
    db.execute("UPDATE karty SET osoby_cykl = zrodlo_cykl")
    db.execute("UPDATE karty SET url = substr(url, 1, instr(url, '&C=') + 2) || substr(cykl, 1, 4) "
               "WHERE instr(url, '&C=') > 0")
    db.commit()
    return True


def insert_card(db: sqlite3.Connection, mk: str, cycle: str, source: str, card: Card, card_format: str | None,
                fetched: str | None, sections: bool = True, people: str | None = None) -> None:
    """Karta (mk, cykl) z treścią z cyklu `source`; sekcje i indeks pełnotekstowy zapisujemy raz dla źródła.
    `people`: cykl strony, z której są osoby (domyślnie `source`)."""
    db.execute("INSERT OR REPLACE INTO karty VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
               card_row_values(mk, cycle, source, card, card_format, fetched, people))
    db.execute("DELETE FROM prowadzacy WHERE mk = ? AND cykl = ?", (mk, cycle))
    for found in osoby.coordinators(card.coordinator) + osoby.teachers(card.teachers):
        db.execute("INSERT INTO prowadzacy VALUES (?, ?, ?, ?, ?, ?, ?)",
                   (mk, cycle, found.role, found.full, found.first, found.last, found.semester))
    if not sections:
        return
    db.execute("DELETE FROM karty_sekcje WHERE mk = ? AND cykl = ?", (mk, source))
    db.execute("DELETE FROM karty_fts WHERE mk = ? AND cykl = ?", (mk, source))
    for section, text in card.all_sections().items():
        db.execute("INSERT INTO karty_sekcje VALUES (?, ?, ?, ?)", (mk, source, section, text))
        db.execute("INSERT INTO karty_fts VALUES (?, ?, ?, ?, ?)", (mk, source, section, card.title, text))


Fetcher = Callable[[str, str, str], str]  # (mk, cykl, format) → HTML strony karty


def krk_fetcher(timeout_s: float = 4.0) -> Fetcher:
    """Pobranie jednej karty w trakcie odpowiedzi (bez przerwy: jedno zapytanie na pytanie, limit 4 s)."""
    from .pobieranie import KrkClient

    def fetch(mk: str, cycle: str, card_format: str) -> str:
        client = KrkClient(delay=(0.0, 0.0), timeout_s=timeout_s, attempts=1)
        try:
            return client.get(KRK_CARD, params={"mk": mk, "format": card_format, "C": cycle[:4]})
        finally:
            client.close()

    return fetch


class Studia:
    """Odczyt magazynu studiów. Programy z przedmiotami trzymamy w pamięci (kilkaset programów); karty i wyszukiwanie
    pełnotekstowe czytamy z bazy przy pytaniu."""

    def __init__(self, path: Path = STUDIA_PATH, fetch: Fetcher | None = None,
                 raw_dir: Path = Path("data/raw/krk/karty")) -> None:
        self.path = path
        self.fetch = fetch
        self.raw_dir = raw_dir
        self.rows: list[ProgramRow] = []
        self.usos: dict[str, tuple[str, str | None, str | None]] = {}
        self.terms: list[TermRow] = []
        self.faculty_of: dict[str, str] = {}  # kod kierunku KRK → skrót wydziału
        self._people: list[tuple[str, str, str]] | None = None
        self._coverage: dict[str, tuple[int, int]] | None = None
        self._people_column: bool | None = None
        self._lock = threading.Lock()
        if not path.exists():
            return
        db = _connect(path)
        try:
            self._load(db)
        except sqlite3.Error as error:  # magazyn ze starszym schematem — jak brak magazynu
            log.warning("Magazyn studiów nieczytelny (%s): uruchom `python -m prz_asystent.studia buduj`", error)
            self.rows = []
        finally:
            db.close()

    def _load(self, db: sqlite3.Connection) -> None:
        by_id: dict[int, ProgramRow] = {}
        for row in db.execute("SELECT id, nazwa, stopien, forma, cykl, wydzial, profil, semestry, ects, godziny, tytul, "
                              "praktyka_semestr, praktyka_godziny, praktyka_ects, uchwala, url, kierunek, zrodlo "
                              "FROM programy ORDER BY id"):
            program = ProgramRow(*row[:16], code=row[16], source=row[17] or "")
            by_id[program.id] = program
        block_program: dict[tuple[str, str], int] = {}
        for block, cycle, program, name in db.execute("SELECT blok, cykl, program, nazwa FROM bloki"):
            if program in by_id:
                by_id[program].blocks[block] = name
                block_program[(block, cycle)] = program
        courses: dict[tuple[int, str, int, int, float], CourseRow] = {}
        stats: dict[tuple[int, str], list[float]] = {}  # (program, S) → [suma ECTS, liczba wierszy planu]
        for (block, cycle, semester, mk, name, unit, lecture, exercises, laboratory, project, hours, ects, exam,
             card_format) in db.execute("SELECT blok, cykl, semestr, mk, nazwa, jednostka, godziny_w, godziny_c, "
                                        "godziny_l, godziny_p, godziny, ects, egzamin, format FROM plan ORDER BY rowid"):
            program = block_program.get((block, cycle))
            if program is None:
                continue
            totals = stats.setdefault((program, block), [0.0, 0])
            totals[0] += ects or 0.0
            totals[1] += 1
            ident = (program, mk or name, semester, hours, ects)
            course = courses.get(ident)
            if course is None:
                course = CourseRow(semester, name, hours, lecture, exercises, laboratory, project, ects,
                                   "egzamin" if exam else "zaliczenie", None, mk, unit, (), card_format)
                courses[ident] = course
                by_id[program].courses.append(course)
            if block not in course.blocks:
                course.blocks += (block,)
        for program in by_id.values():
            if program.blocks:
                found = bloki.classify([bloki.BlockInfo(ident, name, *stats.get((program.id, ident), (0.0, 0)))
                                        for ident, name in program.blocks.items()])
                program.kinds, program.aliases = found.kinds, found.aliases
            _label(program)
            program.courses.sort(key=lambda course: (course.semester, course.name))
        self.rows = list(by_id.values())
        self.usos = {ident: (code, level, form) for ident, code, level, form in
                     db.execute("SELECT id, kierunek, stopien, forma FROM usos_programy WHERE kierunek IS NOT NULL")}
        self.faculty_of = dict(db.execute("SELECT kod, wydzial FROM kierunki"))
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        if "terminy" in tables:
            self.terms = [TermRow(ident, name, date.fromisoformat(start), date.fromisoformat(classes),
                                  date.fromisoformat(end))
                          for ident, name, start, classes, end in
                          db.execute("SELECT id, nazwa, od, koniec_zajec, koniec FROM terminy ORDER BY od")]

    # --- programy (ten sam interfejs co dawny magazyn z korpus.sqlite)

    def find(self, name: str, level: str | None = None, form: str | None = None,
             cycle: str | None = None, code: str | None = None) -> list[ProgramRow]:
        wanted = key(name)
        return [row for row in self.rows if (row.code == code if code else key(row.name) == wanted)
                and (level is None or row.level == level) and (form is None or row.form == form)
                and (cycle is None or row.cycle == cycle)]

    @property
    def names(self) -> list[str]:
        return sorted({row.name for row in self.rows}, key=lambda name: -len(name))

    @property
    def cycles(self) -> list[str]:
        return sorted({row.cycle for row in self.rows})

    def programme_of_usos(self, ident: str | None) -> tuple[str, str | None, str | None] | None:
        """Kierunek KRK, stopień i forma dla id programu z USOS (np. „EF-DI”)."""
        return self.usos.get(ident or "")

    def blocks_for(self, code: str, level: str | None, form: str | None, cycle: str | None) -> dict[str, str]:
        found: dict[str, str] = {}
        for row in self.rows:
            if row.code == code and (level is None or row.level == level) and (form is None or row.form == form) \
                    and (cycle is None or row.cycle == cycle):
                found.update(row.blocks)
        return found

    # --- karty przedmiotów

    def card(self, mk: str, cycle: str, card_format: str | None = None, fetch: bool = True,
             people: bool = False) -> CardRow | None:
        """Karta przedmiotu z magazynu; gdy jej brak, a pobieranie w locie jest włączone — z KRK (i zapis na stałe).
        `people`: odpowiedź podaje osoby z karty (prowadzący, konsultacje) — karta pożyczona z innego rocznika jest
        wtedy pobierana z `C=` tego rocznika; bez sieci zostaje pożyczona (`CardRow.borrowed`)."""
        found = self._read_card(mk, cycle)
        if not fetch or self.fetch is None or not self.path.exists() or not mk.isdigit():
            return found  # przedmioty spoza KRK (np. Szkoła Doktorska z uchwały Senatu) nie mają strony w KRK
        if found is not None and not (people and found.borrowed):
            return found
        with self._lock:
            again = self._read_card(mk, cycle)
            if again is not None and not (people and again.borrowed):
                return again
            try:
                page = self.fetch(mk, cycle, card_format or "v1_html")
            except Exception as error:  # sieć albo KRK — odpowiedź bez karty (albo z kartą pożyczoną)
                log.warning("Nie udało się pobrać karty mk=%s (%s): %s", mk, cycle, error.__class__.__name__)
                return again
            if not self.store_page(mk, cycle, page, card_format):
                return again
        return self._read_card(mk, cycle)

    def store_page(self, mk: str, cycle: str, page: str, card_format: str | None = None) -> bool:
        """Strona karty z KRK dla (mk, cykl) jako karta własna rocznika: plik w data/raw/krk/karty/<rok>, wiersz
        `karty` (osoby z tej strony) i wiersze `prowadzacy`. False — strona bez karty."""
        parsed = parse_card(page)
        if not parsed.title:
            return False
        raw = self.raw_dir / cycle[:4] / f"{mk}.html"
        try:
            raw.parent.mkdir(parents=True, exist_ok=True)
            raw.write_text(page, encoding="utf-8")
        except OSError:
            pass
        db = _connect(self.path, write=True)
        try:
            ensure_schema(db)
            if card_format is None:
                known = db.execute("SELECT format FROM plan WHERE mk = ? AND cykl = ? AND format IS NOT NULL",
                                   (mk, cycle)).fetchone()
                card_format = known[0] if known else None
            insert_card(db, mk, cycle, cycle, parsed, card_format, date.today().isoformat())
            db.commit()
        finally:
            db.close()
        self._people = None  # indeks osób z tabeli `prowadzacy` — od nowa przy następnym pytaniu
        return True

    def _read_card(self, mk: str, cycle: str) -> CardRow | None:
        if not self.path.exists():
            return None
        db = _connect(self.path)
        try:
            people = "osoby_cykl" if self._has_people_cycle(db) else "zrodlo_cykl"
            row = db.execute("SELECT mk, cykl, zrodlo_cykl, nazwa, jednostka, status, formy, jezyk, koordynator, "
                             f"konsultacje, prowadzacy, tytul, url, pobrano, {people} FROM karty "
                             "WHERE mk = ? AND cykl = ?", (mk, cycle)).fetchone()
            if row is None:
                return None
            card = CardRow(*row[:10], teachers=[line for line in (row[10] or "").splitlines() if line],
                           title=row[11], url=row[12], fetched=row[13], people_cycle=row[14] or row[2])
            card.sections = dict(db.execute("SELECT sekcja, tekst FROM karty_sekcje WHERE mk = ? AND cykl = ?",
                                            (mk, card.source_cycle)))
            return card
        finally:
            db.close()

    def _has_people_cycle(self, db: sqlite3.Connection) -> bool:
        if self._people_column is None:
            self._people_column = any(row[1] == "osoby_cykl" for row in db.execute("PRAGMA table_info(karty)"))
        return self._people_column

    def borrowed_cards(self, keys: list[tuple[str, str]]) -> list[tuple[str, str]]:
        """Pary (mk, cykl) z listy, których karta jest pożyczona z innego rocznika."""
        if not keys or not self.path.exists():
            return []
        db = _connect(self.path)
        try:
            if not self._has_people_cycle(db):
                return []
            found = []
            for mk, cycle in keys:
                row = db.execute("SELECT osoby_cykl FROM karty WHERE mk = ? AND cykl = ?", (mk, cycle)).fetchone()
                if row is not None and row[0] and row[0] != cycle:
                    found.append((mk, cycle))
            return found
        finally:
            db.close()

    def search(self, words: list[str], courses: list[CourseRow], cycle: str, limit: int = 8) -> list[Hit]:
        """Wyszukiwanie pełnotekstowe w kartach podanych przedmiotów (program osoby): każdy wyraz jako przedrostek
        (pierwsze 5 liter), sekcje z treścią przedmiotu (cel, treści, efekty, literatura)."""
        if not words or not courses or not self.path.exists():
            return []
        mks = sorted({course.mk for course in courses if course.mk})
        if not mks:
            return []
        db = _connect(self.path)
        try:
            sources = dict(db.execute(f"SELECT mk, zrodlo_cykl FROM karty WHERE cykl = ? AND mk IN "
                                      f"({', '.join('?' * len(mks))})", (cycle, *mks)))
            if not sources:
                return []
            pairs = " OR ".join("(mk = ? AND cykl = ?)" for _ in sources)
            values = [value for mk, source in sources.items() for value in (mk, source)]
            rows = []
            # Najpierw karty ze wszystkimi wyrazami pytania („sieci” i „neuronowe”), dopiero bez wyników — z dowolnym.
            for joiner in (" AND ", " OR "):
                terms = joiner.join(f'"{word[:6]}"*' for word in words)
                rows = db.execute(
                    f"SELECT mk, cykl, sekcja, nazwa, snippet(karty_fts, 4, '', '', ' … ', 24), bm25(karty_fts) "
                    f"FROM karty_fts WHERE karty_fts MATCH ? AND sekcja IN ('cel', 'tresci', 'efekty', 'literatura') "
                    f"AND ({pairs}) ORDER BY bm25(karty_fts) LIMIT ?", (terms, *values, limit * 3)).fetchall()
                if rows or len(words) == 1:
                    break
        except sqlite3.Error as error:
            log.warning("Wyszukiwanie w kartach: %s", error)
            return []
        finally:
            db.close()
        hits, seen = [], set()
        for mk, source, section, name, snippet, rank in rows:
            if mk in seen:
                continue
            seen.add(mk)
            hits.append(Hit(mk, cycle, section, name, snippet, rank))
        return hits[:limit]

    # --- kalendarz (cykle dydaktyczne USOS)

    def current_term(self, day: date) -> TermRow | None:
        """Semestr trwający w dniu `day`: ostatni rozpoczęty (po końcu zajęć letnich — do października — nadal
        letni, bo trwa jego rozliczenie)."""
        started = [term for term in self.terms if term.start <= day]
        return started[-1] if started else None

    def semester_of(self, cycle: str | None, day: date, summer: bool = False) -> int | None:
        """Numer bieżącego semestru studiów rocznika `cycle` („2024/2025” → semestr 5 w semestrze zimowym 2026/27):
        liczba semestrów kalendarza USOS od pierwszego semestru cyklu do trwającego. `summer`: studia zaczynają się
        w semestrze letnim cyklu (II stopień po studiach inżynierskich: cykl 2025/2026 → luty 2026, więc w listopadzie
        2026 r. semestr 2). None — studia jeszcze się nie zaczęły albo brak kalendarza."""
        current = self.current_term(day)
        if not cycle or current is None or not re.match(r"\d{4}", cycle):
            return None
        first = f"{cycle[:4]}/{str(int(cycle[:4]) + 1)[2:]}-{'L' if summer else 'Z'}"
        ids = [term.id for term in self.terms]
        if first not in ids or current.id not in ids:
            return None
        number = ids.index(current.id) - ids.index(first) + 1
        return number if number >= 1 else None

    def term_of_year(self, day: date, kind: str) -> tuple[str, str] | None:
        """Semestr „Z” (zimowy) albo „L” (letni) roku akademickiego trwającego w dniu `day`: (id, nazwa), np.
        („2026/27-L”, „semestr letni 2026/27”) — także gdy kalendarz USOS nie ma go jeszcze w magazynie."""
        current = self.current_term(day)
        if current is not None and re.match(r"\d{4}/\d{2}-[ZL]$", current.id):
            year = current.id[:7]
        else:
            first = day.year if day.month >= 10 else day.year - 1
            year = f"{first}/{str(first + 1)[2:]}"
        return f"{year}-{kind}", f"semestr {'zimowy' if kind == 'Z' else 'letni'} {year}"

    @staticmethod
    def semester_at(cycle: str | None, term: str, summer: bool = False) -> int | None:
        """Numer semestru studiów rocznika `cycle` w semestrze kalendarza `term` („2026/27-L”): liczony arytmetycznie
        (dwa semestry na rok akademicki). `summer`: studia od semestru letniego cyklu."""
        if not cycle or not re.match(r"\d{4}", cycle) or not re.match(r"\d{4}/\d{2}-[ZL]$", term):
            return None
        index = int(term[:4]) * 2 + (term[-1] == "L") - (int(cycle[:4]) * 2 + summer) + 1
        return index if index >= 1 else None

    def card_coverage(self) -> dict[str, tuple[int, int]]:
        """Pokrycie kart przedmiotów na wydział: skrót → (pobrane, wszystkie (przedmiot, cykl) z planów)."""
        if self._coverage is None:
            found: dict[str, list[int]] = {}
            if self.path.exists():
                db = _connect(self.path)
                try:
                    for short, total, have in db.execute(
                            "SELECT kk.wydzial, COUNT(DISTINCT p.mk || '|' || p.cykl), "
                            "COUNT(DISTINCT CASE WHEN k.mk IS NOT NULL THEN p.mk || '|' || p.cykl END) FROM plan p "
                            "JOIN bloki b ON b.blok = p.blok AND b.cykl = p.cykl JOIN programy pr ON pr.id = b.program "
                            "JOIN kierunki kk ON kk.kod = pr.kierunek LEFT JOIN karty k ON k.mk = p.mk AND k.cykl = p.cykl "
                            "WHERE p.mk IS NOT NULL GROUP BY kk.wydzial"):
                        if short:
                            found[short] = [have, total]
                except sqlite3.Error:
                    found = {}
                finally:
                    db.close()
            self._coverage = {short: (have, total) for short, (have, total) in found.items()}
        return self._coverage

    # --- koordynatorzy i prowadzący (tabela `prowadzacy` z kart)

    def people(self) -> list[tuple[str, str, str]]:
        """Osoby z kart: (imię, nazwisko, osoba z tytułem — najczęstszy zapis), raz na imię i nazwisko."""
        if self._people is None:
            found: dict[tuple[str, str], dict[str, int]] = {}
            if self.path.exists():
                db = _connect(self.path)
                try:
                    for first, last, full, count in db.execute(
                            "SELECT imie, nazwisko, osoba, COUNT(*) FROM prowadzacy GROUP BY imie, nazwisko, osoba"):
                        found.setdefault((first, last), {})[full] = count
                except sqlite3.Error:
                    found = {}
                finally:
                    db.close()
            self._people = [(first, last, max(names, key=names.get)) for (first, last), names in found.items()]
        return self._people

    def taught_by(self, first: str, last: str) -> list[tuple[str, str, str, int | None, str]]:
        """Zajęcia osoby: (mk, cykl, rola, semestr, nazwa przedmiotu z karty), najnowsze cykle najpierw."""
        if not self.path.exists():
            return []
        db = _connect(self.path)
        try:
            return list(db.execute(
                "SELECT p.mk, p.cykl, p.rola, p.semestr, k.nazwa FROM prowadzacy p JOIN karty k "
                "ON k.mk = p.mk AND k.cykl = p.cykl WHERE p.imie = ? AND p.nazwisko = ? ORDER BY p.cykl DESC, k.nazwa",
                (first, last)))
        except sqlite3.Error:
            return []
        finally:
            db.close()

    def consultations(self, first: str, last: str) -> list[str]:
        """Konsultacje osoby z kart, których jest jedynym koordynatorem (godziny albo strona z terminami), od
        najnowszego cyklu; bez takich kart — z kart wspólnych, gdy adres strony zawiera jej nazwisko."""
        if not self.path.exists():
            return []
        name = f"%{first} {last}"
        plain = last.lower().translate(str.maketrans("ąćęłńóśźż", "acelnoszz"))
        db = _connect(self.path)
        try:
            own = [row[0] for row in db.execute(
                "SELECT konsultacje FROM karty WHERE koordynator LIKE ? AND koordynator NOT LIKE '%,%' AND "
                "TRIM(COALESCE(konsultacje, '')) <> '' GROUP BY konsultacje ORDER BY MAX(cykl) DESC, COUNT(*) DESC "
                "LIMIT 3", (name,))]
            if own:
                return own
            return [row[0] for row in db.execute(
                "SELECT konsultacje FROM karty WHERE koordynator LIKE ? AND LOWER(konsultacje) LIKE ? GROUP BY "
                "konsultacje ORDER BY MAX(cykl) DESC LIMIT 2", (name + "%", f"%{plain}%"))]
        except sqlite3.Error:
            return []
        finally:
            db.close()

    def programmes_of(self, mk: str, cycle: str) -> list[ProgramRow]:
        """Programy, w których planie jest przedmiot (mk) w cyklu."""
        return [row for row in self.rows if row.cycle == cycle and any(course.mk == mk for course in row.courses)]

    # --- formularze, zagadnienia, efekty kierunkowe

    def forms(self, faculty: str | None = None, matters: list[str] | None = None) -> list[FormRow]:
        """Formularze wydziału (skrót) i ogólnouczelniane (PRz) dla spraw; bez wydziału — wzory ogólnouczelniane
        (jeden na tytuł i sprawę)."""
        if not self.path.exists():
            return []
        db = _connect(self.path)
        try:
            columns = {row[1] for row in db.execute("PRAGMA table_info(formularze)")}
            shown = "tytul_wyswietlany" if "tytul_wyswietlany" in columns else "NULL"
            query = ("SELECT wydzial, tytul, sprawa, kategoria, plik, format, url, strona, kierunek, stopien, "
                     f"uczelniany, {shown} FROM formularze WHERE 1 = 1")
            values: list[Any] = []
            if matters:
                query += f" AND sprawa IN ({', '.join('?' * len(matters))})"
                values += matters
            if faculty:
                query += " AND (wydzial = ? OR wydzial = 'PRz')"
                values.append(faculty)
            rows = [FormRow(*row[:10], bool(row[10]), row[11]) for row in db.execute(query + " ORDER BY rowid", values)]
        except sqlite3.Error:
            return []
        finally:
            db.close()
        if faculty:
            return rows
        shared, seen = [], set()
        for row in rows:
            # Ten sam wzór pod różnymi tytułami na stronach wydziałów („Wniosek o urlop”, „… urlop dziekański”).
            template = re.sub(r"(?:[_-](?:\d{1,6}|[a-z]))+$", "", re.sub(r"^(?:\d{1,2}_)+", "",
                                                                          Path(row.filename).stem.lower())).strip("_-")
            keys = {template, f"{row.matter}:{row.title.lower()}"}
            if (row.shared or row.faculty == "PRz") and not keys & seen:
                seen |= keys
                shared.append(row)
        return shared

    def topics(self, code: str, level: str | None = None) -> list[TopicRow]:
        """Zagadnienia na egzamin dyplomowy kierunku (kod KRK) na stopniu (albo bez podanego stopnia w źródle)."""
        if not self.path.exists():
            return []
        db = _connect(self.path)
        try:
            query = ("SELECT kierunek, stopien, blok, sekcja, numer, tresc, wydzial, tytul, url, strona, zrodlo, mk "
                     "FROM zagadnienia WHERE kierunek = ?")
            values: list[Any] = [code]
            if level:
                query += " AND (stopien = ? OR stopien IS NULL)"
                values.append(level)
            return [TopicRow(*row) for row in db.execute(query + " ORDER BY rowid", values)]
        except sqlite3.Error:
            return []
        finally:
            db.close()

    def outcomes(self, block: str, cycle: str) -> list[tuple[str, str, str]]:
        """Efekty kierunkowe bloku w cyklu: (symbol, treść, odniesienia do PRK)."""
        if not self.path.exists():
            return []
        db = _connect(self.path)
        try:
            return list(db.execute("SELECT symbol, tresc, prk FROM efekty_kierunkowe WHERE blok = ? AND cykl = ? "
                                   "ORDER BY rowid", (block, cycle)))
        except sqlite3.Error:
            return []
        finally:
            db.close()
