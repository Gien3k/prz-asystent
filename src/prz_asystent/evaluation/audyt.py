"""Audyt rozmów z magazynem studiów: ponad 250 scenariuszy, w tym ponad 100 rozmów wieloturowych (End-to-End).

Scenariusz to rozmowa: kolejne wiadomości osoby pytającej albo kliknięcia przycisków wyboru pod poprzednią odpowiedzią
(dopytanie o wydział, stopień, semestr, specjalność, osobę, przedmiot). Każda tura przechodzi przez cały potok
asystenta (`Assistant.ask`) z historią rozmowy taką jak w aplikacji (pytania w brzmieniu zrozumianym przez asystenta).

Kategorie:
1. rozpoznawanie kierunków — wszystkie kierunki magazynu w dopełniaczu („kolega z mechaniki i budowy maszyn”)
   i miejscowniku („na lotnictwie i kosmonautyce”), skróty („na AiR”), nazwy potoczne i literówki — zawsze przy
   aktywnym profilu USOS innego kierunku (profil nie może nadpisać kierunku z pytania);
2. rozmowy wieloturowe — prowadzący i kontynuacje („to tylko tyle?”, „a w semestrze letnim?”), zmiana tematu,
   dopytanie z przyciskami (wariant kierunku, semestr innej osoby, specjalność, osoba, przedmiot, dwuznaczna
   kontynuacja), lista semestru z korektą, egzaminami, przedmiotem z pozycji listy i opłatą za powtarzanie;
3. przedmioty, karty KRK, zagadnienia dyplomowe, formularze i opłaty na wszystkich wydziałach.

Kontrole w każdej turze: oczekiwane karty i dane (kierunek, wydział, stopień, semestr, osoba, zakres), przyciski,
brak profilu przy pytaniu o inną osobę, brak odmowy przy kartach danych (aplikacja dopisywała do odmowy opis zakresu
asystenta), brak sprzeczności nazwy kierunku między tekstem a kartą i czas odpowiedzi do 25 s (z modelem).

Tryby: `pytest tests/test_audyt_250.py` — atrapy modelu i wyszukiwania (bez sieci); z Bielikiem:
`.venv\\Scripts\\python.exe -I -m prz_asystent.evaluation audyt` — prawdziwy potok, zapis przebiegu w
data/eval_runs/audyt-RRRR-MM-DD.jsonl (wznawialny) i raport reports/audyt-250-scenariuszy-e2e.md.
"""

from __future__ import annotations

import json
import re
import sys
import time
from collections import Counter, defaultdict
from types import SimpleNamespace
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

from ..answering.checks import programme_conflicts
from ..answering.hints import Hint
from ..answering.question import Turn
from ..profile import Profile, Programme

DAY = date(2026, 11, 9)
LIMIT_S = 25.0
RUNS_DIR = Path("data/eval_runs")
REPORT_PATH = Path("reports/audyt-250-scenariuszy-e2e.md")
SCOPE_TEXT = "Asystent zna regulaminy"
FACULTIES = {"WEiI": "Wydział Elektrotechniki i Informatyki", "WZ": "Wydział Zarządzania",
             "WCh": "Wydział Chemiczny", "WBIŚiA": "Wydział Budownictwa, Inżynierii Środowiska i Architektury",
             "WMiFS": "Wydział Matematyki i Fizyki Stosowanej",
             "WMT": "Wydział Mechaniczno-Technologiczny w Stalowej Woli", "WBMiL": "Wydział Budowy Maszyn i Lotnictwa"}
LEVELS = {"I": "pierwszego stopnia", "II": "drugiego stopnia"}
CATEGORIES = {1: "Rozpoznawanie kierunków (odmiana, skróty, literówki) przy profilu innego kierunku",
              2: "Rozmowy wieloturowe (kontekst, zmiana tematu, dopytanie z przyciskami)",
              3: "Przedmioty, karty KRK, zagadnienia, formularze i opłaty (7 wydziałów)"}

# Kierunki magazynu w dopełniaczu i miejscowniku (pytania „kolega z …”, „na …”).
FORMS: dict[str, tuple[str, str]] = {
    "Architektura": ("architektury", "architekturze"),
    "Automatyka i robotyka": ("automatyki i robotyki", "automatyce i robotyce"),
    "Bezpieczeństwo wewnętrzne": ("bezpieczeństwa wewnętrznego", "bezpieczeństwie wewnętrznym"),
    "Biotechnologia": ("biotechnologii", "biotechnologii"),
    "Budownictwo": ("budownictwa", "budownictwie"),
    "Chemical Engineering and Technology": ("Chemical Engineering and Technology", "Chemical Engineering and Technology"),
    "Civil engineering": ("Civil engineering", "Civil engineering"),
    "Clean Energy": ("Clean Energy", "Clean Energy"),
    "Elektromobilność": ("elektromobilności", "elektromobilności"),
    "Elektronika i telekomunikacja": ("elektroniki i telekomunikacji", "elektronice i telekomunikacji"),
    "Elektrotechnika": ("elektrotechniki", "elektrotechnice"),
    "Energetyka": ("energetyki", "energetyce"),
    "Finanse i rachunkowość": ("finansów i rachunkowości", "finansach i rachunkowości"),
    "Geodezja i planowanie przestrzenne": ("geodezji i planowania przestrzennego", "geodezji i planowaniu przestrzennym"),
    "Informatyka": ("informatyki", "informatyce"),
    "Inteligentne systemy i technologie produkcji": ("inteligentnych systemów i technologii produkcji",
                                                     "inteligentnych systemach i technologiach produkcji"),
    "Inżynieria chemiczna i procesowa": ("inżynierii chemicznej i procesowej", "inżynierii chemicznej i procesowej"),
    "Inżynieria farmaceutyczna": ("inżynierii farmaceutycznej", "inżynierii farmaceutycznej"),
    "Inżynieria i analiza danych": ("inżynierii i analizy danych", "inżynierii i analizie danych"),
    "Inżynieria materiałowa": ("inżynierii materiałowej", "inżynierii materiałowej"),
    "Inżynieria mechaniczna": ("inżynierii mechanicznej", "inżynierii mechanicznej"),
    "Inżynieria procesów biznesowych": ("inżynierii procesów biznesowych", "inżynierii procesów biznesowych"),
    "Inżynieria w medycynie": ("inżynierii w medycynie", "inżynierii w medycynie"),
    "Inżynieria wzornictwa przemysłowego": ("inżynierii wzornictwa przemysłowego",
                                            "inżynierii wzornictwa przemysłowego"),
    "Inżynieria środków transportu": ("inżynierii środków transportu", "inżynierii środków transportu"),
    "Inżynieria środowiska": ("inżynierii środowiska", "inżynierii środowiska"),
    "Logistyka": ("logistyki", "logistyce"),
    "Lotnictwo i kosmonautyka": ("lotnictwa i kosmonautyki", "lotnictwie i kosmonautyce"),
    "Matematyka": ("matematyki", "matematyce"),
    "Mechanika i budowa maszyn": ("mechaniki i budowy maszyn", "mechanice i budowie maszyn"),
    "Mechatronika": ("mechatroniki", "mechatronice"),
    "Modern Management": ("Modern Management", "Modern Management"),
    "Nowoczesne materiały lotnicze": ("nowoczesnych materiałów lotniczych", "nowoczesnych materiałach lotniczych"),
    "Szkoła Doktorska": ("Szkoły Doktorskiej", "Szkole Doktorskiej"),
    "Technologia chemiczna": ("technologii chemicznej", "technologii chemicznej"),
    "Technologie wodorowe": ("technologii wodorowych", "technologiach wodorowych"),
    "Transport": ("transportu", "transporcie"),
    "Zarządzanie": ("zarządzania", "zarządzaniu"),
    "Zarządzanie i inżynieria produkcji": ("zarządzania i inżynierii produkcji", "zarządzaniu i inżynierii produkcji"),
}
FDP = "Inżynieria i analiza danych"


@dataclass
class Step:
    """Tura rozmowy: wiadomość (`text`) albo kliknięcie przycisku z poprzedniej odpowiedzi (`click`: fragment
    podpisu); `rewrite` — przepisanie pytania przez atrapę modelu (tryb bez modelu); `expect` — kontrole tury."""

    text: str | None = None
    click: str | None = None
    expect: dict[str, Any] = field(default_factory=dict)
    rewrite: str | None = None


@dataclass
class Scenario:
    id: str
    category: int
    faculty: str
    title: str
    steps: list[Step]
    profile: dict[str, Any] | None = None
    day: date = DAY

    @property
    def multi(self) -> bool:
        return len(self.steps) > 1


def make_profile(spec: dict[str, Any] | None) -> Profile | None:
    """Profil jak po logowaniu przez USOS: {kierunek, wydzial (skrót), stopien (I/II), forma, cykl, semestr}."""
    if not spec:
        return None
    return Profile("student", [Programme(spec["kierunek"], FACULTIES[spec["wydzial"]], LEVELS[spec.get("stopien", "I")],
                                         spec.get("forma", "stacjonarne"), spec.get("cykl"), spec.get("semestr"),
                                         spec.get("kod"), spec.get("blok"), spec.get("start"))])


PROFILE_FDP = {"kierunek": FDP, "wydzial": "WMiFS", "stopien": "II", "cykl": "2025/2026"}
PROFILE_EF = {"kierunek": "Informatyka", "wydzial": "WEiI", "stopien": "I", "cykl": "2024/2025"}


# --- budowa scenariuszy

def _levels(store: Any, name: str) -> list[str]:
    return sorted({row.level for row in store.find(name)})


def _faculties(store: Any, name: str, level: str | None = None, cycle: str | None = None) -> list[str]:
    """Wydziały kierunku (w stopniu i cyklu, a bez programu w tym cyklu — w każdym)."""
    rows = store.find(name, level or None, cycle=cycle) or store.find(name, level or None)
    return sorted({store.faculty_of.get(row.code, row.faculty) for row in rows})


def _level_phrase(level: str) -> str:
    return {"pierwszego stopnia": "I stopnia", "drugiego stopnia": "II stopnia"}.get(level, "")


def build(store: Any) -> list[Scenario]:
    scenarios: list[Scenario] = []
    scenarios += _programmes(store)
    scenarios += _conversations(store)
    scenarios += _single(store)
    ids = [scenario.id for scenario in scenarios]
    assert len(ids) == len(set(ids)), [ident for ident, count in Counter(ids).items() if count > 1]
    return scenarios


