"""Redakcja odpowiedzi (`dialog/redakcja.py`, `dialog/narrator.py`, `dialog/jezyk.py`; reports/plan-prawdziwe-ai.md 7):
kompozytor (szablony per operacja i status, braki, akty rozmowy), styl (bez nazw plików, polskie znaki w tytułach
formularzy) i narrator pod kontrolą wierności — zasada A6: narrator, który dopisuje liczbę albo nazwisko, jest
odrzucany i zostaje tekst kompozytora."""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT / "src", ROOT / "tests"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from test_scenariuszy_studia import DATA, assistant  # noqa: E402

from prz_asystent.dialog import jezyk, narrator, redakcja  # noqa: E402
from prz_asystent.dialog.linker import Linker  # noqa: E402
from prz_asystent.dialog.operacje import REJESTR, BrakInfo, Fakt, Wynik  # noqa: E402
from prz_asystent.dialog.plan import ZadanieU  # noqa: E402
from prz_asystent.dialog.state import ConversationState, Frame, Subject  # noqa: E402
from prz_asystent.evaluation.audyt import PROFILE_FDP  # noqa: E402
from prz_asystent.llm import LLMError  # noqa: E402

needs_data = pytest.mark.skipif(not DATA, reason="brak data/studia.sqlite albo data/korpus.sqlite")


class Writer:
    """Atrapa narratora: zwraca podany tekst (albo zgłasza błąd)."""

    def __init__(self, text: str | Exception) -> None:
        self.text = text

    def chat(self, messages, **kwargs):
        assert kwargs["timeout"] == narrator.DEADLINE
        if isinstance(self.text, Exception):
            raise self.text
        return SimpleNamespace(text=self.text)


def _who_teaches() -> Wynik:
    facts = [Fakt("przedmiot", "przedmiot", "Pracownia problemowa II", True),
             Fakt("osoba", "koordynator", "dr inż. Andrzej Paszkiewicz", True), Fakt("liczba", "ECTS", "5"),
             Fakt("semestr", "semestr", "2. semestr")]
    return Wynik("kto_prowadzi", "ok", fakty=facts, zadanie=ZadanieU("kto_prowadzi"))


def test_a6_narrator_dopisujacy_liczbe_albo_nazwisko_jest_odrzucany() -> None:
    draft = "Przedmiot „Pracownia problemowa II” prowadzi dr inż. Andrzej Paszkiewicz."
    results = [_who_teaches()]
    number = narrator.narrate(Writer("Pracownię problemową II (6 ECTS) prowadzi dr inż. Andrzej Paszkiewicz."),
                              "kto prowadzi pracownię?", None, results, draft)
    assert not number.przyjety and number.tekst == draft and any("liczba" in item for item in number.problemy)
    surname = narrator.narrate(Writer("Pracownię problemową II prowadzą dr Paszkiewicz i dr Kowalczyk."),
                               "kto prowadzi pracownię?", None, results, draft)
    assert not surname.przyjety and any("Kowalczyk" in item for item in surname.problemy)
    missing = narrator.narrate(Writer("Ten przedmiot jest na 2. semestrze."), "kto prowadzi?", None, results, draft)
    assert not missing.przyjety  # bez faktu kluczowego (prowadzącego)
    late = narrator.narrate(Writer(LLMError("przekroczony czas odpowiedzi modelu (4 s)")), "kto?", None, results, draft)
    assert not late.przyjety and late.tekst == draft
    good = narrator.narrate(Writer("Pracownię problemową II (2. semestr, 5 ECTS) prowadzi dr inż. Andrzej Paszkiewicz "
                                   "— szczegóły są na karcie poniżej."), "kto prowadzi pracownię?", None, results, draft)
    assert good.przyjety and good.tekst.startswith("Pracownię problemową II")
    too_long = narrator.narrate(Writer("Pracownia problemowa II, dr inż. Andrzej Paszkiewicz. " * 20), "kto?", None,
                                results, draft)
    assert not too_long.przyjety
    # Ogólnik spoza faktów (zasada, której nie ma w danych) też odrzuca tekst narratora.
    filler = narrator.narrate(Writer("Pracownię problemową II prowadzi dr inż. Andrzej Paszkiewicz. Odpowiedzialność "
                                     "za organizację zajęć spoczywa wówczas na kierowniku katedry uczelni."),
                              "kto prowadzi pracownię?", None, results, draft)
    assert not filler.przyjety and any("spoza faktów" in item for item in filler.problemy)


