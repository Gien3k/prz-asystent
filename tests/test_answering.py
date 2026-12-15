from datetime import date
from types import SimpleNamespace

import numpy as np

from prz_asystent.answering.assistant import Assistant
from prz_asystent.answering.checks import (Metadata, _act_list, check, contains, likely_target, list_lines, numbers,
                                          partial_conditions)
from prz_asystent.answering.prompt import Draft, Evidence, Source, partial_string, sources, validity
from prz_asystent.answering.question import Analysis, Turn, cohort_of, interpret, legal_day
from prz_asystent.config import Settings
from prz_asystent.llm import LLMError
from prz_asystent.retrieval.catalog import Catalog, Entry
from prz_asystent.retrieval.search import Hit, SearchResult
from prz_asystent.dialog.rozumienie import Zadanie, Zrozumienie

TODAY = date(2026, 10, 27)


def entry(provision: int, unit: str, text: str, **fields) -> Entry:
    base = {"work": "regulamin-studiow", "label": unit.replace("/", " "), "path": (), "document": "rs2026",
            "document_title": "", "valid_from": date(2026, 10, 1), "valid_to": None, "status": "", "kind": "przepis",
            "cycle": None, "cohort": None}
    return Entry(provision=provision, unit=unit, text=text, **{**base, **fields})


def source(number: int, text: str, **fields) -> Source:
    return Source(number, Hit(entry(number, f"§{number}/ust1", text, **fields), 0.0, "wyszukiwanie"), "Regulamin")


def test_legal_day_from_question_fragments():
    assert legal_day("w 2020 roku", TODAY) == date(2020, 7, 1)
    assert legal_day("w roku akademickim 2021/2022", TODAY) == date(2021, 10, 1)
    assert legal_day("w kwietniu 2026", TODAY) == date(2026, 4, 15)
    assert legal_day("na dzień 1 października 2021 r.", TODAY) == date(2021, 10, 1)
    assert legal_day("w zeszłym roku akademickim", TODAY) == date(2025, 10, 1)
    assert legal_day("w tym roku", TODAY) is None  # zostaje dzień wybrany w aplikacji
    # Rekrutacja na rok akademicki odbywa się przed jego początkiem.
    assert legal_day("w rekrutacji na rok 2026/2027", TODAY) == date(2026, 7, 1)
    # Semestr letni roku 2025/2026 to wiosna 2026 r.; zimowy zaczyna rok akademicki.
    assert legal_day("w semestrze letnim 2025/2026", TODAY) == date(2026, 3, 1)
    assert legal_day("w semestrze zimowym roku akademickiego 2026/2027", TODAY) == date(2026, 10, 1)


def test_cohort_from_question_fragments():
    assert cohort_of("Zaczynam studia w tym roku", TODAY) == "2026/2027"
    assert cohort_of("studiuję od 2024 roku", TODAY) == "2024/2025"
    assert cohort_of("dla rocznika 2026/27", TODAY) == "2026/2027"
    assert cohort_of("jestem na trzecim roku", TODAY) == "2024/2025"
    assert cohort_of("zacząłem w lutym 2024", TODAY) == "2023/2024"  # semestr letni: cykl z poprzedniego roku
    assert cohort_of("studiuję zaocznie", TODAY) is None


def test_interpret_ignores_dates_of_acts_and_fragments_outside_question():
    question = "Od kiedy obowiązują zmiany w regulaminie studiów, które Senat przyjął w kwietniu 2026 roku?"
    assert interpret(Analysis(data_stanu_prawnego="w kwietniu 2026 roku"), question, TODAY).day is None

    question = "Jaką średnią trzeba było mieć na dyplom z wyróżnieniem w 2020 roku?"
    info = interpret(Analysis(data_stanu_prawnego="w 2020 roku", rozpoczecie_studiow="w 2019"), question, TODAY)
    assert info.day == date(2020, 7, 1) and info.cohort is None  # „w 2019” nie występuje w pytaniu

    question = "Ile płacę za semestr? Zaczynam studia w tym roku."
    info = interpret(Analysis(data_stanu_prawnego="w tym roku", rozpoczecie_studiow="Zaczynam studia w tym roku"),
                     question, TODAY)
    assert info.cohort == "2026/2027" and info.day is None and len(info.notes) == 1


def test_quotes_tolerate_small_differences_but_not_other_text():
    text = "8. Student, który zaliczył co najmniej pierwszy rok studiów, może otrzymać urlop nieuwarunkowany."
    assert contains(text, "student, który zaliczył co najmniej pierwszy rok studiów")
    assert contains(text, "Student który zaliczył co najmniej pierwszy rok studiów może otrzymać urlop")
    assert not contains(text, "Student może otrzymać stypendium rektora")


def test_numbers_skip_provision_labels_and_normalize_formats():
    assert numbers("Średnia 4,600 [2] wg § 54 ust. 3 i art. 75, opłata 3 650 zł") == {"4,6", "3650"}


def test_check_renumbers_misattributed_quotes_and_flags_unknown_numbers():
    listed = [source(1, "Opłata wynosi 3650 zł za semestr."), source(2, "Urlop udziela dziekan na wniosek.")]
    draft = Draft(przepisy=[Evidence(nr=1, cytat="Urlop udziela dziekan")], podstawa="pelna",
                  odpowiedz="Urlopu udziela dziekan [1], a opłata to 4100 zł. Zrobiłeś wszystko dobrze.")

    checked = check(draft, listed, "Kto udziela urlopu?")

    assert checked.text.startswith("Urlopu udziela dziekan [2]")
    assert checked.citations == {2: "Urlop udziela dziekan"}
    assert any("4100" in problem for problem in checked.to_repair)
    # Forma 2. osoby zamieniona na obie formy bez prośby o poprawkę.
    assert "Zrobiłeś/Zrobiłaś wszystko dobrze." in checked.text
    assert not any("Zrobiłeś" in problem for problem in checked.to_repair)


def test_check_asks_for_start_date_of_upcoming_provision():
    future = entry(1, "art77@po_zmianie/ust2", "Uczelnia wydaje dyplom w postaci elektronicznej.",
                   status="po_zmianie", valid_from=date(2027, 1, 1), adopted=date(2026, 10, 23))
    listed = [Source(1, Hit(future, 1.0, "wyszukiwanie", upcoming=True), "Ustawa")]
    draft = Draft(przepisy=[Evidence(nr=1, cytat="dyplom w postaci elektronicznej")], podstawa="pelna",
                  odpowiedz="Tak, dostaniesz dyplom w postaci elektronicznej [1].")

    assert any("1 stycznia 2027 r." in problem for problem in check(draft, listed, "q").to_repair)
    dated = draft.model_copy(update={"odpowiedz": "Od 1 stycznia 2027 r. uczelnia wyda dyplom elektroniczny [1]."})
    assert check(dated, listed, "q").to_repair == []


def test_sources_group_paragraphs_in_document_order():
    hits = [Hit(entry(3, "§46/ust8", "c"), 1.0, "wyszukiwanie"), Hit(entry(9, "§54/ust3", "d"), 0.5, "wyszukiwanie")]
    context = [Hit(entry(2, "§46/ust1", "a"), 0.0, "ten sam paragraf")]
    result = SearchResult("q", TODAY, None, [], [], hits, context, [], None, {})

    listed = sources(result, {"regulamin-studiow": "Regulamin"})

    assert [s.hit.entry.unit for s in listed] == ["§46/ust1", "§46/ust8", "§54/ust3"]
    assert [s.number for s in listed] == [1, 2, 3]


def test_sources_put_amended_provision_back_in_its_place():
    # § 28 ust. 6 zmieniony później ma nowszy wiersz niż reszta paragrafu (K007); tekst bez numeru zostaje na miejscu.
    hits = [Hit(entry(440, "§28/ust6", "oświadczenie o miejscu zamieszkania"), 1.0, "wyszukiwanie")]
    context = [Hit(entry(number, unit, unit), 0.0, "ten sam paragraf")
               for number, unit in [(100, "§28/tekst1"), (101, "§28/ust1"), (105, "§28/ust5"), (106, "§28/ust5a"),
                                    (107, "§28/ust7"), (121, "§28/ust21")]]
    result = SearchResult("q", TODAY, None, [], [], hits, context, [], None, {})

    listed = sources(result, {"regulamin-studiow": "Regulamin"})

    assert [s.hit.entry.unit for s in listed] == ["§28/tekst1", "§28/ust1", "§28/ust5", "§28/ust5a", "§28/ust6",
                                                  "§28/ust7", "§28/ust21"]


def test_display_labels_and_headings():
    fee = entry(1, "zal1/fragment1", "tabela", label="zal1 fragment 1", work="wysokosc-oplat", cycle="2026/2027")
    assert Source(1, Hit(fee, 0, ""), "Wysokość opłat").heading == "Wysokość opłat (cykl 2026/2027), załącznik nr 1"
    act = entry(2, "akt:28-2026/§4", "Uchwała wchodzi w życie", label="Uchwała nr 28/2026, § 4", kind="akt")
    assert Source(2, Hit(act, 0, ""), "Regulamin").heading == "Uchwała nr 28/2026, § 4 (akt zmieniający: Regulamin)"
    assert entry(3, "akt/§2/ust1", "x", label="akt § 2 ust. 1").display == "akt przyjmujący, § 2 ust. 1"
    upcoming = Hit(entry(4, "art179@po_zmianie/ust1", "x", status="po_zmianie"), 0, "", upcoming=True)
    assert validity(upcoming).startswith("JESZCZE NIE OBOWIĄZUJE")


