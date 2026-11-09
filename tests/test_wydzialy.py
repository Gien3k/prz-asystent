"""Etap H: dane wydziałów (wykaz formularzy, zagadnienia na egzamin dyplomowy), efekty kierunkowe KRK, kalendarz
semestrów USOS, program Szkoły Doktorskiej, nazwy potoczne kierunków i przedmiotów oraz ich użycie w odpowiedzi —
na fikcyjnych stronach w układzie stron uczelni i KRK, bez sieci."""

import sqlite3
from datetime import date
from types import SimpleNamespace

from prz_asystent.answering.assistant import Assistant
from prz_asystent.answering.checks import Metadata
from prz_asystent.answering.faculty import (asked_faculty, asked_matters, asks_topics, faculty_of, forms_card,
                                            missing_form, topics_card, topics_data)
from prz_asystent.answering.prompt import Draft
from prz_asystent.answering.question import Analysis
from prz_asystent.config import Settings
from prz_asystent.programs.match import Studies, expand_course_aliases, mentioned_programs
from prz_asystent.retrieval.query import Glossary
from prz_asystent.retrieval.search import FACULTY_PENALTY, work_faculties
from prz_asystent.studia import doktorska, krk, wydzialy
from prz_asystent.studia.store import SCHEMA, CourseRow, Studia
from test_fees import FeeSearcher, RecordingLLM

DAY = date(2026, 11, 9)
SITE = "https://weii.prz.edu.pl"
FILES_PAGE = f"""<html><body><div id="module-description-content"><h2>Do pobrania</h2><ul>
<li><a href="/fcp/abc/do_pobrania/01_wniosek_o_rejestracje_z_dlugiem_dopuszczalnym_260109_3.docx">Wniosek o wpisanie
 na kolejny semestr z długiem dopuszczalnym</a></li>
<li><a href="/fcp/abc/do_pobrania/04_wniosek_o_urlop_260109_2.docx">Wniosek o urlop dziekański</a></li>
<li><a href="/fcp/abc/do_pobrania/ios_wniosek_231012.pdf">Wniosek o udzielenie zgody na indywidualną organizację
 studiów (IOS)</a></li>
<li><a href="/fcp/abc/zarzadzenie_nr_108_rektora_prz.pdf">zarządzenie Rektora nr 108/2021</a></li>
<li><a href="/fcp/abc/lista_tematow.doc">Formularz zgłoszenia tematów (dla nauczycieli)</a></li>
<li><a href="/fcp/abc/zalacznik_nr_1_do_zarzadzenia_nr_39_2.docx">Skierowanie</a></li>
</ul></div></body></html>"""
CONFIG = {
    "formularze": {
        "strony": {"WEiI": [{"url": f"{SITE}/studenci/do-pobrania", "kategoria": "dziekanat"}],
                   "WZ": [{"url": "https://wz.prz.edu.pl/studenci/do-pobrania", "kategoria": "dziekanat"}]},
        "wzor": r"(?i)indywidualn\w*.organizacj|wniosek|skierowani|formularz",
        "nie": r"(?i)zarz[aą]dzeni(?!.*(?:umowa|skierowani))|uchwa[lł]",
        "nie_opis": r"(?i)dla\s+nauczycieli",
        "sprawy": {
            "dlug": {"nazwa": "wpis z długiem", "tytul": "d[lł]ug", "pytanie": r"\bdług\w*|\bwarun(?!k)\w*"},
            "urlop": {"nazwa": "urlop od zajęć", "tytul": "urlop", "pytanie": r"\burlop\w*|\bdziekank\w*"},
            "ios": {"nazwa": "IOS", "tytul": r"indywidualn\w*.organizacj|\bios\b|_ios_|^ios_",
                    "pytanie": r"\bIOS\b"},
            "praktyki": {"nazwa": "praktyki", "tytul": "skierowani", "pytanie": r"\bpraktyk\w*"},
            "inne": {"nazwa": "inne", "tytul": ".", "pytanie": "(?!)"},
        },
    },
}


