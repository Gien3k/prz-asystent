"""Czas w rozmowie (`dialog/czas.py`, reports/plan-prawdziwe-ai.md 5.3): rok akademicki, edycja przedmiotu,
przesunięcia semestru i poprzednia edycja z powodem braku (tura 4 zgłoszonej rozmowy)."""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT / "src", ROOT / "tests"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from test_scenariuszy_studia import DATA, environment  # noqa: E402

from prz_asystent.dialog import czas  # noqa: E402

needs_data = pytest.mark.skipif(not DATA, reason="brak data/studia.sqlite albo data/korpus.sqlite")


def test_rok_akademicki_i_rocznik() -> None:
    assert czas.rok_akademicki(date(2026, 11, 10)) == 2026
    assert czas.rok_akademicki(date(2026, 9, 30)) == 2025
    assert czas.przesun_rocznik("2025/2026", -1) == "2024/2025"
    assert czas.przesun_rocznik("2025/2026", 1) == "2026/2027"


def test_edycja_przedmiotu() -> None:
    summer = SimpleNamespace(cycle="2025/2026", summer_start=True)
    autumn = SimpleNamespace(cycle="2024/2025", summer_start=False)
    assert czas.edycja(summer, SimpleNamespace(semester=1)) == czas.Edycja("2025/2026", "2025/2026", "letni")
    assert czas.edycja(summer, SimpleNamespace(semester=2)) == czas.Edycja("2025/2026", "2026/2027", "zimowy")
    assert czas.edycja(autumn, SimpleNamespace(semester=5)) == czas.Edycja("2024/2025", "2026/2027", "zimowy")


def test_przesuniecie_semestru() -> None:
    assert czas.semestr_przesuniety(5, rok=-1).wartosc == 3
    assert czas.semestr_przesuniety(2, zmiana=1, limit=3).wartosc == 3
    early = czas.semestr_przesuniety(2, rok=-1)
    assert early.wartosc is None and early.powod.startswith("rok temu nie było Cię jeszcze na tych studiach")
    assert "tej osoby" in czas.semestr_przesuniety(1, rok=-1, wlasne=False).powod
    assert czas.semestr_przesuniety(3, zmiana=1, limit=3).powod == "plan studiów kończy się na 3. semestrze"


@needs_data
def test_poprzednia_edycja_pierwszy_rocznik() -> None:
    """Pracownia problemowa II na IAD II st.: rocznik 2025/2026 jest pierwszy, dostępny jest 2026/2027."""
    store = environment().store
    row = next(row for row in store.rows if row.name == "Inżynieria i analiza danych" and row.level == "drugiego stopnia"
               and row.cycle == "2025/2026" and row.form == "stacjonarne")
    course = next(course for course in row.courses if course.name == "Pracownia problemowa II")
    earlier = czas.poprzednia_edycja(store, row, course, -1)
    assert earlier.wartosc is None and "2025/2026" in earlier.powod and "2026/2027" in earlier.dostepne
    later = czas.poprzednia_edycja(store, row, course, 1)
    assert later.wartosc is not None and later.wartosc[0].cycle == "2026/2027"
