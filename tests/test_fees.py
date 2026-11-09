"""Opłata za powtarzanie zajęć liczona w kodzie (answering/fees.py) i jej kontrola w odpowiedzi (checks.fee_problems)."""

from datetime import date
from types import SimpleNamespace

import pytest

from prz_asystent.answering.assistant import Assistant
from prz_asystent.answering.checks import Metadata, fee_problems
from prz_asystent.answering.fees import asks_amount, asks_repeat_fee, fee_case, fee_question, rates
from prz_asystent.answering.hints import Hint
from prz_asystent.answering.prompt import Draft, Evidence
from prz_asystent.answering.question import Analysis
from prz_asystent.config import Settings
from prz_asystent.profile import Profile, Programme
from prz_asystent.programs.match import Studies
from prz_asystent.studia.store import Studia as Programs
from prz_asystent.retrieval.catalog import Catalog, Entry
from prz_asystent.retrieval.search import Hit, SearchResult
from prz_asystent.studia.store import STUDIA_PATH
from test_programs import Store, course, program

DAY = date(2026, 11, 8)
RATES_2026 = ("Opłaty za usługi edukacyjne związane z powtarzaniem określonych zajęć na studiach stacjonarnych z powodu "
              "niezadowalających wyników w nauce oraz realizacją zajęć nieobjętych programem studiów Stawka godzinowa "
              "STAWKA GODZINOWA UCZELNIANA 29,00 ZŁ Wydział Stawka w zł Wydział Budownictwa, Inżynierii Środowiska "
              "i Architektury 28,00 Wydział Budowy Maszyn i Lotnictwa 29,00 Wydział Chemiczny 29,00 Wydział "
              "Elektrotechniki i Informatyki 27,00 Wydział Matematyki i Fizyki Stosowanej 29,00 Wydział "
              "Mechaniczno-Technologiczny w Stalowej Woli 29,00 Wydział Zarządzania 20,00")
RULE = ("Wysokość opłaty za powtarzanie zajęć z powodu niezadowalających wyników w nauce oblicza się na podstawie "
        "iloczynu liczby godzin powtarzanych zajęć i ustalonej dla danego cyklu kształcenia i formy studiów stawki "
        "godzinowej za kształcenie podanej do wiadomości w formie zarządzenia.")
DEAN = "1. Wysokość indywidualnej opłaty wnoszonej przez studenta studiów stacjonarnych i niestacjonarnych, o której " \
       "mowa w § 16 – 18 niniejszego zarządzenia, określa dziekan."
OLD_RULE = "1. Wysokość opłaty za powtarzanie zajęć … jest ustalana według zasady proporcjonalności łącznej liczby godzin."


def entry(provision, work, unit, text, cycle=None):
    return Entry(provision=provision, work=work, unit=unit, label=unit, path=(), text=text, document=f"{work}-doc",
                 document_title="", valid_from=date(2019, 10, 1), valid_to=None, status="", kind="przepis",
                 cycle=cycle, cohort=None)


def catalog() -> Catalog:
    return Catalog([entry(1, "wysokosc-oplat", "zal4/fragment1", RATES_2026, "2026/2027"),
                    entry(2, "zasady-oplat", "§16", RULE), entry(3, "zasady-oplat", "§18a/ust1", DEAN),
                    entry(4, "oplaty-powtarzanie", "§2/ust1", OLD_RULE)],
                   {"wysokosc-oplat": "Wysokość opłat", "zasady-oplat": "Zasady pobierania opłat",
                    "oplaty-powtarzanie": "Zasady ustalania opłat za powtarzanie zajęć"},
                   {"wysokosc-oplat": "Wysokość opłat", "zasady-oplat": "Zasady pobierania opłat",
                    "oplaty-powtarzanie": "Zasady ustalania opłat za powtarzanie zajęć"})


INFORMATICS = program(courses=[course("Bazy danych", 4, 60, 30, 0, 15, 15),
                               course("Analiza matematyczna i algebra liniowa", 1, 75, 30, 45),
                               course("Matematyka dyskretna", 2, 60, 30, 15, 15)])
STORE = Store([INFORMATICS])
MINE = Studies("Informatyka", "pierwszego stopnia", "stacjonarne", "2026/2027", "Wydział Elektrotechniki i Informatyki")


