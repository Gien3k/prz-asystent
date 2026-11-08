from datetime import date

from prz_asystent.corpus.inventory import Document
from prz_asystent.structure.parser import Chunk
from prz_asystent.versions.store import Store, compare, work_versions, write


def document(name: str, role: str, **fields) -> Document:
    return Document(id=f"w/{name}", work="w", source="bip", origin="/strona", role=role, filename=f"{name}.pdf",
                    path=f"{name}.pdf", text_layer=True, pages=10, **fields)


def chunk(unit: str, text: str) -> Chunk:
    return Chunk(id=unit, segment=unit.split("/")[0] if unit.startswith("zal") else "", unit=unit, path=[],
                 text=text, page=1)


TEXTS = {
    "w/baza": [chunk("§1/ust1", "1. Stare brzmienie."), chunk("§2", "Bez zmian."), chunk("zal13/fragment1", "Stare kryteria.")],
    "w/tj": [chunk("§1/ust1", "1. Nowe brzmienie według wzoru określonego w § 2."), chunk("§2", "Bez zmian."),
             chunk("zal13/fragment1", "Stare kryteria.")],
    "w/czasowa": [chunk("§1", "W § 1 ust. 1 dodaje się zdanie.")],
    "w/zmiana": [chunk("§1", "Ogłasza się tekst jednolity.")],
    "w/kryteria": [chunk("fragment1", "Nowe kryteria od października.")],
}
DOCS = [
    document("baza", "akt_bazowy", act_kind="uchwała", act_number="1/2019", effective_from=date(2019, 10, 1)),
    document("czasowa", "zmiana", act_kind="uchwała", act_number="2/2020", effective_from=date(2020, 3, 1),
             effective_until=date(2020, 9, 30)),
    document("zmiana", "zmiana", act_kind="uchwała", act_number="3/2021", effective_from=date(2021, 5, 1),
             applies_from=date(2021, 10, 1)),
    document("tj", "tekst_jednolity", act_number="3/2021"),
    document("kryteria", "zalacznik", labels=["Załącznik nr 13", "Kryteria (obowiązuje od 1 października 2026 r.)"],
             label_valid_from=date(2026, 10, 1)),
]


def build(tmp_path):
    versions = work_versions("w", {}, DOCS, lambda d: TEXTS[d.id], date(2019, 10, 1))
    write(tmp_path / "test.sqlite", DOCS, {"w": versions})
    return versions, Store(tmp_path / "test.sqlite")


def test_states_mark_temporary_change_as_approximate_until_it_ends(tmp_path):
    versions, _ = build(tmp_path)

    summary = [(s.start, s.source, s.approximate, s.pending) for s in versions.states]
    assert summary == [
        (date(2019, 10, 1), "w/baza", False, []),
        (date(2020, 3, 1), "w/baza", True, ["Uchwała nr 2/2020"]),
        (date(2020, 10, 1), "w/baza", False, []),  # przepis czasowy się skończył: znów dokładnie
        (date(2021, 10, 1), "w/tj", False, []),
    ]


def test_wording_at_a_given_day_and_history(tmp_path):
    _, store = build(tmp_path)

    assert [row["text"] for row in store.at("w", date(2020, 5, 1), "§1/ust1")] == ["1. Stare brzmienie."]
    assert [row["text"] for row in store.at("w", date(2024, 5, 1), "§1/ust1")] == [
        "1. Nowe brzmienie według wzoru określonego w § 2."
    ]
    history = store.history("w", "§1/ust1")
    assert [(row["valid_from"], row["valid_to"]) for row in history] == [("2019-10-01", "2021-10-01"),
                                                                         ("2021-10-01", None)]


def test_amending_acts_are_kept_as_separate_text(tmp_path):
    _, store = build(tmp_path)

    acts = store.db.execute("SELECT unit, kind FROM provisions WHERE kind = 'akt' ORDER BY unit").fetchall()
    assert [tuple(row) for row in acts] == [("akt:2-2020/§1", "akt"), ("akt:3-2021/§1", "akt")]


def test_attachment_with_validity_replaces_the_one_from_consolidated_text(tmp_path):
    _, store = build(tmp_path)

    assert [row["text"] for row in store.at("w", date(2026, 9, 30), "zal13")] == ["Stare kryteria."]
    assert [row["text"] for row in store.at("w", date(2026, 10, 1), "zal13")] == ["Nowe kryteria od października."]