def _programme_case(store: Any, ident: str, name: str, question: str, other: bool, profile: dict[str, Any],
                    title: str) -> Scenario:
    """Pytanie o 1. semestr kierunku `name`; kierunek na dwóch wydziałach — dopytanie i wybór WBMiL."""
    level = next((level for level in ("pierwszego stopnia", "drugiego stopnia") if level in _levels(store, name)),
                 None)
    final = {"programme": name, "semester": 1, "not_programme": profile["kierunek"], "kind": "odpowiedz"}
    if level:
        final["level"] = level
    if other:
        final["no_profile"] = True
    steps = [Step(question, expect=final)]
    # Dwa wydziały w tym stopniu (inna osoba — każdy cykl, profil innego kierunku — cykl z profilu): dopytanie.
    faculties = _faculties(store, name, level, None if other else profile.get("cykl"))
    if len(faculties) > 1:
        steps = [Step(question, expect={"kind": "dopytanie", "choices_has": ["WBMiL", "WMT"],
                                        "no_profile": other}),
                 Step(click="WBMiL", expect={**final, "faculty": "WBMiL"})]
    faculty = faculties[0] if faculties else "PRz"
    return Scenario(ident, 1, faculty, title, steps, profile)


def _programmes(store: Any) -> list[Scenario]:
    found: list[Scenario] = []
    for index, name in enumerate(sorted(FORMS), start=1):
        if not store.find(name):
            continue
        genitive, locative = FORMS[name]
        profile = PROFILE_EF if name == FDP else PROFILE_FDP
        level = next((level for level in ("pierwszego stopnia", "drugiego stopnia") if level in _levels(store, name)),
                     "")
        phrase = _level_phrase(level)
        if name == "Szkoła Doktorska":
            questions = ("Jakie zajęcia ma na 1 semestrze mój znajomy ze Szkoły Doktorskiej?",
                         "Jakie przedmioty są na 1 semestrze w Szkole Doktorskiej?")
        else:
            prep = "ze" if genitive[:1].lower() in "sz" and genitive[1:2].lower() in "zt" else "z"
            questions = (f"Jakie zajęcia ma na 1 semestrze mój kolega {prep} {genitive} {phrase}?".replace("  ", " "),
                         f"Jakie przedmioty są na 1 semestrze na {locative} {phrase}?".replace("  ", " "))
        found.append(_programme_case(store, f"K1-{index:02d}d", name, questions[0], True, profile,
                                     f"dopełniacz: „{genitive}” (inna osoba)"))
        found.append(_programme_case(store, f"K1-{index:02d}m", name, questions[1], False, profile,
                                     f"miejscownik: „{locative}” (profil innego kierunku)"))
    extra = [
        ("K1-S01", "Informatyka", "Jakie przedmioty są na 1 semestrze na infie I stopnia?", False, "skrót „na infie”"),
        ("K1-S02", "Automatyka i robotyka", "Jakie zajęcia są na 1 semestrze na AiR I stopnia?", False, "skrót „AiR”"),
        ("K1-S03", "Zarządzanie i inżynieria produkcji", "Jakie zajęcia ma na 1 semestrze kolega z ZIP I stopnia?",
         True, "skrót „ZIP” (dwa wydziały)"),
        ("K1-S04", "Mechanika i budowa maszyn", "Jakie przedmioty są na 1 semestrze na MiBM I stopnia?", False,
         "skrót „MiBM” (dwa wydziały)"),
        ("K1-S05", "Lotnictwo i kosmonautyka", "Jakie zajęcia ma na 1 semestrze koleżanka z LiK I stopnia?", True,
         "skrót „LiK”"),
        ("K1-S06", "Budownictwo", "Jakie zajęcia ma na 1 semestrze mój wspólokator z budownictwa I stopnia?", True,
         "literówka „wspólokator”"),
        ("K1-S07", "Architektura", "Jakie przedmioty są na 1 semestrze na architektóry I stopnia?", False,
         "literówka „architektóry”"),
        ("K1-S08", "Logistyka", "Jakie przedmioty są na 1 semestrze na logistyce I stopnia?", False, "„na logistyce”"),
        ("K1-S09", "Budownictwo", "Jakie zajęcia ma na 1 semestrze kolega z budowlanki I stopnia?", True,
         "potocznie „budowlanka”"),
        ("K1-S10", "Matematyka", "Jakie przedmioty są na 1 semestrze na matmie I stopnia?", False, "potocznie „matma”"),
        ("K1-S11", "Elektrotechnika", "Jakie zajęcia ma na 1 semestrze brat z elektryka I stopnia?", True,
         "potocznie „elektryk”"),
        ("K1-S12", "Biotechnologia", "Jakie zajęcia ma na 1 semestrze siostra z biotechu I stopnia?", True,
         "potocznie „biotech”"),
        ("K1-S13", "Informatyka", "Jakie zajęcia ma na 1 semestrze chłopak, który studiuje na kierunku inforamtyka "
                                  "I stopnia?", True, "literówka „inforamtyka”"),
        ("K1-S14", "Finanse i rachunkowość", "Jakie zajęcia ma na 1 semestrze dziewczyna z finansów I stopnia?", True,
         "potocznie „finanse”"),
    ]
    for ident, name, question, other, title in extra:
        found.append(_programme_case(store, ident, name, question, other, PROFILE_EF if name == FDP else PROFILE_FDP,
                                     title))
    return found


TEACHERS = [  # (wydział, pytanie, nazwisko, imię) — osoby o unikalnym nazwisku w kartach
    ("WBMiL", "dr Radoń", "Radoń", "Magdalena"), ("WBMiL", "prof. Majka", "Majka", "Andrzej"),
    ("WBIŚiA", "prof. Gosztyła", "Gosztyła", "Marek"), ("WBIŚiA", "prof. Bichajło", "Bichajło", "Lesław"),
    ("WMT", "prof. Tupaj", "Tupaj", "Mirosław"), ("WMT", "dr Chmielowiec", "Chmielowiec", "Andrzej"),
    ("WZ", "dr Stecko", "Stecko", "Justyna"), ("WZ", "dr hab. Barć", "Barć", "Marek"),
    ("WCh", "prof. Tyrka", "Tyrka", "Mirosław"), ("WCh", "prof. Oliwa", "Oliwa", "Rafał"),
    ("WMiFS", "prof. Banaś", "Banaś", "Józef"), ("WMiFS", "dr Wojnarowska", "Wojnarowska", "Wiktoria"),
    ("WEiI", "prof. Korkosz", "Korkosz", "Mariusz"), ("WEiI", "dr Leśko", "Leśko", "Marcin"),
]
# Profile z planem semestru (lista zajęć, korekta semestru, egzaminy, przedmiot z listy, opłata).
OWN = [
    ("WMiFS", {"kierunek": FDP, "wydzial": "WMiFS", "stopien": "II", "cykl": "2025/2026"}, 2, 1),
    ("WEiI", {"kierunek": "Informatyka", "wydzial": "WEiI", "cykl": "2024/2025",
              "blok_nazwa": "AA - Inżynieria systemów informatycznych"}, 5, 4),
    ("WZ", {"kierunek": "Logistyka", "wydzial": "WZ", "cykl": "2024/2025",
            "blok_nazwa": "BT 2. Zarządzanie procesami logistycznymi"}, 5, 4),
    ("WBIŚiA", {"kierunek": "Budownictwo", "wydzial": "WBIŚiA", "cykl": "2024/2025"}, 5, 4),
    ("WCh", {"kierunek": "Biotechnologia", "wydzial": "WCh", "cykl": "2024/2025",
             "blok_nazwa": "Biochemia stosowana"}, 5, 4),
    ("WMiFS", {"kierunek": "Matematyka", "wydzial": "WMiFS", "cykl": "2024/2025"}, 5, 4),
    ("WBMiL", {"kierunek": "Lotnictwo i kosmonautyka", "wydzial": "WBMiL", "cykl": "2023/2024",
               "blok_nazwa": "Pilotaż"}, 7, 6),
    ("WMT", {"kierunek": "Zarządzanie i inżynieria produkcji", "wydzial": "WMT", "cykl": "2025/2026"}, 3, 2),
    ("WEiI", {"kierunek": "Elektrotechnika", "wydzial": "WEiI", "cykl": "2025/2026"}, 3, 2),
    ("WZ", {"kierunek": "Zarządzanie", "wydzial": "WZ", "cykl": "2025/2026"}, 3, 2),
]
# Inna osoba: (wydział, pytanie, oczekiwany kierunek, przycisk 1, przycisk 2 albo None, semestr po kliknięciach)
OTHERS = [
    ("WBMiL", "Jakie zajęcia ma w tym semestrze mój współlokator z mechaniki i budowy maszyn 2 semestr studia "
              "magisterskie?", "Mechanika i budowa maszyn", "WBMiL", None, 2),
    ("WMT", "jakie zajęcia ma współlokator z mechaniki i budowy maszyn 2 semestr studia magisterskie", "Mechanika i "
            "budowa maszyn", "WMT", None, 2),
    ("WBIŚiA", "jakie zajęcia są na budownictwie na 2 semestrze?", "Budownictwo", "I stopień", None, 2),
    ("WEiI", "Jakie zajęcia ma w tym semestrze moja siostra na informatyce?", "Informatyka", "II stopień", "1. semestr", 1),
    ("WMT", "Jakie zajęcia ma na 3 semestrze kolega z ZIP I stopnia?", "Zarządzanie i inżynieria produkcji", "WMT",
     None, 3),
    ("WBMiL", "Jakie zajęcia ma na 3 semestrze kolega z ZIP I stopnia?", "Zarządzanie i inżynieria produkcji", "WBMiL",
     None, 3),
    ("WZ", "Jakie przedmioty ma na 2 semestrze moja koleżanka z logistyki?", "Logistyka", "I stopień", None, 2),
    ("WZ", "Co ma na 4 semestrze mój brat na zarządzaniu?", "Zarządzanie", "I stopień", None, 4),
    ("WCh", "Jakie zajęcia ma na 3 semestrze znajoma z biotechnologii?", "Biotechnologia", "I stopień", None, 3),
    ("WCh", "Jakie zajęcia ma w tym semestrze mój chłopak na technologii chemicznej?", "Technologia chemiczna",
     "II stopień", "2. semestr", 2),
    ("WEiI", "Jakie zajęcia ma na 1 semestrze mój znajomy z automatyki i robotyki?", "Automatyka i robotyka",
     "II stopień", None, 1),
    ("WEiI", "Jakie zajęcia ma na 5 semestrze kolega z elektroniki i telekomunikacji?", "Elektronika i telekomunikacja",
     "I stopień", None, 5),
    ("WEiI", "Co ma na 2 semestrze koleżanka na elektrotechnice?", "Elektrotechnika", "II stopień", None, 2),
    ("WBIŚiA", "Jakie zajęcia ma moja dziewczyna na architekturze na 3 semestrze?", "Architektura", "I stopień", None,
     3),
    ("WBIŚiA", "Jakie zajęcia ma w tym semestrze kuzyn na inżynierii środowiska?", "Inżynieria środowiska",
     "I stopień", "3. semestr", 3),
    ("WBIŚiA", "Jakie zajęcia ma na 1 semestrze ktoś z geodezji?", "Geodezja i planowanie przestrzenne", "II stopień",
     None, 1),
    ("WBMiL", "Jakie zajęcia ma na 3 semestrze kolega z lotnictwa i kosmonautyki?", "Lotnictwo i kosmonautyka",
     "I stopień", None, 3),
    ("WBMiL", "Jakie zajęcia ma na 2 semestrze znajomy z mechatroniki?", "Mechatronika", "I stopień", None, 2),
    ("WBMiL", "Jakie zajęcia ma w tym semestrze współlokator z inżynierii materiałowej?", "Inżynieria materiałowa",
     "I stopień", "5. semestr", 5),
    ("WMiFS", "Jakie zajęcia ma na 3 semestrze koleżanka z matematyki?", "Matematyka", "I stopień", None, 3),
    ("WMiFS", "Jakie zajęcia ma na 1 semestrze kolega z inżynierii w medycynie?", "Inżynieria w medycynie",
     "II stopień", None, 1),
    ("WZ", "Jakie zajęcia ma na 3 semestrze mój znajomy z finansów i rachunkowości?", "Finanse i rachunkowość",
     "I stopień", None, 3),
    ("WZ", "Jakie zajęcia ma na 2 semestrze siostra z bezpieczeństwa wewnętrznego?", "Bezpieczeństwo wewnętrzne",
     "II stopień", None, 2),
    ("WMT", "Jakie zajęcia ma na 1 semestrze kolega z inteligentnych systemów i technologii produkcji?",
     "Inteligentne systemy i technologie produkcji", "I stopień", None, 1),
    ("WCh", "Jakie zajęcia ma na 3 semestrze koleżanka z inżynierii farmaceutycznej?", "Inżynieria farmaceutyczna",
     "I stopień", None, 3),
    ("WBMiL", "Jakie zajęcia ma na 1 semestrze współlokator z inżynierii środków transportu?",
     "Inżynieria środków transportu", "II stopień", None, 1),
    ("WBIŚiA", "Jakie zajęcia ma na 4 semestrze brat z energetyki?", "Energetyka", "I stopień", None, 4),
    ("WBMiL", "Jakie zajęcia ma na 2 semestrze znajoma z nowoczesnych materiałów lotniczych?",
     "Nowoczesne materiały lotnicze", "I stopień", None, 2),
    ("WBMiL", "Jakie zajęcia ma na 1 semestrze kolega z inżynierii wzornictwa przemysłowego?",
     "Inżynieria wzornictwa przemysłowego", "II stopień", None, 1),
    ("WEiI", "Jakie zajęcia ma w tym semestrze kolega z informatyki I stopnia?", "Informatyka", "5. semestr", None, 5),
]
SPECIALITIES = [  # profil bez wybranej specjalności — lista semestru z przyciskami specjalności
    ("WEiI", "Informatyka", "I", "2024/2025"), ("WBMiL", "Lotnictwo i kosmonautyka", "I", "2023/2024"),
    ("WBMiL", "Mechanika i budowa maszyn", "I", "2024/2025"), ("WZ", "Zarządzanie", "I", "2024/2025"),
    ("WCh", "Technologia chemiczna", "I", "2025/2026"), ("WCh", "Biotechnologia", "I", "2024/2025"),
    ("WEiI", "Elektrotechnika", "I", "2023/2024"), ("WZ", "Logistyka", "I", "2024/2025"),
    ("WZ", "Bezpieczeństwo wewnętrzne", "II", "2025/2026"), ("WBIŚiA", "Budownictwo", "II", "2025/2026"),
]
AMBIGUOUS = [  # słowo pasuje do kilku różnych przedmiotów planu — dopytanie z przyciskami przedmiotów
    ("WEiI", {"kierunek": "Informatyka", "wydzial": "WEiI", "cykl": "2024/2025"}, "Jak zaliczyć matematykę?"),
    ("WEiI", {"kierunek": "Informatyka", "wydzial": "WEiI", "cykl": "2024/2025"}, "Jak zaliczyć programowanie?"),
    ("WCh", {"kierunek": "Technologia chemiczna", "wydzial": "WCh", "cykl": "2025/2026"}, "Jak zaliczyć chemię?"),
    ("WMiFS", {"kierunek": FDP, "wydzial": "WMiFS", "stopien": "II", "cykl": "2025/2026"}, "Jak zaliczyć statystykę?"),
    ("WZ", {"kierunek": "Zarządzanie", "wydzial": "WZ", "cykl": "2024/2025"}, "Jak zaliczyć zarządzanie?"),
    ("WBIŚiA", {"kierunek": "Budownictwo", "wydzial": "WBIŚiA", "cykl": "2024/2025"}, "Jak zaliczyć konstrukcje?"),
    ("WBMiL", {"kierunek": "Mechanika i budowa maszyn", "wydzial": "WBMiL", "cykl": "2024/2025"},
     "Jak zaliczyć mechanikę?"),
    ("WMiFS", {"kierunek": "Matematyka", "wydzial": "WMiFS", "cykl": "2024/2025"}, "Jak zaliczyć analizę?"),
]