def test_question_detection():
    assert asks_repeat_fee("Ile zapłacę za powtarzanie matematyki?") and asks_amount("Ile zapłacę za powtarzanie?")
    assert asks_repeat_fee("Mam 2 niezdane przedmioty po 5 ECTS — ile zapłacę?")
    assert asks_repeat_fee("Jak oblicza się wysokość opłat za powtarzanie przedmiotów na studiach?")
    assert not asks_amount("Jak oblicza się wysokość opłat za powtarzanie przedmiotów na studiach?")
    # „warunki” i „złożenia” to nie warunek i złotówki (pytanie W007 ewaluacji).
    assert not asks_repeat_fee("Jakie warunki musi spełnić student, przyjęty w roku złożenia egzaminu maturalnego?")


def test_hourly_rates_from_the_cycle_table():
    found = rates(catalog(), "2026/2027")
    assert found.university == 29.0 and len(found.faculties) == 7
    assert found.of("Wydział Elektrotechniki i Informatyki") == 27.0
    assert found.of("Wydział Budownictwa, Inżynierii Środowiska i Architektury") == 28.0  # bez nagłówka kolumny
    assert rates(catalog(), "2024/2025") is None


def test_fee_with_course_hours_from_the_programme():
    case = fee_case("Ile zapłacę za powtarzanie baz danych?", catalog(), STORE, MINE)
    assert [(c.name, fee) for c, fee in case.courses] == [("Bazy danych", 1620.0)]
    assert case.expected == ["1620"] and {"27", "1620", "810", "405"} <= case.allowed
    assert "60 godz. (wykład 30, laboratorium 15, projekt/seminarium 15) × 27 zł = 1620 zł" in case.text
    assert "nie zależy od liczby punktów ECTS" in case.text and "określa dziekan (§ 18a ust. 1)" in case.text
    several = fee_case("Ile zapłacę za powtarzanie matematyki?", catalog(), STORE, MINE)
    assert [fee for _, fee in several.courses] == [2025.0, 1620.0] and "Pasuje kilka przedmiotów" in several.text


def test_fee_without_hours_faculty_or_with_other_rules():
    rate_only = fee_case("Ile zapłacę za warunek z fizyki na WEiI?", catalog(), STORE,
                         Studies(cycle="2026/2027"))
    assert rate_only.rate == 27.0 and not rate_only.courses and "pomnożyć przez liczbę godzin" in rate_only.text
    every = fee_case("Mam 2 niezdane przedmioty po 5 ECTS, ile zapłacę?", catalog(), STORE, Studies(cycle="2026/2027"))
    assert every.rate is None and "Wydział Zarządzania — 20 zł" in every.text and every.ects_in_question
    assert every.allowed == {"20", "27", "28", "29"}
    part_time = fee_case("Ile zapłacę za powtarzanie baz danych na studiach niestacjonarnych?", catalog(), STORE,
                         Studies("Informatyka", "pierwszego stopnia", None, "2026/2027"))
    assert not part_time.courses and "kwotę ustala dziekan" in part_time.text
    old = fee_case("Ile zapłacę za powtarzanie baz danych?", catalog(), STORE, Studies(cycle="2020/2021"))
    assert "(§ 1 i § 2 ust. 1): opłata za semestr × liczba godzin" in old.text and not old.allowed
    unknown = fee_case("Ile zapłacę za powtarzanie baz danych?", catalog(), STORE, Studies())
    assert "rok rozpoczęcia studiów" in fee_question(unknown) and "nie zależy od punktów ECTS" in fee_question(unknown)
    # Bez cyklu odpowiedź wyjaśnia obie zasady: § 16 i proporcję dla przyjętych w latach 2019/2020 i 2020/2021.
    assert "2019/2020 i 2020/2021 dotyczy inna zasada" in unknown.text and not unknown.allowed


def test_rule_entries_with_the_older_rule():
    from prz_asystent.answering.fees import rule_entries
    every = [True] * 4
    assert [e.unit for e in rule_entries(catalog(), every)] == ["§16", "§18a/ust1"]
    assert [e.unit for e in rule_entries(catalog(), every, old=True)] == ["§16", "§18a/ust1", "§2/ust1"]


def test_program_profile_check():
    from prz_asystent.answering.checks import hint_problems
    hint = Hint("program", "…", 0, lead="ogólnoakademicki")
    assert hint_problems("Praktyka trwa 160 godz. i wynika z programu o profilu praktycznym.", [hint], {})
    assert not hint_problems("Praktyka trwa 160 godz. w semestrze 5.", [hint], {})


