import asyncio
import json
import sqlite3
import threading
from datetime import date
from types import SimpleNamespace

from fastapi.testclient import TestClient

from prz_asystent.answering.assistant import Citation, Response, Step
from prz_asystent.answering.prompt import Source
from prz_asystent.answering.question import Period
from prz_asystent.api.app import create_app
from prz_asystent.api.views import highlight, polish_quotes, provision_history, timeline_marks
from prz_asystent.api.worker import Job, Worker
from prz_asystent.config import Settings
from prz_asystent.retrieval.catalog import Catalog, Entry, _mark_changes
from prz_asystent.retrieval.search import Hit
from prz_asystent.versions.store import SCHEMA

TEXT = "8. Student, który zaliczył co najmniej pierwszy rok studiów, może otrzymać urlop nieuwarunkowany."


def entry(provision: int, unit: str, start: date, end: date | None = None, text: str = TEXT) -> Entry:
    return Entry(provision=provision, work="regulamin-studiow", unit=unit, label=unit.replace("/", " "), path=(),
                 text=text, document="rs/2026", document_title="Regulamin", valid_from=start, valid_to=end,
                 status="", kind="przepis", cycle=None, cohort=None, page=31)


class FakeAssistant:
    """Odpowiada od razu, z jednym cytowanym przepisem; po drodze zgłasza etapy i szkic jak prawdziwy asystent."""

    def __init__(self) -> None:
        current = entry(2, "§46/ust8", date(2026, 10, 1))
        self.searcher = SimpleNamespace(catalog=Catalog([entry(1, "§46/ust8", date(2023, 10, 1), date(2026, 10, 1),
                                                               "8. Dawne brzmienie."), current],
                                                        {"regulamin-studiow": "Regulamin studiów"}))
        self.llm = SimpleNamespace(settings=SimpleNamespace(llm_model="bielik"))
        self.source = Source(14, Hit(current, 5.0, "wyszukiwanie"), "Regulamin studiów")
        self.calls: list[tuple] = []

    def ask(self, question, day=None, cohort=None, history=None, progress=None):
        self.calls.append((question, day, [turn.question for turn in history or []]))
        steps = [Step("analiza", "Analiza pytania", ["Stan prawny na 27 października 2026 r."])]
        progress("etap", {"nazwa": "analiza"})
        progress("krok", steps[0].data())
        progress("szkic", {"tekst": "Tak, mo"})
        periods = [Period("semestr zimowy 2025/2026", date(2025, 11, 15), date(2025, 10, 1), date(2026, 3, 1))]
        return Response("odpowiedz", "Tak, możesz [14].", question, day or date(2026, 10, 27), None,
                        citations=[Citation(self.source, "urlop nieuwarunkowany")], steps=steps,
                        periods=periods if "porównaj" in question.lower() else [])


def database(tmp_path) -> str:
    path = tmp_path / "korpus.sqlite"
    db = sqlite3.connect(path)
    db.executescript(SCHEMA)
    db.execute("INSERT INTO documents (id, work, path, origin) VALUES ('rs/2026', 'regulamin-studiow', NULL, "
               "'/akty-prawne/regulaminy/regulaminy-studiow')")
    db.execute("INSERT INTO states (work, start, end, source, approximate, pending, events, cycle) VALUES "
               "('regulamin-studiow', '2026-10-01', NULL, 'rs/2026', 0, '[]', '[\"Uchwała nr 28/2026\"]', NULL)")
    db.commit()
    db.close()
    return path


def client(tmp_path) -> tuple[TestClient, FakeAssistant]:
    helper = FakeAssistant()
    logbook = SimpleNamespace(write=lambda response: None)
    return TestClient(create_app(helper, database(tmp_path), logbook, Settings(_env_file=None))), helper


