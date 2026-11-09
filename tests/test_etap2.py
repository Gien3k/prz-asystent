"""Etap 2 rozwoju: pulpit startowy według roli, kalkulator „jeśli nie zdam”, trener obrony (zagadnienia powiązane
z przedmiotami), wyszukiwarka treści kształcenia i porównanie specjalności (`answering/tools.py`) — bez modelu.

Testy z danymi działają na prawdziwym magazynie studiów i katalogu przepisów; bez nich są pominięte."""

from __future__ import annotations

import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT / "src", ROOT / "tests"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from test_etap1 import NoDraft  # noqa: E402
from test_scenariuszy_studia import DATA, KORPUS, assistant, environment  # noqa: E402

from prz_asystent.answering import tools  # noqa: E402
from prz_asystent.evaluation.audyt import DAY, PROFILE_EF, PROFILE_FDP, make_profile  # noqa: E402
from prz_asystent.profile import Profile  # noqa: E402

needs_data = pytest.mark.skipif(not DATA, reason="brak data/studia.sqlite albo data/korpus.sqlite")


def test_rozpoznanie_pytan_do_narzedzi() -> None:
    assert tools.asks_fail("co jeśli nie zdam analizy statystycznej i drzew decyzyjnych?")
    assert tools.asks_fail("mam warunek z fizyki 1 i matematyki 2") and tools.asks_fail("Kalkulator: co jeśli nie zdam?")
    assert not tools.asks_fail("Jak zaliczyć bazy danych?")
    assert tools.asks_content("gdzie na moim kierunku jest Python?")
    assert tools.asks_content("na jakich przedmiotach są sieci neuronowe?")
    assert tools.asks_content("Na jakim kierunku na PRz jest Docker?")
    assert not tools.asks_content("Gdzie jest dziekanat Wydziału Zarządzania?")
    assert not tools.asks_content("Gdzie znajdę wniosek o urlop?")
    assert tools.asks_compare("jaką specjalność wybrać?") and tools.asks_compare("Porównaj specjalności na informatyce")
    assert tools.asks_compare("czym różnią się specjalności na moim kierunku?")
    assert tools.asks_compare("Jakie mam przedmioty do wyboru i czym się różnią?")
    # Wybór specjalności przyciskiem pod listą zajęć to nie prośba o porównanie.
    assert not tools.asks_compare("Jakie mam zajęcia w tym semestrze (specjalność: Awionika)?")


def test_suma_kalkulatora_i_limit_dlugu() -> None:
    data = {"limit": 8, "przedmioty": [
        {"nazwa": "A", "ects": 5, "oplata": 690.0, "kontynuacja": None, "wybrany": True},
        {"nazwa": "B", "ects": 4, "oplata": 1380.0, "kontynuacja": "B 2", "wybrany": False}]}
    one = tools.totals(data)
    assert one == {"wybrane": ["A"], "dlug": 5, "w_limicie": True, "oplata": 690.0, "kontynuowane": []}
    both = tools.totals(data, ["A", "B"])
    assert both["dlug"] == 9 and not both["w_limicie"] and both["oplata"] == 2070.0
    assert both["kontynuowane"] == [("B", "B 2")]


def helper():
    found = assistant()
    found.llm = NoDraft()  # narzędzia nie wołają modelu
    return found


@needs_data
def test_kalkulator_w_rozmowie() -> None:
    start = time.perf_counter()
    response = helper().ask("co jeśli nie zdam analiz statystycznych i drzew decyzyjnych?", DAY,
                            profile=make_profile(PROFILE_FDP))
    assert time.perf_counter() - start < 1.0 and response.instant
    data = response.tool
    assert data["rodzaj"] == "kalkulator" and data["semestr"] == 2 and data["limit"] == 8 and data["stawka"] == 23
    picked = {item["nazwa"]: item for item in data["przedmioty"] if item["wybrany"]}
    assert set(picked) == {"Analizy statystyczne", "Drzewa decyzyjne"}
    assert picked["Analizy statystyczne"]["oplata"] == 60 * 23 and picked["Drzewa decyzyjne"]["oplata"] == 30 * 23
    result = tools.totals(data)
    assert result["dlug"] == 5 and result["w_limicie"] and result["oplata"] == 2070
    assert "Dług: 5 ECTS — mieścisz się w limicie" in response.text and "2 070 zł" in response.text
    # Podstawa: § 42 ust. 2, 3 i 9 regulaminu studiów oraz § 16 zasad opłat.
    assert [(c.source.hit.entry.work, c.source.hit.entry.unit) for c in response.citations] == list(tools.CALC_RULES)
    assert any(form["sprawa"] in ("dlug", "powtarzanie") for form in data["formularze"])
    # Wszystkie przedmioty semestru: dług ponad limit.
    over = tools.totals(data, [item["nazwa"] for item in data["przedmioty"]])
    assert over["dlug"] == 30 and not over["w_limicie"]


