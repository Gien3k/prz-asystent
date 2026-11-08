"""Wyszukiwanie przepisów z wiersza poleceń i porównanie wariantów na pytaniach testowych.

Uruchom z katalogu projektu:
  .venv\\Scripts\\python.exe -I -m prz_asystent.retrieval szukaj "Czy mogę iść na dziekankę?" --dzien 2026-10-27
  .venv\\Scripts\\python.exe -I -m prz_asystent.retrieval porownaj --split strojenie
  .venv\\Scripts\\python.exe -I -m prz_asystent.retrieval modele
"""

from __future__ import annotations

import argparse
import sqlite3
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

from ..config import Settings
from ..evaluation import dataset, metrics
from ..evaluation.baseline import BaselineSystem
from ..evaluation.dataset import Question
from ..evaluation.scoring import evaluate
from ..evaluation.search_system import SearchSystem
from ..versions.store import DB_PATH
from .encoders import EMBEDDERS, RERANKERS, Embedder, Reranker
from .search import SearchConfig, Searcher, SearchResult

QUESTIONS_PATH = Path("eval/pytania.yaml")
REPORT_PATH = Path("reports/wyszukiwanie.md")
CATEGORIES = ("prosta", "czasowa", "wieloprzepisowa", "potoczna", "rocznik")


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Wyszukiwanie przepisów według stanu prawnego na dzień.")
    commands = parser.add_subparsers(dest="command", required=True)
    search_parser = commands.add_parser("szukaj", help="wyniki wyszukiwania dla pytania")
    search_parser.add_argument("pytanie")
    search_parser.add_argument("--dzien", type=date.fromisoformat, default=date.today())
    search_parser.add_argument("--rocznik", help="cykl kształcenia, np. 2024/2025")
    compare_parser = commands.add_parser("porownaj", help="porównaj modele i warianty na pytaniach testowych")
    compare_parser.add_argument("--split", default="strojenie", choices=["wszystkie", "strojenie", "kontrola"])
    compare_parser.add_argument("--embeddery", default=",".join(EMBEDDERS))
    compare_parser.add_argument("--rerankery", default=",".join(RERANKERS))
    commands.add_parser("modele", help="wczytaj modele wyszukiwania (brakujące pobierz) i sprawdź, że działają")
    args = parser.parse_args(argv)
    if args.command == "szukaj":
        show(Searcher().search(args.pytanie, args.dzien, args.rocznik))
        return 0
    if args.command == "modele":
        return check_models()
    return compare(args.split, _names(args.embeddery), _names(args.rerankery))


def check_models(settings: Settings | None = None) -> int:
    """Embeddingi, reranker i weryfikator odmów używane przez aplikację: brakujące pobiera z Hugging Face do models/,
    a każdy wczytuje (na procesorze) i sprawdza na jednym zdaniu. Z HF_HUB_OFFLINE=1 sprawdza, że aplikacja wystartuje
    bez sieci (scripts/pobierz_modele.sh). Kod wyjścia 1, gdy któregoś modelu nie da się wczytać."""
    settings = settings or Settings()
    config = SearchConfig()
    question, passage = "Kto udziela urlopu od zajęć?", "Urlopu od zajęć udziela dziekan na wniosek studenta."
    checks = [("embeddingi", config.embedder, lambda name: Embedder(name, settings.models_dir, "cpu").queries([question])),
              ("reranker", config.reranker,
               lambda name: Reranker(name, settings.models_dir, "cpu").scores(question, [passage])),
              ("weryfikator odmów", settings.search_verifier,
               lambda name: Reranker(name, settings.models_dir, "cpu").scores(question, [passage]))]
    failed = 0
    for role, name, run in checks:
        if name is None:
            continue
        try:
            run(name)
            print(f"OK    {role}: {name}")
        except Exception as error:  # brak pliku w trybie offline, błąd sieci, uszkodzony model
            failed += 1
            print(f"BŁĄD  {role}: {name}: {type(error).__name__}: {error}")
    return 1 if failed else 0