def test_answer_in_json_with_renumbered_citations_and_links(tmp_path):
    test_client, helper = client(tmp_path)
    with test_client:
        reply = test_client.post("/api/pytanie", json={"pytanie": "Czy mogę wziąć dziekankę?", "dzien": "2026-10-27",
                                                       "historia": [{"pytanie": "Wcześniejsze", "rodzaj": "odpowiedz"}]})

    assert reply.status_code == 200
    data = reply.json()
    assert data["tekst"] == "Tak, możesz [1]." and data["dzien_slownie"] == "27 października 2026 r."
    source = data["podstawa"][0]
    assert source["numer"] == 1 and source["oznaczenie"] == "§46 ust8"
    assert TEXT[slice(*source["zaznaczenie"])] == "urlop nieuwarunkowany"
    assert source["zrodlo"] == "https://bip.prz.edu.pl/akty-prawne/regulaminy/regulaminy-studiow"
    assert helper.calls == [("Czy mogę wziąć dziekankę?", date(2026, 10, 27), ["Wcześniejsze"])]


def test_answer_as_server_sent_events_in_order(tmp_path):
    test_client, _ = client(tmp_path)
    with test_client:
        with test_client.stream("POST", "/api/pytanie/strumien", json={"pytanie": "Czy mogę?"}) as stream:
            body = "".join(stream.iter_text())

    events = [line.removeprefix("event: ") for line in body.splitlines() if line.startswith("event: ")]
    assert events[0] == "kolejka" and events[-1] == "koniec"
    assert events.index("etap") < events.index("krok") < events.index("szkic") < events.index("odpowiedz")
    answer = next(json.loads(line[6:]) for line in body.splitlines() if line.startswith("data: ") and '"rodzaj"' in line)
    assert answer["rodzaj"] == "odpowiedz"
    # Rozumowanie zapisane w odpowiedzi (do historii): te same kroki co w zdarzeniach „krok”.
    assert answer["rozumowanie"] == [{"etap": "analiza", "tytul": "Analiza pytania",
                                      "szczegoly": ["Stan prawny na 27 października 2026 r."], "tekst": None}]
    assert answer["okresy"] == []
    # Karta przepisu bez tabeli: bez podglądu cytatu.
    assert answer["podstawa"][0]["tabela_podglad"] is None and "cytat_podglad" not in answer["podstawa"][0]


def test_comparison_answer_lists_periods(tmp_path):
    test_client, _ = client(tmp_path)
    with test_client:
        data = test_client.post("/api/pytanie", json={"pytanie": "Porównaj stypendium w 2025 i 2026"}).json()
    assert data["okresy"] == [{"etykieta": "semestr zimowy 2025/2026", "dzien": "2025-11-15", "od": "2025-10-01",
                               "do": "2026-02-28"}]


def test_question_validation_and_other_endpoints(tmp_path):
    test_client, _ = client(tmp_path)
    with test_client:
        assert test_client.post("/api/pytanie", json={"pytanie": "Czy?", "dzien": "2018-05-01"}).status_code == 422
        assert test_client.post("/api/pytanie", json={"pytanie": ""}).status_code == 422

        found = test_client.get("/api/przepis", params={"dzielo": "regulamin-studiow", "jednostka": "§46",
                                                        "dzien": "2024-01-15"}).json()
        assert [item["tekst"] for item in found] == ["8. Dawne brzmienie."]
        missing = test_client.get("/api/przepis", params={"dzielo": "statut", "jednostka": "§1"})
        assert missing.status_code == 404

        versions = test_client.get("/api/przepis/historia", params={"dzielo": "regulamin-studiow",
                                                                    "jednostka": "§46/ust8"}).json()
        assert [version["od"] for version in versions] == ["2023-10-01", "2026-10-01"]
        assert versions[1]["obowiazywanie"] == "obowiązuje od 1 października 2026 r."

        timeline = test_client.get("/api/os-czasu").json()
        assert timeline["od"] == "2019-10-01" and timeline["znaczniki"][0]["dzien"] == "2026-10-01"
        assert test_client.get("/dokumenty/rs/2026").status_code == 404  # bez pliku PDF
        assert "Asystent regulaminów PRz" in test_client.get("/").text


def test_straight_quotes_from_the_model_become_polish_quotes():
    assert polish_quotes("ocenę 'bardzo dobry' z pracy i \"zaliczenie\" [1], ale nie O'Neil ani „już” 5'") == (
        "ocenę „bardzo dobry” z pracy i „zaliczenie” [1], ale nie O'Neil ani „już” 5'")


