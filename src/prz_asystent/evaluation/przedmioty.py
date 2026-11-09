"""Ewaluacja pytań kategorii „przedmiot” (Etap H): odpowiedzi z magazynu studiów (karty przedmiotów z KRK, plany,
program Szkoły Doktorskiej), a nie z przepisów — osobny zbiór eval/przedmioty.yaml z własnymi miarami:

- zachowanie: odpowiedź (nie odmowa i nie dopytanie);
- karta: aplikacja pokazała oczekiwaną kartę przedmiotu (albo kartę programu z oczekiwanym przedmiotem);
- fragmenty kluczowe: w tekście odpowiedzi albo na pokazanej karcie (osoba widzi kartę obok odpowiedzi);
- zasady bez podstawy: ile zdań z zasadą regulaminową bez podstawy w karcie kontrola musiała usunąć.

Uruchom: .venv\\Scripts\\python.exe -I -m prz_asystent.evaluation przedmioty [--sprawdz]
"""

from __future__ import annotations

import json
import re
import time
from datetime import date
from pathlib import Path
from statistics import mean

import yaml
from pydantic import BaseModel

QUESTIONS_PATH = Path("eval/przedmioty.yaml")
RUNS_DIR = Path("data/eval_runs")
REPORT_PATH = Path("reports/ewaluacja-przedmioty.md")


class CourseQuestion(BaseModel):
    id: str
    pytanie: str
    stan_na: date = date(2026, 11, 9)
    rocznik: str | None = None  # rocznik wybrany w aplikacji (bez profilu)
    profil: dict | None = None  # profil studiów z USOS
    karta: str  # nazwa przedmiotu na karcie „Karta przedmiotu”, „program” albo „prowadzacy”
    przedmiot: str | None = None  # przy karcie „program” i „prowadzacy”: przedmiot, który ma być na liście
    kluczowe: list[str] = []
    zakres: str = ""
    zachowanie: str = "odpowiedz"
    historia: list[str] = []  # wcześniejsze pytania w rozmowie (zadawane po kolei przed tym pytaniem)
    semestr: int | None = None  # semestr, którego przedmioty ma pokazać karta „Program studiów”
    do_wyboru: list[str] = []  # warianty, które mają być na karcie jako przedmioty do wyboru (nie obowiązkowe)


def load(path: Path = QUESTIONS_PATH) -> list[CourseQuestion]:
    return [CourseQuestion.model_validate(row) for row in yaml.safe_load(path.read_text(encoding="utf-8")) or []]


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def check(questions: list[CourseQuestion]) -> list[str]:
    """Dane wzorcowe: oczekiwany przedmiot jest w planie, a fragmenty kluczowe — w jego karcie albo wierszu planu."""
    from ..studia.store import Studia

    store = Studia()
    problems = []
    names = {course.name for row in store.rows for course in row.courses}
    for question in questions:
        wanted = question.przedmiot if question.karta in ("program", "prowadzacy") else question.karta
        if wanted not in names:
            problems.append(f"{question.id}: przedmiotu „{wanted}” nie ma w planach magazynu")
            continue
        texts = []
        for row in store.rows:
            for course in row.courses:
                if course.name != wanted:
                    continue
                texts.append(f"{course.name} {course.semester} {course.hours} {course.ects:g} {course.assessment}")
                card = store.card(course.mk, row.cycle, fetch=False) if course.mk else None
                if card is not None:
                    texts += [card.coordinator or "", *card.teachers, *card.sections.values()]
        if question.karta == "program" and question.semestr is not None:
            texts += sorted(names)  # lista semestru: fragmenty kluczowe to nazwy innych przedmiotów tego semestru
        joined = _norm(" ".join(texts))
        for keyword in question.kluczowe:
            if _norm(keyword) not in joined:
                problems.append(f"{question.id}: fragmentu „{keyword}” nie ma w karcie ani w planie „{wanted}”")
    return problems


def _profile(data: dict | None):
    from ..profile import Profile, Programme

    if not data:
        return None
    return Profile("student", [Programme(data["kierunek"], data.get("wydzial"), data.get("stopien"),
                                         data.get("forma"), data.get("cykl"), data.get("semestr"), data.get("kod"),
                                         data.get("blok"), data.get("start"))])