def test_fee_answer_check():
    hint = Hint("oplata", "…", 1, expected=["1620"], allowed=["27", "1620", "810", "405", "60"])
    assert fee_problems("Za powtarzanie baz danych zapłacisz 60 godz. × 27 zł = 1620 zł [1].", hint) == []
    assert "podaj kwotę wyliczoną" in fee_problems("Za powtarzanie zapłacisz według stawki 27 zł [1].", hint)[0]
    assert any("1500 zł nie wynikają" in problem
               for problem in fee_problems("Zapłacisz 1620 zł, a za oba przedmioty 1500 zł [1].", hint))
    assert any("nie zależy od punktów ECTS" in problem
               for problem in fee_problems("To 5 ECTS × 300 zł, czyli 1620 zł.", hint))


class RecordingLLM:
    def __init__(self, replies):
        self.replies, self.messages = list(replies), []

    def structured(self, messages, schema, **kwargs):
        self.messages.append(messages)
        return self.replies.pop(0)


class FeeSearcher:
    def __init__(self):
        self.catalog = catalog()
        self.config = SimpleNamespace(top_k=10, context_chars=12000)

    def search(self, question, day, cohort=None, group=None, faculty=None):
        hit = Hit(self.catalog.entries[1], 5.0, "wyszukiwanie")
        return SearchResult(question, day, cohort, [], [], [hit], [], [], 5.0, {})


def fee_assistant(replies, tmp_path):
    helper = Assistant(searcher=FeeSearcher(), llm=RecordingLLM(replies), db_path=tmp_path / "brak.sqlite",
                       settings=Settings(_env_file=None, search_verifier=None), metadata=Metadata({}, {}))
    helper.programs = STORE
    return helper


def test_assistant_asks_for_all_missing_data_at_once(tmp_path):
    response = fee_assistant([Analysis()], tmp_path).ask("Mam 2 niezdane przedmioty po 5 ECTS, ile zapłacę?", DAY)
    assert response.kind == "dopytanie" and "nie zależy od punktów ECTS" in response.text
    assert "wydział albo kierunek" in response.text and "liczbę jego godzin" in response.text


def test_assistant_uses_profile_cycle_and_computed_fee(tmp_path):
    profile = Profile("student", [Programme("Informatyka", "Wydział Elektrotechniki i Informatyki", "pierwszego stopnia",
                                            "stacjonarne", "2026/2027", 5)])
    draft = Draft(przepisy=[Evidence(nr=1, cytat="iloczynu liczby godzin powtarzanych zajęć")], podstawa="pelna",
                  odpowiedz="Za powtarzanie baz danych zapłacisz 60 godz. × 27 zł = 1620 zł [1].")
    helper = fee_assistant([Analysis(), draft], tmp_path)
    response = helper.ask("Ile zapłacę za powtarzanie baz danych?", DAY, profile=profile, instant=False)
    assert response.kind == "odpowiedz" and response.cohort == "2026/2027" and response.cohort_from_profile
    assert not [problem for problem in response.problems if "liczby" in problem or "kwot" in problem]
    prompt = helper.llm.messages[-1][1]["content"]
    assert "× 27 zł = 1620 zł" in prompt and "profil studiów z USOS" in prompt
    assert "Wydział Elektrotechniki i Informatyki 27,00" in prompt and "określa dziekan" in prompt  # zał. 4 i § 18a
    assert response.program is not None and response.program.courses[0].name == "Bazy danych"


def test_assistant_appends_computed_fee_the_model_left_out(tmp_path):
    profile = Profile("student", [Programme("Informatyka", "Wydział Elektrotechniki i Informatyki", "pierwszego stopnia",
                                            "stacjonarne", "2026/2027", 5)])
    vague = Draft(przepisy=[Evidence(nr=1, cytat="iloczynu liczby godzin powtarzanych zajęć")], podstawa="pelna",
                  odpowiedz="Opłata to liczba godzin przedmiotu × stawka wydziału [1].")
    helper = fee_assistant([Analysis(), vague, vague], tmp_path)
    response = helper.ask("Ile zapłacę za powtarzanie baz danych?", DAY, profile=profile, instant=False)
    assert response.text.endswith("[1]. Wyliczenie systemu: „Bazy danych” (semestr 4): 60 godz. (wykład 30, "
                                  "laboratorium 15, projekt/seminarium 15) × 27 zł = 1620 zł.")
    assert not [problem for problem in response.problems if problem.startswith("podaj kwotę")]