def test_forms_from_faculty_pages_and_shared_templates(tmp_path):
    pages = tmp_path / "strony"
    for url in (f"{SITE}/studenci/do-pobrania", "https://wz.prz.edu.pl/studenci/do-pobrania"):
        path = wydzialy.page_path(url, pages)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(FILES_PAGE, encoding="utf-8")
    forms = wydzialy.forms(CONFIG, pages)
    weii = [(form.tytul, form.sprawa, form.format) for form in forms if form.wydzial == "WEiI"]
    # Bez aktu (zarządzenie) i formularza dla nauczycieli; „zalacznik_…_do_zarzadzenia” z opisem „Skierowanie” zostaje.
    assert weii == [("Wniosek o wpisanie na kolejny semestr z długiem dopuszczalnym", "dlug", "docx"),
                    ("Wniosek o urlop dziekański", "urlop", "docx"),
                    ("Wniosek o udzielenie zgody na indywidualną organizację studiów (IOS)", "ios", "pdf"),
                    ("Skierowanie", "praktyki", "docx")]
    assert forms[0].url == f"{SITE}/fcp/abc/do_pobrania/01_wniosek_o_rejestracje_z_dlugiem_dopuszczalnym_260109_3.docx"
    # Ten sam plik na dwóch wydziałach to za mało na wzór ogólnouczelniany (próg: 4 wydziały).
    assert not any(form.uczelniany for form in forms)
    assert wydzialy.stem_key("01_wniosek_o_urlop_260109_2.docx") == wydzialy.stem_key("wniosek_o_urlop.docx")


def test_topic_lists_from_files_pages_and_krk():
    items = wydzialy.topic_items("Zagadnienia dla kierunku\nPrzedmiot: Bazy danych\n1. Normalizacja relacji.\n"
                                 "2. Transakcje i\nizolacja.\n3. Indeksy.\nStrona 1\nPrzedmiot: Sieci\n4. Model OSI.")
    assert items == [("Przedmiot: Bazy danych", "Normalizacja relacji."), ("Przedmiot: Bazy danych",
                                                                         "Transakcje i izolacja."),
                     ("Przedmiot: Bazy danych", "Indeksy."), ("Przedmiot: Sieci", "Model OSI.")]
    page = ("<body><div id='module-description-content'><h2>Mechatronika</h2><p>Zagadnienia dyplomowe dla kierunku "
            "Mechatronika I stopień Specjalność: Robotyka</p><p>Kinematyka robotów</p><p>2026-10-29</p>"
            "<p>Sterowniki PLC</p></div></body>")
    found = wydzialy.page_topics({"wydzial": "WBMiL", "kierunek": "ME", "strona": "https://wbmil.example"}, page)
    assert [(t.stopien, t.blok, t.tresc) for t in found] == [("pierwszego stopnia", "Robotyka", "Kinematyka robotów"),
                                                              ("pierwszego stopnia", "Robotyka", "Sterowniki PLC")]
    krk_page = ('<body><h1>Lista zagadnień na egzamin inżynierski/sprawdzający - kierunek Informatyka</h1><ul>'
                '<div>Zagadnienia powiązane z przedmiotem <a href="http://krk.prz.edu.pl/karta.pl?mk=409&format=html'
                '&C=2023">Wstęp do programowania</a>:</div><li>Funkcje w Pythonie.</li><li>Listy i krotki.</li></ul>'
                '</body>')
    topics = wydzialy.krk_topics("E", "F", krk_page, "WEiI")
    assert [(t.kierunek, t.stopien, t.sekcja, t.mk, t.tresc) for t in topics] == [
        ("EF", "pierwszego stopnia", "Wstęp do programowania", "409", "Funkcje w Pythonie."),
        ("EF", "pierwszego stopnia", "Wstęp do programowania", "409", "Listy i krotki.")]
    assert wydzialy.krk_programmes('<a href="plany.pl?lng=PL&W=E&TK=html&K=F&P=&C=&erasmus=&KW=&D=T&DS=T">'
                                   'Informatyka</a>') == [("F", "Informatyka")]


