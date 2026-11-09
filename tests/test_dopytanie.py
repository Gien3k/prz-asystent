"""Dopytanie i kontynuacje rozmowy: funkcje bez magazynu studiów (rozpoznanie innej osoby, literówki w nazwie
kierunku, kontynuacje po liście semestru i po pytaniu o prowadzącego, scalanie numeracji rzymskiej i arabskiej)."""

from __future__ import annotations

from prz_asystent.answering.assistant import borrowed_person
from prz_asystent.answering.clarify import Choice, intent_clarification, with_choice
from prz_asystent.answering.people import _arabic, course_key, follow_up_teacher, teacher_phrase
from prz_asystent.answering.studies import (EXAM_TAIL, course_question, follow_up_exams, follow_up_pronoun_course,
                                            nth_course, ordinal_reference)
from prz_asystent.programs.match import _distance, _fuzzy_mention, _near, other_person
from prz_asystent.studia.store import CourseRow


def course(name: str, semester: int = 2) -> CourseRow:
    return CourseRow(semester, name, 30, 15, 0, 15, 0, 2.0, "zaliczenie")


def test_inna_osoba_tylko_ze_slowami_o_studiach() -> None:
    assert other_person("jakie zajęcia ma współlokator z mechaniki i budowy maszyn 2 semestr")
    assert other_person("Jakie zajęcia ma mój wspólokator z budownictwa?")  # literówka
    assert other_person("koleżanka studiuje na informatyce, co ma na 3 semestrze?")
    assert not other_person("Czy dochód męża wlicza się do stypendium socjalnego?")
    assert not other_person("Czy moja siostra może mieszkać ze mną w akademiku?")
    assert not other_person("Jakie są uczelnie partnerskie w programie Erasmus?")


def test_literowki_w_nazwie_kierunku() -> None:
    assert _distance("inforamt", "informat") == 1  # przestawienie liter
    assert _near("inforamtyka", "informat")
    assert _near("budownitwa", "budowni")
    assert not _near("informacji", "kosmonaut")
    assert _fuzzy_mention("Informatyka", "chłopak studiuje na kierunku inforamtyka")
    # Bez wyraźnej wskazówki (kierunek, osoba, „studiuję”) — bez dopasowania z literówką.
    assert not _fuzzy_mention("Informatyka", "czekam na informację o stypendium")


def test_kontynuacja_o_egzaminy_po_liscie_semestru() -> None:
    previous = ["Jakie mam zajęcia na 2. semestrze?"]
    assert follow_up_exams("a z czego mam egzamin?", previous) == "Jakie mam zajęcia na 2. semestrze" + EXAM_TAIL
    assert follow_up_exams("a z czego mam egzamin?", ["Jak zaliczyć bazy danych?"]) is None


def test_przedmiot_z_pozycji_listy() -> None:
    assert ordinal_reference("a kto prowadzi ten trzeci przedmiot?") == 3
    assert ordinal_reference("a drugi z nich?") == 2
    assert ordinal_reference("a ostatni przedmiot?") == -1
    assert ordinal_reference("a w drugim semestrze?") is None
    courses = [course("Analiza danych przemysłowych"), course("Drzewa decyzyjne"), course("Statystyka wielowymiarowa")]
    answer = "Egzaminy: Statystyka wielowymiarowa, Drzewa decyzyjne i Analiza danych przemysłowych."
    assert nth_course(answer, courses, 1).name == "Statystyka wielowymiarowa"  # kolejność z odpowiedzi
    assert nth_course("", courses, 3).name == "Statystyka wielowymiarowa"  # bez wzmianek — kolejność listy
    assert nth_course(answer, courses, -1).name == "Analiza danych przemysłowych"


def test_pytania_o_przedmiot_z_rozmowy() -> None:
    assert course_question("a kto prowadzi ten trzeci przedmiot?", "Drzewa decyzyjne") == \
        "Kto prowadzi przedmiot „Drzewa decyzyjne”?"
    assert course_question("ile zapłacę jak go nie zdam?", "Drzewa decyzyjne", "Informatyka") == \
        "Ile zapłacę za powtarzanie przedmiotu „Drzewa decyzyjne” na kierunku Informatyka?"
    assert follow_up_pronoun_course("ile zapłacę jak go nie zdam i będę powtarzał?",
                                    ["Kto prowadzi przedmiot „Drzewa decyzyjne”?"]) == \
        "Ile zapłacę za powtarzanie przedmiotu „Drzewa decyzyjne”?"


