"""Etap E poprawek po audycie pokrycia (8.11.2026): słownik, grupy osób, odesłania do ustępów, wskazówki celowane,
przedział dochodu, podpytania, porównanie pojęć, wyciąg z ustawy, informacja jednostki."""

from datetime import date

from prz_asystent.answering.assistant import concept_pair, prefer_shared_work
from prz_asystent.answering.checks import check, hint_problems, subject_problems
from prz_asystent.answering.hints import (Hint, brackets, exception_hint, group_hint, income_hint, respective_hint,
                                         targeted)
from prz_asystent.answering.prompt import Draft, Evidence, Source, answer_messages, render
from prz_asystent.answering.question import useful_subquestions
from prz_asystent.retrieval.catalog import Entry
from prz_asystent.retrieval.query import Glossary, Groups
from prz_asystent.retrieval.search import Hit, SearchResult, referenced_units
from prz_asystent.structure.documents import point_text, select_units
from prz_asystent.structure.parser import Chunk

DAY = date(2026, 11, 8)


def entry(provision: int, unit: str, text: str, work: str = "regulamin-studiow", **fields) -> Entry:
    base = {"label": unit.replace("/", " "), "path": (), "document": f"{work}-doc", "document_title": "",
            "valid_from": date(2026, 10, 1), "valid_to": None, "status": "", "kind": "przepis", "cycle": None,
            "cohort": None}
    return Entry(provision=provision, unit=unit, text=text, work=work, **{**base, **fields})


def source(number: int, text: str, unit: str | None = None, work: str = "regulamin-studiow",
           reason: str = "wyszukiwanie", **fields) -> Source:
    return Source(number, Hit(entry(number, unit or f"§{number}/ust1", text, work, **fields), 0.0, reason),
                  "Regulamin")


def result(hits: list[Hit], rivals: list[Hit] | None = None, groups: list[str] | None = None) -> SearchResult:
    return SearchResult("pytanie", DAY, None, [], [], hits, [], [], None, {}, groups or [], rivals or [])


# Słownik potoczny ------------------------------------------------------------------------------------------------

def test_glossary_condition_needs_preposition_and_new_terms_expand():
    glossary = Glossary.load()
    assert glossary.expand("Mam warunek z matematyki, czy przejdę dalej?") == ["dług dopuszczalny", "powtarzanie zajęć"]
    # Samo „warunek” / „warunkiem” / „warunki” jest zbyt ogólne.
    assert glossary.expand("Warunkiem zaliczenia jest obecność") == []
    assert glossary.expand("Jakie są warunki stypendium rektora?") == []
    assert "dług dopuszczalny" in glossary.expand("Ile wynosi dopuszczalny dług ECTS?")
    assert glossary.expand("Czym różni się urlop zdrowotny od innych?") == ["urlop chorobowy"]
    assert "Alternatywne Formy Wychowania Fizycznego" in glossary.expand("Mam zwolnienie z WF-u, co dalej?")
    assert "karta obiegowa" in glossary.expand("Jak rozliczyć obiegówkę?")
    assert glossary.expand("Czy jest reaktywacja studiów?") == ["wznowienie studiów"]


# Grupy osób ------------------------------------------------------------------------------------------------------

def test_groups_from_question_and_demoted_works():
    groups = Groups.load()
    assert groups.of_work["regulamin-szkoly-doktorskiej"] == "doktoranci"
    assert groups.of_work["regulamin-studiow-podyplomowych"] == "podyplomowe"
    assert groups.asked("Czy mogę zmienić promotora?") == set()
    assert groups.asked("Czy po obronie inżynierki legitymacja jest ważna?") == {"studenci"}
    assert groups.asked("Jak wygląda ocena śródokresowa doktoranta?") == {"doktoranci"}
    assert groups.asked("Ile wynosi pensum adiunkta?") == {"pracownicy"}
    assert groups.asked("Jakie są opłaty na studiach podyplomowych?") == {"podyplomowe"}
    # Pytanie bez wskazania grupy to zwykle pytanie studenta; wprost o studenta — niżej też przepisy pracowników.
    assert groups.demoted(set()) == {"doktoranci", "podyplomowe"}
    assert groups.demoted({"studenci"}) == {"doktoranci", "podyplomowe", "pracownicy"}
    assert groups.demoted({"doktoranci"}) == {"podyplomowe"}
    assert groups.demoted({"podyplomowe"}) == {"doktoranci"}
    assert groups.demoted({"pracownicy"}) == {"podyplomowe"}