def test_krk_outcomes_and_doctoral_programme():
    page = ('<table id="table_efekty"><thead><tr><th>Symbol</th></tr></thead><tr><td>K_W01</td><td class="left">Ma '
            'wiedzę z matematyki.</td><td><a href="#">P6S_WG</a><br /></td></tr></table>')
    assert [(o.symbol, o.text, o.prk) for o in krk.outcomes(page)] == [("K_W01", "Ma wiedzę z matematyki.", "P6S_WG")]
    text = ("dyscyplinach:\nmatematyka\nnauki fizyczne\n2. Kształcenie w Szkole Doktorskiej\n3. trwa 8 semestrów i "
            "kończy się\n4. Efekty uczenia się\nK_W01 ma zaawansowaną wiedzę P8S_WG\nK_U01 potrafi pozyskiwać\n"
            "informacje P8S_UW\nEfekty uczenia się doktorant osiąga\n5.1 Wykaz zajęć\n1 DU Seminarium doktoranckie "
            "0 0 0 30 30 N\n1 DJ\nJęzyk angielski z terminologią 1)\n0 30 0 0 30 N\nSumy za semestr: 1 0 30 0 30 60 0 3\n"
            "SUMY ZA WSZYSTKIE SEMESTRY: 0 30 0 30 60 0 3\n5.2 Treści programowe\nSeminarium doktoranckie K_W01\n"
            "• Prowadzi promotor.\nJęzyk angielski z terminologią K_U01\n• Pisanie abstraktu.")
    programme = doktorska.parse([text])
    assert programme.disciplines == ["matematyka", "nauki fizyczne"] and programme.semesters == 8
    assert [(c.semester, c.unit, c.name, c.hours, c.exam) for c in programme.courses] == [
        (1, "DU", "Seminarium doktoranckie", 30, False), (1, "DJ", "Język angielski z terminologią", 30, False)]
    assert programme.outcomes[1] == ("K_U01", "potrafi pozyskiwać informacje", "P8S_UW")
    assert programme.semester_ects == {1: 3.0} and programme.total_ects == 3.0
    assert programme.contents["Język angielski z terminologią"] == ("K_U01", "• Pisanie abstraktu.")


def store_with_data(tmp_path):
    path = tmp_path / "studia.sqlite"
    with sqlite3.connect(path) as db:
        db.executescript(SCHEMA)
        db.execute("INSERT INTO kierunki VALUES ('EF', 'WEiI', 'Informatyka')")
        db.executemany("INSERT INTO terminy VALUES (?, ?, ?, ?, ?)", [
            ("2024/25-Z", "Semestr zimowy 2024/25", "2024-10-01", "2025-02-02", "2025-03-31"),
            ("2024/25-L", "Semestr letni 2024/25", "2025-02-27", "2025-06-22", "2025-09-30"),
            ("2025/26-Z", "Semestr zimowy 2025/26", "2025-10-01", "2026-02-02", "2026-03-31"),
            ("2025/26-L", "Semestr letni 2025/26", "2026-02-28", "2026-06-22", "2026-09-30"),
            ("2026/27-Z", "Semestr zimowy 2026/27", "2026-10-01", "2027-02-01", "2027-03-31")])
        db.executemany("INSERT INTO formularze VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", [
            ("WEiI", "Wniosek o urlop dziekański", "urlop", "dziekanat", "04_wniosek_o_urlop_260109_2.docx", "docx",
             "https://weii.example/urlop.docx", "https://weii.example/do-pobrania", None, None, 1),
            ("WZ", "Wniosek o urlop", "urlop", "dziekanat", "wniosek_o_urlop.docx", "docx",
             "https://wz.example/urlop.docx", "https://wz.example/do-pobrania", None, None, 1),
            ("WZ", "Skierowanie", "praktyki", "praktyki", "skierowanie.docx", "docx", "https://wz.example/s.docx",
             "https://wz.example/logistyka", "ZL", None, 0),
            ("WZ", "Skierowanie (Bezpieczeństwo wewnętrzne)", "praktyki", "praktyki", "bw.docx", "docx",
             "https://wz.example/bw.docx", "https://wz.example/bw", "ZB", None, 0)])
        db.executemany("INSERT INTO zagadnienia VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", [
            ("EF", "pierwszego stopnia", None, "Bazy danych", 1, "Normalizacja relacji.", "WEiI",
             "Lista zagadnień - kierunek Informatyka", "https://krk.example", "https://krk.example", "KRK", "357")])
        db.execute("INSERT INTO programy VALUES (1, 'EF', 'Informatyka', 'pierwszego stopnia', 'stacjonarne', "
                   "'2024/2025', 'WEiI', NULL, 7, 210, 2650, NULL, NULL, NULL, NULL, 'plan studiów w KRK', 'u', 'KRK')")
        db.execute("INSERT INTO bloki VALUES ('70', '2024/2025', 1, 'AA', 2650, 210, 'u')")
    return Studia(path)