def test_kontynuacje_po_pytaniu_o_prowadzacego() -> None:
    first = "Jakie przedmioty prowadzi dr Kowalik w tym semestrze?"
    assert follow_up_teacher("to tylko tyle nie prowadzi nic więcej?", [first]) == \
        "Jakie przedmioty prowadzi dr Kowalik we wszystkich semestrach?"
    assert follow_up_teacher("a w semestrze letnim co prowadzi?", [first]) == \
        "Jakie przedmioty prowadzi dr Kowalik w semestrze letnim?"
    # „Które z nich…” bez nowego zakresu czasu — zakres z poprzedniego pytania.
    assert follow_up_teacher("a które z nich są u mnie na kierunku?", [first]) == \
        "Jakie przedmioty prowadzi dr Kowalik w tym semestrze na moim kierunku?"
    # Nowy temat (inna osoba, plan zajęć) i pytanie o przedmiot („kto prowadzi…”) to nie kontynuacja.
    assert follow_up_teacher("A jakie ma zajęcia w tym semestrze mój współlokator z mechaniki?", [first]) is None
    assert follow_up_teacher("a kto prowadzi ten trzeci przedmiot?", [first]) is None
    assert teacher_phrase("Jakie zajęcia ma dr inż. Bartosz Trybus?") == "dr inż. Bartosz Trybus"


def test_przepisanie_nie_dokleja_osoby_do_planu_zajec() -> None:
    question = "A jakie ma zajęcia w tym semestrze mój współlokator z mechaniki i budowy maszyn 2 semestr?"
    assert borrowed_person("Jakie zajęcia ma dr Kowalik i mój współlokator z mechaniki i budowy maszyn?", question)
    assert not borrowed_person("Ile kosztuje powtarzanie fizyki?", "a ile to kosztuje?")


def test_numeracja_rzymska_i_warianty_scalone() -> None:
    assert course_key("Sieci komputerowe II") == course_key("Sieci komputerowe 2")
    assert course_key("Sieci komputerowe II (T)") == course_key("Sieci komputerowe 2")
    assert course_key("Pracownia problemowa II") == course_key("pracownia problemowa 2")
    assert course_key("Sieci komputerowe 1") != course_key("Sieci komputerowe 2")
    assert _arabic("Bezpieczeństwo sieci komputerowych I") == "Bezpieczeństwo sieci komputerowych 1"


def test_wybor_dopisany_do_pytania() -> None:
    assert with_choice("Jakie zajęcia są na 2 semestrze?", "kierunek Budownictwo, studia pierwszego stopnia") == \
        "Jakie zajęcia są na 2 semestrze (kierunek Budownictwo, studia pierwszego stopnia)?"


class _Store:
    names = ["Mechanika i budowa maszyn", "Informatyka"]


def test_dwuznaczna_kontynuacja_po_prowadzacym(monkeypatch) -> None:
    import prz_asystent.answering.clarify as clarify

    monkeypatch.setattr(clarify, "mentioned_programs",
                        lambda question, store: ["Mechanika i budowa maszyn"] if "mechani" in question else [])
    found = intent_clarification("a u mojego współlokatora na mechanice?", "dr Kowalik", _Store())
    assert found is not None and len(found.choices) == 2
    assert all(isinstance(choice, Choice) for choice in found.choices)
    assert "dr Kowalik" in found.choices[0].question and "współlokator" in found.choices[1].question
    # Pytanie z własną treścią („jakie zajęcia…”) albo bez prowadzącego w rozmowie — bez dopytania.
    assert intent_clarification("a jakie zajęcia ma współlokator na mechanice?", "dr Kowalik", _Store()) is None
    assert intent_clarification("a u mojego współlokatora na mechanice?", None, _Store()) is None


def test_numeracja_listy_z_nawiasem_nie_jest_liczba() -> None:
    from prz_asystent.answering.checks import numbers, without_list_numbers

    text = "Przedmioty: " + ", ".join(f"{number}) Przedmiot {chr(64 + number)}" for number in range(1, 12)) + \
        ". Razem 30 ECTS."
    assert numbers(without_list_numbers(text)) == {"30"}
