"""Magazyn programów studiów: parser części 1 i wykazu zajęć, zapis i odczyt po kluczu, dopasowanie kierunku
i przedmiotów. Testy na prawdziwych danych (WEiI, WMiFS) działają, gdy baza ma zbudowany magazyn."""


import pytest

from prz_asystent.programs.__main__ import faculty_name, resolution_info
from prz_asystent.dialog.linker import Brak, Linker, ZakresSzukania
from prz_asystent.programs.match import Studies, mentioned_programs, studies, without_program
from prz_asystent.programs.parse import ELECTIVE, parse_courses, parse_program
from prz_asystent.studia.store import STUDIA_PATH, CourseRow, ProgramRow
from prz_asystent.studia.store import Studia as Programs

PART_ONE = """1. Podstawowe informacje o kierunku
Nazwa kierunku studiów Informatyka
Poziom studiów pierwszego stopnia
Profil studiów ogólnoakademicki
Liczba semestrów studia stacjonarne: 7
studia niestacjonarne: 8
Liczba punktów ECTS wymagana do ukończenia studiów 210
Łączna liczba godzin zajęć
studia stacjonarne:
2650
studia niestacjonarne:
1630
Wymagania wstępne - rekrutacja wymagania corocznie określane przez Senat PRz
Po ukończeniu studiów absolwent uzyskuje tytuł zawodowy inżynier
Sylwetka absolwenta, możliwości zatrudnienia
"""
# Wiersze złamane jak w tekście z PDF: nazwa na kilku liniach, liczby w osobnych liniach, rozbity kod „Z”, „C”;
# nazwa z liczbą („Analiza matematyczna 1”) i suma za semestr, która nie jest przedmiotem.
LIST_STATIONARY = """3. Wykaz zajęć, parametry programu studiów, metody weryfikacji efektów uczenia się oraz treści
programowe- studia stacjonarne
3.1 Przedmioty wspólne dla kierunku, niezależne od wyboru studentów
Semestr Jedn. Nazwa zajęć Wykład Ćwiczenia/ Lektorat Laboratorium Projekt/ Seminarium Suma godzin Punkty ECTS Egzamin Oblig.
1 FM Analiza
matematyczna 1 60 60 0 0 120 9 T
2 BG Geodezja 30
0 45
0 75
6
T
2
Z
C
Technologie
informacyjne 0 0 30 0 30 2 N
Sumy za semestr: 1 195 165 45 0 405 30 3 2
5 EX Praktyka zawodowa 0 0 0 0 0 6 N
3.2.1. Blok tematyczny: AI - Sztuczna inteligencja
Przedmioty realizowane po wyborze bloku tematycznego
5 EA Uczenie maszynowe 30 0 30 0 60 5 T
Przedmioty dodatkowo wybierane w ramach programu studiów, w tym języki obce.
3 DJ Język obcy - lektorat z języka angielskiego 0 30 0 0 30 2 N
Parametry programu studiów
Łączna liczba punktów ECTS przyporządkowana praktykom zawodowym, stażom (jeżeli program studiów przewiduje praktyki
lub staże). 6 ECTS
Wymiar praktyk zawodowych, staży (jeżeli program studiów przewiduje praktyki lub staże). 160 godz.
"""
LIST_PART_TIME = """4. Wykaz zajęć, parametry programu studiów, metody weryfikacji efektów uczenia się oraz treści
programowe- studia niestacjonarne
4.1 Przedmioty wspólne dla kierunku, niezależne od wyboru studentów
1 FM Analiza matematyczna 1 30 30 0 0 60 9 T
"""


def test_parse_program_part_one_forms_and_courses():
    program = parse_program(PART_ONE + LIST_STATIONARY + LIST_PART_TIME)
    assert (program.name, program.level, program.profile, program.ects, program.title) == (
        "Informatyka", "pierwszego stopnia", "ogólnoakademicki", 210, "inżynier")
    stationary, part_time = program.forms
    assert (stationary.form, stationary.semesters, stationary.hours) == ("stacjonarne", 7, 2650)
    assert (part_time.form, part_time.semesters, part_time.hours) == ("niestacjonarne", 8, 1630)
    assert (stationary.practice_hours, stationary.practice_ects, stationary.practice_semesters) == (160, 6.0, [5])
    courses = {course.name: course for course in stationary.courses}
    assert list(courses) == ["Analiza matematyczna 1", "Geodezja", "Technologie informacyjne", "Praktyka zawodowa",
                             "Uczenie maszynowe", "Język obcy - lektorat z języka angielskiego"]
    analysis = courses["Analiza matematyczna 1"]
    assert (analysis.lecture, analysis.exercises, analysis.hours, analysis.ects, analysis.exam) == (60, 60, 120, 9, True)
    assert (courses["Geodezja"].lecture, courses["Geodezja"].laboratory, courses["Geodezja"].hours) == (30, 45, 75)
    assert courses["Technologie informacyjne"].unit == "ZC" and not courses["Technologie informacyjne"].exam
    assert courses["Uczenie maszynowe"].block == "AI - Sztuczna inteligencja"
    assert courses["Język obcy - lektorat z języka angielskiego"].block == ELECTIVE
    assert part_time.courses[0].hours == 60


