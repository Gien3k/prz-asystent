"""Audyt planów studiów i odpowiedzi z magazynu studiów: ponad 180 scenariuszy na prawdziwych danych.

Scenariusze przechodzą przez cały potok asystenta (`Assistant.ask`: rozmowa, profil USOS, analiza pytania, karty
danych, kontrole) na prawdziwym magazynie `data/studia.sqlite` i prawdziwym katalogu przepisów z `data/korpus.sqlite`
(stawki za powtarzanie z zał. 4 zarządzeń o wysokości opłat). Model językowy i wyszukiwanie przepisów zastępują
atrapy (deterministyczne, bez sieci): analiza pytania wskazuje rocznik z treści pytania, kontekst rozmowy wieloturowej
niesie stan odtworzony z historii (resolver bez modelu — `dialog/`), a wyszukiwanie zwraca pustą listę (przy pytaniu o czesne bez rocznika — przepis zależny od rocznika,
jak prawdziwe wyszukiwanie). Treść odpowiedzi modelu sprawdza osobno ewaluacja z Bielikiem (`evaluation przedmioty`).

Wzorce liczymy niezależnie od kodu, który sprawdzamy: przedmioty semestru zapytaniem SQL do tabeli `plan` po nazwach
bloków podanych w scenariuszu (rodzaje bloków ustala kod — scenariusz mówi, które bloki są planem osoby), koordynatorów
z tabeli `karty`, zagadnienia z tabeli `zagadnienia`, a stawki są przepisane z zał. 4 (`RATES`).

Kategorie: 1 semestry i cykle, 2 specjalności i przedmioty do wyboru, 3 przedmioty i nazwy potoczne, 4 prowadzący,
5 opłaty za powtarzanie, 6 egzamin dyplomowy, praca dyplomowa i praktyki, 7 rozmowy wieloturowe, 8 braki w profilu,
9 spójność magazynu (przegląd wydziałów), 10 dane dla aplikacji (API i panel „Twoje studia”).

Uruchomienie: `pytest tests/test_scenariuszy_studia.py`; raport `reports/test-180-scenariuszy-studia.md`:
`.venv\\Scripts\\python.exe -I tests/test_scenariuszy_studia.py`. Bez magazynu i korpusu (świeże repozytorium) —
pominięte.
"""

from __future__ import annotations

import re
import sqlite3
import sys
from collections import Counter, defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:  # uruchomienie skryptem (raport) bez instalacji pakietu
    sys.path.insert(0, str(ROOT / "src"))

import tasma  # noqa: E402

from prz_asystent.answering.assistant import Assistant  # noqa: E402
from prz_asystent.answering.checks import Metadata  # noqa: E402
from prz_asystent.answering.prompt import Draft  # noqa: E402
from prz_asystent.answering.question import Analysis, Turn  # noqa: E402
from prz_asystent.config import Settings  # noqa: E402
from prz_asystent.profile import Profile, Programme  # noqa: E402
from prz_asystent.retrieval.search import Hit, SearchResult  # noqa: E402

STUDIA = ROOT / "data" / "studia.sqlite"
KORPUS = ROOT / "data" / "korpus.sqlite"
DATA = STUDIA.exists() and KORPUS.exists()
pytestmark = pytest.mark.skipif(not DATA, reason="brak data/studia.sqlite albo data/korpus.sqlite (dane spoza repozytorium)")

DAY = date(2026, 11, 9)
LEVELS = {"I": "pierwszego stopnia", "II": "drugiego stopnia", "SD": "szkoła doktorska"}
FACULTIES = {"WEiI": "Wydział Elektrotechniki i Informatyki", "WZ": "Wydział Zarządzania",
             "WCh": "Wydział Chemiczny", "WBIŚiA": "Wydział Budownictwa, Inżynierii Środowiska i Architektury",
             "WMiFS": "Wydział Matematyki i Fizyki Stosowanej",
             "WMT": "Wydział Mechaniczno-Technologiczny w Stalowej Woli",  # jak w USOS (w magazynie bez „w Stalowej Woli”)
             "WBMiL": "Wydział Budowy Maszyn i Lotnictwa", "PRz": "Politechnika Rzeszowska"}
# Stawki godzinowe za powtarzanie zajęć na studiach stacjonarnych (zał. 4 zarządzeń o wysokości opłat w korpusie).
RATES = {"2023/2024": {"WEiI": 20, "WZ": 15, "WBIŚiA": 18, "WMiFS": 18, "WCh": 20, "WMT": 20, "WBMiL": 20},
         "2024/2025": {"WEiI": 23, "WZ": 16, "WBIŚiA": 21, "WMiFS": 23, "WCh": 23, "WMT": 23, "WBMiL": 23},
         "2025/2026": {"WEiI": 23, "WZ": 16, "WBIŚiA": 21, "WMiFS": 23, "WCh": 23, "WMT": 23, "WBMiL": 23},
         "2026/2027": {"WEiI": 27, "WZ": 20, "WBIŚiA": 28, "WMiFS": 29, "WCh": 29, "WMT": 29, "WBMiL": 29}}
_COHORT = re.compile(r"(?:rocznik\w*\s+|cykl\w*\s+)?20\d{2}\s*/\s*(?:20)?\d{2}")
_TUITION = re.compile(r"\bile\s+płac\w*|\bczesne\w*|\bopłat\w*\s+za\s+semestr", re.IGNORECASE)


# --- atrapy modelu i wyszukiwania

class ScriptedLLM:
    """Analiza pytania: rocznik z treści pytania; szkic odpowiedzi: zdanie bez przepisów (karty danych odpowiadają
    same). Kontekst rozmowy niesie stan, nie przepisywanie pytania przez model (`rewrites` — dla zgodności wywołań)."""

    def __init__(self, rewrites: dict[str, str] | None = None) -> None:
        self.rewrites = rewrites or {}
        self.standalone: list[str] = []

    def structured(self, messages, schema, **kwargs):
        if schema.__name__ == "Zrozumienie":  # rozumienie wiadomości: nagranie Bielika (tests/tasma.py)
            return tasma.understanding(messages, schema)
        content = messages[-1]["content"]
        if schema is Analysis:
            question = content.split("Pytanie: ", 1)[-1]
            found = _COHORT.search(question)
            return Analysis(rozpoczecie_studiow=found.group(0) if found else None)
        return Draft(przepisy=[], podstawa="pelna", odpowiedz="Odpowiedź na podstawie danych z karty poniżej.")


class DataSearcher:
    """Wyszukiwanie bez wyników; przy pytaniu o czesne bez rocznika — przepis zależny od rocznika (dopytanie)."""

    def __init__(self, catalog) -> None:
        self.catalog = catalog
        self.config = SimpleNamespace(top_k=10, context_chars=12000)
        self.faculties: list[str | None] = []
        self._tuition = next(entry for entry in catalog.entries if entry.work == "wysokosc-oplat" and entry.cycle)

    def search(self, question, day, cohort=None, group=None, faculty=None):
        self.faculties.append(faculty)
        cohort_hits = [Hit(self._tuition, 1.0, "wyszukiwanie")] if cohort is None and _TUITION.search(question) else []
        return SearchResult(question, day, cohort, [], [], [], [], cohort_hits, None, {}, faculty=faculty)


@lru_cache(maxsize=1)
def environment():
    from prz_asystent.retrieval.catalog import Catalog
    from prz_asystent.studia.store import Studia

    return SimpleNamespace(store=Studia(STUDIA, fetch=None), catalog=Catalog.load(KORPUS),
                           db=sqlite3.connect(f"file:{STUDIA.as_posix()}?mode=ro", uri=True, check_same_thread=False))


def assistant(rewrites: dict[str, str] | None = None) -> Assistant:
    env = environment()
    helper = Assistant(searcher=DataSearcher(env.catalog), llm=ScriptedLLM(rewrites), db_path=ROOT / "brak.sqlite",
                       settings=Settings(_env_file=None, search_verifier=None, krk_on_demand=False),
                       metadata=Metadata({}, {}))
    helper.programs = env.store
    return helper


# --- wzorce z SQL (niezależne od kodu klasyfikacji bloków i planu semestru)

def programme_id(code: str, level: str, form: str, cycle: str) -> int:
    row = environment().db.execute("SELECT id FROM programy WHERE kierunek = ? AND stopien = ? AND forma = ? AND cykl = ?",
                                   (code, LEVELS.get(level, level), form, cycle)).fetchone()
    assert row, f"brak programu {code} {level} {form} {cycle} w magazynie"
    return row[0]


def block_ids(code: str, level: str, form: str, cycle: str, names: list[str]) -> list[str]:
    program = programme_id(code, level, form, cycle)
    found = [row[0] for name in names for row in environment().db.execute(
        "SELECT blok FROM bloki WHERE program = ? AND nazwa = ? ORDER BY CAST(blok AS INTEGER) LIMIT 1", (program, name))]
    assert len(found) == len(names), f"brak bloków {names} w programie {code} {level} {form} {cycle}"
    return found


def block_id(code: str, level: str, form: str, cycle: str, name: str) -> str:
    return block_ids(code, level, form, cycle, [name])[0]


def plan_names(cycle: str, blocks: list[str], semester: int) -> set[str]:
    if not blocks:
        return set()
    marks = ", ".join("?" * len(blocks))
    return {row[0] for row in environment().db.execute(
        f"SELECT DISTINCT nazwa FROM plan WHERE cykl = ? AND semestr = ? AND blok IN ({marks})", (cycle, semester, *blocks))}


def plan_ects(cycle: str, blocks: list[str], semester: int) -> float:
    marks = ", ".join("?" * len(blocks))
    rows = environment().db.execute(f"SELECT DISTINCT COALESCE(mk, nazwa), godziny, ects FROM plan WHERE cykl = ? "
                                    f"AND semestr = ? AND blok IN ({marks})", (cycle, semester, *blocks)).fetchall()
    return sum(row[2] for row in rows)


def coordinator(mk: str, cycle: str) -> str | None:
    row = environment().db.execute("SELECT koordynator FROM karty WHERE mk = ? AND cykl = ?", (mk, cycle)).fetchone()
    return row[0] if row else None


def topics_count(code: str, level: str) -> int:
    return environment().db.execute("SELECT COUNT(*) FROM zagadnienia WHERE kierunek = ? AND (stopien = ? OR stopien IS "
                                    "NULL)", (code, LEVELS[level])).fetchone()[0]


def plan_hours(code: str, level: str, cycle: str, name: str) -> set[int]:
    program = programme_id(code, level, "stacjonarne", cycle)
    return {row[0] for row in environment().db.execute(
        "SELECT DISTINCT p.godziny FROM plan p JOIN bloki b ON b.blok = p.blok AND b.cykl = p.cykl WHERE b.program = ? "
        "AND p.nazwa = ?", (program, name))}


# --- scenariusze

@dataclass
class Case:
    id: str
    category: int
    faculty: str
    title: str
    turns: list[str] = field(default_factory=list)  # pytania po kolei; sprawdzamy odpowiedź na ostatnie
    profile: Profile | None = None
    cohort: str | None = None  # rocznik wybrany w aplikacji (przyciski pod odpowiedzią)
    day: date = DAY
    rewrites: dict[str, str] = field(default_factory=dict)  # przepisanie pytania w rozmowie (atrapa modelu)
    expect: dict = field(default_factory=dict)
    check: Callable[[], list[str]] | None = None  # scenariusz bez pytania (przegląd danych, API)


def profile(kierunek: str, faculty: str, level: str = "I", form: str = "stacjonarne", cycle: str | None = None,
            semester: int | None = None, kod: str | None = None, block: str | None = None, start: str | None = None,
            override: str | None = None, chosen: int | None = None, enabled: bool = True, code: str = "") -> Profile:
    """Profil studiów jak po logowaniu przez USOS; `block` — nazwa specjalności (S z KRK według kodu kierunku)."""
    ident = block_id(code, level, form, cycle, block) if block else None
    return Profile("student", [Programme(kierunek, FACULTIES[faculty], LEVELS[level], form, cycle, semester, kod, ident,
                                         start)], 0, override, enabled, chosen)


def plan(code: str, level: str, form: str, cycle: str, blocks: list[str], electives: list[str] = ()) -> dict:
    return {"code": code, "level": level, "form": form, "cycle": cycle, "blocks": list(blocks),
            "electives": list(electives)}


CASES: list[Case] = []


def add(case: Case) -> None:
    assert case.id not in {other.id for other in CASES}, case.id
    CASES.append(case)


