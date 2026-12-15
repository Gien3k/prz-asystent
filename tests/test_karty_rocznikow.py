"""Karty przedmiotów per rocznik (filar 4): odnośnik z `C=` rocznika wiersza, `osoby_cykl` i karta pożyczona,
pobranie w locie przy pytaniu o osoby jednego przedmiotu, zastrzeżenie bez sieci, kolejka dociągania w tle,
migracja magazynu, wybór strony przy budowie i korekta liczby semestrów — na fikcyjnym magazynie, bez sieci."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "tests") not in sys.path:
    sys.path.insert(0, str(ROOT / "tests"))

from test_studia import card_page  # noqa: E402

from prz_asystent.dialog import redakcja  # noqa: E402
from prz_asystent.answering.subjects import subject_cards  # noqa: E402
from prz_asystent.programs.match import Studies  # noqa: E402
from prz_asystent.studia import pobieranie  # noqa: E402
from prz_asystent.studia.budowa import fix_semesters  # noqa: E402
from prz_asystent.studia.dociaganie import Backfill  # noqa: E402
from prz_asystent.studia.karta import parse_card  # noqa: E402
from prz_asystent.studia.store import SCHEMA, Studia, card_url, ensure_schema, insert_card  # noqa: E402

KOWALIK, STAGRACZYNSKI = "dr inż. Marcin Kowalik", "dr Ryszard Stagraczyński"


def quantum_store(tmp_path: Path, fetch=None) -> Studia:
    """Informatyka kwantowa (mk 14796) w cyklach 2025/2026 i 2026/2027; karta 2025/2026 pożyczona z 2026/2027."""
    path = tmp_path / "studia.sqlite"
    with sqlite3.connect(path) as db:
        db.executescript(SCHEMA)
        db.execute("INSERT INTO kierunki VALUES ('FDP', 'WMiFS', 'Inżynieria i analiza danych')")
        for ident, cycle in ((1, "2025/2026"), (2, "2026/2027")):
            db.execute("INSERT INTO programy VALUES (?, 'FDP', 'Inżynieria i analiza danych', 'drugiego stopnia', "
                       "'stacjonarne', ?, 'WMiFS', NULL, 3, 90, 1000, NULL, NULL, NULL, NULL, 'plan', 'u', 'KRK')",
                       (ident, cycle))
            db.execute("INSERT INTO bloki VALUES (?, ?, ?, 'Analiza danych', 1000, 90, 'u')", (str(2100 + ident), cycle,
                                                                                               ident))
            db.execute("INSERT INTO plan VALUES (?, ?, 1, '14796', 'Informatyka kwantowa', 'FDP', NULL, 15, 0, 15, 0, "
                       "30, 3, 0, '', 'html')", (str(2100 + ident), cycle))
        page = card_page("Informatyka kwantowa", KOWALIK, cycle="2026/2027")
        own = parse_card(page)
        insert_card(db, "14796", "2026/2027", "2026/2027", own, "html", "2026-11-09")
        # Jak budowa z deduplikacją po planie: wiersz 2025/2026 z treścią i osobami strony 2026/2027.
        insert_card(db, "14796", "2025/2026", "2026/2027", own, "html", "2026-11-09", sections=False,
                    people="2026/2027")
    return Studia(path, fetch=fetch, raw_dir=tmp_path / "karty")


def test_odnosnik_z_cyklem_wiersza_i_karta_pozyczona(tmp_path) -> None:
    store = quantum_store(tmp_path)
    borrowed = store.card("14796", "2025/2026")
    assert borrowed.borrowed and borrowed.people_cycle == "2026/2027" and borrowed.coordinator == KOWALIK
    assert borrowed.url.endswith("C=2025") and borrowed.link == card_url("14796", "2025/2026", "html")
    own = store.card("14796", "2026/2027")
    assert not own.borrowed and own.link.endswith("C=2026")
    assert store.borrowed_cards([("14796", "2025/2026"), ("14796", "2026/2027")]) == [("14796", "2025/2026")]


def _quantum(store, found):
    """Przedmiot wskazany przez operację „kto_prowadzi” (linker w programie ramy) — karta nie czyta pytania."""
    from prz_asystent.programs.match import programs_for

    return [course for row in programs_for(found, store) for course in row.courses
            if course.name == "Informatyka kwantowa"][:1]


def test_pobranie_w_locie_karty_rocznika(tmp_path) -> None:
    calls = []

    def fetch(mk, cycle, card_format):
        calls.append((mk, cycle, card_format))
        return card_page("Informatyka kwantowa", STAGRACZYNSKI if cycle == "2025/2026" else KOWALIK, cycle=cycle)

    store = quantum_store(tmp_path, fetch)
    assert store.card("14796", "2025/2026").coordinator == KOWALIK and not calls  # bez pytania o osoby — bez sieci
    card = store.card("14796", "2025/2026", "html", people=True)
    assert calls == [("14796", "2025/2026", "html")]
    assert card.coordinator == STAGRACZYNSKI and not card.borrowed and card.link.endswith("C=2025")
    assert (tmp_path / "karty" / "2025" / "14796.html").exists()
    with sqlite3.connect(store.path) as db:
        people = db.execute("SELECT cykl, osoba FROM prowadzacy WHERE mk = '14796' AND rola = 'koordynator' "
                            "ORDER BY cykl").fetchall()
    assert people == [("2025/2026", STAGRACZYNSKI), ("2026/2027", KOWALIK)]
    assert store.card("14796", "2025/2026", people=True).coordinator == STAGRACZYNSKI and len(calls) == 1
    # Karta przedmiotu dla pytania o prowadzącego bierze kartę rocznika z ramy.
    found = Studies(name="Inżynieria i analiza danych", level="drugiego stopnia", form="stacjonarne",
                    cycle="2025/2026")
    subjects = subject_cards("", store, found, courses=_quantum(store, found), intents=["prowadzący"])
    assert subjects.cards[0].card.coordinator == STAGRACZYNSKI


def test_bez_sieci_zastrzezenie_i_znaczek(tmp_path) -> None:
    def broken(mk, cycle, card_format):
        raise TimeoutError("KRK nie odpowiada")

    store = quantum_store(tmp_path, broken)
    found = Studies(name="Inżynieria i analiza danych", level="drugiego stopnia", form="stacjonarne",
                    cycle="2025/2026")
    subjects = subject_cards("", store, found, courses=_quantum(store, found), intents=["prowadzący"])
    card = subjects.cards[0].card
    assert card.borrowed and card.coordinator == KOWALIK
    text = redakcja.subject_teachers_answer(subjects)
    assert "rocznik 2026/2027" in text and "karty rocznika 2025/2026 nie mam" in text
    from prz_asystent.api.views import subjects_json

    data = subjects_json(subjects)[0]
    assert data["pozyczona"] and data["osoby_cykl"] == "2026/2027" and data["url"].endswith("C=2025")


def test_kolejka_dociagania_w_tle(tmp_path) -> None:
    pages = []

    class Client:
        def get(self, url, params=None):
            pages.append(params)
            return card_page("Informatyka kwantowa", STAGRACZYNSKI, cycle="2025/2026")

        def close(self):
            pass

    store = quantum_store(tmp_path)
    queue = Backfill(store, client_factory=Client)
    assert queue.add([("14796", "2025/2026", "html"), ("14796", "2025/2026", "html"), ("x", "2025/2026", None)]) == 1
    queue._worker.join(timeout=10)
    assert pages == [{"mk": "14796", "format": "html", "C": "2025"}] and queue.done == 1
    assert store.card("14796", "2025/2026").coordinator == STAGRACZYNSKI


def test_migracja_starego_magazynu(tmp_path) -> None:
    path = tmp_path / "stary.sqlite"
    with sqlite3.connect(path) as db:
        db.executescript(SCHEMA.replace(" osoby_cykl TEXT,", ""))
        db.execute("INSERT INTO karty VALUES ('1', '2025/2026', '2026/2027', 'X', NULL, NULL, NULL, NULL, 'dr A', NULL, "
                   "'', NULL, 'https://krk.prz.edu.pl/karta.pl?mk=1&format=html&C=2026', NULL)")
        db.commit()
        assert Studia(path).card("1", "2025/2026").borrowed  # bez kolumny: osoby z cyklu źródła
        assert ensure_schema(db) and not ensure_schema(db)
        row = db.execute("SELECT osoby_cykl, url FROM karty").fetchone()
    assert row == ("2026/2027", "https://krk.prz.edu.pl/karta.pl?mk=1&format=html&C=2025")


def test_strona_karty_przy_budowie(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(pobieranie, "CARDS_DIR", tmp_path)
    (tmp_path / "2026").mkdir()
    (tmp_path / "2026" / "5.html").write_text("x", encoding="utf-8")
    assert pobieranie.nearest_page("5", "2026", ["2024", "2025", "2026"]) == "2026"
    assert pobieranie.nearest_page("5", "2025", ["2024", "2025", "2026"]) == "2026"  # najbliższy nowszy
    (tmp_path / "2025").mkdir()
    (tmp_path / "2025" / "5.html").write_text("x", encoding="utf-8")
    assert pobieranie.nearest_page("5", "2025", ["2024", "2025", "2026"]) == "2025"  # własna strona rocznika
    assert pobieranie.nearest_page("6", "2025", ["2025"]) is None


def test_korekta_liczby_semestrow_tylko_z_planu(tmp_path) -> None:
    store = quantum_store(tmp_path)
    with sqlite3.connect(store.path) as db:
        db.execute("UPDATE programy SET semestry = 4")  # metryczka z najwyższego numeru wszystkich bloków
        db.execute("UPDATE programy SET zrodlo = 'KRK i uchwała Senatu (BIP)' WHERE id = 2")
    changed = fix_semesters(store.path)
    assert changed == [(1, 4, 1)]  # plan programu ma tylko 1. semestr; metryczka z uchwały Senatu zostaje
    assert [row.semesters for row in Studia(store.path).rows] == [1, 4]
