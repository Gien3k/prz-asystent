"""Strona „Stan danych”: spis KRK (parsery stron plany.pl) i stan projektu liczony z plików, bez sieci."""

import json
import sqlite3
from datetime import date

from fastapi.testclient import TestClient

from prz_asystent.studia import krk
from prz_asystent.status.app import create_app
from prz_asystent.status.inventory import collect

FACULTY_PAGE = """<body><h3>Kierunki</h3><ul>
<li><a href="plany.pl?lng=PL&W=E&TK=html&K=F&P=&C=&erasmus=&KW=&D=">Informatyka</a></li>
<li><a href="plany.pl?lng=PL&TK=html&W=E&P=&C=&KW=&erasmus=">powrót</a></li></ul></body>"""
PROGRAMME_PAGE = """<body>Bloki tematyczne (specjalności) na kierunku Informatyka
<h4>stacjonarne</h4><h5>pierwszego stopnia</h5>
<a href="plany.pl?lng=PL&W=E&K=F&KW=&TK=html&S=70&P=&C=&erasmus=&O=">AA - Inżynieria systemów informatycznych</a>
(<a href="plany.pl?lng=PL&W=E&K=F&S=70&P=&KW=&TK=html&EFK=T&C=&erasmus=&O=">Efekty uczenia się</a>)
<h5>drugiego stopnia</h5>
<a href="plany.pl?lng=PL&W=E&K=F&KW=&TK=html&S=77&P=&C=&erasmus=&O=">I - Inżynieria inteligentnych systemów</a>
<h4>niestacjonarne</h4><h5>pierwszego stopnia</h5>
<a href="plany.pl?lng=PL&W=E&K=F&KW=&TK=html&S=99&P=&C=&erasmus=&O=">AA - Inżynieria systemów informatycznych</a>
</body>"""
PLAN_PAGE = """<body>Profil studiów: <b>ogólnoakademicki</b>
<a href="http://krk.prz.edu.pl/karta.pl?mk=354&format=v1_html&C=2026">Analiza</a>
<a href="http://krk.prz.edu.pl/karta.pl?mk=11&format=html&C=2026">Budownictwo ogólne</a>
<a href="http://krk.prz.edu.pl/karta.pl?mk=354&format=v1_html&C=2026">Analiza (sem. 2)</a></body>"""


def test_krk_spis_parsers():
    assert krk.programmes(FACULTY_PAGE) == [("lng=PL&W=E&TK=html&K=F&P=&C=&erasmus=&KW=&D=", "F", "Informatyka")]
    found = [(block.S, block.forma, block.stopien) for _, block in krk.blocks(PROGRAMME_PAGE)]
    assert found == [("70", "stacjonarne", "pierwszego stopnia"), ("77", "stacjonarne", "drugiego stopnia"),
                     ("99", "niestacjonarne", "pierwszego stopnia")]
    block = krk.plan(PLAN_PAGE, krk.Block("70", "AA", "stacjonarne", "pierwszego stopnia"))
    assert block.karty == ["11", "354"] and block.wiersze == 3 and block.profil == "ogólnoakademicki"
    # Cykl w zapytaniu: zastąpiony (także pusty), a bez parametru — dopisany.
    assert krk.with_cycle("W=E&C=&K=F", "2024") == "W=E&C=2024&K=F"
    assert krk.with_cycle("C=2026&W=E", "2023") == "C=2023&W=E" and krk.with_cycle("W=E", "2025") == "W=E&C=2025"


PLAN_YAML = """
cykle_aktywne:
  pierwszego stopnia: ["2025", "2026"]
  drugiego stopnia: ["2026"]
krk_aliasy: {H: F}
akty:
  - {nazwa: Karta obiegowa, dzielo: karta-obiegowa, zrodlo: https://example.org}
  - {nazwa: Statut (już jest), dzielo: statut}
  - {nazwa: Zarządzenie spoza BIP, dzielo: przechowywanie-prac, pominiete: true}
uchwaly_programowe:
  - {cykl: "2026", posiedzenia: 30.06.2026}
  - {cykl: "2025", posiedzenia: 2025}
kategorie:
  praktyki: {nazwa: Praktyki, do_bazy: korpus}
  rozklady: {nazwa: Rozkłady, do_bazy: link, tylko_link: true}
wydzialy:
  - {skrot: WEiI, krk: E, nazwa: Wydział Elektrotechniki i Informatyki, strona: https://weii.example,
     sekcje: {praktyki: https://weii.example/praktyki, rozklady: https://weii.example/rozklady}}
integracje:
  - {nazwa: Profil USOS, status: zrobione}
  - {nazwa: Mapowanie, status: brak}
  - {nazwa: Studia podyplomowe, status: pominiete}
"""
SOURCES_YAML = """
works:
  statut: {title: Statut, short: Statut PRz}
  praktyki-weii: {title: Praktyki WEiI, wydzial: WEiI, kategoria: praktyki}
"""