def test_store_calendar_forms_and_topics(tmp_path):
    store = store_with_data(tmp_path)
    assert store.current_term(DAY).id == "2026/27-Z" and store.semester_of("2024/2025", DAY) == 5
    assert store.semester_of("2026/2027", DAY) == 1 and store.semester_of("2030/2031", DAY) is None
    assert store.semester_of("2025/2026", date(2026, 3, 15)) == 2  # semestr letni trwa od 28.02
    # Bez wydziału — jeden wzór na plik (ten sam wzór pod różnymi tytułami na stronach wydziałów).
    assert [row.title for row in store.forms(None, ["urlop"])] == ["Wniosek o urlop dziekański"]
    assert [row.faculty for row in store.forms("WZ", ["urlop"])] == ["WZ"]
    assert [row.text for row in store.topics("EF", "pierwszego stopnia")] == ["Normalizacja relacji."]
    found = Studies(name="Informatyka", level="pierwszego stopnia", cycle="2024/2025", code="EF")
    assert faculty_of("Jak zaliczyć bazy danych?", found, store) == "WEiI"
    assert faculty_of("Kiedy jest dziekanat Wydziału Zarządzania?", Studies(), store) == "WZ"
    assert asked_faculty("Godziny pracy dziekanatu WEiI") == "WEiI" and asked_faculty("dziekanat wz") is None
    # Praktyki: formularze ze strony kierunku osoby (Logistyka), nie z innych kierunków wydziału.
    card = forms_card("Jakie dokumenty złożyć przed praktyką?", store, "WZ", "ZL")
    assert [form.title for form in card.forms] == ["Skierowanie"]
    urlop = forms_card("Skąd pobrać wniosek o urlop dziekański?", store, "WEiI")
    assert urlop.matters == ["urlop"] and urlop.forms[0].title == "Wniosek o urlop dziekański"
    assert missing_form("Złóż „Wniosek o urlop dziekański” w dziekanacie.", urlop) is None
    assert missing_form("Złóż wniosek w dziekanacie.", urlop) == "Wniosek o urlop dziekański"
    assert forms_card("Ile trwa urlop dziekański?", store, "WEiI") is None  # pytanie o zasady, nie o formularz
    assert asked_matters("Mam warunek z matematyki, jaki wniosek?")[0] == "dlug"
    assert asks_topics("Jakie są zagadnienia na egzamin dyplomowy?") and not asks_topics("Jakie są zagadnienia?")


def test_topics_card_and_answer_with_form_name(tmp_path):
    store = store_with_data(tmp_path)
    store.rows[0].blocks = {"70": "AA"}
    found = Studies(name="Informatyka", level="pierwszego stopnia", cycle="2024/2025", code="EF")
    card = topics_card("Jakie są zagadnienia na egzamin dyplomowy?", store, found)
    assert card.code == "EF" and card.sources == [("Lista zagadnień - kierunek Informatyka", "https://krk.example")]
    assert "[Bazy danych]\n1. Normalizacja relacji." in topics_data(card)
    # Odpowiedź bez nazwy formularza: nazwa z wykazu dopisana na końcu, bez odmowy (karta „Formularze”).
    helper = Assistant(searcher=FeeSearcher(), llm=RecordingLLM([Analysis(), *[Draft(przepisy=[], podstawa="pelna",
                                                                      odpowiedz="Wniosek składa się w dziekanacie.")] * 2]),
                       db_path=tmp_path / "brak.sqlite", settings=Settings(_env_file=None, search_verifier=None),
                       metadata=Metadata({}, {}))
    helper.programs = store
    response = helper.ask("Skąd pobrać wniosek o urlop dziekański na WEiI?", DAY, instant=False)
    assert response.kind == "odpowiedz" and response.forms.faculty == "WEiI"
    assert response.text.endswith("Formularz: „Wniosek o urlop dziekański” — do pobrania na stronie WEiI (link poniżej).")
    assert "Wykaz formularzy" in helper.llm.messages[-1][1]["content"]