def _conversations(store: Any) -> list[Scenario]:
    found: list[Scenario] = []

    def add(ident: str, faculty: str, title: str, steps: list[Step], profile: dict[str, Any] | None = None) -> None:
        found.append(Scenario(ident, 2, faculty, title, steps, profile))

    # Rozmowy ze zgłoszenia (przeglądarka).
    add("R2-01", "WEiI", "Paszkiewicz: wszystkie → w tym semestrze → u mnie na kierunku", [
        Step("Jakie przedmioty prowadzi dr Paszkiewicz?", expect={"teachers": {"person": "Paszkiewicz", "term": None}}),
        Step("a w tym semestrze?", expect={"teachers": {"person": "Paszkiewicz", "term": "zimowy"},
                                           "asked_has": ["Paszkiewicz"]}),
        Step("a które z nich są u mnie na kierunku?", expect={"teachers": {"person": "Paszkiewicz", "term": "zimowy",
                                                                           "where": FDP}})], PROFILE_FDP)
    add("R2-02", "WMiFS", "Kowalik: w tym semestrze → nic więcej? → letni → współlokator z MiBM (zmiana tematu)", [
        Step("Jakie przedmioty prowadzi dr Kowalik w tym semestrze?", expect={"teachers": {"person": "Kowalik",
                                                                                           "term": "zimowy"}}),
        Step("to tylko tyle nie prowadzi nic więcej?", expect={"teachers": {"person": "Kowalik", "term": None,
                                                                            "counts": True}}),
        Step("a w semestrze letnim co prowadzi?", expect={"teachers": {"person": "Kowalik", "term": "letni"}}),
        Step("A jakie ma zajęcia w tym semestrze mój współlokator z mechaniki i budowy maszyn 2 semestr studia "
             "magisterskie?", expect={"kind": "dopytanie", "choices_has": ["WBMiL", "WMT"], "asked_not": ["Kowalik"],
                                      "no_profile": True}),
        Step(click="WBMiL", expect={"programme": "Mechanika i budowa maszyn", "faculty": "WBMiL",
                                    "level": "drugiego stopnia", "semester": 2, "no_profile": True,
                                    "asked_not": ["Kowalik"]})], PROFILE_FDP)
    add("R2-03", "WMiFS", "lista semestru → korekta → egzaminy → trzeci przedmiot → opłata za powtarzanie", [
        Step("Jakie mam zajęcia w tym semestrze?", expect={"semester": 2, "programme": FDP}),
        Step("ja jestem na 2 semestrze", expect={"semester": 2, "source": "pytanie"}),
        Step("a z czego mam egzamin?", expect={"semester": 2, "asked_has": ["egzamin"]}),
        Step("a kto prowadzi ten trzeci przedmiot?", expect={"subject_any": True, "asked_has": ["Kto prowadzi"]}),
        Step("ile zapłacę jak go nie zdam i będę powtarzał?", expect={"fee": True})], PROFILE_FDP)
    add("R2-04", "WBMiL", "dwuznaczna kontynuacja po prowadzącym → plan zajęć współlokatora", [
        Step("Jakie przedmioty prowadzi dr Kowalik?", expect={"teachers": {"person": "Kowalik"}}),
        Step("a u mojego współlokatora na mechanice?", expect={"kind": "dopytanie", "choices": 2,
                                                                "choices_has": ["Kowalik", "Plan zajęć"]}),
        Step(click="Plan zajęć", expect={"kind": "dopytanie", "choices_has": ["WBMiL", "WMT"], "no_profile": True}),
        Step(click="WBMiL", expect={"programme": "Mechanika i budowa maszyn", "faculty": "WBMiL", "semester": 1,
                                    "switch_has": ["2. semestr"]})], PROFILE_FDP)
    add("R2-05", "WMiFS", "dwuznaczna kontynuacja → czy prowadzący uczy na kierunku", [
        Step("Jakie przedmioty prowadzi dr Kowalik?", expect={"teachers": {"person": "Kowalik"}}),
        Step("a u mojego współlokatora na mechanice?", expect={"kind": "dopytanie", "choices": 2}),
        Step(click="Kowalik", expect={"teachers": {"person": "Kowalik", "where": "Mechanika i budowa maszyn"}})],
        PROFILE_FDP)
    add("R2-06", "WEiI", "Paszkiewicz: nic więcej → na innych kierunkach", [
        Step("Jakie przedmioty prowadzi dr Paszkiewicz w tym semestrze?",
             expect={"teachers": {"person": "Paszkiewicz", "term": "zimowy"}}),
        Step("nie prowadzi nic więcej?", expect={"teachers": {"person": "Paszkiewicz", "term": None, "counts": True}}),
        Step("a na innych kierunkach?", expect={"teachers": {"person": "Paszkiewicz", "where_not": FDP}})], PROFILE_FDP)
    add("R2-07", "WEiI", "kilka osób o nazwisku (Trybus) → wybór osoby → letni", [
        Step("Jakie zajęcia ma dr Trybus?", expect={"kind": "dopytanie", "choices_min": 2}),
        Step(click="Bartosz", expect={"teachers": {"person": "Trybus", "first": "Bartosz"}}),
        Step("a w semestrze letnim?", expect={"teachers": {"person": "Trybus", "first": "Bartosz", "term": "letni"}})])
    add("R2-08", "WEiI", "pięć osób o nazwisku Nowak → dr inż. Marek Nowak → w tym semestrze", [
        Step("Jakie przedmioty prowadzi dr Nowak?", expect={"kind": "dopytanie", "choices_min": 3}),
        Step(click="Marek", expect={"teachers": {"person": "Nowak", "first": "Marek"}}),
        Step("a w tym semestrze?", expect={"teachers": {"person": "Nowak", "first": "Marek", "term": "zimowy"}})])
    add("R2-09", "WEiI", "Strzałka (tytuł zawęża) → letni → u mnie na kierunku", [
        Step("Jakie przedmioty prowadzi dr hab. Strzałka?", expect={"teachers": {"person": "Strzałka",
                                                                                 "first": "Dominik"}}),
        Step("a w semestrze letnim?", expect={"teachers": {"person": "Strzałka", "term": "letni"}}),
        Step("a które z nich są u mnie na kierunku?", expect={"teachers": {"person": "Strzałka", "term": "letni",
                                                                           "where": "Informatyka"}})], PROFILE_EF)
    add("R2-10", "WMiFS", "Górnicki (dopełniacz) → w tym semestrze", [
        Step("Czego uczy prof. Górnickiego?", expect={"teachers": {"person": "Górnicki"}}),
        Step("a w tym semestrze?", expect={"teachers": {"person": "Górnicki", "term": "zimowy"}})])
    for number, (faculty, phrase, surname, first) in enumerate(TEACHERS, start=11):
        add(f"R2-{number:02d}", faculty, f"{phrase}: wszystkie → w tym semestrze → letni", [
            Step(f"Jakie przedmioty prowadzi {phrase}?", expect={"teachers": {"person": surname, "first": first}}),
            Step("a w tym semestrze?", expect={"teachers": {"person": surname, "term": "zimowy"}}),
            Step("a w semestrze letnim?", expect={"teachers": {"person": surname, "term": "letni"}})])
    # Zmiana tematu po pytaniu o prowadzącego: pytanie z własnym kierunkiem bez nazwiska z rozmowy.
    switches = [
        ("WEiI", "dr Paszkiewicz", "Jakie przedmioty są na 3 semestrze informatyki I stopnia?", "Informatyka", 3),
        ("WMiFS", "dr Kowalik", "A jakie zajęcia są na 1 semestrze na matematyce I stopnia?", "Matematyka", 1),
        ("WBMiL", "prof. Majka", "A jakie przedmioty ma na 5 semestrze kolega z lotnictwa i kosmonautyki I stopnia?",
         "Lotnictwo i kosmonautyka", 5),
        ("WZ", "dr Stecko", "Jakie zajęcia ma na 3 semestrze znajomy z logistyki I stopnia?", "Logistyka", 3),
        ("WCh", "prof. Tyrka", "A co jest na 2 semestrze biotechnologii I stopnia?", "Biotechnologia", 2),
        ("WBIŚiA", "prof. Gosztyła", "A jakie przedmioty są na 1 semestrze architektury I stopnia?", "Architektura", 1),
        ("WEiI", "prof. Korkosz", "Jakie zajęcia ma w tym semestrze moja siostra na 3 semestrze elektrotechniki I "
                                  "stopnia?", "Elektrotechnika", 3),
        ("WMT", "prof. Tupaj", "A jakie zajęcia ma na 3 semestrze kolega z ZIP na WMT I stopnia?",
         "Zarządzanie i inżynieria produkcji", 3),
    ]
    for number, (faculty, person, question, programme, semester) in enumerate(switches, start=1):
        surname = person.split()[-1]
        add(f"R3-{number:02d}", faculty, f"zmiana tematu po {person}: plan kierunku bez nazwiska z rozmowy", [
            Step(f"Jakie przedmioty prowadzi {person}?", expect={"teachers": {"person": surname}}),
            Step(question, expect={"programme": programme, "semester": semester, "asked_not": [surname],
                                   "none": ["teachers"]})], PROFILE_FDP)
    # Lista semestru z profilem: korekta, egzaminy, przedmiot z pozycji listy, opłata za powtarzanie.
    for number, (faculty, spec, semester, corrected) in enumerate(OWN, start=1):
        profile = dict(spec)
        if "blok_nazwa" in profile:
            profile["blok"] = _block(store, profile["kierunek"], profile.get("stopien", "I"), profile["cykl"],
                                     profile.pop("blok_nazwa"))
        add(f"R4-{number:02d}", faculty, f"{spec['kierunek']}: semestr {semester} → korekta {corrected} → egzaminy → "
                                         "trzeci przedmiot → opłata", [
            Step("Jakie mam zajęcia w tym semestrze?", expect={"semester": semester, "programme": spec["kierunek"]}),
            Step(f"ja jestem na {corrected} semestrze", expect={"semester": corrected, "source": "pytanie"}),
            Step("a z czego mam egzamin?", expect={"semester": corrected, "asked_has": ["egzamin"]}),
            Step("a kto prowadzi ten trzeci przedmiot?", expect={"subject_any": True, "asked_has": ["Kto prowadzi"]}),
            Step("ile zapłacę jak go nie zdam i będę powtarzał?", expect={"fee": True})], profile)
    # Inna osoba: dopytanie o wariant i semestr, kliknięcia, kontynuacja „a na następnym?”.
    for number, (faculty, question, programme, first, second, semester) in enumerate(OTHERS, start=1):
        # Semestr innej osoby nieznany: 1. semestr od razu, inny — przełącznikiem nad tabelą (decyzja 1).
        if first.endswith("semestr"):
            steps = [Step(question, expect={"programme": programme, "semester": 1, "switch_has": [first]}),
                     Step(click=first, expect={"programme": programme, "semester": semester})]
        else:
            steps = [Step(question, expect={"kind": "dopytanie", "choices_has": [first]})]
            if second:
                steps.append(Step(click=first, expect={"programme": programme, "semester": 1,
                                                       "switch_has": [second]}))
                steps.append(Step(click=second, expect={"programme": programme, "semester": semester}))
            else:
                steps.append(Step(click=first, expect={"programme": programme, "semester": semester}))
        nxt = semester + 1
        steps.append(Step(f"a na {nxt} semestrze?", expect={"programme": programme, "semester": nxt}))
        add(f"R5-{number:02d}", faculty, f"inna osoba / inny kierunek: {programme} — dopytanie i wybór", steps,
            PROFILE_FDP if programme != FDP else PROFILE_EF)
    # Specjalności: lista semestru bez wybranej specjalności, przyciski specjalności.
    for number, (faculty, name, level, cycle) in enumerate(SPECIALITIES, start=1):
        add(f"R6-{number:02d}", faculty, f"{name}: lista semestru bez specjalności → wybór specjalności", [
            Step("Jakie mam zajęcia w tym semestrze?", expect={"programme": name, "choices_min": 2,
                                                               "complete": False}),
            Step(click="", expect={"programme": name, "speciality": True, "complete": True})],
            {"kierunek": name, "wydzial": faculty, "stopien": level, "cykl": cycle})
    # Kilka przedmiotów pasuje do słowa z pytania: dopytanie z przyciskami przedmiotów.
    for number, (faculty, spec, question) in enumerate(AMBIGUOUS, start=1):
        add(f"R7-{number:02d}", faculty, f"{spec['kierunek']}: „{question}” — kilka przedmiotów", [
            Step(question, expect={"kind": "dopytanie", "choices_min": 2}),
            Step(click="", expect={"subject_any": True})], spec)
    # Formularze, zagadnienia i opłaty w rozmowie.
    add("R8-01", "WEiI", "formularz: urlop → IOS", [
        Step("Skąd pobrać podanie o urlop dziekański?", expect={"forms": True}),
        Step("a o indywidualną organizację studiów?", expect={"forms": True},
             rewrite="Skąd pobrać podanie o indywidualną organizację studiów?")], PROFILE_EF)
    add("R8-02", "WMiFS", "zagadnienia dyplomowe → studia I stopnia", [
        Step("Jakie są zagadnienia na egzamin dyplomowy?", expect={"topics": "FDP"}),
        Step("a na studiach I stopnia?", expect={"topics": "FDP"},
             rewrite="Jakie są zagadnienia na egzamin dyplomowy na inżynierii i analizie danych I stopnia?")],
        PROFILE_FDP)
    add("R8-03", "WEiI", "opłata: bazy danych → algorytmy", [
        Step("Ile zapłacę za powtarzanie baz danych?", expect={"fee": True}),
        Step("a za algorytmy i struktury danych?", expect={"fee": True},
             rewrite="Ile zapłacę za powtarzanie przedmiotu Algorytmy i struktury danych?")], PROFILE_EF)
    add("R8-04", "WZ", "warunek → formularz", [
        Step("Jak dostać wpis warunkowy?", expect={"kind_not": "blad"}),
        Step("a skąd pobrać wniosek o wpis warunkowy?", expect={"forms": True})],
        {"kierunek": "Logistyka", "wydzial": "WZ", "cykl": "2024/2025"})
    add("R8-05", "WCh", "karta przedmiotu → literatura", [
        Step("Jak zaliczyć chemię fizyczną?", expect={"subject": "Chemia fizyczna"}),
        Step("a jaka jest literatura?", expect={"subject": "Chemia fizyczna"},
             rewrite="Jaka jest literatura do przedmiotu Chemia fizyczna?")],
        {"kierunek": "Technologia chemiczna", "wydzial": "WCh", "cykl": "2025/2026"})
    add("R8-06", "WBMiL", "karta przedmiotu → prowadzący", [
        Step("Jak zaliczyć mechanikę płynów?", expect={"subject_any": True}),
        Step("a kto prowadzi ten przedmiot?", expect={"subject_any": True},
             rewrite="Kto prowadzi przedmiot Mechanika płynów?")],
        {"kierunek": "Lotnictwo i kosmonautyka", "wydzial": "WBMiL", "cykl": "2024/2025"})
    add("R8-07", "WMT", "obiegówka → po obronie", [
        Step("Gdzie znajdę obiegówkę?", expect={"kind_not": "blad"}),
        Step("a kiedy trzeba ją złożyć?", expect={"kind_not": "blad"},
             rewrite="Kiedy trzeba złożyć elektroniczną kartę obiegową?")],
        {"kierunek": "Zarządzanie i inżynieria produkcji", "wydzial": "WMT", "cykl": "2025/2026"})
    add("R8-08", "WBIŚiA", "praktyki → godziny w programie", [
        Step("Ile godzin praktyki zawodowej jest na moim kierunku?", expect={"programme": "Budownictwo"}),
        Step("a w którym semestrze?", expect={"programme": "Budownictwo"},
             rewrite="W którym semestrze jest praktyka zawodowa na budownictwie I stopnia?")],
        {"kierunek": "Budownictwo", "wydzial": "WBIŚiA", "cykl": "2024/2025"})
    return found


