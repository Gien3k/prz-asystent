"""Magazyn studiów (prz_asystent.studia): strony KRK (plan, karta) w tym samym układzie co na krk.prz.edu.pl, ale
z fikcyjnymi danymi; budowa data/studia.sqlite, deduplikacja kart między cyklami, FTS5, pobieranie karty w locie,
mapowanie programów USOS i pytania o przedmiot — bez sieci."""

import json
import sqlite3
from datetime import date

import httpx

from prz_asystent.answering.subjects import asks_course, subject_cards, subject_text, wanted_sections
from prz_asystent.api.views import subjects_json
from prz_asystent.programs.match import Studies, studies
from prz_asystent.studia import pobieranie
from prz_asystent.studia.budowa import build
from prz_asystent.studia.karta import parse_card
from prz_asystent.studia.krk import plan_rows
from prz_asystent.studia.store import Studia
from prz_asystent.studia.usos import describe, krk_code


def plan_page(rows, total=(2650, 210), block="AA - Inżynieria systemów"):
    cells = "".join(
        f'<tr><td>{sem}</td><td><a href="https://k.example" title="Katedra Informatyki">EA</a></td>'
        f'<td class="left">'
        + (f'<a href="http://krk.prz.edu.pl/karta.pl?mk={mk}&format={fmt}&C=" target="karta">{name}</a>' if mk
           else name)
        + f"</td><td>{w}</td><td>{c}</td><td>{l_}</td><td>{p}</td><td>{w + c + l_ + p}</td><td>{ects}</td>"
          f"<td>{'T' if exam else 'N'}</td><td></td></tr>"
        for sem, mk, fmt, name, w, c, l_, p, ects, exam in rows)
    return (f"<body>Kierunek: <b>Informatyka</b> Poziom studiów: <b>pierwszego stopnia</b> Profil studiów: "
            f"<b>ogólnoakademicki</b> Forma studiów: <b>stacjonarne</b> Blok tematyczny: <b>{block}</b>"
            f'<table class="analiza"><thead><tr><th>Semestr</th></tr></thead>{cells}'
            f'<td colspan="3" class="left pods">Sumy za semestr: 1</td><td class="pods">1</td></tr>'
            f'<tr summary="SUMY ZA WSZYSTKIE SEMESTRY"><td colspan="3" class="left pods">SUMY ZA WSZYSTKIE SEMESTRY:'
            f'</td><td class="pods">1</td><td class="pods">1</td><td class="pods">1</td><td class="pods">1</td>'
            f'<td class="pods">{total[0]}</td><td class="pods">{total[1]}</td><td class="pods">0</td>'
            f'<td class="pods">0</td></tr></table></body>')


def info(label, value):
    return (f'<div style="margin-bottom:10px;background:#eee;"><div style="width:30%;float:left;"><span class="infoval">'
            f'{label}:</span></div>\n<div style="width:70%;float:left;"><b>{value}</b></div>\n'
            f'<div style="clear:both;"></div>\n</div>')


def card_page(title="Bazy danych", coordinator="dr inż. Jan Przykładowy", grading="ocena z egzaminu pisemnego",
              topics="Relacyjny model danych. Język SQL. Drzewa binarne w indeksach.", cycle="2026/2027"):
    return ("<body>" f'<h3 style="font-weight:bold">{title}</h3>'
            '<h4 id="item-1" class="text-decoration-underline">Podstawowe informacje o zajęciach</h4>'
            + info("Cykl kształcenia", cycle) + info("Nazwa kierunku studiów", "Informatyka")
            + info("Tytuł otrzymywany po ukończeniu studiów", "inżynier")
            + info("Nazwa jednostki prowadzącej zajęcia", "Katedra Informatyki") + info("Status zajęć", "obowiązkowy")
            + info("Formy zajęć", "sem: 4 / W30 L15 P15 / 5 ECTS / E") + info("Język wykładowy", "polski")
            + info("Imię i nazwisko koordynatora", coordinator)
            + info("Terminy konsultacji koordynatora", "wtorek 10–12, pok. 1")
            + info("semestr 4", "mgr inż. Anna Testowa")
            + '<h4 id="item-2" class="text-decoration-underline">Cel kształcenia i wykaz literatury</h4>'
              "<p>Główny cel kształcenia: projektowanie baz danych.</p><h5>Wykaz literatury, wymaganej do zaliczenia "
              "zajęć</h5><table><tr>\n<td>1</td>\n<td>A. Autor</td>\n<td>Systemy baz danych</td>\n<td>2020</td>\n</tr>"
              "</table>"
              '<h4 id="item-3" class="text-decoration-underline">Wymagania wstępne w kategorii wiedzy</h4>'
              "<p>Podstawy programowania.</p>"
              '<h4 id="item-5" class="text-decoration-underline">Treści programowe</h4>'
              f"<table><tr><td>4</td><td>TK01</td><td>{topics}</td></tr></table>"
              '<h4 id="item-7" class="text-decoration-underline">Sposób ustalania ocen cząstkowych i końcowej</h4>'
              f"<table><tr>\n<td>Wykład</td>\n<td>{grading}</td>\n</tr><tr><td>Ocena końcowa</td><td>średnia ważona"
              "</td></tr></table>"
              '<h4 id="item-9" class="text-decoration-underline">Treści zajęć powiazane są z prowadzonymi badaniami '
              'naukowymi nie</h4><div id="efect-dialog"><h1 id="efect-dialog-title">Efekt</h1></div></body>')


