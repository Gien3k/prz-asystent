from datetime import date

from prz_asystent.answering.prompt import card_titles
from prz_asystent.api.layout import layout
from prz_asystent.api.views import answer_rows, highlight, highlights, reflow
from prz_asystent.retrieval.catalog import Entry

FEES = """Opłaty za usługi edukacyjne związane z kształceniem na studiach niestacjonarnych
(opłata za semestr w zł)
Kierunek Poziom studiów
studia I stopnia studia II stopnia
Wydział Budownictwa, Inżynierii Środowiska i Architektury
Budownictwo 3470 2910
Geodezja i planowanie
przestrzenne 3510 3090
Wydział Chemiczny
Biotechnologia - 3590
Wydział Elektrotechniki i Informatyki
Informatyka 3870 3640"""


def blocks(text: str, quote: str | None = None) -> list[dict]:
    return layout(text, highlights(text, quote) if quote else None, reflow, highlight)


def test_fee_table_gets_columns_groups_joined_names_and_marked_row():
    intro, table = blocks(FEES, "Informatyka 3870 3640")

    assert intro == {"typ": "tekst", "zaznaczenia": [], "tekst": "Opłaty za usługi edukacyjne związane z kształceniem "
                     "na studiach niestacjonarnych (opłata za semestr w zł)\nKierunek Poziom studiów"}
    assert table["kolumny"] == ["", "studia I stopnia", "studia II stopnia"]
    rows = [row.get("grupa") or row["komorki"] for row in table["wiersze"]]
    assert rows == ["Wydział Budownictwa, Inżynierii Środowiska i Architektury", ["Budownictwo", "3470", "2910"],
                    ["Geodezja i planowanie przestrzenne", "3510", "3090"], "Wydział Chemiczny",
                    ["Biotechnologia", "-", "3590"], "Wydział Elektrotechniki i Informatyki",
                    ["Informatyka", "3870", "3640"]]
    assert [row["zaznaczony"] for row in table["wiersze"]] == [False] * 6 + [True]

    # Cytat sklejony przez model z tytułu i jednego wiersza: zaznaczone są oba miejsca.
    title, table = blocks(FEES, "Opłaty za usługi edukacyjne związane z kształceniem na studiach niestacjonarnych "
                                "(opłata za semestr w zł) Wydział Elektrotechniki i Informatyki Informatyka 3870 3640")
    assert title["tekst"][slice(*title["zaznaczenia"][0])].startswith("Opłaty za usługi")
    assert [row["zaznaczony"] for row in table["wiersze"]] == [False] * 5 + [True, True]


def test_web_table_rows_lose_repeated_column_names_and_prose_stays_paragraphs():
    text = ("Ryczałt na podróż:\nodległość | Ryczałt green travel | standardowa\n"
            "od 10 do 99 km | green travel: 56 € | standardowa: 28 €\n"
            "od 500 do 1999 km | green travel: 417 € | standardowa: 309 €")
    intro, table = blocks(text, "417 €")
    assert intro["tekst"] == "Ryczałt na podróż:"
    assert table["kolumny"] == ["odległość", "Ryczałt green travel", "standardowa"]
    assert table["wiersze"][1] == {"komorki": ["od 500 do 1999 km", "417 €", "309 €"], "zaznaczony": True}

    # Fragment zaczyna się w środku tabeli: nazwy kolumn z wartości, bez wiersza danych w nagłówku.
    middle = ("od 100 do 499 km | green travel: 285 € | standardowa: 211 €\n"
              "od 500 do 1999 km | green travel: 417 € | standardowa: 309 €")
    (table,) = blocks(middle)
    assert table["kolumny"] == ["", "green travel", "standardowa"]
    assert [row["komorki"][1] for row in table["wiersze"]] == ["285 €", "417 €"]

    prose = "8. Student może otrzymać urlop nieuwarunkowany na okres nie dłuższy niż rok.\nUrlop udziela się raz w 2026"
    (only,) = blocks(prose, "urlop nieuwarunkowany")
    assert only["typ"] == "tekst" and only["tekst"][slice(*only["zaznaczenia"][0])] == "urlop nieuwarunkowany"


