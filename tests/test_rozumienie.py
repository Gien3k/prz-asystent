"""Rozumienie pytania przez model (`answering/router.py`) i poprawki zgłoszeń z 10.11.2026: o intencji decyduje model
(postać kanoniczna), wzorce w kodzie są zabezpieczeniem; pytanie o przepisy nie może dostać listy zajęć."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT / "src", ROOT / "tests"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from test_scenariuszy_studia import DATA, assistant  # noqa: E402

from prz_asystent.answering.faculty import forms_card  # noqa: E402
from prz_asystent.answering.router import LEGAL, Canon, canonical, faithful  # noqa: E402
from prz_asystent.answering.studies import asks_course_list, semester_request  # noqa: E402
from prz_asystent.evaluation.audyt import DAY, PROFILE_EF, PROFILE_FDP, make_profile  # noqa: E402
from prz_asystent.llm import LLMClient  # noqa: E402
from prz_asystent.programs.match import asked_level  # noqa: E402

needs_data = pytest.mark.skipif(not DATA, reason="brak data/studia.sqlite albo data/korpus.sqlite")


class Router:
    """Model rozumienia pytań: zwraca przygotowaną postać kanoniczną (albo zgłasza błąd)."""

    def __init__(self, found: Canon | Exception) -> None:
        self.found = found

    def structured(self, messages, schema, **kwargs):
        if isinstance(self.found, Exception):
            raise self.found
        return self.found


def test_postac_kanoniczna_i_zabezpieczenia() -> None:
    ask = "Jakie miałem zajęcia na 1 semestrze studiów magisterskich?"
    good = Canon(rodzaj="plan_semestru", pytanie="Jakie zajęcia są na 1 semestrze studiów II stopnia?")
    assert canonical(Router(good), ask) == ("plan_semestru", "Jakie zajęcia są na 1 semestrze studiów II stopnia?")
    assert canonical(Router(Canon(rodzaj="przepisy", pytanie=None)), "Co grozi za plagiat?") == (LEGAL, None)
    assert canonical(Router(RuntimeError("limit")), ask) is None  # błąd modelu — decydują wzorce
    # Semestr dopisany przez model, resztki wzoru i nazwa pola w nawiasie — odrzucone.
    invented = Canon(rodzaj="egzaminy", pytanie="Jakie zajęcia są na 4 semestrze — z których przedmiotów jest egzamin?")
    assert canonical(Router(invented), "Czy z systemów operacyjnych jest egzamin?") is None
    assert not faithful("ile godzin ma mechanika budowli", "Jakie zajęcia są na N semestrze budownictwo?")
    assert canonical(Router(Canon(rodzaj="tresci", pytanie="Gdzie na moim kierunku jest [temat]?")), "gdzie to jest") is None
    # Nawiasy wokół treści z pytania są zdejmowane.
    assert canonical(Router(Canon(rodzaj="tresci", pytanie="Gdzie na moim kierunku jest [SAP]?")),
                     "czy na logistyce jest coś o SAP") == ("tresci", "Gdzie na moim kierunku jest SAP?")
    assert faithful("co było na drugim semestrze", "Jakie zajęcia są na 2 semestrze?")


def test_wzorce_czas_przeszly_i_w_tym_semestrze() -> None:
    assert asks_course_list("Jakie miałem zajęcia na 1 semestrze studiów magisterskich")
    assert semester_request("Jakie miałem zajęcia na 1 semestrze studiów magisterskich i z czego były egzaminy?") == (True, 1)
    assert semester_request("jakie przedmioty będę miał na 3 semestrze") == (True, 3)
    assert semester_request("Jakie mam zajęcia w tym semestrze?") == (True, None)
    # „W tym semestrze” bez zajęć, przedmiotów, planu ani egzaminów to nie pytanie o plan.
    assert semester_request("Ile wynosi stypendium rektora w tym semestrze?") == (False, None)
    assert semester_request("Kiedy są ferie zimowe w tym semestrze?") == (False, None)
    assert asked_level("Co jest na 1 semestrze informatyki inżynierskiej?") == "pierwszego stopnia"


@needs_data
def test_zgloszone_pytania() -> None:
    helper = assistant()
    past = helper.ask("Jakie miałem zajęcia na 1 semestrze studiów magisterskich i z czego były egzaminy?", DAY,
                      profile=make_profile(PROFILE_FDP))
    assert past.instant and past.program.semester == 1 and "Egzaminy (" in past.text
    form = helper.ask("Potrzebuję wniosek o podanie na IOS", DAY, profile=make_profile(PROFILE_FDP))
    assert form.forms is not None and form.instant and "ios" in form.forms.matters
    assert forms_card("Jakie warunki trzeba spełnić żeby dostać IOS?", helper.programs, "WMiFS") is None
    stipend = helper.ask("Ile wynosi stypendium rektora w tym semestrze?", DAY, profile=make_profile(PROFILE_FDP))
    assert stipend.program is None and not stipend.instant
    named = helper.ask("Co jest na 1 semestrze informatyki inżynierskiej stacjonarnie?", DAY)
    assert named.program is not None and named.program.program.name == "Informatyka" and named.program.semester == 1


@needs_data
def test_cudze_studia_bez_specjalnosci() -> None:
    from prz_asystent.api.views import program_json

    helper = assistant()
    response = helper.ask("Jakie zajęcia ma mój współlokator na 2 semestrze (kierunek Mechanika i budowa maszyn, WBMiL, "
                          "studia drugiego stopnia, stacjonarne)?", DAY, profile=make_profile(PROFILE_FDP), chosen=True)
    assert response.instant and "Twoje studia" not in response.text  # cudzych studiów nie ustawia się w profilu
    assert "Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan." in response.text
    assert len(response.choices) >= 2
    data = program_json(response.program)
    assert data["specjalnosci_do_wyboru"] >= 2 and not any(course["blok"] for course in data["przedmioty"])
    assert len(data["przedmioty"]) == 3  # tylko przedmioty wspólne, nie tabela wszystkich specjalności
    own = helper.ask("Jakie mam zajęcia w tym semestrze?", DAY, profile=make_profile(PROFILE_EF))
    assert "albo ustaw ją na stałe w „Twoje studia”" in own.text


@needs_data
def test_model_decyduje_o_intencji(monkeypatch) -> None:
    """Z prawdziwym klientem modelu: „przepisy” blokuje przechwycenie przez wzorce, a postać kanoniczna daje kartę."""
    import prz_asystent.answering.assistant as module

    helper = assistant()
    decisions = {"co ja właściwie mam teraz na studiach?": ("plan_semestru", "Jakie mam zajęcia w tym semestrze?"),
                 "Jakie mam zajęcia w tym semestrze i czy dostanę stypendium?": (LEGAL, None)}
    monkeypatch.setattr(module, "canonical", lambda llm, question, profile=None: decisions.get(question))
    monkeypatch.setattr(module, "LLMClient", type(helper.llm))  # atrapa uznana za prawdziwego klienta
    understood = helper.ask("co ja właściwie mam teraz na studiach?", DAY, profile=make_profile(PROFILE_FDP))
    assert understood.instant and understood.program.semester == 2
    assert understood.question == "co ja właściwie mam teraz na studiach?"
    assert understood.notes[0] == "Pytanie rozumiane jako: „Jakie mam zajęcia w tym semestrze?”."
    legal = helper.ask("Jakie mam zajęcia w tym semestrze i czy dostanę stypendium?", DAY,
                       profile=make_profile(PROFILE_FDP))
    assert not legal.instant and legal.program is None  # model uznał pytanie za prawne: bez listy zajęć
    assert isinstance(helper.llm, module.LLMClient) and LLMClient is not module.LLMClient


@needs_data
def test_parametry_pytania_przetrwaja_przepisanie() -> None:
    from prz_asystent.answering.router import preserve

    store = assistant().programs
    asked = "Kto jest koordynatorem przedmiotu Bazy danych na informatyce I stopnia, rocznik 2024/2025?"
    # Model zgubił kierunek, stopień i rocznik: kod je dopisuje.
    assert preserve(asked, "Kto prowadzi przedmiot „Bazy danych”?", store) == (
        "Kto prowadzi przedmiot „Bazy danych” (kierunek Informatyka, studia pierwszego stopnia, rocznik 2024/2025)?")
    assert preserve("Jakie zajęcia są na 2 semestrze?", "Jakie zajęcia są na 2 semestrze?", store) == \
        "Jakie zajęcia są na 2 semestrze?"
    # Kierunek dodany przez model albo zgubiona „inna osoba” — postać kanoniczna odrzucona.
    assert preserve("Czy z systemów operacyjnych jest egzamin?", "Jakie zajęcia są na kierunku Informatyka?", store) is None
    assert preserve("co ma na 3 semestrze mój współlokator z budownictwa", "Jakie zajęcia są na 3 semestrze "
                    "budownictwa?", store) is None
    # Stopień dopisany przez model — odrzucone (asystent ma dopytać o stopień).
    assert preserve("Jakie zajęcia ma w tym semestrze współlokator z inżynierii materiałowej?", "Jakie zajęcia ma w tym "
                    "semestrze mój współlokator z inżynierii materiałowej I stopnia?", store) is None


def test_blad_dostawcy_modelu_nie_jest_wyjatkiem() -> None:
    from types import SimpleNamespace

    from prz_asystent.config import Settings
    from prz_asystent.llm import LLMError

    class Broke:
        def create(self, **kwargs):
            raise RuntimeError("Error code: 402 - Insufficient wallet balance")

    client = LLMClient(Settings(_env_file=None, llm_api_key="test", llm_cache_dir=None),
                       client=SimpleNamespace(chat=SimpleNamespace(completions=Broke())))
    with pytest.raises(LLMError, match="402"):
        client.chat([{"role": "user", "content": "test"}])