def test_compare_detects_changes_and_renumbering():
    old = {
        "§1": "Pierwszy przepis bez zmian.",
        "§2": "Przepis o urlopie od zajęć udzielanym przez dziekana na wniosek studenta.",
        "§3": "Stare brzmienie przepisu o opłatach za powtarzanie zajęć.",
        "§5": "Przepis o praktykach studenckich w wymiarze czterech tygodni.",
    }
    new = {
        "§1": "Pierwszy przepis bez zmian.",
        "§3": "Przepis o urlopie od zajęć udzielanym przez dziekana na wniosek studenta.",
        "§4": "Zupełnie nowy przepis o legitymacjach.",
        "§5": "Przepis o praktykach studenckich w wymiarze sześciu tygodni.",
    }

    result = compare(old, new)

    assert result.unchanged == 1
    assert result.changed == ["§5"]
    assert result.moved == [("§2", "§3")]  # treść § 2 przeszła pod numer § 3
    assert result.added == ["§4"]
    assert result.removed == ["§3"]  # dawnej treści § 3 nie ma już nigdzie


def test_reference_to_provision_without_the_concept_is_suspicious(tmp_path):
    _, store = build(tmp_path)

    row = store.at("w", date(2024, 5, 1), "§1/ust1")[0]
    refs = store.refs(row["id"])
    assert [(ref["target_unit"], ref["resolved"]) for ref in refs] == [("§2", 1)]
    assert "wzoru" in refs[0]["suspicious"]


def test_effective_dates_from_margin_notes_of_consolidated_text():
    from prz_asystent.versions.changes import date_for, effective_dates, parse_note

    assert parse_note("Nowe brzmienia ust. 2 i 2a w art. 77 wejdą w życie z dn. 1.01.2027 r. (Dz. U. poz. 2005).") == (
        ["art77/ust2", "art77/ust2a"], date(2027, 1, 1))
    assert parse_note("Dodane ust. 2b– 2f w art. 77 wejdą w życie z dn. 1.01.2027 r.")[0] == [
        "art77/ust2b", "art77/ust2c", "art77/ust2d", "art77/ust2e", "art77/ust2f"]
    assert parse_note("Dodany ust. 4b w art. 74 wejdzie w życie z dniem określonym w komunikacie, o którym mowa "
                      "w art. 81 ust. 1 ustawy") == (["art74/ust4b"], None)
    assert parse_note("Nowe brzmienie pkt 3 w ust. 1 oraz nowe brzmienie ust. 2 w art. 431 wejdą w życie z dn. "
                      "1.01.2027 r.")[0] == ["art431/ust1", "art431/ust2"]
    dates = effective_dates(["Nowe brzmienie art. 179 wejdzie w życie z dn. 1.01.2027 r. (Dz. U. poz. 1837)."])
    assert date_for("art179@po_zmianie/ust1", dates) == date(2027, 1, 1)
    assert date_for("art17/ust1", dates) is None


def test_effective_date_from_footnote_of_consolidated_text():
    from prz_asystent.versions.changes import footnote_date

    assert footnote_date("W brzmieniu ustalonym przez art. 12 pkt 2 lit. a ustawy, o której mowa w odnośniku 7; "
                         "wejdzie w życie z dniem 1 stycznia 2027 r.") == date(2027, 1, 1)
    assert footnote_date("Dodany przez art. 1 pkt 3 ustawy z dnia 7 lipca 2023 r. (Dz. U. poz. 1672).") is None


def test_provisions_of_adopting_resolution_survive_consolidated_text():
    texts = {
        "w/baza": [chunk("akt/§2/ust1", "1. Studenci z rocznika 2018/2019 kontynuują studia na dotychczasowych zasadach."),
                   chunk("§1/ust1", "1. Stare brzmienie.")],
        "w/tj": [chunk("§1/ust1", "1. Nowe brzmienie.")],
        "w/zmiana": [chunk("§1", "Ogłasza się tekst jednolity.")],
    }
    docs = [DOCS[0], DOCS[2], DOCS[3]]

    versions = work_versions("w", {}, docs, lambda d: texts[d.id], date(2019, 10, 1))
    transitional = [row for row in versions.rows if row.unit == "akt/§2/ust1"]

    assert len(transitional) == 1 and transitional[0].valid_to is None and transitional[0].document == "w/baza"