def attachment(text: str, unit: str = "zal1/fragment1",
               document_title: str = "Zarządzenie nr 44/2024 Rektora Politechniki Rzeszowskiej") -> Entry:
    return Entry(1, "wysokosc-oplat", unit, unit.replace("/", " ").replace("fragment", "fragment "), (), text,
                 "doc", document_title, date(2024, 10, 1), None, "", "przepis", None, None)


def test_attachment_cards_named_by_their_own_title_and_act():
    assert card_titles(attachment(FEES), "Wysokość opłat") == (
        "Załącznik nr 1: Opłaty za usługi edukacyjne związane z kształceniem na studiach niestacjonarnych",
        "Wysokość opłat, zarządzenie nr 44/2024")
    letterhead = ("Załącznik nr 1 do zarządzenia nr 85/2025\nRektora PRz z dnia 20 października 2025 r.\n"
                  "KRYTERIA\nOCENY MERYTORYCZNEJ WNIOSKÓW\n1. Średnia ocen")
    assert card_titles(attachment(letterhead), "Regulamin świadczeń")[0] == (
        "Załącznik nr 1: Kryteria oceny merytorycznej wniosków")
    form = "studentów Politechniki Rzeszowskiej z dnia\nRzeszów, ………………\nimię nazwisko ………"
    assert card_titles(attachment(form, document_title="Regulamin"), "Regulamin świadczeń") == (
        "Załącznik nr 1", "Regulamin świadczeń")
    assert card_titles(attachment(FEES, unit="zal1/fragment2"), "Wysokość opłat")[0] == "Załącznik nr 1"


def test_answer_amount_picks_the_table_row_instead_of_a_cut_quote():
    # Cytat z modelu: tytuł tabeli i ucięty nagłówek wydziału — wyszukany w tekście zaznaczał pierwszy wydział.
    quote = ("Opłaty za usługi edukacyjne związane z kształceniem na studiach niestacjonarnych (opłata za semestr w zł) "
             "Kierunek Poziom studiów studia I stopnia studia II stopnia Wydział Elektrotechniki i Informaty")
    intro, table = blocks(FEES, quote)
    assert table["wiersze"][0]["zaznaczony"]  # „Wydział Budownictwa…”: tak było

    answer = ("Ile kosztuje semestr zaocznej informatyki pierwszego stopnia dla rocznika 2025/2026?\n"
              "Opłata za semestr dla rocznika 2025/2026 wynosi 3870 zł [1].")
    answer_rows([intro, table], answer)
    marked = [row.get("grupa") or row["komorki"][0] for row in table["wiersze"] if row["zaznaczony"]]
    assert marked == ["Wydział Elektrotechniki i Informatyki", "Informatyka"] and intro["zaznaczenia"] == []

    # Kwota w kilku wierszach: decyduje nazwa z pytania; bez kwoty z jednostką zostaje zaznaczenie z cytatu.
    twice = FEES + "\nWydział Zarządzania\nZarządzanie 3870 3140"
    _, table = blocks(twice, quote)
    answer_rows([table], "Ile kosztuje zarządzanie zaocznie?\nSemestr kosztuje 3870 zł.")
    assert [row.get("grupa") or row["komorki"][0] for row in table["wiersze"] if row["zaznaczony"]] == [
        "Wydział Zarządzania", "Zarządzanie"]
    _, table = blocks(FEES, quote)
    answer_rows([table], "Ile kosztuje informatyka?\nTo opłata z § 3870.")
    assert table["wiersze"][0]["zaznaczony"]