@needs_data
def test_kalkulator_przedmiot_kontynuowany() -> None:
    store, catalog = environment().store, environment().catalog
    found = make_profile({"kierunek": "Informatyka", "wydzial": "WEiI", "cykl": "2026/2027"}).studies()
    from prz_asystent.programs.match import studies

    data = tools.calculator(store, catalog, studies("", store, found), DAY, semester=1)
    assert data is not None and data["semestr"] == 1
    continued = {item["nazwa"]: item["kontynuacja"] for item in data["przedmioty"] if item["kontynuacja"]}
    assert continued, "na 1. semestrze informatyki są przedmioty kontynuowane w 2. semestrze"
    name, following = next(iter(continued.items()))
    assert following != name


@needs_data
def test_zagadnienia_powiazane_z_przedmiotami() -> None:
    store = environment().store
    links = tools.linked_topics(store, "FDP", "drugiego stopnia")
    topics = store.topics("FDP", "drugiego stopnia")
    assert len(links) >= len(topics) // 2  # większość zagadnień ma przedmiot (wcześniej żadne na tym kierunku)
    groups = next(index for index, topic in enumerate(topics) if topic.text.startswith("Definicja i przykłady grup"))
    assert links[groups][0]["nazwa"] == "Elementy algebry abstrakcyjnej i teorii liczb" and links[groups][0]["mk"]
    names = {course.name for row in store.rows if row.code == "FDP" for course in row.courses}
    assert all(course["nazwa"] in names for found in links.values() for course in found)  # tylko przedmioty kierunku
    response = helper().ask("Jakie są zagadnienia na egzamin dyplomowy?", DAY, profile=make_profile(PROFILE_FDP))
    from prz_asystent.api.views import topics_json

    card = topics_json(response.topics)
    assert sum(bool(found) for group in card["grupy"] for found in group["przedmioty"]) >= len(topics) // 2
    assert all(len(group["przedmioty"]) == len(group["zagadnienia"]) for group in card["grupy"])


@needs_data
def test_wyszukiwarka_tresci() -> None:
    start = time.perf_counter()
    response = helper().ask("gdzie na moim kierunku jest Python?", DAY, profile=make_profile(PROFILE_FDP))
    assert time.perf_counter() - start < 1.0
    data = response.tool
    assert data["rodzaj"] == "tresci" and data["kierunek"] == "Inżynieria i analiza danych"
    first = data["wyniki"][0]
    assert first["nazwa"] == "Język Python w analizie danych" and first["semestr"] == 2 and first["mk"]
    assert first["koordynator"] and "Język Python w analizie danych (semestr 2)" in response.text
    neural = helper().ask("na jakich przedmiotach są sieci neuronowe?", DAY, profile=make_profile(PROFILE_EF))
    names = [item["nazwa"] for item in neural.tool["wyniki"]]
    assert "Rekurencyjne sieci neuronowe i transformery" in names and all(item["fragment"] or item["sekcja"]
                                                                          for item in neural.tool["wyniki"])
    everywhere = helper().ask("Na jakim kierunku na PRz jest Docker?", DAY)
    assert everywhere.tool["kierunki"] and everywhere.tool["kierunki"][0]["kierunek"].startswith("Informatyka")
    assert everywhere.tool["kierunki"][0]["przedmioty"][0]["fragment"]