def test_tryb_auto_narratora() -> None:
    ok = [Wynik("plan", "ok")]
    assert not narrator.applies("auto", "akcja", ok)  # przycisk
    assert not narrator.applies("auto", "pamiec", ok)  # pojedyncze trafienie pamięci szkieletów, status ok
    assert narrator.applies("auto", "pamiec", [Wynik("plan", "brak")])
    assert narrator.applies("auto", "pamiec", ok + [Wynik("formularz", "ok")])  # prośba łączona
    assert narrator.applies("auto", "model", ok)
    assert not narrator.applies("auto", "model", [Wynik("przepisy", "ok", tekst_modelu=True)])  # droga prawna
    assert not narrator.applies("nigdy", "model", ok) and narrator.applies("zawsze", "akcja", ok)


def test_jezyk() -> None:
    assert [jezyk.courses_word(n) for n in (1, 2, 5, 12, 22)] == ["przedmiot", "przedmioty", "przedmiotów",
                                                                  "przedmiotów", "przedmioty"]
    assert jezyk.person("mojej siostry") == ("siostra", "f") and jezyk.person("współlokatora") == ("współlokator", "m")
    assert jezyk.looks_like_file("podanie_o_ios.pdf") and not jezyk.looks_like_file("Podanie o IOS")
    assert jezyk.format_name("pdf") == "PDF" and jezyk.format_name("docx") == "Word"


def test_brak_i_akty() -> None:
    ctx = redakcja.Kontekst(ConversationState(), 0, Frame().with_slots(
        "profil", programme="Inżynieria i analiza danych", level="drugiego stopnia", form="stacjonarne",
        cycle="2025/2026", semester=2))
    text, choices = redakcja.act_text("powitanie", ctx)
    assert text.startswith("Cześć! Jesteś na 2. semestrze kierunku Inżynieria i analiza danych")
    assert "Proszę bardzo" not in text and len(choices) == 3 and all(choice.action for choice in choices)
    for act in ("podziekowanie", "o_asystencie", "korekta", "niejasne", "niezrozumiale"):
        assert redakcja.act_text(act, ctx)[0]
    gap = Wynik("kto_prowadzi", "brak", brak=BrakInfo("przedmiotu „Pracownia problemowa II” rok wcześniej",
                                                      powod="pierwszy rocznik tych studiów w planach to 2025/2026",
                                                      dostepne=["2026/2027"], nazwa="Pracownia problemowa II",
                                                      kiedy="rok wcześniej"), zadanie=ZadanieU("kto_prowadzi"))
    text = redakcja.missing_text(gap)
    assert text.startswith("Rok wcześniej przedmiotu „Pracownia problemowa II”") and "2026/2027" in text
    nearest = Wynik("przedmiot", "brak", brak=BrakInfo("przedmiotu „alchemię”", "IAD", ["Fizyka stosowana"]),
                    zadanie=ZadanieU("przedmiot"))
    assert redakcja.missing_text(nearest) == ("Nie znalazłem przedmiotu „alchemię” (IAD). Najbliższe: "
                                              "„Fizyka stosowana”.")


@needs_data
def test_formularz_bez_nazwy_pliku() -> None:
    """Tura 2 zgłoszonej rozmowy: tytuł po polsku, bez „pdf (pdf)” i bez podkreślników."""
    from prz_asystent.dialog.operacje import Zasoby
    from prz_asystent.dialog.ugruntowanie import profile_studies
    from prz_asystent.dialog.state import frame_of
    from prz_asystent.evaluation.audyt import DAY, make_profile

    helper = assistant()
    profile = make_profile({**PROFILE_FDP, "semestr": 2})
    mine = profile_studies(profile, helper.programs)
    frame = frame_of(mine, "profil")
    zasoby = Zasoby(helper, DAY, profile, mine, stan=ConversationState(subject=Subject("self"), frame=frame))
    made = REJESTR["formularz"].wykonaj(ZadanieU("formularz", frame, Subject("self"),
                                                 sprawy=Linker(helper.programs).sprawy("IOS")), zasoby)
    text = redakcja.compose([made], redakcja.Kontekst(zasoby.stan, 0, frame, helper.programs))
    assert "Podanie o indywidualną organizację studiów" in text
    assert "pdf (pdf)" not in text.lower() and "_" not in text and ".pdf" not in text.lower()
