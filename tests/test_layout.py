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