NOW = "jakie zajęcia mam w tym semestrze?"
EF_SPECS = ["AA - Inżynieria systemów informatycznych", "Z - Inżynieria systemów złożonych",
            "TT - Informatyka w przedsiębiorstwie", "AI - Sztuczna inteligencja"]
AA = "AA - Inżynieria systemów informatycznych"
FDP2 = "Inżynieria i analiza danych"
FDP_PLAN = "Analiza danych"  # blok planu wspólnego kierunku w KRK


# Bloki planu wspólnego i grupy do wyboru programów (scenariusz mówi, które bloki są planem osoby).
BASE = {"FDP": [FDP_PLAN], "FK": ["Zastosowania matematyki w ekonomii"], "BB-I": ["A/B"],
        "KP": ["Zarządzanie i inżynieria produkcji"]}
ELECTIVES = {("FDP", "II"): ["Podgrupa modułów wybieralnych"],
             ("FK", "I", "2024/2025"): ["Humanistyczne zajęcia wybieralne 4.1", "Wykłady monograficzne",
                                        "Zajęcia wybieralne 5.1", "Zajęcia wybieralne 6.1"],
             ("BB", "I"): ["Moduły wybieralne, specjalnościowe"],
             ("KP", "I"): ["Przedmioty do wyboru - 5 semestr", "Przedmioty do wyboru - 6 semestr",
                           "Przedmioty do wyboru - 7 semestr"]}


def semester_case(ident: str, faculty: str, title: str, kierunek: str, code: str, level: str, form: str, cycle: str,
                  spec: str | None, expected: int | str, question: str = NOW, day: date = DAY,
                  base: list[str] | None = None, specs: list[str] | None = None, electives: list[str] | None = None,
                  source: str | None = None, **extra) -> Case:
    """Lista zajęć semestru dla profilu: numer semestru i przedmioty z bloków planu osoby (SQL)."""
    if base is None:
        base = BASE.get(f"{code}-{level}", BASE.get(code, [])) if not spec else []
    if electives is None:
        electives = ELECTIVES.get((code, level, cycle), ELECTIVES.get((code, level), []))
    blocks = base + ([spec] if spec else (specs or []))
    # Semestru nie da się ustalić — dopytanie z przyciskami semestrów (karta programu bez listy przedmiotów).
    expect = {"kind": "dopytanie" if expected == "nieznany" else "odpowiedz", "semester": expected}
    if isinstance(expected, int):
        expect["plan"] = plan(code, level, form, cycle, blocks, electives)
    if source:
        expect["source"] = source
    return Case(ident, 1, faculty, title, [question], profile(kierunek, faculty, level, form, cycle, block=spec, code=code,
                                                              **extra), day=day, expect=expect)


