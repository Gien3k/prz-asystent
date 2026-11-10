"""Plan semestru osoby: rodzaje bloków KRK (specjalności, plan wspólny, grupy przedmiotów do wyboru), bieżący semestr
studiów II stopnia od lata, korekta semestru w rozmowie, panel „Twoje studia” i prowadzący z kart — na fikcyjnym
magazynie w układzie data/studia.sqlite (kierunek jak Inżynieria i analiza danych II stopnia), bez sieci."""

import sqlite3
from datetime import date

from prz_asystent.answering.assistant import Assistant
from prz_asystent.answering.checks import Metadata, semester_problems
from prz_asystent.answering.hints import Hint
from prz_asystent.answering.people import asked_names, course_teachers_card, teachers_card, teachers_data
from prz_asystent.answering.prompt import Draft
from prz_asystent.answering.question import Analysis, Turn
from prz_asystent.answering.studies import current_semester, program_card, program_text, semester_request
from prz_asystent.api.app import profile_json
from prz_asystent.config import Settings
from prz_asystent.profile import Profile, Programme
from prz_asystent.programs.match import Studies, matching_courses
from prz_asystent.studia import bloki, osoby
from prz_asystent.studia.karta import Card
from prz_asystent.studia.store import SCHEMA, Studia, insert_card
from test_fees import FeeSearcher, RecordingLLM

DAY = date(2026, 11, 9)
MAIN = [  # blok 2120 „Analiza danych” (cykl 2025/2026): semestr, mk, nazwa, godziny, ECTS
    (1, "14789", "Metody matematyki dyskretnej w analizie danych", 45, 3.0),
    (1, "14790", "Wybrane zagadnienia matematyki wyższej po angielsku", 30, 2.0),
    (1, None, "Przedmiot wybieralny I", 45, 3.0),
    (1, "14794", "Zaawansowane metody eksploracji danych", 60, 22.0),
    (2, "14805", "Analizy statystyczne", 60, 3.0),
    (2, "14801", "Statystyka wielowymiarowa", 60, 4.0),
    (2, "14800", "Język Python w analizie danych", 50, 4.0),
    (2, None, "Przedmiot wybieralny II", 30, 3.0),
    (2, "14798", "Zarządzanie projektami i ryzykiem", 50, 16.0),
    (3, "14814", "Praca dyplomowa", 0, 30.0),
]
ELECTIVE = [  # blok 2118 „Podgrupa modułów wybieralnych”
    (1, "14815", "Przedmiot wybieralny I - Techniki wirtualnej rzeczywistości", 45, 3.0),
    (2, "14808", "Przedmiot wybieralny II - Historia idei i odkryć naukowych", 30, 3.0),
    (2, "14809", "Przedmiot wybieralny II - Historia matematyki", 30, 3.0),
]


def store_fdp(tmp_path):
    path = tmp_path / "studia.sqlite"
    with sqlite3.connect(path) as db:
        db.executescript(SCHEMA)
        db.execute("INSERT INTO kierunki VALUES ('FDP', 'WMiFS', 'Inżynieria i analiza danych')")
        db.executemany("INSERT INTO terminy VALUES (?, ?, ?, ?, ?)", [
            ("2025/26-Z", "Semestr zimowy 2025/26", "2025-10-01", "2026-02-02", "2026-03-31"),
            ("2025/26-L", "Semestr letni 2025/26", "2026-02-28", "2026-06-22", "2026-09-30"),
            ("2026/27-Z", "Semestr zimowy 2026/27", "2026-10-01", "2027-02-01", "2027-03-31")])
        db.execute("INSERT INTO programy VALUES (1, 'FDP', 'Inżynieria i analiza danych', 'drugiego stopnia', "
                   "'stacjonarne', '2025/2026', 'WMiFS', NULL, 3, 90, 1000, NULL, NULL, NULL, NULL, 'plan studiów w KRK', "
                   "'u', 'KRK')")
        db.execute("INSERT INTO bloki VALUES ('2120', '2025/2026', 1, 'Analiza danych', 1000, 90, 'u')")
        db.execute("INSERT INTO bloki VALUES ('2118', '2025/2026', 1, 'Podgrupa modułów wybieralnych', 150, 12, 'u')")
        for block, rows in (("2120", MAIN), ("2118", ELECTIVE)):
            db.executemany("INSERT INTO plan VALUES (?, '2025/2026', ?, ?, ?, 'FDP', NULL, 0, 0, 0, 0, ?, ?, 0, '', ?)",
                           [(block, semester, mk, name, hours, ects, "v1_html" if mk else None)
                            for semester, mk, name, hours, ects in rows])
        cards = {"14809": ("Przedmiot wybieralny II - Historia matematyki", "dr hab. prof. PRz Jarosław Górnicki", []),
                 "14808": ("Przedmiot wybieralny II - Historia idei i odkryć naukowych",
                           "dr hab. inż. prof. PRz Dominik Strzałka", ["semestr 2: mgr inż. Joanna Rysz , termin "
                                                                      "konsultacji wtorek 10-12"]),
                 "14801": ("Statystyka wielowymiarowa", "dr hab. prof. PRz Leszek Olszowy", [])}
        for mk, (title, coordinator, teachers) in cards.items():
            card = Card(title, {"Imię i nazwisko koordynatora 1": coordinator}, teachers, {"cel": "Cel przedmiotu."})
            insert_card(db, mk, "2025/2026", "2025/2026", card, "v1_html", "2026-11-09")
    return Studia(path)