def _block(store: Any, name: str, level: str, cycle: str, block: str) -> str | None:
    for row in store.find(name, LEVELS.get(level, level), "stacjonarne", cycle):
        for ident, label in row.blocks.items():
            if label == block:
                return ident
    return None


def _single(store: Any) -> list[Scenario]:
    found: list[Scenario] = []

    def add(ident: str, faculty: str, title: str, question: str, expect: dict[str, Any],
            profile: dict[str, Any] | None = None) -> None:
        found.append(Scenario(ident, 3, faculty, title, [Step(question, expect=expect)], profile))

    courses = [  # (wydział, kierunek, cykl, stopień, przedmiot w pytaniu, nazwa w planie)
        ("WEiI", "Informatyka", "2024/2025", "I", "bazy danych", "Bazy danych"),
        ("WEiI", "Elektrotechnika", "2025/2026", "I", "teorię obwodów", "Teoria obwodów"),
        ("WEiI", "Automatyka i robotyka", "2025/2026", "I", "podstawy robotyki", None),
        ("WZ", "Logistyka", "2024/2025", "I", "logistykę produkcji", None),
        ("WZ", "Finanse i rachunkowość", "2024/2025", "I", "rachunkowość finansową", None),
        ("WZ", "Zarządzanie", "2024/2025", "I", "mikroekonomię", None),
        ("WCh", "Technologia chemiczna", "2025/2026", "I", "chemię fizyczną", "Chemia fizyczna"),
        ("WCh", "Biotechnologia", "2025/2026", "I", "mikrobiologię ogólną", "Mikrobiologia ogólna"),
        ("WCh", "Inżynieria farmaceutyczna", "2025/2026", "I", "chemię organiczną", None),
        ("WBIŚiA", "Budownictwo", "2025/2026", "I", "wytrzymałość materiałów", "Wytrzymałość materiałów"),
        ("WBIŚiA", "Architektura", "2025/2026", "I", "historię architektury", "dopytanie"),
        ("WBIŚiA", "Inżynieria środowiska", "2025/2026", "I", "mechanikę płynów", "Mechanika płynów"),
        ("WMiFS", "Matematyka", "2026/2027", "I", "analizę matematyczną 1", "Analiza matematyczna 1"),
        ("WMiFS", FDP, "2025/2026", "II", "statystykę wielowymiarową", "Statystyka wielowymiarowa"),
        ("WMiFS", "Inżynieria w medycynie", "2025/2026", "I", "fizykę 1", "Fizyka I"),
        ("WMT", "Zarządzanie i inżynieria produkcji", "2025/2026", "I", "podstawy zarządzania", "Podstawy zarządzania"),
        ("WBMiL", "Mechanika i budowa maszyn", "2025/2026", "I", "grafikę inżynierską 1", "Grafika inżynierska 1"),
        ("WMT", "Inteligentne systemy i technologie produkcji", "2025/2026", "I", "obróbkę ubytkową", "Obróbka ubytkowa"),
        ("WBMiL", "Lotnictwo i kosmonautyka", "2025/2026", "I", "fizykę 1", "Fizyka 1"),
        ("WBMiL", "Mechatronika", "2026/2027", "I", "termodynamikę", None),
        ("WBMiL", "Mechanika i budowa maszyn", "2024/2025", "I", "wytrzymałość materiałów", None),
    ]
    for number, (faculty, name, cycle, level, asked, course) in enumerate(courses, start=1):
        profile = {"kierunek": name, "wydzial": faculty, "stopien": level, "cykl": cycle}
        # „dopytanie” — słowo pasuje do kilku różnych przedmiotów planu (przyciski przedmiotów).
        expect = ({"kind": "dopytanie", "choices_min": 2} if course == "dopytanie" else
                  {"subject": course, "kind": "odpowiedz"} if course else {"subject_any": True, "kind": "odpowiedz"})
        add(f"P3-{number:02d}", faculty, f"{name}: warunki zaliczenia — {asked}", f"Jak zaliczyć {asked}?", expect,
            profile)
    literature = [
        ("WEiI", "Informatyka", "2024/2025", "I", "algorytmów i struktur danych"),
        ("WZ", "Logistyka", "2024/2025", "I", "podstaw gospodarki magazynowej"),
        ("WCh", "Biotechnologia", "2025/2026", "I", "mikrobiologii ogólnej"),
        ("WBIŚiA", "Budownictwo", "2025/2026", "I", "mechaniki budowli"),
        ("WMiFS", "Matematyka", "2026/2027", "I", "analizy matematycznej 1"),
        ("WMT", "Zarządzanie i inżynieria produkcji", "2025/2026", "I", "podstaw zarządzania"),
        ("WBMiL", "Lotnictwo i kosmonautyka", "2025/2026", "I", "mechaniki lotu"),
    ]
    for number, (faculty, name, cycle, level, asked) in enumerate(literature, start=1):
        add(f"P4-{number:02d}", faculty, f"{name}: literatura — {asked}", f"Jaka jest literatura do {asked}?",
            {"kind": "odpowiedz"}, {"kierunek": name, "wydzial": faculty, "stopien": level, "cykl": cycle})
    teachers = [
        ("WEiI", "Kto prowadzi bazy danych na informatyce I stopnia?", {"subject": "Bazy danych"}),
        ("WCh", "Kto prowadzi mikrobiologię ogólną na biotechnologii I stopnia?", {"subject": "Mikrobiologia ogólna"}),
        ("WMiFS", "Kto prowadzi historię matematyki?", {"course_teachers": True}),
        ("WMiFS", "Kto jest koordynatorem statystyki wielowymiarowej?", {"course_teachers": True}),
        ("WZ", "Jakie przedmioty prowadzi dr Stecko?", {"teachers": {"person": "Stecko"}}),
        ("WBMiL", "Jakie przedmioty prowadzi prof. Rogalski w tym semestrze?",
         {"teachers": {"person": "Rogalski", "term": "zimowy"}}),
        ("WMT", "Czego uczy dr Chmielowiec?", {"teachers": {"person": "Chmielowiec"}}),
    ]
    for number, (faculty, question, expect) in enumerate(teachers, start=1):
        add(f"P5-{number:02d}", faculty, "prowadzący i koordynatorzy", question, expect)
    topics = [
        ("WMiFS", PROFILE_FDP, "FDP"), ("WEiI", PROFILE_EF, "EF"),
        ("WZ", {"kierunek": "Logistyka", "wydzial": "WZ", "cykl": "2023/2024"}, "ZL"),
        ("WBIŚiA", {"kierunek": "Budownictwo", "wydzial": "WBIŚiA", "cykl": "2023/2024"}, "BB"),
        ("WCh", {"kierunek": "Technologia chemiczna", "wydzial": "WCh", "cykl": "2023/2024"}, "CC"),
        ("WBMiL", {"kierunek": "Lotnictwo i kosmonautyka", "wydzial": "WBMiL", "cykl": "2023/2024"}, "ML"),
        ("WMT", {"kierunek": "Zarządzanie i inżynieria produkcji", "wydzial": "WMT", "cykl": "2023/2024"}, "KP"),
    ]
    for number, (faculty, profile, code) in enumerate(topics, start=1):
        add(f"P6-{number:02d}", faculty, f"zagadnienia na egzamin dyplomowy ({code})",
            "Jakie są zagadnienia na egzamin dyplomowy?", {"topics": code}, profile)
    forms = [
        ("WEiI", "Skąd pobrać wniosek o indywidualną organizację studiów?", PROFILE_EF),
        ("WMiFS", "Gdzie znajdę podanie o urlop od zajęć?", PROFILE_FDP),
        ("WZ", "Jaki wniosek złożyć o wpis warunkowy?", {"kierunek": "Logistyka", "wydzial": "WZ", "cykl": "2024/2025"}),
        ("WCh", "Skąd wziąć formularz zgody na powtarzanie przedmiotu?",
         {"kierunek": "Biotechnologia", "wydzial": "WCh", "cykl": "2024/2025"}),
        ("WBIŚiA", "Gdzie jest wniosek o przedłużenie terminu złożenia pracy dyplomowej?",
         {"kierunek": "Budownictwo", "wydzial": "WBIŚiA", "cykl": "2023/2024"}),
        ("WMT", "Skąd pobrać podanie o urlop zdrowotny?",
         {"kierunek": "Zarządzanie i inżynieria produkcji", "wydzial": "WMT", "cykl": "2025/2026"}),
        ("WBMiL", "Gdzie znajdę wniosek o zmianę tematu pracy dyplomowej?",
         {"kierunek": "Lotnictwo i kosmonautyka", "wydzial": "WBMiL", "cykl": "2023/2024"}),
    ]
    for number, (faculty, question, profile) in enumerate(forms, start=1):
        add(f"P7-{number:02d}", faculty, f"formularz: {question}", question, {"forms": True}, profile)
    general = [
        ("PRz", "Jak dostać zwolnienie z WF?", PROFILE_EF),
        ("PRz", "Ile wynosi kara za przetrzymanie książki z biblioteki?", PROFILE_FDP),
        ("PRz", "Gdzie załatwić obiegówkę po obronie?", PROFILE_EF),
        ("PRz", "Czy CJO prowadzi lektorat z angielskiego dla studentów II stopnia?", PROFILE_FDP),
        ("PRz", "Ile semestrów trwa kształcenie w Szkole Doktorskiej?", None),
    ]
    for number, (faculty, question, profile) in enumerate(general, start=1):
        add(f"P8-{number:02d}", faculty, f"sprawy studenckie: {question}", question, {"kind_not": "blad"}, profile)
    fees = [
        ("WEiI", "Ile zapłacę za powtarzanie baz danych?", PROFILE_EF),
        ("WMiFS", "Ile kosztuje powtarzanie statystyki wielowymiarowej?", PROFILE_FDP),
        ("WZ", "Ile zapłacę za powtarzanie logistyki produkcji?",
         {"kierunek": "Logistyka", "wydzial": "WZ", "cykl": "2024/2025"}),
        ("WCh", "Ile wynosi opłata za powtarzanie chemii fizycznej?",
         {"kierunek": "Technologia chemiczna", "wydzial": "WCh", "cykl": "2025/2026"}),
        ("WBIŚiA", "Ile zapłacę, jeśli będę powtarzać wytrzymałość materiałów?",
         {"kierunek": "Budownictwo", "wydzial": "WBIŚiA", "cykl": "2025/2026"}),
        ("WMT", "Ile kosztuje powtórka podstaw zarządzania?",
         {"kierunek": "Zarządzanie i inżynieria produkcji", "wydzial": "WMT", "cykl": "2025/2026"}),
        ("WBMiL", "Ile zapłacę za powtarzanie fizyki 1?",
         {"kierunek": "Lotnictwo i kosmonautyka", "wydzial": "WBMiL", "cykl": "2025/2026"}),
        ("WEiI", "Ile zapłacę za powtarzanie 30 godzin wykładu?", PROFILE_EF),
    ]
    for number, (faculty, question, profile) in enumerate(fees, start=1):
        add(f"P9-{number:02d}", faculty, f"opłata za powtarzanie: {question}", question, {"fee": True}, profile)
    return found