def test_amendment_points_enter_into_force_on_their_own_days():
    texts = {"w/baza": [chunk("§1/ust1", "1. Stare brzmienie."), chunk("§2", "Bez zmian.")]}
    act = """§ 1
W Regulaminie wprowadza się następujące zmiany:
1) w § 1 ust. 1 otrzymuje brzmienie: „1. Nowe od marca.”;
2) § 2 otrzymuje brzmienie: „§ 2
Nowe od października.”.
§ 2
Uchwała wchodzi w życie z dniem podjęcia, z wyjątkiem § 1 pkt 2, który wchodzi w życie z dniem 1 października 2020 r.
"""
    docs = [DOCS[0], document("etapy", "zmiana", act_kind="uchwała", act_number="7/2020",
                              effective_from=date(2020, 3, 1))]

    versions = work_versions("w", {}, docs, lambda d: texts.get(d.id, []), date(2019, 10, 1), lambda d: act)
    rows = {(row.unit, row.valid_from): row.text for row in versions.rows}

    assert rows[("§1/ust1", date(2020, 3, 1))] == "1. Nowe od marca."
    assert rows[("§2", date(2020, 10, 1))] == "Nowe od października." and ("§2", date(2020, 3, 1)) not in rows
    assert [state.start for state in versions.states] == [date(2019, 10, 1), date(2020, 3, 1), date(2020, 10, 1)]


def test_change_not_confirmed_by_next_consolidated_text_is_rolled_back():
    texts = {"w/baza": [chunk("§1/ust1", "1. Stare brzmienie."), chunk("§2", "Bez zmian.")],
             "w/tj": [chunk("§1/ust1", "1. Stare brzmienie."), chunk("§2", "Zmienione przez uchwałę 4/2020.")],
             "w/zmiana": [chunk("§1", "Ogłasza się tekst jednolity.")]}
    act = """§ 1
W Regulaminie wprowadza się następujące zmiany:
1) w § 1 ust. 1 otrzymuje brzmienie: „1. Brzmienie, którego termin przesunięto.”;
2) § 2 otrzymuje brzmienie: „§ 2
Zmienione przez uchwałę 4/2020.”.
§ 2
Uchwała wchodzi w życie z dniem podjęcia.
"""
    docs = [DOCS[0], document("odroczona", "zmiana", act_kind="uchwała", act_number="4/2020",
                              effective_from=date(2020, 3, 1)), DOCS[2], DOCS[3]]

    versions = work_versions("w", {}, docs, lambda d: texts.get(d.id, []), date(2019, 10, 1), lambda d: act)
    texts_of_first = [row.text for row in versions.rows if row.unit == "§1/ust1"]

    assert "1. Brzmienie, którego termin przesunięto." not in texts_of_first
    assert any(row.unit == "§2" and row.valid_from == date(2020, 3, 1) for row in versions.rows)
    assert any("wycofano niepotwierdzone zmiany (przepisów: 1)" in line for line in versions.checks)


def test_retroactive_acts_issued_after_consolidated_text_are_applied_on_top_of_it():
    # Jak Dz.U. 2022 poz. 583 i 682: oba z mocą od 24 lutego, wydane po obwieszczeniu tekstu jednolitego z 3 marca;
    # późniejszy skreśla wyraz dodany przez wcześniejszy.
    texts = {"w/baza": [chunk("§1/ust1", "1. Stare brzmienie."), chunk("§2", "Bez zmian.")],
             "w/tj2021": [chunk("§1/ust1", "1. Stare brzmienie."), chunk("§2", "Zmienione przed tekstem.")]}
    acts = {"w/pomoc": "§ 1\nW Regulaminie wprowadza się następujące zmiany:\n"
                       "1) w § 1 ust. 1 otrzymuje brzmienie: „1. Brzmienie bezpośrednio z mocą wsteczną.”.\n§ 2",
            "w/poprawka": "§ 1\nW Regulaminie wprowadza się następujące zmiany:\n"
                          "1) w § 1 ust. 1 skreśla się wyraz „bezpośrednio”.\n§ 2"}
    docs = [DOCS[0],
            document("poprawka", "zmiana", act_kind="uchwała", act_number="9/2021", act_date=date(2021, 3, 23),
                     effective_from=date(2021, 2, 24)),
            document("pomoc", "zmiana", act_kind="uchwała", act_number="8/2021", act_date=date(2021, 3, 12),
                     effective_from=date(2021, 2, 24)),
            document("tj2021", "tekst_jednolity", act_date=date(2021, 3, 3))]

    versions = work_versions("w", {}, docs, lambda d: texts.get(d.id, []), date(2019, 10, 1), lambda d: acts[d.id])
    first = sorted((row.valid_from, row.valid_to, row.text) for row in versions.rows if row.unit == "§1/ust1")

    assert first == [(date(2019, 10, 1), date(2021, 2, 24), "1. Stare brzmienie."),
                     (date(2021, 2, 24), None, "1. Brzmienie z mocą wsteczną.")]
    assert not versions.problems and not any("wycofano" in line for line in versions.checks)