def test_block_kinds_for_krk_block_lists():
    def kinds(*blocks):
        found = bloki.classify([bloki.BlockInfo(str(index), name, ects, rows)
                                for index, (name, ects, rows) in enumerate(blocks, 1)])
        return [found.kinds[str(index)] for index in range(1, len(blocks) + 1)], found.aliases

    # Jeden plan i podgrupa wybieralna — kierunek bez specjalności.
    assert kinds(("Analiza danych", 90, 26), ("Podgrupa modułów wybieralnych", 12, 4))[0] == ["plan", "wybieralne"]
    # Pełne plany specjalności, część wspólna zawarta w nich i grupa wyboru.
    assert kinds(("BT 1. Zarządzanie finansami", 180, 63), ("BT 2. Nowoczesny marketing", 180, 60),
                 ("Przedmioty wspólne (bez specjalności)", 136, 48), ("Wykład monograficzny", 2, 2))[0] == [
        "specjalnosc", "specjalnosc", "pominiety", "wybieralne"]
    # Część wspólna z dodatkami specjalnościowymi (Bezpieczeństwo wewnętrzne).
    assert kinds(("Przedmioty wspólne", 145, 50), ("Bezpieczeństwo lotnicze", 35, 15),
                 ("Kryminologia i kryminalistyka", 35, 14))[0] == ["plan", "specjalnosc", "specjalnosc"]
    # Ten sam plan dwa razy w spisie KRK, pusty blok i blok roboczy.
    assert kinds(("A i B", 216, 62), ("A i B", 216, 62), ("Moduły wybierane - języki obce", 0, 0)) == (
        ["plan", "pominiety", "pominiety"], {"2": "1"})
    assert kinds(("Komputerowo wspomagane wytwarzanie", 90, 26), ("Nowa grupa raportowa", 11, 5),
                 ("Napędy mechaniczne", 90, 25))[0] == ["specjalnosc", "pominiety", "specjalnosc"]
    # „Programowanie maszyn CNC” to specjalność, nie część „ramowa” planu.
    assert kinds(("Programowanie maszyn CNC", 210, 67), ("Pojazdy samochodowe", 210, 67))[0] == ["specjalnosc"] * 2
    # Program ramowy z grupami do wyboru, jeden dodatek — część planu wspólnego.
    assert kinds(("Program ramowy", 120, 25), ("Przedmioty wspólne", 93, 20), ("Przedmioty wybieralne", 27, 5))[0] == [
        "plan", "pominiety", "wybieralne"]
    assert kinds(("Przedmioty wspólne", 145, 50), ("Bezpieczeństwo lotnicze", 35, 15))[0] == ["plan", "plan"]