def test_login_timeline_marks_each_day_and_document_once_with_escaped_description():
    marks = timeline_marks({"znaczniki": [
        {"dzien": "2023-10-01", "dzielo": "regulamin-studiow", "opis": "Nowy tekst: Regulamin studiów",
         "zdarzenie": "Uchwała nr 20/2023"},
        {"dzien": "2023-10-01", "dzielo": "regulamin-studiow", "opis": "Nowy tekst: Regulamin studiów", "zdarzenie": ""},
        {"dzien": "2023-10-01", "dzielo": "ustawa-pswin", "opis": 'Zmiany ustawy <b>"A"</b>', "zdarzenie": ""},
    ]})

    assert marks.count('class="band-mark"') == 2
    assert ('data-day="2023-10-01" data-kind="uczelnia" style="--i: 0" '
            'title="1 października 2023 r. Nowy tekst: Regulamin studiów (Uchwała nr 20/2023)"') in marks
    assert 'data-kind="ustawa" style="--i: 1"' in marks and "&lt;b&gt;&quot;A&quot;&lt;/b&gt;" in marks
    # Data i opis osobno: podpowiedź znacznika łączącego kilka aktów (login.js) grupuje je według dni.
    assert 'data-date="1 października 2023 r." data-desc="Nowy tekst: Regulamin studiów (Uchwała nr 20/2023)"' in marks


def test_history_lists_each_wording_once():
    catalog = Catalog(_mark_changes([entry(1, "§46/ust8", date(2021, 10, 1), date(2023, 10, 1), "8. Dawne brzmienie."),
                                     entry(2, "§46/ust8", date(2023, 10, 1), date(2026, 10, 1)),
                                     entry(3, "§46/ust8", date(2026, 10, 1))]), {})
    library = SimpleNamespace(pdf_url=lambda document, page: None, source_url=lambda document: None, short={})

    versions = provision_history(catalog, library, "regulamin-studiow", "§46/ust8")

    assert [(version["od"], version["do"]) for version in versions] == [("2021-10-01", "2023-10-01"),
                                                                       ("2023-10-01", None)]


def test_history_shows_counterpart_after_renumbering():
    old_document = [Entry(**{**vars(entry(1, "§45/ust7", date(2019, 10, 1), date(2021, 10, 1),
                                          TEXT.replace("8.", "7.").replace("pierwszy rok", "rok"))),
                             "document": "rs/2019"}),
                    Entry(**{**vars(entry(2, "§46/ust8", date(2019, 10, 1), date(2021, 10, 1),
                                          "8. Wnioski o wznowienie studiów złożone po terminie pozostawia się.")),
                             "document": "rs/2019"})]
    catalog = Catalog(_mark_changes([*old_document, entry(3, "§46/ust8", date(2021, 10, 1))]), {})
    library = SimpleNamespace(pdf_url=lambda document, page: None, source_url=lambda document: None, short={})

    versions = provision_history(catalog, library, "regulamin-studiow", "§46/ust8")

    assert versions[0]["odpowiednik"]["oznaczenie"] == "§45 ust7"
    assert "nieuwarunkowany" in versions[0]["odpowiednik"]["tekst"] and "odpowiednik" not in versions[1]


def test_queue_reports_positions_and_answers_one_question_at_a_time():
    loop = asyncio.new_event_loop()
    release = threading.Event()
    order: list[str] = []

    def answer(job: Job) -> dict:
        release.wait(5)
        order.append(job.question)
        return {"rodzaj": "odpowiedz"}

    worker = Worker(answer)
    first, second = (Job(question, None, None, [], loop) for question in ("pierwsze", "drugie"))
    worker.submit(first)
    worker.submit(second)
    release.set()

    async def collect(job: Job) -> list[tuple]:
        events = []
        while not events or events[-1][0] != "koniec":
            events.append(await asyncio.wait_for(job.events.get(), 5))
        return events

    first_events = loop.run_until_complete(collect(first))
    second_events = loop.run_until_complete(collect(second))
    worker.stop()
    loop.close()

    assert order == ["pierwsze", "drugie"]
    assert ("kolejka", {"przed": 1}) in second_events and ("kolejka", {"przed": 0}) in second_events
    assert [event for event, _ in first_events][-2:] == ["odpowiedz", "koniec"]


