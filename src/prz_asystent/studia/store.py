"""Magazyn studiów data/studia.sqlite: kierunki, programy (kierunek, stopień, forma, cykl), bloki (specjalności), plany
i karty przedmiotów z KRK, część 1 programów z uchwał Senatu (2026/2027) i słownik programów USOS.

Poza indeksem wyszukiwania przepisów: programy i plany odpytujemy po kluczu, a karty — pełnotekstowo (FTS5), tylko
w obrębie kart programu osoby. Kartę, której nie ma jeszcze w magazynie, pobieramy w trakcie odpowiedzi (`card`):
jeden plik z KRK, zapisany w data/raw/krk/karty i w bazie na stałe.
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
                    pobrano TEXT, PRIMARY KEY (mk, cykl));
CREATE TABLE karty_sekcje (mk TEXT, cykl TEXT, sekcja TEXT, tekst TEXT, PRIMARY KEY (mk, cykl, sekcja));
CREATE VIRTUAL TABLE karty_fts USING fts5(mk UNINDEXED, cykl UNINDEXED, sekcja UNINDEXED, nazwa, tekst,
                                          tokenize = 'unicode61 remove_diacritics 2');
CREATE TABLE efekty_kierunkowe (blok TEXT, cykl TEXT, symbol TEXT, tresc TEXT, prk TEXT);
CREATE INDEX efekty_blok ON efekty_kierunkowe (blok, cykl);
CREATE TABLE formularze (wydzial TEXT, tytul TEXT, sprawa TEXT, kategoria TEXT, plik TEXT, format TEXT, url TEXT,
                         strona TEXT, kierunek TEXT, stopien TEXT, uczelniany INTEGER);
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
    blocks: dict[str, str] = field(default_factory=dict)  # S → nazwa bloku
    source: str = ""

    def courses_in(self, block: str | None) -> list[CourseRow]:
        """Przedmioty bloku (specjalności) osoby: wspólne i z tego bloku; bez bloku — wszystkie."""
        if not block or block not in self.blocks:
            return self.courses
        return [course for course in self.courses if not course.blocks or block in course.blocks]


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


def _connect(path: Path, write: bool = False) -> sqlite3.Connection:
    if write:
        return sqlite3.connect(path, timeout=10)
    return sqlite3.connect(f"file:{path.resolve().as_posix()}?mode=ro", uri=True, timeout=10)


def card_row_values(mk: str, cycle: str, source: str, card: Card, card_format: str | None,
                    fetched: str | None) -> tuple:
    return (mk, cycle, source, card.title, card.unit, card.field("Status zajęć"), card.field("Formy zajęć"),
            card.field("Język wykładowy"), card.coordinator, card.consultations, "\n".join(card.teachers),
            card.degree_title, card_url(mk, source, card_format), fetched)


def insert_card(db: sqlite3.Connection, mk: str, cycle: str, source: str, card: Card, card_format: str | None,
                fetched: str | None, sections: bool = True) -> None:
    """Karta (mk, cykl) z treścią z cyklu `source`; sekcje i indeks pełnotekstowy zapisujemy raz dla źródła."""
    db.execute("INSERT OR REPLACE INTO karty VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
               card_row_values(mk, cycle, source, card, card_format, fetched))
    if not sections:
        return
    db.execute("DELETE FROM karty_sekcje WHERE mk = ? AND cykl = ?", (mk, source))
    db.execute("DELETE FROM karty_fts WHERE mk = ? AND cykl = ?", (mk, source))
    for section, text in card.all_sections().items():
        db.execute("INSERT INTO karty_sekcje VALUES (?, ?, ?, ?)", (mk, source, section, text))
        db.execute("INSERT INTO karty_fts VALUES (?, ?, ?, ?, ?)", (mk, source, section, card.title, text))


Fetcher = Callable[[str, str, str], str]  # (mk, cykl, format) → HTML strony karty


def krk_fetcher(timeout_s: float = 10.0) -> Fetcher:
    """Pobranie jednej karty w trakcie odpowiedzi (bez przerwy: jedno zapytanie na pytanie)."""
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
        for (block, cycle, semester, mk, name, unit, lecture, exercises, laboratory, project, hours, ects, exam,
             card_format) in db.execute("SELECT blok, cykl, semestr, mk, nazwa, jednostka, godziny_w, godziny_c, "
                                        "godziny_l, godziny_p, godziny, ects, egzamin, format FROM plan ORDER BY rowid"):
            program = block_program.get((block, cycle))
            if program is None:
                continue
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
            if len(program.blocks) > 1:
                for course in program.courses:
                    if len(course.blocks) < len(program.blocks):
                        course.block = ", ".join(program.blocks[block] for block in course.blocks)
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

    def card(self, mk: str, cycle: str, card_format: str | None = None, fetch: bool = True) -> CardRow | None:
        """Karta przedmiotu z magazynu; gdy jej brak, a pobieranie w locie jest włączone — z KRK (i zapis na stałe)."""
        found = self._read_card(mk, cycle)
        if found is not None or not fetch or self.fetch is None or not self.path.exists() or not mk.isdigit():
            return found  # przedmioty spoza KRK (np. Szkoła Doktorska z uchwały Senatu) nie mają strony w KRK
        with self._lock:
            found = self._read_card(mk, cycle)
            if found is not None:
                return found
            try:
                page = self.fetch(mk, cycle, card_format or "v1_html")
            except Exception as error:  # sieć albo KRK — odpowiedź bez karty
                log.warning("Nie udało się pobrać karty mk=%s (%s): %s", mk, cycle, error.__class__.__name__)
                return None
            parsed = parse_card(page)
            if not parsed.title:
                return None
            raw = self.raw_dir / cycle[:4] / f"{mk}.html"
            try:
                raw.parent.mkdir(parents=True, exist_ok=True)
                raw.write_text(page, encoding="utf-8")
            except OSError:
                pass
            db = _connect(self.path, write=True)
            try:
                insert_card(db, mk, cycle, cycle, parsed, card_format, date.today().isoformat())
                db.commit()
            finally:
                db.close()
        return self._read_card(mk, cycle)

    def _read_card(self, mk: str, cycle: str) -> CardRow | None:
        if not self.path.exists():
            return None
        db = _connect(self.path)
        try:
            row = db.execute("SELECT mk, cykl, zrodlo_cykl, nazwa, jednostka, status, formy, jezyk, koordynator, "
                             "konsultacje, prowadzacy, tytul, url, pobrano FROM karty WHERE mk = ? AND cykl = ?",
                             (mk, cycle)).fetchone()
            if row is None:
                return None
            card = CardRow(*row[:10], teachers=[line for line in (row[10] or "").splitlines() if line],
                           title=row[11], url=row[12], fetched=row[13])
            card.sections = dict(db.execute("SELECT sekcja, tekst FROM karty_sekcje WHERE mk = ? AND cykl = ?",
                                            (mk, card.source_cycle)))
            return card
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

    def semester_of(self, cycle: str | None, day: date) -> int | None:
        """Numer bieżącego semestru studiów rocznika `cycle` („2024/2025” → semestr 5 w semestrze zimowym 2026/27):
        liczba semestrów kalendarza USOS od semestru zimowego roku rozpoczęcia do trwającego."""
        current = self.current_term(day)
        if not cycle or current is None or not re.match(r"\d{4}", cycle):
            return None
        first = f"{cycle[:4]}/{str(int(cycle[:4]) + 1)[2:]}-Z"
        ids = [term.id for term in self.terms]
        if first not in ids or current.id not in ids:
            return None
        number = ids.index(current.id) - ids.index(first) + 1
        return number if number >= 1 else None

    # --- formularze, zagadnienia, efekty kierunkowe

    def forms(self, faculty: str | None = None, matters: list[str] | None = None) -> list[FormRow]:
        """Formularze wydziału (skrót) i ogólnouczelniane (PRz) dla spraw; bez wydziału — wzory ogólnouczelniane
        (jeden na tytuł i sprawę)."""
        if not self.path.exists():
            return []
        db = _connect(self.path)
        try:
            query = ("SELECT wydzial, tytul, sprawa, kategoria, plik, format, url, strona, kierunek, stopien, "
                     "uczelniany FROM formularze WHERE 1 = 1")
            values: list[Any] = []
            if matters:
                query += f" AND sprawa IN ({', '.join('?' * len(matters))})"
                values += matters
            if faculty:
                query += " AND (wydzial = ? OR wydzial = 'PRz')"
                values.append(faculty)
            rows = [FormRow(*row[:10], bool(row[10])) for row in db.execute(query + " ORDER BY rowid", values)]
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
