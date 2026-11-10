"""Dopytanie i kontynuacje rozmowy: rozpoznanie innej osoby, literówki w nazwie kierunku, odwołania do pokazanych
encji i kontynuacje (leksykon i resolver — bez dawnych reguł przepisujących tekst), scalanie numeracji rzymskiej
i arabskiej, przyciski z akcjami."""

from __future__ import annotations

from prz_asystent.answering.people import _arabic, course_key, teacher_phrase
from prz_asystent.dialog import lexicon
from prz_asystent.dialog.resolver import bind_references
from prz_asystent.dialog.state import Act, ConversationState, Entity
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
    assert lexicon.exam_follow("a z czego mam egzamin?") and lexicon.exam_follow("które kończą się egzaminem?")
    assert not lexicon.exam_follow("Jak zaliczyć bazy danych, żeby zdać egzamin w pierwszym terminie i nie powtarzać?")


def _refs(text: str) -> list:
    return [item.value for item in lexicon.scan(text, None).all("odwolanie")]


def test_przedmiot_z_pozycji_listy() -> None:
    assert [(ref.kind, ref.number, ref.group) for ref in _refs("a kto prowadzi ten trzeci przedmiot?")] == [
        ("ordinal", 3, "przedmiot")]
    assert [(ref.kind, ref.number) for ref in _refs("a drugi z nich?")] == [("ordinal", 2)]
    assert [(ref.kind, ref.number) for ref in _refs("a ostatni przedmiot?")] == [("ordinal", -1)]
    assert _refs("a w drugim semestrze?") == [] and _refs("jakie mam zajęcia w tym semestrze?") == []
    assert [(ref.kind, ref.count, ref.group) for ref in _refs("ile zapłacę za te dwa egzaminy?")] == [
        ("count", 2, "egzaminy")]
    # Wiązanie z pokazaną listą: pozycja w kolejności tabeli, „drugi egzamin” — w grupie egzaminów.
    listed = (Entity("przedmiot", "1|2025/2026", 1, ("wspolne",), "Analiza danych przemysłowych"),
              Entity("przedmiot", "2|2025/2026", 2, ("egzaminy", "wspolne"), "Drzewa decyzyjne"),
              Entity("przedmiot", "3|2025/2026", 3, ("egzaminy", "wspolne"), "Statystyka wielowymiarowa"))
    state = ConversationState(turn=2, lists={"przedmiot": listed})
    assert bind_references(state, _refs("a ten trzeci?"), "przedmiot", None).entities[0].label == \
        "Statystyka wielowymiarowa"
    assert bind_references(state, _refs("kto prowadzi drugi egzamin?"), "przedmiot", None).entities[0].label == \
        "Statystyka wielowymiarowa"
    assert bind_references(state, _refs("a pierwszy?"), "przedmiot", "egzaminy").entities[0].label == \
        "Drzewa decyzyjne"  # ostatnia odpowiedź wyliczała egzaminy
    assert [entity.position for entity in bind_references(state, _refs("tych dwóch pierwszych"), "przedmiot",
                                                          None).entities] == [1, 2]
    beyond = bind_references(state, _refs("a ten dwudziesty?"), "przedmiot", None)
    assert beyond.ambiguous and len(beyond.candidates) == 3  # poza listą — dopytanie z przyciskami, nie zgadywanie
    assert bind_references(ConversationState(turn=2), _refs("kto to prowadzi?"), "przedmiot", None).ambiguous


def test_pytania_o_przedmiot_z_rozmowy() -> None:
    focus = Entity("przedmiot", "7|2025/2026", 1, (), "Drzewa decyzyjne")
    state = ConversationState(turn=2, focus={"przedmiot": focus})
    assert bind_references(state, _refs("ile zapłacę jak go nie zdam?"), "przedmiot", None).entities == [focus]


def test_kontynuacje_po_pytaniu_o_prowadzacego() -> None:
    assert lexicon.term_in("to tylko tyle nie prowadzi nic więcej?") == "wszystkie"
    assert lexicon.term_in("a w semestrze letnim co prowadzi?") == "letni"
    assert lexicon.term_in("a w tym semestrze?") == "teraz"
    assert "zakres_osoby" in lexicon.scan("a które z nich są u mnie na kierunku?", None).intents
    assert lexicon.scan("a u mnie?", None).has("ja", "strong")
    assert not lexicon.scan("a jakie egzaminy zdaję?", None).has("ja", "strong")  # słabe „ja” (decyzja 2)
    assert teacher_phrase("Jakie zajęcia ma dr inż. Bartosz Trybus?") == "dr inż. Bartosz Trybus"


def test_inna_osoba_z_rodzajem() -> None:
    found = lexicon.scan("jakie zajęcia ma mój współlokator z mechaniki?", None).value("inna_osoba")
    assert found == ("współlokator", "m")
    assert lexicon.scan("a moja koleżanka?", None, ConversationState(turn=2)).value("inna_osoba") == ("koleżanka", "f")
    assert lexicon.scan("Czy dochód męża wlicza się do stypendium socjalnego?", None).value("inna_osoba") is None
    assert lexicon.genitive("współlokator") == "współlokatora"


def test_numeracja_rzymska_i_warianty_scalone() -> None:
    assert course_key("Sieci komputerowe II") == course_key("Sieci komputerowe 2")
    assert course_key("Sieci komputerowe II (T)") == course_key("Sieci komputerowe 2")
    assert course_key("Pracownia problemowa II") == course_key("pracownia problemowa 2")
    assert course_key("Sieci komputerowe 1") != course_key("Sieci komputerowe 2")
    assert _arabic("Bezpieczeństwo sieci komputerowych I") == "Bezpieczeństwo sieci komputerowych 1"


def test_pytania_laczone_dzielone_na_zdania() -> None:
    assert lexicon.split_clauses("jakie mam zajęcia w tym semestrze i skąd pobrać wniosek o IOS?") == [
        "jakie mam zajęcia w tym semestrze?", "skąd pobrać wniosek o IOS?"]
    assert lexicon.split_clauses("kto prowadzi analizę statystyczną i z czego mam egzaminy?") == [
        "kto prowadzi analizę statystyczną?", "z czego mam egzaminy?"]
    # Nazwy z „i” i jedno pytanie o dwa przedmioty — bez podziału.
    for text in ("kto prowadzi Statystykę wielowymiarową i Analizy statystyczne?",
                 "Jakie zajęcia są na inżynierii i analizie danych?", "Kto prowadzi i jak zaliczyć bazy danych?"):
        assert lexicon.split_clauses(text) == [text], text


def test_numeracja_listy_z_nawiasem_nie_jest_liczba() -> None:
    from prz_asystent.answering.checks import numbers, without_list_numbers

    text = "Przedmioty: " + ", ".join(f"{number}) Przedmiot {chr(64 + number)}" for number in range(1, 12)) + \
        ". Razem 30 ECTS."
    assert numbers(without_list_numbers(text)) == {"30"}
