"""Szybki pas: pamięć szkieletów (`dialog/pamiec.py`, reports/plan-prawdziwe-ai.md 6.2) — szkielet z wzmiankami
połączonymi dokładnie, trafienie tylko przy równości całego szkieletu i rodzaju kontekstu, wypełnienie szablonu
wzmiankami z wiadomości, tura bez modelu poniżej 0,3 s (bramka 9.4) i powitanie z danymi konta."""

from __future__ import annotations

import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT / "src", ROOT / "tests"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from test_scenariuszy_studia import DATA, assistant, environment  # noqa: E402

from prz_asystent.dialog import pamiec  # noqa: E402
from prz_asystent.dialog.linker import Linker, skeleton  # noqa: E402
from prz_asystent.evaluation import rozumienie as zbior  # noqa: E402
from prz_asystent.evaluation.audyt import PROFILE_FDP, make_profile  # noqa: E402

needs_data = pytest.mark.skipif(not DATA, reason="brak data/studia.sqlite albo data/korpus.sqlite")


class NoModel:
    def structured(self, messages, schema, **kwargs):
        raise AssertionError(f"wywołanie modelu ({schema.__name__}) przy trafieniu pamięci szkieletów")


def test_szkielet_wiadomosci() -> None:
    names = {"przedmiot": ["Pracownia problemowa II", "Statystyka wielowymiarowa"], "kierunek": ["Informatyka"]}
    assert skeleton("a na 3?", names, set()) == ("a na {n}", {"n": [3]})
    assert skeleton("A kto prowadzi Pracownię problemową II?", names, set())[0] == "a kto prowadzi {przedmiot}"
    # Wzmianka połączona niedokładnie (literówka, inny numer części) zostaje tekstem: szkielet się nie zgadza.
    assert skeleton("kto prowadzi pracownie problemowa I", names, set())[0] == "kto prowadzi pracownie problemowa i"
    assert skeleton("kto prowadzi statystyke wielowymiarowa", names, set())[0] == "kto prowadzi {przedmiot}"  # odmiana
    assert skeleton("kto prowadzi sattystyke wielowymiarowa", names, set())[0].endswith("wielowymiarowa")
    assert skeleton("a rocznik 2024/2025?", names, set()) == ("a rocznik {rocznik}", {"rocznik": ["2024/2025"]})
    assert skeleton("kiedy konsultacje ma dr Paszkiewicz", {}, {"Paszkiewicz"})[0] == "kiedy konsultacje ma {osoba}"


def test_trafienie_wymaga_szkieletu_i_kontekstu() -> None:
    from prz_asystent.dialog.state import Act, ConversationState, Entity, Subject

    entry = pamiec.Szkielet("self|plan|lista|-", "a na {n}", {"akt": "prosba", "zadania": [{"co": "plan",
                                                                                           "semestr": "{n0}"}]})
    memory = pamiec.Pamiec([entry, pamiec.Szkielet(pamiec.ANY, "dzieki", {"akt": "podziekowanie", "zadania": []})])
    state = ConversationState(turn=1, subject=Subject("self"), last_act=Act("plan"),
                              lists={"przedmiot": (Entity("przedmiot", "x|2025/2026", 1, (), "X"),)})

    class Store:
        rows, names = [], []

        def people(self):
            return []

    linker = Linker(Store())
    found = memory.znajdz("a na 3?", state, linker)
    assert found is not None and found.zadania[0].semestr == 3 and found.rozumiem == "a na 3?"
    assert memory.znajdz("a na trzecim?", state, linker) is None  # inny szkielet — model
    other = ConversationState(turn=1, subject=Subject("self"), last_act=Act("kto_prowadzi"))
    assert memory.znajdz("a na 3?", other, linker) is None  # inny rodzaj kontekstu — model
    assert memory.znajdz("dzięki!", other, linker).akt == "podziekowanie"  # akty bez kontekstu


def test_plik_pamieci_jest_spojny() -> None:
    memory = pamiec.load()
    assert len(memory) >= 100
    for entry in memory.index.values():
        assert entry.zrodlo, entry.szkielet
        assert entry.klasa == pamiec.ANY or entry.klasa.count("|") == 3


@needs_data
def test_tura_z_pamieci_bez_modelu_ponizej_0_3_s() -> None:
    """Rozmowa zgłoszona, tura 1 („cześć”): powitanie z kierunkiem z konta, 0 wywołań modelu (9.3); kontynuacje
    planu z pamięci — poniżej 0,3 s na serwerze (9.4)."""
    helper = assistant()
    helper.llm = NoModel()
    profile = make_profile({**PROFILE_FDP, "semestr": 2})
    greeting = helper.ask("cześć", zbior.DAY, profile=profile)
    assert greeting.llm_calls == 0 and greeting.via == "pamiec"
    assert "Inżynieria i analiza danych" in greeting.text and "Proszę bardzo" not in greeting.text
    plan = helper.ask("co mam w tym semestrze", zbior.DAY, profile=profile, state=greeting.state)
    assert plan.via == "pamiec" and plan.program.semester == 2
    timings = []
    state = plan.state
    for message in ("a na 1?", "a egzaminy?", "a na 3?", "a poprzedni?"):
        started = time.perf_counter()
        response = helper.ask(message, zbior.DAY, profile=profile, state=state)
        timings.append(time.perf_counter() - started)
        assert response.via == "pamiec" and response.llm_calls == 0, message
        state = response.state
    assert response.program.semester == 2 and "egzamin" in response.text
    assert max(timings) < 0.3, timings