# --- przebieg i kontrole

@dataclass
class TurnResult:
    question: str
    asked: str
    kind: str
    text: str
    seconds: float
    choices: list[str]
    cards: list[str]
    problems: list[str]
    clicked: str | None = None
    laps: dict[str, float] = field(default_factory=dict)  # czas etapów (analiza, wyszukiwanie, odpowiedź…)
    notes: list[str] = field(default_factory=list)  # uwagi kontroli odpowiedzi (diagnostyka: poprawki, dopiski)
    via: str = ""  # źródło zrozumienia tury: akcja (przycisk) | pamiec (szkielety) | model | brak
    cards_s: float | None = None  # czas do wysłania kart do aplikacji (zdarzenie „karty”)
    legal: bool = False  # tura z drogą prawną (tekst modelu z przepisów)


def buttons(response: Any) -> list[Any]:
    """Przyciski odpowiedzi jak w aplikacji: wybory, podpowiedzi i przełączniki nad tabelą (każdy z akcją)."""
    if response is None:
        return []
    found = list(response.choices) + list(response.suggestions)
    for group in getattr(response, "switches", None) or []:
        found += [SimpleNamespace(label=option["etykieta"], question=option["etykieta"], action=option["akcja"])
                  for option in group["opcje"]]
    if getattr(response, "context", None):
        back = response.context["powrot"]
        found.append(SimpleNamespace(label=back["etykieta"], question=back["etykieta"], action=back["akcja"]))
    return found