def test_points_entering_into_force_before_the_act_or_on_an_announced_day():
    texts = {"w/baza": [chunk("§1/ust1", "1. Stare brzmienie."), chunk("§2", "Bez zmian."), chunk("§3", "Trzeci.")]}
    act = """§ 1
W Regulaminie wprowadza się następujące zmiany:
1) w § 1 ust. 1 otrzymuje brzmienie: „1. Nowe od lutego.”;
2) § 2 otrzymuje brzmienie: „§ 2
Nowe od marca.”;
3) § 3 otrzymuje brzmienie: „§ 3
Dopiero po komunikacie.”.
§ 2
Uchwała wchodzi w życie z dniem 1 marca 2020 r., z wyjątkiem: 1) § 1 pkt 1, który wchodzi w życie z dniem 1 lutego
2020 r.; 2) § 1 pkt 3, który wchodzi w życie z dniem określonym w komunikacie Rektora.
"""
    docs = [DOCS[0], document("etapy", "zmiana", act_kind="uchwała", act_number="7/2020",
                              effective_from=date(2020, 3, 1))]

    versions = work_versions("w", {}, docs, lambda d: texts.get(d.id, []), date(2019, 10, 1), lambda d: act)
    rows = {(row.unit, row.valid_from): row.text for row in versions.rows}

    assert rows[("§1/ust1", date(2020, 2, 1))] == "1. Nowe od lutego."
    assert rows[("§2", date(2020, 3, 1))] == "Nowe od marca." and ("§2", date(2020, 2, 1)) not in rows
    assert "Dopiero po komunikacie." not in rows.values()
    assert versions.states[-1].approximate and versions.states[-1].scope == ["§3"]


def test_undated_attachment_is_left_out_of_the_database(tmp_path, capsys):
    undated = document("bez_daty", "zalacznik", labels=["Załącznik nr 3"])
    texts = {**TEXTS, "w/bez_daty": [chunk("§1/ust1", "1. Dochód ustala się…")]}
    docs = [*DOCS, undated]
    versions = work_versions("w", {}, docs, lambda d: texts[d.id], date(2019, 10, 1))
    assert any(row.valid_from is None for row in versions.rows)

    write(tmp_path / "test.sqlite", docs, {"w": versions})

    store = Store(tmp_path / "test.sqlite")
    assert store.db.execute("SELECT COUNT(*) FROM provisions WHERE valid_from IS NULL").fetchone()[0] == 0
    assert "w/bez_daty" in capsys.readouterr().out


def test_rules_with_a_period_stay_in_force_until_the_next_ones():
    docs = [document("nabor_2025", "zalacznik", labels=["Zasady rekrutacji (rekrutacja na rok 2025/2026)"],
                     label_valid_from=date(2025, 1, 30), label_valid_to=date(2025, 9, 30)),
            document("nabor_2026", "zalacznik", labels=["Zasady rekrutacji (rekrutacja na rok 2026/2027)"],
                     label_valid_from=date(2026, 1, 29), label_valid_to=date(2026, 9, 30))]
    texts = {"w/nabor_2025": [chunk("§1", "Zasady 2025.")], "w/nabor_2026": [chunk("§1", "Zasady 2026.")]}

    rows = work_versions("w", {"until_next": True}, docs, lambda d: texts[d.id], date(2019, 10, 1)).rows

    periods = sorted((row.text, row.valid_from, row.valid_to) for row in rows)
    assert periods == [("Zasady 2025.", date(2025, 1, 30), date(2026, 1, 29)), ("Zasady 2026.", date(2026, 1, 29), None)]


