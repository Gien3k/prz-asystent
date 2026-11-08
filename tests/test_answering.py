from datetime import date
from types import SimpleNamespace

import numpy as np

from prz_asystent.answering.assistant import Assistant
from prz_asystent.answering.checks import (Metadata, _act_list, check, contains, likely_target, list_lines, numbers,
                                          partial_conditions)
from prz_asystent.answering.prompt import Draft, Evidence, Source, partial_string, sources, validity
from prz_asystent.answering.question import Analysis, Standalone, Turn, cohort_of, interpret, legal_day
from prz_asystent.config import Settings
from prz_asystent.llm import LLMError
from prz_asystent.retrieval.catalog import Catalog, Entry
from prz_asystent.retrieval.search import Hit, SearchResult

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


class FakeLLM:
    """Zwraca przygotowane obiekty zamiast wywoływać model; wyjątek z listy jest zgłaszany."""

    def __init__(self, replies: list) -> None:
        self.replies = list(replies)

    def structured(self, messages, schema, **kwargs):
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

    def search(self, question, day, cohort=None):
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
    response = assistant(result, [LLMError("analiza"), LLMError("odpowiedź")]).ask("Pytanie?", TODAY)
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
    helper = assistant(result, [Analysis(), draft])
    asked: list[tuple] = []
    helper.searcher.search = lambda question, day, cohort=None: asked.append((question, cohort)) or result
    events: list[str] = []

    history = [Turn("Ile płacę za semestr zaocznego budownictwa?", "dopytanie")]
    response = helper.ask("2024/2025", TODAY, history=history, progress=lambda event, data: events.append(event))

    assert asked == [("Ile płacę za semestr zaocznego budownictwa?", "2024/2025")]
    assert response.kind == "odpowiedz" and response.cohort == "2024/2025"
    assert events[:3] == ["etap", "etap", "etap"] and "szkic" in events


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
        searched: list[tuple] = []
        prompts: list[str] = []
        structured = helper.llm.structured
        helper.llm.structured = lambda messages, schema, **kw: prompts.append(messages[0]["content"]) or structured(
            messages, schema, **kw)
        helper.searcher.search = lambda question, day, cohort=None: searched.append((question, day)) or result
        return helper.ask("Ile wynosi stypendium rektora", selected, history=history), searched, prompts

    # Dzień zmieniony w aplikacji (23.02.2026): okres dopisany z rozmowy nie nadpisuje go, pytanie zostaje oryginalne.
    response, searched, prompts = run(date(2026, 2, 23), [Standalone(pytanie=carried), period, Analysis(), draft])
    assert searched == [("Ile wynosi stypendium rektora", date(2026, 2, 23))] and response.day == date(2026, 2, 23)
    assert "zmieniła dzień" in prompts[0] and not any("rozumiane" in note for note in response.notes)

    # Ten sam dzień co przy poprzednim pytaniu: okres z rozmowy obowiązuje („A w zimowym?” itp.).
    response, searched, prompts = run(date(2026, 11, 7), [Standalone(pytanie=carried), period, draft])
    assert searched == [(carried, date(2026, 10, 1))] and "zmieniła dzień" not in prompts[0]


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
