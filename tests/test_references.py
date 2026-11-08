from prz_asystent.versions import references as refs


def targets(found):
    return [(reference.target_work, reference.target_unit) for reference in found]


def test_internal_paragraph_and_relative_ust_with_keyword():
    found = refs.extract(
        "Średnią ustala się według wzoru określonego w § 31 ust. 1, z zastrzeżeniem ust. 4.", "§54/ust3",
        "regulamin-studiow",
    )

    assert targets(found) == [(None, "§31/ust1"), (None, "§54/ust4")]
    assert found[0].keyword == "wzoru"


def test_statute_reference_with_point_range():
    found = refs.extract(
        "z wyłączeniem prawa do świadczeń, o których mowa w art. 86 ust. 1 pkt 1-4 ustawy.", "§9/ust2",
        "regulamin-studiow",
    )

    assert targets(found) == [("ustawa-pswin", "art86/ust1")]


def test_other_acts_and_attachment_prefix():
    found = refs.extract(
        "zgodnie z § 46 Statutu oraz § 2 ust. 1 rozporządzenia, a także § 3", "zal3/§2/ust1", "regulamin-swiadczen"
    )

    assert targets(found) == [("statut", "§46"), ("inny", "§2/ust1"), (None, "zal3/§3")]


def test_article_references_inside_the_act_itself():
    found = refs.extract(
        "Przepisy ust. 2–4 stosuje się do zmiany regulaminu, o którym mowa w art. 28.", "art75/ust5", "ustawa-pswin"
    )

    assert targets(found) == [(None, "art28"), (None, "art75/ust2")]


def test_keyword_check_detects_reference_without_the_concept():
    # § 54 ust. 3 Regulaminu studiów odsyła do „wzoru określonego w § 30 ust. 1”, a tam jest skala ocen.
    assert not refs.keyword_present("wzoru", "1. Na Uczelni jest stosowana następująca skala ocen")
    assert refs.keyword_present("wzoru", "1. Średnia ocen jest obliczana zgodnie z wzorem:")
    assert refs.keyword_present("wzoru", "Wzór dyplomu określa załącznik.")


def test_definitions_and_cohort_notes():
    text = (
        "1. Regulamin studiów, zwany dalej „Regulaminem”, określa organizację studiów.\n"
        "1) uczelni – należy przez to rozumieć Politechnikę Rzeszowską;"
    )

    assert [term for term, _ in refs.definitions(text)] == ["Regulaminem", "uczelni"]
    assert refs.cohort_note(
        "Do studentów, którzy rozpoczęli studia przed dniem 1 października 2026 r., stosuje się przepisy dotychczasowe."
    ).startswith("którzy rozpoczęli studia")
    assert refs.cohort_note("Opłaty dla cyklu kształcenia rozpoczynającego się od roku akademickiego 2026/2027.")
    assert refs.cohort_note("Student ma prawo do urlopu od zajęć.") is None


def test_further_ust_of_referenced_paragraph_and_other_statutes():
    found = refs.extract("na zasadach określonych w § 49 ust. 3 i 6 oraz ust. 16 i 19", "§51/ust2", "statut")
    assert targets(found) == [(None, "§49/ust3"), (None, "§49/ust16")]

    # Inne ustawy nie są ustawą Prawo o szkolnictwie wyższym i nauce.
    found = refs.extract("w art. 18 ustawy o podatku rolnym oraz art. 86 ustawy o szkolnictwie wyższym i nauce",
                         "zal23/fragment1", "regulamin-swiadczen")
    assert targets(found) == [("inny", "art18"), ("ustawa-pswin", "art86")]


def test_act_name_after_enumeration_applies_to_the_first_reference():
    found = refs.extract("o którym mowa w art. 77 ust. 2 i ust. 5 ustawy", "§51/ust2", "statut")
    assert targets(found) == [("ustawa-pswin", "art77/ust2"), ("ustawa-pswin", "art77/ust5")]

    found = refs.extract("zgodnie z § 46 ust. 2, 3 rozporządzenia oraz art. 77 ust. 2 oraz art. 79 ustawy", "§1",
                         "regulamin-studiow")
    assert targets(found) == [("inny", "§46/ust2"), ("ustawa-pswin", "art77/ust2"), ("ustawa-pswin", "art79")]
