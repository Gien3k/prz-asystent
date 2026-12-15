"""Dopasowania pomocnicze rozmowy: literówki w nazwie kierunku, scalanie numeracji rzymskiej i arabskiej w kartach
prowadzących, numeracja listy w tekście odpowiedzi (kontrola liczb)."""

from __future__ import annotations

from prz_asystent.answering.people import _arabic, course_key
from prz_asystent.programs.match import _distance, _fuzzy_mention, _near


def test_literowki_w_nazwie_kierunku() -> None:
    assert _distance("inforamt", "informat") == 1  # przestawienie liter
    assert _near("inforamtyka", "informat")
    assert _near("budownitwa", "budowni")
    assert not _near("informacji", "kosmonaut")
    assert _fuzzy_mention("Informatyka", "chłopak studiuje na kierunku inforamtyka")
    # Bez wyraźnej wskazówki (kierunek, osoba, „studiuję”) — bez dopasowania z literówką.
    assert not _fuzzy_mention("Informatyka", "czekam na informację o stypendium")


def test_numeracja_rzymska_i_warianty_scalone() -> None:
    assert course_key("Sieci komputerowe II") == course_key("Sieci komputerowe 2")
    assert course_key("Sieci komputerowe II (T)") == course_key("Sieci komputerowe 2")
    assert course_key("Pracownia problemowa II") == course_key("pracownia problemowa 2")
    assert course_key("Sieci komputerowe 1") != course_key("Sieci komputerowe 2")
    assert _arabic("Bezpieczeństwo sieci komputerowych I") == "Bezpieczeństwo sieci komputerowych 1"


def test_numeracja_listy_z_nawiasem_nie_jest_liczba() -> None:
    from prz_asystent.answering.checks import numbers, without_list_numbers

    text = "Przedmioty: " + ", ".join(f"{number}) Przedmiot {chr(64 + number)}" for number in range(1, 12)) + \
        ". Razem 30 ECTS."
    assert numbers(without_list_numbers(text)) == {"30"}