def run(scenario: Scenario, helper: Any, store: Any, real: bool = False) -> list[TurnResult]:
    """Rozmowa scenariusza przez potok asystenta jak w aplikacji: stan rozmowy z poprzedniej odpowiedzi, kliknięcie
    przycisku to jego akcja (łatka stanu), historia — tekst ostatnich wymian dla modelu."""
    profile = make_profile(scenario.profile)
    history: list[Turn] = []
    previous = None
    state = None
    results: list[TurnResult] = []
    for step in scenario.steps:
        clicked = None
        action = None
        if step.click is not None:
            choices = buttons(previous)
            # Fragment podpisu od początku wyrazu („I stopień” nie trafia w „II stopień”).
            choice = next((choice for choice in choices
                           if re.search(rf"(?<!\w){re.escape(step.click)}", choice.label, re.IGNORECASE)), None)
            if choice is None:
                results.append(TurnResult(f"[przycisk „{step.click}”]", "", "brak", "", 0.0,
                                          [item.label for item in choices], [],
                                          [f"brak przycisku „{step.click}” (są: {[c.label for c in choices]})"]))
                return results
            question, clicked, action = choice.label, choice.label, choice.action
        else:
            question = step.text or ""
        start = time.perf_counter()
        marks: dict[str, float] = {}

        def progress(event: str, data: Any, marks: dict[str, float] = marks, start: float = start) -> None:
            marks.setdefault(event, time.perf_counter() - start)

        try:
            response = helper.ask(question, scenario.day, history=list(history) or None, profile=profile,
                                  state=state, action=action, progress=progress)
        except Exception as error:  # noqa: BLE001 — błąd tury to wynik negatywny, nie przerwanie audytu
            results.append(TurnResult(question, "", "wyjątek", f"{error.__class__.__name__}: {error}",
                                      time.perf_counter() - start, [], [], [f"wyjątek: {error}"], clicked))
            return results
        seconds = time.perf_counter() - start
        problems = verify(step.expect, response, scenario, store, real, seconds)
        results.append(TurnResult(question, response.asked or question, response.kind, response.text, round(seconds, 1),
                                  [choice.label for choice in response.choices], cards(response), problems, clicked,
                                  {name: round(value, 1) for name, value in (response.seconds or {}).items()},
                                  list(response.problems)[:8], getattr(response, "via", ""),
                                  round(marks["karty"], 2) if "karty" in marks else None,
                                  any(step.stage == "szkic" for step in response.steps)))
        history.append(Turn(response.asked or question, response.kind, response.text, scenario.day))
        previous, state = response, response.state
    return results


def cards(response: Any) -> list[str]:
    found = []
    if response.program is not None:
        row = response.program.program
        found.append(f"Program studiów: {row.name}, {row.level}, {row.form}, {row.cycle}"
                     + (f", semestr {response.program.semester}" if response.program.semester else ""))
    if response.subjects is not None:
        found += [f"Karta przedmiotu: {item.course.name} ({item.program.name})" for item in response.subjects.cards]
    if response.teachers is not None:
        found += [f"Prowadzący: {person.full} ({len(person.courses)} przedmiotów"
                  + (f", {response.teachers.term}" if response.teachers.term else "")
                  + (f", {response.teachers.where}" if response.teachers.where else "") + ")"
                  for person in response.teachers.people]
        found += [f"Prowadzący przedmiotu: {course.name} ({course.programme})" for course in response.teachers.courses]
    if response.forms is not None:
        found.append(f"Formularze: {len(response.forms.forms)}")
    if response.topics is not None:
        found.append(f"Zagadnienia: {response.topics.code} ({len(response.topics.topics)})")
    if response.fee is not None:
        found.append("Wyliczenie opłaty")
    return found


def _data_cards(response: Any) -> bool:
    return any(getattr(response, name, None) is not None for name in ("program", "subjects", "forms", "topics",
                                                                      "teachers"))


def verify(expect: dict[str, Any], response: Any, scenario: Scenario, store: Any, real: bool,
           seconds: float) -> list[str]:
    problems: list[str] = []
    card = response.program
    fail = problems.append
    if "kind" in expect and response.kind != expect["kind"]:
        fail(f"rodzaj {response.kind}, oczekiwany {expect['kind']} ({response.text[:140]})")
    if "kind_not" in expect and response.kind == expect["kind_not"]:
        fail(f"rodzaj {response.kind}")
    if response.kind in ("blad",):
        fail(f"błąd odpowiedzi: {response.problems[-1:] if response.problems else ''}")
    for name in expect.get("none", []):
        if getattr(response, name, None) is not None:
            fail(f"niepotrzebna karta „{name}”")
    labels = [choice.label for choice in response.choices]
    if "choices" in expect and len(labels) != expect["choices"]:
        fail(f"{len(labels)} przycisków, oczekiwane {expect['choices']}: {labels}")
    if "choices_min" in expect and len(labels) < expect["choices_min"]:
        fail(f"{len(labels)} przycisków, oczekiwane co najmniej {expect['choices_min']}")
    for part in expect.get("choices_has", []):
        if not any(part.lower() in label.lower() for label in labels):
            fail(f"brak przycisku „{part}” (są: {labels})")
    switch_labels = [option["etykieta"] for group in getattr(response, "switches", None) or []
                     for option in group["opcje"]]
    for part in expect.get("switch_has", []):
        if not any(part.lower() in label.lower() for label in switch_labels):
            fail(f"brak przełącznika „{part}” (są: {switch_labels})")
    if "programme" in expect:
        shown = card.program.name if card is not None else (response.subjects.cards[0].program.name
                                                            if response.subjects and response.subjects.cards else None)
        if shown != expect["programme"]:
            fail(f"kierunek na karcie {shown}, oczekiwany {expect['programme']}")
    if "not_programme" in expect and card is not None and card.program.name == expect["not_programme"] \
            and expect.get("programme") != expect["not_programme"]:
        fail(f"karta z kierunkiem z profilu ({card.program.name}) zamiast kierunku z pytania")
    if "faculty" in expect and card is not None:
        short = store.faculty_of.get(card.program.code)
        if short != expect["faculty"]:
            fail(f"wydział {short}, oczekiwany {expect['faculty']}")
    if "level" in expect and card is not None and card.program.level != expect["level"]:
        fail(f"stopień {card.program.level}, oczekiwany {expect['level']}")
    if "semester" in expect:
        if card is None:
            fail("brak karty „Program studiów”")
        elif card.semester != expect["semester"]:
            fail(f"semestr {card.semester}, oczekiwany {expect['semester']}")
    if "source" in expect and card is not None and card.semester_source != expect["source"]:
        fail(f"źródło semestru {card.semester_source}, oczekiwane {expect['source']}")
    if "complete" in expect and card is not None and card.plan is not None and card.plan.complete != expect["complete"]:
        fail(f"plan pełny: {card.plan.complete}, oczekiwany {expect['complete']}")
    if expect.get("speciality") and (card is None or not card.block):
        fail("brak wybranej specjalności na karcie")
    if expect.get("no_profile") and response.profile is not None:
        fail(f"pytanie o inną osobę z profilem osoby pytającej ({response.profile})")
    for part in expect.get("asked_has", []):
        if part.lower() not in (response.asked or "").lower():
            fail(f"pytanie rozumiane jako „{response.asked}” — bez „{part}”")
    for part in expect.get("asked_not", []):
        if part.lower() in (response.asked or "").lower():
            fail(f"pytanie rozumiane jako „{response.asked}” — z „{part}” z wcześniejszej rozmowy")
    if "teachers" in expect:
        problems += _teacher_problems(expect["teachers"], response)
    if "subject" in expect:
        names = [item.course.name for item in response.subjects.cards] if response.subjects else []
        if expect["subject"] not in names:
            fail(f"brak karty przedmiotu „{expect['subject']}” (są: {names})")
    if expect.get("subject_any") and not (response.subjects and response.subjects.cards) and not (
            response.teachers and (response.teachers.courses or response.teachers.people)):
        fail("brak karty przedmiotu")
    if expect.get("course_teachers") and not (response.subjects and any(
            item.card is not None and item.card.coordinator for item in response.subjects.cards)):
        fail("brak kart przedmiotu z prowadzącymi")  # operacja „kto_prowadzi”: karty przedmiotu z koordynatorem
    if expect.get("fee") and response.fee is None:
        fail("brak wyliczenia opłaty")
    if expect.get("forms") and response.forms is None:
        fail("brak karty „Formularze”")
    if "topics" in expect and (response.topics is None or response.topics.code != expect["topics"]):
        fail(f"zagadnienia {response.topics.code if response.topics else None}, oczekiwane {expect['topics']}")
    # Kontrole w każdej turze.
    if _data_cards(response) and response.kind == "odmowa":
        fail("odmowa mimo kart danych (aplikacja dopisałaby opis zakresu asystenta)")
    if SCOPE_TEXT in response.text:
        fail("w tekście opis zakresu asystenta")
    if card is not None and response.kind == "odpowiedz":
        hint = Hint("program", "", 0, programme=card.program.name, rivals=_rivals(response, store))
        if wrong := programme_conflicts(response.text, hint):
            fail(f"tekst przypisuje zajęcia kierunkowi {wrong}, a karta dotyczy „{card.program.name}”")
        if problem := listed_problem(response.text, card, response.asked or ""):
            fail(problem)
    if real and seconds > LIMIT_S:
        fail(f"odpowiedź po {seconds:.1f} s (limit {LIMIT_S:.0f} s)")
    return problems


def listed_problem(text: str, card: Any, asked: str = "") -> str | None:
    """Lista zajęć semestru: odpowiedź wymienia co najmniej połowę przedmiotów wspólnych z karty (a nie odsyła tylko
    do programu studiów); pytanie o egzaminy — połowę przedmiotów kończących się egzaminem."""
    from ..answering.checks import semester_missing
    from ..answering.studies import EXAM_TAIL

    # Odpowiedź natychmiastowa podaje liczbę przedmiotów i egzaminy, a listę zostawia tabeli karty (bez powtarzania).
    if not card.semester or not card.courses or "w tabeli poniżej" in text:
        return None
    exams = EXAM_TAIL in asked or "egzamin" in asked.lower()
    expected = [course.name for course in card.courses if not course.block
                and (not exams or course.assessment == "egzamin")]
    if not expected:
        return None
    missing = semester_missing(text, Hint("program", "", 0, expected=expected))
    if len(missing) * 2 >= len(expected):
        return f"odpowiedź nie wymienia {len(missing)} z {len(expected)} przedmiotów wspólnych semestru"
    return None