def test_form_from_another_matter_is_sent_back_and_removed():
    from prz_asystent.answering.checks import form_problems, strip_foreign_forms
    from prz_asystent.answering.hints import Hint

    hint = Hint("formularz", "wykaz", 0, expected=["Wniosek o urlop dziekański"])
    text = ("Wniosek o urlop dziekański pobierzesz ze strony wydziału. Dokładna nazwa formularza to „wniosek "
            "o dopuszczenie do obrony pracy dyplomowej”. Wniosek składa się w dziekanacie.")
    assert form_problems(text, hint) == ["„wniosek o dopuszczenie do obrony pracy dyplomowej” to inny formularz niż "
                                         "w wykazie — podaj formularz z wykazu: „Wniosek o urlop dziekański”"]
    kept, removed = strip_foreign_forms(text, hint)
    assert kept == "Wniosek o urlop dziekański pobierzesz ze strony wydziału. Wniosek składa się w dziekanacie."
    assert len(removed) == 1 and not form_problems("Złóż „Wniosek o urlop dziekański” w dziekanacie.", hint)


def test_affirmative_answer_must_keep_consent_condition():
    from prz_asystent.answering.checks import consent_problems

    provision = ("7. O stypendium rektora może się ubiegać student skierowany na powtarzanie zajęć, który za zgodą "
                 "dziekana realizuje powtarzane zajęcia w roku akademickim, na podstawie którego jest ustalane prawo.")
    short = "Tak, może się ubiegać, zgodnie z § 31 ust. 7 regulaminu świadczeń [7]."
    assert consent_problems(short, {7: provision}) == [
        "przepis [7] stawia warunek „za zgodą dziekana” — odpowiedź twierdząca musi go podać, z odwołaniem [7]"]
    assert not consent_problems("Tak, może, za zgodą dziekana [7].", {7: provision})
    assert not consent_problems("Pracownicy pracują w systemie podstawowym [7].", {7: provision})


def test_programme_and_course_aliases():
    programs = SimpleNamespace(names=["Automatyka i robotyka", "Informatyka", "Szkoła Doktorska", "Civil engineering",
                                      "Zarządzanie i inżynieria produkcji"])
    assert mentioned_programs("Ile trwa AiR?", programs) == ["Automatyka i robotyka"]
    assert mentioned_programs("Kto prowadzi bazki na infie?", programs) == ["Informatyka"]
    assert mentioned_programs("Ile trwa kształcenie w szkole doktorskiej?", programs) == ["Szkoła Doktorska"]
    assert mentioned_programs("Jak zaliczyć mechanikę na budownictwie po angielsku?", programs) == ["Civil engineering"]
    assert mentioned_programs("Ile kosztuje ZIP?", programs) == ["Zarządzanie i inżynieria produkcji"]
    assert mentioned_programs("Mam infę i pytanie", programs) == []  # nazwa potoczna bez „na”, „kierunek”…
    courses = [CourseRow(1, "Analiza matematyczna i algebra liniowa", 75, 30, 45, 0, 0, 6.0, "egzamin"),
               CourseRow(4, "Bazy danych", 60, 30, 0, 15, 15, 5.0, "egzamin"),
               CourseRow(3, "Systemy operacyjne", 75, 30, 0, 30, 15, 6.0, "egzamin")]
    assert expand_course_aliases("Kto prowadzi bazki?", courses) == "Kto prowadzi Bazy danych?"
    assert expand_course_aliases("Jak zdać analizę 1?", courses) == "Jak zdać Analiza matematyczna 1?"
    assert expand_course_aliases("Czy z SO jest egzamin?", courses) == "Czy z Systemy operacyjne jest egzamin?"
    # Sekcje kierunków i przedmiotów słownika nie rozwijają zapytań wyszukiwania przepisów.
    assert all(term not in ("kierunki", "kierunki_wprost", "przedmioty") for term, *_ in Glossary.load().entries)


def test_faculty_documents_in_sources_and_penalty():
    faculties = work_faculties()
    assert faculties["praktyki-weii"] == "WEiI" and faculties["dziekanat-wz"] == "WZ" and "regulamin-studiow" not in faculties
    assert FACULTY_PENALTY > 0
