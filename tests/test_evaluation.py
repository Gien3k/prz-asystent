from datetime import date

from prz_asystent.evaluation import dataset, metrics
from prz_asystent.evaluation.dataset import Gold, Question
from prz_asystent.evaluation.metrics import Answer


def question(**fields) -> Question:
    base = {
        "id": "T001",
        "kategoria": "prosta",
        "pytanie": "Jaką średnią trzeba mieć na dyplom z wyróżnieniem?",
        "stan_na": date(2026, 10, 27),
        "przepisy": [Gold(dzielo="regulamin-studiow", jednostka="§54/ust3")],
        "kluczowe": ["4,600"],
    }
    return Question(**{**base, **fields})


def test_covers_parent_and_child_units_but_not_similar_numbers():
    assert metrics.covers(("w", "§54"), ("w", "§54/ust3"))
    assert metrics.covers(("w", "§54/ust3"), ("w", "§54"))
    assert not metrics.covers(("w", "§5"), ("w", "§54"))
    assert not metrics.covers(("inne", "§54"), ("w", "§54"))


def test_score_of_a_good_answer():
    answer = Answer(text="Średnia co najmniej 4,600.", cited=[("regulamin-studiow", "§54/ust3")],
                    retrieved=[("regulamin-studiow", "§54")])

    scores = metrics.score(question(), answer, versions_ok=True)

    assert scores["trafnosc_wyszukiwania@10"] == scores["precyzja_cytatow"] == scores["kompletnosc_cytatow"] == 1
    assert scores["fragmenty_kluczowe"] == scores["zachowanie"] == scores["wlasciwa_wersja"] == 1


def test_missing_citations_and_keywords_score_zero():
    scores = metrics.score(question(), Answer(text="Nie pamiętam dokładnie."))

    assert scores["precyzja_cytatow"] == scores["kompletnosc_cytatow"] == scores["fragmenty_kluczowe"] == 0
    assert scores["wlasciwa_wersja"] is None


def test_refusal_and_cohort_question_behaviour():
    refusal = question(przepisy=[], kluczowe=[], zachowanie="odmowa")
    assert metrics.score(refusal, Answer(text="W dokumentach tego nie ma.", refused=True))["zachowanie"] == 1
    assert metrics.score(refusal, Answer(text="Parking kosztuje 100 zł."))["zachowanie"] == 0

    cohort = question(przepisy=[], kluczowe=[], zachowanie="dopytaj_o_rocznik")
    assert metrics.score(cohort, Answer(text="Od którego roku studiujesz?", asked_cohort=True))["zachowanie"] == 1


def test_aggregate_skips_measures_that_do_not_apply():
    assert metrics.aggregate([{"a": 1.0, "b": None}, {"a": 0.0, "b": None}]) == {"a": 0.5, "b": None}


def test_split_is_stable_and_roughly_sixty_forty():
    assert dataset.split_of("P001") == dataset.split_of("P001")
    splits = [dataset.split_of(f"Q{number:03d}") for number in range(300)]
    assert 0.3 < splits.count("kontrola") / len(splits) < 0.5


def test_paragraph_level_citation_precision_accepts_sibling_paragraphs():
    answer = Answer(text="4,600", cited=[("regulamin-studiow", "§54/ust2"), ("regulamin-studiow", "§54/ust3"),
                                         ("statut", "§54/ust3")])

    scores = metrics.score(question(), answer)

    assert round(scores["precyzja_cytatow"], 2) == 0.33
    assert round(scores["precyzja_cytatow_paragraf"], 2) == 0.67  # inne dzieło z tym samym numerem się nie liczy
    assert metrics.same_paragraph(("w", "zal24/§2/ust1"), ("w", "zal24/§2/ust3"))
    assert not metrics.same_paragraph(("w", "zal24/§2/ust1"), ("w", "§2/ust1"))