def test_group_hint_names_both_groups_and_check_requires_them():
    student = source(1, "6. Zmiana promotora lub tematu pracy dyplomowej jest możliwa za zgodą dziekana.")
    doctoral = source(2, "1. Doktorant może złożyć wniosek o zmianę promotora.", work="regulamin-szkoly-doktorskiej")
    of_work = {"regulamin-studiow": "studenci", "regulamin-szkoly-doktorskiej": "doktoranci"}
    hint = group_hint(result([student.hit, doctoral.hit], rivals=[doctoral.hit]), [student, doctoral], of_work)
    assert hint is not None and hint.number == 1 and hint.numbers == [2]
    assert "dla studentów (np. [1]) i dla doktorantów (np. [2])" in hint.text
    assert hint_problems("Możesz zmienić promotora za zgodą dziekana [1].", [hint], {1: None})
    assert not hint_problems("Student może zmienić promotora za zgodą dziekana [1]. Doktorant składa wniosek do "
                             "rady dyscypliny [2].", [hint], {1: None, 2: None})
    assert group_hint(result([student.hit]), [student], of_work) is None  # bez rywala nie ma wskazówki


# Odesłania do ustępów (4.1) ----------------------------------------------------------------------------------------

def test_referenced_units_of_same_article_only():
    insurance = entry(1, "art325/ust2", "2. Osoba, o której mowa w ust. 1, podlega obowiązkowi ubezpieczenia "
                                        "zdrowotnego.", "ustawa-pswin")
    assert referenced_units(insurance) == ["art325/ust1"]
    several = entry(2, "§5/ust4", "4. Studenci, o których mowa w ust. 1 i 2, składają wniosek.")
    assert referenced_units(several) == ["§5/ust1", "§5/ust2"]
    other_article = entry(3, "art73/ust1", "1. Osoby, o których mowa w art. 66 ust. 1 pkt 20, zgłasza uczelnia.",
                          "ustawa-pswin")
    assert referenced_units(other_article) == []
    other_act = entry(4, "§2/ust3", "3. Osoby, o których mowa w ust. 1 ustawy o cudzoziemcach, …")
    assert referenced_units(other_act) == []


def test_subject_problem_when_referenced_paragraph_narrows_the_person():
    narrowing = source(1, "1. Powierzenie cudzoziemcowi pracy polegającej na realizacji zadań związanych "
                          "z kształceniem nie wymaga zezwolenia na pracę.", "art325/ust1", "ustawa-pswin")
    cited = source(2, "2. Osoba, o której mowa w ust. 1, podlega obowiązkowi ubezpieczeń społecznych i ubezpieczenia "
                      "zdrowotnego.", "art325/ust2", "ustawa-pswin")
    problems = subject_problems([cited], [narrowing, cited], "Czy uczelnia zgłasza studenta do ubezpieczenia?")
    assert len(problems) == 1 and "cudzoziemców" in problems[0] and "[2]" in problems[0]
    # Pytanie o tę grupę: przepis jest właściwy.
    assert subject_problems([cited], [narrowing, cited], "Czy cudzoziemiec zatrudniony na uczelni ma ubezpieczenie?") \
        == []


# Wskazówki celowane (4.2, 4.6) -------------------------------------------------------------------------------------

LEGITYMACJA = ("4. Legitymacja studencka zachowuje ważność nie dłużej niż do dnia ukończenia studiów, zawieszenia "
               "w prawach studenta lub skreślenia z listy studentów, zaś w przypadku absolwentów studiów pierwszego "
               "stopnia – do dnia 31 października roku ukończenia tych studiów.")