def build() -> None:
    if not DATA or CASES:
        return
    # 1. Semestry i cykle (roczniki 2023–2026, I stopień od października, II stopień od lata i od października).
    c1 = [
        ("S1-01", "WEiI", "I st., rocznik 2023/2024 → semestr 7", "Informatyka", "EF", "I", "stacjonarne", "2023/2024", AA, 7),
        ("S1-02", "WEiI", "I st., rocznik 2024/2025 → semestr 5", "Informatyka", "EF", "I", "stacjonarne", "2024/2025", AA, 5),
        ("S1-03", "WEiI", "I st., rocznik 2025/2026 → semestr 3", "Informatyka", "EF", "I", "stacjonarne", "2025/2026", AA, 3),
        ("S1-04", "WEiI", "I st., rocznik 2026/2027 → semestr 1", "Informatyka", "EF", "I", "stacjonarne", "2026/2027", AA, 1),
        ("S1-05", "WZ", "I st. 6-semestralne, rocznik 2024/2025 → semestr 5", "Zarządzanie", "ZZ", "I", "stacjonarne",
         "2024/2025", "BT 1. Zarządzanie finansami", 5),
        ("S1-06", "WZ", "I st. 6-semestralne, rocznik 2023/2024 — studia już zakończone (semestr 7 > 6)", "Zarządzanie",
         "ZZ", "I", "stacjonarne", "2023/2024", "BT 1. Zarządzanie finansami", "nieznany"),
        ("S1-07", "WCh", "I st., rocznik 2025/2026 → semestr 3 (specjalność)", "Technologia chemiczna", "CC", "I",
         "stacjonarne", "2025/2026", "Analiza chemiczna w przemyśle i środowisku", 3),
        ("S1-09", "WMiFS", "I st. 6-semestralne, rocznik 2024/2025 → semestr 5", "Matematyka", "FK", "I", "stacjonarne",
         "2024/2025", None, 5),
        ("S1-11", "WBMiL", "I st. 8-semestralne, rocznik 2023/2024 → semestr 7 (Pilotaż)", "Lotnictwo i kosmonautyka", "ML",
         "I", "stacjonarne", "2023/2024", "Pilotaż", 7),
        ("S1-12", "WBMiL", "I st. niestacjonarne 8-semestralne, rocznik 2024/2025 → semestr 5", "Mechanika i budowa maszyn",
         "MM", "I", "niestacjonarne", "2024/2025", "Inżynieria spawalnictwa", 5),
        ("S1-13", "WEiI", "I st. niestacjonarne, rocznik 2023/2024 → semestr 7", "Elektrotechnika", "EE", "I",
         "niestacjonarne", "2023/2024", "P - Przetwarzanie i użytkowanie energii elektrycznej", 7),
        ("S1-17", "WMiFS", "II st. 3-semestralne od lata, rocznik 2025/2026 → semestr 2", FDP2, "FDP", "II",
         "stacjonarne", "2025/2026", None, 2),
        ("S1-18", "WEiI", "II st. od lata ze specjalnością, rocznik 2025/2026 → semestr 2", "Informatyka", "EF", "II",
         "stacjonarne", "2025/2026", "I - Inżynieria inteligentnych systemów informatycznych", 2),
        ("S1-19", "WCh", "II st. od lata, rocznik 2025/2026 → semestr 2", "Technologia chemiczna", "CC", "II",
         "stacjonarne", "2025/2026", "Technologia produktów leczniczych", 2),
        ("S1-20", "WBIŚiA", "II st. od lata (Architektura), rocznik 2025/2026 → semestr 2", "Architektura", "BA", "II",
         "stacjonarne", "2025/2026", "BLOK ARCHITEKTURA", 2),
        ("S1-22", "WMiFS", "II st. od lata, rocznik 2026/2027 — jeszcze się nie zaczęły", FDP2, "FDP", "II",
         "stacjonarne", "2026/2027", None, "nieznany"),
        ("S1-23", "WBMiL", "II st. od lata, rocznik 2025/2026 → semestr 2", "Inżynieria środków transportu", "MS", "II",
         "stacjonarne", "2025/2026", "Diagnostyka i rzeczoznawstwo samochodowe", 2),
        ("S1-24", "WZ", "II st. 4-semestralne od października, rocznik 2025/2026 → semestr 3", "Zarządzanie", "ZZ",
         "II", "stacjonarne", "2025/2026", "BT 3. Profesjonalny menedżer", 3),
        ("S1-25", "WMiFS", "II st. 4-semestralne, rocznik 2025/2026 → semestr 3", "Matematyka", "FK", "II",
         "stacjonarne", "2025/2026", None, 3),
        ("S1-26", "WZ", "II st. 4-semestralne ze specjalnością (pełny plan SK), rocznik 2025/2026 → semestr 3",
         "Bezpieczeństwo wewnętrzne", "ZB", "II", "stacjonarne", "2025/2026", "SK 2. Kryminologia i kryminalistyka", 3),
        ("S1-27", "WBIŚiA", "II st. niestacjonarne 4-semestralne, rocznik 2025/2026 → semestr 3", "Budownictwo", "BB",
         "II", "niestacjonarne", "2025/2026", "Budowa i Utrzymanie Mostów", 3),
        ("S1-33", "WMT", "II st. WMT (ta sama nazwa kierunku co na WBMiL), rocznik 2025/2026 → semestr 2",
         "Mechanika i budowa maszyn", "KM", "II", "stacjonarne", "2025/2026",
         "R - Robotyzacja i organizacja procesów wytwarzania", 2),
        ("S1-34", "WCh", "I st., rocznik 2024/2025 → semestr 5 (Biochemia stosowana)", "Biotechnologia", "CH", "I",
         "stacjonarne", "2024/2025", "Biochemia stosowana", 5),
    ]
    for ident, faculty, title, kierunek, code, level, form, cycle, spec, semester in c1:
        add(semester_case(ident, faculty, title, kierunek, code, level, form, cycle, spec, semester))
    add(semester_case("S1-08", "WBIŚiA", "I st. bez specjalności (plan A/B), rocznik 2024/2025 → semestr 5", "Budownictwo",
                      "BB", "I", "stacjonarne", "2024/2025", None, 5))
    add(semester_case("S1-10", "WMT", "I st. 8-semestralne WMT (ta sama nazwa co na WBMiL), rocznik 2025/2026 → semestr 3",
                      "Zarządzanie i inżynieria produkcji", "KP", "I", "stacjonarne", "2025/2026", None, 3))
    add(semester_case("S1-14", "WEiI", "dzień w semestrze letnim (15.03.2026): rocznik 2025/2026 → semestr 2",
                      "Informatyka", "EF", "I", "stacjonarne", "2025/2026", AA, 2, day=date(2026, 3, 15)))
    add(semester_case("S1-15", "WMiFS", "dzień w semestrze letnim 2026/27 (10.03.2027): rocznik 2026/2027 → semestr 2",
                      "Matematyka", "FK", "I", "stacjonarne", "2026/2027", None, 2, day=date(2027, 3, 10),
                      base=["Zastosowania matematyki w ekonomii"],
                      electives=["Języki obce", "Zajęcia wybieralne 1", "Zajęcia wybieralne 2"]))
    add(semester_case("S1-16", "WZ", "dodatek specjalnościowy, maj 2026: rocznik 2025/2026 → semestr 2",
                      "Bezpieczeństwo wewnętrzne", "ZB", "I", "stacjonarne", "2025/2026",
                      "Zarządzanie bezpieczeństwem transportu", 2, day=date(2026, 5, 20), base=["Przedmioty wspólne"]))
    add(semester_case("S1-21", "WMiFS", "II st. od lata w marcu 2026 → semestr 1", FDP2, "FDP", "II", "stacjonarne",
                      "2025/2026", None, 1, day=date(2026, 3, 15)))
    add(semester_case("S1-28", "WEiI", "numer semestru w pytaniu: „co mam na 2 semestrze?”", "Informatyka", "EF", "I",
                      "stacjonarne", "2024/2025", AA, 2, question="co mam na 2 semestrze?", source="pytanie"))
    add(semester_case("S1-29", "WZ", "„Jakie zajęcia są na 6 semestrze?” (Logistyka, BT 2)", "Logistyka", "ZL", "I",
                      "stacjonarne", "2024/2025", "BT 2. Zarządzanie procesami logistycznymi", 6,
                      question="Jakie zajęcia są na 6 semestrze?", source="pytanie"))
    add(Case("S1-30", 1, "WMiFS", "korekta w rozmowie: „ja jestem na 2 semestrze”", [NOW, "ja jestem na 2 semestrze"],
             profile(FDP2, "WMiFS", "II", cycle="2025/2026", code="FDP"),
             expect={"semester": 2, "source": "pytanie",
                     "plan": plan("FDP", "II", "stacjonarne", "2025/2026", [FDP_PLAN], ["Podgrupa modułów wybieralnych"])}))
    add(semester_case("S1-31", "WEiI", "etap z USOS (semestr 4) ma pierwszeństwo przed kalendarzem", "Informatyka", "EF",
                      "I", "stacjonarne", "2024/2025", AA, 4, semester=4, source="profil"))
    add(semester_case("S1-32", "WMiFS", "data przyjęcia z USOS w październiku: II st. od zimy → semestr 3", FDP2, "FDP",
                      "II", "stacjonarne", "2025/2026", None, 3, start="Z"))

    # 2. Specjalności i przedmioty do wyboru.
    c2 = [
        ("S2-01", "WMiFS", "bez specjalności, podgrupa wybieralna: semestr 2 (wybieralny II)", FDP2, "FDP", "II",
         "2025/2026", None, NOW, 2, [FDP_PLAN], ["Podgrupa modułów wybieralnych"]),
        ("S2-02", "WMiFS", "rocznik 2026/2027, semestr 2 z pytania", FDP2, "FDP", "II", "2026/2027", None,
         "co mam na 2 semestrze?", 2, [FDP_PLAN], ["Podgrupa modułów wybieralnych"]),
        ("S2-03", "WMiFS", "I st. z modułami do wyboru: semestr 5", FDP2, "FDP", "I", "2024/2025", None, NOW, 5,
         [FDP_PLAN], ["Podgrupa modułów wybieralnych", "Moduły kierunkowe do wyboru", "Moduły podstawowe do wyboru"]),
        ("S2-04", "WMiFS", "języki i zajęcia wybieralne: semestr 3", "Matematyka", "FK", "I", "2026/2027", None,
         "Jakie zajęcia są na 3 semestrze?", 3, ["Zastosowania matematyki w ekonomii"],
         ["Języki obce", "Zajęcia wybieralne 1", "Zajęcia wybieralne 2", "Zajęcia humanistyczno-społeczne wybieralne"]),
        ("S2-05", "WMiFS", "II st. z zajęciami wybieralnymi: semestr 2", "Matematyka", "FK", "II", "2026/2027", None,
         "co mam na 2 semestrze?", 2, ["Zastosowania matematyki w ekonomii"],
         ["Zajęcia wybieralne 1", "Zajęcia wybieralne 2"]),
        ("S2-06", "WEiI", "Elektromobilność: jeden plan, bez wariantów", "Elektromobilność", "EM", "I", "2026/2027", None,
         NOW, 1, ["Elektromobilność"], []),
        ("S2-07", "WMT", "przedmioty do wyboru w semestrze 5", "Zarządzanie i inżynieria produkcji", "KP", "I",
         "2026/2027", None, "Jakie zajęcia są na 5 semestrze?", 5, ["Zarządzanie i inżynieria produkcji"],
         ["Przedmioty do wyboru - 5 semestr"]),
        ("S2-08", "WMT", "II st. z grupą do wyboru (literówka w KRK „Predmioty”)", "Inteligentne systemy i technologie produkcji",
         "KIP", "II", "2026/2027", None, "co mam na 2 semestrze?", 2, ["Inteligentne systemy i technologie produkcji"],
         ["Predmioty do wyboru sem. 2"]),
        ("S2-09", "WBIŚiA", "plan A/B i moduły specjalnościowe do wyboru", "Budownictwo", "BB", "I", "2024/2025", None,
         NOW, 5, ["A/B"], ["Moduły wybieralne, specjalnościowe"]),
        ("S2-10", "WZ", "pełny program ramowy (Modern Management) i przedmioty do wyboru", "Modern Management", "ZME", "I",
         "2025/2026", None, "co mam na 4 semestrze?", 4, ["Pełny proogram ramowy"], ["Przedmioty do wyboru"]),
        ("S2-11", "WZ", "specjalność, lektoraty i praca dyplomowa do wyboru", "Finanse i rachunkowość", "ZF", "I",
         "2025/2026", "BT 1. Rachunkowość i podatki", "co mam na 3 semestrze?", 3, ["BT 1. Rachunkowość i podatki"],
         ["Język obcy", "Praca dyplomowa"]),
        ("S2-12", "WEiI", "specjalność AA: tylko jej przedmioty", "Informatyka", "EF", "I", "2024/2025", AA, NOW, 5, [AA],
         []),
        ("S2-13", "WEiI", "specjalność AI: tylko jej przedmioty", "Informatyka", "EF", "I", "2024/2025",
         "AI - Sztuczna inteligencja", NOW, 5, ["AI - Sztuczna inteligencja"], []),
        ("S2-14", "WEiI", "bez wybranej specjalności: przedmioty wszystkich specjalności", "Informatyka", "EF", "I",
         "2024/2025", None, NOW, 5, EF_SPECS, []),
        ("S2-15", "WBMiL", "specjalność Inżynieria spawalnictwa", "Mechanika i budowa maszyn", "MM", "I", "2024/2025",
         "Inżynieria spawalnictwa", NOW, 5, ["Inżynieria spawalnictwa"], []),
        ("S2-16", "WZ", "specjalność BT 3 (część wspólna pominięta — zawarta w pełnych planach)", "Zarządzanie", "ZZ",
         "I", "2024/2025", "BT 3. Nowoczesny marketing", NOW, 5, ["BT 3. Nowoczesny marketing"], []),
        ("S2-17", "WZ", "plan wspólny i dodatek specjalnościowy", "Bezpieczeństwo wewnętrzne", "ZB", "I", "2024/2025",
         "Zarządzanie bezpieczeństwem transportu", NOW, 5,
         ["Przedmioty wspólne", "Zarządzanie bezpieczeństwem transportu"], []),
        ("S2-18", "WZ", "pełny plan SK 2 (bez starych kopii części wspólnej)", "Bezpieczeństwo wewnętrzne", "ZB", "II",
         "2025/2026", "SK 2. Kryminologia i kryminalistyka", NOW, 3, ["SK 2. Kryminologia i kryminalistyka"], []),
        ("S2-19", "WBMiL", "specjalność Pilotaż, semestr 7", "Lotnictwo i kosmonautyka", "ML", "I", "2023/2024",
         "Pilotaż", NOW, 7, ["Pilotaż"], []),
        ("S2-20", "WEiI", "II st. od lata, specjalność OZ", "Elektrotechnika", "EE", "II", "2025/2026",
         "OZ - Odnawialne źródła energii i technika świetlna", NOW, 2,
         ["OZ - Odnawialne źródła energii i technika świetlna"], []),
        ("S2-21", "WZ", "II st. od lata, specjalność i terminologia w języku obcym do wyboru", "Logistyka", "ZL", "II",
         "2025/2026", "BT 4. Logistyka lotnicza", NOW, 2, ["BT 4. Logistyka lotnicza"],
         ["Terminologia logistyczna w języku obcym"]),
        ("S2-22", "WMiFS", "stary profil z blokiem-podgrupą (2118): pełny plan, nie sama podgrupa", FDP2, "FDP", "II",
         "2025/2026", "Podgrupa modułów wybieralnych", NOW, 2, [FDP_PLAN], ["Podgrupa modułów wybieralnych"]),
    ]
    for ident, faculty, title, kierunek, code, level, cycle, spec, question, semester, blocks, electives in c2:
        expect = {"kind": "odpowiedz", "semester": semester,
                  "plan": plan(code, level, "stacjonarne", cycle, blocks, electives)}
        if spec is None or ident == "S2-22":
            expect["panel_specs"] = []
        add(Case(ident, 2, faculty, title, [question],
                 profile(kierunek, faculty, level, cycle=cycle, block=spec, code=code), expect=expect))
    panels = [
        ("S2-23", "WEiI", "panel: Informatyka I st. — 4 specjalności", "Informatyka", "EF", "I", "2024/2025", EF_SPECS, None),
        ("S2-24", "WZ", "panel: dodatki specjalnościowe BW, bez planu wspólnego do wyboru", "Bezpieczeństwo wewnętrzne",
         "ZB", "I", "2024/2025", ["Bezpieczeństwo lokalne i zarządzanie kryzysowe",
                                  "Służby i formacje ochrony bezpieczeństwa", "Zarządzanie bezpieczeństwem transportu"],
         None),
        ("S2-25", "WBIŚiA", "panel: duplikat „A i B” w KRK — kierunek bez specjalności", "Energetyka", "BN", "I",
         "2026/2027", [], "A i B"),
        ("S2-26", "WBMiL", "panel: „Programowanie maszyn CNC” to specjalność", "Inżynieria mechaniczna", "MC", "I",
         "2025/2026", ["Komputerowo zintegrowane wytwarzanie", "Materiały konstrukcyjne", "Pojazdy samochodowe",
                       "Programowanie maszyn CNC"], None),
        ("S2-27", "WBMiL", "panel: bez „Nowej grupy raportowej” wśród specjalności", "Mechanika i budowa maszyn", "MM",
         "II", "2025/2026", None, None),
        ("S2-28", "WMiFS", "panel: kierunek bez specjalności — plan wspólny", FDP2, "FDP", "II", "2025/2026", [], FDP_PLAN),
    ]
    for ident, faculty, title, kierunek, code, level, cycle, specs, base in panels:
        add(Case(ident, 2, faculty, title, check=panel_check(kierunek, faculty, code, level, cycle, specs, base)))

    # 3. Przedmioty i nazwy potoczne (corpus/slownik.yaml).
    c3 = [
        ("S3-01", "WEiI", "„bazki na infie”", "Kto prowadzi bazki na infie I stopnia, rocznik 2024/2025?", "Bazy danych", "EF"),
        ("S3-02", "WMiFS", "„analiza 1 na matematyce”", "Ile ECTS ma analiza 1 na matematyce I stopnia, rocznik 2026/2027?",
         "Analiza matematyczna 1", "FK"),
        ("S3-03", "WEiI", "„AiSD na infie”", "Jak zaliczyć AiSD na infie I stopnia, rocznik 2024/2025?",
         "Algorytmy i struktury danych", "EF"),
        ("S3-09", "WBMiL", "„fizyka 1 na LiK”", "Ile ECTS ma fizyka 1 na LiK, rocznik 2025/2026?", "Fizyka 1", "ML"),
        ("S3-10", "WEiI", "„numerki na infie”", "Jak zaliczyć numerki na infie I stopnia, rocznik 2026/2027?",
         "Metody numeryczne", "EF"),
        ("S3-11", "WEiI", "„GK na infie”", "Kto uczy GK na infie I stopnia, rocznik 2024/2025?", "Grafika komputerowa", "EF"),
        ("S3-12", "WEiI", "„dyskretna na infie”", "Czy z dyskretnej jest egzamin na infie I stopnia, rocznik 2025/2026?",
         "Matematyka dyskretna 1", "EF"),
        ("S3-13", "WBIŚiA", "„wytrzymałka na budowlance”", "Jak zdać wytrzymałkę na budowlance I stopnia, rocznik "
         "2025/2026?", "Wytrzymałość materiałów", "BB"),
        ("S3-14", "WMiFS", "„algebra na matmie”", "Ile godzin ma algebra na matmie I stopnia, rocznik 2025/2026?",
         "Algebra liniowa", "FK"),
        ("S3-16", "WMiFS", "nazwa kierunku i przedmiotu w pytaniu", "Ile ECTS ma statystyka wielowymiarowa na inżynierii i "
         "analizie danych II stopnia, rocznik 2025/2026?", "Statystyka wielowymiarowa", "FDP"),
        ("S3-21", "WEiI", "„na elektryku”", "Ile godzin ma teoria obwodów na elektryku I stopnia, rocznik 2025/2026?",
         "Teoria obwodów", "EE"),
        ("S3-22", "WCh", "„na chemii”", "Jak zaliczyć chemię fizyczną na chemii I stopnia, rocznik 2025/2026?",
         "Chemia fizyczna", "CC"),
        ("S3-23", "WCh", "„na biotechu”", "Jakie są wymagania wstępne do mikrobiologii ogólnej na biotechu I stopnia, "
         "rocznik 2025/2026?", "Mikrobiologia ogólna", "CH"),
        ("S3-24", "WBMiL", "„na mechatronice”", "Ile ECTS ma termodynamika na mechatronice I stopnia, rocznik 2026/2027?",
         "Termodynamika", "ME"),
        ("S3-25", "WBMiL", "„fizyka 1 na MiBM” bez stopnia", "Jak zaliczyć fizykę 1 na MiBM, rocznik 2025/2026?",
         "Fizyka 1", "MM"),
    ]
    for ident, faculty, title, question, course, code in c3:
        add(Case(ident, 3, faculty, title, [question], expect={"kind": "odpowiedz", "listed": (course, code)}))
    add(Case("S3-04", 3, "WEiI", "„SO” z profilu USOS", ["Czy z SO jest egzamin?"],
             profile("Informatyka", "WEiI", cycle="2024/2025", kod="EF-DI", code="EF"),
             expect={"kind": "odpowiedz", "listed": ("Systemy operacyjne", "EF")}))
    for ident, faculty, title, question, name in (
            ("S3-05", "WEiI", "„AiR” — program kierunku", "Ile trwa AiR?", "Automatyka i robotyka"),
            ("S3-06", "WEiI", "„EiT” — program kierunku", "Ile semestrów ma EiT?", "Elektronika i telekomunikacja"),
            ("S3-07", "WMT", "„ZIP” — program kierunku", "Ile godzin praktyki zawodowej jest na ZIP?",
             "Zarządzanie i inżynieria produkcji")):
        add(Case(ident, 3, faculty, title, [question], expect={"kind": "odpowiedz", "programme": name}))
    add(Case("S3-08", 3, "WBMiL", "„1 semestr MiBM” — pełna lista semestru", ["Jakie przedmioty są na 1 semestrze MiBM I "
                                                                            "stopnia, rocznik 2026/2027?"],
             expect={"semester": 1, "plan": plan("MM", "I", "stacjonarne", "2026/2027", [
                 "Inżynieria napędów pojazdów samochodowych", "Inżynieria odlewnictwa",
                 "Inżynieria odnawialnych źródeł energii", "Inżynieria pojazdów samochodowych", "Inżynieria spawalnictwa",
                 "Komputerowo wspomagane wytwarzanie", "Napędy mechaniczne", "Programowanie i automatyzacja obróbki",
                 "Przetwórstwo tworzyw i kompozytów polimerowych"])}))
    add(Case("S3-15", 3, "WMiFS", "„bazy danych na analizie danych” — przedmiot z planu", ["W którym semestrze są bazy "
                                                                                          "danych na analizie danych I "
                                                                                          "stopnia, rocznik 2024/2025?"],
             expect={"kind": "odpowiedz", "listed": ("Bazy danych", "FDP")}))
    add(Case("S3-17", 3, "WMiFS", "nazwa kierunku w pytaniu o własne zajęcia nie wybiera przedmiotów",
             ["jakie mam zajęcia w tym semestrze na analizie danych?"], profile(FDP2, "WMiFS", "II", cycle="2025/2026",
                                                                                 code="FDP"),
             expect={"semester": 2, "plan": plan("FDP", "II", "stacjonarne", "2025/2026", [FDP_PLAN],
                                                 ["Podgrupa modułów wybieralnych"])}))
    add(Case("S3-18", 3, "WEiI", "„3 semestr informatyki” — pełna lista wszystkich specjalności",
             ["Jakie zajęcia są na 3 semestrze informatyki I stopnia, rocznik 2024/2025?"],
             expect={"semester": 3, "plan": plan("EF", "I", "stacjonarne", "2024/2025", EF_SPECS)}))
    add(Case("S3-19", 3, "WEiI", "„na infie” w pytaniu o bieżący semestr z profilu ze specjalnością",
             ["Jakie zajęcia mam w tym semestrze na infie I stopnia?"],
             profile("Informatyka", "WEiI", cycle="2024/2025", block=AA, code="EF"),
             expect={"semester": 5, "plan": plan("EF", "I", "stacjonarne", "2024/2025", [AA])}))
    add(Case("S3-20", 3, "WBIŚiA", "„co mam na 1 semestrze na budowlance”",
             ["co mam na 1 semestrze na budowlance I stopnia, rocznik 2026/2027?"],
             expect={"semester": 1, "plan": plan("BB", "I", "stacjonarne", "2026/2027", ["A/B"],
                                                 ["Moduły wybieralne, specjalnościowe"])}))

    # 4. Prowadzący i koordynatorzy.
    c4 = [
        ("S4-01", "WEiI", "koordynator przedmiotu z kierunku i rocznika w pytaniu",
         "Kto jest koordynatorem przedmiotu Bazy danych na informatyce I stopnia, rocznik 2024/2025?", "Bazy danych"),
        ("S4-02", "WCh", "prowadzący (WCh)", "Kto prowadzi mikrobiologię ogólną na biotechnologii I stopnia, rocznik "
         "2025/2026?", "Mikrobiologia ogólna"),
        ("S4-03", "WBIŚiA", "prowadzący (WBIŚiA)", "Kto prowadzi mechanikę budowli na budownictwie I stopnia, rocznik "
         "2025/2026?", "Mechanika budowli"),
        ("S4-05", "WEiI", "dwóch koordynatorów na karcie", "Kto uczy teorii obwodów na elektrotechnice I stopnia, rocznik "
         "2025/2026?", "Teoria obwodów"),
        ("S4-06", "WCh", "dwóch koordynatorów (WCh)", "Kto prowadzi chemię fizyczną na technologii chemicznej I stopnia, "
         "rocznik 2025/2026?", "Chemia fizyczna"),
        ("S4-07", "WZ", "prowadzący (WZ)", "Kto prowadzi rachunkowość finansową na zarządzaniu I stopnia, rocznik "
         "2024/2025?", "Rachunkowość finansowa"),
        ("S4-08", "WBMiL", "prowadzący (WBMiL)", "Kto prowadzi termodynamikę na lotnictwie I stopnia, rocznik 2026/2027?",
         "Termodynamika"),
        ("S4-09", "WMiFS", "koordynator (WMiFS)", "Kto jest koordynatorem algebry liniowej na matematyce I stopnia, "
         "rocznik 2025/2026?", "Algebra liniowa"),
        ("S4-10", "WBMiL", "prowadzący (mechatronika)", "Kto prowadzi wytrzymałość materiałów na mechatronice I stopnia, "
         "rocznik 2026/2027?", "Wytrzymałość materiałów"),
    ]
    for ident, faculty, title, question, course in c4:
        add(Case(ident, 4, faculty, title, [question], expect={"subject": course, "coordinator_sql": True}))
    add(Case("S4-04", 4, "WMiFS", "koordynator z profilu USOS", ["Kto jest koordynatorem statystyki wielowymiarowej?"],
             profile(FDP2, "WMiFS", "II", cycle="2025/2026", code="FDP"),
             expect={"subject": "Statystyka wielowymiarowa", "coordinator_sql": True}))
    people = [
        ("S4-11", "WEiI", "przedmioty osoby (nazwisko z tytułem)", "Jakie przedmioty prowadzi dr hab. Strzałka?",
         {"person": "Strzałka", "first": "Dominik", "people": 1}),
        ("S4-12", "WMiFS", "nazwisko w dopełniaczu", "Czego uczy prof. Górnickiego?",
         {"person": "Górnicki", "first": "Jarosław", "people": 1}),
        ("S4-14", "WEiI", "imię zawęża osoby o tym samym nazwisku", "Jakie przedmioty prowadzi dr inż. Bartosz Trybus?",
         {"person": "Trybus", "first": "Bartosz", "people": 1}),
        ("S4-15", "WMiFS", "magister — prowadząca zajęcia", "Z czym ma zajęcia mgr inż. Joanna Rysz?",
         {"person": "Rysz", "first": "Joanna", "people": 1}),
        ("S4-16", "WEiI", "przedmioty osoby w bieżącym semestrze", "Jakie przedmioty prowadzi dr hab. Strzałka w tym "
         "semestrze?", {"person": "Strzałka", "first": "Dominik", "people": 1, "now": True}),
        ("S4-17", "WMiFS", "„koordynuje”", "Jakie przedmioty koordynuje prof. Olszowy?",
         {"person": "Olszowy", "first": "Leszek", "people": 1}),
        ("S4-18", "WCh", "mgr Strzałka (tytuł zawęża)", "Jakie przedmioty prowadzi mgr Strzałka?",
         {"person": "Strzałka", "first": "Anna", "people": 1}),
    ]
    for ident, faculty, title, question, expect in people:
        add(Case(ident, 4, faculty, title, [question], expect={"teachers": expect, "none": ["program", "subjects"]}))
    # Kilka osób o tym samym nazwisku bez imienia w pytaniu — dopytanie z przyciskami osób (nie zgadywanie).
    add(Case("S4-13", 4, "WEiI", "trzy osoby o tym samym nazwisku — dopytanie o osobę", ["Jakie zajęcia ma dr Trybus?"],
             expect={"kind": "dopytanie", "choices_min": 2, "none": ["program", "subjects"]}))
    add(Case("S4-19", 4, "PRz", "nieznane nazwisko — bez wymyślonej karty", ["Jakie przedmioty prowadzi dr Zażółćgęślak?"],
             expect={"none": ["teachers"]}))
    for ident, faculty, title, question, course in (
            ("S4-20", "WMiFS", "przedmiot bez kierunku — karty o tej nazwie", "Kto prowadzi historię matematyki?",
             "Historia matematyki"),
            ("S4-22", "WMiFS", "koordynator bez kierunku", "Kto uczy statystyki wielowymiarowej?",
             "Statystyka wielowymiarowa")):
        add(Case(ident, 4, faculty, title, [question], expect={"course_teachers": course}))
    # Plan 5.1: przedmiot w więcej niż 4 programach zakresu — dopytanie o kierunek z przyciskami (nie lista kart).
    add(Case("S4-21", 4, "WEiI", "„bazy danych” bez kierunku — na 5 kierunkach: dopytanie o kierunek",
             ["Kto jest koordynatorem przedmiotu bazy danych?"],
             expect={"kind": "dopytanie", "choices_min": 4, "none": ["subjects"]}))

    # 5. Opłaty za powtarzanie zajęć (godziny z planu × stawka wydziału z zał. 4).
    c5 = [
        ("S5-01", "WEiI", "przedmiot i rocznik w pytaniu", "Ile zapłacę za powtarzanie baz danych na informatyce I stopnia, "
         "rocznik 2024/2025?", ("EF", "I", "2024/2025", "Bazy danych"), None),
        ("S5-02", "WEiI", "nowa stawka 2026/2027", "Ile zapłacę za powtarzanie baz danych na informatyce I stopnia, "
         "rocznik 2026/2027?", ("EF", "I", "2026/2027", "Bazy danych"), None),
        ("S5-07", "WZ", "stawka WZ", "Ile kosztuje powtarzanie rachunkowości finansowej na zarządzaniu I stopnia, rocznik "
         "2024/2025?", ("ZZ", "I", "2024/2025", "Rachunkowość finansowa"), None),
        ("S5-08", "WCh", "stawka WCh", "Ile kosztuje powtarzanie chemii fizycznej na technologii chemicznej I stopnia, "
         "rocznik 2025/2026?", ("CC", "I", "2025/2026", "Chemia fizyczna"), None),
        ("S5-09", "WMiFS", "stawka WMiFS 2026/2027", "Ile kosztuje powtarzanie algebry liniowej na matematyce I stopnia, "
         "rocznik 2026/2027?", ("FK", "I", "2026/2027", "Algebra liniowa"), None),
        ("S5-11", "WBMiL", "stawka WBMiL", "Ile zapłacę za powtarzanie fizyki 1 na lotnictwie I stopnia, rocznik "
         "2025/2026?", ("ML", "I", "2025/2026", "Fizyka 1"), None),
        ("S5-12", "WBIŚiA", "stawka WBIŚiA 2026/2027", "Ile zapłacę za powtarzanie mechaniki budowli na budownictwie I "
         "stopnia, rocznik 2026/2027?", ("BB", "I", "2026/2027", "Mechanika budowli"), None),
        ("S5-20", "WEiI", "rocznik 2023/2024", "Ile zapłacę za powtarzanie grafiki komputerowej na informatyce I stopnia, "
         "rocznik 2023/2024?", ("EF", "I", "2023/2024", "Grafika komputerowa"), None),
        ("S5-10", "WMT", "ZIP na WMT (skrót wydziału w pytaniu)", "Ile zapłacę za powtarzanie termodynamiki na ZIP na WMT, "
         "rocznik 2025/2026?", ("KP", "I", "2025/2026", "Termodynamika"), "WMT"),
    ]
    for ident, faculty, title, question, (code, level, cycle, course), rate_faculty in c5:
        add(Case(ident, 5, faculty, title, [question],
                 expect={"kind_not": "dopytanie", "fee": {"course": (code, level, cycle, course),
                                                      "rate": RATES[cycle][rate_faculty or faculty]}}))
    add(Case("S5-03", 5, "PRz", "ECTS bez rocznika i kierunku — dopytanie o brakujące dane",
             ["Mam 2 niezdane przedmioty po 5 ECTS — ile zapłacę?"],
             expect={"kind": "dopytanie", "fee": {"no_amount": True, "ects": True}}))
    add(Case("S5-04", 5, "WEiI", "ECTS z profilem: stawka bez kwoty, opłata nie zależy od ECTS",
             ["Mam 2 niezdane przedmioty po 5 ECTS — ile zapłacę?"],
             profile("Informatyka", "WEiI", cycle="2024/2025", kod="EF-DI", code="EF"),
             expect={"kind_not": "dopytanie", "fee": {"rate": 23, "no_amount": True, "ects": True}}))
    add(Case("S5-05", 5, "WEiI", "liczba godzin w pytaniu: 30 godz. × stawka",
             ["Ile kosztuje powtarzanie 30 godzin wykładów z matematyki na informatyce I stopnia dla rocznika 2025/2026?"],
             expect={"kind_not": "dopytanie", "fee": {"rate": 23, "amounts": ["690"]}}))
    add(Case("S5-06", 5, "WBIŚiA", "45 h ćwiczeń z fizyki (WBIŚiA)",
             ["Ile zapłacę za powtarzanie 45 h ćwiczeń z fizyki na budownictwie I stopnia, rocznik 2024/2025?"],
             expect={"kind_not": "dopytanie", "fee": {"rate": 21, "amounts": ["945"]}}))
    add(Case("S5-13", 5, "WEiI", "studia niestacjonarne — kwotę ustala dziekan",
             ["Ile zapłacę za powtarzanie baz danych na informatyce niestacjonarnej I stopnia, rocznik 2024/2025?"],
             expect={"kind_not": "dopytanie", "fee": {"form": "niestacjonarne", "no_amount": True, "rate": None}}))
    add(Case("S5-14", 5, "WEiI", "cykl 2020/2021 — inna zasada, bez stawki godzinowej",
             ["Ile zapłacę za powtarzanie baz danych na informatyce I stopnia, rocznik 2020/2021?"],
             expect={"kind_not": "dopytanie", "fee": {"no_amount": True, "rate": None, "text": "proporcjonalnie"}}))
    add(Case("S5-15", 5, "WEiI", "przedmiot z profilu USOS", ["Ile zapłacę za powtarzanie systemów operacyjnych?"],
             profile("Informatyka", "WEiI", cycle="2024/2025", kod="EF-DI", code="EF"),
             expect={"kind_not": "dopytanie", "fee": {"course": ("EF", "I", "2024/2025", "Systemy operacyjne"), "rate": 23}}))
    add(Case("S5-16", 5, "WMiFS", "wariant do wyboru (podgrupa wybieralna)", ["Ile zapłacę za powtarzanie historii "
                                                                             "matematyki?"],
             profile(FDP2, "WMiFS", "II", cycle="2025/2026", code="FDP"),
             expect={"kind_not": "dopytanie", "fee": {"course": ("FDP", "II", "2025/2026",
                                                             "Przedmiot wybieralny II - Historia matematyki"),
                                                  "rate": 23}}))
    add(Case("S5-17", 5, "WEiI", "„warunek z baz danych” z profilu", ["Ile zapłacę za warunek z baz danych?"],
             profile("Informatyka", "WEiI", cycle="2024/2025", kod="EF-DI", code="EF"),
             expect={"kind_not": "dopytanie", "fee": {"course": ("EF", "I", "2024/2025", "Bazy danych"), "rate": 23}}))
    add(Case("S5-18", 5, "WEiI", "same ECTS przy profilu: bez przeliczania ECTS na godziny",
             ["Ile kosztuje powtarzanie przedmiotu za 10 ECTS?"],
             profile("Informatyka", "WEiI", cycle="2024/2025", kod="EF-DI", code="EF"),
             expect={"kind_not": "dopytanie", "fee": {"rate": 23, "no_amount": True, "ects": True}}))
    add(Case("S5-19", 5, "PRz", "rocznik bez wydziału — stawki wszystkich wydziałów",
             ["Ile kosztuje powtarzanie zajęć dla rocznika 2025/2026?"],
             expect={"kind_not": "dopytanie", "fee": {"rate": None, "all_rates": "2025/2026", "no_amount": True}}))
    add(Case("S5-21", 5, "WZ", "specjalność BT 3 z profilu: „e-commerce” to przedmiot tej specjalności, nie BT 2",
             ["Ile zapłacę za powtarzanie e-commerce?"],
             profile("Zarządzanie", "WZ", "II", cycle="2025/2026", block="BT 3. Profesjonalny menedżer", code="ZZ"),
             expect={"kind_not": "dopytanie", "fee": {"course": ("ZZ", "II", "2025/2026",
                                                             "Techniki sprzedaży i e-commerce"), "rate": 16}}))

    # 6. Egzamin dyplomowy, praca dyplomowa i praktyki.
    c6 = [
        ("S6-01", "WEiI", "obrona inżynierska", "Jakie są zagadnienia na obronę inżynierską na informatyce?", "EF", "I"),
        ("S6-02", "WZ", "egzamin magisterski", "Jakie są zagadnienia na egzamin magisterski na zarządzaniu?", "ZZ", "II"),
        ("S6-03", "WZ", "egzamin dyplomowy I st.", "Jakie są zagadnienia na egzamin dyplomowy na logistyce I stopnia?",
         "ZL", "I"),
        ("S6-05", "WBIŚiA", "II st. budownictwa", "Jakie są zagadnienia na egzamin dyplomowy na budownictwie II stopnia?",
         "BB", "II"),
        ("S6-06", "WCh", "I st. technologii chemicznej", "Jakie są zagadnienia na egzamin dyplomowy na technologii "
         "chemicznej I stopnia?", "CC", "I"),
        ("S6-07", "WBMiL", "zagadnienia bez stopnia w źródle (WBMiL)", "Jakie są zagadnienia na egzamin dyplomowy na "
         "mechanice i budowie maszyn I stopnia?", "MM", "I"),
        ("S6-08", "WMiFS", "II st. matematyki", "Jakie są zagadnienia na egzamin dyplomowy na matematyce II stopnia?", "FK",
         "II"),
        ("S6-09", "WBIŚiA", "II st. architektury", "Jakie są zagadnienia na egzamin dyplomowy na architekturze II stopnia?",
         "BA", "II"),
        ("S6-11", "WBMiL", "I st. lotnictwa", "Jakie są zagadnienia na egzamin dyplomowy na lotnictwie I stopnia?", "ML",
         "I"),
        ("S6-12", "WMiFS", "II st. analizy danych", "Jakie są zagadnienia na egzamin dyplomowy na inżynierii i analizie "
         "danych II stopnia?", "FDP", "II"),
        ("S6-21", "WMT", "I st. ZIP (WMT)", "Jakie są zagadnienia na egzamin dyplomowy na ZIP na WMT?", "KP", "I"),
    ]
    for ident, faculty, title, question, code, level in c6:
        add(Case(ident, 6, faculty, title, [question], expect={"topics": (code, level)}))
    add(Case("S6-04", 6, "WZ", "zagadnienia z profilu USOS", ["Jakie są zagadnienia na egzamin dyplomowy?"],
             profile("Zarządzanie", "WZ", "II", cycle="2025/2026", code="ZZ"), expect={"topics": ("ZZ", "II")}))
    add(Case("S6-20", 6, "WBMiL", "zagadnienia II st. z profilu (WBMiL, źródło bez stopnia)",
             ["Jakie są zagadnienia na egzamin dyplomowy?"],
             profile("Inżynieria środków transportu", "WBMiL", "II", cycle="2025/2026", code="MS"),
             expect={"topics": ("MS", "II")}))
    add(Case("S6-10", 6, "WBIŚiA", "kierunek bez zagadnień — bez wymyślonej listy",
             ["Jakie są zagadnienia na egzamin dyplomowy na Civil engineering?"], expect={"none": ["topics"]}))
    for ident, question in (("S6-13", "Kto może być promotorem?"), ("S6-14", "Czy mogę zmienić promotora?")):
        add(Case(ident, 6, "PRz", f"praca dyplomowa (przepisy): „{question}”", [question],
                 expect={"none": ["program", "subjects", "forms", "topics", "teachers"]}))
    for ident, faculty, question in (("S6-15", "WZ", "Jakie są zasady praktyk na WZ?"),
                                     ("S6-17", "WEiI", "Jakie są zasady praktyk na WEiI?"),
                                     ("S6-19", "WMiFS", "Gdzie złożyć pracę dyplomową na WMiFS?")):
        add(Case(ident, 6, faculty, f"wydział z pytania w wyszukiwaniu: „{question}”", [question],
                 expect={"search_faculty": faculty, "none": ["program", "subjects", "topics", "teachers"]}))
    add(Case("S6-16", 6, "WZ", "dokumenty przed praktyką — formularze wydziału kierunku",
             ["Jakie dokumenty muszę złożyć przed praktyką na logistyce?"], expect={"forms_faculty": "WZ"}))
    add(Case("S6-18", 6, "WEiI", "praktyka zawodowa w programie", ["Ile trwa praktyka zawodowa na informatyce I stopnia, "
                                                                    "rocznik 2024/2025?"],
             expect={"programme": "Informatyka", "cohort": "2024/2025"}))

    # 7. Rozmowy wieloturowe.
    tuition = ["Ile płacę za semestr?", "To kierunek Informatyka, rocznik 2024/2025",
               "A na drugim semestrze jak to wyglądało?"]
    t3 = "Ile płaciłem za drugi semestr na kierunku Informatyka, rocznik 2024/2025?"
    add(Case("S7-01", 7, "PRz", "czesne bez rocznika — dopytanie", tuition[:1], expect={"kind": "dopytanie"}))
    add(Case("S7-02", 7, "WEiI", "odpowiedź na dopytanie: kierunek i rocznik", tuition[:2],
             expect={"kind_not": "dopytanie", "cohort": "2024/2025", "asked_contains": ["płacę za semestr",
                                                                                    "Informatyka"]}))
    add(Case("S7-03", 7, "WEiI", "trzecia tura: inny semestr bez zgubienia kierunku i rocznika", tuition,
             expect={"kind_not": "dopytanie", "cohort": "2024/2025", "asked_contains": ["Informatyka", "2024/2025"],
                     "no_semester_list": True}))
    fee = ["Ile zapłacę za powtarzanie baz danych?", "2024/2025, informatyka I stopnia", "A dla rocznika 2026/2027?"]
    add(Case("S7-04", 7, "PRz", "opłata bez rocznika — dopytanie o wszystko naraz", fee[:1], expect={"kind": "dopytanie"}))
    add(Case("S7-05", 7, "WEiI", "odpowiedź na dopytanie o opłatę", fee[:2],
             expect={"kind_not": "dopytanie", "fee": {"course": ("EF", "I", "2024/2025", "Bazy danych"), "rate": 23}}))
    add(Case("S7-06", 7, "WEiI", "trzecia tura: inny rocznik", fee,
             expect={"kind_not": "dopytanie", "fee": {"course": ("EF", "I", "2026/2027", "Bazy danych"), "rate": 27}}))
    fdp = profile(FDP2, "WMiFS", "II", cycle="2025/2026", code="FDP")
    fdp_plan = ["Podgrupa modułów wybieralnych"]
    turns = [NOW, "ja jestem na 2 semestrze", "a na pierwszym?", "a na trzecim semestrze?"]
    for ident, count, semester in (("S7-07", 1, 2), ("S7-08", 2, 2), ("S7-09", 3, 1), ("S7-10", 4, 3)):
        add(Case(ident, 7, "WMiFS", f"rozmowa o semestrach, tura {count}: semestr {semester}", turns[:count], fdp,
                 expect={"semester": semester, "plan": plan("FDP", "II", "stacjonarne", "2025/2026", [FDP_PLAN],
                                                            fdp_plan)}))
    add(Case("S7-11", 7, "WEiI", "„a na czwartym?” zachowuje kierunek z pierwszego pytania",
             ["Jakie przedmioty są na 3 semestrze informatyki I stopnia, rocznik 2024/2025?", "a na czwartym?"],
             expect={"semester": 4, "plan": plan("EF", "I", "stacjonarne", "2024/2025", EF_SPECS)}))
    add(Case("S7-12", 7, "WBIŚiA", "zmiana kierunku w rozmowie (architektura zamiast informatyki)",
             ["Ile semestrów trwa informatyka I stopnia?", "A jak to wygląda na architekturze?"],
             expect={"programme": "Architektura"}))
    ef = profile("Informatyka", "WEiI", cycle="2024/2025", block=AA, code="EF")
    add(Case("S7-13", 7, "WEiI", "„chodzi o 4 semestr” po pytaniu o bieżący semestr", [NOW, "chodzi o 4 semestr"], ef,
             expect={"semester": 4, "plan": plan("EF", "I", "stacjonarne", "2024/2025", [AA])}))
    add(Case("S7-14", 7, "WEiI", "druga tura o innym przedmiocie (koordynator)",
             ["Kto prowadzi bazy danych na informatyce I stopnia, rocznik 2024/2025?", "a systemy operacyjne?"],
             expect={"subject": "Systemy operacyjne", "coordinator_sql": True}))
    add(Case("S7-15", 7, "PRz", "dopytanie o opłatę, odpowiedź samym rocznikiem",
             ["Ile zapłacę za powtarzanie baz danych?", "2024/2025"],
             expect={"kind_not": "dopytanie", "cohort": "2024/2025"}))
    add(Case("S7-16", 7, "WEiI", "„a w tym semestrze?” — zajęcia prowadzącego teraz",
             ["Jakie przedmioty prowadzi dr hab. Strzałka?", "a w tym semestrze?"],
             expect={"teachers": {"person": "Strzałka", "first": "Dominik", "people": 1, "now": True}}))
    add(Case("S7-17", 7, "WMiFS", "po liście semestru pytanie o przedmiot — karta przedmiotu, nie lista",
             [NOW, "Ile ECTS ma statystyka wielowymiarowa?"], fdp,
             expect={"listed": ("Statystyka wielowymiarowa", "FDP"), "no_semester_list": True}))
    add(Case("S7-18", 7, "WEiI", "„jestem na drugim semestrze” ze specjalnością z profilu",
             [NOW, "jestem na drugim semestrze"], ef,
             expect={"semester": 2, "plan": plan("EF", "I", "stacjonarne", "2024/2025", [AA])}))
    add(Case("S7-19", 7, "WMiFS", "„co mam na 2 semestrze?”, potem „a na trzecim?”",
             ["co mam na 2 semestrze?", "a na trzecim?"], fdp,
             expect={"semester": 3, "plan": plan("FDP", "II", "stacjonarne", "2025/2026", [FDP_PLAN], fdp_plan)}))
    add(Case("S7-20", 7, "WZ", "II st. bez specjalności: „ja jestem na 4 semestrze”",
             [NOW, "ja jestem na 4 semestrze"], profile("Zarządzanie", "WZ", "II", cycle="2025/2026", code="ZZ"),
             expect={"semester": 4, "complete": False, "plan": plan("ZZ", "II", "stacjonarne", "2025/2026", [
                 "BT 1. Rachunkowość w zarządzaniu finansami przedsiębiorstw", "BT 2. Start-up - kreowanie innowacyjnego "
                 "biznesu", "BT 3. Profesjonalny menedżer", "BT 4. Project portfolio manager",
                 "BT 5. Psychologia w biznesie"], ["Zajęcia do wyboru"])}))

    # 8. Braki w profilu i pytania o inne kierunki.
    add(Case("S8-01", 8, "PRz", "bez profilu i kierunku — bez wymyślonej listy", [NOW], expect={"none": ["program"]}))
    add(Case("S8-02", 8, "WBIŚiA", "student informatyki pyta o architekturę — kierunek z pytania",
             ["Jakie przedmioty są na 1 semestrze architektury I stopnia?"], ef,
             expect={"semester": 1, "plan": plan("BA", "I", "stacjonarne", "2024/2025", ["Architektura"])}))
    add(Case("S8-03", 8, "WBIŚiA", "inny kierunek w pytaniu o program", ["Ile semestrów trwa architektura?"], ef,
             expect={"programme": "Architektura"}))
    add(Case("S8-04", 8, "WEiI", "profil wyłączony", [NOW],
             profile("Informatyka", "WEiI", cycle="2024/2025", block=AA, code="EF", enabled=False),
             expect={"none": ["program"]}))
    add(Case("S8-05", 8, "WEiI", "rocznik poprawiony w „Twoje studia” (2025/2026)", [NOW],
             profile("Informatyka", "WEiI", cycle="2024/2025", semester=5, block=AA, override="2025/2026", code="EF"),
             expect={"semester": 3, "source": "kalendarz", "plan": plan("EF", "I", "stacjonarne", "2025/2026", [AA])}))
    add(Case("S8-06", 8, "PRz", "kierunek spoza KRK (Fizyka techniczna) — bez karty", [NOW],
             Profile("student", [Programme("Fizyka techniczna", FACULTIES["WMiFS"], LEVELS["I"], "stacjonarne",
                                           "2024/2025")]), expect={"none": ["program"]}))
    add(Case("S8-07", 8, "WEiI", "semestr i rocznik z pytania przed etapem z USOS",
             ["Jakie przedmioty są na 3 semestrze informatyki I stopnia dla rocznika 2025/2026?"],
             profile("Informatyka", "WEiI", cycle="2024/2025", semester=5, code="EF"),
             expect={"semester": 3, "plan": plan("EF", "I", "stacjonarne", "2025/2026", EF_SPECS)}))
    add(Case("S8-08", 8, "WEiI", "II stopień w pytaniu, rocznik profilu bez II stopnia — bez listy I stopnia",
             ["jakie zajęcia mam w tym semestrze na II stopniu?"],
             profile("Informatyka", "WEiI", cycle="2024/2025", block=AA, code="EF"), expect={"none": ["program"]}))
    add(Case("S8-09", 8, "WEiI", "profil bez rocznika — prośba o semestr", [NOW],
             profile("Informatyka", "WEiI", cycle=None, code="EF"), expect={"semester": "nieznany"}))
    add(Case("S8-10", 8, "WEiI", "rocznik wybrany w aplikacji inny niż w profilu — semestr z kalendarza", [NOW],
             profile("Informatyka", "WEiI", cycle="2024/2025", semester=5, block=AA, code="EF"), cohort="2025/2026",
             expect={"semester": 3, "source": "kalendarz", "plan": plan("EF", "I", "stacjonarne", "2025/2026", [AA])}))
    add(Case("S8-11", 8, "WEiI", "bez profilu: semestr z pytania, najnowszy cykl (zaznaczony)",
             ["co mam na 2 semestrze informatyki I stopnia?"],
             expect={"semester": 2, "assumed_cycle": True, "plan": plan("EF", "I", "stacjonarne", "2026/2027",
                                                                        EF_SPECS)}))
    add(Case("S8-12", 8, "WMiFS", "rocznik II st., który się jeszcze nie zaczął", [NOW],
             profile(FDP2, "WMiFS", "II", cycle="2026/2027", code="FDP"), expect={"semester": "nieznany"}))
    add(Case("S8-13", 8, "WZ", "studia zakończone (rocznik 2023/2024, 6 semestrów)", [NOW],
             profile("Zarządzanie", "WZ", cycle="2023/2024", code="ZZ"), expect={"semester": "nieznany"}))
    add(Case("S8-14", 8, "WEiI", "nazwa kierunku z USOS inna niż w KRK — kierunek z id programu", [NOW],
             Profile("student", [Programme("Informatyka, st. I-go stopnia", FACULTIES["WEiI"], LEVELS["I"],
                                           "stacjonarne", "2024/2025", None, "EF-DI")]),
             expect={"semester": 5, "plan": plan("EF", "I", "stacjonarne", "2024/2025", EF_SPECS)}))
    add(Case("S8-15", 8, "PRz", "Szkoła Doktorska: semestr 5 rocznika 2024/2025", [NOW],
             Profile("doktorant", [Programme("Szkoła Doktorska", FACULTIES["PRz"], "szkoła doktorska", "stacjonarne",
                                             "2024/2025")]),
             expect={"semester": 5, "plan": plan("SD", "SD", "stacjonarne", "2024/2025", ["Szkoła Doktorska"])}))
    add(Case("S8-16", 8, "WMT", "profil WMT: ZIP z WMT, nie z WBMiL", [NOW],
             profile("Zarządzanie i inżynieria produkcji", "WMT", cycle="2025/2026", code="KP"),
             expect={"semester": 3, "plan": plan("KP", "I", "stacjonarne", "2025/2026",
                                                 ["Zarządzanie i inżynieria produkcji"])}))

    # 9. Spójność magazynu — przegląd każdego wydziału.
    for short in ("WEiI", "WZ", "WCh", "WBIŚiA", "WMiFS", "WMT", "WBMiL"):
        add(Case(f"S9-{short}-plan", 9, short, "plan każdego semestru z bloków programu i tego samego cyklu, warianty "
                                               "osobno", check=sweep_plans(short)))
        add(Case(f"S9-{short}-bloki", 9, short, "rodzaje bloków: plan albo co najmniej dwie specjalności, suma ECTS "
                                                "semestru", check=sweep_blocks(short)))

    # 10. Dane dla aplikacji (API i panel „Twoje studia”).
    for ident, title, check in api_checks():
        add(Case(ident, 10, "PRz", title, check=check))


