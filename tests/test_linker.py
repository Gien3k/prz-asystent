"""Linker encji (`dialog/linker.py`, reports/plan-prawdziwe-ai.md 5.1): literówki, odmiana, numer części, osoby
z zawężaniem, kierunki, sprawy formularzy, zakres szukania i brak bez podstawiania."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT / "src", ROOT / "tests"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from test_scenariuszy_studia import DATA, environment  # noqa: E402

from prz_asystent.dialog.linker import (Brak, Kilka, Linker, Pewne, ZakresSzukania, coverage, prepare,  # noqa: E402
                                        word_similarity)

needs_data = pytest.mark.skipif(not DATA, reason="brak data/studia.sqlite albo data/korpus.sqlite")
IAD = ("Inżynieria i analiza danych", "drugiego stopnia", "2025/2026")
EF = ("Informatyka", "pierwszego stopnia", "2024/2025")


def test_normalizacja_i_numer_czesci() -> None:
    assert prepare("Pracownia problemowa II").numer == 2
    assert prepare("pracownię problemową 2", mention=True).numer == 2
    assert prepare("pracownia problemowa ii", mention=True).numer == 2
    assert prepare("Algorytmy i struktury danych").numer is None  # „i” w środku to spójnik
    assert prepare("Przedmiot wybieralny I - Historia matematyki").numer == 1
    assert coverage(prepare("pracownię problemową 2", True), prepare("Pracownia problemowa I")) == (0.0, 0.0)
    assert coverage(prepare("pracownię problemową 2", True), prepare("Pracownia problemowa II"))[0] == 1.0


def test_podobienstwo_wyrazow() -> None:
    assert word_similarity("statystyke", "statystyka") >= 0.9  # odmiana
    assert word_similarity("inteligecje", "inteligencji") >= 0.55  # literówka
    assert word_similarity("logsityki", "logistyka") >= 0.55  # przestawione litery
    assert word_similarity("komp", "komputerowe") >= 0.8  # skrót
    assert word_similarity("budownoctwie", "budowa") < 0.55  # wspólny początek to nie ten sam wyraz


def _rows(store, name: str, level: str, cycle: str) -> tuple:
    return tuple(row for row in store.rows if row.name == name and row.level == level and row.cycle == cycle
                 and row.form == "stacjonarne")


@needs_data
def test_przedmioty_w_programie_ramy() -> None:
    store = environment().store
    linker = Linker(store)
    scope = ZakresSzukania(programy=_rows(store, *IAD))
    for mention, name in (("pracownię problemową 2", "Pracownia problemowa II"),
                          ("pracownie problemowa I", "Pracownia problemowa I"),
                          ("statystyke wielowymiarowom", "Statystyka wielowymiarowa"),
                          ("analizę statystyczną", "Analizy statystyczne"),
                          ("pythona", "Język Python w analizie danych")):
        found = linker.przedmioty(mention, scope)
        assert isinstance(found, Pewne) and found.nazwy == [name], (mention, found)
    own = ZakresSzukania(programy=_rows(store, *EF))
    assert linker.przedmioty("bazki", own).nazwy == ["Bazy danych"]  # nazwa potoczna ze słownika
    assert linker.przedmioty("sieci komputerowych I", own).nazwy == ["Sieci komputerowe I"]
    parts = linker.przedmioty("sieci komputerowych", own)
    assert isinstance(parts, Kilka) and {"Sieci komputerowe I", "Sieci komputerowe II"} <= set(parts.nazwy)


@needs_data
def test_zakres_wydzialu_i_stopnia() -> None:
    """Tura 5 zgłoszonej rozmowy: „sztuczną inteligęcję na moim wydziale, na studiach inżynierskich”."""
    linker = Linker(environment().store)
    found = linker.przedmioty("sztuczną inteligęcję", ZakresSzukania(wydzial="WMiFS", stopien="pierwszego stopnia"))
    assert isinstance(found, Kilka)
    programmes = {hit.program.name for hit in found.kandydaci}
    assert programmes == {"Inżynieria i analiza danych", "Inżynieria w medycynie"}
    assert "Wprowadzenie do sztucznej inteligencji" in found.nazwy
    assert not any(hit.poza_zakresem for hit in found.kandydaci)


@needs_data
def test_nieznany_przedmiot_to_brak_z_najblizszymi() -> None:
    linker = Linker(environment().store)
    scope = ZakresSzukania(programy=_rows(environment().store, *IAD))
    unknown = linker.przedmioty("kwantową teorię pola", scope)
    assert isinstance(unknown, Brak) and unknown.najblizsze  # częściowe trafienie poza zakresem to tylko podpowiedź
    assert isinstance(linker.przedmioty("alchemię stosowaną", scope), Brak)


@needs_data
def test_osoby() -> None:
    linker = Linker(environment().store)
    for mention in ("Paszkiewicz", "dr Paszkiewicza", "Paszkiewcz", "Passzkiewicz"):
        assert linker.osoby(mention).nazwy == ["dr inż. Andrzej Paszkiewicz"], mention
    assert isinstance(linker.osoby("Strzałka"), Kilka)  # dwie osoby o tym nazwisku
    assert linker.osoby("dr hab. Strzałki").nazwy == ["dr hab. inż. prof. PRz Dominik Strzałka"]
    assert isinstance(linker.osoby("dr Zbigniewski"), Brak)
    titled = linker.osoby("dr Kowalski")  # w kartach tylko „mgr inż. Kamil Kowalski”: najbliższa, nie podstawiona
    assert isinstance(titled, Brak) and titled.nazwy == ["mgr inż. Kamil Kowalski"]


@needs_data
def test_kierunki_wydzialy_sprawy() -> None:
    linker = Linker(environment().store)
    for mention, name in (("mechaniki i budowy maszyn", "Mechanika i budowa maszyn"), ("MiBM", "Mechanika i budowa maszyn"),
                          ("budownoctwie", "Budownictwo"), ("logsityki", "Logistyka"),
                          ("architekturze", "Architektura")):
        assert linker.kierunki(mention).nazwy == [name], mention
    assert linker.wydzialy("mój", own="WMiFS").nazwy == ["WMiFS"]
    assert linker.wydzialy("mechaniczno-technologiczny").trafienia[0].klucz == "WMT"
    for mention, key in (("IOS", "ios"), ("dziekankę", "urlop"), ("rozłożenie opłłaty na raty", "raty"),
                         ("zmiany tematu pracy", "zmiana_tematu"), ("powtórkę", "powtarzanie")):
        found = linker.sprawy(mention)
        assert isinstance(found, Pewne) and found.trafienia[0].klucz == key, mention


def test_ilosci_we_wzmiance_i_semestr_z_wiadomosci() -> None:
    from prz_asystent.dialog.linker import ilosci, semestr_wiadomosci, zakotwiczona

    assert ilosci("30 godzin wykładów z matematyki") == (30, False, "matematyki")
    assert ilosci("45 h ćwiczeń z fizyki") == (45, False, "fizyki")
    assert ilosci("przedmiot za 10 ECTS") == (None, True, "")
    assert ilosci("bazy danych") == (None, False, "bazy danych")
    assert ilosci("ćwiczenia z fizyki", zajecia=True)[2] == "fizyki"
    assert semestr_wiadomosci("co mam na 2 semestrze?") == 2 and semestr_wiadomosci("a na trzecim semestrze?") == 3
    assert semestr_wiadomosci("jakie zajęcia mam w tym semestrze?") is None
    assert zakotwiczona("Pracownia problemowa II", "kto prowadzi pracownie problemowa 2?")  # numer części pomijany
    assert not zakotwiczona("Lingwistyka stosowana", "Ile ECTS ma fizyka 1 na LiK?")


def test_podobienstwo_rdzenia_slowotworczego() -> None:
    assert word_similarity("matematyke", "matematyczna") == 0.90  # rzeczownik i przymiotnik od tego samego rdzenia
    assert word_similarity("statystyke", "statystyczne") == 0.90
    assert word_similarity("chemie", "chemiczna") < 0.9 and word_similarity("budownoctwie", "budowa") < 0.55


@needs_data
def test_kotwica_wzmianki_w_wiadomosci() -> None:
    """Model rozwija skróty po swojemu — wzmianka wraca do brzmienia z wiadomości (skrót ze słownika)."""
    linker = Linker(environment().store)
    assert linker.kotwica("kierunek", "Lingwistyka stosowana", "Ile ECTS ma fizyka 1 na LiK?") == \
        "Lotnictwo i kosmonautyka"
    assert linker.kotwica("kierunek", "Elektrotechnika i informatyka", "Ile semestrów ma EiT?") == \
        "Elektronika i telekomunikacja"
    assert linker.kotwica("przedmiot", "Geometrię i kreślenie", "Kto uczy GK na infie I stopnia?") == "GK"
    assert linker.kotwica("przedmiot", "term dynamiki", "Ile zapłacę za powtarzanie termodynamiki na ZIP?") == \
        "termodynamiki"
    assert linker.kotwica("przedmiot", "analiza 1", "Ile ECTS ma analiza 1 na matematyce?") == "analiza 1"
    slots = linker.sloty_wiadomosci("co mam na 2 semestrze informatyki I stopnia, rocznik 2024/2025?")
    assert slots == {"stopien": "I", "semestr": 2, "kierunek": "Informatyka", "rocznik": "2024/2025"}
    assert linker.sloty_wiadomosci("A jakie zajęcia ma kolega z ZIP na WMT?")["wydzial"] == "WMT"
    assert linker.sloty_wiadomosci("kto prowadzi analizę danych?") == {}
    assert linker.inne_kierunki("innych") and not linker.inne_kierunki("informatyce")
    rows = _rows(environment().store, *EF)
    assert linker.przedmiot_ze_slownika("Jak zaliczyć numerki na infie?", ZakresSzukania(programy=rows)) == \
        "Metody numeryczne"


@needs_data
def test_czesci_przedmiotu_i_numer_we_wzmiance() -> None:
    store = environment().store
    linker = Linker(store)
    lik = tuple(row for row in store.rows if row.name == "Lotnictwo i kosmonautyka" and row.level == "pierwszego stopnia"
                and row.cycle == "2025/2026" and row.form == "stacjonarne")
    parts = linker.przedmioty("mechanikę lotu", ZakresSzukania(programy=lik))
    assert isinstance(parts, Kilka) and parts.nazwy == ["Mechanika lotu 1", "Mechanika lotu 2"]
    maths = tuple(row for row in store.rows if row.name == "Matematyka" and row.level == "pierwszego stopnia")
    found = linker.przedmioty("analiza 1", ZakresSzukania(programy=maths))
    assert "Zajęcia wybieralne 9: Analiza macierzowa" not in found.nazwy  # numer bez pary to wyraz bez pary
