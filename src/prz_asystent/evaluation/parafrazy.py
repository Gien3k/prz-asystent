"""Audyt parafraz: te same intencje w wielu sformułowaniach (potocznych, w czasie przeszłym, z literówkami) przez
cały potok z Bielikiem — czy pytanie o dane dostaje właściwą kartę, a pytanie o przepisy nie jest przechwytywane.

Uruchom: `.venv\\Scripts\\python.exe -I -m prz_asystent.evaluation parafrazy` (raport reports/audyt-parafraz.md,
przebieg data/eval_runs/parafrazy-RRRR-MM-DD.jsonl). Zestaw rośnie o każde zgłoszone sformułowanie, które zawiodło.
"""

from __future__ import annotations

import json
import sys
import time
from datetime import date
from pathlib import Path
from typing import Any

from .audyt import DAY, PROFILE_EF, PROFILE_FDP, cards, make_profile

REPORT = Path("reports/audyt-parafraz.md")
RUNS = Path("data/eval_runs")
LIMIT_S = 25.0
ZL = {"kierunek": "Logistyka", "wydzial": "WZ", "cykl": "2024/2025"}
LIK = {"kierunek": "Lotnictwo i kosmonautyka", "wydzial": "WBMiL", "cykl": "2024/2025"}

# (oczekiwana karta, profil, pytanie). Karty: program, przedmiot, prowadzacy, formularze, zagadnienia, oplata,
# kalkulator, tresci, porownanie, dopytanie (przyciski wyboru), przepisy (bez kart danych — odpowiedź z przepisów).
CASES: list[tuple[str, dict[str, Any] | None, str]] = [
    # zgłoszenia z 10.11.2026
    ("program", PROFILE_FDP, "Jakie miałem zajęcia na 1 semestrze studiów magisterskich i z czego były egzaminy?"),
    ("program", PROFILE_FDP, "Jakie miałem zajęcia na 1 semestrze studiów magisterskich"),
    ("formularze", PROFILE_FDP, "Potrzebuję wniosek o podanie na IOS"),
    ("dopytanie", PROFILE_FDP, "A jakie zajęcia ma mój współlokator który studiuje mechanikę i budowę maszyn na 2 "
                               "semestrze studia magisterskie"),
    # plan semestru
    ("program", PROFILE_FDP, "co ja właściwie mam teraz na studiach?"),
    ("program", PROFILE_FDP, "pokaż mi mój plan na ten semestr"),
    ("program", PROFILE_EF, "wypisz przedmioty z czwartego semestru"),
    ("program", PROFILE_EF, "Co mnie czeka na szóstym semestrze?"),
    ("program", PROFILE_FDP, "z czego będę miał egzaminy w tej sesji?"),
    ("program", PROFILE_EF, "ile mam egzaminów w tym semestrze i z czego"),
    ("program", ZL, "przedmioty na 3 semie"),
    ("program", LIK, "jakie przedmioty realizowałem na pierwszym roku w semestrze zimowym"),
    ("program", None, "Co jest na 1 semestrze informatyki inżynierskiej stacjonarnie?"),
    ("dopytanie", PROFILE_EF, "moja dziewczyna jest na budownictwie, co ona ma na 3 semestrze?"),
    # przedmiot
    ("przedmiot", PROFILE_EF, "co trzeba zrobić żeby zdać bazy danych"),
    ("przedmiot", PROFILE_EF, "z jakich książek uczyć się do algorytmów i struktur danych"),
    ("przedmiot", PROFILE_FDP, "ile ects jest za statystykę wielowymiarową"),
    ("przedmiot", PROFILE_EF, "kto wykłada systemy operacyjne"),
    ("przedmiot", ZL, "czy z ekonomii jest egzamin czy zaliczenie"),
    # prowadzący i konsultacje
    ("prowadzacy", PROFILE_FDP, "czego uczy Paszkiewicz"),
    ("prowadzacy", None, "u kogo ma zajęcia dr Kowalik, tzn. co on prowadzi"),
    ("prowadzacy", PROFILE_FDP, "kiedy mogę złapać dr Paszkiewicza na konsultacjach"),
    ("prowadzacy", None, "jak się skontaktować z prof. Korkoszem, kiedy ma dyżur"),
    # formularze
    ("formularze", PROFILE_EF, "daj mi druk na dziekankę"),
    ("formularze", ZL, "chcę złożyć podanie o warunek, gdzie to jest"),
    ("formularze", PROFILE_FDP, "szukam wzoru podania o wznowienie studiów"),
    ("formularze", PROFILE_EF, "jaki papier muszę złożyć żeby zrezygnować ze studiów"),
    ("formularze", LIK, "masz link do wniosku o powtarzanie przedmiotu?"),
    # opłaty i kalkulator
    ("oplata", PROFILE_EF, "ile mnie wyniesie poprawianie baz danych za rok"),
    ("oplata", PROFILE_FDP, "koszt powtórki statystyki wielowymiarowej"),
    ("kalkulator", PROFILE_FDP, "oblałem drzewa decyzyjne i analizy statystyczne, co teraz"),
    ("kalkulator", PROFILE_EF, "czy przejdę dalej jak uwalę dwa przedmioty po 5 ects"),
    ("kalkulator", PROFILE_FDP, "nie zaliczę pythona, co mi grozi i ile zapłacę"),
    # zagadnienia
    ("zagadnienia", PROFILE_FDP, "z czego pytają na obronie magisterki"),
    ("zagadnienia", PROFILE_EF, "pytania na egzamin inżynierski"),
    ("zagadnienia", ZL, "co trzeba umieć na obronę licencjatu z logistyki"),
    # treści kształcenia
    ("tresci", PROFILE_EF, "czy na moich studiach uczą dockera"),
    ("tresci", PROFILE_FDP, "na którym przedmiocie będzie uczenie maszynowe"),
    ("tresci", None, "gdzie na politechnice można się nauczyć programowania robotów"),
    # specjalności
    ("porownanie", PROFILE_EF, "nie wiem którą specjalność wziąć, czym one się różnią"),
    ("porownanie", PROFILE_FDP, "co mogę sobie wybrać z obieralnych w tym semestrze"),
    # kontrola: pytania o przepisy nie mogą dostać karty danych zamiast odpowiedzi z przepisów
    ("przepisy", PROFILE_EF, "Czy mogę wziąć urlop dziekański na pierwszym roku?"),
    ("przepisy", PROFILE_FDP, "Ile wynosi stypendium rektora w tym semestrze?"),
    ("przepisy", PROFILE_EF, "Co grozi za plagiat w pracy dyplomowej?"),
    ("przepisy", ZL, "Jaką średnią trzeba mieć na dyplom z wyróżnieniem?"),
    ("przepisy", PROFILE_FDP, "Do kiedy trzeba złożyć pracę magisterską?"),
    ("przepisy", None, "Kiedy zaczyna się sesja zimowa?"),
    ("przepisy", PROFILE_EF, "Ile razy mogę podchodzić do egzaminu?"),
    ("przepisy", LIK, "Czy mogę mieszkać w akademiku na urlopie dziekańskim?"),
    ("przepisy", PROFILE_EF, "Jakie warunki trzeba spełnić żeby dostać IOS?"),
    ("przepisy", PROFILE_FDP, "Kto może dostać stypendium socjalne?"),
    ("przepisy", PROFILE_EF, "Co grozi za nieobecności na zajęciach?"),
    ("przepisy", PROFILE_FDP, "Kiedy są ferie zimowe w tym semestrze?"),
    ("przepisy", ZL, "Ile kosztuje akademik w tym semestrze?"),
    # druga tura: sformułowania dopisane po pierwszym przebiegu (nieużyte przy poprawkach)
    ("przedmiot", PROFILE_EF, "ile godzin ma grafika komputerowa"),
    ("przedmiot", PROFILE_EF, "pokaż sylabus baz danych"),
    ("przedmiot", PROFILE_EF, "kto jest koordynatorem grafiki komputerowej"),
    ("formularze", PROFILE_FDP, "muszę napisać podanie o przedłużenie terminu oddania pracy dyplomowej"),
    ("prowadzacy", None, "co prowadzi w lecie dr Kowalik"),
    ("prowadzacy", LIK, "jakie zajęcia ma teraz prof. Majka"),
    ("program", PROFILE_EF, "wypisz mi wszystkie egzaminy na 5 semestrze"),
    ("program", ZL, "co było na drugim semestrze"),
    ("tresci", ZL, "czy na logistyce jest coś o SAP"),
    ("oplata", LIK, "mam warunek z fizyki 1, ile zapłacę"),
    ("zagadnienia", LIK, "lista pytań na obronę inżynierską"),
    ("porownanie", {"kierunek": "Zarządzanie", "wydzial": "WZ", "cykl": "2024/2025"}, "jakie są specjalności na moim "
                                                                                       "kierunku i która jest najlżejsza"),
]
# Zbiór kontrolny: sformułowania dopisane po zakończeniu poprawek, uruchamiane bez dopasowywania kodu (`--kontrola`).
HOLDOUT: list[tuple[str, dict[str, Any] | None, str]] = [
    ("program", PROFILE_FDP, "co mam teraz, tzn. jakie przedmioty w tym semie"),
    ("program", PROFILE_EF, "rozpiska przedmiotów na 7 semestr"),
    ("program", None, "plan studiów logistyka licencjat 2 semestr"),
    ("dopytanie", PROFILE_EF, "kumpel studiuje zarządzanie i inżynierię produkcji, co mają na czwartym semestrze"),
    ("przedmiot", ZL, "jak wygląda zaliczenie z ekonomii"),
    ("przedmiot", PROFILE_EF, "literatura do sieci komputerowych 1"),
    ("przedmiot", PROFILE_FDP, "o czym jest przedmiot drzewa decyzyjne"),
    ("prowadzacy", None, "dr inż. Bartosz Trybus - jakie ma przedmioty"),
    ("prowadzacy", PROFILE_FDP, "godziny konsultacji dr Kowalika"),
    ("formularze", PROFILE_EF, "potrzebuję papier na urlop zdrowotny"),
    ("formularze", ZL, "gdzie jest podanie o IOS"),
    ("formularze", PROFILE_FDP, "wniosek o zmianę tematu pracy mgr - skąd"),
    ("oplata", PROFILE_EF, "ile za warunek z algorytmów i struktur danych"),
    ("kalkulator", PROFILE_FDP, "jak nie zdam statystyki wielowymiarowej to co"),
    ("zagadnienia", PROFILE_EF, "zagadnienia do obrony inżynierki z informatyki"),
    ("tresci", PROFILE_FDP, "na czym uczą SQL-a"),
    ("tresci", PROFILE_EF, "czy będę miał coś o cyberbezpieczeństwie"),
    ("porownanie", PROFILE_EF, "specjalności na infie - porównanie"),
    ("przepisy", PROFILE_FDP, "czy mogę powtarzać rok drugi raz"),
    ("przepisy", PROFILE_EF, "ile wynosi stypendium socjalne teraz"),
    ("przepisy", ZL, "kiedy trzeba zapłacić czesne w tym semestrze"),
    ("przepisy", LIK, "jak się odwołać od skreślenia z listy studentów"),
    ("przepisy", PROFILE_FDP, "co mam zrobić żeby dostać stypendium rektora"),
    ("przepisy", PROFILE_EF, "jakie mam prawa jako student"),
    ("przepisy", PROFILE_FDP, "ile mam czasu na oddanie pracy magisterskiej"),
]


