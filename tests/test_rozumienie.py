"""Rozumienie wiadomości przez model (`dialog/interpret.py`) pilnowane przez kod i poprawki zgłoszeń z 10.11.2026:
model zwraca deltę slotów, a nie przepisane zdanie; wartość, której nie ma w wiadomości, jest odrzucana; pytanie
o przepisy nie może dostać listy zajęć."""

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
from prz_asystent.answering.studies import asks_course_list, semester_request  # noqa: E402
from prz_asystent.dialog import lexicon  # noqa: E402
from prz_asystent.dialog.interpret import TurnDelta, guard  # noqa: E402
from prz_asystent.dialog.state import ConversationState, Entity, Frame, Subject  # noqa: E402
from prz_asystent.evaluation.audyt import DAY, PROFILE_EF, PROFILE_FDP, make_profile  # noqa: E402
from prz_asystent.llm import LLMClient  # noqa: E402
from prz_asystent.programs.match import asked_level  # noqa: E402

needs_data = pytest.mark.skipif(not DATA, reason="brak data/studia.sqlite albo data/korpus.sqlite")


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
def test_straz_delty_modelu() -> None:
    store = assistant().programs
    frame = Frame(programme="Mechanika i budowa maszyn", faculty="WBMiL", level="drugiego stopnia",
                  form="stacjonarne", semester=2)
    state = ConversationState(turn=3, subject=Subject("other_person", "współlokator", "m"), frame=frame,
                              lists={"przedmiot": (Entity("przedmiot", "1|2025/2026", 1, (), "Dynamika maszyn"),)})
    text = "a na 3 semestrze?"
    mentions = lexicon.scan(text, store, state)
    # Stopień, którego nie ma w wiadomości, i powrót do profilu bez wyraźnego „u mnie” — odrzucone (Z10, decyzja 2).
    delta = guard(TurnDelta(intencja="plan_semestru", podmiot="ja", stopien="pierwszego stopnia", semestr=3,
                            przedmioty=[1, 7]), mentions, state, store)
    assert delta.stopien is None and delta.podmiot == "bez_zmian" and delta.semestr == 3 and delta.przedmioty == [1]
    # Semestr albo rocznik dopisany przez model — odrzucony; kierunek nazwany w wiadomości — zostaje (nazwa z magazynu).
    delta = guard(TurnDelta(intencja="plan_semestru", semestr=4, rocznik="2024/2025"), lexicon.scan("a egzaminy?", store,
                                                                                                      state), state, store)
    assert delta.semestr is None and delta.rocznik is None
    named = lexicon.scan("a na budownictwie?", store, state)
    assert guard(TurnDelta(intencja="niejasne", kierunek="budownictwo"), named, state, store).kierunek == "Budownictwo"
    assert guard(TurnDelta(intencja="niejasne", kierunek="Informatyka"), named, state, store).kierunek is None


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
    assert len(response.choices) >= 2 and all(choice.action for choice in response.choices)
    data = program_json(response.program)
    assert data["specjalnosci_do_wyboru"] >= 2 and not any(course["blok"] for course in data["przedmioty"])
    assert len(data["przedmioty"]) == 3  # tylko przedmioty wspólne, nie tabela wszystkich specjalności
    own = helper.ask("Jakie mam zajęcia w tym semestrze?", DAY, profile=make_profile(PROFILE_EF))
    assert "albo ustaw ją na stałe w „Twoje studia”" in own.text


@needs_data
def test_model_rozumie_gdy_kod_nie_rozumie_calej_wiadomosci() -> None:
    """Interpreter tury (atrapa): wywoływany tylko przy reszcie wiadomości bez wyjaśnienia; „przepisy” blokuje kartę
    danych; pytanie pełne w leksykonie — bez modelu."""
    helper = assistant()
    calls: list[str] = []
    decisions = {"co ja właściwie mam teraz na studiach?": TurnDelta(intencja="plan_semestru"),
                 "Czy dostanę stypendium, skoro mam w tym semestrze zajęcia z poprawką?": TurnDelta(
                     intencja="przepisy", pytanie_samodzielne="Czy dostanę stypendium rektora z poprawką?")}
    helper.interpreter = lambda state, text, profile, history: calls.append(text) or decisions.get(text)
    understood = helper.ask("co ja właściwie mam teraz na studiach?", DAY, profile=make_profile(PROFILE_FDP))
    assert understood.instant and understood.program.semester == 2 and understood.via == "model"
    assert understood.question == "co ja właściwie mam teraz na studiach?" and understood.llm_calls == 1
    certain = helper.ask("Jakie mam zajęcia w tym semestrze?", DAY, profile=make_profile(PROFILE_FDP))
    assert certain.instant and certain.llm_calls == 0 and calls == ["co ja właściwie mam teraz na studiach?"]
    legal = helper.ask("Czy dostanę stypendium, skoro mam w tym semestrze zajęcia z poprawką?", DAY,
                       profile=make_profile(PROFILE_FDP))
    assert not legal.instant and legal.program is None  # model uznał pytanie za prawne: bez listy zajęć
    # Pierwsza tura: pytanie o przepisy w brzmieniu osoby (pełne brzmienie od modelu tylko przy nawiązaniu do rozmowy).
    assert legal.asked == "Czy dostanę stypendium, skoro mam w tym semestrze zajęcia z poprawką?"


@needs_data
def test_parametry_z_wiadomosci_przetrwaja_bez_modelu() -> None:
    helper = assistant()
    # Model nie podał kierunku, stopnia ani rocznika: zostają z leksykonu (rama), więc karta jest właściwa.
    helper.interpreter = lambda state, text, profile, history: TurnDelta(intencja="prowadzacy")
    response = helper.ask("Kto jest koordynatorem przedmiotu Bazy danych na informatyce I stopnia, rocznik 2024/2025?",
                          DAY)
    card = response.subjects.cards[0]
    assert (card.program.name, card.program.level, card.program.cycle) == ("Informatyka", "pierwszego stopnia",
                                                                           "2024/2025")
    # Stopień dopisany przez model — odrzucony: asystent dopytuje o wariant zamiast zgadywać.
    helper.interpreter = lambda state, text, profile, history: TurnDelta(intencja="plan_semestru",
                                                                         stopien="pierwszego stopnia")
    other = helper.ask("Jakie zajęcia ma w tym semestrze współlokator z inżynierii materiałowej?", DAY)
    assert other.kind == "dopytanie" and other.choices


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