def test_card_preview_shows_marked_row_with_its_group_and_one_neighbour():
    from prz_asystent.api.views import card_preview, table_preview

    text = FEES.replace("Informatyka 3870 3640", "Elektrotechnika 3750 4020\nInformatyka 3870 3640\nMechatronika 3600 -")
    intro, table = blocks(text)
    answer_rows([intro, table], "Ile kosztuje informatyka zaocznie?\nSemestr informatyki kosztuje 3870 zł [1].")
    preview = table_preview([intro, table])
    assert preview == {"kolumny": ["", "studia I stopnia", "studia II stopnia"], "wiersze": [
        {"grupa": "Wydział Elektrotechniki i Informatyki"},
        {"komorki": ["Elektrotechnika", "3750", "4020"], "zaznaczony": False},
        {"komorki": ["Informatyka", "3870", "3640"], "zaznaczony": True}]}
    # Tabela bez zaznaczonego wiersza: bez wycinka (karta zostaje zwarta, bez cytatu).
    assert table_preview(blocks(text)) is None
    card = {"bloki": blocks(text), "tekst": text, "cytat": "Wydział Chemiczny", "zaznaczenie": highlight(text, "Wydział Chemiczny")}
    assert card_preview(card) == {"tabela_podglad": None}

    # Tabela ze strony WWW („ | ”): nazwy kolumn z pierwszej linii, sąsiad przed zaznaczonym wierszem.
    web = ("Odległość | Ryczałt green travel | Ryczałt standardowy\n"
           "od 100 do 499 km | green travel: 285 € | standardowy: 211 €\n"
           "od 500 do 1999 km | green travel: 417 € | standardowy: 309 €\n"
           "od 2000 do 2999 km | green travel: 535 € | standardowy: 395 €")
    (pipe,) = blocks(web, "od 500 do 1999 km | green travel: 417 €")
    assert table_preview([pipe])["wiersze"] == [
        {"komorki": ["od 100 do 499 km", "285 €", "211 €"], "zaznaczony": False},
        {"komorki": ["od 500 do 1999 km", "417 €", "309 €"], "zaznaczony": True}]


def test_card_without_table_has_no_quote_preview():
    """Karta przepisu bez tabeli jest zwarta: oznaczenie i dokument, bez cytatu (treść w panelu po kliknięciu)."""
    from prz_asystent.api.views import card_preview

    text = ("8. Student, który zaliczył co najmniej pierwszy rok studiów na studiach pierwszego stopnia, może otrzymać "
            "urlop nieuwarunkowany, o którym mowa w ust. 1 pkt 4, na okres nie dłuższy niż rok. Urlopu udziela dziekan.")
    quote = "może otrzymać urlop nieuwarunkowany"
    card = {"bloki": blocks(text), "tekst": text, "cytat": quote, "zaznaczenie": highlight(text, quote)}
    assert card_preview(card) == {"tabela_podglad": None}


# Tabela z 2019 r. tak, jak wychodzi z PDF: nazwa złamana na trzy linie, potem same wartości („– - - - 2564”), a reszta
# tabeli — kilka wydziałów — w jednej linii.
OLD_FEES = """Opłaty za usługi edukacyjne (opłata za semestr w zł)
Wydział Budownictwa, Inżynierii Środowiska i Architektury
Architektura 3236 3236 2914 2775 2914
Budownictwo 2870 3236 2564 2298 2914
Ochrona środowiska - - - 2298 -
Wydział Budowy Maszyn i Lotnictwa
Inżynieria
materiałowa 2808 2808 2564 2220 2564
Inżynieria
mechaniczna dla
przemysłu lotniczego
– - - - 2564 Lotnictwo i kosmonautyka 2808 2808 2564 2220 2564 Wydział Chemiczny Biogospodarka 3300 - - - - \
Biotechnologia 3663 4026 3381 2890 3728 Wydział Mechaniczno-Technologiczny w Stalowej Woli Mechanika i budowa maszyn \
2686 3175 2564 - -"""