def show(result: SearchResult) -> None:
    print(f"Stan prawny na {result.day.isoformat()}" + (f", rocznik {result.cohort}" if result.cohort else ""))
    if result.expansions:
        print("Określenia potoczne → " + ", ".join(result.expansions))
    if result.references:
        print("Wskazane w pytaniu: " + ", ".join(f"{ref.work or '?'} {ref.unit}" for ref in result.references))
    if result.needs_cohort:
        cohorts = ", ".join(f"{hit.entry.work} {hit.entry.label}" for hit in result.cohort_hits)
        print(f"Odpowiedź zależy od rocznika (cyklu kształcenia): {cohorts}")
    for place, hit in enumerate(result.hits, start=1):
        note = " — JESZCZE NIE OBOWIĄZUJE" if hit.upcoming else ""
        ranks = ", ".join(f"{name} {rank}" for name, rank in hit.ranks.items())
        print(f"{place:2}. [{hit.score:6.2f}] {hit.entry.work} {hit.entry.label}{note} ({hit.reason}; {ranks})")
        print("    " + _short(hit.entry.text))
    if result.context:
        print("Kontekst: " + "; ".join(f"{hit.entry.label} ({hit.reason})" for hit in result.context))
    print("Czas: " + ", ".join(f"{name} {seconds:.2f} s" for name, seconds in result.seconds.items()))


def compare(split: str, embedders: list[str], rerankers: list[str]) -> int:
    """Wszystkie warianty na tych samych pytaniach; wynik w reports/wyszukiwanie.md."""
    questions = [q for q in dataset.load(QUESTIONS_PATH) if split == "wszystkie" or q.podzial == split]
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    searcher = Searcher(SearchConfig(embedder=None, reranker=None))
    system = SearchSystem(searcher)
    variants: list[tuple[str, list, dict]] = []
    reranked: dict[tuple[str, str], float] = {}  # (embeddingi, reranker) → odsetek trafień w top 10

    def measure(name: str, evaluated=system) -> float:
        system.scores.clear()
        results = evaluate(db, evaluated, questions)
        variants.append((name, results, dict(system.scores)))
        overall = metrics.aggregate([scores for _, _, scores in results])
        print(f"{name}: top 10 {overall['trafnosc_wyszukiwania@10']:.0%}, MRR {overall['mrr@10']:.2f}, "
              f"czas {overall['czas_s']:.2f} s", flush=True)
        return overall["trafnosc_wyszukiwania@10"] + overall["mrr@10"] / 100  # MRR rozstrzyga remisy

    measure("BM25 naiwny (punkt odniesienia z Etapu 5)", BaselineSystem(db))
    measure("BM25 na lematach")
    for embedder in embedders:
        searcher.use_embedder(embedder)
        searcher.config.bm25 = False
        measure(f"embeddingi {embedder}")
        searcher.config.bm25 = True
        measure(f"BM25 + {embedder}")
        for reranker in rerankers:
            searcher.use_reranker(reranker)
            reranked[(embedder, reranker)] = measure(f"BM25 + {embedder} + reranker {reranker}")
        searcher.use_reranker(None)
    if reranked:
        # Udział poszczególnych elementów w najlepszym wariancie.
        embedder, reranker = max(reranked, key=reranked.get)
        searcher.use_embedder(embedder)
        searcher.use_reranker(reranker)
        best = f"BM25 + {embedder} + reranker {reranker}"
        searcher.config.glossary = False
        measure(f"{best}, bez słownika potocznego")
        searcher.config.glossary = True
    REPORT_PATH.parent.mkdir(exist_ok=True)
    REPORT_PATH.write_text(_report(split, questions, variants), encoding="utf-8")
    print(f"Raport: {REPORT_PATH}")
    return 0