STYPENDIUM = ("4. Stypendium rektora, o którym mowa w ust. 1, może otrzymać student, który zajmie odpowiednie miejsce "
              "na liście rankingowej oraz spełni odpowiednio następujące warunki: 1) zaliczy co najmniej pierwszy rok "
              "studiów pierwszego lub drugiego stopnia; 2) studiuje na pierwszym roku studiów drugiego stopnia i który "
              "spełnił kryteria określone w ust. 1 na ostatnim roku studiów pierwszego stopnia; 3) na wyższych latach "
              "studiów wypełni do końca poprzedniego roku akademickiego wszystkie warunki; 4) zostanie zarejestrowany "
              "na kolejny rok studiów.")


def test_exception_hint_for_graduate_of_first_degree_and_its_check():
    listed = [source(1, "1. Student otrzymuje legitymację studencką."), source(2, LEGITYMACJA, "§10/ust4")]
    hint = exception_hint("Czy legitymacja jest ważna po obronie inżynierki?", listed)
    assert hint is not None and hint.number == 2 and "31 października" in hint.expected[0]
    assert "Zacznij odpowiedź od tej zasady" in hint.text
    assert hint_problems("Legitymacja traci ważność z dniem ukończenia studiów [2]. Absolwenci I stopnia mają ją "
                         "do 31 października [2].", [hint], {2: None})
    assert not hint_problems("Tak — po ukończeniu studiów pierwszego stopnia legitymacja zachowuje ważność do 31 "
                             "października roku ukończenia studiów [2].", [hint], {2: None})
    assert exception_hint("Kiedy legitymacja traci ważność?", listed) is None  # pytanie nie o tę sytuację


def test_respective_hint_picks_point_for_first_year_of_second_degree():
    listed = [source(4, STYPENDIUM, "§31/ust4", "regulamin-swiadczen")]
    question = "Czy po skończeniu inżynierki dostanę stypendium rektora na magisterce?"
    hint = respective_hint(question, listed)
    assert hint is not None and hint.expected[0].startswith("studiuje na pierwszym roku studiów drugiego stopnia")
    assert "pkt 2" in hint.text and len(hint.avoid) == 2  # pkt 4 (rejestracja) dotyczy wszystkich
    joined = ("Możesz otrzymać stypendium, jeśli zajmiesz miejsce na liście rankingowej [4] oraz zaliczysz co najmniej "
              "pierwszy rok studiów pierwszego lub drugiego stopnia [4].")
    assert hint_problems(joined, [hint], {4: None})
    good = ("Tak, jeśli zajmiesz odpowiednie miejsce na liście rankingowej i na ostatnim roku studiów pierwszego "
            "stopnia spełnisz kryteria — dotyczy to studenta na pierwszym roku studiów drugiego stopnia [4].")
    assert not hint_problems(good, [hint], {4: None})
    assert respective_hint("Jakie są warunki stypendium rektora?", listed) is None  # bez sytuacji w pytaniu


def test_targeted_hints_go_to_question_message_only():
    listed = [source(2, LEGITYMACJA, "§10/ust4")]
    hints = targeted("Czy legitymacja jest ważna po obronie inżynierki?", listed)
    messages = answer_messages("Czy legitymacja jest ważna po obronie inżynierki?", DAY, None, listed,
                               hints=[hint.text for hint in hints])
    plain = answer_messages("Czy legitymacja jest ważna po obronie inżynierki?", DAY, None, listed)
    assert messages[0] == plain[0]  # stałe polecenie bez zmian (pamięć podręczna)
    assert "osobną zasadę dla sytuacji z pytania" in messages[1]["content"]
    assert "osobną zasadę" not in plain[1]["content"]


# Przedział dochodu (4.4b) ------------------------------------------------------------------------------------------

