from datetime import date
from types import SimpleNamespace

import numpy as np

from prz_asystent.retrieval.bm25 import BM25
from prz_asystent.answering.prompt import validity
from prz_asystent.retrieval.catalog import Catalog, Entry, _act_entries, _mark_changes, own_act_rows, parent_of
from prz_asystent.retrieval.query import Glossary, UnitReference, unit_references
from prz_asystent.retrieval.search import Hit, Searcher, rrf, split_windows


def entry(provision: int, unit: str, start: date | None, end: date | None = None, **fields) -> Entry:
    base = {"work": "regulamin-studiow", "label": unit, "path": (), "text": f"treść {provision}", "document": "d",
            "document_title": "", "status": "", "kind": "przepis", "cycle": None, "cohort": None}
    return Entry(provision=provision, unit=unit, valid_from=start, valid_to=end, **{**base, **fields})


def test_glossary_matches_inflected_colloquial_terms_only():
    glossary = Glossary({"dziekanka": ["urlop od zajęć"], "komis": ["egzamin komisyjny"], "DS": ["dom studencki"],
                         "akademik": ["dom studencki"], "urlop dziekański": ["urlop od zajęć"]})

    assert glossary.expand("Czy mogę iść na dziekankę?") == ["urlop od zajęć"]
    assert glossary.expand("Mieszkam w DS-ie i w akademiku") == ["dom studencki"]
    assert glossary.expand("Kiedy jest komis?") == ["egzamin komisyjny"]
    assert glossary.expand("Wziąłem urlop dziekański") == ["urlop od zajęć"]
    # „dziekan”, „komisja”, „akademicki” i „ds.” to zwykłe wyrazy, nie określenia ze słownika
    assert glossary.expand("Dziekan powołuje komisję ds. nauczycieli akademickich") == []


def test_unit_references_with_and_without_document_name():
    assert unit_references("Co mówi § 54 ust. 3 regulaminu studiów?") == [UnitReference("regulamin-studiow", "§54/ust3")]
    assert unit_references("Co stanowi art. 75 ust. 4?") == [UnitReference("ustawa-pswin", "art75/ust4")]
    assert unit_references("Co jest w paragrafie 12 statutu?") == [UnitReference("statut", "§12")]
    assert unit_references("Co mówi § 2 załącznika nr 24?") == [UnitReference(None, "zal24/§2")]
    assert unit_references("Jak status studenta wpływa na stypendium?") == []


def test_bm25_prefers_documents_with_rare_query_terms():
    index = BM25([["urlop", "zajęcia", "student"], ["opłata", "student"], ["student", "student", "egzamin"]])

    scores = index.scores(["urlop", "student"])

    assert scores.argmax() == 0
    assert index.scores(["nieznany"]).sum() == 0


def test_rrf_rewards_agreement_between_rankings():
    assert rrf([[1, 2, 3], [3, 2, 1]])[0] in {1, 3}
    assert rrf([[1, 2, 3], [2, 4, 5]])[0] == 2


def test_split_windows_keeps_short_text_and_splits_long_one_on_sentences():
    assert split_windows("Krótki przepis.", 100) == ["Krótki przepis."]
    windows = split_windows("Pierwsze zdanie jest tutaj. " * 10, 60)
    assert all(len(window) <= 60 for window in windows) and len(windows) > 3


def test_wording_period_spans_consecutive_texts_with_the_same_provision():
    marked = {e.provision: e for e in _mark_changes([
        entry(1, "§46/ust8", date(2019, 10, 1), date(2021, 10, 1), text="dawne"),
        entry(2, "§46/ust8", date(2021, 10, 1), date(2023, 10, 1), text="obecne"),
        entry(3, "§46/ust8", date(2023, 10, 1), date(2026, 10, 1), text="obecne"),
        entry(4, "§46/ust8", date(2026, 10, 1), None, text="obecne"),
        entry(5, "§1", date(2019, 10, 1), None, text="bez zmian"),
    ])}

    assert [(marked[i].since, marked[i].until) for i in (2, 3, 4)] == [(date(2021, 10, 1), None)] * 3
    assert [marked[i].changed for i in (1, 2, 3, 4)] == [True, True, False, False]
    assert validity(Hit(marked[4], 0, "")) == "obowiązuje od 1 października 2021 r."
    assert validity(Hit(marked[1], 0, "")) == "obowiązuje co najmniej od 1 października 2019 r., do 30 września 2021 r."
    assert validity(Hit(marked[5], 0, "")) == "obowiązuje co najmniej od 1 października 2019 r."


def test_parent_of_units():
    assert parent_of("§46/ust8") == "§46"
    assert parent_of("zal24/§2/ust1") == "zal24/§2"
    assert parent_of("art179@po_zmianie/ust1") == "art179@po_zmianie"
    assert parent_of("akt:93-2020/akt/§1") == "akt:93-2020/akt/§1"
    assert parent_of("zal1/fragment1") == "zal1/fragment1"