ROWS = [(1, "354", "v1_html", "Analiza matematyczna i algebra liniowa", 30, 45, 0, 0, 6.0, True),
        (3, None, None, "Język obcy", 0, 30, 0, 0, 2.0, False),
        (4, "1000", "v1_html", "Bazy danych", 30, 0, 15, 15, 5.0, True),
        (5, "2000", "html", "Sieci komputerowe", 30, 0, 15, 0, 4.0, False)]


def test_plan_rows_and_card_sections():
    plan = plan_rows(plan_page(ROWS))
    assert (plan.programme, plan.level, plan.profile, plan.form) == ("Informatyka", "pierwszego stopnia",
                                                                     "ogólnoakademicki", "stacjonarne")
    assert (plan.total_hours, plan.total_ects, len(plan.rows)) == (2650, 210.0, 4)
    databases = plan.rows[2]
    assert (databases.mk, databases.card_format, databases.hours, databases.ects, databases.exam,
            databases.unit_name) == ("1000", "v1_html", 60, 5.0, True, "Katedra Informatyki")
    assert plan.rows[1].mk is None and plan.rows[3].card_format == "html"
    card = parse_card(card_page())
    assert (card.title, card.coordinator, card.unit, card.cycle, card.degree_title) == (
        "Bazy danych", "dr inż. Jan Przykładowy", "Katedra Informatyki", "2026/2027", "inżynier")
    assert card.teachers == ["semestr 4: mgr inż. Anna Testowa"]
    sections = card.all_sections()
    assert sections["ocenianie"] == "Wykład | ocena z egzaminu pisemnego\nOcena końcowa | średnia ważona"
    assert sections["literatura"].endswith("1 | A. Autor | Systemy baz danych | 2020")
    assert sections["badania"] == "Treści zajęć powiązane z badaniami naukowymi: nie"
    assert "Koordynator: dr inż. Jan Przykładowy" in sections["prowadzacy"]


def test_card_deduplication_and_priority():
    blocks = {year: pobieranie.BlockRef(year, "E", "F", "70", "Informatyka", "pierwszego stopnia", "stacjonarne", "AA")
              for year in ("2026", "2025", "2024")}
    changed = [row if row[1] != "2000" else (5, "2000", "html", "Sieci komputerowe", 30, 0, 30, 0, 5.0, True)
               for row in ROWS]
    plans = {blocks["2026"]: plan_rows(plan_page(ROWS)), blocks["2025"]: plan_rows(plan_page(ROWS)),
             blocks["2024"]: plan_rows(plan_page(changed))}
    sources = pobieranie.card_sources(plans)
    # Te same parametry w planie (nazwa, W/C/L/P, ECTS, egzamin) — karta z nowszego cyklu; inne — własna.
    assert sources[("1000", "2025")] == "2026" and sources[("1000", "2024")] == "2026"
    assert sources[("2000", "2025")] == "2026" and sources[("2000", "2024")] == "2024"
    # Rok 2026/2027: cykl 2024 jest na 3. roku (semestry 5–6), poprzedni rok to semestry 3–4.
    assert pobieranie.semester_priority("2024", [5], 2026) == 0
    assert pobieranie.semester_priority("2024", [4], 2026) == 1
    assert pobieranie.semester_priority("2024", [1], 2026) == 2
    jobs = pobieranie.card_jobs(list(blocks.values()), plans, date(2026, 11, 9))
    assert sorted((job.mk, job.year) for job in jobs) == [("1000", "2026"), ("2000", "2024"), ("2000", "2026"),
                                                          ("354", "2026")]
    assert [job.priority for job in jobs] == sorted(job.priority for job in jobs)


def test_krk_client_waits_and_sends_browser_user_agent():
    seen, pauses = [], []
    transport = httpx.MockTransport(lambda request: seen.append(request) or httpx.Response(200, text="ok"))
    client = pobieranie.KrkClient(sleep=pauses.append, transport=transport)
    assert client.get("https://krk.example/karta.pl", params={"mk": "1"}) == "ok"
    client.get("https://krk.example/karta.pl", params={"mk": "2"})
    assert seen[0].headers["User-Agent"].startswith("Mozilla/5.0") and "Chrome" in seen[0].headers["User-Agent"]
    assert pauses and all(0 < pause <= 4.0 for pause in pauses)