AGREEMENT = ("1. Progi dochodowości oraz przyporządkowane im wysokości poszczególnych\nstypendiów wynoszą:\nStypendia\n"
             "Progi dochodowości\ni przyporządkowana im miesięczna wysokość stypendium\n(w złotych)\nstypendium\n"
             "socjalne\n00,00 – 823,00 - 1600 zł\n823,01 –2099,7- 1480 zł\nstypendium\nsocjalne w\nzwiększonej\n"
             "wysokości\n00,00 – 823,00 - 1700 zł - (1600 zł stypendium socjalne + 100 zł\ndodatek na zakwaterowanie)\n"
             "2. Wysokość stypendium dla osób niepełnosprawnych wynosi miesięcznie:\nZnaczny 1400 zł")


def test_income_brackets_and_hint():
    table = brackets(AGREEMENT)
    assert table["socjalne"] == [(0.0, 823.0, "1600"), (823.01, 2099.7, "1480")]
    assert table["zwiększone"] == [(0.0, 823.0, "1700")]
    listed = [source(3, "Dochód uprawniający wynosi 2099,7 zł."), source(9, AGREEMENT, "plik:porozumienie/fragment1",
                                                                          "swiadczenia-ustalenia")]
    hint = income_hint("Mój dochód na osobę w rodzinie to 1800 zł, czy łapię się na stypendium socjalne?", listed)
    assert hint is not None and hint.number == 9 and hint.expected == ["1480"]
    assert "823,01–2099,7 zł" in hint.text and "tylko przy dochodzie do 823 zł" in hint.text
    assert "przepisz dosłownie wiersz tabeli: „823,01 –2099,7- 1480 zł”" in hint.text
    low = income_hint("Mam dochód 700 zł na osobę, ile wyniesie stypendium socjalne?", listed)
    assert low.expected == ["1600"] and "zwiększonej wysokości w tym przedziale: 1700 zł" in low.text
    high = income_hint("Dochód 2500 zł na osobę — czy dostanę socjalne?", listed)
    assert "przekracza najwyższy próg 2099,7 zł" in high.text
    assert hint_problems("Tak, mieścisz się w progu [9].", [hint], {9: None})
    assert not hint_problems("Tak, stypendium wyniesie 1480 zł miesięcznie [9].", [hint], {9: None})
    # Kwota z tabeli przy odwołaniu do innego dokumentu (tylko z progiem) — prośba o odwołanie do tabeli.
    assert hint_problems("Stypendium wyniesie 1480 zł miesięcznie [3].", [hint], {3: None})
    assert income_hint("Ile wynosi stypendium socjalne?", listed) is None  # bez kwoty dochodu


# Podpytania i porównanie pojęć (4.5, 4.7) -------------------------------------------------------------------------

def test_subquestions_without_new_content_are_dropped():
    question = "Mam warunek z matematyki, czy przejdę na następny semestr?"
    parts = ["Czy warunek z matematyki pozwala przejść na następny semestr?",
             "Jakie są zasady dotyczące warunków na Politechnice Rzeszowskiej?"]
    assert useful_subquestions(parts, question) == [parts[0]]
    question = "Jak wznowić studia po skreśleniu z listy studentów?"
    parts = ["Jakie są warunki wznowienia studiów po skreśleniu z listy studentów?",
             "Jakie dokumenty są potrzebne do wznowienia studiów?", "Jakie są koszty związane z wznowieniem studiów?"]
    assert useful_subquestions(parts, question) == parts[1:]
    parts = ["Czy mogę przenieść się na studia niestacjonarne?", "Gdzie mogę znaleźć więcej informacji na ten temat?"]
    assert useful_subquestions(parts, "Czy mogę przenieść się ze studiów stacjonarnych na niestacjonarne?") == []
    assert useful_subquestions(parts) == parts  # bez pytania — jak dotąd