def test_fee_answer_without_any_provision_is_sent_back_for_citations(tmp_path):
    profile = Profile("student", [Programme("Informatyka", "Wydział Elektrotechniki i Informatyki", "pierwszego stopnia",
                                            "stacjonarne", "2026/2027", 5)])
    bare = Draft(przepisy=[], podstawa="pelna", odpowiedz="Za powtarzanie baz danych zapłacisz 1620 zł.")
    cited = Draft(przepisy=[Evidence(nr=1, cytat="iloczynu liczby godzin powtarzanych zajęć")], podstawa="pelna",
                  odpowiedz="Za powtarzanie baz danych zapłacisz 60 godz. × 27 zł = 1620 zł [1].")
    helper = fee_assistant([Analysis(), bare, cited], tmp_path)
    response = helper.ask("Ile zapłacę za powtarzanie baz danych?", DAY, profile=profile, instant=False)
    assert "powołaj się na przepisy wyliczenia" in helper.llm.messages[-1][-1]["content"]
    assert response.kind == "odpowiedz" and response.citations and response.text.endswith("1620 zł [1].")


real = pytest.mark.skipif(not Programs(STUDIA_PATH).rows, reason="magazyn studiów nie jest zbudowany")


@real
def test_real_fees_for_electrical_and_mathematics_programmes():
    store, full = Programs(STUDIA_PATH), Catalog.load()
    informatics = fee_case("Ile zapłacę za warunek z baz danych na informatyce I stopnia?", full, store,
                           Studies(name="Informatyka", level="pierwszego stopnia", form="stacjonarne",
                                   cycle="2026/2027"))
    assert [(c.name, c.hours, fee) for c, fee in informatics.courses] == [("Bazy danych", 60, 1620.0)]  # 60 × 27 zł
    mathematics = fee_case("Ile kosztuje powtarzanie Analizy matematycznej 1 na matematyce I stopnia?", full, store,
                           Studies(name="Matematyka", level="pierwszego stopnia", cycle="2026/2027"))
    assert [(c.name, fee) for c, fee in mathematics.courses] == [("Analiza matematyczna 1", 3480.0)]  # 120 × 29 zł
    assert mathematics.faculty == "Wydział Matematyki i Fizyki Stosowanej"
    older = fee_case("Ile zapłacę za powtarzanie baz danych?", full, store,
                     Studies(name="Informatyka", level="pierwszego stopnia", form="stacjonarne", cycle="2024/2025"))
    # Plan cyklu 2024/2025 z KRK: te same godziny baz danych, stawka wydziału z tego cyklu (23 zł).
    assert older.rate == 23.0 and older.faculty == "Wydział Elektrotechniki i Informatyki"
    assert [(c.name, c.hours, fee) for c, fee in older.courses] == [("Bazy danych", 60, 1380.0)]


@real
def test_real_fees_for_architecture_and_chemistry_from_krk_plans():
    store, full = Programs(STUDIA_PATH), Catalog.load()
    architecture = fee_case("Ile zapłacę za powtarzanie projektowania urbanistycznego 1?", full, store,
                            Studies(name="Architektura", level="pierwszego stopnia", form="stacjonarne",
                                    cycle="2024/2025"))
    assert architecture.faculty == "Wydział Budownictwa, Inżynierii Środowiska i Architektury"
    assert [(c.name, c.hours, fee) for c, fee in architecture.courses] == [("Projektowanie urbanistyczne 1", 45, 945.0)]
    chemistry = fee_case("Ile kosztuje warunek z chemii analitycznej?", full, store,
                         Studies(name="Technologia chemiczna", level="pierwszego stopnia", form="stacjonarne",
                                 cycle="2024/2025", block="185"))
    assert [(c.name, c.hours, fee) for c, fee in chemistry.courses] == [("Chemia analityczna", 90, 2070.0)]  # 90 × 23 zł
    # Kierunek i przedmiot w pytaniu, cyklu brak: dopytanie tylko o cykl.
    unknown = fee_case("Ile zapłacę za powtarzanie chemii fizycznej na technologii chemicznej I stopnia?", full, store,
                       Studies(name="Technologia chemiczna", level="pierwszego stopnia"))
    assert unknown.named and unknown.missing == ["rok rozpoczęcia studiów (cykl kształcenia), np. „2024/2025”"]