def test_short_document_titles_for_people():
    from prz_asystent.retrieval.catalog import short_document_title

    agreement = ("Porozumienie zawarte w dniu 28 października 2026 r., pomiędzy Rektorem Politechniki Rzeszowskiej "
                 "im. Ignacego Łukasiewicza a Samorządem Studenckim Politechniki Rzeszowskiej w sprawie stypendium "
                 "rektora Politechniki Rzeszowskiej w semestrze zimowym w roku akademickim 2026/2027 "
                 "(semestr zimowy 2026/2027)")
    assert short_document_title(agreement) == "Porozumienie w sprawie stypendium rektora w semestrze zimowym 2026/2027"
    annex = ("ANEKS Z DNIA 16 STYCZNIA 2025 R. DO POROZUMIENIA zawartego w dniu 23 maja 2024 r. pomiędzy Rektorem "
             "Politechniki Rzeszowskiej im. Ignacego Łukasiewicza a Samorządem Studenckim Politechniki Rzeszowskiej "
             "w sprawie ustalenia wysokości dochodu (rok akademicki 2024/2025)")
    assert short_document_title(annex) == ("Aneks do porozumienia w sprawie ustalenia wysokości dochodu "
                                           "(rok akademicki 2024/2025)")
    # Okres dopisany tylko wtedy, gdy tytuł go nie zawiera; semestr ważniejszy niż sam rok.
    assert short_document_title("Semestr zimowy 2026/2027 (rok akademicki 2026/2027)") == "Semestr zimowy 2026/2027"
    assert short_document_title("Zapomoga (semestr zimowy 2026/2027)") == "Zapomoga (semestr zimowy 2026/2027)"
    assert short_document_title("Uchwała nr 63/2025 Senatu Politechniki Rzeszowskiej im. Ignacego Łukasiewicza z dnia "
                                "30 czerwca 2025 r. (rekrutacja na rok 2026/2027)") == (
        "Uchwała nr 63/2025 Senatu (rekrutacja na rok 2026/2027)")
    long = short_document_title("Zarządzenie nr 32/2026 Rektora Politechniki Rzeszowskiej z dnia 14 maja 2026 r. "
                                "w sprawie szczegółowej organizacji roku akademickiego 2026/2027 dla studentów "
                                "studiów stacjonarnych i niestacjonarnych oraz doktorantów")
    assert long.endswith("…") and len(long) <= 91
    assert short_document_title("Program ERASMUS+ w roku 2026") == "Program ERASMUS+ w roku 2026"


def test_file_citations_named_by_file_not_by_work():
    from prz_asystent.answering.prompt import card_titles, people_heading

    price = entry(1, "plik:cennik_2026/§5/ust1", "1. Kaucja 1000 zł", label="§ 5 ust. 1", work="domy-studenckie",
                  document_title="Cennik opłat za zakwaterowanie w domach studenckich Politechniki Rzeszowskiej "
                                 "w roku akademickim 2026/2027")
    assert people_heading(price, "Domy studenckie") == (
        "Cennik opłat za zakwaterowanie w domach studenckich w roku akademickim 2026/2027, § 5 ust. 1")
    assert card_titles(price, "Domy studenckie") == (
        "§ 5 ust. 1", "Cennik opłat za zakwaterowanie w domach studenckich w roku akademickim 2026/2027")
    whole = entry(2, "plik:zapomoga/fragment1", "Zapomoga jest…", label="fragment 1", work="swiadczenia-ustalenia",
                  document_title="Zapomoga (semestr zimowy 2026/2027)")
    assert people_heading(whole, "Świadczenia") == "Zapomoga (semestr zimowy 2026/2027)"
    assert card_titles(whole, "Świadczenia") == ("Zapomoga (semestr zimowy 2026/2027)", "Świadczenia")
    annex = entry(3, "plik:zal_3/§1/ust1", "1. …", label="§ 1 ust. 1", document_title="Załącznik nr 3")
    assert card_titles(annex, "Regulamin świadczeń") == ("§ 1 ust. 1", "Regulamin świadczeń, załącznik nr 3")
    plain = entry(4, "§46/ust8", "8. …", label="§ 46 ust. 8")
    assert card_titles(plain, "Regulamin studiów") == ("§ 46 ust. 8", "Regulamin studiów")


def test_files_with_own_period_get_no_recent_change_or_pending_warnings():
    from prz_asystent.answering.checks import warnings

    price = entry(1, "plik:cennik_2026/§5/ust1", "1. Kaucja 1000 zł", label="§ 5 ust. 1", work="domy-studenckie",
                  document_title="Cennik", valid_from=date(2026, 10, 1))
    source = Source(1, Hit(price, 1.0, "wyszukiwanie"), "Domy studenckie")
    catalog = Catalog([price], {}, {"domy-studenckie": "Domy studenckie"})
    unknown = Metadata({"domy-studenckie": [(date(2025, 7, 15), None, ["Zarządzenie nr 73/2026"], None, None)]}, {})
    assert warnings([source], TODAY, None, unknown, catalog) == []


def test_recently_changed_provision_gets_no_recent_change_warning():
    from prz_asystent.answering.checks import warnings

    # Regulamin świadczeń zmieniony kilka dni przed pytaniem: bez „brzmienie zmieniło się niedawno” (usunięte), ale
    # przepis przyjęty i jeszcze nieobowiązujący nadal z datą wejścia w życie.
    recent = entry(1, "§28/ust6", "6. Oświadczenie o miejscu zamieszkania.", work="regulamin-swiadczen",
                   valid_from=date(2026, 10, 20), changed=True)
    later = entry(2, "§28/ust7", "7. Nowy termin.", work="regulamin-swiadczen", valid_from=date(2027, 1, 1),
                  adopted=date(2026, 10, 1))
    catalog = Catalog([recent, later], {}, {"regulamin-swiadczen": "Regulamin świadczeń"})
    cited = [Source(1, Hit(recent, 1.0, "wyszukiwanie"), "Regulamin świadczeń"),
             Source(2, Hit(later, 1.0, "wyszukiwanie", upcoming=True), "Regulamin świadczeń")]
    found = warnings(cited, TODAY, None, Metadata({}, {}), catalog)
    assert not any("niedawno" in text for text in found)
    assert any("1 stycznia 2027" in text for text in found)


def test_likely_target_of_suspicious_reference():
    entries = [
        entry(1, "§30/ust1", "W Uczelni jest stosowana następująca skala ocen"),
        entry(2, "§31/ust1", "Średnią wyznacza się jako średnią ważoną określoną wzorem"),
        entry(3, "§54/ust3", "średnią ustaloną według wzoru określonego w § 30 ust. 1"),
    ]
    catalog = Catalog(entries, {})
    found = likely_target(entries[2], "§30/ust1", "w przepisie docelowym nie ma pojęcia „wzoru”", catalog)
    assert found == "§31 ust1"


def test_act_list_is_readable_and_short():
    assert _act_list(["DU/2024/1897", "Zarządzenie nr 16/2026"]) == "Dz.U. 2024 poz. 1897, Zarządzenie nr 16/2026"
    assert _act_list(["a", "b", "c", "d", "e"]) == "a, b, c i 2 innych"


def rewrite(question: str):
    """Zrozumienie wiadomości (atrapa modelu): pytanie o przepisy w pełnym brzmieniu z rozmowy."""
    from prz_asystent.dialog.rozumienie import Zadanie, Zrozumienie

    return Zrozumienie(rozumiem=question, akt="prosba", zadania=[Zadanie(co="przepisy", pytanie=question)])


class FakeLLM:
    """Zwraca przygotowane obiekty zamiast wywoływać model; wyjątek z listy jest zgłaszany."""

    def __init__(self, replies: list) -> None:
        self.replies = list(replies)
        self.understanding = None  # zrozumienie podane w teście (inaczej — taśma z nagraniem Bielika)

    def structured(self, messages, schema, **kwargs):
        if schema.__name__ == "Zrozumienie":  # rozumienie wiadomości: nagranie Bielika (tests/tasma.py)
            if self.understanding is not None:
                return self.understanding
            import tasma

            return tasma.understanding(messages, schema)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        if kwargs.get("on_text"):  # jak prawdziwy klient: surowy JSON odpowiedzi na bieżąco
            kwargs["on_text"](reply.model_dump_json())
        return reply


class FakeSearcher:
    def __init__(self, result: SearchResult) -> None:
        self.result = result
        self.catalog = SimpleNamespace(titles={"regulamin-studiow": "Regulamin"}, short={"regulamin-studiow": "Regulamin"})
        self.config = SimpleNamespace(top_k=10, context_chars=12000)

    def search(self, question, day, cohort=None, group=None, faculty=None):
        return self.result


def assistant(result: SearchResult, replies: list) -> Assistant:
    settings = Settings(_env_file=None, search_verifier=None)
    return Assistant(searcher=FakeSearcher(result), llm=FakeLLM(replies), settings=settings, metadata=Metadata({}, {}))


def test_assistant_answers_with_verified_citation():
    hit = Hit(entry(46, "§46/ust8", "Student może otrzymać urlop nieuwarunkowany na okres nie dłuższy niż rok."), 5.0, "")
    result = SearchResult("q", TODAY, None, [], [], [hit], [], [], 5.0, {})
    draft = Draft(przepisy=[Evidence(nr=1, cytat="urlop nieuwarunkowany na okres nie dłuższy niż rok")],
                  podstawa="pelna", odpowiedz="Możesz dostać urlop nieuwarunkowany na nie dłużej niż rok [1].")

    response = assistant(result, [Analysis(), draft]).ask("Czy mogę iść na dziekankę?", TODAY)

    assert response.kind == "odpowiedz" and response.problems == []
    assert [c.source.hit.entry.unit for c in response.citations] == ["§46/ust8"]


def test_assistant_asks_for_cohort_and_survives_model_errors():
    fee = Hit(entry(1, "zal1/fragment1", "tabela opłat", cycle="2026/2027"), 1.0, "")
    needs = SearchResult("q", TODAY, None, [], [], [], [], [fee], None, {})
    assert assistant(needs, [Analysis()]).ask("Ile płacę za semestr?", TODAY).kind == "dopytanie"

    hit = Hit(entry(2, "§2/ust1", "treść"), 1.0, "")
    result = SearchResult("q", TODAY, None, [], [], [hit], [], [], 1.0, {})
    response = assistant(result, [LLMError("analiza"), LLMError("odpowiedź")]).ask("Czy mogę iść na dziekankę?", TODAY)
    assert response.kind == "blad" and len(response.problems) == 2


