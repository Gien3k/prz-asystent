"""Zbiór pytań testowych: zamrożenie po przeglądzie i ocena systemu.

Uruchom z katalogu projektu:
  .venv\\Scripts\\python.exe -I -m prz_asystent.evaluation freeze
  .venv\\Scripts\\python.exe -I -m prz_asystent.evaluation run --system bm25-naiwny --split wszystkie
  .venv\\Scripts\\python.exe -I -m prz_asystent.evaluation run --system wyszukiwanie --split strojenie
"""

from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

import yaml

from ..versions.store import DB_PATH
from . import dataset, metrics
from .baseline import BaselineSystem
from .scoring import evaluate, rows_at
from .dataset import Gold, Question

CANDIDATES_PATH = Path("eval/kandydaci.yaml")
MANUAL_PATH = Path("eval/reczne.yaml")
REVIEW_PATH = Path("eval/przeglad.yaml")
QUESTIONS_PATH = Path("eval/pytania.yaml")
RUNS_DIR = Path("data/eval_runs")
REPORTS_DIR = Path("reports")
METRIC_NAMES = {
    "trafnosc_wyszukiwania@10": "Właściwy przepis w top 10",
    "mrr@10": "MRR@10",
    "wyniki_obowiazujace": "Top 10 obowiązuje w dniu pytania",
    "precyzja_cytatow": "Trafne cytaty",
    "precyzja_cytatow_paragraf": "Trafne cytaty (ten sam paragraf)",
    "kompletnosc_cytatow": "Zacytowane wymagane przepisy",
    "fragmenty_kluczowe": "Fragmenty kluczowe w odpowiedzi",
    "zachowanie": "Właściwe zachowanie",
    "wlasciwa_wersja": "Cytaty we właściwej wersji",
    "czas_s": "Czas [s]",
}


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Zbiór pytań testowych i ocena systemu.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("freeze", help="połącz kandydatów, pytania ręczne i przegląd w eval/pytania.yaml")
    run_parser = commands.add_parser("run", help="oceń system na zbiorze pytań")
    run_parser.add_argument("--system", default="bm25-naiwny", choices=["bm25-naiwny", "wyszukiwanie", "odpowiedzi"])
    run_parser.add_argument("--split", default="wszystkie", choices=["wszystkie", "strojenie", "kontrola"])
    courses = commands.add_parser("przedmioty", help="pytania o przedmioty (eval/przedmioty.yaml, magazyn studiów)")
    courses.add_argument("--sprawdz", action="store_true", help="tylko sprawdź dane wzorcowe z magazynem studiów")
    audit = commands.add_parser("audyt", help="audyt 250+ scenariuszy rozmów End-to-End z Bielikiem")
    audit.add_argument("--limit", type=int, default=None, help="najwyżej tyle scenariuszy w tym przebiegu")
    audit.add_argument("--tylko", default=None, help="wyrażenie regularne identyfikatorów scenariuszy")
    audit.add_argument("--raport", action="store_true", help="tylko raport z zapisanego przebiegu")
    paraphrases = commands.add_parser("parafrazy", help="audyt parafraz: intencje w wielu sformułowaniach, z Bielikiem")
    paraphrases.add_argument("--kontrola", action="store_true", help="zbiór kontrolny (bez dopasowywania kodu)")
    commands.add_parser("rozmowy", help="audyt rozmów wieloturowych (dialogi D1–D12 i pytania łączone), z Bielikiem")
    commands.add_parser("przeglad", help="przegląd ręczny 30 rozmów z ostatnich przebiegów (bez modelu)")
    record = commands.add_parser("nagraj", help="nagranie taśmy rozumienia dla pytest (prawdziwy Bielik)")
    record.add_argument("testy", nargs="*", help="pliki testów (domyślnie wszystkie)")
    understanding = commands.add_parser("rozumienie", help="zbiór rozumienia eval/rozumienie.yaml")
    understanding.add_argument("--zaburzenia", action="store_true", help="dopisz przypadki z generatora zaburzeń")
    understanding.add_argument("--sprawdz", action="store_true", help="tylko kontrola zbioru")
    understanding.add_argument("--czesc", choices=["K", "S"], default=None, help="tylko część kontrolna albo strojeniowa")
    understanding.add_argument("--tylko", default=None, help="wyrażenie regularne identyfikatorów przypadków")
    understanding.add_argument("--przelicz", default=None, help="porównaj od nowa zapisany przebieg (plik .jsonl)")
    understanding.add_argument("--szkielety", nargs="+", default=None,
                               help="zbuduj pamięć szkieletów z przebiegów (pliki .jsonl ewaluacji rozumienia)")
    skeletons = commands.add_parser("szkielety", help="pamięć szkieletów: propozycje wpisów z dziennika produkcji")
    skeletons.add_argument("--z-dziennika", nargs="*", default=None, help="pliki data/logs/rozumienie-*.jsonl")
    understanding.add_argument("--bank", nargs="?", const="", default=None,
                               help="zbuduj bank przykładów (opcjonalnie: przebieg .jsonl z `rozumiem` modelu)")
    args = parser.parse_args(argv)
    if args.command == "szkielety":
        from .rozumienie import from_log

        logs = args.z_dziennika or sorted(str(path) for path in Path("data/logs").glob("rozumienie-*.jsonl"))
        return from_log([Path(path) for path in logs])
    if args.command == "rozumienie" and args.szkielety:
        from .rozumienie import build_skeletons

        return build_skeletons([Path(path) for path in args.szkielety])
    if args.command == "rozumienie" and args.bank is not None:
        from .rozumienie import build_bank

        return build_bank(Path(args.bank) if args.bank else None)
    if args.command == "rozumienie" and args.przelicz:
        from .rozumienie import rescore

        return rescore(Path(args.przelicz))
    if args.command == "nagraj":
        return record_tape(args.testy)
    if args.command == "rozumienie":
        from .rozumienie import main as understanding_main

        return understanding_main(perturb=args.zaburzenia, check_only=args.sprawdz, part=args.czesc, only=args.tylko)
    if args.command == "rozmowy":
        from .rozmowy import main as conversations_main

        return conversations_main()
    if args.command == "przeglad":
        from .przeglad import main as review_main

        return review_main()
    if args.command == "parafrazy":
        from .parafrazy import main as paraphrases_main

        return paraphrases_main(args.kontrola)
    if args.command == "audyt":
        from .audyt import main as audit_main, report_only

        return report_only() if args.raport else audit_main(args.limit, args.tylko)
    if args.command == "przedmioty":
        from .przedmioty import main as courses_main

        return courses_main(check_only=args.sprawdz)
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    if args.command == "freeze":
        return freeze(db)
    return run(db, args.system, args.split)