def test_semester_plan_lists_all_obligatory_courses_and_options_separately(tmp_path):
    store = store_fdp(tmp_path)
    row = store.rows[0]
    assert row.specialities == {} and row.base_name == "Analiza danych" and row.plan_semesters == 3
    assert row.summer_start  # II stopień, 3 semestry — od lutego
    plan = row.semester_plan(None, 2)
    assert [course.name for course in plan.courses] == [
        "Analizy statystyczne", "Język Python w analizie danych", "Przedmiot wybieralny II",
        "Statystyka wielowymiarowa", "Zarządzanie projektami i ryzykiem"]
    assert [option.name for option in plan.options] == ["Przedmiot wybieralny II - Historia idei i odkryć naukowych",
                                                        "Przedmiot wybieralny II - Historia matematyki"]
    assert {plan.slot(option) for option in plan.options} == {"Przedmiot wybieralny II"}
    assert plan.ects == 30 and plan.hours == 250  # warianty do wyboru nie wchodzą do sumy
    # Wyszukiwanie przedmiotu po nazwie widzi też warianty („kto prowadzi historię matematyki?”).
    assert any(course.name.endswith("Historia matematyki") for course in row.courses_in("2118"))


def test_current_semester_of_second_cycle_starting_in_summer(tmp_path):
    store = store_fdp(tmp_path)
    assert store.semester_of("2025/2026", DAY) == 3 and store.semester_of("2025/2026", DAY, summer=True) == 2
    assert store.semester_of("2026/2027", DAY, summer=True) is None  # zacznie się w lutym 2027
    found = Studies(name="Inżynieria i analiza danych", level="drugiego stopnia", cycle="2025/2026", code="FDP")
    assert current_semester(found, store, DAY) == (2, "kalendarz")
    assert current_semester(found, store, date(2026, 3, 15)) == (1, "kalendarz")
    # Data przyjęcia z USOS (październik) ma pierwszeństwo przed regułą; semestr z profilu — przed kalendarzem.
    assert current_semester(Studies(**{**found.__dict__, "start": "Z"}), store, DAY) == (3, "kalendarz")
    assert current_semester(Studies(**{**found.__dict__, "semester": 1}), store, DAY) == (1, "profil")


def test_semester_requests_and_corrections(tmp_path):
    from prz_asystent.dialog.resolver import resolve_turn_intent_and_state
    from prz_asystent.dialog.state import Act, ConversationState, Frame

    assert semester_request("jakie zajęcia mam w tym semestrze?") == (True, None)
    assert semester_request("Jakie zajęcia mam na drugim semestrze na kierunku Inżynieria i analiza danych II "
                            "stopnia?") == (True, 2)
    assert semester_request("ja jestem na 2 semestrze") == (True, 2)
    assert semester_request("Jakie przedmioty są w programie Szkoły Doktorskiej?") == (False, None)
    assert semester_request("Czy na 3 semestrze jest egzamin z fizyki?") == (False, None)
    # Korekta semestru w rozmowie: stan (rama i ostatnia intencja), a nie doklejanie numeru do tekstu pytania.
    store = store_fdp(tmp_path)
    row = store.rows[0]
    plan = Act("plan_semestru")
    state = ConversationState(turn=1, frame=Frame(programme=row.name, level=row.level, form=row.form, cycle=row.cycle,
                                                  semester=3, origin={"programme": "pytanie"}),
                              last_act=plan, last_frame_act=plan)
    first = resolve_turn_intent_and_state(state, "ja jestem na 2 semestrze", None, None, DAY, store)
    assert first.act.intent == "plan_semestru" and first.reading.semester == 2 and first.state.frame.semester == 2
    assert "2. semestrze" in first.text and first.via == "leksykon"
    second = resolve_turn_intent_and_state(first.state, "a na pierwszym?", None, None, DAY, store)
    assert second.reading.semester == 1 and second.state.frame.programme == row.name
    legal = ConversationState(turn=1, last_act=Act("przepisy", topic="Ile kosztuje powtarzanie?"))
    assert resolve_turn_intent_and_state(legal, "chodzi o 2 semestr", None, None, DAY, store).route == "przepisy"


def test_semester_words_and_programme_name_do_not_pick_courses(tmp_path):
    row = store_fdp(tmp_path).rows[0]
    question = "Jakie zajęcia mam na drugim semestrze na kierunku Inżynieria i analiza danych II stopnia?"
    assert matching_courses(question, row, exclude=row.name) == []
    found = Studies(name=row.name, level=row.level, cycle=row.cycle, code="FDP")
    card = program_card(question, _Store(row), found, semester_list=True)
    assert card.semester_unknown and card.courses == []  # bez numeru semestru — żadnych przedmiotów z pytania
    card = program_card(question, _Store(row), found, semester=2, semester_list=True, semester_source="pytanie")
    text = program_text(card)
    assert "Przedmioty obowiązkowe semestru 2 — pełna lista" in text and "Razem: 250 godz., 30 ECTS" in text
    assert "w miejsce pozycji „Przedmiot wybieralny II” — jeden z: „Historia idei i odkryć naukowych”" in text