def test_concept_pair_and_shared_work_first():
    assert concept_pair("Czym różni się urlop zdrowotny od urlopu nieuwarunkowanego?") == \
        ("urlop zdrowotny", "urlopu nieuwarunkowanego")
    assert concept_pair("Jaka jest różnica między egzaminem komisyjnym a poprawkowym?") == \
        ("egzaminem komisyjnym", "poprawkowym")
    assert concept_pair("Ile wynosi stypendium rektora?") is None
    staff = Hit(entry(1, "§41/ust1", "urlop dla poratowania zdrowia", "regulamin-pracy"), 9.0, "wyszukiwanie")
    sick = Hit(entry(2, "§46/ust3", "urlop chorobowy"), 8.0, "wyszukiwanie")
    free = Hit(entry(3, "§46/ust8", "urlop nieuwarunkowany"), 8.5, "wyszukiwanie")
    # Urlop chorobowy i nieuwarunkowany są w regulaminie studiów (§ 46): jego przepisy idą przed regulamin pracy.
    merged = result([staff, sick, free])
    reordered = prefer_shared_work(merged, [result([sick, staff]), result([free])])
    assert [hit.entry.provision for hit in reordered.hits] == [2, 3, 1]
    # Oba akty są wśród pierwszych wyników obu pojęć: wygrywa wyższa suma ocen (regulamin studiów 8 + 8,5).
    staff_free = Hit(entry(4, "§43/ust2", "urlop bezpłatny", "regulamin-pracy"), 5.5, "wyszukiwanie")
    both = prefer_shared_work(result([staff, sick, free]), [result([staff, sick]), result([free, staff_free])])
    assert [hit.entry.provision for hit in both.hits] == [2, 3, 1]
    unrelated = result([staff, sick])
    assert [h.entry.provision for h in prefer_shared_work(unrelated, [result([staff]), result([sick])]).hits] == [1, 2]


# Wyciąg z ustawy i informacja jednostki -------------------------------------------------------------------------

def test_select_units_keeps_lead_and_one_point():
    article = ("1. Obowiązkowi ubezpieczenia zdrowotnego podlegają:\n1) pracownicy;\n19) dzieci;\n20) studenci "
               "i doktoranci niepodlegający obowiązkowi ubezpieczenia;\n20a) absolwenci odbywający staż;\n21) alumni.")
    assert point_text(article, "20") == ("1. Obowiązkowi ubezpieczenia zdrowotnego podlegają:\n20) studenci i doktoranci "
                                         "niepodlegający obowiązkowi ubezpieczenia;")
    chunks = [Chunk("art66/ust1", "", "art. 66 ust. 1", [], article, 186),
              Chunk("art66/ust2", "", "art. 66 ust. 2", [], "2. Status członka rodziny zwalnia.", 191),
              Chunk("art67/ust3", "", "art. 67 ust. 3", [], "3. Inny przepis.", 192)]
    selected = select_units(chunks, ["art66/ust1/pkt20", "art66/ust2"])
    assert [(chunk.id, chunk.unit) for chunk in selected] == [("art66/ust1/pkt20", "art. 66 ust. 1 pkt 20"),
                                                              ("art66/ust2", "art. 66 ust. 2")]


def test_unit_information_marked_for_model():
    page = source(5, "Egzamin w formie pisemnej trwa 70 minut i można otrzymać za niego maksymalnie 80 punktów.",
                  "plik:lektoratowe/fragment1", "cjo-lektoraty", unit_info="Centrum Języków Obcych",
                  fetched=date(2026, 11, 8))
    assert "informacja jednostki (Centrum Języków Obcych), strona WWW pobrana 8 listopada 2026 r." in render(page)
    assert "informacja jednostki" not in render(source(1, "1. Zwykły przepis."))


def test_check_passes_hints_through():
    listed = [source(2, LEGITYMACJA, "§10/ust4")]
    hint = Hint("wyjatek", "…", 2, expected=["zaś w przypadku absolwentów studiów pierwszego stopnia – do dnia 31 "
                                             "października roku ukończenia tych studiów"])
    draft = Draft(przepisy=[Evidence(nr=2, cytat="zachowuje ważność nie dłużej niż do dnia ukończenia studiów")],
                  podstawa="pelna", odpowiedz="Legitymacja zachowuje ważność do dnia ukończenia studiów [2].")
    checked = check(draft, listed, "Czy legitymacja jest ważna po obronie inżynierki?", hints=[hint])
    assert any("osobną zasadę dla sytuacji z pytania" in problem for problem in checked.to_repair)