def test_course_rows_need_hours_that_add_up():
    # 1 + 60 + 60 + 0 ≠ 0 („Analiza matematyczna” + „1 60 60 0 0 …”), więc nazwa obejmuje „1”.
    assert [course.name for course in parse_courses("1 FM Analiza matematyczna 1 60 60 0 0 120 9 T")] == [
        "Analiza matematyczna 1"]
    assert parse_courses("1 FM Zła suma 30 30 0 0 70 5 T") == []  # godziny form nie dają sumy


def test_part_one_variants():
    joint = parse_program(PART_ONE.replace("studia stacjonarne: 7\nstudia niestacjonarne: 8",
                                           "studia stacjonarne i studia niestacjonarne: 6") + LIST_STATIONARY)
    assert joint.forms[0].semesters == 6
    plain = parse_program(PART_ONE.replace("studia stacjonarne: 7\nstudia niestacjonarne: 8", "7")
                          .replace("studia stacjonarne:\n2650\nstudia niestacjonarne:\n1630", "(wraz z praktyką) 3395")
                          + LIST_STATIONARY.replace("- studia stacjonarne", ""))
    assert (plain.forms[0].form, plain.forms[0].semesters, plain.forms[0].hours) == ("stacjonarne", 7, 3395)


def test_resolution_metadata_and_faculty_names():
    text = ("UCHWAŁA Nr 34/2026 SENATU POLITECHNIKI RZESZOWSKIEJ im. IGNACEGO ŁUKASIEWICZA z dnia 28 maja 2026 r. "
            "w sprawie ustalenia programów studiów na kierunkach studiów prowadzonych na Wydziale Budownictwa, "
            "Inżynierii Środowiska i Architektury, cykl kształcenia rozpoczynający się od roku akademickiego 2026/2027.")
    assert resolution_info(text) == ("34/2026", "28 maja 2026", "2026/2027",
                                     "Wydział Budownictwa, Inżynierii Środowiska i Architektury")
    assert faculty_name("Wydział Chemicznym") == "Wydział Chemiczny"
    assert faculty_name("Wydział Mechaniczno-Technologicznym w Stalowej Woli") == \
        "Wydział Mechaniczno-Technologiczny w Stalowej Woli"
    assert faculty_name("Wydział Elektrotechniki i Informatyki") == "Wydział Elektrotechniki i Informatyki"


def course(name, semester, hours, lecture=0, exercises=0, laboratory=0, project=0, ects=5.0, block=None):
    return CourseRow(semester, name, hours, lecture, exercises, laboratory, project, ects, "egzamin", block)


def program(name="Informatyka", level="pierwszego stopnia", form="stacjonarne", cycle="2026/2027",
            faculty="Wydział Elektrotechniki i Informatyki", courses=()):
    return ProgramRow(0, name, level, form, cycle, faculty, "ogólnoakademicki", 7, 210, 2650, "inżynier", "5", 160,
                      6.0, "uchwała Senatu nr 47/2026 z 30 czerwca 2026 r.",
                      "https://bip.prz.edu.pl/akty-prawne/uchwaly-senatu/2026/30062026", list(courses))


class Store:
    """Magazyn studiów w pamięci (bez pliku): te same zapytania co prz_asystent.studia.store.Studia."""

    def __init__(self, rows, usos=None):
        self.rows = rows
        self.usos = usos or {}

    find = Programs.find
    names = Programs.names
    cycles = Programs.cycles
    programme_of_usos = Programs.programme_of_usos