PLAN_YAML = """
cykle_aktywne:
  pierwszego stopnia: ["2025", "2026"]
krk_aliasy: {H: F}
wydzialy:
  - {skrot: WEiI, krk: E, nazwa: Wydział Elektrotechniki i Informatyki, strona: https://weii.example}
"""


def project(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "corpus").mkdir()
    (tmp_path / "corpus" / "plan-dokumentow.yaml").write_text(PLAN_YAML, encoding="utf-8")
    krk = tmp_path / "data" / "raw" / "krk"
    for year in ("2025", "2026"):
        (krk / "plany" / year).mkdir(parents=True)
        (krk / "plany" / year / "70.html").write_text(plan_page(ROWS), encoding="utf-8")
        spis = {"cykl": year, "wydzialy": [{"wydzial": "Elektrotechniki i Informatyki (E)", "W": "E",
                                            "kierunek": "Informatyka", "K": "F",
                                            "bloki": [{"S": "70", "blok": "AA - Inżynieria systemów",
                                                       "forma": "stacjonarne", "stopien": "pierwszego stopnia",
                                                       "karty": ["354", "1000", "2000"], "wiersze": 3}]}]}
        (krk / f"spis-{year}.json").write_text(json.dumps(spis), encoding="utf-8")
    (krk / "karty" / "2026").mkdir(parents=True)
    (krk / "karty" / "2026" / "1000.html").write_text(card_page(), encoding="utf-8")
    (krk / "usos-programy.json").write_text(json.dumps([
        {"id": "EF-DI", "nazwa": "Informatyka, st. I-go stopnia", "kierunek": "EF", "stopien": "pierwszego stopnia",
         "forma": "stacjonarne"}]), encoding="utf-8")
    (tmp_path / "data" / "raw" / "programy").mkdir(parents=True)
    (tmp_path / "data" / "raw" / "programy" / "programy.json").write_text(json.dumps([
        {"name": "Informatyka", "level": "pierwszego stopnia", "form": "stacjonarne", "cycle": "2026/2027",
         "faculty": "Wydział Elektrotechniki i Informatyki", "semesters": 7, "ects": 210, "hours": 2650,
         "title": "inżynier", "practice_semester": "5", "practice_hours": 160, "practice_ects": 6.0,
         "resolution": "uchwała Senatu nr 47/2026 z 30 czerwca 2026 r.", "url": "https://bip.example/47"}]),
        encoding="utf-8")
    (tmp_path / "reports").mkdir()
    corpus = tmp_path / "data" / "korpus.sqlite"
    with sqlite3.connect(corpus) as db:  # dawne tabele programów w korpusie prawnym — budowa je usuwa
        db.execute("CREATE TABLE programs (id INTEGER)")
        db.execute("CREATE TABLE provisions (id INTEGER)")
    assert build(tmp_path / "data" / "studia.sqlite", corpus) == 0
    with sqlite3.connect(corpus) as db:
        assert [row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")] == ["provisions"]
    return tmp_path / "data" / "studia.sqlite"


def test_build_store_with_dedup_search_and_on_demand_card(tmp_path, monkeypatch):
    fetched = []

    def fetch(mk, cycle, card_format):
        fetched.append((mk, cycle, card_format))
        return card_page("Sieci komputerowe", "dr Ewa Fikcyjna", "kolokwium", "Protokoły TCP/IP.", cycle)

    store = Studia(project(tmp_path, monkeypatch), fetch=fetch)
    newest = store.find("Informatyka", "pierwszego stopnia", "stacjonarne", "2026/2027")[0]
    # Część 1 z uchwały (2026/2027), przedmioty z planu w KRK; cykl 2025/2026 — tylko KRK.
    assert (newest.semesters, newest.hours, newest.title, newest.resolution) == (
        7, 2650, "inżynier", "uchwała Senatu nr 47/2026 z 30 czerwca 2026 r.")
    older = store.find("Informatyka", cycle="2025/2026")[0]
    assert older.resolution == "plan studiów w KRK" and older.ects == 210 and older.title == "inżynier"
    assert [course.name for course in newest.courses][:2] == ["Analiza matematyczna i algebra liniowa", "Język obcy"]
    assert newest.blocks == {"70": "AA - Inżynieria systemów"} and newest.courses[0].blocks == ("70",)
    # Karta z 2025/2026 to ta sama karta co w 2026/2027 (deduplikacja) — bez pobierania.
    card = store.card("1000", "2025/2026")
    assert card.source_cycle == "2026/2027" and card.coordinator == "dr inż. Jan Przykładowy" and not fetched
    assert "ocena z egzaminu pisemnego" in card.sections["ocenianie"]
    # Wyszukiwanie w kartach programu (FTS5, bez polskich znaków diakrytycznych w zapytaniu też działa).
    hits = store.search(["drzewa", "binarne"], newest.courses, "2026/2027")
    assert [hit.mk for hit in hits] == ["1000"] and "Drzewa" in hits[0].snippet
    # Karty sieci komputerowych nie ma: pobierana w locie, zapisana w bazie i w pliku.
    online = store.card("2000", "2026/2027", "html")
    assert fetched == [("2000", "2026/2027", "html")] and online.coordinator == "dr Ewa Fikcyjna"
    assert store.card("2000", "2026/2027").fetched and not fetched[1:]
    assert (tmp_path / "data" / "raw" / "krk" / "karty" / "2026" / "2000.html").exists()
    assert store.programme_of_usos("EF-DI") == ("EF", "pierwszego stopnia", "stacjonarne")
    # Profil z id programu USOS: kierunek z KRK, mimo innej nazwy w USOS.
    found = studies("Jak zaliczyć bazy danych?", store, Studies(name="Informatyka, st. I-go stopnia", usos="EF-DI",
                                                               cycle="2026/2027", block="70"))
    assert (found.name, found.code, found.block) == ("Informatyka", "EF", "70")


def test_subject_cards_for_course_questions(tmp_path, monkeypatch):
    store = Studia(project(tmp_path, monkeypatch), fetch=None)
    mine = Studies(name="Informatyka", level="pierwszego stopnia", form="stacjonarne", cycle="2026/2027")
    passed = subject_cards("Jak zaliczyć bazy danych?", store, mine)
    assert [item.course.name for item in passed.cards] == ["Bazy danych"] and passed.cards[0].sections[0] == "ocenianie"
    text = subject_text(passed)
    assert "Sposób ustalania ocen" in text and "ocena z egzaminu pisemnego" in text and "5 ECTS" in text
    # Polecenie we wskazówce wymienia „poprawki” — kontrola porównuje odpowiedź z samymi danymi karty.
    from prz_asystent.answering.checks import strip_course_rules
    from prz_asystent.answering.subjects import subject_hint
    kept, removed = strip_course_rules("Trzeba zdać egzamin pisemny. W przypadku niezaliczenia student ma prawo do "
                                       "jednego terminu poprawkowego.", subject_hint(passed))
    assert kept == "Trzeba zdać egzamin pisemny." and len(removed) == 1
    teacher = subject_cards("Kto jest koordynatorem baz danych?", store, mine)
    assert teacher.cards[0].sections == ["prowadzacy"]
    shown = subjects_json(teacher)[0]
    assert shown["koordynator"] == "dr inż. Jan Przykładowy" and shown["pokazane"] == ["prowadzacy"]
    assert shown["url"].startswith("https://krk.prz.edu.pl/karta.pl?mk=1000&format=v1_html&C=2026")
    which = subject_cards("Na którym przedmiocie są drzewa binarne?", store, mine)
    assert which.searched and [item.course.name for item in which.cards] == ["Bazy danych"]
    # Pytanie o regulamin bez nazwy przedmiotu — bez karty.
    assert subject_cards("Czy prowadzący może nie dopuścić mnie do egzaminu?", store, mine) is None
    assert not asks_course("Ile wynosi stypendium rektora?")
    assert wanted_sections("Jaka jest literatura do baz danych?")[0] == ["literatura"]


def test_subject_answer_check_flags_rules_without_basis():
    from prz_asystent.answering.checks import course_card_problems
    from prz_asystent.answering.hints import Hint

    hint = Hint("przedmiot", "[Sposób ustalania ocen]\nWykład | ocena z egzaminu pisemnego", 0)
    flagged = course_card_problems("Trzeba zdać egzamin pisemny. Student ma prawo do jednego terminu poprawkowego.", hint)
    assert len(flagged) == 1 and "terminu poprawkowego" in flagged[0]
    assert course_card_problems("Egzamin poprawkowy przysługuje zgodnie z regulaminem [2].", hint) == []
    assert course_card_problems("Ocena z egzaminu pisemnego decyduje o zaliczeniu.", hint) == []


def test_unsupported_rule_sentence_is_removed_after_repair():
    from prz_asystent.answering.checks import strip_course_rules
    from prz_asystent.answering.hints import Hint

    hint = Hint("przedmiot", "[Sposób ustalania ocen]\nWykład | egzamin pisemny", 0)
    text, removed = strip_course_rules("Trzeba zdać egzamin pisemny. Egzamin odbywa się w sesji, a student ma prawo "
                                       "do jednego terminu poprawkowego. Szczegóły są w karcie.", hint)
    assert text == "Trzeba zdać egzamin pisemny. Szczegóły są w karcie." and len(removed) == 1