def run(questions: list[CourseQuestion]) -> int:
    from ..answering.assistant import Assistant
    from ..answering.question import Turn
    from ..api.views import program_json, subjects_json, teachers_json

    assistant = Assistant()
    rows = []
    for question in questions:
        profile = _profile(question.profil)
        history: list[Turn] = []
        for earlier in question.historia:  # rozmowa: wcześniejsze pytania z odpowiedziami asystenta
            before = assistant.ask(earlier, question.stan_na, cohort=question.rocznik, profile=profile,
                                   history=list(history))
            history.append(Turn(earlier, before.kind, before.text, question.stan_na))
        start = time.perf_counter()
        response = assistant.ask(question.pytanie, question.stan_na, cohort=question.rocznik, profile=profile,
                                 history=history or None)
        seconds = time.perf_counter() - start
        cards = subjects_json(response.subjects) if response.subjects else []
        program = program_json(response.program) if response.program else None
        teachers = teachers_json(response.teachers) if getattr(response, "teachers", None) else None
        shown_cards = [f"{card['nazwa']} semestr {card['semestr']} {card['ects']:g} ECTS {card['zaliczenie']} "
                       f"{card['koordynator'] or ''} {' '.join(card['prowadzacy'])}" for card in cards]
        if program:
            shown_cards += [f"{course['nazwa']} semestr {course['semestr']} {course['godziny']} godz. "
                            f"{course['ects']:g} ECTS {course['zaliczenie']}" for course in program["przedmioty"]]
        if teachers:
            shown_cards += [f"{person['pelna']} " + " ".join(item["nazwa"] for item in person["przedmioty"])
                            for person in teachers["osoby"]]
            shown_cards += [f"{course['nazwa']} {' '.join(course['koordynatorzy'])} {' '.join(course['prowadzacy'])}"
                            for course in teachers["przedmioty"]]
        shown = _norm(" ".join([response.text, *shown_cards]))
        listed = {course["nazwa"] for course in program["przedmioty"]} if program else set()
        options = {course["nazwa"] for course in program["do_wyboru"]} if program else set()
        if question.karta == "program":
            # Przedmiot na liście, właściwy semestr, a warianty do wyboru osobno (nie wśród obowiązkowych).
            card_ok = (question.przedmiot in listed
                       and (question.semestr is None or program["semestr_biezacy"] == question.semestr)
                       and all(name in options and name not in listed for name in question.do_wyboru))
        elif question.karta == "prowadzacy":
            names = ({item["nazwa"] for person in teachers["osoby"] for item in person["przedmioty"]}
                     | {course["nazwa"] for course in teachers["przedmioty"]}) if teachers else set()
            card_ok = question.przedmiot in names
        else:
            # Przedmiot na karcie „Karta przedmiotu” albo w tabeli przedmiotów karty „Program studiów” (pytanie
            # o godziny i semestr) — osoba widzi jego dane obok odpowiedzi.
            card_ok = any(card["nazwa"] == question.karta for card in cards) or question.karta in listed
        keywords = [keyword for keyword in question.kluczowe if _norm(keyword) in shown]
        stripped = [note for note in response.problems if note.startswith("usunięto zdanie bez podstawy")]
        scores = {
            "zachowanie": float(response.kind == "odpowiedz"),
            "karta": float(card_ok),
            "fragmenty_kluczowe": len(keywords) / len(question.kluczowe) if question.kluczowe else None,
            "zasady_bez_podstawy": float(len(stripped)),
            "czas_s": round(seconds, 1),
        }
        rows.append((question, response, scores))
        print(f"{question.id} {response.kind}: karta {int(card_ok)}, kluczowe {len(keywords)}/{len(question.kluczowe)}, "
              f"usunięte zasady {len(stripped)}, {seconds:.1f} s")
    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    run_path = RUNS_DIR / f"przedmioty-{date.today().isoformat()}.jsonl"
    with run_path.open("w", encoding="utf-8") as file:
        for question, response, scores in rows:
            file.write(json.dumps({"id": question.id, "pytanie": question.pytanie, "wyniki": scores,
                                   "rodzaj": response.kind, "tekst": response.text,
                                   "karty": [card["nazwa"] for card in (subjects_json(response.subjects)
                                                                        if response.subjects else [])],
                                   "program": response.program.program.name if response.program else None,
                                   "semestr": response.program.semester if response.program else None,
                                   "pytanie_rozumiane": response.asked,
                                   "niezgodnosci": response.problems}, ensure_ascii=False) + "\n")
    REPORT_PATH.write_text(_report(rows), encoding="utf-8")
    summary = _summary([scores for _, _, scores in rows])
    print("Przedmioty: " + ", ".join(f"{name} {value}" for name, value in summary.items()))
    print(f"Raport: {REPORT_PATH}, wyniki pytań: {run_path}")
    return 0


def _summary(rows: list[dict]) -> dict[str, str]:
    def share(name: str) -> str:
        values = [row[name] for row in rows if row[name] is not None]
        return f"{mean(values):.0%}" if values else "—"

    return {"zachowanie": share("zachowanie"), "karta": share("karta"),
            "fragmenty kluczowe": share("fragmenty_kluczowe"),
            "usunięte zasady bez podstawy": str(int(sum(row["zasady_bez_podstawy"] for row in rows))),
            "średni czas": f"{mean(row['czas_s'] for row in rows):.1f} s" if rows else "—"}


def _report(rows: list) -> str:
    summary = _summary([scores for _, _, scores in rows])
    lines = ["# Ewaluacja: pytania o przedmioty", "",
             f"Zbiór: `{QUESTIONS_PATH.as_posix()}` ({len(rows)} pytań), data: {date.today().isoformat()}. Raport "
             "generuje `python -m prz_asystent.evaluation przedmioty`. Odpowiedzi opierają się na magazynie studiów "
             "(karty przedmiotów z KRK, plany, program Szkoły Doktorskiej), więc miary są inne niż w zbiorze głównym: "
             "zachowanie, właściwa karta, fragmenty kluczowe (w odpowiedzi albo na pokazanej karcie) i liczba zdań "
             "z zasadami regulaminowymi bez podstawy, które kontrola usunęła.", "",
             "| Miara | Wynik |", "|---|---|"]
    lines += [f"| {name} | {value} |" for name, value in summary.items()]
    lines += ["", "| Pytanie | Zakres | Rodzaj | Karta | Kluczowe | Usunięte zasady | Czas |",
              "|---|---|---|---|---|---|---|"]
    for question, response, scores in rows:
        keywords = "—" if scores["fragmenty_kluczowe"] is None else f"{scores['fragmenty_kluczowe']:.0%}"
        lines.append(f"| {question.id}: {question.pytanie} | {question.zakres} | {response.kind} | "
                     f"{'tak' if scores['karta'] else 'nie'} | {keywords} | {int(scores['zasady_bez_podstawy'])} | "
                     f"{scores['czas_s']:.1f} s |")
    return "\n".join(lines) + "\n"


def main(check_only: bool = False) -> int:
    questions = load()
    problems = check(questions)
    for problem in problems:
        print(f"PROBLEM: {problem}")
    if problems or check_only:
        return 1 if problems else 0
    return run(questions)