def test_attachment_from_separate_file_and_manual_changes_of_an_amending_act():
    texts = {"w/baza": [chunk("§1/ust1", "1. Zasady określa załącznik nr 24."),
                        chunk("zal24/§1", "Stare zasady przyznawania miejsc."),
                        chunk("zal2/fragment1", "a) stawka wynosi 1,1 kws. Przy czym współczynnik 1,1 ustalono. b) Opłata.")],
             "w/zmiana39": [chunk("zal/fragment1", "Otrzymują: wszystkie jednostki.")],
             "w/zasady": [chunk("§1", "Nowe zasady przyznawania miejsc."),
                          chunk("§2/ust1", "1. Kolejność według dochodu." + " Pierwszeństwo mają studenci z daleka." * 8)],
             "w/zmiana36": []}
    acts = {"w/zmiana39": "§ 1\nW zarządzeniu nr 1/2019 zmianie ulega załącznik nr 24 do Regulaminu i otrzymuje brzmienie "
                          "określone w załączniku do niniejszego zarządzenia.\n§ 2\nWchodzi w życie z dniem podpisania.",
            "w/zmiana36": "§ 1\nW zarządzeniu wprowadza się następujące zmiany:\n1) w pkt 1 ppkt 3) załącznika nr 2 "
                          "do zarządzenia litera a) otrzymuje brzmienie: „a) stawka wynosi kws / t”.\n§ 2\n"}
    docs = [DOCS[0],
            document("zmiana39", "zmiana", act_kind="zarządzenie", act_number="39/2026", effective_from=date(2026, 5, 20)),
            document("zasady", "zalacznik", labels=["Zasady przyznawania miejsc"], act_number="39/2026"),
            document("zmiana36", "zmiana", act_kind="zarządzenie", act_number="36/2024", effective_from=date(2024, 5, 13))]
    manual = {"w/zmiana36": {"punkty": [1], "zmiany": [{
        "przepis": "zal2/fragment1", "bylo": "a) stawka wynosi 1,1 kws. Przy czym\n współczynnik 1,1 ustalono.",
        "jest": "a) stawka wynosi kws / t"}]}}

    versions = work_versions("w", {}, docs, lambda d: texts[d.id], date(2019, 10, 1), lambda d: acts[d.id], manual)
    current = {row.unit: row.text for row in versions.rows if row.valid_to is None and row.kind == "przepis"}

    # Osobny plik załącznika zarządzenia 39/2026 to nowe brzmienie załącznika nr 24, a nie dodatkowy „plik:…”.
    assert current["zal24/§1"] == "Nowe zasady przyznawania miejsc." and "zal24/§2/ust1" in current
    assert not any(unit.startswith("plik:") for unit in current) and versions.attachments_used == {"w/zasady"}
    assert current["zal2/fragment1"] == "a) stawka wynosi kws / t b) Opłata."
    assert not versions.states[-1].approximate and not versions.problems


def test_footnote_date_of_the_provision_and_of_referenced_act():
    from prz_asystent.versions.changes import footnote_date

    notes = {"8": "Dodany przez art. 145 pkt 1 ustawy z dnia 23 stycznia 2026 r. o zawodzie psychologa (Dz. U. poz. 187), "
                  "która wejdzie w życie z dniem 19 maja 2028 r.; wejdzie w życie z dniem 19 lutego 2027 r.",
             "26": "W brzmieniu ustalonym przez art. 82 pkt 1 ustawy z dnia 11 czerwca 2026 r. (Dz. U. poz. 912), która "
                   "weszła w życie z dniem 31 lipca 2026 r.",
             "27": "W brzmieniu ustalonym przez art. 82 pkt 2 ustawy, o której mowa w odnośniku 26.",
             "5": "W brzmieniu ustalonym przez art. 10 ustawy (Dz. U. poz. 622), która weszła w życie z dniem 1 czerwca "
                  "2025 r.; wszedł w życie z dniem 1 lipca 2025 r."}

    assert footnote_date(notes["8"], notes) == date(2027, 2, 19)  # data punktu, nie całej ustawy
    assert footnote_date(notes["5"]) == date(2025, 7, 1)
    assert footnote_date(notes["27"], notes) == date(2026, 7, 31)  # z ustawy z odnośnika 26
    assert footnote_date(notes["27"]) is None