def record_tape(tests: list[str]) -> int:
    """Taśma rozumienia (tests/data/tasmy/rozumienie.jsonl): testy z `TASMA_NAGRAJ=1` — brakujące wpisy pisze prawdziwy
    Bielik (temperatura 0, pamięć podręczna). Jeden proces modeli naraz; KRK bez pobierania w locie."""
    import os
    import subprocess

    tape = Path("tests/data/tasmy/rozumienie.jsonl")
    before = len(tape.read_text(encoding="utf-8").splitlines()) if tape.exists() else 0
    env = {**os.environ, "TASMA_NAGRAJ": "1", "KRK_ON_DEMAND": "false"}
    result = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *tests], env=env)
    after = len(tape.read_text(encoding="utf-8").splitlines()) if tape.exists() else 0
    print(f"Taśma rozumienia: {after} wpisów (nowych {after - before}) → {tape}")
    return result.returncode


def freeze(db: sqlite3.Connection) -> int:
    review = yaml.safe_load(REVIEW_PATH.read_text(encoding="utf-8")) or {}
    rejected = set(review.get("odrzucone") or [])
    fixes = review.get("poprawki") or {}
    acceptable = review.get("dopuszczalne") or {}
    questions = []
    for question in dataset.load(CANDIDATES_PATH) + dataset.load(MANUAL_PATH):
        if question.id in rejected:
            continue
        if question.id in fixes:
            question = Question.model_validate({**question.model_dump(), **fixes[question.id]})
        question.dopuszczalne = [Gold(dzielo=item.split()[0], jednostka=item.split()[1])
                                 for item in acceptable.get(question.id, [])]
        question.podzial = dataset.split_of(question.id)
        questions.append(question)
    problems = validate(db, questions)
    for problem in problems:
        print(f"PROBLEM: {problem}")
    if problems:
        print("Zbiór nie został zapisany: popraw eval/przeglad.yaml albo eval/reczne.yaml.")
        return 1
    dataset.save(questions, QUESTIONS_PATH, "# Zamrożony zbiór pytań testowych: python -m prz_asystent.evaluation freeze\n"
                                             "# Źródła: eval/kandydaci.yaml, eval/reczne.yaml, eval/przeglad.yaml.")
    by_category = Counter(question.kategoria for question in questions)
    by_split = Counter(question.podzial for question in questions)
    print(f"Pytań: {len(questions)} ({dict(by_category)}); podział: {dict(by_split)} → {QUESTIONS_PATH}")
    return 0