def spis(year, blocks):
    return {"cykl": year, "pobrano": "2026-11-08", "wydzialy": [
        {"wydzial": "Elektrotechniki i Informatyki (E)", "W": "E", "kierunek": "Informatyka", "K": "F",
         "bloki": blocks},
        # Alias wydziału (te same bloki pod innym kodem) nie podwaja liczb.
        {"wydzial": "alias", "W": "H", "kierunek": "Informatyka", "K": "F", "bloki": blocks}]}


def block(S, level, form, cards):
    return {"S": S, "blok": S, "forma": form, "stopien": level, "karty": cards, "wiersze": len(cards), "profil": None}


def project(tmp_path, studia=False):
    (tmp_path / "corpus").mkdir()
    (tmp_path / "corpus" / "plan-dokumentow.yaml").write_text(PLAN_YAML, encoding="utf-8")
    (tmp_path / "corpus" / "sources.yaml").write_text(SOURCES_YAML, encoding="utf-8")
    (tmp_path / "data" / "raw" / "krk").mkdir(parents=True)
    for year, blocks in {"2026": [block("70", "pierwszego stopnia", "stacjonarne", ["1", "2"]),
                                  block("77", "drugiego stopnia", "stacjonarne", ["3"])],
                         "2025": [block("70", "pierwszego stopnia", "stacjonarne", ["1", "4"]),
                                  block("77", "drugiego stopnia", "stacjonarne", ["3"])]}.items():
        (tmp_path / "data" / "raw" / "krk" / f"spis-{year}.json").write_text(json.dumps(spis(year, blocks)),
                                                                            encoding="utf-8")
    with sqlite3.connect(tmp_path / "data" / "korpus.sqlite") as connection:
        connection.execute("create table documents (work text, act_date text)")
        connection.execute("create table provisions (work text, valid_from text, valid_to text)")
        connection.executemany("insert into documents values (?, ?)", [("statut", "2024-01-01"),
                                                                        ("praktyki-weii", "2025-02-01")])
        connection.executemany("insert into provisions values (?, ?, ?)",
                               [("statut", "2024-01-01", None), ("statut", "2020-01-01", "2024-01-01")])
    with sqlite3.connect(tmp_path / "data" / "studia.sqlite") as connection:
        # Program z danymi z uchwały Senatu (część 1) w magazynie studiów.
        connection.execute("create table programy (kierunek text, stopien text, forma text, cykl text, zrodlo text)")
        connection.execute("insert into programy values ('EF', 'pierwszego stopnia', 'stacjonarne', '2026/2027', "
                           "'KRK i uchwała Senatu (BIP)')")
        if studia:
            connection.execute("create table bloki (blok text, cykl text)")
            connection.execute("create table karty (mk text, cykl text)")
            # Blok 77 jest w KRK pusty (bez przedmiotów), ale jego plan jest pobrany.
            connection.executemany("insert into bloki values (?, '2026/2027')", [("70",), ("77",)])
            connection.executemany("insert into karty values (?, '2026/2027')", [("1",), ("2",)])
    return tmp_path


def test_state_of_the_project(tmp_path):
    state = collect(project(tmp_path), date(2026, 11, 8))
    summary = {row["klucz"]: (row["mamy"], row["potrzeba"]) for row in state["podsumowanie"]}
    # Akty: statut jest (1 dzieło ogólnouczelniane); brakuje karty obiegowej. Praktyki WEiI to dokument wydziałowy.
    assert summary["akty"] == (1, 2)
    assert [(act["dzielo"], act["status"]) for act in state["akty"]["brakuje"]] == [
        ("karta-obiegowa", "brak"), ("statut", "jest"), ("przechowywanie-prac", "pominiete")]  # pominięte nie liczą się
    assert state["akty"]["mamy"][0]["obowiazujace"] == 1
    # KRK: II stopień tylko w cyklu 2026 (bloki: 2026 — 70 i 77, 2025 — 70); karty (przedmiot, cykl): 3 + 2.
    assert summary["plany"] == (0, 3) and summary["karty"] == (0, 5)
    programme = state["krk"]["kierunki"][0]
    assert programme["kod"] == "EF" and programme["wydzial"] == "WEiI" and set(programme["cykle"]) == {"2025", "2026"}
    assert programme["cykle"]["2026"]["bip"] == 2 and programme["cykle"]["2026"]["bip_pobrane"] == 1
    assert summary["programy"] == (1, 3)
    assert [cycle["status"] for cycle in state["programy"]["cykle"]] == ["czesciowo", "brak"]
    # Wydział: praktyki są (dzieło z wydziałem i kategorią ma dokument), rozkłady to tylko link.
    cells = state["wydzialy"]["wiersze"][0]["sekcje"]
    assert cells["praktyki"]["status"] == "jest" and cells["rozklady"]["status"] == "link"
    assert summary["wydzialy"] == (1, 1) and summary["integracje"] == (1, 2)
    assert [item["status"] for item in state["integracje"]] == ["jest", "brak", "pominiete"]


def test_state_counts_downloaded_plans_and_cards(tmp_path):
    state = collect(project(tmp_path, studia=True), date(2026, 11, 8))
    summary = {row["klucz"]: (row["mamy"], row["potrzeba"]) for row in state["podsumowanie"]}
    assert summary["plany"] == (2, 3) and summary["karty"] == (2, 5) and state["krk"]["magazyn"]


