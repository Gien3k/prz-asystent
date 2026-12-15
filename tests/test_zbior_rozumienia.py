"""Zbiór rozumienia `eval/rozumienie.yaml` (reports/plan-prawdziwe-ai.md, 9.1) i generator zaburzeń: kontrola
zbioru (liczności kategorii, część kontrolna, pola zadań, wzmianki obecne w wiadomości) i powtarzalność zaburzeń."""

from __future__ import annotations

import random
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from prz_asystent.evaluation import rozumienie, zaburzenia  # noqa: E402


def test_zbior_spelnia_wymagania() -> None:
    dataset = rozumienie.load(ROOT / "eval" / "rozumienie.yaml")
    assert rozumienie.problems(dataset) == []
    assert len(dataset.cases) >= 300
    assert len(dataset.part("K")) >= 0.3 * len(dataset.cases)


def test_zaburzenia_sa_powtarzalne_i_zgodne_z_plikiem() -> None:
    text = (ROOT / "eval" / "rozumienie.yaml").read_text(encoding="utf-8")
    base = yaml.safe_load(text.split(rozumienie.GENERATED_MARK, 1)[0].split(rozumienie.LATER_MARK, 1)[0])
    first = zaburzenia.generate(base["przypadki"])
    assert first == zaburzenia.generate(base["przypadki"])
    written = [case for case in yaml.safe_load(text)["przypadki"] if case["kategoria"] == "literowki"]
    assert written == first  # plik nie był ręcznie zmieniany po wygenerowaniu


def test_literowka_i_ogonki() -> None:
    assert zaburzenia.plain("sztuczną inteligęcję") == "sztuczna inteligecje"
    rng = random.Random(1)
    word = zaburzenia.typo("Paszkiewicz", rng)
    assert word != "Paszkiewicz" and word[0] == "P" and abs(len(word) - len("Paszkiewicz")) <= 1
    assert zaburzenia.typo("IOS", rng) == "IOS"