def test_imprecise_fragments_from_model_are_matched_to_question_words():
    question = "Studiuję zaocznie budownictwo pierwszego stopnia od 2024 roku. Ile płacę za semestr?"
    info = interpret(Analysis(data_stanu_prawnego="2024 rok", rozpoczecie_studiow="studiuję od 2024 roku"),
                     question, TODAY)
    assert info.cohort == "2024/2025" and info.day is None  # „2024 rok” to część wzmianki o roczniku, nie data

    question = "Ile kosztuje semestr zaocznych studiów drugiego stopnia z elektrotechniki dla rocznika 2026/2027?"
    info = interpret(Analysis(data_stanu_prawnego="2026/2027", rozpoczecie_studiow="rocznik 2026/2027"),
                     question, TODAY)
    assert info.cohort == "2026/2027" and info.day is None


def test_negative_answer_marked_as_no_basis_stays_an_answer():
    hit = Hit(entry(6, "§6/ust2", "2. Skargi anonimowe nie będą rozpatrywane.", work="przeciwdzialanie-mobbingowi"),
              5.0, "")
    result = SearchResult("q", TODAY, None, [], [], [hit], [], [], 5.0, {})
    negative = Draft(przepisy=[Evidence(nr=1, cytat="Skargi anonimowe nie będą rozpatrywane.")], podstawa="brak",
                     odpowiedz="Nie, skargi anonimowe nie są rozpatrywane.")
    refusal = Draft(przepisy=[Evidence(nr=1, cytat="Skargi anonimowe nie będą rozpatrywane.")], podstawa="brak",
                    odpowiedz="W dokumentach uczelni dostępnych w systemie nie ma odpowiedzi na to pytanie.")

    answered = assistant(result, [Analysis(), negative]).ask("Czy mogę złożyć anonimową skargę?", TODAY)
    refused = assistant(result, [Analysis(), refusal]).ask("Czy mogę złożyć anonimową skargę?", TODAY)

    assert answered.kind == "odpowiedz" and len(answered.citations) == 1
    assert refused.kind == "odmowa" and refused.citations == []


def test_verifier_refuses_when_no_result_concerns_the_question():
    hit = Hit(entry(5, "§5/ust1", "Opłata za legitymację wynosi 22 zł."), 1.0, "")
    result = SearchResult("q", TODAY, None, [], [], [hit], [], [], 1.0, {})
    helper = assistant(result, [Analysis()])  # bez odpowiedzi modelu: odmowa zapada przed nią
    helper.searcher.passage = lambda entry: entry.text
    helper.verifier = SimpleNamespace(scores=lambda question, passages: np.array([-3.2]))

    response = helper.ask("Ile kosztuje parking?", TODAY)

    assert response.kind == "odmowa" and response.relevance == -3.2


def test_partial_string_reads_unfinished_json_field():
    assert partial_string('{"przepisy": [], "podstawa": "pelna", "odpowiedz": "Tak, mo', "odpowiedz") == "Tak, mo"
    assert partial_string(r'{"odpowiedz": "Linia\npierwsza \"cytat\" \u017c', "odpowiedz") == 'Linia\npierwsza "cytat" ż'
    assert partial_string('{"odpowiedz": "kończy się na \\', "odpowiedz") == "kończy się na "
    assert partial_string('{"przepisy": [{"nr": 1', "odpowiedz") is None


def test_reply_to_cohort_question_completes_previous_question_and_progress_is_reported():
    fee = Hit(entry(1, "zal1/fragment1", "Budownictwo 3650 3100", cycle="2024/2025"), 3.0, "")
    result = SearchResult("q", TODAY, "2024/2025", [], [], [fee], [], [], 3.0, {})
    draft = Draft(przepisy=[Evidence(nr=1, cytat="Budownictwo 3650 3100")], podstawa="pelna",
                  odpowiedz="Opłata za semestr wynosi 3650 zł [1].")
    needs = SearchResult("q", TODAY, None, [], [], [], [], [fee], None, {})
    helper = assistant(result, [Analysis(), Analysis(), draft])
    asked: list[tuple] = []
    helper.searcher.search = lambda question, day, cohort=None, **options: asked.append((question, cohort)) or (
        result if cohort else needs)
    question = "Ile płacę za semestr zaocznego budownictwa?"
    helper.llm.understanding = Zrozumienie(rozumiem=question, akt="prosba", zadania=[Zadanie(co="przepisy")])
    first = helper.ask(question, TODAY)
    assert first.kind == "dopytanie" and first.state.pending is not None
    # Odpowiedź na dopytanie: model wskazuje pytanie z rozmowy i rocznik z wiadomości (ma w niej oparcie).
    helper.llm.understanding = Zrozumienie(rozumiem=f"{question} Rocznik 2024/2025.", akt="prosba",
                                           zadania=[Zadanie(co="przepisy", pytanie=question, rocznik="2024/2025")])
    events: list[tuple[str, dict]] = []
    response = helper.ask("2024/2025", TODAY, state=first.state,
                          progress=lambda event, data: events.append((event, data)))

    # Pytanie z dopytania uzupełnione brzmieniem odpowiedzi (droga prawna dostaje oba), rocznik z wiadomości.
    assert asked[-1] == ("Ile płacę za semestr zaocznego budownictwa? 2024/2025", "2024/2025")
    assert response.kind == "odpowiedz" and response.cohort == "2024/2025"
    # Etapy dla wskaźnika postępu i kroki rozumowania po kolei; szkic płynie przed kontrolą.
    order = [data.get("nazwa") or data.get("etap") for event, data in events if event in ("etap", "krok")]
    assert order == ["analiza", "analiza", "wyszukiwanie", "wyszukiwanie", "odpowiedz", "szkic", "sprawdzanie",
                     "kontrola"]
    assert "szkic" in [event for event, _ in events]
    # Pierwszy krok rozumowania: rozumienie wiadomości (decyzja 5 — „rozumiem” zawsze w „Pokaż rozumowanie”).
    assert [step.stage for step in response.steps] == ["analiza", "analiza", "wyszukiwanie", "szkic", "kontrola"]
    assert response.steps[0].title == "Rozumienie wiadomości"
    assert "Cykl kształcenia: 2024/2025." in response.steps[1].details
    assert response.steps[3].text == "Opłata za semestr wynosi 3650 zł."  # szkic bez numerów z listy dla modelu
    assert response.steps[4].details[0] == "Potwierdzone cytaty: 1 z 1 wskazanych przepisów."


def test_day_changed_in_app_wins_over_period_carried_from_conversation():
    hit = Hit(entry(1, "plik:porozumienie/fragment1", "Wysokość stypendium rektora wynosi miesięcznie 1460 zł"), 3.0, "")
    result = SearchResult("q", TODAY, None, [], [], [hit], [], [], 3.0, {})
    draft = Draft(przepisy=[Evidence(nr=1, cytat="stypendium rektora wynosi miesięcznie 1460 zł")], podstawa="pelna",
                  odpowiedz="Stypendium rektora wynosi 1460 zł miesięcznie [1].")
    carried = "Ile wynosi stypendium rektora w semestrze zimowym roku akademickiego 2026/2027?"
    period = Analysis(data_stanu_prawnego="w semestrze zimowym roku akademickiego 2026/2027")
    history = [Turn("Ile jest stypendium rektora?", "odpowiedz", "W semestrze zimowym 2026/2027 1400 zł.",
                    date(2026, 11, 7))]

    def run(selected: date, replies: list) -> tuple:
        helper = assistant(result, replies)
        # Interpreter tury (atrapa): pytanie o przepisy z okresem przeniesionym z rozmowy.
        helper.llm.understanding = rewrite(carried)
        searched: list[tuple] = []
        helper.searcher.search = lambda question, day, cohort=None: searched.append((question, day)) or result
        return helper.ask("Ile wynosi stypendium rektora", selected, history=history), searched

    # Dzień zmieniony w aplikacji (23.02.2026): okres dopisany z rozmowy nie nadpisuje go, pytanie zostaje oryginalne.
    response, searched = run(date(2026, 2, 23), [period, Analysis(), draft])
    assert searched == [("Ile wynosi stypendium rektora", date(2026, 2, 23))] and response.day == date(2026, 2, 23)
    assert not any("rozumiane" in note for note in response.notes)

    # Ten sam dzień co przy poprzednim pytaniu: okres z rozmowy obowiązuje („A w zimowym?” itp.).
    response, searched = run(date(2026, 11, 7), [period, draft])
    assert searched == [(carried, date(2026, 10, 1))]


