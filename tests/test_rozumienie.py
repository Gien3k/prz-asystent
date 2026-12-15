"""Rozumienie wiadomości przez model (`dialog/rozumienie.py`, reports/plan-prawdziwe-ai.md część 4): schemat
z listą zadań, stałe polecenie, blok kontekstu z danych (nie z tekstu odpowiedzi), porządkowanie wyniku i błąd modelu
jako `None` (zasada A5). Bez wywołań modelu."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT / "src", ROOT / "tests"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from test_scenariuszy_studia import DATA, environment  # noqa: E402

from prz_asystent.dialog import rozumienie  # noqa: E402
from prz_asystent.dialog.rozumienie import PROMPT, Zadanie, Zrozumienie, clean, context_block, zrozum  # noqa: E402
from prz_asystent.evaluation import rozumienie as zbior  # noqa: E402
from prz_asystent.llm import LLMError  # noqa: E402

needs_data = pytest.mark.skipif(not DATA, reason="brak data/studia.sqlite albo data/korpus.sqlite")


def test_oczekiwane_zrozumienia_zbioru_mieszcza_sie_w_schemacie() -> None:
    for case in zbior.load(ROOT / "eval" / "rozumienie.yaml").cases:
        Zrozumienie.model_validate({"rozumiem": case.message, **case.expected})


def test_polecenie_jest_stale_i_ma_obowiazkowe_przyklady() -> None:
    assert "{" not in PROMPT.split("Przykłady", 1)[0]  # bez wstawek: pamięć kontekstu serwera obejmuje całe polecenie
    for phrase in ("a w tamtym roku", "dodatkowo daj mi wniosek o IOS", "współlokator z mechaniki", "a na 3?",
                   "nie, jednak", "te dwa pierwsze", "czy mogę z nich wziąć IOS", "daj wniosek o urlop i powiedz",
                   "dwa lata temu", "rocznika 2023/2024", "kim jesteś?", "hmm", "coś o SAP"):
        assert phrase in PROMPT, phrase
    assert PROMPT.count('{"rozumiem"') >= 16


@needs_data
def test_blok_kontekstu_zgloszonej_rozmowy() -> None:
    dataset = zbior.load(ROOT / "eval" / "rozumienie.yaml")
    ctx = zbior.build_context(dataset, "iad-pracownia", environment().store)
    block = context_block(ctx.state, ctx.profile_frame, zbior.DAY, ctx.history, "a w tamtym roku")
    assert block.splitlines() == [
        "Dziś: 10.11.2026, semestr zimowy 2026/2027.",
        "Konto: Inżynieria i analiza danych, II st., stacjonarne, WMiFS, rocznik 2025/2026, 2. semestr.",
        "Rozmowa dotyczy: własnych studiów.",
        "Ostatnio: przedmiot „Pracownia problemowa II” (koordynator dr inż. Andrzej Paszkiewicz).",
        "Pokazane: (brak listy)",
        "Poprzednio: U: potrzebuje wniosku o IOS → formularz (indywidualna organizacja studiów)",
        "            U: a kto prowadzi pracownię problemową 2? → kto_prowadzi (Pracownia problemowa II)",
        "Wiadomość: a w tamtym roku"]


def test_porzadkowanie_wyniku_modelu() -> None:
    greeting = clean(Zrozumienie(rozumiem=" cześć ", akt="powitanie", zadania=[Zadanie(co="plan")]))
    assert greeting.zadania == [] and greeting.rozumiem == "cześć"
    many = clean(Zrozumienie.model_construct(rozumiem="x", akt="prosba", zadania=[
        Zadanie(co="plan", semestr=40, rok=0, semestr_zmiana=1, numery=[0, 2, -1], przedmiot="  ")]
        + [Zadanie(co="formularz")] * 3))  # ponad trzy zadania (schemat ich nie dopuszcza — obcięcie w kodzie)
    assert len(many.zadania) == 3
    task = many.zadania[0]
    assert task.semestr is None and task.rok is None and task.semestr_zmiana == 1 and task.numery == [2, -1]
    assert task.przedmiot is None
    empty = clean(Zrozumienie(rozumiem="x", akt="prosba", zadania=[]))
    assert empty.akt == "niejasne"


def test_blad_modelu_to_none() -> None:
    class Broken:
        def structured(self, messages, schema, **kwargs):
            assert kwargs["max_tokens"] == rozumienie.MAX_TOKENS and kwargs["deadline"] == rozumienie.DEADLINE
            raise LLMError("przekroczony czas odpowiedzi modelu (6 s)")

    assert zrozum(Broken(), "Wiadomość: a w tamtym roku") is None


def test_tasma_rozumienia_bez_wpisu_to_blad_z_instrukcja(monkeypatch) -> None:
    import tasma

    monkeypatch.delenv(tasma.RECORD, raising=False)
    with pytest.raises(AssertionError, match="evaluation nagraj"):
        tasma.understanding([{"role": "user", "content": "Wiadomość: wiadomość spoza taśmy 1234"}], Zrozumienie)