def test_state_counts_forms_topics_and_skipped_sections(tmp_path):
    root = project(tmp_path)
    plan = (root / "corpus" / "plan-dokumentow.yaml").read_text(encoding="utf-8")
    plan = plan.replace("  - {nazwa: Statut (już jest), dzielo: statut}",
                        "  - {nazwa: Statut (już jest), dzielo: statut}\n  - {nazwa: Wykaz formularzy, wykaz: formularze}")
    plan = plan.replace("rozklady: https://weii.example/rozklady}",
                        "rozklady: https://weii.example/rozklady, formularze: https://weii.example/f,\n"
                        "              egzamin_dyplomowy: https://weii.example/e,\n"
                        "              wybory: {url: https://weii.example/w, pominiete: strona bez treści}}")
    plan = plan.replace("  rozklady: {nazwa: Rozkłady, do_bazy: link, tylko_link: true}",
                        "  rozklady: {nazwa: Rozkłady, do_bazy: link, tylko_link: true}\n"
                        "  formularze: {nazwa: Formularze, do_bazy: wykaz}\n"
                        "  egzamin_dyplomowy: {nazwa: Egzamin, do_bazy: zagadnienia}\n"
                        "  wybory: {nazwa: Wybory, do_bazy: informacja jednostki}")
    (root / "corpus" / "plan-dokumentow.yaml").write_text(plan, encoding="utf-8")
    with sqlite3.connect(root / "data" / "studia.sqlite") as connection:
        connection.execute("create table formularze (wydzial text, tytul text, uczelniany integer)")
        connection.executemany("insert into formularze values (?, ?, ?)", [("WEiI", "Wniosek o urlop", 1),
                                                                          ("WEiI", "Skierowanie", 0)])
        connection.execute("create table zagadnienia (kierunek text, wydzial text, tresc text)")
        connection.execute("insert into zagadnienia values ('EF', 'WEiI', 'Normalizacja relacji')")
    state = collect(root, date(2026, 11, 8))
    summary = {row["klucz"]: (row["mamy"], row["potrzeba"]) for row in state["podsumowanie"]}
    # Wykaz formularzy (magazyn studiów) liczy się do aktów: statut i wykaz są, karty obiegowej brak.
    assert summary["akty"] == (2, 3)
    cells = state["wydzialy"]["wiersze"][0]["sekcje"]
    assert (cells["formularze"]["status"], cells["formularze"]["dokumenty"]) == ("jest", 2)
    assert cells["egzamin_dyplomowy"]["status"] == "jest" and cells["wybory"]["status"] == "pominiete"
    assert cells["wybory"]["uwagi"] == "strona bez treści" and summary["wydzialy"] == (3, 3)
    assert state["krk"]["kierunki"][0]["zagadnienia"]


def test_variants_without_resolution_covered_by_krk(tmp_path):
    from prz_asystent.status.inventory import programme_name

    root = project(tmp_path, studia=True)
    plan = (root / "corpus" / "plan-dokumentow.yaml").read_text(encoding="utf-8")
    plan = plan.replace('  - {cykl: "2026", posiedzenia: 30.06.2026}',
                        '  - {cykl: "2026", posiedzenia: 30.06.2026, pokryte_z_krk: true}')
    (root / "corpus" / "plan-dokumentow.yaml").write_text(plan, encoding="utf-8")
    # 2026/2027: II stopień bez danych z uchwały; plany obu bloków są, a karty 1 i 2 — bez karty 3 (niepełne KRK).
    assert collect(root, date(2026, 11, 8))["programy"]["cykle"][0]["potrzebne"] == 2
    with sqlite3.connect(root / "data" / "studia.sqlite") as connection:
        connection.execute("insert into karty values ('3', '2026/2027')")
    state = collect(root, date(2026, 11, 8))
    cycle = state["programy"]["cykle"][0]
    assert (cycle["pokryte"], cycle["potrzebne"], cycle["pominiete_krk"], cycle["status"]) == (1, 1, 1, "jest")
    assert state["programy"]["pokryte_z_krk"] == ["WEiI EF Informatyka (2026/2027): 1 z 2 wariantów"]
    assert programme_name("zarządzanie i inżynieria produkcji") == "Zarządzanie i inżynieria produkcji"


def test_status_app_serves_page_and_state(tmp_path):
    with TestClient(create_app(project(tmp_path))) as client:
        page = client.get("/")
        assert page.status_code == 200 and "Stan danych" in page.text
        state = client.get("/api/stan").json()
        assert {"podsumowanie", "akty", "programy", "krk", "wydzialy", "integracje"} <= set(state)
        assert client.get("/static/stan.js").status_code == 200
        assert client.get("/static/fonts/fonts.css").status_code == 200


def test_state_without_any_data(tmp_path):
    state = collect(tmp_path, date(2026, 11, 8))
    assert state["krk"]["kierunki"] == [] and all(row["mamy"] == 0 for row in state["podsumowanie"])