def test_answer_about_one_of_several_joint_conditions_is_sent_back_for_the_rest():
    honours = ("3. Absolwent może otrzymać dyplom z wyróżnieniem, pod warunkiem, że spełnił niżej wymienione warunki:\n"
               "1) uzyskał średnią ocen z przebiegu studiów nie niższą niż 4,600;\n"
               "2) uzyskał ocenę „bardzo dobry” weryfikacji osiągniętych efektów uczenia się;\n"
               "3) złożył pracę dyplomową w regulaminowym terminie;\n"
               "4) postępował zgodnie z treścią ślubowania.")
    only_average = "Potrzebna jest średnia ocen z przebiegu studiów nie niższa niż 4,600 [1]."
    assert partial_conditions(honours, only_average) == [
        "uzyskał ocenę „bardzo dobry” weryfikacji osiągniętych efektów uczenia się",
        "złożył pracę dyplomową w regulaminowym terminie", "postępował zgodnie z treścią ślubowania"]
    everything = (only_average + " To nie jedyny warunek: trzeba też uzyskać ocenę bardzo dobry z weryfikacji "
                  "osiągniętych efektów uczenia się, złożyć pracę dyplomową w regulaminowym terminie i postępować "
                  "zgodnie z treścią ślubowania [1].")
    assert partial_conditions(honours, everything) is None
    # Wystarczy jeden z warunków: odpowiedź o jednym jest pełna.
    either = "2. Stypendium przysługuje, jeżeli student spełnia jeden z następujących warunków:\n1) ma orzeczenie;\n2) ma dziecko."
    assert partial_conditions(either, "Stypendium przysługuje, gdy student ma orzeczenie [1].") is None

    source = Source(1, Hit(entry(54, "§54/ust3", honours), 5.0, ""), "Regulamin")
    draft = Draft(przepisy=[Evidence(nr=1, cytat="nie niższą niż 4,600")], podstawa="pelna", odpowiedz=only_average)
    (problem,) = check(draft, [source], "Jaka średnia na dyplom z wyróżnieniem?").to_repair
    assert problem.startswith("przepis [1] stawia kilka warunków") and "ślubowania" in problem

    # Wszystkie warunki w jednym zdaniu: prośba o listę; zapisane jako lista „- …”: w porządku.
    draft = Draft(przepisy=[Evidence(nr=1, cytat="nie niższą niż 4,600")], podstawa="pelna", odpowiedz=everything)
    (problem,) = check(draft, [source], "Jaka średnia na dyplom z wyróżnieniem?").to_repair
    assert "zapisz te warunki jako listę" in problem
    listed = (only_average + " To nie jedyny warunek, trzeba też:\n- uzyskać ocenę bardzo dobry z weryfikacji "
              "osiągniętych efektów uczenia się [1],\n- złożyć pracę dyplomową w regulaminowym terminie [1],\n"
              "- postępować zgodnie z treścią ślubowania [1].")
    draft = Draft(przepisy=[Evidence(nr=1, cytat="nie niższą niż 4,600")], podstawa="pelna", odpowiedz=listed)
    assert check(draft, [source], "Jaka średnia na dyplom z wyróżnieniem?").to_repair == []
    # Lista zapisana przez model w jednej linii trafia do osobnych linii; zwykły myślnik zostaje.
    inline = (only_average + " Pozostałe warunki to: - uzyskanie oceny bardzo dobry z weryfikacji osiągniętych efektów "
              "uczenia się, - złożenie pracy dyplomowej w regulaminowym terminie, - postępowanie zgodnie z treścią "
              "ślubowania [1].")
    draft = Draft(przepisy=[Evidence(nr=1, cytat="nie niższą niż 4,600")], podstawa="pelna", odpowiedz=inline)
    checked = check(draft, [source], "Jaka średnia na dyplom z wyróżnieniem?")
    assert checked.to_repair == [] and checked.text.endswith(
        "Pozostałe warunki to:\n- uzyskanie oceny bardzo dobry z weryfikacji osiągniętych efektów uczenia się\n"
        "- złożenie pracy dyplomowej w regulaminowym terminie\n- postępowanie zgodnie z treścią ślubowania [1].")
    assert list_lines("To nie jedyny warunek - liczy się też ranking. Kwota: - 3870 zł.") == (
        "To nie jedyny warunek - liczy się też ranking. Kwota: - 3870 zł.")

    # Warunki tej samej sprawy w przepisie z listy, którego odpowiedź nie cytuje (pytanie o próg).
    threshold = Source(1, Hit(entry(33, "§33/ust2", "2. Za wyróżniające wyniki w nauce uważa się średnią ocen równą "
                                                    "co najmniej 4,001."), 5.0, ""), "Regulamin świadczeń")
    ranking = Source(2, Hit(entry(31, "§31/ust4", "4. Stypendium rektora może otrzymać student, który zajmie "
                                                  "odpowiednie miejsce na liście rankingowej oraz spełni następujące "
                                                  "warunki:\n1) zaliczy co najmniej pierwszy rok studiów;\n2) złoży "
                                                  "wniosek w terminie.", label="§ 31 ust. 4"), 4.0, ""),
                     "Regulamin świadczeń")
    draft = Draft(przepisy=[Evidence(nr=1, cytat="co najmniej 4,001")], podstawa="pelna",
                  odpowiedz="Potrzebna jest średnia co najmniej 4,001 [1].")
    (problem,) = check(draft, [threshold, ranking], "Jaką średnią trzeba mieć na stypendium rektora?").to_repair
    assert problem.startswith("przepis [2] stawia dla tej sprawy jeszcze inne warunki") and "pierwszy rok" in problem
    assert check(draft, [threshold, ranking], "Ile wynosi stypendium rektora?").to_repair == []
    # Przepis z listy wymieniony z nazwy zamiast numerem [n] trafia do podstawy prawnej.
    named = Draft(przepisy=[Evidence(nr=1, cytat="co najmniej 4,001")], podstawa="pelna",
                  odpowiedz="Średnia co najmniej 4,001 [1]. Trzeba też spełnić warunki z § 31 ust. 4 regulaminu.")
    assert list(check(named, [threshold, ranking], "Ile wynosi stypendium rektora?").citations) == [1, 2]


def test_fee_table_for_known_cohort_is_not_refused_by_verifier():
    fee = Hit(entry(7, "zal1/fragment1", "Informatyka 4100 3850", cycle="2024/2025"), 2.0, "")
    result = SearchResult("q", TODAY, "2024/2025", [], [], [fee], [], [], 2.0, {})
    draft = Draft(przepisy=[Evidence(nr=1, cytat="Informatyka 4100 3850")], podstawa="pelna",
                  odpowiedz="Za semestr informatyki pierwszego stopnia płacisz 4100 zł [1].")
    helper = assistant(result, [Analysis(), draft])
    helper.searcher.passage = lambda entry: entry.text
    helper.verifier = SimpleNamespace(scores=lambda question, passages: np.array([-1.3]))

    response = helper.ask("Ile kosztuje semestr zaocznej informatyki?", TODAY, "2024/2025")

    assert response.kind == "odpowiedz" and response.relevance == -1.3


def test_long_quote_is_shortened_to_word_boundary():
    evidence = Evidence(nr=1, cytat="słowo " * 60)
    assert len(evidence.cytat) <= 200 and evidence.cytat.endswith("słowo")
    draft = Draft(przepisy=[{"nr": n, "cytat": "x"} for n in range(5)], podstawa="pelna", odpowiedz="Tak [1].")
    assert [evidence.nr for evidence in draft.przepisy] == [0, 1, 2]


def test_approximate_text_warning_only_for_provisions_touched_by_unapplied_changes():
    from prz_asystent.answering.checks import warnings

    old = entry(1, "§29/ust8", "8. Student składa wniosek.", valid_from=date(2020, 1, 1))
    source = Source(1, Hit(old, 1.0, "wyszukiwanie"), "Regulamin")
    catalog = Catalog([source.hit.entry], {}, {"regulamin-studiow": "Regulamin studiów"})
    state = (date(2020, 1, 1), None, ["Zarządzenie nr 50/2019"], date(2019, 10, 1))

    attachments_only = Metadata({"regulamin-studiow": [(*state, ["zal8/"])]}, {})
    paragraph = Metadata({"regulamin-studiow": [(*state, ["§29"])]}, {})
    unknown = Metadata({"regulamin-studiow": [(*state, None)]}, {})

    assert warnings([source], TODAY, None, attachments_only, catalog) == []
    assert any("Zarządzenie nr 50/2019" in text for text in warnings([source], TODAY, None, paragraph, catalog))
    assert any("może się różnić" in text for text in warnings([source], TODAY, None, unknown, catalog))


def test_verifier_question_without_calendar_year_but_with_academic_year():
    from prz_asystent.answering.assistant import _YEAR

    assert _YEAR.sub("", "Ile wynosi wynagrodzenie profesora w 2026 roku?") == "Ile wynosi wynagrodzenie profesora?"
    assert _YEAR.sub("", "ile wynosi wynagrodzenie asystenta w 2026r?") == "ile wynosi wynagrodzenie asystenta?"
    assert _YEAR.sub("", "Stypendium rektora w semestrze zimowym 2025/2026?") == (
        "Stypendium rektora w semestrze zimowym 2025/2026?")


def test_conclusion_drawn_from_silence_of_provisions_is_sent_back():
    listed = [source(1, "Siłownia jest czynna od poniedziałku do piątku w godzinach 16–22.")]

    def problems(answer: str) -> list[str]:
        draft = Draft(przepisy=[Evidence(nr=1, cytat="Siłownia jest czynna")], podstawa="czesciowa", odpowiedz=answer)
        return [p for p in check(draft, listed, "Czy siłownia jest płatna?").to_repair if "milczą" in p]

    assert problems("Siłownia jest czynna w dni robocze [1]. Regulamin nie wspomina o opłatach za korzystanie "
                    "z siłowni, co sugeruje, że jest to usługa bezpłatna.")
    assert problems("Skoro regulamin nie przewiduje opłat, korzystanie jest bezpłatne [1].")
    # Stwierdzenie luki bez wniosku jest właściwą odpowiedzią.
    assert not problems("Regulamin nie określa, czy korzystanie z siłowni jest płatne; podaje tylko godziny [1].")
    assert not problems("Przepisy nie określają terminu, więc w tej sprawie warto zapytać w dziekanacie [1].")


def test_prompt_budget_shortens_long_provisions_and_drops_context_only_when_needed():
    from prz_asystent.answering import prompt

    filler = " ".join(f"Kierunek numer {n} ma limit miejsc ustalany przez dziekana." for n in range(400))
    long_text = filler + " Na informatykę obowiązuje próg 450 punktów rekrutacyjnych. " + filler
    hit = Hit(entry(1, "§1/ust5", long_text), 1.0, "wyszukiwanie")
    context = [Hit(entry(n, f"§{n}/ust1", "Sąsiedni ustęp. " * 300), 0.0, f"ten sam paragraf: § {n}")
               for n in range(2, 8)]
    large = SearchResult("Jaki jest próg na informatykę?", TODAY, None, [], [], [hit], context, [], 1.0, {})
    titles = {"regulamin-studiow": "Regulamin"}

    listed = sources(large, titles)

    assert prompt._size(listed) <= prompt.SOURCES_BUDGET
    first = listed[0]
    assert first.hit is hit and first.excerpt and "próg 450 punktów" in first.excerpt
    assert first.excerpt.startswith("[…] ") and first.excerpt.endswith(" […]")
    assert [s.number for s in listed] == list(range(1, len(listed) + 1))
    # Mniejszy prompt bez zmian: bez fragmentów i z całym kontekstem.
    unchanged = sources(SearchResult("q", TODAY, None, [], [], [context[0]], context[1:3], [], 1.0, {}), titles)
    assert len(unchanged) == 3 and all(s.excerpt is None for s in unchanged)