# --- sprawdzanie

def verify(case: Case, response, helper: Assistant) -> list[str]:
    problems: list[str] = []
    expect = case.expect
    card = response.program

    def fail(text: str) -> None:
        problems.append(text)

    if "kind" in expect and response.kind != expect["kind"]:
        fail(f"rodzaj odpowiedzi {response.kind}, oczekiwany {expect['kind']} ({response.text[:120]})")
    if "kind_not" in expect and response.kind == expect["kind_not"]:
        fail(f"rodzaj odpowiedzi {response.kind} ({response.text[:120]})")
    for name in expect.get("none", []):
        if getattr(response, name, None) is not None:
            fail(f"niepotrzebna karta „{name}”")
    if "choices_min" in expect and len(response.choices) < expect["choices_min"]:
        fail(f"{len(response.choices)} przycisków wyboru, oczekiwane co najmniej {expect['choices_min']}")
    if "semester" in expect:
        wanted = expect["semester"]
        if card is None:
            fail("brak karty „Program studiów”")
        elif wanted == "nieznany":
            if card.semester is not None or not card.semester_unknown or card.courses:
                fail(f"semestr {card.semester} zamiast prośby o semestr (przedmioty: {len(card.courses)})")
        elif card.semester != wanted:
            fail(f"semestr {card.semester}, oczekiwany {wanted}")
    if "source" in expect and card is not None and card.semester_source != expect["source"]:
        fail(f"źródło semestru {card.semester_source}, oczekiwane {expect['source']}")
    if "assumed_cycle" in expect and card is not None and card.assumed_cycle != expect["assumed_cycle"]:
        fail("cykl przyjęty bez zaznaczenia")
    if "complete" in expect and card is not None and card.plan is not None and card.plan.complete != expect["complete"]:
        fail(f"plan.complete {card.plan.complete}")
    if "plan" in expect and card is not None and isinstance(card.semester, int):
        problems += plan_problems(expect["plan"], card)
    if "programme" in expect:
        if card is None or expect["programme"] not in (card.program.name, card.program.code):
            fail(f"program {card.program.name if card else None}, oczekiwany {expect['programme']}")
    if "listed" in expect:
        course, code = expect["listed"]
        shown = {(item.name, card.program.code) for item in card.courses} if card else set()
        shown |= ({(item.course.name, item.program.code) for item in response.subjects.cards}
                  if response.subjects else set())
        if (course, code) not in shown:
            fail(f"brak przedmiotu „{course}” kierunku {code} na kartach (są: {sorted(shown)[:5]})")
    if "subject" in expect:
        problems += subject_problems(expect["subject"], response, expect.get("coordinator_sql"))
    if "teachers" in expect:
        problems += teacher_problems(expect["teachers"], response, case.day)
    if "course_teachers" in expect:
        problems += course_teacher_problems(expect["course_teachers"], response)
    if "fee" in expect:
        problems += fee_problems(expect["fee"], response)
    if "topics" in expect:
        code, level = expect["topics"]
        topics = response.topics
        if topics is None or topics.code != code:
            fail(f"zagadnienia {topics.code if topics else None}, oczekiwane {code}")
        elif len(topics.topics) != topics_count(code, level):
            fail(f"{len(topics.topics)} zagadnień, w magazynie {topics_count(code, level)}")
    if "search_faculty" in expect and helper.searcher.faculties[-1] != expect["search_faculty"]:
        fail(f"wydział w wyszukiwaniu {helper.searcher.faculties[-1]}, oczekiwany {expect['search_faculty']}")
    if "forms_faculty" in expect and (response.forms is None or response.forms.faculty != expect["forms_faculty"]):
        fail(f"formularze wydziału {response.forms.faculty if response.forms else None}")
    if "cohort" in expect and response.cohort != expect["cohort"]:
        fail(f"rocznik {response.cohort}, oczekiwany {expect['cohort']}")
    for part in expect.get("asked_contains", []):
        if part not in response.asked:
            fail(f"pytanie rozumiane jako „{response.asked}” — bez „{part}”")
    if expect.get("no_semester_list") and card is not None and (card.semester or card.semester_unknown):
        fail("lista zajęć semestru zamiast odpowiedzi na pytanie")
    return problems