def test_programme_and_course_matching():
    informatics = program(courses=[course("Analiza matematyczna i algebra liniowa", 1, 75, 30, 45),
                                   course("Matematyka dyskretna", 2, 60, 30, 15, 15),
                                   course("Bazy danych", 4, 60, 30, 0, 15, 15),
                                   course("Integrowanie aplikacji .NET z systemami baz danych", 5, 45, 30, 0, 0, 15),
                                   course("Sieci komputerowe 1", 4, 50, 25, 0, 25),
                                   course("Sieci komputerowe 2", 5, 45, 30, 0, 15)])
    mathematics = program("Matematyka", faculty="Wydział Matematyki i Fizyki Stosowanej",
                          courses=[course("Analiza matematyczna 1", 1, 120, 60, 60),
                                   course("Elementy algebry liniowej i geometrii analitycznej", 1, 90, 45, 45)])
    store = Store([informatics, mathematics])
    # Kierunek tylko ze wskazówką: „powtarzanie matematyki” to przedmiot, nie kierunek.
    assert mentioned_programs("Ile zapłacę za powtarzanie matematyki?", store) == []
    assert mentioned_programs("Ile godzin ma bazy danych na informatyce I stopnia?", store) == ["Informatyka"]
    assert mentioned_programs("Ile kosztuje warunek na zaocznej matematyce?", store) == ["Matematyka"]
    assert without_program("Analizy matematycznej 1 na matematyce I stopnia", "Matematyka").split() == [
        "Analizy", "matematycznej", "1", "I", "stopnia"]
    linker = Linker(store)

    def names(mention, row):
        found = linker.przedmioty(mention, ZakresSzukania(programy=(row,)))
        return [] if isinstance(found, Brak) else sorted(found.nazwy)

    # Wzmianka przedmiotu od modelu (bez „powtarzanie”, „warunek z”): linker w programie kierunku.
    assert names("matematyki", informatics) == ["Analiza matematyczna i algebra liniowa", "Matematyka dyskretna"]
    assert names("baz danych", informatics) == ["Bazy danych"]
    assert names("sieci komputerowych 1", informatics) == ["Sieci komputerowe 1"]
    assert names("Analizy matematycznej 1", mathematics) == ["Analiza matematyczna 1"]
    assert names("fizyki kwantowej", informatics) == []
    found = studies("Ile godzin ma bazy danych?", store, Studies("Informatyka", "pierwszego stopnia", "stacjonarne",
                                                                 "2026/2027"))
    assert (found.name, found.cycle) == ("Informatyka", "2026/2027")  # z profilu, gdy pytanie nie podaje kierunku
    asked = studies("Ile semestrów trwa matematyka II stopnia?", store, Studies("Informatyka", "pierwszego stopnia"))
    assert (asked.name, asked.level) == ("Matematyka", "drugiego stopnia")  # pytanie ma pierwszeństwo


real = pytest.mark.skipif(not Programs(STUDIA_PATH).rows, reason="magazyn studiów nie jest zbudowany")


@real
def test_real_programs_electrical_and_computer_engineering():
    """Wydział Elektrotechniki i Informatyki: część 1 z uchwały 47/2026 (sprawdzona ręcznie z PDF), przedmioty
    z planu w KRK."""
    store = Programs(STUDIA_PATH)
    informatics = store.find("Informatyka", "pierwszego stopnia", "stacjonarne", "2026/2027")[0]
    assert (informatics.semesters, informatics.ects, informatics.hours, informatics.title) == (7, 210, 2650, "inżynier")
    assert (informatics.practice_hours, informatics.practice_ects, informatics.practice_semester) == (160, 6.0, "5")
    databases = next(c for c in informatics.courses if c.name == "Bazy danych")
    assert (databases.semester, databases.hours, databases.lecture, databases.laboratory, databases.project,
            databases.ects, databases.assessment) == (4, 60, 30, 15, 15, 5, "egzamin")
    electrical = store.find("Elektrotechnika", "pierwszego stopnia", "niestacjonarne", "2026/2027")[0]
    assert (electrical.semesters, electrical.hours) == (8, 1630)
    physics = next(c for c in electrical.courses if c.name == "Fizyczne podstawy techniki 1")
    assert (physics.lecture, physics.exercises, physics.hours, physics.ects) == (15, 10, 25, 5)
    automation = store.find("Automatyka i robotyka", "drugiego stopnia", cycle="2026/2027")[0]
    assert (automation.semesters, automation.hours, automation.practice_hours, automation.practice_ects) == (
        3, 1145, 360, 18.0)
    assert {row.faculty for row in store.rows if "47/2026" in row.resolution} == {
        "Wydział Elektrotechniki i Informatyki"}


@real
def test_real_programs_mathematics_and_applied_physics():
    """Wydział Matematyki i Fizyki Stosowanej: część 1 z uchwały 48/2026 (wszystkie kierunki, sprawdzone ręcznie
    z PDF), przedmioty z planu w KRK."""
    store = Programs(STUDIA_PATH)
    data = store.find("Inżynieria i analiza danych", "pierwszego stopnia", cycle="2026/2027")[0]
    assert (data.semesters, data.ects, data.hours, data.practice_hours, data.practice_ects) == (7, 210, 3395, 720, 20.0)
    medicine = store.find("Inżynieria w medycynie", "pierwszego stopnia", cycle="2026/2027")[0]
    assert (medicine.hours, medicine.practice_hours, medicine.practice_ects, medicine.practice_semester) == (
        2690, None, 4.0, "7")
    first = store.find("Matematyka", "pierwszego stopnia", cycle="2026/2027")[0]
    assert (first.semesters, first.ects, first.hours, first.title, first.practice_hours) == (6, 180, 2265, "licencjat",
                                                                                           120)
    analysis = next(c for c in first.courses if c.name == "Analiza matematyczna 1")
    assert (analysis.lecture, analysis.exercises, analysis.hours, analysis.ects) == (60, 60, 120, 9)
    second = store.find("Matematyka", "drugiego stopnia", cycle="2026/2027")[0]
    assert (second.semesters, second.ects, second.hours, second.title) == (4, 120, 1500, "magister")
    assert any(c.name == "Analiza ekonomiczno-finansowa" and c.hours == 60 for c in second.courses)