def test_repaired_answer_with_as_many_problems_must_keep_confirmed_quotes():
    from prz_asystent.answering.assistant import _better
    from prz_asystent.answering.checks import Checked

    first = Checked("a", {1: "cytat", 2: None}, ["problem"], [])
    assert _better(Checked("b", {}, [], []), first)  # mniej problemów
    assert not _better(Checked("b", {2: "inny"}, ["problem"], []), first)  # remis, zgubiony cytat [1]
    assert _better(Checked("b", {1: "cytat", 3: "nowy"}, ["inny problem"], []), first)
    assert not _better(Checked("b", {1: "cytat"}, ["p1", "p2"], []), first)


def test_sentence_taken_from_uncited_ustep_of_the_same_paragraph_adds_it_to_the_basis():
    texts = {
        1: "1. Suma punktów kwalifikacyjnych uzyskanych przez wnioskodawcę decyduje o miejscu na liście rankingowej.",
        2: "2. Łączna liczba punktów kwalifikacyjnych jest sumą punktów uzyskanych z tytułu wyróżniających wyników "
           "w nauce, osiągnięć naukowych lub artystycznych lub osiągnięć sportowych.",
        5: "5. Na podstawie zweryfikowanych przez rektora (komisję stypendialną) wniosków jest tworzona wstępna lista "
           "rankingowa, uszeregowana według uzyskanej liczby punktów kwalifikacyjnych w kolejności od najwyższej do "
           "najniższej. Lista zawiera wyłącznie numer albumu i uzyskaną przez studenta liczbę punktów.",
    }
    listed = [Source(n, Hit(entry(n, f"§37/ust{u}", text), 0.0, "wyszukiwanie"), "Regulamin")
              for n, (u, text) in enumerate(texts.items(), start=1)]
    draft = Draft(przepisy=[Evidence(nr=1, cytat="Suma punktów kwalifikacyjnych"),
                            Evidence(nr=2, cytat="Łączna liczba punktów kwalifikacyjnych")], podstawa="pelna",
                  odpowiedz="Wstępna lista powstaje z sumy punktów kwalifikacyjnych [1][2]. Lista jest uszeregowana "
                            "od najwyższej do najniższej liczby punktów i zawiera wyłącznie numer albumu oraz "
                            "uzyskaną liczbę punktów [1].")

    checked = check(draft, listed, "Jak tworzona jest wstępna lista rankingowa?")

    assert 3 in checked.citations and any("[3]" in note for note in checked.notes)
    # Zdanie zgodne z cytowanym przepisem niczego nie dodaje.
    plain = Draft(przepisy=[Evidence(nr=1, cytat="Suma punktów kwalifikacyjnych")], podstawa="pelna",
                  odpowiedz="O miejscu na liście rankingowej decyduje suma punktów kwalifikacyjnych [1].")
    assert set(check(plain, listed, "Co decyduje o miejscu?").citations) == {1}


def test_gendered_forms_are_replaced_without_asking_the_model():
    from prz_asystent.answering.checks import neutral_forms

    assert neutral_forms("Jeśli ukończyłeś studia, a potem wzięłaś urlop") == \
        "Jeśli ukończyłeś/ukończyłaś studia, a potem wziąłeś/wzięłaś urlop"
    assert neutral_forms("Mogłabyś złożyć wniosek, gdy poszedłeś na dziekankę") == \
        "Mógłbyś/Mogłabyś złożyć wniosek, gdy poszedłeś/poszłaś na dziekankę"
    assert neutral_forms("Gdy weszłaś do akademika.") == "Gdy wszedłeś/weszłaś do akademika."
    assert neutral_forms("Nie znalazłem przepisu. Sprawdziłam regulamin.") == \
        "Nie znaleziono przepisu. Sprawdzono regulamin."
    assert neutral_forms("Zrobiłeś(-aś) wszystko, ukończyłeś/ukończyłaś studia") == \
        "Zrobiłeś(-aś) wszystko, ukończyłeś/ukończyłaś studia"

    listed = [source(1, "Dyplom wydaje się po ukończeniu studiów.")]
    draft = Draft(przepisy=[Evidence(nr=1, cytat="Dyplom wydaje się")], podstawa="pelna",
                  odpowiedz="Dyplom dostaniesz, gdy ukończyłeś studia [1]. Był Pan w dziekanacie?")
    checked = check(draft, listed, "Kiedy dostanę dyplom?")

    assert "gdy ukończyłeś/ukończyłaś studia [1]" in checked.text
    gendered = [problem for problem in checked.to_repair if "płeć" in problem]
    assert len(gendered) == 1 and "Pan" in gendered[0]  # zostaje tylko to, czego nie da się zamienić


# --- Pytania porównujące lata i semestry ---------------------------------------------------------------------------

def test_comparison_periods_from_years_cycles_and_semesters():
    from prz_asystent.answering.question import comparison_periods

    today = date(2026, 11, 8)

    def labels(question: str) -> list[str]:
        return [period.label for period in comparison_periods(question, today)]

    # Rok kalendarzowy: semestr letni (od 1 marca) i zimowy (od 1 października) — porozumienia są na semestr.
    assert labels("Porównaj stypendia rektora w 2024 i 2025 roku") == [
        "semestr letni 2023/2024 (rok 2024)", "semestr zimowy 2024/2025 (rok 2024)",
        "semestr letni 2024/2025 (rok 2025)", "semestr zimowy 2025/2026 (rok 2025)"]
    assert labels("Jak zmieniło się stypendium socjalne między 2024 a 2025?") == labels("w 2024 i 2025 roku")
    # Rok akademicki: zimowy i letni; pytanie o jeden rodzaj semestru — tylko on.
    assert labels("Stypendium rektora 2024/2025 vs 2025/2026") == [
        "semestr zimowy 2024/2025", "semestr letni 2024/2025", "semestr zimowy 2025/2026", "semestr letni 2025/2026"]
    assert labels("Ile wynosiło stypendium w semestrze zimowym 2024/2025 i 2025/2026?") == [
        "semestr zimowy 2024/2025", "semestr zimowy 2025/2026"]
    assert labels("Czym różni się stypendium w semestrze zimowym i letnim 2024/2025?") == [
        "semestr zimowy 2024/2025", "semestr letni 2024/2025"]
    # Dni: środek semestru, a trwającego — dziś; granice semestrów.
    periods = comparison_periods("Porównaj semestr zimowy 2025/2026 i 2026/2027", today)
    assert [(p.day, p.start, p.end) for p in periods] == [
        (date(2025, 11, 15), date(2025, 10, 1), date(2026, 3, 1)), (today, date(2026, 10, 1), date(2027, 3, 1))]
    # Najwyżej 6 okresów.
    assert len(comparison_periods("Porównaj opłaty w 2022, 2023, 2024 i 2025", today)) == 6
    # Nie porównanie: jeden okres, dwa lata w różnych rolach, rok akademicki z łącznikiem.
    for question in ["Ile wynosi stypendium rektora w 2025 roku?", "Studiuję od 2024 roku, ile zapłacę w 2026?",
                     "Ile wynosi opłata dla cyklu 2024/2025 w roku 2026/2027?",
                     "Ile wynosi stypendium rektora w roku akademickim 2024-2025?",
                     "Ile wynosi stypendium w semestrze letnim 2025/2026?"]:
        assert comparison_periods(question, today) == [], question


def test_interpret_replaces_single_legal_day_with_compared_periods():
    analysis = Analysis(data_stanu_prawnego="w 2024 i 2025 roku", podpytania=["Ile w 2024?", "Ile w 2025?"])
    info = interpret(analysis, "Porównaj stypendium rektora w 2024 i 2025 roku", date(2026, 11, 8))
    assert len(info.periods) == 4 and info.day == info.periods[-1].day == date(2025, 11, 15)
    assert info.subquestions == [] and not any(note.startswith("Stan prawny") for note in info.notes)
    assert info.notes[-1].startswith("Porównanie okresów: semestr letni 2023/2024 (rok 2024); ")


def porozumienie(provision: int, semester: str, amount: int, start: date, end: date) -> Hit:
    text = f"Wysokość stypendium rektora w semestrze {semester} wynosi miesięcznie {amount} zł."
    return Hit(entry(provision, "plik:porozumienie/fragment1", text, work="swiadczenia-ustalenia",
                     document=f"por-{provision}", valid_from=start, valid_to=end, since=start, until=end,
                     document_title=f"Porozumienie w sprawie stypendium rektora w semestrze {semester}"),
               3.0, "wyszukiwanie")