def plan_problems(wanted: dict, card) -> list[str]:
    problems = []
    program = card.program
    if (program.code, program.level, program.form, program.cycle) != (wanted["code"], LEVELS.get(wanted["level"]),
                                                                      wanted["form"], wanted["cycle"]):
        problems.append(f"program {program.code} {program.level} {program.form} {program.cycle}, oczekiwany "
                        f"{wanted['code']} {wanted['level']} {wanted['form']} {wanted['cycle']}")
        return problems
    level = wanted["level"]
    blocks = block_ids(wanted["code"], level, wanted["form"], wanted["cycle"], wanted["blocks"])
    obligatory = plan_names(wanted["cycle"], blocks, card.semester)
    electives = block_ids(wanted["code"], level, wanted["form"], wanted["cycle"], wanted["electives"])
    options = plan_names(wanted["cycle"], electives, card.semester) - obligatory
    shown = {course.name for course in card.courses}
    offered = {course.name for course in card.options}
    if shown != obligatory:
        problems.append(f"przedmioty obowiązkowe: nadmiarowe {sorted(shown - obligatory)[:4]}, brakujące "
                        f"{sorted(obligatory - shown)[:4]}")
    if offered != options:
        problems.append(f"warianty do wyboru: nadmiarowe {sorted(offered - options)[:4]}, brakujące "
                        f"{sorted(options - offered)[:4]}")
    if shown & offered:
        problems.append(f"wariant do wyboru wśród obowiązkowych: {sorted(shown & offered)[:3]}")
    if card.plan is not None and card.plan.complete and abs(card.plan.ects - plan_ects(wanted["cycle"], blocks,
                                                                                         card.semester)) > 0.01:
        problems.append(f"suma ECTS {card.plan.ects}, w planie {plan_ects(wanted['cycle'], blocks, card.semester)}")
    other = [course.name for course in card.courses + card.options if course.semester != card.semester]
    if other:
        problems.append(f"przedmioty z innego semestru: {other[:3]}")
    return problems