@needs_data
def test_porownanie_specjalnosci_i_przedmiotow_do_wyboru() -> None:
    response = helper().ask("Porównaj specjalności na moim kierunku", DAY, profile=make_profile(PROFILE_EF))
    data = response.tool
    assert data["rodzaj"] == "porownanie" and data["tryb"] == "specjalnosci" and len(data["kolumny"]) == 4
    store = environment().store
    row = store.find("Informatyka", "pierwszego stopnia", "stacjonarne", "2024/2025")[0]
    common = {course.name for course in row.courses if not course.block}
    for column in data["kolumny"]:
        assert column["liczba"] == len(column["przedmioty"]) > 0
        assert not {course["nazwa"] for course in column["przedmioty"]} & common  # bez przedmiotów wspólnych
        assert column["egzaminy"] == sum(course["zaliczenie"] == "egzamin" for course in column["przedmioty"])
    assert "Informatyka ma 4 specjalności" in response.text
    electives = helper().ask("Jakie mam przedmioty do wyboru i czym się różnią?", DAY, profile=make_profile(PROFILE_FDP))
    group = electives.tool["grupy"][0]
    assert electives.tool["tryb"] == "do_wyboru" and group["miejsce"] == "Przedmiot wybieralny II"
    assert {item["etykieta"] for item in group["warianty"]} == {"Historia idei i odkryć naukowych", "Historia matematyki"}


@needs_data
def test_pulpit_wedlug_roli() -> None:
    store = environment().store
    student = tools.dashboard(make_profile(PROFILE_FDP), store, DAY)
    assert student["podsumowanie"] == ("Twój 2. semestr (Inżynieria i analiza danych, II st.): 11 przedmiotów · "
                                       "3 egzaminy · 30 ECTS")
    labels = [tile["etykieta"] for tile in student["kafelki"]]
    assert labels[:3] == ["Mój plan i egzaminy w tym semestrze", "Kalkulator: co, jeśli nie zdam przedmiotu?",
                          "Trener obrony (zagadnienia dyplomowe)"] and "Przedmioty do wyboru" in labels
    assert "Porównaj specjalności" in [tile["etykieta"] for tile in tools.dashboard(make_profile(PROFILE_EF), store,
                                                                                    DAY)["kafelki"]]
    worker = tools.dashboard(Profile("pracownik", []), store, DAY)
    assert worker["naglowek"] == "Pulpit pracownika" and "wpisz" in worker["kafelki"][0]
    assert any("pensum" in tile.get("pytanie", "").lower() for tile in worker["kafelki"])
    doctoral = tools.dashboard(Profile("doktorant", []), store, DAY)
    assert any("Szkoły Doktorskiej" in tile.get("pytanie", "") for tile in doctoral["kafelki"])
    # Bez kierunku: ekran ogólny z zachętą; bez profilu — nic (zostają przykłady).
    assert tools.dashboard(Profile("student", []), store, DAY)["zacheta"].startswith("Ustaw kierunek")
    assert tools.dashboard(None, store, DAY) == {"rola": None, "naglowek": None, "podsumowanie": None, "kafelki": [],
                                                 "zacheta": None}
    # Każdy kafelek studenta prowadzi do odpowiedzi natychmiastowej (bez modelu).
    ask = helper()
    for tile in student["kafelki"]:
        answer = ask.ask(tile["pytanie"], DAY, profile=make_profile(PROFILE_FDP))
        assert answer.kind == "odpowiedz" and answer.instant, tile["etykieta"]


@needs_data
def test_api_pulpit_i_karta_narzedzia() -> None:
    from fastapi.testclient import TestClient

    from prz_asystent.api.app import create_app
    from prz_asystent.config import Settings

    app = create_app(assistant(), KORPUS, SimpleNamespace(write=lambda response: None), Settings(_env_file=None))
    with TestClient(app) as client:
        assert client.get("/api/pulpit").json()["kafelki"] == []  # bez logowania nie ma profilu
        answer = client.post("/api/pytanie", json={"pytanie": "Na jakim kierunku na PRz jest Docker?",
                                                   "dzien": "2026-11-09"}).json()
        assert answer["natychmiastowa"] and answer["narzedzie"]["rodzaj"] == "tresci"
