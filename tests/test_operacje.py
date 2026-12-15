"""Operacje rozmowy (`dialog/operacje.py`, reports/plan-prawdziwe-ai.md 6.1): rejestr zamiast gałęzi, karty
z argumentami typowanymi, brak z najbliższymi trafieniami, edycje przedmiotu (5.3) i tura 5 zgłoszonej rozmowy
(sztuczna inteligencja na I stopniu WMiFS — kilka kierunków naraz)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT / "src", ROOT / "tests"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from test_scenariuszy_studia import DATA, assistant, environment  # noqa: E402

from prz_asystent.dialog.linker import Linker, ZakresSzukania  # noqa: E402
from prz_asystent.dialog.operacje import DAWNE, REJESTR, Zasoby, operacja  # noqa: E402
from prz_asystent.dialog.plan import ZadanieU  # noqa: E402
from prz_asystent.dialog.ugruntowanie import profile_studies  # noqa: E402
from prz_asystent.dialog.state import ConversationState, Frame, Subject, frame_of  # noqa: E402
from prz_asystent.evaluation.audyt import DAY, PROFILE_EF, PROFILE_FDP, make_profile  # noqa: E402

needs_data = pytest.mark.skipif(not DATA, reason="brak data/studia.sqlite albo data/korpus.sqlite")
IAD = {**PROFILE_FDP, "semestr": 2}


def test_rejestr_ma_czternascie_operacji() -> None:
    assert set(REJESTR) == {"plan", "egzaminy", "program", "przedmiot", "kto_prowadzi", "zajecia_osoby", "konsultacje",
                            "formularz", "oplata", "kalkulator", "zagadnienia", "gdzie_temat", "specjalnosci",
                            "przepisy"}
    assert all(operacja(old) is REJESTR[new] for old, new in DAWNE.items())


def _setup(spec=IAD):
    helper = assistant()
    profile = make_profile(spec) if spec else None
    mine = profile_studies(profile, helper.programs) if profile else None
    frame = frame_of(mine, "profil") if mine is not None else Frame()
    zasoby = Zasoby(helper, DAY, profile, mine, stan=ConversationState(subject=Subject("self"), frame=frame),
                    wiadomosc="test")
    return helper, zasoby, frame, Linker(helper.programs)


def _scope(frame, store):
    from prz_asystent.programs.match import programs_for

    return ZakresSzukania(programy=tuple(programs_for(frame.to_studies(), store)))


@needs_data
def test_plan_wlasnych_studiow_i_brak_czasu() -> None:
    helper, zs, frame, _ = _setup()
    made = REJESTR["plan"].wykonaj(ZadanieU("plan", frame, Subject("self")), zs)
    assert made.status == "ok" and made.karty.program.semester == 2
    assert any(fact.kluczowy and fact.wartosc == "Inżynieria i analiza danych" for fact in made.fakty)
    early = REJESTR["plan"].wykonaj(ZadanieU("plan", frame, Subject("self"), brak_czasu="rok temu nie było Cię"), zs)
    assert early.status == "brak" and early.karty.puste
    exams = REJESTR["egzaminy"].wykonaj(ZadanieU("egzaminy", frame, Subject("self")), zs)
    assert any(fact.kluczowy and fact.etykieta == "egzamin" for fact in exams.fakty)


@needs_data
def test_plan_innej_osoby_bez_wariantu_to_dopytanie() -> None:
    helper, zs, _, _ = _setup()
    frame = Frame().with_slots("pytanie", programme="Mechanika i budowa maszyn")
    made = REJESTR["plan"].wykonaj(ZadanieU("plan", frame.with_slots("domyslny", semester=1),
                                            Subject("other_person", "współlokator", "m")), zs)
    assert made.status == "dopytanie" and made.dopytanie.choices


@needs_data
def test_kto_prowadzi_i_poprzednia_edycja() -> None:
    helper, zs, frame, linker = _setup()
    found = linker.przedmioty("pracownię problemową 2", _scope(frame, helper.programs))
    made = REJESTR["kto_prowadzi"].wykonaj(ZadanieU("kto_prowadzi", frame, Subject("self"), przedmioty=found), zs)
    assert made.status == "ok"
    assert made.karty.subjects.cards[0].card.coordinator == "dr inż. Andrzej Paszkiewicz"
    # Tura 4: „a w tamtym roku” — rocznik 2025/2026 jest pierwszy, dostępny 2026/2027 (przycisk), bez drogi prawnej.
    earlier = REJESTR["kto_prowadzi"].wykonaj(ZadanieU("kto_prowadzi", frame, Subject("self"), przedmioty=found,
                                                       rok=-1), zs)
    assert earlier.status == "brak" and earlier.odpowiedz is None
    assert "2025/2026" in earlier.brak.powod and earlier.brak.dostepne == ["2026/2027"]
    assert earlier.przyciski and earlier.przyciski[0].action["klucz"].endswith("|2026/2027")


@needs_data
def test_tura_5_sztuczna_inteligencja_na_i_stopniu_wmifs() -> None:
    helper, zs, frame, linker = _setup()
    found = linker.przedmioty("sztuczną inteligęcję", ZakresSzukania(wydzial="WMiFS", stopien="pierwszego stopnia"))
    made = REJESTR["kto_prowadzi"].wykonaj(ZadanieU("kto_prowadzi", frame, Subject("self"), przedmioty=found), zs)
    assert made.status == "ok"
    programmes = {item.program.name for item in made.karty.subjects.cards}
    assert programmes == {"Inżynieria i analiza danych", "Inżynieria w medycynie"}
    people = " ".join(fact.wartosc for fact in made.fakty if fact.rodzaj == "osoba")
    assert "Kowalik" in people and "Paszkiewicz" not in people


@needs_data
def test_kilka_przedmiotow_jednego_programu_i_brak() -> None:
    helper, zs, _, linker = _setup(PROFILE_EF)
    frame = zs.stan.frame
    parts = linker.przedmioty("sieci komputerowych", _scope(frame, helper.programs))
    which = REJESTR["kto_prowadzi"].wykonaj(ZadanieU("kto_prowadzi", frame, Subject("self"), przedmioty=parts), zs)
    assert which.status == "dopytanie" and len(which.dopytanie.choices) >= 3
    unknown = linker.przedmioty("kwantową teorię pola", _scope(frame, helper.programs))
    missing = REJESTR["kto_prowadzi"].wykonaj(ZadanieU("kto_prowadzi", frame, Subject("self"), przedmioty=unknown,
                                                       wzmianka="kwantową teorię pola"), zs)
    assert missing.status == "brak" and missing.karty.puste and missing.brak.najblizsze


@needs_data
def test_osoby_formularze_zagadnienia_kalkulator() -> None:
    helper, zs, frame, linker = _setup()
    person = REJESTR["zajecia_osoby"].wykonaj(ZadanieU("zajecia_osoby", frame, Subject("self"),
                                                       osoby=linker.osoby("Paszkiewicz")), zs)
    assert person.status == "ok" and person.karty.teachers.people[0].full == "dr inż. Andrzej Paszkiewicz"
    two = REJESTR["konsultacje"].wykonaj(ZadanieU("konsultacje", frame, Subject("self"),
                                                  osoby=linker.osoby("Strzałka")), zs)
    assert two.status == "dopytanie"
    forms = REJESTR["formularz"].wykonaj(ZadanieU("formularz", frame, Subject("self"), sprawy=linker.sprawy("IOS")), zs)
    assert forms.status == "ok" and forms.karty.forms.forms and "ios" in forms.karty.forms.matters
    topics = REJESTR["zagadnienia"].wykonaj(ZadanieU("zagadnienia", frame, Subject("self")), zs)
    assert topics.status == "ok" and topics.karty.topics.topics
    scope = _scope(frame, helper.programs)
    calc = REJESTR["kalkulator"].wykonaj(ZadanieU("kalkulator", frame, Subject("self"),
                                                  przedmioty=linker.przedmioty("drzewa decyzyjne", scope)), zs)
    assert calc.status == "ok" and calc.karty.tool["rodzaj"] == "kalkulator"
    assert [item["nazwa"] for item in calc.karty.tool["przedmioty"] if item.get("wybrany")] == ["Drzewa decyzyjne"]


@needs_data
def test_przepisy_i_opis_karty_droga_prawna() -> None:
    """„przepisy” i opis sekcji karty („jak zaliczyć…”) idą dotychczasową drogą prawną z modelem (atrapa)."""
    helper, zs, frame, linker = _setup()
    legal = REJESTR["przepisy"].wykonaj(ZadanieU("przepisy", frame, Subject("self"),
                                                 pytanie="Czy mogę wziąć urlop dziekański?"), zs)
    assert legal.odpowiedz is not None and legal.tekst_modelu and legal.karty.puste
    assert any(step.stage == "wyszukiwanie" for step in legal.odpowiedz.steps)
    found = linker.przedmioty("drzewa decyzyjne", _scope(frame, helper.programs))
    rules = REJESTR["przedmiot"].wykonaj(ZadanieU("przedmiot", frame, Subject("self"), przedmioty=found,
                                                  aspekt="zaliczenie", pierwsza_tura=True), zs)
    assert rules.status == "ok" and rules.odpowiedz is not None and rules.karty.subjects.cards
    assert rules.tekst == "Odpowiedź na podstawie danych z karty poniżej."  # tekst modelu (atrapa) po kontrolach
    ects = REJESTR["przedmiot"].wykonaj(ZadanieU("przedmiot", frame, Subject("self"), przedmioty=found,
                                                 aspekt="ects"), zs)
    assert ects.odpowiedz is None and not ects.tekst_modelu  # ECTS i godziny — z danych karty, bez modelu


@needs_data
def test_oplata_z_cytatami_bez_modelu() -> None:
    helper, zs, _, linker = _setup(PROFILE_EF)
    frame = zs.stan.frame
    found = linker.przedmioty("bazy danych", _scope(frame, helper.programs))
    made = REJESTR["oplata"].wykonaj(ZadanieU("oplata", frame, Subject("self"), przedmioty=found), zs)
    assert made.status == "ok" and made.zrodla and "zł" in made.tekst
    without = REJESTR["oplata"].wykonaj(ZadanieU("oplata", Frame(), Subject("self")), zs)
    assert without.status == "dopytanie"


@needs_data
def test_kalkulator_z_przedmiotem_liczy_oplate_i_laczy_zadania() -> None:
    from prz_asystent.dialog.plan import polacz

    helper, zs, frame, linker = _setup()
    scope = _scope(frame, helper.programs)
    one = ZadanieU("kalkulator", frame, Subject("self"), przedmioty=linker.przedmioty("analizy statystyczne", scope))
    two = ZadanieU("kalkulator", frame, Subject("self"), przedmioty=linker.przedmioty("drzewa decyzyjne", scope))
    both = polacz(one, two)  # „co jeśli nie zdam analiz statystycznych i drzew decyzyjnych?” — jedno wyliczenie
    made = REJESTR["kalkulator"].wykonaj(both, zs)
    picked = {item["nazwa"] for item in made.karty.tool["przedmioty"] if item.get("wybrany")}
    assert picked == {"Analizy statystyczne", "Drzewa decyzyjne"}
    assert made.karty.fee is not None and made.karty.fee.expected and "Opłata za powtarzanie" in made.tekst
    assert polacz(one, ZadanieU("oplata", frame, Subject("self"))) is None


@needs_data
def test_oplata_bez_kwoty_to_odpowiedz_a_bez_rocznika_dopytanie() -> None:
    helper, zs, _, linker = _setup(None)
    part_time = Frame().with_slots("pytanie", programme="Informatyka", level="pierwszego stopnia",
                                   form="niestacjonarne", cycle="2024/2025")
    found = linker.przedmioty("bazy danych", _scope(part_time, helper.programs))
    made = REJESTR["oplata"].wykonaj(ZadanieU("oplata", part_time, Subject("programme"), przedmioty=found), zs)
    assert made.status == "ok" and "kwotę ustala dziekan" in made.tekst and not made.karty.fee.expected
    hours = REJESTR["oplata"].wykonaj(ZadanieU("oplata", part_time.with_slots("pytanie", form="stacjonarne"),
                                               Subject("programme"), godziny=30), zs)
    assert hours.status == "ok" and hours.karty.fee.expected == ["690"]  # 30 godz. × 23 zł (WEiI, 2024/2025)
    unknown = REJESTR["oplata"].wykonaj(ZadanieU("oplata", Frame(), Subject("self")), zs)
    assert unknown.status == "dopytanie" and "rok rozpoczęcia studiów" in unknown.dopytanie.text


@needs_data
def test_dwuznaczna_kontynuacja_po_prowadzacym() -> None:
    """„a u mojego współlokatora na mechanice?” po zajęciach prowadzącego: dwie interpretacje jako przyciski;
    z semestrem („jakie zajęcia ma … na 2 semestrze”) prośba o plan jest wyraźna."""
    from prz_asystent.dialog import dwuznacznosc
    from prz_asystent.dialog.rozumienie import Zadanie
    from prz_asystent.dialog.state import Act
    from prz_asystent.dialog.ugruntowanie import Kontekst

    helper, zs, frame, linker = _setup()
    state = ConversationState(turn=1, subject=Subject("self"), frame=frame,
                              last_act=Act("zajecia_osoby", people=("dr inż. Marcin Kowalik",)))
    kx = Kontekst(helper.programs, linker, DAY, wiadomosc="a u mojego współlokatora na mechanice?")
    task = Zadanie(co="plan", czyje="inna_osoba", kto="współlokatora", kierunek="mechanice")
    z, made = dwuznacznosc.zapytaj(state, [task], kx)
    labels = [choice.label for choice in made.dopytanie.choices]
    assert made.status == "dopytanie" and len(labels) == 2
    assert "Kowalik" in labels[0] and labels[1].startswith("Plan zajęć")
    assert made.dopytanie.choices[0].action["gdzie"] == "Mechanika i budowa maszyn"
    assert dwuznacznosc.zapytaj(state, [task.model_copy(update={"semestr": 2})], kx) is None