def subject_problems(course: str, response, coordinator_sql: bool | None) -> list[str]:
    cards = response.subjects.cards if response.subjects else []
    item = next((item for item in cards if item.course.name == course), None)
    if item is None:
        return [f"brak karty przedmiotu „{course}” (są: {[item.course.name for item in cards]})"]
    if coordinator_sql:
        expected = coordinator(item.course.mk, item.program.cycle) if item.course.mk else None
        got = item.card.coordinator if item.card else None
        if expected != got:
            return [f"koordynator „{got}”, na karcie w magazynie „{expected}”"]
    return []


def teacher_problems(wanted: dict, response, day: date) -> list[str]:
    card = response.teachers
    if card is None or not card.people:
        return ["brak karty „Prowadzący”"]
    problems = []
    if "people" in wanted and len(card.people) != wanted["people"]:
        problems.append(f"{len(card.people)} osób: {[person.full for person in card.people]}")
    if "people_min" in wanted and len(card.people) < wanted["people_min"]:
        problems.append(f"tylko {len(card.people)} osób")
    db = environment().db
    for person in card.people:
        first, last = person.name.split(" ", 1)
        if last != wanted["person"] or ("first" in wanted and first != wanted["first"]):
            problems.append(f"osoba {person.full}")
        if not person.courses and not wanted.get("now"):
            problems.append(f"{person.full}: bez przedmiotów")
        for item in person.courses:
            rows = db.execute("SELECT p.mk, p.cykl FROM prowadzacy p JOIN karty k ON k.mk = p.mk AND k.cykl = p.cykl "
                              "WHERE p.imie = ? AND p.nazwisko = ? AND k.nazwa = ?", (first, last, item.name)).fetchall()
            if not rows:
                problems.append(f"{person.full}: „{item.name}” bez tej osoby na karcie")
            elif wanted.get("now") and not any(running_now(mk, cycle, day) for mk, cycle in rows):
                problems.append(f"{person.full}: „{item.name}” nie jest w planie bieżącego semestru")
    if wanted.get("now") and not card.term:
        problems.append("pytanie o bieżący semestr bez zawężenia listy")
    return problems