def test_comparison_searches_each_period_and_marks_periods_in_prompt():
    from prz_asystent.answering.prompt import ComparisonDraft

    hits = {date(2024, 11, 15): porozumienie(1, "zimowym 2024/2025", 1000, date(2024, 10, 1), date(2025, 3, 1)),
            date(2025, 4, 15): porozumienie(2, "letnim 2024/2025", 1100, date(2025, 3, 1), date(2025, 10, 1)),
            date(2025, 11, 15): porozumienie(3, "zimowym 2025/2026", 1200, date(2025, 10, 1), date(2026, 3, 1))}
    searched: list[date] = []

    def search(question, day, cohort=None):
        searched.append(day)
        found = [hits[day]] if day in hits else []
        return SearchResult(question, day, cohort, [], [], found, [], [], 3.0 if found else None, {})

    draft = ComparisonDraft(przepisy=[Evidence(nr=n, cytat=f"wynosi miesięcznie {amount} zł")
                                      for n, amount in [(1, 1000), (2, 1100), (3, 1200)]], podstawa="czesciowa",
                            odpowiedz="W semestrze zimowym 2024/2025 stypendium wynosiło 1000 zł [1], w letnim 1100 zł "
                                      "[2], a w zimowym 2025/2026 1200 zł [3]. Dla semestru letniego 2023/2024 nie ma "
                                      "danych.")
    helper = assistant(SearchResult("q", TODAY, None, [], [], [], [], [], None, {}), [Analysis(), draft])
    helper.searcher.search = search
    helper.searcher.catalog.titles["swiadczenia-ustalenia"] = "Ustalenia w sprawie świadczeń"
    calls: list[tuple] = []
    structured = helper.llm.structured
    helper.llm.structured = lambda messages, schema, **kw: calls.append((messages, schema)) or structured(
        messages, schema, **kw)
    queries: list[str] = []
    helper.verifier = SimpleNamespace(scores=lambda query, passages: queries.append(query) or np.array([2.0]))
    helper.searcher.passage = lambda entry: entry.text

    response = helper.ask("Porównaj stypendium rektora w 2024 i 2025 roku", date(2026, 11, 8))

    # Każdy okres wyszukany osobno, wyniki połączone.
    assert sorted(searched) == [date(2024, 4, 15), date(2024, 11, 15), date(2025, 4, 15), date(2025, 11, 15)]
    assert response.kind == "odpowiedz" and len(response.citations) == 3 and len(response.periods) == 4
    # Weryfikator ocenia sam temat, bez lat.
    assert queries and "2024" not in queries[0] and "2025" not in queries[0]
    # Prompt: okresy zamiast jednego dnia, przy każdym przepisie jego okres; schemat z większą liczbą przepisów.
    messages, schema = calls[-1]  # pierwsze wywołanie to analiza pytania
    prompt = messages[1]["content"]
    assert schema is ComparisonDraft and "Stan prawny na dzień" not in prompt
    assert ("Porównywane okresy: semestr letni 2023/2024 (rok 2024) (od 1 marca 2024 r. do 30 września 2024 r.)"
            in prompt)
    assert "okres porównania: semestr zimowy 2024/2025 (rok 2024))" in prompt
    assert "Nie przenoś kwot" in prompt
    # Rozumowanie: okres bez przepisu wskazany wprost.
    search_step = next(step for step in response.steps if step.stage == "wyszukiwanie")
    assert "semestr letni 2023/2024 (rok 2024): brak przepisu z tego okresu." in search_step.details


def test_quote_with_other_semester_dates_does_not_confirm_twin_agreement():
    """Porozumienia z kolejnych semestrów różnią się tylko datami: cytat z datami jednego nie potwierdza drugiego,
    a dosłowny cytat z innego przepisu z listy przenosi odwołanie do niego."""
    twin = "Stypendium rektora w semestrze letnim student będzie otrzymywał przez okres 5 miesięcy od 1 marca {} r. do 31 lipca {} r."
    later, earlier = twin.format(2026, 2026), twin.format(2025, 2025)
    quote = earlier.removeprefix("Stypendium rektora ")
    assert contains(earlier, quote) and not contains(later, quote)
    assert contains(earlier, quote.replace("będzie otrzymywał", "otrzyma"))  # drobna różnica w słowach — wciąż cytat

    listed = [source(1, later), source(2, earlier)]
    draft = Draft(przepisy=[Evidence(nr=1, cytat=quote)], podstawa="pelna", odpowiedz="Stypendium wypłaca się 5 miesięcy [1].")
    checked = check(draft, listed, "")
    assert checked.citations == {2: quote} and "[2]" in checked.text


def test_comparison_answer_skipping_a_period_is_sent_back():
    from prz_asystent.answering.checks import mentions_period
    from prz_asystent.answering.question import comparison_periods

    periods = comparison_periods("Porównaj stypendium rektora w 2024 i 2025 roku", date(2026, 11, 8))
    text = ("W semestrze zimowym 2024/2025 stypendium wynosiło 1300 zł [1]. W semestrze zimowym i letnim 2024/25 "
            "wypłacano je przez 5 miesięcy [1].")
    assert [mentions_period(text, period) for period in periods] == [False, True, True, False]

    listed = [source(1, "Wysokość stypendium rektora wynosi miesięcznie 1300 zł."),
              source(2, "Wysokość stypendium rektora wynosi miesięcznie 1350 zł.")]
    leads = [(periods[0], []), (periods[1], [listed[0]]), (periods[2], [listed[0]]), (periods[3], [listed[1]])]
    draft = Draft(przepisy=[Evidence(nr=1, cytat="wynosi miesięcznie 1300 zł")], podstawa="pelna",
                  odpowiedz="W semestrze zimowym i letnim 2024/2025 stypendium wynosiło 1300 zł [1].")
    missing = [problem for problem in check(draft, listed, "", leads).to_repair if "pomija okres" in problem]
    assert len(missing) == 2
    assert missing[0].startswith("odpowiedź pomija okres semestr letni 2023/2024 (rok 2024): dopisz osobne zdanie")
    assert "przepis [2]" in missing[1] and "semestr zimowy 2025/2026" in missing[1]
    assert not [p for p in check(draft, listed, "").to_repair if "pomija okres" in p]  # bez porównania — bez kontroli
    # Oznaczenie z listy przepisów przepisane przez model do odpowiedzi znika.
    echo = draft.model_copy(update={"odpowiedz": "W semestrze zimowym 2024/2025 (okres porównania: semestr zimowy "
                                                 "2024/2025) stypendium wynosiło 1300 zł [1]."})
    assert check(echo, listed, "").text == "W semestrze zimowym 2024/2025 stypendium wynosiło 1300 zł [1]."


def test_comparison_claim_about_period_needs_provision_from_that_period():
    from prz_asystent.answering.question import comparison_periods

    periods = comparison_periods("Porównaj stypendium rektora w roku 2023/2024 i 2024/2025", date(2026, 11, 8))
    later = porozumienie(1, "zimowym 2024/2025", 1300, date(2024, 10, 1), date(2025, 3, 1))
    listed = [Source(1, later, "Ustalenia")]
    leads = [(period, [listed[0]] if period.start.year >= 2024 else []) for period in periods]
    quote = "wynosi miesięcznie 1300 zł"
    claim = ("W semestrze zimowym 2024/2025 i letnim 2024/2025 stypendium wynosiło 1300 zł [1]. Kwota była taka sama "
             "jak w semestrze zimowym i letnim 2023/2024.")
    problems = check(Draft(przepisy=[Evidence(nr=1, cytat=quote)], podstawa="pelna", odpowiedz=claim), listed, "",
                     leads).to_repair
    unbacked = [problem for problem in problems if "żaden cytowany przepis" in problem]
    assert len(unbacked) == 3  # oba semestry 2023/2024 i letni 2024/2025 (porozumienie jest tylko na zimowy)
    assert any("semestr zimowy 2023/2024" in problem for problem in unbacked)
    # Zdanie mówiące wprost, że danych nie ma, wystarcza.
    honest = ("W semestrze zimowym i letnim 2024/2025 stypendium wynosiło 1300 zł [1]. Dla semestru zimowego "
              "i letniego 2023/2024 w dokumentach nie ma danych o wysokości stypendium.")
    problems = check(Draft(przepisy=[Evidence(nr=1, cytat=quote)], podstawa="pelna", odpowiedz=honest), listed, "",
                     leads).to_repair
    assert [problem for problem in problems if "okres" in problem] == [
        next(p for p in problems if "semestr letni 2024/2025" in p)]


def test_amount_in_sentence_about_period_must_come_from_that_period():
    from prz_asystent.answering.question import comparison_periods

    periods = comparison_periods("Porównaj stypendium rektora w roku 2023/2024 i 2024/2025", date(2026, 11, 8))
    rules = Source(1, Hit(entry(1, "§40", "Student ponownie składa wniosek o stypendium rektora.", work="swiadczenia",
                                valid_from=date(2023, 10, 1), valid_to=date(2025, 1, 28), since=date(2023, 10, 1),
                                until=date(2025, 1, 28)), 3.0, "wyszukiwanie"), "Regulamin świadczeń")
    winter = Source(2, porozumienie(2, "zimowym 2024/2025", 1300, date(2024, 10, 1), date(2025, 3, 1)), "Ustalenia")
    summer = Source(3, porozumienie(3, "letnim 2024/2025", 1300, date(2025, 3, 1), date(2025, 10, 1)), "Ustalenia")
    listed = [rules, winter, summer]
    leads = [(period, []) for period in periods]
    evidence = [Evidence(nr=1, cytat="ponownie składa wniosek"), Evidence(nr=2, cytat="wynosi miesięcznie 1300 zł"),
                Evidence(nr=3, cytat="wynosi miesięcznie 1300 zł")]
    copied = ("W semestrze zimowym i letnim 2023/2024 stypendium wynosiło 1300 zł miesięcznie [1]. W semestrze "
              "zimowym i letnim 2024/2025 wynosiło 1300 zł [2, 3].")
    problems = check(Draft(przepisy=evidence, podstawa="pelna", odpowiedz=copied), listed, "", leads).to_repair
    assert [p for p in problems if "okres" in p] == [
        "liczby 1300 w zdaniu o okresie semestr zimowy 2023/2024, semestr letni 2023/2024 nie ma w cytowanych "
        "przepisach z tego okresu: podaj dla tego okresu tylko to, co mówią przepisy z tego okresu, albo napisz, że "
        "dla niego w dokumentach dostępnych w systemie nie ma tych danych"]
    # Zdanie o dwóch okresach: liczby z przepisów któregoś z nich („wzrosło z 1300 zł do 1350 zł”).
    raised = porozumienie(4, "zimowym 2025/2026", 1350, date(2025, 10, 1), date(2026, 3, 1))
    pair = comparison_periods("Porównaj stypendium w semestrze zimowym 2024/2025 i 2025/2026", date(2026, 11, 8))
    both = [winter, Source(4, raised, "Ustalenia")]
    text = "Między semestrem zimowym 2024/2025 a zimowym 2025/2026 stypendium wzrosło z 1300 zł do 1350 zł [2, 4]."
    draft = Draft(przepisy=[Evidence(nr=2, cytat="wynosi miesięcznie 1300 zł"),
                            Evidence(nr=4, cytat="wynosi miesięcznie 1350 zł")], podstawa="pelna", odpowiedz=text)
    assert not [p for p in check(draft, both, "", [(p, []) for p in pair]).to_repair if "okres" in p]