def test_catalog_masks_for_day_upcoming_versions_and_cohorts():
    entries = [
        entry(1, "§1/ust1", date(2021, 10, 1), date(2023, 10, 1), text="stare brzmienie"),
        entry(2, "§1/ust1", date(2023, 10, 1), text="nowe brzmienie", adopted=date(2023, 4, 27)),
        entry(3, "§2/ust1", date(2021, 10, 1), date(2023, 10, 1), text="bez zmian"),
        entry(4, "§2/ust1", date(2023, 10, 1), text="bez zmian", adopted=date(2023, 4, 27), changed=False),
        entry(5, "zal1/fragment1", date(2024, 5, 23), work="wysokosc-oplat", cycle="2024/2025"),
        entry(6, "zal1/fragment1", date(2025, 5, 16), work="wysokosc-oplat", cycle="2025/2026"),
    ]
    catalog = Catalog(entries, {})

    in_may_2023 = catalog.in_force(date(2023, 5, 21))
    assert in_may_2023.tolist() == [True, False, True, False, False, False]
    # tekst przyjęty w kwietniu, stosowany od października: zmienione brzmienie widać z adnotacją, niezmienione nie
    assert catalog.upcoming(date(2023, 5, 21)).tolist() == [False, True, False, False, False, False]
    assert catalog.in_force(date(2025, 10, 27), "2024/2025").tolist() == [False, True, False, True, True, False]
    assert catalog.latest_cycle(date(2025, 10, 27)).tolist() == [False] * 5 + [True]


class Row(dict):
    """Wiersz jak z sqlite3.Row: dostęp po nazwie kolumny."""


def act_row(provision: int, unit: str, text: str = "Uchwała wchodzi w życie z dniem podjęcia.") -> Row:
    return Row(id=provision, work="regulamin-studiow", unit=unit, label=f"Uchwała nr 9/2022, {unit}", path="[]",
               text=text, document="akt", document_title="Uchwała nr 9/2022", valid_from="2022-03-24", valid_to=None,
               status="", kind="akt", cycle=None, cohort=None, origin="/akty-prawne", adopted="2022-03-24", page=1)


def test_act_rows_stop_at_embedded_text_and_changes_live_only_while_pending():
    rows = [
        act_row(1, "akt:9-2022/§1", "W Regulaminie studiów wprowadza się następujące zmiany:"),
        act_row(2, "akt:9-2022/§1/ust1", "1. Obywatel Ukrainy może kontynuować studia."),
        act_row(3, "akt:9-2022/§2"),
        act_row(4, "akt:9-2022/zal/fragment1"),
        act_row(5, "akt:9-2022/§1/ust1", "1. Kopia regulaminu z wplecionego tekstu jednolitego."),
    ]
    own = own_act_rows(rows)
    assert [row["id"] for row in own] == [1, 2, 3]

    window = {("regulamin-studiow", "Uchwała nr 9/2022"): (date(2022, 3, 24), date(2022, 10, 1))}
    entries = {e.provision: e for e in _act_entries(own, window)}
    assert entries[2].valid_to == date(2022, 10, 1)  # treść zmiany: tylko do tekstu, który ją uwzględnia
    assert entries[3].valid_to is None  # przepis własny aktu (wejście w życie) obowiązuje dalej
    assert set(_act_entries(own, {})) == {entries[3]}  # zmiana od razu w tekście jednolitym: nie ma jej osobno


def test_attachment_duplicates_keep_first_place_and_regulation_label():
    entries = [
        entry(1, "plik:zal_3/§6/ust4", None, text="Do rodziny nie wlicza się konkubenta."),
        entry(2, "§10/ust1", None, text="Inny przepis."),
        entry(3, "zal3/§6/ust4", None, text="Do rodziny nie wlicza się konkubenta."),
        entry(4, "§11/ust1", None, text="Inny przepis."),  # dwa różne przepisy o tej samej treści zostają
    ]
    searcher = SimpleNamespace(catalog=Catalog(entries, {}))

    assert Searcher._distinct(searcher, [0, 1, 2, 3]) == [2, 1, 3]


def test_in_force_mask_types():
    catalog = Catalog([entry(1, "§1", None)], {})
    assert isinstance(catalog.in_force(date(2026, 10, 27)), np.ndarray)


def test_query_without_university_name():
    from prz_asystent.retrieval.search import expanded_query

    assert expanded_query("Czy Politechnika Rzeszowska wydaje e-dyplomy?", ["x"]) == "Czy wydaje e-dyplomy? (x)"
    assert expanded_query("Ile kosztują studia na Politechnice Rzeszowskiej?", []) == "Ile kosztują studia?"
    assert expanded_query("Kto w PRz przyznaje stypendium?", []) == "Kto przyznaje stypendium?"


def test_narrow_scope_documents_and_their_distinctive_words():
    entries = [entry(1, "plik:zarz_68/§1/ust1", None, document_title="TYLKO DLA STUDENTÓW SIÓDMEGO SEMESTRU STUDIÓW "
                     "PIERWSZEGO STOPNIA — organizacja roku 2026/2027"),
               entry(2, "plik:zarz_32/§1/ust1", None, document_title="Zarządzenie nr 32/2026 w sprawie organizacji roku")]
    # Lematyzator zastąpiony prostym: małe litery i formy podstawowe dwóch wyrazów.
    lemmas = {"studentów": "student", "siódmego": "siódmy", "semestru": "semestr", "studiów": "studia",
              "pierwszego": "pierwszy", "stopnia": "stopień"}
    searcher = SimpleNamespace(catalog=Catalog(entries, {}),
                               lemmatizer=lambda text: [lemmas.get(word, word) for word in text.lower().split()])

    [(indices, words)] = Searcher._narrow_scopes(searcher)

    assert list(indices) == [0] and words == {"siódmy", "7", "vii"}