def _rivals(response: Any, store: Any) -> list[str]:
    from ..answering.studies import programme_rivals
    from ..programs.match import mentioned_programs

    return programme_rivals(response.program.program, store.names,
                            mentioned_programs(response.asked or response.question, store))


def _teacher_problems(wanted: dict[str, Any], response: Any) -> list[str]:
    card = response.teachers
    if card is None or not card.people:
        return [f"brak karty „Prowadzący” ({response.kind}: {response.text[:100]})"]
    problems = []
    person = card.people[0]
    first, last = person.name.split(" ", 1)
    if last != wanted["person"] or ("first" in wanted and first != wanted["first"]):
        problems.append(f"osoba {person.full}")
    if len(card.people) > 1:
        problems.append(f"{len(card.people)} osób na karcie")
    if "term" in wanted:
        term = wanted["term"]
        if term is None and card.term:
            problems.append(f"zawężenie do {card.term} bez pytania o semestr")
        elif term and (not card.term or term not in card.term):
            problems.append(f"zakres {card.term}, oczekiwany semestr {term}")
    if "where" in wanted and (not card.where or wanted["where"] not in card.where):
        problems.append(f"zawężenie {card.where}, oczekiwane na kierunku {wanted['where']}")
    if "where_not" in wanted and (not card.where or wanted["where_not"] not in card.where
                                  or not card.where.startswith("poza")):
        problems.append(f"zawężenie {card.where}, oczekiwane poza kierunkiem {wanted['where_not']}")
    if wanted.get("counts") and person.full not in card.totals:
        problems.append("brak liczby wszystkich przedmiotów osoby")
    return problems


# --- uruchomienie z Bielikiem i raport

def main(limit: int | None = None, only: str | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    from ..answering.assistant import Assistant

    from ..config import Settings

    # Bez pamięci podręcznej odpowiedzi modelu: czas każdej tury jest prawdziwym czasem odpowiedzi.
    helper = Assistant(settings=Settings(llm_cache_dir=None))
    store = helper.programs
    scenarios = build(store)
    if only:
        scenarios = [scenario for scenario in scenarios if re.match(only, scenario.id)]
    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    path = RUNS_DIR / f"audyt-{date.today().isoformat()}.jsonl"
    done = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            done[row["id"]] = row
    todo = [scenario for scenario in scenarios if scenario.id not in done][: limit or None]
    print(f"Scenariusze: {len(scenarios)}, wykonane wcześniej: {len(done)}, teraz: {len(todo)}", flush=True)
    with path.open("a", encoding="utf-8") as out:
        for number, scenario in enumerate(todo, start=1):
            turns = run(scenario, helper, store, real=True)
            row = {"id": scenario.id, "kategoria": scenario.category, "wydzial": scenario.faculty,
                   "tytul": scenario.title, "tury": [turn.__dict__ for turn in turns]}
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
            out.flush()
            done[scenario.id] = row
            bad = sum(len(turn.problems) for turn in turns)
            print(f"[{number}/{len(todo)}] {scenario.id} {'OK' if not bad else f'{bad} problemów'} "
                  f"({sum(turn.seconds for turn in turns):.0f} s)", flush=True)
    rows = [done[scenario.id] for scenario in scenarios if scenario.id in done]
    report(rows, scenarios)
    failed = [row["id"] for row in rows if any(turn["problems"] for turn in row["tury"])]
    print(f"Raport: {REPORT_PATH}; scenariusze z problemami: {len(failed)} {failed[:20]}")
    usage = getattr(helper.llm, "usage", None)
    if usage is not None:
        print(f"Model: {usage.calls} wywołań, tokeny {usage.prompt_tokens} / {usage.completion_tokens}, "
              f"koszt ok. {usage.cost_usd(0.4):.2f} USD")
    return 0 if not failed else 1


# Błędy ze zgłoszenia (przeglądarka) i wykryte w audycie — poprawione w kodzie przed przebiegiem końcowym.
FIXES = [
    "A — „współlokator z mechaniki i budowy maszyn” dostawał plan Inżynierii i analizy danych z profilu: kierunek po "
    "„z”, po słowach o innej osobie („kolega z”, „siostra na”), po „jestem z”, „plan/program …”, z literówką "
    "(„inforamtyka”, „budownitwa”) i w nazwach potocznych („na mechanice”, „na finansach”, „na robotyce”) "
    "(`programs/match.py`, `corpus/slownik.yaml`); pytanie o inną osobę wyłącza cały profil USOS "
    "(`match.other_person`); inny kierunek niż w profilu nie przejmuje z profilu stopnia, formy ani wydziału.",
    "A — kontrola sprzeczności: odpowiedź, która przypisuje zajęcia z karty innemu kierunkowi, idzie do poprawki, "
    "a po nieudanej poprawce zastępuje ją tekst z danych karty (`checks.programme_problems`, "
    "`studies.program_summary`); nazwa wydziału, specjalności i przedmiotu programu nie jest „innym kierunkiem” "
    "(`studies.programme_rivals`).",
    "B — po pytaniu o prowadzącego pytanie z własnym kierunkiem albo osobą nie jest przepisywane przez model "
    "(`assistant.self_contained`), a przepisanie, które dokleja nazwisko do pytania o plan zajęć, jest odrzucane "
    "(`assistant.borrowed_person`).",
    "C — przy kartach danych odpowiedź nigdy nie jest odmową (aplikacja nie dopisuje opisu zakresu asystenta), "
    "a tekst odmowy modelu zastępuje odpowiedź z danych karty; kontynuacje po prowadzącym („to tylko tyle?”, "
    "„a w semestrze letnim?”, „a u mnie na kierunku?”, „a na innych kierunkach?”) zostają w trybie „Prowadzący” "
    "(`people.follow_up_teacher`), z liczbą przedmiotów łącznie, w semestrze zimowym i letnim oraz informacją "
    "o kartach WBMiL pobieranych na żądanie.",
    "D — przedmioty prowadzącego różniące się numeracją rzymską/arabską i oznaczeniem wariantu („Sieci komputerowe "
    "II (T)” i „2”) są jednym wierszem (`people.course_key`); „w tym semestrze” i „w semestrze letnim” — wszystkie "
    "kierunki, tylko roczniki, które mają przedmiot w tym semestrze (także II st. od lata), a model dostaje tylko te "
    "przedmioty; przy ponad 6 przedmiotach model dostaje podsumowanie zamiast listy (odpowiedź 5–16 s zamiast 28–65 s).",
    "Dopytanie z przyciskami (`answering/clarify.py`): kierunek na dwóch wydziałach i kilka stopni przy liście zajęć, "
    "semestr innej osoby, kilka osób o nazwisku, kilka przedmiotów pasujących do słowa z pytania, dwuznaczna "
    "kontynuacja po prowadzącym; pod odpowiedzią przełączniki specjalności, formy i wariantu kierunku.",
    "Rozmowa bez modelu: „a z czego mam egzamin?” (lista semestru z formą zaliczenia), „a kto prowadzi ten trzeci "
    "przedmiot?” (przedmiot z pozycji poprzedniej odpowiedzi), „ile zapłacę, jak go nie zdam?” (ten przedmiot).",
    "Audyt, przebieg 1 (229/252): fałszywy alarm kontroli kierunku z nazwy wydziału („Wydział Budownictwa, "
    "Inżynierii Środowiska i Architektury”) w 11 scenariuszach; dopytanie o rocznik przy pytaniu o inną osobę, gdy "
    "wyszukiwanie zwracało przepis zależny od cyklu (4 scenariusze — teraz rocznik wyliczony z semestru trafia do "
    "wyszukiwania, a odpowiedź z kart danych nie czeka na rocznik); druga runda poprawki tylko dla braków na liście "
    "semestru (do 106 s przy Szkole Doktorskiej) — pełna lista jest w tabeli karty, odpowiedź dostaje odesłanie.",
    "Audyt, przebieg 2 (241/252, wszystkie problemy to czas): model dostawał przy odpowiedzi z karty danych 38–77 "
    "przepisów (do 28 tys. znaków) — teraz 6 najlepszych (`assistant.DATA_SOURCES`); numeracja „11)” była liczbą bez "
    "podstawy i wymuszała drugą odpowiedź modelu (`checks.without_list_numbers`); odpowiedzi API po 40–107 s przy "
    "jednym wywołaniu — odpowiedź z danych studiów albo z wyliczenia opłaty ma limit czasu (szkic i poprawka do "
    "22 s łącznie, `LLMClient.structured(deadline=…)`, bez ponowień po przekroczeniu), a po nim tekst z danych karty "
    "albo wyliczenie systemu zamiast czekania na model.",
    "Audyt, przebieg 3 (251/252): analiza pytania czekała na API 66,6 s (R4-09) — analiza i przepisanie pytania "
    "w rozmowie mają limit 12 s (`question.STEP_DEADLINE`; po nim dzień z aplikacji i pytanie w brzmieniu osoby "
    "pytającej); R4-09 powtórzony po poprawce. Kontrola listy semestru w audycie znalazła 3 odpowiedzi modelu, "
    "które zamiast przedmiotów odsyłały do programu studiów („dane z programu nie są przepisami”, R2-02, R5-22, "
    "R5-30): odpowiedź pomijająca co najmniej połowę przedmiotów wspólnych (przy pytaniu o egzaminy — przedmiotów "
    "z egzaminem) jest zastępowana listą z danych karty; te 3 scenariusze powtórzone po poprawce.",
    "Audyt 11.11.2026 po przebudowie rozmowy (reports/plan-prawdziwe-ai.md: model rozumie, kod wykonuje, redaktor "
    "mówi): przebieg 1 — 252/252 (`data/eval_runs/audyt-2026-11-11-przebieg1.jsonl`); po poprawkach z ewaluacji "
    "przedmiotów przebieg 2 — 251/252 (`…-przebieg2.jsonl`): w K1-18m rozumienie przekroczyło termin 6 s (6,1 s, "
    "chwilowo wolne API; zgodnie z zasadą A5 — pytanie doprecyzowujące zamiast zgadywania), scenariusz powtórzony bez "
    "zmian w kodzie — bez problemów.",
    "Audyt, atrapy: „Co ma na 4 semestrze mój brat…” nie było pytaniem o zajęcia semestru; po wyborze osoby ginęło "
    "imię w kontynuacji; dopytanie o przedmiot przy ogólnym słowie („rysunek techniczny” → „Czynnik ludzki "
    "w technice”); „powtórka” nie była pytaniem o opłatę; „u mnie na kierunku” obejmowało oba stopnie kierunku.",
]


def _pl(value: float) -> str:
    return f"{value:.1f}".replace(".", ",")


def _pct(values: list[float], share: float) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(share * len(ordered)))] if ordered else 0.0


SOURCES = {"akcja": "przycisk (akcja na stanie)", "pamiec": "pamięć szkieletów", "model": "model (rozumienie)",
           "brak": "bez zrozumienia"}