def running_now(mk: str, cycle: str, day: date) -> bool:
    """Przedmiot jest w bieżącym semestrze kalendarza któregoś rocznika: semestr planu = semestr rocznika (I stopień
    i II stopień 4-semestralny od października, II stopień 3-semestralny od lata)."""
    env = environment()
    year = int(cycle[:4])
    for program, level, semesters in env.db.execute(
            "SELECT DISTINCT b.program, pr.stopien, (SELECT MAX(p2.semestr) FROM plan p2 JOIN bloki b2 ON b2.blok = "
            "p2.blok AND b2.cykl = p2.cykl WHERE b2.program = b.program) FROM plan p JOIN bloki b ON b.blok = p.blok "
            "AND b.cykl = p.cykl JOIN programy pr ON pr.id = b.program WHERE p.mk = ? AND p.cykl = ?", (mk, cycle)):
        summer = level == "drugiego stopnia" and semesters % 2 == 1
        # Semestry od początku cyklu: zimowy Y/Y+1 = 1 (lato: letni Y/Y+1 = 1); dzień 9.11.2026 — zimowy 2026/27.
        winter_now = day.month >= 10 or day.month <= 2
        academic = day.year if day.month >= 10 else day.year - 1
        index = (academic - year) * 2 + (1 if winter_now else 2)
        number = index - 1 if summer else index
        for (semester,) in env.db.execute("SELECT DISTINCT p.semestr FROM plan p JOIN bloki b ON b.blok = p.blok AND "
                                          "b.cykl = p.cykl WHERE b.program = ? AND p.mk = ?", (program, mk)):
            if semester == number:
                return True
    return False


def course_teacher_problems(course: str, response) -> list[str]:
    """„Kto prowadzi X?” bez kierunku: karty przedmiotów o tej nazwie (operacja „kto_prowadzi”), koordynator z karty
    KRK tego rocznika."""
    subjects = response.subjects
    if subjects is None or not subjects.cards:
        return ["brak koordynatorów przedmiotu"]
    problems = []
    db = environment().db
    for item in subjects.cards:
        name, cycle = item.course.name, item.program.cycle
        if course.lower() not in name.lower():
            problems.append(f"inny przedmiot: „{name}”")
        coordinator = item.card.coordinator if item.card is not None else None
        found = {row[0] for row in db.execute("SELECT koordynator FROM karty WHERE nazwa = ? AND cykl = ?",
                                              (name, cycle))}
        if coordinator and not any(coordinator in text for text in found if text):
            problems.append(f"„{name}” ({item.program.name}): koordynator {coordinator} spoza karty")
    return problems


def fee_problems(wanted: dict, response) -> list[str]:
    fee = response.fee
    if fee is None:
        return ["brak wyliczenia opłaty"]
    problems = []
    if "rate" in wanted and fee.rate != wanted["rate"]:
        problems.append(f"stawka {fee.rate}, w zał. 4: {wanted['rate']}")
    if "course" in wanted:
        code, level, cycle, name = wanted["course"]
        hours = plan_hours(code, level, cycle, name)
        matched = [(course, amount) for course, amount in fee.courses if course.name == name]
        if not matched:
            problems.append(f"przedmiot „{name}” bez wyliczenia (są: {[course.name for course, _ in fee.courses]})")
        for course, amount in matched:
            if course.hours not in hours:
                problems.append(f"„{name}”: {course.hours} godz., w planie {sorted(hours)}")
            if abs(amount - course.hours * wanted["rate"]) > 0.01:
                problems.append(f"„{name}”: {amount} zł zamiast {course.hours} × {wanted['rate']}")
        if fee.program is not None and (fee.program.code, fee.program.cycle) != (code, cycle):
            problems.append(f"godziny z programu {fee.program.code} {fee.program.cycle}")
    if "amounts" in wanted and fee.expected != wanted["amounts"]:
        problems.append(f"kwoty {fee.expected}, oczekiwane {wanted['amounts']}")
    if wanted.get("no_amount") and fee.expected:
        problems.append(f"kwoty bez podstawy do wyliczenia: {fee.expected}")
    if wanted.get("ects") and not fee.ects_in_question:
        problems.append("pytanie o ECTS bez wyjaśnienia, że opłata od nich nie zależy")
    if "form" in wanted and fee.form != wanted["form"]:
        problems.append(f"forma {fee.form}")
    if "text" in wanted and wanted["text"] not in fee.text:
        problems.append(f"wyliczenie bez „{wanted['text']}”")
    if "all_rates" in wanted:
        truth = RATES[wanted["all_rates"]]
        listed = {round(rate) for rate in (fee.rates.faculties.values() if fee.rates else [])}
        if listed != set(truth.values()) and not set(truth.values()) <= listed:
            problems.append(f"stawki wydziałów {sorted(listed)}, w zał. 4 {sorted(set(truth.values()))}")
    return problems


# --- przeglądy magazynu (kategoria 9) i dane aplikacji (kategoria 10)

def programmes_of(short: str):
    env = environment()
    return [row for row in env.store.rows if env.store.faculty_of.get(row.code) == short]


def sweep_plans(short: str) -> Callable[[], list[str]]:
    def check() -> list[str]:
        problems, db = [], environment().db
        for row in programmes_of(short):
            own = {ident for (ident,) in db.execute("SELECT blok FROM bloki WHERE program = ?", (row.id,))}
            for spec in list(row.specialities) or [None]:
                for semester in range(1, (row.plan_semesters or 0) + 1):
                    part = row.semester_plan(spec, semester)
                    for course in part.courses + part.options:
                        found = db.execute(
                            f"SELECT COUNT(*) FROM plan WHERE cykl = ? AND semestr = ? AND nazwa = ? AND blok IN "
                            f"({', '.join('?' * len(own))})", (row.cycle, semester, course.name, *own)).fetchone()[0]
                        if not found:
                            problems.append(f"{row.code} {row.level[:5]} {row.cycle} sem. {semester}: „{course.name}” "
                                            "spoza bloków programu w tym cyklu")
                    if {course.name for course in part.courses} & {course.name for course in part.options}:
                        problems.append(f"{row.code} {row.cycle} sem. {semester}: wariant wśród obowiązkowych")
        return problems[:10]

    return check


def sweep_blocks(short: str) -> Callable[[], list[str]]:
    def check() -> list[str]:
        problems = []
        for row in programmes_of(short):
            if not row.blocks:
                continue
            specs = row.specialities
            if not row.base and len(specs) < 2:
                problems.append(f"{row.code} {row.level[:5]} {row.form[:6]} {row.cycle}: bez planu i bez wyboru "
                                f"specjalności ({row.kinds})")
            for ident in specs:
                if re.search(r"wybieraln|do\s+wyboru|języ|podgrup", row.blocks[ident], re.IGNORECASE):
                    problems.append(f"{row.code} {row.cycle}: „{row.blocks[ident]}” jako specjalność")
            if row.form != "stacjonarne":
                continue
            for spec in list(specs) or [None]:
                for semester in range(1, (row.plan_semesters or 0) + 1):
                    part = row.semester_plan(spec, semester)
                    if part.complete and part.courses and not 25 <= part.ects <= 36:
                        problems.append(f"{row.code} {row.level[:5]} {row.cycle} "
                                        f"{row.blocks.get(spec or '', '')[:20]} sem. {semester}: {part.ects:g} ECTS")
        return problems[:10]

    return check


def panel_check(kierunek: str, faculty: str, code: str, level: str, cycle: str, specs: list[str] | None,
                base: str | None) -> Callable[[], list[str]]:
    def check() -> list[str]:
        from prz_asystent.api.app import profile_json

        panel = profile_json(profile(kierunek, faculty, level, cycle=cycle, code=code), environment().store, DAY)
        names = sorted(block["nazwa"] for block in panel["bloki"])
        problems = []
        if specs is not None and names != sorted(specs):
            problems.append(f"specjalności w panelu {names}, oczekiwane {sorted(specs)}")
        if specs is None and any(re.search(r"grupa|wybieraln|wspóln", name, re.IGNORECASE) for name in names):
            problems.append(f"w panelu blok, który nie jest specjalnością: {names}")
        if specs is None and len(names) < 2:
            problems.append(f"za mało specjalności w panelu: {names}")
        if panel["plan_wspolny"] != base:
            problems.append(f"plan wspólny „{panel['plan_wspolny']}”, oczekiwany „{base}”")
        return problems

    return check