def test_markers_attached_to_sentences_with_amounts_from_their_provisions():
    from prz_asystent.answering.checks import attach_markers
    from prz_asystent.answering.question import comparison_periods

    periods = comparison_periods("Porównaj stypendium rektora w roku 2024/2025 i 2025/2026", date(2026, 11, 8))
    cited = [Source(1, porozumienie(1, "zimowym 2024/2025", 1300, date(2024, 10, 1), date(2025, 3, 1)), "U"),
             Source(2, porozumienie(2, "letnim 2024/2025", 1300, date(2025, 3, 1), date(2025, 10, 1)), "U"),
             Source(3, porozumienie(3, "zimowym 2025/2026", 1350, date(2025, 10, 1), date(2026, 3, 1)), "U"),
             Source(4, porozumienie(4, "letnim 2025/2026", 1470, date(2026, 3, 1), date(2026, 10, 1)), "U")]
    text = ("W semestrze zimowym 2024/2025 stypendium wynosiło 1300 zł miesięcznie. W semestrze letnim 2024/2025 "
            "wynosiło 1300 zł. W semestrze zimowym 2025/2026 wynosiło 1350 zł [3]. W semestrze letnim 2025/2026 "
            "wynosiło 1470 zł.\nMiędzy semestrem letnim 2024/2025 a letnim 2025/2026 stypendium wzrosło z 1300 zł "
            "do 1470 zł. Dla semestru zimowego 2023/2024 nie ma danych o kwocie 1300 zł.")
    assert attach_markers(text, cited, {}, periods) == (
        "W semestrze zimowym 2024/2025 stypendium wynosiło 1300 zł miesięcznie [1]. W semestrze letnim 2024/2025 "
        "wynosiło 1300 zł [2]. W semestrze zimowym 2025/2026 wynosiło 1350 zł [3]. W semestrze letnim 2025/2026 "
        "wynosiło 1470 zł [4].\nMiędzy semestrem letnim 2024/2025 a letnim 2025/2026 stypendium wzrosło z 1300 zł "
        "do 1470 zł [2, 4]. Dla semestru zimowego 2023/2024 nie ma danych o kwocie 1300 zł.")
    # Bez porównania: liczba w jednym przepisie — odwołanie; w trzech — bez odwołania (nie wiadomo, który);
    # liczba z pytania i zdanie bez liczb — bez odwołania.
    fees = [source(1, "Opłata za semestr wynosi 3870 zł."), source(2, "Opłata za egzamin wynosi 200 zł."),
            source(3, "Kara wynosi 200 zł."), source(4, "Zwrot wynosi 200 zł.")]
    plain = "Semestr kosztuje 3870 zł. Opłata wynosi 200 zł. Rocznik 2025/2026 płaci tyle samo. Wniosek składa się w USOS."
    assert attach_markers(plain, fees, {}, [], "Ile kosztuje semestr dla rocznika 2025/2026?") == (
        "Semestr kosztuje 3870 zł [1]. Opłata wynosi 200 zł. Rocznik 2025/2026 płaci tyle samo. Wniosek składa się "
        "w USOS.")
    # Przy kilku przepisach z liczbą rozstrzyga potwierdzony cytat.
    assert attach_markers("Opłata wynosi 200 zł.", fees, {3: "Kara wynosi 200 zł."}, []) == "Opłata wynosi 200 zł [3]."
    # Zdanie bez liczb: przepis, którego treść wyraźnie powtarza; w punkcie listy — bez odwołania.
    leave = [source(1, "Student, który zaliczył co najmniej pierwszy rok studiów na studiach pierwszego stopnia, może "
                       "otrzymać urlop nieuwarunkowany."), source(2, "Urlopu udziela dziekan na wniosek studenta.")]
    said = "Możesz wziąć urlop nieuwarunkowany po zaliczeniu co najmniej pierwszego roku studiów pierwszego stopnia."
    assert attach_markers(said, leave, {}, []) == said[:-1] + " [1]."
    point = "- urlop nieuwarunkowany po zaliczeniu co najmniej pierwszego roku studiów pierwszego stopnia"
    assert attach_markers(point, leave, {}, []) == point
    assert attach_markers("Wniosek złożysz w dziekanacie.", leave, {}, []) == "Wniosek złożysz w dziekanacie."
    # Skróty: „ul. Powstańców” nie kończy zdania, a odwołanie po „2025 r.” stoi za kropką skrótu.
    office = [source(1, "Wniosek składa się w Biurze Pomocy Materialnej, ul. Powstańców Warszawy 12, do 15 października "
                        "2025 r.")]
    assert attach_markers("Wniosek złóż w biurze, ul. Powstańców Warszawy 12, do 15 października 2025 r.", office, {},
                          []) == "Wniosek złóż w biurze, ul. Powstańców Warszawy 12, do 15 października 2025 r. [1]"
    # „r. do” w środku zdania i „p. I” (piętro) też nie dzielą zdania.
    assert attach_markers("Od 15 października 2025 r. do 12 dnia, budynek J p. I, pokój 12.", office, {}, []) == (
        "Od 15 października 2025 r. do 12 dnia, budynek J p. I, pokój 12 [1].")


def test_subquestions_without_fragments_and_split_off_periods():
    from prz_asystent.answering.question import useful_subquestions

    def kept(question: str, parts: list[str]) -> list[str]:  # pytanie tylko dla czytelności przypadków
        return useful_subquestions(parts)

    # Fragmenty pytania zamiast pytań.
    assert kept("Ile wynosi opłata za miejsce w pokoju dwuosobowym w akademiku w roku 2026/2027?",
                ["Ile wynosi opłata za miejsce w pokoju dwuosobowym", "w akademiku", "w roku 2026/2027"]) == []
    assert kept("Czy mogę złożyć anonimową skargę na mobbing na Politechnice Rzeszowskiej?",
                ["Czy mogę złożyć anonimową skargę na mobbing?", "Na Politechnice Rzeszowskiej?"]) == []
    # Odcięty rocznik albo okres tej samej sprawy.
    assert kept("Ile kosztuje semestr informatyki na studiach niestacjonarnych dla rocznika 2025/2026?",
                ["Ile kosztuje semestr informatyki na studiach niestacjonarnych?",
                 "Jaki jest koszt semestru dla rocznika 2025/2026?"]) == []
    assert kept("Czy mogę wziąć urlop dziekański po pierwszym roku?",
                ["Czy mogę wziąć urlop dziekański?", "Po którym roku mogę wziąć urlop dziekański?"]) == []
    # Część, która dodaje tylko okres, odpada; pozostałe zostają. Dopiski i parafrazy modelu też zostają — działają
    # jak rozszerzenie zapytania (ich odrzucanie pogorszyło ewaluację).
    additions = ["Ile wynosi opłata za semestr niestacjonarnych studiów pierwszego stopnia",
                 "Czy opłata różni się w zależności od kierunku studiów",
                 "Czy są dostępne zniżki lub stypendia dla studentów niestacjonarnych"]
    assert kept("Ile wynosi opłata za semestr niestacjonarnych studiów pierwszego stopnia na budownictwie?",
                additions) == additions
    transfer =["Jakie są warunki przeniesienia studenta z innej uczelni na Politechnikę Rzeszowską?",
                "Jak ustala się różnice programowe przy przeniesieniu na Politechnikę Rzeszowską?",
                "Na który semestr można przenieść się na Politechnikę Rzeszowską?"]
    assert kept("Jakie są warunki i procedura przeniesienia studenta z innej uczelni na Politechnikę Rzeszowską, "
                "w tym ustalenie różnic programowych i semestru rozpoczęcia studiów?", transfer) == transfer[:2]
    # Osobne sprawy zostają (także różniące się tylko słowem pytającym; „powód” i „powodu” to ten sam wyraz).
    for question, parts in [
        ("Ile wynosi stypendium rektora i jak złożyć wniosek?",
         ["Ile wynosi stypendium rektora?", "Jak złożyć wniosek o stypendium rektora?"]),
        ("Co to jest praca dyplomowa i jakie umiejętności powinna prezentować?",
         ["Co to jest praca dyplomowa?", "Jakie umiejętności powinna prezentować praca dyplomowa?"]),
        ("Kiedy i kto może odbywać staż studencki na studiach drugiego stopnia?",
         ["Kiedy można odbywać staż studencki na studiach drugiego stopnia?",
          "Kto może odbywać staż studencki na studiach drugiego stopnia?"]),
        ("Czy po pierwszym roku mogę iść na dziekankę bez podawania powodu?",
         ["Czy mogę iść na dziekankę?", "Czy muszę podawać powód?"]),
    ]:
        assert kept(question, parts) == parts, question


def test_rewritten_question_keeps_the_periods_the_person_named():
    hit = porozumienie(1, "zimowym 2024/2025", 1300, date(2024, 10, 1), date(2025, 3, 1))
    draft = Draft(przepisy=[], podstawa="brak", odpowiedz="Nie ma danych.")
    helper = assistant(SearchResult("q", TODAY, None, [], [], [hit], [], [], 3.0, {}), [Analysis(), draft])
    helper.llm.understanding = rewrite("Jakie są różnice w stypendium w roku 2024/2025 w porównaniu do 2023/2024?")
    history = [Turn("Ile kosztuje informatyka?", "odpowiedz", "3870 zł.", date(2026, 11, 8))]
    response = helper.ask("Porównaj stypendium rektora w 2024 i 2025 roku", date(2026, 11, 8), history=history)
    assert response.asked == "Porównaj stypendium rektora w 2024 i 2025 roku"
    assert [period.label for period in response.periods][0] == "semestr letni 2023/2024 (rok 2024)"


