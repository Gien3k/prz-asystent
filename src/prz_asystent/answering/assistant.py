"""Odpowiedź na pytanie: analiza pytania, wyszukiwanie, odpowiedź Bielika z cytatami, kontrole i ostrzeżenia.

Kroki:
0. w rozmowie: odpowiedź na pytanie o rocznik uzupełnia poprzednie pytanie, a pytanie uzupełniające
   („A ile to kosztuje?”) Bielik przepisuje na samodzielne;
1. analiza pytania (Bielik): dzień stanu prawnego i rocznik z treści pytania, podział pytania złożonego;
2. wyszukiwanie przepisów obowiązujących w tym dniu (dla każdego podpytania osobno, wyniki przeplatane);
3. gdy odpowiedź zależy od rocznika, którego nie podano — dopytanie, bez odpowiedzi modelu;
4. odpowiedź Bielika (JSON): przepisy z dosłownymi cytatami, ocena podstawy, tekst z odwołaniami [n];
5. kontrole odpowiedzi i jedna prośba o poprawkę, gdy coś się nie zgadza; ostrzeżenia z metadanych.
"""

from __future__ import annotations

import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any, Literal

from ..config import Settings
from ..llm import LLMClient, LLMError
from ..retrieval.encoders import Reranker
from ..retrieval.search import Clock, Searcher, SearchResult, expanded_query
from ..versions.store import DB_PATH
from .checks import Checked, Metadata, check, warnings
from .prompt import Draft, Source, answer_messages, partial_string, sources
from .question import QuestionInfo, Turn, analyze, cohort_of, polish_date, said, standalone

Progress = Callable[[str, dict[str, Any]], None]  # (zdarzenie, dane): etap, szkic odpowiedzi

COHORT_QUESTION = (
    "Odpowiedź zależy od roku akademickiego, w którym rozpoczęły się studia (cyklu kształcenia) — na przykład "
    "wysokość opłat ustala się osobno dla każdego cyklu. Podaj, proszę, ten rok, np. „2024/2025” albo "
    "„zaczynam studia w tym roku”."
)
NO_BASIS = "W dokumentach uczelni dostępnych w systemie nie ma odpowiedzi na to pytanie."
FAILURE = "Nie udało się przygotować odpowiedzi. Spróbuj zadać pytanie jeszcze raz, krócej albo innymi słowami."
VERIFIED_HITS = 5  # ile najlepszych wyników ocenia weryfikator przed odpowiedzią
# Rok kalendarzowy w pytaniu („w 2026 roku”) wyznacza dzień stanu prawnego (analiza pytania), a weryfikator ocenia
# pytanie bez niego: przepisy rzadko podają rok, a sam rok zaniża ocenę (wynagrodzenie profesora: −1,37 z rokiem,
# 3,72 bez). Rok akademicki („2025/2026”) zostaje — podają go porozumienia na dany semestr.
_YEAR = re.compile(r"\s*\b(?:(?:w|na|za|od|do)\s+)?(?:roku\s+)?(?<![/\d])(?:19|20)\d{2}(?![/\d])\s*(?:r\.|r\b|roku\b)?",
                   re.IGNORECASE)
# Odmowa z zasady 3 polecenia („w dokumentach uczelni … nie ma odpowiedzi”) i jej warianty.
_REFUSAL = re.compile(r"nie ma (?:odpowiedzi|informacji|przepis)|nie zawieraj|nie określaj|nie rozstrzygaj|"
                      r"nie odpowiadaj|nie dotycz|brak (?:informacji|przepis|odpowiedzi)|nie (?:znaleziono|znalaz)",
                      re.IGNORECASE)
Kind = Literal["odpowiedz", "odmowa", "dopytanie", "blad"]


@dataclass
class Citation:
    source: Source
    quote: str | None  # potwierdzony cytat (None: przepis wskazany tylko odwołaniem w tekście)


@dataclass
class Response:
    kind: Kind
    text: str
    question: str  # pytanie osoby pytającej
    day: date
    cohort: str | None
    asked: str = ""  # pytanie, na które system odpowiadał (uzupełnione o kontekst rozmowy)
    citations: list[Citation] = field(default_factory=list)
    sources: list[Source] = field(default_factory=list)  # wszystkie przepisy przekazane modelowi
    notes: list[str] = field(default_factory=list)  # co przyjęto (dzień, rocznik)
    warnings: list[str] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)  # niezgodności po kontrolach (diagnostyka)
    search: SearchResult | None = None
    relevance: float | None = None  # ocena weryfikatora: czy najlepsze wyniki dotyczą pytania
    seconds: dict[str, float] = field(default_factory=dict)