def api_checks() -> list[tuple[str, str, Callable[[], list[str]]]]:
    from prz_asystent.api.app import ProfileIn, profile_json
    from prz_asystent.api.views import program_json, teachers_json

    def ask(question: str, person: Profile | None = None):
        return assistant().ask(question, DAY, profile=person)

    fdp = lambda: profile(FDP2, "WMiFS", "II", cycle="2025/2026", code="FDP")  # noqa: E731
    ef = lambda: profile("Informatyka", "WEiI", cycle="2024/2025", code="EF")  # noqa: E731

    def program_fdp() -> list[str]:
        data = program_json(ask(NOW, fdp()).program)
        problems = []
        if data["razem"] != {"godziny": 430, "ects": 30.0}:
            problems.append(f"razem {data['razem']}")
        if len(data["przedmioty"]) != 11 or len(data["do_wyboru"]) != 2:
            problems.append(f"{len(data['przedmioty'])} przedmiotów, {len(data['do_wyboru'])} wariantów")
        if {option["miejsce"] for option in data["do_wyboru"]} != {"Przedmiot wybieralny II"}:
            problems.append(f"pozycje planu wariantów {[option['miejsce'] for option in data['do_wyboru']]}")
        return problems

    def program_ef() -> list[str]:
        data = program_json(ask(NOW, ef()).program)
        problems = [] if data["razem"] is None else [f"suma dla wszystkich specjalności naraz: {data['razem']}"]
        # Bez wybranej specjalności tabela ma tylko przedmioty wspólne, a specjalność wybiera się przyciskiem.
        if any(course["blok"] for course in data["przedmioty"]) or data["specjalnosci_do_wyboru"] != 4:
            problems.append("bez specjalności w tabeli są przedmioty specjalności albo brak liczby specjalności")
        return problems

    def panel(person: Profile, expected: dict) -> Callable[[], list[str]]:
        def check() -> list[str]:
            data = profile_json(person, environment().store, DAY)
            return [f"{key}: {data.get(key)}, oczekiwane {value}" for key, value in expected.items()
                    if data.get(key) != value]
        return check

    def teachers_person() -> list[str]:
        data = teachers_json(ask("Jakie przedmioty prowadzi dr hab. Strzałka?").teachers)
        person = data["osoby"][0] if data["osoby"] else {}
        problems = [] if "Strzałka" in person.get("pelna", "") else [f"osoba {person}"]
        if not person.get("przedmioty") or not all(item["kierunki"] for item in person["przedmioty"][:3]):
            problems.append("przedmioty bez kierunków")
        return problems

    def teachers_course() -> list[str]:
        # Operacja „kto_prowadzi”: karty przedmiotu z koordynatorem (JSON jak w aplikacji).
        from prz_asystent.api.views import subjects_json

        response = ask("Kto prowadzi historię matematyki?")
        data = subjects_json(response.subjects) if response.subjects is not None else []
        return [] if data and data[0].get("koordynator") else [f"dane {data}"]

    def validation() -> list[str]:
        from pydantic import ValidationError

        problems = []
        if ProfileIn(semestr=0).semestr != 0 or ProfileIn(semestr=12).semestr != 12:
            problems.append("semestr 0–12 odrzucony")
        try:
            ProfileIn(semestr=13)
            problems.append("semestr 13 przyjęty")
        except ValidationError:
            pass
        return problems

    def cookie() -> list[str]:
        restored = Profile.from_dict({**ef().to_dict(), "semestr": 99})
        return [] if restored.semestr is None else [f"semestr z ciasteczka {restored.semestr}"]

    def disabled() -> list[str]:
        data = profile_json(profile("Informatyka", "WEiI", cycle="2024/2025", code="EF", enabled=False),
                            environment().store, DAY)
        return [] if data["bloki"] == [] and data["semestr_wyliczony"] is None else [f"panel {data['bloki']}"]

    chosen = profile("Informatyka", "WEiI", cycle="2024/2025", code="EF", chosen=3)
    return [
        ("S10-01", "karta semestru: suma 430 godz. i 30 ECTS, 2 warianty z pozycją planu", program_fdp),
        ("S10-02", "karta semestru bez specjalności: bez sumy, w tabeli tylko przedmioty wspólne", program_ef),
        ("S10-03", "panel FDP: bez specjalności, plan wspólny, 3 semestry, wyliczony 2",
         panel(fdp(), {"bloki": [], "plan_wspolny": FDP_PLAN, "semestry": 3, "semestr_wyliczony": 2,
                       "semestr_zrodlo": "kalendarz"})),
        ("S10-04", "panel EF: 4 specjalności, 7 semestrów, wyliczony 5",
         panel(ef(), {"plan_wspolny": None, "semestry": 7, "semestr_wyliczony": 5})),
        ("S10-05", "panel: semestr wybrany w „Twoje studia”", panel(chosen, {"semestr": 3})),
        ("S10-06", "panel z etapem z USOS: źródło „USOS”",
         panel(profile(FDP2, "WMiFS", "II", cycle="2025/2026", semester=2, code="FDP"),
               {"semestr_wyliczony": 2, "semestr_zrodlo": "USOS"})),
        ("S10-07", "karta „Prowadzący”: osoba i kierunki przedmiotów", teachers_person),
        ("S10-08", "karta „Prowadzący” bez kierunku: koordynatorzy przedmiotu", teachers_course),
        ("S10-09", "API: semestr 0–12, 13 odrzucony", validation),
        ("S10-10", "ciasteczko profilu: semestr spoza zakresu pominięty", cookie),
        ("S10-11", "panel profilu wyłączonego", disabled),
    ]


def run(case: Case) -> list[str]:
    if case.check is not None:
        try:
            return case.check()
        except Exception as error:  # noqa: BLE001 — błąd scenariusza to wynik negatywny, nie przerwanie audytu
            return [f"{error.__class__.__name__}: {error}"]
    helper = assistant(case.rewrites)
    history: list[Turn] = []
    state = None  # jak aplikacja: stan rozmowy z poprzedniej odpowiedzi wraca z kolejnym pytaniem
    try:
        for question in case.turns[:-1]:
            before = helper.ask(question, case.day, cohort=case.cohort, history=list(history) or None,
                                profile=case.profile, state=state)
            history.append(Turn(question, before.kind, before.text, case.day))
            state = before.state
        response = helper.ask(case.turns[-1], case.day, cohort=case.cohort, history=history or None,
                              profile=case.profile, state=state)
        return verify(case, response, helper)
    except Exception as error:  # noqa: BLE001 — błąd scenariusza to wynik negatywny, nie przerwanie audytu
        return [f"{error.__class__.__name__}: {error}"]


build()


@pytest.mark.parametrize("case", CASES, ids=[case.id for case in CASES])
def test_scenariusz(case: Case) -> None:
    problems = run(case)
    assert not problems, f"{case.id} ({case.title}): " + "; ".join(problems)


def test_liczba_scenariuszy() -> None:
    assert len(CASES) >= 180 and len({case.category for case in CASES}) == 10


# --- raport

CATEGORIES = {1: "Semestry i cykle", 2: "Specjalności i przedmioty do wyboru", 3: "Przedmioty i nazwy potoczne",
              4: "Prowadzący i koordynatorzy", 5: "Opłaty za powtarzanie", 6: "Egzamin dyplomowy, praca dyplomowa, "
                                                                            "praktyki",
              7: "Rozmowy wieloturowe", 8: "Braki w profilu, inne kierunki", 9: "Spójność magazynu (przegląd)",
              10: "Dane dla aplikacji (API, panel)"}
FIXES = [
    "„co mam na 2 semestrze?” nie dawało listy semestru (rozpoznawane były tylko „jakie zajęcia…”) — "
    "`studies.semester_request`.",
    "„Jakie przedmioty prowadzi dr X w tym semestrze?” szło do listy zajęć osoby pytającej; teraz karta „Prowadzący” "
    "ma pierwszeństwo, a „w tym semestrze” zawęża przedmioty prowadzącego do bieżącego semestru roczników "
    "(`people.teachers_card`).",
    "Ta sama nazwa kierunku na dwóch wydziałach (Zarządzanie i inżynieria produkcji, Mechanika i budowa maszyn: WBMiL "
    "i WMT) — profil z wydziałem WMT dostawał plan WBMiL; teraz wydział z profilu albo skrót w pytaniu („ZIP na WMT”) "
    "zawęża programy (`match.programs_for`).",
    "Opłata: liczba godzin z pytania („30 godzin wykładów”) nie była liczona (godziny × stawka), a przy specjalności "
    "z profilu brane były przedmioty innych specjalności (`fees.fee_case`).",
    "Kontrola liczb: numeracja listy w odpowiedzi („10.”, „11.”) nie jest liczbą bez podstawy "
    "(`checks.without_list_numbers`).",
    "Bez wybranej specjalności przedmioty wspólne są osobno od przedmiotów specjalności, bez sumy godzin i ECTS.",
    "Przedmioty z literówką w KRK („Zjęcia wybieralne 2”) nie dają fałszywego braku na liście semestru.",
    "Na telefonie siatka aplikacji rosła do szerokości podpisu przycisku „Twoje studia” (przewijanie w poziomie).",
    "Pytanie bez stopnia („fizyka 1 na LiK”, „jak zaliczyć fizykę 1 na MiBM”) brało pierwszy program kierunku (II st., "
    "z „Fizyką współczesną” albo bez przedmiotu); teraz program, w którego planie przedmiot pasuje — najpierw z numerem "
    "z pytania (`match.best_programme`, karta programu i karta przedmiotu).",
    "Pytanie wymieniające własny kierunek („jakie mam zajęcia w tym semestrze na infie?”) gubiło specjalność, semestr "
    "i wydział z profilu — pokazywało przedmioty wszystkich specjalności (`match.studies`).",
    "„Jakie zajęcia ma dr X?” (szyk z „ma” po „zajęcia”) nie dawało karty „Prowadzący”.",
    "Studia niestacjonarne dostawały stawkę godzinową z zał. 4 (dotyczy tylko stacjonarnych) — teraz bez stawki, kwotę "
    "ustala dziekan.",
]


def report(path: Path = ROOT / "reports" / "test-180-scenariuszy-studia.md") -> int:
    results = [(case, run(case)) for case in CASES]
    passed = sum(1 for _, problems in results if not problems)
    by_category: dict[int, Counter] = defaultdict(Counter)
    by_faculty: dict[str, Counter] = defaultdict(Counter)
    for case, problems in results:
        state = "ok" if not problems else "błąd"
        by_category[case.category][state] += 1
        by_faculty[case.faculty][state] += 1
    lines = ["# Audyt planów studiów: test na 180+ scenariuszach", "",
             f"Data: {date.today().isoformat()}. Scenariusze: `tests/test_scenariuszy_studia.py` "
             f"({len(results)} scenariuszy w 10 kategoriach), raport generuje `.venv\\Scripts\\python.exe -I "
             "tests/test_scenariuszy_studia.py`.", "",
             "Scenariusze przechodzą przez cały potok asystenta (rozmowa, profil USOS, analiza pytania, karty danych, "
             "kontrole) na prawdziwym magazynie `data/studia.sqlite` i katalogu przepisów z `data/korpus.sqlite`. "
             "Model językowy i wyszukiwanie przepisów zastępują atrapy, więc wynik dotyczy danych i logiki (semestr, "
             "plan, specjalność, warianty do wyboru, prowadzący, opłaty, zagadnienia, rozmowa), a nie brzmienia "
             "odpowiedzi — to sprawdza ewaluacja z Bielikiem (`reports/ewaluacja-przedmioty.md`). Wzorce liczy SQL "
             "na tabelach magazynu (przedmioty z bloków wskazanych w scenariuszu, karty, zagadnienia), a stawki są "
             "przepisane z zał. 4 zarządzeń o wysokości opłat.", "",
             f"**Wynik: {passed} z {len(results)} scenariuszy ({passed / len(results):.0%}).**", "",
             "## Kategorie", "", "| Kategoria | Scenariusze | Zaliczone |", "|---|---|---|"]
    for number, name in CATEGORIES.items():
        counts = by_category[number]
        lines.append(f"| {number}. {name} | {sum(counts.values())} | {counts['ok']} |")
    lines += ["", "## Wydziały", "", "| Wydział | Scenariusze | Zaliczone |", "|---|---|---|"]
    for short in ("WEiI", "WZ", "WCh", "WBIŚiA", "WMiFS", "WMT", "WBMiL", "PRz"):
        counts = by_faculty[short]
        label = "ogólnouczelniane (bez wydziału)" if short == "PRz" else short
        lines.append(f"| {label} | {sum(counts.values())} | {counts['ok']} |")
    lines += ["", "## Anomalie wykryte w audycie i poprawione", ""] + [f"- {fix}" for fix in FIXES]
    lines += ["", "## Scenariusze", "", "| Id | Kategoria | Wydział | Scenariusz | Pytania | Wynik |",
              "|---|---|---|---|---|---|"]
    for case, problems in results:
        turns = " → ".join(f"„{turn}”" for turn in case.turns) or "przegląd danych"
        state = "zaliczony" if not problems else "NIE: " + "; ".join(problems)[:200]
        lines.append(f"| {case.id} | {case.category} | {case.faculty} | {case.title} | {turns} | {state} |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Scenariusze: {passed} z {len(results)}. Raport: {path}")
    for case, problems in results:
        if problems:
            print(f"  {case.id}: {'; '.join(problems)}")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(report())