class _Store:
    """Magazyn z jednym programem (program_card szuka po nazwie, stopniu, formie i cyklu)."""

    def __init__(self, row):
        self.rows = [row]

    def find(self, name, level=None, form=None, cycle=None, code=None):
        return [row for row in self.rows if (code is None or row.code == code) and (cycle is None or row.cycle == cycle)]


def test_semester_answer_check_wants_full_list_and_options_as_choice():
    hint = Hint("program", "dane", 0, expected=["Analizy statystyczne", "Statystyka wielowymiarowa"],
                avoid=["Historia matematyki"])
    partial = "W tym semestrze masz następujące zajęcia: Historia matematyki oraz analizy statystyczne."
    problems = semester_problems(partial, hint)
    assert problems[0] == ("wymień wszystkie przedmioty obowiązkowe semestru z danych programu — brakuje: "
                           "„Statystyka wielowymiarowa”")
    assert "to warianty do wyboru" in problems[1]
    full = ("Masz Analizy statystyczne i Statystykę wielowymiarową, a do wyboru: Historia matematyki albo Historia "
            "idei.")
    assert semester_problems(full, hint) == []


def test_assistant_lists_current_semester_and_follows_correction(tmp_path):
    store = store_fdp(tmp_path)
    profile = Profile("student", [Programme("Inżynieria i analiza danych", "Wydział Matematyki i Fizyki Stosowanej",
                                            "drugiego stopnia", "stacjonarne", "2025/2026")])
    answer = ("Na 2. semestrze masz: Analizy statystyczne, Statystykę wielowymiarową, Język Python w analizie danych, "
              "Zarządzanie projektami i ryzykiem oraz przedmiot wybieralny II — do wyboru Historia matematyki albo "
              "Historia idei i odkryć naukowych.")
    replies = [Analysis(), Draft(przepisy=[], podstawa="pelna", odpowiedz=answer)] * 2
    helper = Assistant(searcher=FeeSearcher(), llm=RecordingLLM(replies), db_path=tmp_path / "brak.sqlite",
                       settings=Settings(_env_file=None, search_verifier=None), metadata=Metadata({}, {}))
    helper.programs = store
    first = helper.ask("jakie zajęcia mam w tym semestrze?", DAY, profile=profile)
    assert first.kind == "odpowiedz" and first.program.semester == 2 and first.program.semester_source == "kalendarz"
    assert len(first.program.courses) == 5 and len(first.program.options) == 2 and first.subjects is None
    # Korekta w rozmowie: to samo pytanie dla podanego semestru, bez przepisywania przez model (kolejka odpowiedzi
    # modelu ma tylko analizę i szkic).
    second = helper.ask("ja jestem na 1 semestrze", DAY, profile=profile,
                        history=[Turn("jakie zajęcia mam w tym semestrze?", "odpowiedz", first.text)])
    # Pełne brzmienie z intencji i ramy (opis do historii), nie doklejony numer.
    assert second.asked == "Jakie zajęcia mam na 1. semestrze?" and second.program.semester == 1
    assert [course.name for course in second.program.courses][0] == "Metody matematyki dyskretnej w analizie danych"


def test_profile_semester_choice_and_panel_without_specialities(tmp_path):
    store = store_fdp(tmp_path)
    profile = Profile("student", [Programme("Inżynieria i analiza danych", "WMiFS", "drugiego stopnia",
                                            "stacjonarne", "2025/2026", blok="2118")])
    panel = profile_json(profile, store, DAY)
    assert panel["bloki"] == [] and panel["plan_wspolny"] == "Analiza danych" and panel["semestry"] == 3
    assert (panel["semestr_wyliczony"], panel["semestr_zrodlo"], panel["semestr"]) == (2, "kalendarz", None)
    chosen = profile.changed(semester=3)
    assert chosen.studies().semester == 3 and "semestr 3" in chosen.describe()
    assert profile_json(chosen, store, DAY)["semestr"] == 3
    assert chosen.changed(semester=0).semester is None and chosen.changed(cycle="2024/2025").semestr is None
    assert Profile.from_dict(chosen.to_dict()).semestr == 3
    # USOS: etap z progs/student i semestr rozpoczęcia z daty przyjęcia.
    usos = Profile("student", [Programme("Inżynieria i analiza danych", None, "drugiego stopnia", "stacjonarne",
                                         "2025/2026", 2, start="L")])
    assert profile_json(usos, store, DAY)["semestr_zrodlo"] == "USOS"