def test_comparison_draft_allows_six_provisions_and_default_draft_three():
    from prz_asystent.answering.prompt import ComparisonDraft

    many = {"przepisy": [{"nr": n, "cytat": "x"} for n in range(1, 9)], "podstawa": "pelna", "odpowiedz": "x"}
    assert len(ComparisonDraft.model_validate(many).przepisy) == 6
    assert len(Draft.model_validate(many).przepisy) == 3
    assert ComparisonDraft.model_json_schema()["properties"]["przepisy"]["maxItems"] == 6


def test_merge_keeps_one_copy_of_unchanged_wording_and_prefers_current():
    from prz_asystent.answering.assistant import merge

    text = "Student może otrzymać urlop nieuwarunkowany."
    later = Hit(entry(10, "§46/ust8", text), 4.0, "wyszukiwanie", upcoming=True)
    current = Hit(entry(11, "§46/ust8", text, document="rs2025"), 3.0, "wyszukiwanie")
    other = Hit(entry(12, "§47/ust1", "Inny przepis."), 2.0, "wyszukiwanie")
    main = SearchResult("q", TODAY, None, [], [], [later, other], [], [], 4.0, {})
    part = SearchResult("q", TODAY, None, [], [], [current], [], [], 3.0, {})
    merged = merge(main, [part], top_k=10, context_chars=1000)
    assert [hit.entry.provision for hit in merged.hits] == [11, 12] and not merged.hits[0].upcoming


def test_check_details_name_provisions_and_drop_instructions_for_the_model():
    from prz_asystent.answering.assistant import _check_details
    from prz_asystent.answering.checks import Checked

    listed = [source(1, "Opłata wynosi 100 zł.")]
    checked = Checked("tekst", {1: "Opłata wynosi 100 zł."}, to_repair=[
        "liczby 150 nie ma w cytowanych przepisach",
        "ogólnik „o ile spełniasz warunki” zamiast warunków z przepisu [1]: nazwij je wprost, z odwołaniem [1]"])
    details = _check_details(checked, listed)
    assert details[:2] == ["Potwierdzone cytaty: 1 z 1 wskazanych przepisów.",
                           "Do poprawy: liczby 150 nie ma w cytowanych przepisach."]
    assert details[2].startswith("Do poprawy: ogólnik „o ile spełniasz warunki” zamiast warunków z przepisu „")
    assert "[1]" not in details[2] and "nazwij" not in details[2]


# --- Porównania względne („teraz a rok wcześniej”) ----------------------------------------------------------------

def test_relative_comparison_periods_are_counted_from_the_selected_day():
    from prz_asystent.answering.question import comparison_periods, comparison_topic

    def labels(question: str, day: date = date(2026, 11, 8)) -> list[str]:
        return [period.label for period in comparison_periods(question, day)]

    # 8.11.2026: obecny semestr zimowy 2026/2027 i oba semestry poprzedniego roku akademickiego.
    assert labels("ile wynosi stypendium teraz a rok wcześniej?") == [
        "semestr zimowy 2025/2026 (rok wcześniej)", "semestr letni 2025/2026 (rok wcześniej)",
        "semestr zimowy 2026/2027 (obecnie)"]
    periods = comparison_periods("ile wynosi stypendium teraz a rok wcześniej?", date(2026, 11, 8))
    assert periods[-1].day == date(2026, 11, 8)  # trwający semestr — według wybranego dnia
    # W semestrze letnim „teraz” to semestr letni, a „rok wcześniej” — rok akademicki 2024/2025.
    assert labels("ile wynosi stypendium teraz a rok wcześniej?", date(2026, 4, 20)) == [
        "semestr zimowy 2024/2025 (rok wcześniej)", "semestr letni 2024/2025 (rok wcześniej)",
        "semestr letni 2025/2026 (obecnie)"]
    assert labels("Ile wynosi stypendium w tym semestrze, a ile w poprzednim semestrze?") == [
        "semestr letni 2025/2026 (poprzedni semestr)", "semestr zimowy 2026/2027 (obecnie)"]
    # Jedno określenie względne i wyraźne porównanie — z obecnym semestrem; z rokiem z cyfr — porównanie.
    assert labels("Czy stypendium wzrosło w porównaniu z zeszłym rokiem?")[-1] == "semestr zimowy 2026/2027 (obecnie)"
    assert labels("Porównaj opłatę teraz i w 2023 roku") == [
        "semestr letni 2022/2023 (rok 2023)", "semestr zimowy 2023/2024 (rok 2023)", "semestr zimowy 2026/2027 (obecnie)"]
    # Bez porównania: jedno określenie bez porównania wartości, pytanie o zmiany, „teraz” samo.
    for question in ["Ile wynosiło stypendium w zeszłym roku?", "Jakie zmiany wprowadzono w regulaminie w zeszłym roku?",
                     "Czy teraz mogę wziąć dziekankę?"]:
        assert labels(question) == [], question
    assert comparison_topic("ile wynosi stypendium rektora teraz a rok wcześniej?") == "ile wynosi stypendium rektora?"


def test_conversation_keeps_relative_comparison_when_rewrite_turns_it_into_years():
    hit = porozumienie(1, "zimowym 2026/2027", 1400, date(2026, 10, 1), date(2027, 3, 1))
    draft = Draft(przepisy=[Evidence(nr=1, cytat="wynosi miesięcznie 1400 zł")], podstawa="czesciowa",
                  odpowiedz="W semestrze zimowym 2026/2027 stypendium wynosi 1400 zł [1].")
    history = [Turn("Ile wynosi stypendium rektora?", "odpowiedz", "1400 zł.", date(2026, 11, 8))]
    # Dopowiedzenie: przepisanie dodaje temat, ale zamienia „teraz a rok wcześniej” na lata — okresy z jej słów.
    helper = assistant(SearchResult("q", TODAY, None, [], [], [hit], [], [], 3.0, {}), [Analysis(), draft, draft])
    helper.llm.understanding = rewrite("Ile wynosi stypendium rektora w roku 2026 i 2025?")
    response = helper.ask("A teraz a rok wcześniej?", date(2026, 11, 8), history=history)
    assert response.asked == "Ile wynosi stypendium rektora w roku 2026 i 2025?"
    assert [period.label for period in response.periods] == [
        "semestr zimowy 2025/2026 (rok wcześniej)", "semestr letni 2025/2026 (rok wcześniej)",
        "semestr zimowy 2026/2027 (obecnie)"]
    # Pytanie z własnym tematem: przepisanie zmieniające okresy jest cofane.
    helper = assistant(SearchResult("q", TODAY, None, [], [], [hit], [], [], 3.0, {}), [Analysis(), draft, draft])
    helper.llm.understanding = rewrite("Ile wynosi stypendium rektora w 2026/2027 i 2025/2026?")
    response = helper.ask("Ile wynosi stypendium rektora teraz a rok wcześniej?", date(2026, 11, 8), history=history)
    assert response.asked == "Ile wynosi stypendium rektora teraz a rok wcześniej?" and len(response.periods) == 3


# --- Kierunek z pytania a wiersze tabeli opłat ------------------------------------------------------------------

PART_TIME_FEES = """Opłaty za usługi edukacyjne związane z kształceniem na studiach niestacjonarnych
(opłata za semestr w zł)
Kierunek Poziom studiów
studia I stopnia studia II stopnia
Wydział Budownictwa, Inżynierii Środowiska i Architektury
Budownictwo 3650 3100
Inżynieria środowiska 3650 3050
Wydział Mechaniczno-Technologiczny w Stalowej Woli
Inteligentne systemy i technologie
produkcji 4150 -
Mechanika i budowa maszyn - 4100"""


def test_fee_from_another_course_when_asked_course_is_only_in_faculty_name():
    from prz_asystent.answering.courses import course_problems

    fees = source(3, PART_TIME_FEES)
    # „architektóry” (z literówką) jest tylko w nazwie wydziału: 3100 zł to Budownictwo II stopnia.
    problems = course_problems("Ile kosztuje semestr zaocznej architektóry 2 stopień?",
                               "Opłata za semestr architektury II stopnia wynosi 3100 zł [3].", [fees])
    assert len(problems) == 1 and "„architektóry”" in problems[0] and "tylko w nazwie wydziału" in problems[0]
    # Kierunek z kreską w kolumnie pytanego poziomu.
    problems = course_problems("Ile kosztują zaocznie inteligentne systemy i technologie produkcji II stopnia?",
                               "Opłata wynosi 4150 zł [3].", [fees])
    assert len(problems) == 1 and "„studia II stopnia” kreskę" in problems[0]
    # Bez problemu: kierunek jest w tabeli; odpowiedź bez kwoty; miejsce („w Stalowej Woli”) to nie kierunek;
    # pytanie samo nazywa wydział.
    for question, answer in [("Ile kosztuje budownictwo II stopnia zaocznie?", "Opłata wynosi 3100 zł [3]."),
                             ("Ile kosztuje zaocznie architektura?", "W tabeli opłat nie ma kierunku Architektura."),
                             ("Ile kosztują studia zaoczne w Stalowej Woli?", "Opłata wynosi 4150 zł [3]."),
                             ("Ile kosztuje mechanika i budowa maszyn II stopnia?", "Opłata wynosi 4100 zł [3]."),
                             ("Ile kosztuje kierunek na Wydziale Budownictwa, Inżynierii Środowiska i Architektury?",
                              "Opłata wynosi 3650 zł [3].")]:
        assert course_problems(question, answer, [fees]) == [], question

    # W całej kontroli: prośba o poprawkę z oznaczeniem przepisu.
    draft = Draft(przepisy=[Evidence(nr=3, cytat="Budownictwo 3650 3100")], podstawa="pelna",
                  odpowiedz="Opłata za semestr architektury II stopnia wynosi 3100 zł [3].")
    checked = check(draft, [source(1, "Inny przepis."), source(2, "Inny przepis."), fees],
                    "Ile kosztuje semestr zaocznej architektóry 2 stopień?")
    assert any("tabeli opłat [3]" in problem for problem in checked.to_repair)