class Assistant:
    def __init__(self, searcher: Searcher | None = None, llm: LLMClient | None = None,
                 settings: Settings | None = None, db_path: Path = DB_PATH, decompose: bool = True,
                 repairs: int = 1, metadata: Metadata | None = None) -> None:
        settings = settings or Settings()
        self.searcher = searcher or Searcher(settings=settings)
        self.llm = llm or LLMClient(settings)
        self.metadata = metadata or Metadata.load(db_path)
        self.decompose = decompose
        self.repairs = repairs
        self.verifier = (Reranker(settings.search_verifier, settings.models_dir, settings.search_verifier_device)
                         if settings.search_verifier else None)
        self.refusal_threshold = settings.refusal_threshold

    def ask(self, question: str, day: date | None = None, cohort: str | None = None,
            history: list[Turn] | None = None, progress: Progress | None = None) -> Response:
        """Odpowiedź na pytanie według stanu prawnego na `day` (domyślnie dziś). `history`: wcześniejsze wymiany
        w rozmowie; `progress(zdarzenie, dane)`: kolejne etapy i szkic odpowiedzi dla aplikacji."""
        clock = Clock()
        report = progress or (lambda event, data: None)
        selected = day or date.today()
        problems: list[str] = []
        notes: list[str] = []
        asked = question
        # Dzień zmieniony w aplikacji od poprzedniego pytania jest świadomym wyborem: okres z wcześniejszej rozmowy
        # („w semestrze zimowym 2026/2027” dopisany przy przepisywaniu pytania) nie może go nadpisać.
        new_day = bool(history) and history[-1].day is not None and history[-1].day != selected
        rewritten = False
        if history:
            last = history[-1]
            if last.kind == "dopytanie":
                # Odpowiedź na pytanie o rocznik („2024/2025”) uzupełnia poprzednie pytanie.
                cohort = cohort or cohort_of(question, selected)
                asked = last.question if cohort else f"{last.question} {question}"
            else:
                try:
                    asked = standalone(self.llm, question, history, new_day)
                    rewritten = asked != question
                except LLMError as error:
                    problems.append(f"uzupełnienie pytania z rozmowy nie powiodło się: {error}")
        report("etap", {"nazwa": "analiza"})
        try:
            info = analyze(self.llm, asked, selected)
            if new_day and rewritten and info.moment and not said(info.moment, question):
                # Model mimo polecenia przeniósł okres z rozmowy: odpowiadamy na pytanie w brzmieniu osoby pytającej.
                asked = question
                info = analyze(self.llm, asked, selected)
        except LLMError as error:  # bez analizy: dzień z aplikacji, bez rocznika i podziału pytania
            info = QuestionInfo()
            problems.append(f"analiza pytania nie powiodła się: {error}")
        if asked != question:
            notes.append(f"Pytanie rozumiane jako: „{asked}”.")
        clock.lap("analiza")
        report("etap", {"nazwa": "wyszukiwanie"})
        day, cohort = info.day or selected, cohort or info.cohort
        result = self._search(asked, info, day, cohort)
        clock.lap("wyszukiwanie")
        response = Response("odpowiedz", "", question, day, cohort, asked=asked, notes=notes + info.notes,
                            problems=problems, search=result)
        if result.needs_cohort:
            response.kind, response.text, response.seconds = "dopytanie", COHORT_QUESTION, clock.laps
            return response
        listed = sources(result, self.searcher.catalog.titles)
        response.sources = listed
        if self.verifier is not None and result.hits:
            passages = [self.searcher.passage(hit.entry) for hit in result.hits[:VERIFIED_HITS]]
            # Jak w wyszukiwaniu („dziekanka” → „urlop od zajęć”), ale bez roku kalendarzowego.
            query = expanded_query(_YEAR.sub("", asked), result.expansions)
            response.relevance = round(float(self.verifier.scores(query, passages).max()), 2)
            clock.lap("weryfikacja")
            # Weryfikator zaniża ocenę długich tabel liczb: tabela opłat dla rocznika osoby pytającej wśród
            # najlepszych wyników oznacza pytanie o opłaty, więc o braku podstawy decyduje wtedy model.
            fee_table = any(hit.entry.cycle for hit in result.hits[:VERIFIED_HITS])
            if response.relevance < self.refusal_threshold and not fee_table:  # nic nie dotyczy pytania
                response.kind, response.text, response.seconds = "odmowa", NO_BASIS, clock.laps
                return response
        report("etap", {"nazwa": "odpowiedz", "przepisy": len(listed)})
        try:
            draft, checked = self._draft(answer_messages(asked, day, cohort, listed), listed,
                                         f"{asked} {polish_date(day)} {cohort or ''}", progress)
        except LLMError as error:
            response.kind, response.text, response.seconds = "blad", FAILURE, clock.laps
            response.problems.append(f"odpowiedź modelu nie powiodła się: {error}")
            return response
        clock.lap("odpowiedz")
        by_number = {source.number: source for source in listed}
        response.citations = [Citation(by_number[number], quote) for number, quote in checked.citations.items()]
        response.problems += checked.to_repair + checked.notes
        # Model myli czasem „podstawa: brak” z odpowiedzią przeczącą („Nie, skargi anonimowe nie są rozpatrywane” —
        # z potwierdzonym cytatem). Odmową jest dopiero „brak” bez cytatów albo z tekstem odmowy.
        refused = draft.podstawa == "brak" and (not response.citations or _REFUSAL.search(checked.text))
        if refused or not response.citations:
            response.kind, response.text, response.citations = "odmowa", checked.text.strip() or NO_BASIS, []
        else:
            response.text = checked.text
            response.warnings = warnings([c.source for c in response.citations], day, cohort, self.metadata,
                                         self.searcher.catalog)
            if any("liczby" in problem for problem in checked.to_repair):
                response.warnings.append("Nie wszystkie liczby z odpowiedzi udało się potwierdzić w cytowanych "
                                         "przepisach — sprawdź je w brzmieniu przepisów poniżej.")
        response.seconds = clock.laps
        return response

    def _draft(self, messages: list[dict[str, str]], listed: list[Source], context: str,
               progress: Progress | None = None) -> tuple[Draft, Checked]:
        """Odpowiedź modelu po kontrolach; przy problemach jedna prośba o poprawkę (zostaje lepsza wersja).
        Z `progress` pierwsza wersja płynie na bieżąco jako szkic dla aplikacji."""
        draft = self.llm.structured(messages, Draft, max_tokens=1600,
                                    on_text=_draft_stream(progress) if progress else None)
        if progress:
            progress("etap", {"nazwa": "sprawdzanie"})
        checked = check(draft, listed, context)
        for _ in range(self.repairs):
            if not checked.to_repair:
                break
            retry = [*messages, {"role": "assistant", "content": draft.model_dump_json()},
                     {"role": "user", "content": _repair_request(checked)}]
            try:
                repaired = self.llm.structured(retry, Draft, max_tokens=1600)
            except LLMError:
                break
            rechecked = check(repaired, listed, context)
            if _better(rechecked, checked):
                draft, checked = repaired, rechecked
        return draft, checked

    def _search(self, question: str, info: QuestionInfo, day: date, cohort: str | None) -> SearchResult:
        result = self.searcher.search(question, day, cohort)
        if not self.decompose or not info.subquestions:
            return result
        return merge(result, [self.searcher.search(sub, day, cohort) for sub in info.subquestions],
                     self.searcher.config.top_k, self.searcher.config.context_chars)