def test_people_from_cards_and_inflected_surnames(tmp_path):
    coordinator = osoby.coordinators("dr hab. inż. prof. PRz Dominik Strzałka, dr Ewa Nowak")
    assert [(person.first, person.last) for person in coordinator] == [("Dominik", "Strzałka"), ("Ewa", "Nowak")]
    teacher = osoby.teachers(["semestr 2: mgr inż. Joanna Rysz , termin konsultacji wtorek 10-12"])[0]
    assert (teacher.name, teacher.semester, teacher.role) == ("Joanna Rysz", 2, "prowadzący")
    assert osoby.person("brak koordynatora") is None
    for asked, surname in (("Strzałki", "Strzałka"), ("Górnickiego", "Górnicki"), ("Kowalskiej", "Kowalska"),
                           ("Nowaka", "Nowak"), ("Olszowego", "Olszowy"), ("Sochackiej", "Sochacka-Piętal")):
        assert osoby.same_surname(asked, surname), asked
    assert not osoby.same_surname("Kowalskiej", "Kowalski") and not osoby.same_surname("Nowicka", "Nowak")
    assert asked_names("Jakie przedmioty prowadzi dr hab. Strzałka?") == ["Strzałka"]
    store = store_fdp(tmp_path)
    card = teachers_card("Jakie przedmioty prowadzi prof. Strzałki?", store)
    assert [person.name for person in card.people] == ["Dominik Strzałka"]
    taught = card.people[0].courses[0]
    assert taught.name == "Przedmiot wybieralny II - Historia idei i odkryć naukowych"
    assert taught.roles == ["koordynator"] and taught.semesters == [2]
    assert "Inżynieria i analiza danych (II st., stacjonarne)" in teachers_data(card)
    assert teachers_card("Jakie przedmioty prowadzi dr Kowalski?", store) is None
    course = course_teachers_card("Kto prowadzi historię matematyki?", store)
    assert course.courses[0].coordinators == ["dr hab. prof. PRz Jarosław Górnicki"]


def test_list_numbering_typos_and_specialities_in_semester_answer():
    from prz_asystent.answering.checks import semester_missing, without_list_numbers
    from prz_asystent.answering.studies import ProgramCard, semester_text
    from prz_asystent.studia.store import CourseRow, SemesterPlan

    listed = "1. Analiza, 2. Bazy, " + ", ".join(f"{number}. Przedmiot" for number in range(3, 12))
    assert "11" not in without_list_numbers(listed) and "15" in without_list_numbers("Limit wynosi 15. Potem nic.")
    # Literówka w planie KRK („Zjęcia wybieralne 2”), poprawna nazwa w odpowiedzi.
    hint = Hint("program", "dane", 0, expected=["Zjęcia wybieralne 2", "Teoria miary"])
    assert semester_missing("Masz Teorię miary i Zajęcia wybieralne 2.", hint) == []
    # Bez wybranej specjalności: wspólne osobno, specjalności według nazw, bez sumy.
    common = CourseRow(3, "Seminarium dyplomowe I", 30, 0, 30, 0, 0, 2.0, "zaliczenie")
    own = CourseRow(3, "Brand manager", 30, 15, 15, 0, 0, 3.0, "zaliczenie", block="BT 3. Profesjonalny menedżer")
    plan = SemesterPlan(3, [common, own], [], complete=False)
    card = ProgramCard(program=None, courses=[common, own], semester=3, plan=plan, semester_source="kalendarz")
    text = semester_text(card)
    assert "Przedmioty wspólne semestru 3 (każda specjalność; wymień wszystkie): „Seminarium dyplomowe I”" in text
    assert "BT 3. Profesjonalny menedżer: „Brand manager”" in text and "Razem" not in text
