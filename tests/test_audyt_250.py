"""Audyt 250+ scenariuszy rozmów (`prz_asystent.evaluation.audyt`) bez modelu: atrapy modelu i wyszukiwania.

Te same scenariusze co przebieg End-to-End z Bielikiem (`python -m prz_asystent.evaluation audyt`), na prawdziwym
magazynie studiów i katalogu przepisów; model zastępuje atrapa z test_scenariuszy_studia (analiza pytania z rocznikiem
z treści, przepisanie pytania w rozmowie z pola `rewrite` scenariusza, szkic odpowiedzi bez przepisów), a wyszukiwanie —
pusta lista. Sprawdzamy rozpoznanie kierunku i profilu, dopytanie z przyciskami, kontynuacje rozmowy, karty danych,
brak odmowy przy kartach i brak sprzeczności nazwy kierunku. Treść odpowiedzi modelu i czas sprawdza przebieg
z Bielikiem (raport reports/audyt-250-scenariuszy-e2e.md).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))
if str(ROOT / "tests") not in sys.path:
    sys.path.insert(0, str(ROOT / "tests"))

from test_scenariuszy_studia import DATA, DataSearcher, assistant, environment  # noqa: E402

from prz_asystent.evaluation.audyt import build, run  # noqa: E402
from prz_asystent.retrieval.search import Hit  # noqa: E402


class CohortSearcher(DataSearcher):
    """Wyszukiwanie, które bez rocznika zawsze zgłasza przepis zależny od cyklu (jak prawdziwe wyszukiwanie przy
    pytaniu o zajęcia innej osoby: wśród najlepszych wyników bywa tabela opłat) — odpowiedź z kart danych nie może
    wtedy dopytywać o rocznik."""

    def search(self, question, day, cohort=None, group=None, faculty=None):
        result = super().search(question, day, cohort, group, faculty)
        if cohort is None:
            result.cohort_hits = [Hit(self._tuition, 1.0, "wyszukiwanie")]
        return result

pytestmark = pytest.mark.skipif(not DATA, reason="brak data/studia.sqlite albo data/korpus.sqlite (dane spoza repozytorium)")
SCENARIOS = build(environment().store) if DATA else []


@pytest.mark.parametrize("scenario", SCENARIOS, ids=[scenario.id for scenario in SCENARIOS])
def test_audyt(scenario) -> None:
    helper = assistant({step.text: step.rewrite for step in scenario.steps if step.text and step.rewrite})
    helper.searcher = CohortSearcher(environment().catalog)
    turns = run(scenario, helper, environment().store)
    problems = [f"tura {number} („{turn.question[:70]}”): {problem}"
                for number, turn in enumerate(turns, start=1) for problem in turn.problems]
    assert not problems, f"{scenario.id} ({scenario.title}): " + "; ".join(problems)


def test_liczba_scenariuszy() -> None:
    assert len(SCENARIOS) >= 250
    assert sum(1 for scenario in SCENARIOS if scenario.multi) >= 100
    assert {scenario.category for scenario in SCENARIOS} == {1, 2, 3}


class SlowLLM:
    """Model, który nie odpowiada w czasie na szkic odpowiedzi (rozumienie działa — z taśmy); liczy prośby o szkic."""

    def __init__(self, base) -> None:
        self.base = base
        self.drafts = 0

    def structured(self, messages, schema, **kwargs):
        from prz_asystent.answering.prompt import Draft
        from prz_asystent.llm import LLMError

        if schema is Draft:
            self.drafts += 1
            raise LLMError("przekroczony czas odpowiedzi modelu (15 s)")
        return self.base.structured(messages, schema, **kwargs)


def test_odpowiedz_z_danych_bez_szkicu_modelu() -> None:
    """Odpowiedzi z danych (zajęcia prowadzącego, plan semestru) składa kompozytor z kart: szkic modelu nie jest
    potrzebny, więc model, który nie zdąży, nie opóźnia ani nie zmienia takiej odpowiedzi."""
    from prz_asystent.evaluation.audyt import DAY, PROFILE_FDP, make_profile

    helper = assistant()
    helper.llm = SlowLLM(helper.llm)
    teachers = helper.ask("Jakie przedmioty prowadzi dr Paszkiewicz w tym semestrze?", DAY)
    assert teachers.kind == "odpowiedz" and teachers.text.startswith("dr inż. Andrzej Paszkiewicz prowadzi w semestrze")
    plan = helper.ask("Jakie mam zajęcia w tym semestrze?", DAY, profile=make_profile(PROFILE_FDP))
    assert plan.kind == "odpowiedz" and "2. semestr: w planie jest 11 przedmiotów" in plan.text
    assert helper.llm.drafts == 0