def validate(db: sqlite3.Connection, questions: list[Question]) -> list[str]:
    """Wzorcowe przepisy muszą obowiązywać w dniu pytania, a fragmenty kluczowe — występować w ich treści."""
    problems = [f"powtórzone id {qid}" for qid, count in Counter(q.id for q in questions).items() if count > 1]
    for question in questions:
        texts = []
        for gold in question.przepisy:
            rows = rows_at(db, gold.dzielo, gold.jednostka, question.stan_na, question.rocznik)
            if not rows:
                problems.append(f"{question.id}: przepis {gold.dzielo} {gold.jednostka} nie obowiązuje {question.stan_na}")
            texts += [row["text"] for row in rows]
        for item in question.dopuszczalne:
            if not rows_at(db, item.dzielo, item.jednostka, question.stan_na, question.rocznik):
                problems.append(f"{question.id}: dopuszczalny przepis {item.dzielo} {item.jednostka} nie obowiązuje "
                                f"{question.stan_na}")
        if question.zachowanie == "odpowiedz" and not question.przepisy:
            problems.append(f"{question.id}: pytanie z odpowiedzią bez wzorcowych przepisów")
        joined = _norm(" ".join(texts))
        for keyword in question.kluczowe:
            if texts and _norm(keyword) not in joined:
                problems.append(f"{question.id}: fragmentu „{keyword}” nie ma w treści wzorcowych przepisów")
    return problems


def run(db: sqlite3.Connection, system_name: str, split: str) -> int:
    questions = [q for q in dataset.load(QUESTIONS_PATH) if split == "wszystkie" or q.podzial == split]
    system = _system(system_name, db)
    results = evaluate(db, system, questions)
    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    run_path = RUNS_DIR / f"{system_name}-{split}-{date.today().isoformat()}.jsonl"
    with run_path.open("w", encoding="utf-8") as file:
        for question, answer, scores in results:
            row = {"id": question.id, "kategoria": question.kategoria, "wyniki": scores, "cytowane": answer.cited,
                   "pobrane": answer.retrieved}
            if hasattr(system, "details"):  # pełne odpowiedzi do przeglądu (system „odpowiedzi”)
                row["odpowiedz"] = system.details(question.pytanie)
            file.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")
    report_path = REPORTS_DIR / f"ewaluacja-{system_name}.md"
    report_path.parent.mkdir(exist_ok=True)
    report_path.write_text(_report(system_name, split, results), encoding="utf-8")
    overall = metrics.aggregate([scores for _, _, scores in results])
    print(f"{system_name} ({split}, {len(results)} pytań): " + ", ".join(
        f"{METRIC_NAMES[name]} {_fmt(value, name)}" for name, value in overall.items()))
    print(f"Raport: {report_path}, wyniki pytań: {run_path}")
    return 0


def _report(system_name: str, split: str, results: list) -> str:
    by_category: dict[str, list] = defaultdict(list)
    for question, _, scores in results:
        by_category[question.kategoria].append(scores)
    header = "| Kategoria | Pytań | " + " | ".join(METRIC_NAMES.values()) + " |"
    lines = [f"# Ewaluacja: {system_name}", "",
             f"Zbiór: `{QUESTIONS_PATH}`, część: {split}, data: {date.today().isoformat()}. "
             "Raport generuje `python -m prz_asystent.evaluation run`.", "", header,
             "|" + "---|" * (len(METRIC_NAMES) + 2)]
    for category, rows in sorted(by_category.items()):
        values = metrics.aggregate(rows)
        lines.append(f"| {category} | {len(rows)} | " + " | ".join(_fmt(values[n], n) for n in METRIC_NAMES) + " |")
    overall = metrics.aggregate([scores for _, _, scores in results])
    lines.append(f"| **razem** | {len(results)} | " + " | ".join(_fmt(overall[n], n) for n in METRIC_NAMES) + " |")
    seconds = sorted(scores["czas_s"] for _, _, scores in results)
    if seconds:
        p95 = seconds[min(len(seconds) - 1, int(0.95 * len(seconds)))]
        lines += ["", f"Czas odpowiedzi: 95% pytań w ciągu {p95:.1f} s, najdłużej {seconds[-1]:.1f} s "
                      "(odpowiedzi z pamięci podręcznej modelu liczą się jako natychmiastowe)."]
    misses = [question for question, _, scores in results if scores["trafnosc_wyszukiwania@10"] == 0]
    if misses:
        lines += ["", "Pytania, dla których żaden wzorcowy przepis nie trafił do top 10:", ""]
        lines += [f"- {question.id}: {question.pytanie}" for question in misses]
    return "\n".join(lines) + "\n"


def _system(name: str, db: sqlite3.Connection):
    if name == "bm25-naiwny":
        return BaselineSystem(db)
    # Systemy z modelami wyszukiwania wczytujemy tylko na żądanie.
    if name == "wyszukiwanie":
        from .search_system import SearchSystem

        return SearchSystem()
    from .answer_system import AnswerSystem

    return AnswerSystem()


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def _fmt(value: float | None, name: str) -> str:
    if value is None:
        return "—"
    if name == "czas_s":
        return f"{value:.1f}"
    return f"{value:.2f}" if name == "mrr@10" else f"{value:.0%}"


if __name__ == "__main__":
    sys.exit(main())