def kinds(response: Any) -> set[str]:
    found = set()
    if response.program is not None and (response.program.semester or response.program.courses):
        found.add("program")
    if response.subjects is not None and response.subjects.cards:
        found.add("przedmiot")
    if response.program is not None and response.program.courses and not response.program.semester:
        found.add("przedmiot")  # „ile ECTS ma X” — karta programu z wierszem tego przedmiotu
    if response.teachers is not None and (response.teachers.people or response.teachers.courses):
        found |= {"prowadzacy", "przedmiot"}  # „kto wykłada X” bez kierunku — karta prowadzących przedmiotu
    if response.forms is not None:
        found.add("formularze")
    if response.topics is not None:
        found.add("zagadnienia")
    if response.fee is not None and response.fee.expected:
        found.add("oplata")
    if response.tool:
        found.add(response.tool["rodzaj"])
        if response.tool["rodzaj"] == "kalkulator":
            found.add("oplata")
    if response.kind == "dopytanie" and response.choices:
        found.add("dopytanie")
    return found


def verdict(expected: str, response: Any, seconds: float) -> list[str]:
    got = kinds(response)
    problems = []
    if expected == "przepisy":
        if response.instant or got - {"formularze"}:
            problems.append(f"pytanie o przepisy przechwycone przez dane: {sorted(got)}")
    elif expected not in got and not (expected == "program" and "dopytanie" in got and response.program is not None):
        problems.append(f"brak karty „{expected}” (są: {sorted(got) or 'żadne'}; {response.kind})")
    if response.kind == "blad":
        problems.append("błąd odpowiedzi")
    if seconds > LIMIT_S:
        problems.append(f"{seconds:.1f} s")
    return problems