def test_highlight_ignores_spacing_and_case():
    assert highlight("Student może  otrzymać\nurlop.", "może otrzymać urlop") == [8, 28]
    assert highlight("Student może otrzymać urlop.", "stypendium") is None


def test_rate_limiter_counts_questions_in_window():
    from prz_asystent.api.limits import RateLimiter, minutes

    now = [0.0]
    limiter = RateLimiter(2, 600, clock=lambda: now[0])
    assert limiter.wait("a") is None and limiter.wait("a") is None
    assert limiter.wait("a") == 600 and limiter.wait("b") is None
    now[0] = 601
    assert limiter.wait("a") is None and "b" not in limiter.calls
    assert minutes(30) == "za 1 minutę" and minutes(200) == "za 4 minuty" and minutes(700) == "za 12 minut"


def test_too_many_questions_get_polish_message(tmp_path):
    helper = FakeAssistant()
    settings = Settings(_env_file=None, rate_limit=1, rate_limit_window_s=600)
    app = create_app(helper, database(tmp_path), SimpleNamespace(write=lambda response: None), settings)
    with TestClient(app) as test_client:
        assert test_client.post("/api/pytanie", json={"pytanie": "Czy mogę?"}).status_code == 200
        refused = test_client.post("/api/pytanie", json={"pytanie": "Czy mogę?"})

    assert refused.status_code == 429 and int(refused.headers["Retry-After"]) > 500
    assert refused.json()["detail"].startswith("Wyczerpano limit pytań z tego adresu (1 w ciągu 10 min)")


def test_reflow_joins_pdf_lines_but_keeps_points_and_sentences():
    from prz_asystent.api.views import reflow

    text = ("Porozumienie\nzawarte w dniu 28 października 2026 r., pomiędzy\nRektorem Politechniki\n"
            "a Samorządem Studenckim\nw roku akademickim 2026/2027.\nDziałając na podstawie, przyjęto ustalenia:\n"
            "1. Stypendium otrzyma do 9,7 % studentów -\nwedług stanu w dniu 15 października 2026 r.\n"
            "2. Student będzie otrzymywał przez okres\n5 miesięcy.\nInformatyka 3450\nMechanika 3200\n"
            "3. Wysokość wynosi 1400 zł\nPrzewodniczący Samorządu")
    assert reflow(text).split("\n") == [
        "Porozumienie zawarte w dniu 28 października 2026 r., pomiędzy Rektorem Politechniki a Samorządem Studenckim "
        "w roku akademickim 2026/2027.",
        "Działając na podstawie, przyjęto ustalenia:",
        "1. Stypendium otrzyma do 9,7 % studentów - według stanu w dniu 15 października 2026 r.",
        "2. Student będzie otrzymywał przez okres 5 miesięcy.",
        "Informatyka 3450",
        "Mechanika 3200",
        "3. Wysokość wynosi 1400 zł",
        "Przewodniczący Samorządu",
    ]


def test_worker_survives_events_for_a_closed_event_loop():
    closed = asyncio.new_event_loop()
    closed.close()
    loop = asyncio.new_event_loop()
    worker = Worker(lambda job: {"rodzaj": "odpowiedz"})
    stale, fresh = Job("stare", None, None, [], closed), Job("nowe", None, None, [], loop)
    worker.submit(stale)  # przeglądarka i pętla zdarzeń już zamknięte: zdarzenia przepadają bez wyjątku
    worker.submit(fresh)

    async def collect() -> list[str]:
        events = []
        while not events or events[-1] != "koniec":
            events.append((await asyncio.wait_for(fresh.events.get(), 5))[0])
        return events

    events = loop.run_until_complete(collect())
    worker.stop()
    loop.close()

    assert events[-2:] == ["odpowiedz", "koniec"]