def _report(split: str, questions: list[Question], variants: list) -> str:
    lines = [
        "# Wyszukiwanie: porównanie wariantów", "",
        f"Pytania: `{QUESTIONS_PATH}`, część: {split} ({len(questions)} pytań), data: {date.today().isoformat()}. "
        "Raport generuje `python -m prz_asystent.retrieval porownaj`.", "",
        "Miary: odsetek wzorcowych przepisów w pierwszej dziesiątce wyników (razem i według kategorii pytań), MRR@10 "
        "(1 / miejsce pierwszego trafnego wyniku), odsetek pytań, w których cała dziesiątka obowiązuje w dniu pytania "
        "albo jest oznaczona jako „jeszcze nie obowiązuje”, dopytanie o rocznik, gdy jest potrzebne, i średni czas.", "",
        "| Wariant | Top 10 | MRR@10 | " + " | ".join(CATEGORIES) + " | Top 10 obowiązuje | Dopytanie o rocznik | Czas [s] |",
        "|---|" + "---|" * (len(CATEGORIES) + 5),
    ]
    for name, results, _ in variants:
        overall = metrics.aggregate([scores for _, _, scores in results])
        by_category: dict[str, list] = defaultdict(list)
        for question, _, scores in results:
            by_category[question.kategoria].append(scores)
        categories = [metrics.aggregate(by_category[c])["trafnosc_wyszukiwania@10"] if by_category[c] else None
                      for c in CATEGORIES]
        cohort = [scores["zachowanie"] for question, _, scores in results if question.zachowanie == "dopytaj_o_rocznik"]
        lines.append(
            f"| {name} | {_pct(overall['trafnosc_wyszukiwania@10'])} | {overall['mrr@10']:.2f} | "
            + " | ".join(_pct(value) for value in categories)
            + f" | {_pct(overall['wyniki_obowiazujace'])} | {_pct(sum(cohort) / len(cohort) if cohort else None)}"
            f" | {overall['czas_s']:.2f} |"
        )
    best_name, best_results, best_scores = max(
        variants, key=lambda v: (metrics.aggregate([s for _, _, s in v[1]])["trafnosc_wyszukiwania@10"],
                                 metrics.aggregate([s for _, _, s in v[1]])["mrr@10"]))
    misses = [(q, s) for q, _, s in best_results if s["trafnosc_wyszukiwania@10"] is not None
              and s["trafnosc_wyszukiwania@10"] < 1]
    lines += ["", f"## Najlepszy wariant: {best_name}", ""]
    if misses:
        lines += ["Pytania z brakującym wzorcowym przepisem w pierwszej dziesiątce:", ""]
        lines += [f"- {q.id} ({q.kategoria}, {s['trafnosc_wyszukiwania@10']:.0%}): {q.pytanie}" for q, s in misses]
    refusal = _refusal_table(best_results, best_scores)
    if refusal:
        lines += ["", "Najwyższa ocena rerankera wśród wyników a pytania bez odpowiedzi w dokumentach "
                  "(materiał do progu odmowy w Etapie 7):", "", *refusal]
    return "\n".join(lines) + "\n"


def _refusal_table(results: list, best_scores: dict[str, float | None]) -> list[str]:
    answerable = sorted(best_scores[q.pytanie] for q, _, _ in results
                        if q.zachowanie == "odpowiedz" and best_scores.get(q.pytanie) is not None)
    unanswerable = sorted(best_scores[q.pytanie] for q, _, _ in results
                          if q.zachowanie == "odmowa" and best_scores.get(q.pytanie) is not None)
    if not answerable or not unanswerable:
        return []
    return [
        "| Pytania | Liczba | Min | Mediana | Maks |", "|---|---|---|---|---|",
        f"| z odpowiedzią | {len(answerable)} | {answerable[0]:.2f} | {answerable[len(answerable) // 2]:.2f} | "
        f"{answerable[-1]:.2f} |",
        f"| bez odpowiedzi | {len(unanswerable)} | {unanswerable[0]:.2f} | {unanswerable[len(unanswerable) // 2]:.2f} | "
        f"{unanswerable[-1]:.2f} |",
    ]


def _pct(value: float | None) -> str:
    return "—" if value is None else f"{value:.0%}"


def _short(text: str, limit: int = 160) -> str:
    flat = " ".join(text.split())
    return flat if len(flat) <= limit else flat[: limit - 1] + "…"


def _names(value: str) -> list[str]:
    return [name for name in value.split(",") if name]


if __name__ == "__main__":
    sys.exit(main())