def main(holdout: bool = False) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    cases = HOLDOUT if holdout else CASES
    name = "parafrazy-kontrola" if holdout else "parafrazy"
    report = REPORT.with_name("audyt-parafraz-kontrola.md") if holdout else REPORT
    from ..answering.assistant import Assistant
    from ..config import Settings

    helper = Assistant(settings=Settings(llm_cache_dir=None))
    rows = []
    for number, (expected, profile, question) in enumerate(cases, start=1):
        start = time.perf_counter()
        try:
            response = helper.ask(question, DAY, profile=make_profile(profile))
            seconds = time.perf_counter() - start
            problems = verdict(expected, response, seconds)
            row = {"nr": number, "oczekiwana": expected, "pytanie": question, "rodzaj": response.kind,
                   "natychmiastowa": response.instant, "rozumiane": response.asked, "karty": cards(response),
                   "narzedzie": (response.tool or {}).get("rodzaj"), "sekundy": round(seconds, 1),
                   "tekst": " ".join(response.text.split())[:300], "problemy": problems}
        except Exception as error:  # noqa: BLE001 — błąd pytania to wynik negatywny
            row = {"nr": number, "oczekiwana": expected, "pytanie": question, "rodzaj": "wyjątek", "natychmiastowa": False,
                   "rozumiane": "", "karty": [], "narzedzie": None, "sekundy": round(time.perf_counter() - start, 1),
                   "tekst": str(error)[:200], "problemy": [f"wyjątek: {error}"]}
        rows.append(row)
        print(f"[{number}/{len(cases)}] {'OK ' if not row['problemy'] else 'ZLE'} {row['sekundy']:>5} s | {question[:60]} "
              f"| {'; '.join(row['problemy'])}", flush=True)
    RUNS.mkdir(parents=True, exist_ok=True)
    (RUNS / f"{name}-{date.today().isoformat()}.jsonl").write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n", encoding="utf-8")
    good = [row for row in rows if not row["problemy"]]
    lines = ["# Audyt parafraz (Bielik, cały potok)", "",
             f"Data: {date.today().isoformat()}. Pytania w brzmieniach potocznych, w czasie przeszłym i przyszłym, "
             "nienapisane pod wzorce w kodzie; kontrola: pytania o przepisy nie mogą dostać karty danych.", "",
             f"**Wynik: {len(good)}/{len(rows)}.** Odpowiedzi natychmiastowe: {sum(row['natychmiastowa'] for row in rows)}; "
             f"mediana czasu {sorted(row['sekundy'] for row in rows)[len(rows) // 2]} s.", "",
             "| Nr | Oczekiwana | Pytanie | Rozumiane jako | Karty | Czas | Wynik |", "|---:|---|---|---|---|---:|---|"]
    for row in rows:
        understood = row["rozumiane"] if row["rozumiane"] != row["pytanie"] else "—"
        lines.append(f"| {row['nr']} | {row['oczekiwana']} | {row['pytanie']} | {understood[:90]} | "
                     f"{'; '.join(row['karty'])[:80] or row['narzedzie'] or '—'} | {row['sekundy']} | "
                     f"{'✓' if not row['problemy'] else '✗ ' + '; '.join(row['problemy'])[:120]} |")
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wynik: {len(good)}/{len(rows)}; raport {report}")
    return 0 if len(good) == len(rows) else 1
