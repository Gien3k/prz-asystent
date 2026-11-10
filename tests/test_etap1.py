"""Etap 1 rozwoju: odpowiedzi natychmiastowe z danych (bez modelu), „Zobacz też” w podstawie prawnej, struktura
tekstu, literatura z linkami do biblioteki, konsultacje i punkty API kart (`/api/przedmiot`, `/api/prowadzacy`).

Testy z danymi działają na prawdziwym magazynie studiów i katalogu przepisów (jak audyt scenariuszy); bez nich są
pominięte. Funkcje bez danych (reguła cytatów, struktura tekstu, literatura) sprawdzamy zawsze."""

from __future__ import annotations

import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
for path in (ROOT / "src", ROOT / "tests"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from test_scenariuszy_studia import DATA, KORPUS, assistant  # noqa: E402

from prz_asystent.answering.assistant import related_indexes  # noqa: E402
from prz_asystent.dialog.lexicon import plain, read  # noqa: E402
from prz_asystent.answering.prompt import Draft  # noqa: E402
from prz_asystent.api.views import literature, structured  # noqa: E402
from prz_asystent.evaluation.audyt import DAY, PROFILE_EF, PROFILE_FDP, make_profile  # noqa: E402

needs_data = pytest.mark.skipif(not DATA, reason="brak data/studia.sqlite albo data/korpus.sqlite")


def candidate(question: str) -> bool:
    return read(question).candidate


def test_pytania_proste_i_zlozone() -> None:
    assert plain("Jakie mam zajęcia w tym semestrze?") and candidate("Jakie mam zajęcia w tym semestrze?")
    assert candidate("Jakie przedmioty prowadzi dr Kowalik?") and candidate("Kiedy ma konsultacje dr Kowalik?")
    assert candidate("Ile zapłacę za powtarzanie baz danych?")
    # Daty, zmiany przepisów, interpretacja — analizuje i pisze model.
    assert not plain("Jakie zajęcia miałem w 2024 roku?")
    assert not candidate("Czy mogę wziąć urlop dziekański na pierwszym semestrze?")
    assert not candidate("Jak zaliczyć bazy danych?")
    assert not candidate("Jak zmieniły się opłaty za powtarzanie zajęć?")


def test_reguła_zobacz_tez() -> None:
    assert related_indexes([0]) == set() and related_indexes([3, 25]) == {1}
    assert related_indexes([25, 30]) == {1}  # najlepszy cytat zawsze zostaje
    assert related_indexes([0, 2, 18]) == {2}  # trzy cytaty: ostatni ponad 15 pozycji za najlepszym
    assert related_indexes([0, 18]) == set() and related_indexes([0, 2, 14]) == set()


def test_wyliczenie_w_jednym_zdaniu_rozbite_na_liste() -> None:
    text = "Na 2. semestrze są: 1) Analiza danych (30 godz.), 2) Drzewa decyzyjne, 3) Statystyka. Pełna lista w tabeli."
    assert structured(text) == ("Na 2. semestrze są:\n1. Analiza danych (30 godz.)\n2. Drzewa decyzyjne\n3. Statystyka."
                                "\n\nPełna lista w tabeli.")
    plain_text = "Opłata wynosi 1380 zł. Zgodnie z § 16 ust. 1) decyduje dziekan."
    assert structured(plain_text) == plain_text  # bez ciągu 1, 2, 3 — bez zmian
    listed = "Egzaminy:\n- A\n- B"
    assert structured(listed) == listed


def test_literatura_z_linkiem_do_katalogu() -> None:
    found = literature("Wykaz literatury, wymaganej do zaliczenia zajęć\nLiteratura wykorzystywana podczas zajęć "
                       "wykładowych\n1 | Bogusław Januszewski | Geometryczne podstawy grafiki inżynierskiej cz. I | "
                       "Oficyna Wydawnicza PRz. | 2010")
    assert found[0] == {"naglowek": "Literatura wykorzystywana podczas zajęć wykładowych"}
    book = found[1]
    assert book["autor"] == "Bogusław Januszewski" and book["rok"] == "2010"
    assert book["url"].startswith("https://katalog.prz.edu.pl/F/?func=find-b") and "Januszewski" in book["url"]


class NoDraft:
    """Model, którego nie wolno wołać: odpowiedź natychmiastowa nie analizuje pytania i nie pisze tekstu modelem."""

    def structured(self, messages, schema, **kwargs):
        raise AssertionError(f"wywołanie modelu ({schema.__name__}) przy odpowiedzi natychmiastowej")


def instant_helper():
    helper = assistant()
    helper.llm = NoDraft()
    return helper


@needs_data
def test_lista_semestru_natychmiast_bez_modelu() -> None:
    helper = instant_helper()
    start = time.perf_counter()
    response = helper.ask("Jakie mam zajęcia w tym semestrze?", DAY, profile=make_profile(PROFILE_FDP))
    assert time.perf_counter() - start < 1.0
    assert response.kind == "odpowiedz" and response.instant and response.program.semester == 2
    assert response.text.startswith("Inżynieria i analiza danych (II st., stacjonarne, cykl 2025/2026), 2. semestr: "
                                    "w planie jest 11 przedmiotów — 430 godz. zajęć i 30 ECTS.")
    assert "Egzaminy (3):\n- Język Python w analizie danych" in response.text
    assert " godz.)" not in response.text  # bez przepisywania tabeli godzin i ECTS przedmiotów
    # Podpowiedzi to akcje na stanie rozmowy (egzaminy, sąsiedni semestr) — bez modelu.
    assert [choice.label for choice in response.suggestions] == ["Tylko egzaminy na 2. semestrze", "3. semestr"]
    assert [choice.action for choice in response.suggestions] == [{"typ": "intencja", "intencja": "egzaminy"},
                                                                {"typ": "sloty", "ustaw": {"semestr": 3}}]
    # Kolejna tura: bez powtarzania metryczki kierunku.
    from prz_asystent.answering.question import Turn

    follow = helper.ask("a z czego mam egzamin?", DAY, profile=make_profile(PROFILE_FDP),
                        history=[Turn(response.asked, response.kind, response.text, DAY)])
    assert follow.instant and follow.text.startswith("2. semestr — egzaminem kończą się:\n- Język Python")


@needs_data
def test_prowadzacy_konsultacje_i_oplata_natychmiast() -> None:
    helper = instant_helper()
    teacher = helper.ask("Jakie przedmioty prowadzi dr Kowalik w tym semestrze?", DAY)
    # Liczba z kart rocznika (pobieranych z właściwym `C=` hurtowo i w locie), więc zależna od stanu magazynu.
    count = teacher.teachers.people[0].count
    assert teacher.instant and count >= 3 and f"prowadzi w semestrze zimowym 2026/27 {count} przedmiot" in teacher.text
    assert "- Wprowadzenie do sztucznej inteligencji — Inżynieria i analiza danych" in teacher.text
    hours = helper.ask("Kiedy ma konsultacje dr Paszkiewicz?", DAY)
    assert hours.instant and hours.text.startswith("Konsultacje — dr inż. Andrzej Paszkiewicz")
    assert "paszkiewicz.v.prz.edu.pl" in hours.text and hours.teachers.consultations
    fee = helper.ask("Ile zapłacę za powtarzanie baz danych?", DAY, profile=make_profile(PROFILE_EF))
    assert fee.instant and "× 23 zł = 1380 zł" in fee.text and len(fee.citations) == 3  # § 16, zał. 4, § 18a
    forms = helper.ask("Skąd pobrać wniosek o urlop dziekański?", DAY, profile=make_profile(PROFILE_EF))
    assert forms.instant and forms.forms is not None and "- Wniosek o urlop dziekański" in forms.text


@needs_data
def test_pytanie_o_interpretacje_idzie_do_modelu() -> None:
    helper = assistant()
    response = helper.ask("Jak zaliczyć bazy danych?", DAY, profile=make_profile(PROFILE_EF))
    assert not response.instant and response.subjects is not None
    assert [choice.label for choice in response.suggestions] == ["Literatura do przedmiotu", "Kto prowadzi?",
                                                                "Opłata za powtarzanie"]


@needs_data
def test_karty_wyslane_przed_tekstem_modelu() -> None:
    helper = assistant()
    events: list[str] = []
    original = helper.llm.structured

    def structured_llm(messages, schema, **kwargs):
        if schema is Draft:
            events.append("model")
        return original(messages, schema, **kwargs)

    helper.llm.structured = structured_llm
    helper.ask("Jak zaliczyć bazy danych?", DAY, profile=make_profile(PROFILE_EF),
               progress=lambda event, data: events.append(event) if event == "karty" else None)
    assert events[:2] == ["karty", "model"]


@needs_data
def test_api_karta_przedmiotu_i_profil_prowadzacego() -> None:
    from fastapi.testclient import TestClient

    from prz_asystent.api.app import create_app
    from prz_asystent.config import Settings

    helper = assistant()
    course = next(course for row in helper.programs.find("Informatyka", "pierwszego stopnia", "stacjonarne", "2024/2025")
                  for course in row.courses if course.name == "Bazy danych")
    app = create_app(helper, KORPUS, SimpleNamespace(write=lambda response: None), Settings(_env_file=None))
    with TestClient(app) as client:
        subject = client.get("/api/przedmiot", params={"mk": course.mk, "cykl": "2024/2025"}).json()
        assert subject["nazwa"] == "Bazy danych" and subject["kierunek"] == "Informatyka" and subject["sekcje"]
        assert any(item.get("url", "").startswith("https://katalog.prz.edu.pl") for item in subject["literatura"])
        assert client.get("/api/przedmiot", params={"mk": course.mk}).json()["nazwa"] == "Bazy danych"  # najnowszy cykl
        assert client.get("/api/przedmiot", params={"mk": "999999999", "cykl": "2024/2025"}).status_code == 404
        assert client.get("/api/przedmiot", params={"mk": "x"}).status_code == 422
        person = client.get("/api/prowadzacy", params={"osoba": "dr inż. Andrzej Paszkiewicz", "dzien": "2026-11-09"}).json()
        assert person["pelna"] == "dr inż. Andrzej Paszkiewicz" and person["semestr"] == "semestr zimowy 2026/27"
        # Co najmniej 16: karty roczników pobierane z właściwym `C=` (hurtowo i w locie) dokładają przedmioty z kart
        # rocznika, w których osoba jest prowadzącym.
        assert len(person["teraz"]) == 11 and len(person["wszystkie"]) >= 16 and person["konsultacje"]
        assert all(item["mk"] and item["cykl"] for item in person["teraz"])
        assert client.get("/api/prowadzacy", params={"osoba": "dr Zażółćgęślak"}).status_code == 404
        answer = client.post("/api/pytanie", json={"pytanie": "Jakie mam zajęcia na 2 semestrze informatyki I stopnia, "
                                                              "rocznik 2024/2025?", "dzien": "2026-11-09"}).json()
        assert answer["natychmiastowa"] and answer["sugestie"] and answer["zobacz_tez"] == []
        assert all(course["mk"] for course in answer["program"]["przedmioty"])