def merge(main: SearchResult, parts: list[SearchResult], top_k: int, context_chars: int) -> SearchResult:
    """Wyniki pytania i podpytań na przemian (po jednym z każdego wyszukiwania), bez powtórzeń;
    na każde podpytanie przypada kilka dodatkowych miejsc."""
    rankings = [main.hits] + [part.hits for part in parts]
    hits, seen = [], set()
    for position in range(max(len(ranking) for ranking in rankings)):
        for ranking in rankings:
            if position < len(ranking) and ranking[position].entry.provision not in seen:
                seen.add(ranking[position].entry.provision)
                hits.append(ranking[position])
    hits = hits[: top_k + 3 * len(parts)]
    kept = {hit.entry.provision for hit in hits}
    context, budget = [], context_chars
    for hit in [hit for result in [main, *parts] for hit in result.context]:
        if hit.entry.provision not in kept and len(hit.entry.text) <= budget:
            kept.add(hit.entry.provision)
            budget -= len(hit.entry.text)
            context.append(hit)
    scores = [result.best_score for result in [main, *parts] if result.best_score is not None]
    return SearchResult(
        main.question, main.day, main.cohort,
        list(dict.fromkeys(term for result in [main, *parts] for term in result.expansions)),
        main.references, hits, context, main.cohort_hits + [h for part in parts for h in part.cohort_hits],
        max(scores) if scores else None,
        {name: round(sum(r.seconds.get(name, 0.0) for r in [main, *parts]), 3) for name in main.seconds},
    )


def _draft_stream(report: Progress) -> Callable[[str], None]:
    """Szkic dla aplikacji: tekst pola „odpowiedz” z niedokończonego JSON-a, nie częściej niż co 0,1 s."""
    sent = {"text": "", "at": 0.0}

    def on_text(raw: str) -> None:
        text = partial_string(raw, "odpowiedz")
        if text and text != sent["text"] and time.perf_counter() - sent["at"] >= 0.1:
            sent.update(text=text, at=time.perf_counter())
            report("szkic", {"tekst": text})

    return on_text


def _better(repaired: Checked, first: Checked) -> bool:
    """Poprawiona wersja zastępuje pierwszą, gdy ma mniej problemów, albo tyle samo i nie gubi potwierdzonych cytatów
    (przy remisie wcześniej bywała gorsza: bez części przepisów albo warunków)."""
    if len(repaired.to_repair) != len(first.to_repair):
        return len(repaired.to_repair) < len(first.to_repair)
    confirmed = {number for number, quote in first.citations.items() if quote}
    return confirmed <= {number for number, quote in repaired.citations.items() if quote}


def _repair_request(checked: Checked) -> str:
    problems = "\n".join(f"- {problem}" for problem in checked.to_repair)
    return ("W odpowiedzi są problemy:\n" + problems + "\nPopraw je: używaj tylko przepisów z listy, przepisuj "
            "liczby dokładnie z cytowanych przepisów i nie używaj form zdradzających płeć. Zwróć cały obiekt JSON.")