def test_table_rows_with_broken_names_values_only_and_run_on_line():
    (title, table) = blocks(OLD_FEES)
    assert title["typ"] == "tekst" and table["typ"] == "tabela"
    assert [row.get("grupa") or row["komorki"] for row in table["wiersze"]] == [
        "Wydział Budownictwa, Inżynierii Środowiska i Architektury",
        ["Architektura", "3236", "3236", "2914", "2775", "2914"],
        ["Budownictwo", "2870", "3236", "2564", "2298", "2914"],
        ["Ochrona środowiska", "-", "-", "-", "2298", "-"],
        "Wydział Budowy Maszyn i Lotnictwa",
        ["Inżynieria materiałowa", "2808", "2808", "2564", "2220", "2564"],
        ["Inżynieria mechaniczna dla przemysłu lotniczego", "–", "-", "-", "-", "2564"],
        ["Lotnictwo i kosmonautyka", "2808", "2808", "2564", "2220", "2564"],
        "Wydział Chemiczny",
        ["Biogospodarka", "3300", "-", "-", "-", "-"],
        ["Biotechnologia", "3663", "4026", "3381", "2890", "3728"],
        "Wydział Mechaniczno-Technologiczny w Stalowej Woli",
        ["Mechanika i budowa maszyn", "2686", "3175", "2564", "-", "-"]]
    # Zakres wiersza z linii nad nim (złamana nazwa) — zaznaczenie cytatu trafia w cały wiersz.
    broken = next(row for row in table["wiersze"] if row.get("komorki", [""])[0].startswith("Inżynieria mech"))
    assert broken["zaznaczony"] is False


def test_prose_with_single_numbers_is_not_split_into_rows():
    # Jedna wartość w wierszu (np. „Art. 30062”) — bez rozbijania długich linii przy każdej liczbie.
    prose = ("Zarząd Art. 30062\n§ 1. Zarząd prowadzi sprawy spółki. Art. 30063 § 1. Członek zarządu może być odwołany. "
             "Art. 30064 § 2. Umowa spółki może zawierać inne postanowienia. Art. 30065\nKoniec 2\nInne 3\nDalej 4")
    assert all(block["typ"] == "tekst" or len(block["wiersze"]) < 8 for block in layout(prose))


def test_history_excerpt_keeps_only_the_answered_row_with_its_faculty():
    from prz_asystent.api.views import row_excerpt

    excerpt = row_excerpt(blocks(OLD_FEES), "Mechanika i budowa maszyn")
    assert excerpt["wiersze"] == [{"grupa": "Wydział Mechaniczno-Technologiczny w Stalowej Woli"},
                                  {"komorki": ["Mechanika i budowa maszyn", "2686", "3175", "2564", "-", "-"],
                                   "zaznaczony": True}]
    assert row_excerpt(blocks(OLD_FEES), "Informatyka") == {"kolumny": None, "wiersze": []}  # brak w tym brzmieniu
    assert row_excerpt(blocks("Student może otrzymać urlop."), "Informatyka") is None  # przepis bez tabeli


def test_architecture_only_in_faculty_name_is_not_marked_from_another_row():
    # „Architektura” jest tylko w nazwie wydziału: kwota 3100 zł to Budownictwo, więc tego wiersza nie zaznaczamy.
    fees = FEES.replace("Budownictwo 3470 2910", "Budownictwo 3650 3100")
    marked = answer_rows(blocks(fees), "Ile kosztuje semestr zaocznej architektóry 2 stopień?\nOpłata wynosi 3100 zł [1].")
    assert not any(row.get("zaznaczony") for block in marked if block["typ"] == "tabela" for row in block["wiersze"])
    built = answer_rows(blocks(fees), "Ile kosztuje budownictwo II stopnia?\nOpłata wynosi 3100 zł [1].")
    table = next(block for block in built if block["typ"] == "tabela")
    assert [row.get("komorki", [None])[0] for row in table["wiersze"] if row.get("zaznaczony") and "komorki" in row] \
        == ["Budownictwo"]