def timing_lines(turns: list[dict[str, Any]]) -> list[str]:
    """Czasy i udział tur bez modelu (reports/plan-prawdziwe-ai.md, 9.4): źródło zrozumienia, czas do kart, czas tury;
    bramki — przycisk i pamięć poniżej 0,3 s (tury z danych), karty tury z rozumieniem p50 do 2,5 s."""
    known = [turn for turn in turns if turn.get("via")]
    if not known:
        return ["Przebieg bez zapisanego źródła zrozumienia tur (starszy format) — brak pomiaru."]
    lines = [f"Tury z zapisanym źródłem zrozumienia: {len(known)}. Bez modelu na zrozumienie (przycisk albo pamięć): "
             f"**{sum(1 for turn in known if turn['via'] in ('akcja', 'pamiec'))}** "
             f"({100 * sum(1 for turn in known if turn['via'] in ('akcja', 'pamiec')) / len(known):.0f}%).", "",
             "| Źródło zrozumienia | Tury | Udział | Czas tury z danych p50 / p90 | Karty p50 / p90 | Tury z drogą "
             "prawną |", "|---|---:|---:|---:|---:|---:|"]
    for source, name in SOURCES.items():
        mine = [turn for turn in known if turn["via"] == source]
        if not mine:
            continue
        data = [turn["seconds"] for turn in mine if not turn.get("legal")]
        cards = [turn["cards_s"] for turn in mine if turn.get("cards_s") is not None]
        lines.append(f"| {name} | {len(mine)} | {100 * len(mine) / len(known):.0f}% | "
                     f"{_pl(_pct(data, 0.5))} / {_pl(_pct(data, 0.9))} s | "
                     f"{_pl(_pct(cards, 0.5)) if cards else '—'} / {_pl(_pct(cards, 0.9)) if cards else '—'} s | "
                     f"{sum(1 for turn in mine if turn.get('legal'))} |")
    fast = [turn["seconds"] for turn in known if turn["via"] in ("akcja", "pamiec") and not turn.get("legal")]
    model_cards = [turn["cards_s"] for turn in known if turn["via"] == "model" and turn.get("cards_s") is not None]
    lines += ["", f"- Bramka „przycisk i pamięć poniżej 0,3 s” (tury z danych, bez drogi prawnej): "
                  f"{sum(1 for value in fast if value < 0.3)}/{len(fast)} poniżej 0,3 s, p50 {_pct(fast, 0.5):.2f} s, "
                  f"p90 {_pct(fast, 0.9):.2f} s.",
              f"- Bramka „tura z rozumieniem: karty p50 do 2,5 s”: p50 {_pct(model_cards, 0.5):.2f} s "
              f"({len(model_cards)} tur z kartami) — {'spełniona' if _pct(model_cards, 0.5) <= 2.5 else 'NIESPEŁNIONA'}."]
    return lines


def report_only() -> int:
    """Raport z ostatniego zapisanego przebiegu (bez modelu)."""
    sys.stdout.reconfigure(encoding="utf-8")
    from ..studia.store import Studia

    runs = sorted(RUNS_DIR.glob("audyt-*.jsonl"))
    if not runs:
        print("Brak zapisanego przebiegu audytu.")
        return 1
    scenarios = build(Studia())
    rows_by_id = {row["id"]: row for row in map(json.loads, runs[-1].read_text(encoding="utf-8").splitlines())}
    report([rows_by_id[scenario.id] for scenario in scenarios if scenario.id in rows_by_id], scenarios)
    print(f"Raport: {REPORT_PATH} (przebieg {runs[-1].name}, scenariusze: {len(rows_by_id)})")
    return 0


def report(rows: list[dict[str, Any]], scenarios: list[Scenario], path: Path = REPORT_PATH) -> None:
    by_id = {scenario.id: scenario for scenario in scenarios}
    passed = [row for row in rows if not any(turn["problems"] for turn in row["tury"])]
    turns = [turn for row in rows for turn in row["tury"]]
    answered = [turn for turn in turns if turn["kind"] == "odpowiedz"]
    seconds = sorted(turn["seconds"] for turn in answered)
    multi = [row for row in rows if len(row["tury"]) > 1]
    lines = [
        "# Audyt 250+ scenariuszy End-to-End z Bielikiem (magazyn studiów, rozmowy, dopytanie)", "",
        f"Data przebiegu: {date.today().isoformat()} (dzień w scenariuszach: {DAY.isoformat()}, semestr zimowy "
        "2026/27). Model: Bielik przez API, prawdziwe wyszukiwanie przepisów, magazyn `data/studia.sqlite`.", "",
        "Każda tura przechodzi przez cały potok asystenta (`Assistant.ask`) ze stanem rozmowy jak w aplikacji; "
        "kliknięcie przycisku (wybór, przełącznik, podpowiedź) wysyła jego akcję na stanie (pole `akcja`), nie tekst. "
        "Kontrole: oczekiwane karty i dane, "
        "przyciski, brak profilu przy pytaniu o inną osobę, brak odmowy przy kartach danych (fałszywa stopka "
        "„Asystent zna regulaminy…”), brak sprzeczności nazwy kierunku między tekstem a kartą, czas odpowiedzi "
        f"do {LIMIT_S:.0f} s. Ten sam zestaw bez modelu (atrapy): `pytest tests/test_audyt_250.py`.", "",
        "## Wynik", "",
        f"- Scenariusze: **{len(passed)}/{len(rows)}** bez problemów (rozmowy wieloturowe: {len(multi)}, tur: "
        f"{len(turns)}).",
        f"- Odpowiedzi modelu: {len(answered)}; czas mediana {_pl(seconds[len(seconds) // 2] if seconds else 0)} s, "
        f"maksimum {_pl(seconds[-1] if seconds else 0)} s, powyżej {LIMIT_S:.0f} s: "
        f"{sum(1 for value in seconds if value > LIMIT_S)}.",
        f"- Odpowiedzi z danych karty po przekroczeniu czasu przez model: "
        f"{sum(1 for turn in turns if any('nie zmieściła się w czasie' in note for note in turn.get('notes', [])))}.",
        f"- Dopytania: {sum(1 for turn in turns if turn['kind'] == 'dopytanie')}; odmowy: "
        f"{sum(1 for turn in turns if turn['kind'] == 'odmowa')}; błędy: "
        f"{sum(1 for turn in turns if turn['kind'] in ('blad', 'wyjątek', 'brak'))}.",
        f"- Fałszywa stopka przy kartach danych: {sum(1 for turn in turns if any('odmowa mimo kart' in p for p in turn['problems']))}; "
        f"sprzeczność nazwy kierunku: {sum(1 for turn in turns if any('przypisuje zajęcia' in p for p in turn['problems']))}.",
        "", "## Kategorie", "", "| Kategoria | Scenariusze | Bez problemów | Tury |", "|---|---:|---:|---:|"]
    for category, name in CATEGORIES.items():
        mine = [row for row in rows if row["kategoria"] == category]
        lines.append(f"| {category}. {name} | {len(mine)} | {sum(1 for row in mine if row in passed)} | "
                     f"{sum(len(row['tury']) for row in mine)} |")
    lines += ["", "## Czasy i udział tur bez modelu", ""] + timing_lines(turns)
    lines += ["", "## Wydziały", "", "| Wydział | Scenariusze | Bez problemów |", "|---|---:|---:|"]
    faculties = defaultdict(list)
    for row in rows:
        faculties[row["wydzial"]].append(row)
    for faculty, mine in sorted(faculties.items()):
        lines.append(f"| {faculty} | {len(mine)} | {sum(1 for row in mine if row in passed)} |")
    lines += ["", "## Wykryte błędy i poprawki", ""] + [f"- {fix}" for fix in FIXES]
    for number in (1, 2, 3):
        earlier_path = RUNS_DIR / f"audyt-{DAY.isoformat()}-przebieg{number}.jsonl"
        if earlier_path.exists():
            earlier = [json.loads(line) for line in earlier_path.read_text(encoding="utf-8").splitlines()]
            good = sum(1 for row in earlier if not any(turn["problems"] for turn in row["tury"]))
            lines.append(f"- Przebieg {number} (przed poprawkami z tego przebiegu): {good}/{len(earlier)} scenariuszy "
                         f"bez problemów (`{earlier_path.as_posix()}`).")
    failing = [row for row in rows if row not in passed]
    lines += ["", "## Problemy w przebiegu końcowym", ""]
    if not failing:
        lines.append("Brak — wszystkie scenariusze przeszły kontrole.")
    for row in failing:
        for number, turn in enumerate(row["tury"], start=1):
            for problem in turn["problems"]:
                laps = (" — etapy: " + ", ".join(f"{name} {value:.1f} s" for name, value in turn["laps"].items())
                        if problem.startswith("odpowiedź po") and turn.get("laps") else "")
                lines.append(f"- {row['id']} tura {number} („{turn['question'][:80]}”): {problem}{laps}")
    lines += ["", "## Rozmowy wieloturowe (prawdziwe odpowiedzi modelu)", ""]
    for row in multi:
        scenario = by_id.get(row["id"])
        ok = "✓" if row in passed else "✗"
        lines += [f"### {row['id']} {ok} — {row['tytul']}", ""]
        if scenario is not None and scenario.profile:
            spec = scenario.profile
            lines.append(f"Profil USOS: {spec['kierunek']}, {spec.get('stopien', 'I')} st., {spec['wydzial']}, "
                         f"rocznik {spec.get('cykl')}.")
            lines.append("")
        for number, turn in enumerate(row["tury"], start=1):
            who = f"[przycisk: {turn['clicked']}]" if turn.get("clicked") else turn["question"]
            lines.append(f"{number}. **Osoba pytająca:** {who}")
            if turn["asked"] and turn["asked"] != turn["question"]:
                lines.append(f"   - Pytanie rozumiane jako: „{turn['asked']}”")
            text = " ".join(turn["text"].split())
            lines.append(f"   - **Asystent** ({turn['kind']}, {_pl(turn['seconds'])} s): {text[:900]}"
                         + ("…" if len(text) > 900 else ""))
            if turn["seconds"] > 15 and turn.get("laps"):
                lines.append("   - Etapy: " + ", ".join(f"{name} {value:.1f} s".replace(".", ",")
                                                         for name, value in turn["laps"].items()))
            if turn["choices"]:
                lines.append("   - Przyciski: " + "; ".join(f"„{label}”" for label in turn["choices"]))
            if turn["cards"]:
                lines.append("   - Karty: " + "; ".join(turn["cards"]))
            for problem in turn["problems"]:
                lines.append(f"   - ✗ {problem}")
        lines.append("")
    lines += ["## Pytania jednoturowe", "", "| Id | Pytanie | Rodzaj | Czas | Karty | Wynik |",
              "|---|---|---|---:|---|---|"]
    for row in rows:
        if len(row["tury"]) != 1:
            continue
        turn = row["tury"][0]
        lines.append(f"| {row['id']} | {turn['question'][:90]} | {turn['kind']} | {_pl(turn['seconds'])} | "
                     f"{'; '.join(turn['cards'])[:120]} | {'✓' if not turn['problems'] else '✗ ' + '; '.join(turn['problems'])[:160]} |")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
