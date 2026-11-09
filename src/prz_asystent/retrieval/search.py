"""Wyszukiwanie przepisów według stanu prawnego na dzień.

Kroki:
1. filtr przed rankingiem: tylko przepisy obowiązujące w wybranym dniu, a akty według cyklu kształcenia — w cyklu
   pytającego (gdy rocznik nie jest znany, najnowszy cykl służy tylko do wykrycia, że trzeba o niego dopytać);
2. dwa rankingi: BM25 na lematach (z rozwinięciem określeń potocznych ze słownika) i embeddingi;
3. łączenie RRF i ocena najlepszych kandydatów rerankerem; przepisy wskazane w pytaniu numerem idą na początek;
4. kontekst dla modelu: pozostałe ustępy tego samego paragrafu i przepisy, do których trafione przepisy odsyłają.
"""

from __future__ import annotations

import gc
import hashlib
import json
import re
import sqlite3
import time
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import numpy as np

from ..config import Settings
from ..versions.store import DB_PATH, similarity
from .bm25 import BM25
from .catalog import Catalog, Entry, parent_of
from .encoders import Embedder, Reranker, VectorCache
from .lemmas import MODEL as LEMMA_MODEL
from .lemmas import Lemmatizer
from .query import DOCTORAL, STUDENTS, Glossary, Groups, UnitReference, unit_references

INDEX_DIR = Path("data/index")
SOURCES_PATH = Path("corpus/sources.yaml")


def work_faculties(path: Path = SOURCES_PATH) -> dict[str, str]:
    """Dzieła wydziałowe (pole `wydzial` w corpus/sources.yaml): dzieło → skrót wydziału."""
    import yaml

    if not path.exists():
        return {}
    works = (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("works") or {}
    return {work: spec["wydzial"] for work, spec in works.items() if isinstance(spec, dict) and spec.get("wydzial")}
# Przepisy dzieł innej grupy osób niż grupa z pytania (corpus/grupy.yaml) tracą tyle punktów oceny rerankera
# (trafne przepisy mają ok. 10 pkt, a przepis Szkoły Doktorskiej o zmianie promotora wyprzedzał przepis regulaminu
# studiów o 0,4 pkt). Przepis Szkoły Doktorskiej najwyżej o RIVAL_MARGIN niżej od najlepszego przepisu dla studentów
# (przed obniżeniem — wśród trzech pierwszych) przy pytaniu bez wskazania grupy: sprawa dotyczy obu grup.
GROUP_PENALTY = 3.0
# Dokumenty wydziałowe (dzieła z polem `wydzial` w corpus/sources.yaml) innego wydziału niż wydział z pytania albo
# profilu — i wszystkie, gdy wydział nie jest znany (pytanie ogólnouczelniane) — tracą tyle samo punktów: zasady jednego
# wydziału nie mogą wyprzedzić przepisów uczelni ani zasad wydziału osoby pytającej.
FACULTY_PENALTY = 6.0  # 3 pkt (jak grupy osób) nie wystarczały: strony praktyk WZ wyprzedzały przepisy (P007)
FACULTY_CANDIDATES = 10  # tyle dokumentów innego wydziału (albo wydziałowych bez znanego wydziału) ocenia reranker
RIVAL_MARGIN = 1.5
RIVAL_TOP = 3


@dataclass
class SearchConfig:
    embedder: str | None = "mmlw-v2"
    reranker: str | None = "polish-v3"
    bm25: bool = True
    glossary: bool = True
    direct: bool = True
    groups: bool = True  # obniżanie przepisów innej grupy osób niż grupa z pytania (corpus/grupy.yaml)
    depth: int = 100  # ile wyników każdej metody wchodzi do łączenia RRF
    candidates: int = 40  # ilu najlepszych kandydatów po RRF ocenia reranker
    top_k: int = 10
    cohort_depth: int = 3  # przepis zależny od rocznika w tylu pierwszych wynikach: trzeba dopytać o rocznik
    rrf_k: int = 60
    context_chars: int = 12000  # limit treści dociąganej jako kontekst
    window_chars: int = 1200  # długie przepisy dzielimy na okna do embeddingów


@dataclass
class Hit:
    entry: Entry
    score: float
    reason: str  # „wyszukiwanie”, „wskazany w pytaniu”, „ten sam paragraf: …”, „odesłanie z: …”
    ranks: dict[str, int] = field(default_factory=dict)  # miejsce w poszczególnych rankingach (od 1)
    upcoming: bool = False  # przepis przyjęty, ale w wybranym dniu jeszcze nieobowiązujący
    # Ustęp, do którego odsyła przepis z wyników („osoba, o której mowa w ust. 1”): bez niego nie wiadomo, kogo
    # przepis dotyczy, więc zostaje w prompcie także przy przekroczeniu budżetu.
    required: bool = False


@dataclass
class SearchResult:
    question: str
    day: date
    cohort: str | None
    expansions: list[str]  # terminy dodane ze słownika określeń potocznych
    references: list[UnitReference]  # przepisy wskazane w pytaniu numerem
    hits: list[Hit]  # wyniki od najtrafniejszego
    context: list[Hit]  # przepisy dociągnięte do wyników
    cohort_hits: list[Hit]  # trafne przepisy zależne od rocznika, gdy rocznik nie jest znany
    best_score: float | None  # najwyższa ocena rerankera wśród wyników
    seconds: dict[str, float]
    groups: list[str] = field(default_factory=list)  # grupy osób wskazane w pytaniu (corpus/grupy.yaml)
    # Przepisy Szkoły Doktorskiej równie trafne jak przepisy dla studentów, gdy pytanie nie wskazuje grupy: odpowiedź
    # ma rozróżnić obie grupy.
    rivals: list[Hit] = field(default_factory=list)
    faculty: str | None = None  # wydział osoby pytającej (skrót), którego dokumenty nie tracą punktów

    @property
    def needs_cohort(self) -> bool:
        """Odpowiedź zależy od rocznika, którego pytający nie podał."""
        return self.cohort is None and bool(self.cohort_hits)


class Searcher:
    def __init__(self, config: SearchConfig | None = None, db_path: Path = DB_PATH,
                 settings: Settings | None = None) -> None:
        self.config = config or SearchConfig()
        settings = settings or Settings()
        self.models_dir, self.device = settings.models_dir, settings.search_device
        self.catalog = Catalog.load(db_path)
        self.lemmatizer = Lemmatizer()
        self.glossary = Glossary.load()
        # Dokumenty wyszukiwania to niepowtarzalne pary (nagłówek, treść): kolejne wersje przepisu często się nie różnią.
        keys: dict[tuple[str, str], int] = {}
        self.entry_doc = np.array([keys.setdefault((self.catalog.header(entry), entry.text), len(keys))
                                   for entry in self.catalog.entries], dtype=np.int64)
        self.docs = list(keys)
        self.bm25 = BM25(self._doc_lemmas())
        self.refs = _load_refs(db_path)
        self.narrow = self._narrow_scopes()
        self.groups = Groups.load()
        self.entry_group = [self.groups.of_work.get(entry.work, "wspolne") for entry in self.catalog.entries]
        faculty_of = work_faculties()
        self.entry_faculty = [faculty_of.get(entry.work) for entry in self.catalog.entries]
        self.faculty_codes = np.array([code or "" for code in self.entry_faculty])
        self.embedder: Embedder | None = None
        self.reranker: Reranker | None = None
        self.use_embedder(self.config.embedder)
        self.use_reranker(self.config.reranker)

    def _narrow_scopes(self) -> list[tuple[np.ndarray, set[str]]]:
        """Dokumenty tylko dla części osób (tytuł „TYLKO DLA … —” z overrides.yaml, np. organizacja roku dla siódmego
        semestru) i wyróżniki ich zakresu. Bez wyróżnika w pytaniu taki dokument nie trafia do wyników: Bielik podaje
        jego terminy jako terminy wszystkich studentów, choć zakres stoi w nagłówku i przy treści."""
        found: dict[str, list[int]] = {}
        for index, entry in enumerate(self.catalog.entries):
            if entry.document_title.startswith("TYLKO DLA"):
                found.setdefault(entry.document_title, []).append(index)
        scopes = []
        for title, indices in found.items():
            words = set(self.lemmatizer(title.split("—")[0].removeprefix("TYLKO DLA"))) - _COMMON_SCOPE
            for word, aliases in _ORDINAL_ALIASES.items():
                if word in words:
                    words |= aliases
            scopes.append((np.array(indices), words))
        return scopes

    def use_embedder(self, name: str | None) -> None:
        self.embedder = None
        _free_gpu()
        self.config.embedder = name
        if name is None:
            return
        self.embedder = Embedder(name, self.models_dir, self.device)
        windows, owners = [], []
        for number, (header, text) in enumerate(self.docs):
            for window in split_windows(text, self.config.window_chars):
                windows.append(f"{header}\n{window}")
                owners.append(number)
        self.window_doc = np.array(owners, dtype=np.int64)
        self.window_vectors = VectorCache(INDEX_DIR / f"wektory-{name}.npz").get(self.embedder, windows)

    def use_reranker(self, name: str | None) -> None:
        self.reranker = None
        _free_gpu()
        self.config.reranker = name
        if name is not None:
            self.reranker = Reranker(name, self.models_dir, self.device)

    def search(self, question: str, day: date, cohort: str | None = None, group: str | None = None,
               faculty: str | None = None) -> SearchResult:
        """`group`: grupa osób z profilu studiów (USOS) — gdy pytanie samo nie wskazuje grupy; `faculty`: wydział
        osoby pytającej (z pytania albo profilu) — dokumenty innych wydziałów schodzą niżej."""
        config, clock = self.config, Clock()
        expansions = self.glossary.expand(question) if config.glossary else []
        query = expanded_query(question, expansions)
        allowed = self.catalog.in_force(day, cohort)
        upcoming = self.catalog.upcoming(day)
        cohort_only = self.catalog.latest_cycle(day) & ~allowed if cohort is None else np.zeros_like(allowed)
        if self.narrow:
            asked = set(self.lemmatizer(question)) | set(re.findall(r"\b(?:\d+|[ivx]+)\b", question.lower()))
            for indices, words in self.narrow:
                if not asked & words:  # pytanie nie dotyczy tej grupy osób
                    allowed[indices] = upcoming[indices] = cohort_only[indices] = False
        pool = allowed | upcoming | cohort_only
        clock.lap("analiza")

        # Dokumenty innego wydziału (albo wszystkie wydziałowe, gdy wydział nie jest znany) mają osobne rankingi i małą
        # pulę kandydatów: kilkaset stron wydziałów o praktykach i dyplomowaniu spychało przepisy regulaminu studiów
        # poza pierwszą setkę BM25 i embeddingów („Czy mogę zmienić promotora?” bez § 48 ust. 6).
        foreign = (self.faculty_codes != "") & (self.faculty_codes != (faculty or "")) if config.groups \
            else np.zeros(len(pool), dtype=bool)
        rankings: dict[str, list[int]] = {}
        own_rankings: list[list[int]] = []
        if config.bm25:
            lexical = self.bm25.scores(self.lemmatizer(query))[self.entry_doc]
            rankings["bm25"] = _top(lexical, pool & ~foreign & (lexical > 0), config.depth)
            own_rankings.append(_top(lexical, pool & foreign & (lexical > 0), config.depth))
            clock.lap("bm25")
        if self.embedder is not None:
            window_scores = self.window_vectors @ self.embedder.queries([query])[0]
            doc_scores = np.full(len(self.docs), -1.0, dtype=np.float32)
            np.maximum.at(doc_scores, self.window_doc, window_scores)
            rankings["embeddingi"] = _top(doc_scores[self.entry_doc], pool & ~foreign, config.depth)
            own_rankings.append(_top(doc_scores[self.entry_doc], pool & foreign, config.depth))
            clock.lap("embeddingi")
        fused = rrf(rankings.values(), config.rrf_k)
        faculty_fused = rrf(own_rankings, config.rrf_k)[:FACULTY_CANDIDATES] if foreign.any() else []

        references = unit_references(question) if config.direct else []
        forced, suggested = self._resolve(references, pool)
        # Przepisy wskazane numerem bez nazwy dokumentu zawsze trafiają do rerankera, obok najlepszych z RRF.
        candidates = list(dict.fromkeys(index for index in suggested + fused if index not in forced))
        candidates = candidates[: config.candidates + len(suggested)]
        candidates += [index for index in faculty_fused if index not in forced and index not in candidates]
        scores: dict[int, float] = {}
        asked = (self.groups.asked(question) or ({group} if group else set())) if config.groups else set()
        rival_indices: list[int] = []
        if self.reranker is not None and candidates:
            passages = [self.passage(self.catalog.entries[index]) for index in candidates]
            scores = dict(zip(candidates, self.reranker.scores(query, passages).tolist()))
            candidates.sort(key=lambda index: -scores[index])
            if config.groups:
                rival_indices = self._rivals(candidates, scores, asked)
                demoted = self.groups.demoted(asked)
                adjusted = {index: scores[index] - (GROUP_PENALTY if self.entry_group[index] in demoted else 0.0)
                            - (FACULTY_PENALTY if self.entry_faculty[index] and self.entry_faculty[index] != faculty
                               else 0.0)
                            for index in candidates}
                candidates.sort(key=lambda index: -adjusted[index])
            clock.lap("reranker")

        ordered = forced + candidates
        places = {name: {index: place for place, index in enumerate(ranking, start=1)}
                  for name, ranking in rankings.items()}

        def hit(index: int, reason: str) -> Hit:
            return Hit(self.catalog.entries[index], scores.get(index, 0.0), reason,
                       {name: ranks[index] for name, ranks in places.items() if index in ranks}, bool(upcoming[index]))

        found, paired = self._with_counterparts(
            self._distinct([index for index in ordered if not cohort_only[index]]), allowed | upcoming, upcoming)
        found = found[: config.top_k]
        hits = [hit(index, "wskazany w pytaniu" if index in forced else
                    "inne brzmienie tego przepisu" if index in paired else "wyszukiwanie") for index in found]
        # Dopytanie o rocznik tylko, gdy przepis zależny od rocznika jest wśród najlepszych wyników: pytanie ogólne
        # (np. o zasady ustalania opłat) nie wymaga rocznika, choć tabela opłat bywa dalej na liście.
        cohort_hits = [hit(index, "zależny od rocznika") for index in ordered[: config.cohort_depth] if cohort_only[index]]
        context = self._context(hits, allowed | upcoming, upcoming)
        clock.lap("kontekst")
        best = max((scores[index] for index in found if index in scores), default=None)
        rivals = [hit for hit in hits if hit.entry.provision in {self.catalog.entries[i].provision for i in rival_indices}]
        return SearchResult(question, day, cohort, expansions, references, hits, context, cohort_hits, best,
                            clock.laps, sorted(asked), rivals, faculty)

    def _rivals(self, ranked: list[int], scores: dict[int, float], asked: set[str]) -> list[int]:
        """Przepisy Szkoły Doktorskiej wśród `RIVAL_TOP` pierwszych wyników, gdy najlepszy przepis dla studentów
        (też wśród pierwszych) jest od nich słabszy najwyżej o `RIVAL_MARGIN` — przy pytaniu bez wskazania grupy
        („Czy mogę zmienić promotora?”: oba regulaminy mają taki przepis)."""
        if asked:
            return []
        student = next((index for index in ranked[: RIVAL_TOP + 2] if self.entry_group[index] == STUDENTS), None)
        if student is None:
            return []
        return [index for index in ranked[:RIVAL_TOP] if self.entry_group[index] == DOCTORAL
                and scores[student] >= scores[index] - RIVAL_MARGIN]

    def passage(self, entry: Entry) -> str:
        """Tekst przepisu dla rerankera: najpierw treść, potem dokument, rozdział i oznaczenie. Z nagłówkiem na
        początku reranker przeceniał tytuł dokumentu (np. formularz z „Zasad pobierania opłat” przy pytaniu o zasady
        opłat); na pytaniach strojeniowych kolejność „treść, nagłówek” dała najwyższy MRR (0,915 wobec 0,903)."""
        return f"{entry.text}\n({self.catalog.header(entry)}, {entry.label})"

    def _resolve(self, references: list[UnitReference], pool: np.ndarray) -> tuple[list[int], list[int]]:
        """Przepisy wskazane numerem: gdy dokument jest znany, idą na początek wyników; inaczej ocenia je reranker."""
        forced: list[int] = []
        suggested: list[int] = []
        for reference in references:
            works = [reference.work] if reference.work else self.catalog.works
            for work in works:
                found = self._unit_entries(work, reference.unit, pool)
                (forced if reference.work else suggested).extend(i for i in found if i not in forced + suggested)
        return forced, suggested

    def _distinct(self, ordered: list[int]) -> list[int]:
        """Bez powtórzeń załączników: ten sam tekst bywa w regulaminie („zal3/…”) i w osobnym pliku („plik:…”).
        Zostaje miejsce pierwszego wyniku, ale z oznaczeniem z regulaminu."""
        result: list[int] = []
        by_text: dict[tuple[str, str], int] = {}
        for index in ordered:
            entry = self.catalog.entries[index]
            key = (entry.work, entry.text)
            if key in by_text:
                kept = self.catalog.entries[result[by_text[key]]]
                if kept.unit.startswith("plik:") or entry.unit.startswith("plik:"):
                    if kept.unit.startswith("plik:") and not entry.unit.startswith("plik:"):
                        result[by_text[key]] = index
                    continue
            by_text[key] = len(result)
            result.append(index)
        return result

    def _with_counterparts(self, ordered: list[int], pool: np.ndarray,
                           upcoming: np.ndarray) -> tuple[list[int], set[int]]:
        """Przy brzmieniu przyszłym — obecne brzmienie tego przepisu, i odwrotnie, zaraz za nim: pytanie „czy coś się
        zmieni” wymaga obu. Przy nowym tekście jednolitym tylko, gdy treść jest podobna (numer mógł dostać inny przepis).
        Zwraca kolejność wyników i zbiór dołączonych w ten sposób brzmień."""
        result: list[int] = []
        paired: set[int] = set()
        for index in ordered:
            if index in result:
                continue
            result.append(index)
            entry = self.catalog.entries[index]
            for other in self.catalog.by_unit.get((entry.work, entry.unit.replace("@po_zmianie", "")), []):
                counterpart = self.catalog.entries[other]
                if other in result or not pool[other] or upcoming[other] == upcoming[index]:
                    continue
                if "@po_zmianie" in entry.unit + counterpart.unit or similarity(entry.text, counterpart.text) >= 0.5:
                    result.append(other)
                    paired.add(other)
        return result, paired

    def _linked(self, entry: Entry, mask: np.ndarray) -> list[int]:
        """Przepisy, do których odsyła `entry` (rozwiązane odesłania wewnątrz korpusu)."""
        return [target for work, unit in self.refs.get(entry.provision, [])
                for target in self._unit_entries(work or entry.work, unit, mask)]

    def _unit_entries(self, work: str, unit: str, mask: np.ndarray) -> list[int]:
        return [index for index in self.catalog.by_parent.get((work, parent_of(unit)), [])
                if mask[index] and (self.catalog.entries[index].unit == unit
                                    or self.catalog.entries[index].unit.startswith(unit + "/"))]

    def _context(self, hits: list[Hit], allowed: np.ndarray, upcoming: np.ndarray) -> list[Hit]:
        """Pozostałe ustępy trafionych paragrafów i przepisy, do których trafione przepisy odsyłają (w limicie znaków).

        Przy przepisie obowiązującym dociągamy obowiązujące, przy przyszłym brzmieniu — przyszłe."""
        seen = {hit.entry.provision for hit in hits}
        budget = self.config.context_chars
        context: list[Hit] = []
        # Najpierw ustępy, do których odsyłają wyniki („Osoba, o której mowa w ust. 1, podlega…”): bez nich model
        # odnosił art. 325 ust. 2 (cudzoziemcy zatrudnieni w uczelni) do studenta. Poza budżetem kontekstu.
        for hit in hits:
            mask = allowed & (upcoming if hit.upcoming else ~upcoming)
            for unit in referenced_units(hit.entry):
                for index in self._unit_entries(hit.entry.work, unit, mask):
                    candidate = self.catalog.entries[index]
                    if candidate.provision not in seen and len(candidate.text) <= REQUIRED_CHARS:
                        seen.add(candidate.provision)
                        context.append(Hit(candidate, 0.0, f"odesłanie z: {hit.entry.label}",
                                           upcoming=bool(upcoming[index]), required=True))
        for hit in hits:
            entry = hit.entry
            mask = allowed & (upcoming if hit.upcoming else ~upcoming)
            linked = [(index, f"ten sam paragraf: {entry.label}")
                      for index in self.catalog.by_parent.get((entry.work, entry.parent), []) if mask[index]]
            linked += [(index, f"odesłanie z: {entry.label}") for index in self._linked(entry, mask)]
            for index, reason in linked:
                candidate = self.catalog.entries[index]
                if candidate.provision in seen or len(candidate.text) > budget:
                    continue
                seen.add(candidate.provision)
                budget -= len(candidate.text)
                context.append(Hit(candidate, 0.0, reason, upcoming=bool(upcoming[index])))
        return context

    def _doc_lemmas(self) -> list[list[str]]:
        """Lematy dokumentów wyszukiwania, zapisywane według skrótu treści (lematyzacja całości trwa kilka minut)."""
        path = INDEX_DIR / f"lematy-{LEMMA_MODEL}.json"
        cache: dict[str, list[str]] = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        texts = [f"{header}\n{text}" for header, text in self.docs]
        keys = [hashlib.sha1(text.encode("utf-8")).hexdigest() for text in texts]
        missing = [index for index, key in enumerate(keys) if key not in cache]
        if missing:
            for index, lemmas in zip(missing, self.lemmatizer.many(texts[index] for index in missing)):
                cache[keys[index]] = lemmas
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
        return [cache[key] for key in keys]


# Nazwa uczelni w pytaniu („Czy Politechnika Rzeszowska wydaje…”) niczego nie zawęża — cały korpus dotyczy PRz — a
# reranker woli wtedy przepisy z „Regulaminu … na Politechnice Rzeszowskiej” niż trafniejszy przepis ustawy.
_UNIVERSITY = re.compile(r"\s*\b(?:(?:na|w|przez|dla|od)\s+)?(?:Politechni\w+\s+Rzeszowsk\w+\b|PRz(?![\w-]))", re.IGNORECASE)


# Wyrazy, które nie wyróżniają grupy osób w tytule „TYLKO DLA …” (każdy student jest na jakimś semestrze i stopniu).
_COMMON_SCOPE = {"student", "studia", "studium", "semestr", "stopień", "pierwszy", "drugi", "stacjonarny",
                 "niestacjonarny", "wydział"}
_ORDINAL_ALIASES = {"szósty": {"6", "vi"}, "siódmy": {"7", "vii"}, "ósmy": {"8", "viii"}}


REQUIRED_CHARS = 3000  # dłuższy ustęp odsyłania trafia tylko jako zwykły kontekst
# „o której mowa w ust. 1”, „o których mowa w ust. 1 i 2” — ustęp tej samej jednostki; bez odesłań do innych aktów
# („w ust. 1 ustawy …”) i do ustępów innych artykułów („w art. 66 ust. 1” nie pasuje: „w” stoi przed „art.”).
_SAME_UNIT_REFERENCE = re.compile(
    r"o\s+któr\w+\s+mowa\s+w\s+ust\.\s*(\d+[a-z]?)((?:\s*(?:,|i|oraz|lub)\s*\d+[a-z]?)*)"
    r"(?![\w.]*\s*(?:pkt\s*\d+\w*\s*)?(?:ustaw|rozporządz|regulamin|zarządz|uchwał|statut|kodeks))", re.IGNORECASE)


def referenced_units(entry: Entry) -> list[str]:
    """Ustępy tej samej jednostki, do których odsyła przepis („Osoba, o której mowa w ust. 1, …” w art. 325 ust. 2
    → „art325/ust1”). Tylko przepisy podzielone na ustępy."""
    if "/ust" not in entry.unit:
        return []
    found = []
    for match in _SAME_UNIT_REFERENCE.finditer(entry.text):
        for number in [match.group(1), *re.findall(r"\d+[a-z]?", match.group(2) or "")]:
            unit = f"{entry.parent}/ust{number}"
            if unit != entry.unit and unit not in found:
                found.append(unit)
    return found


def expanded_query(question: str, expansions: list[str]) -> str:
    """Pytanie bez nazwy uczelni, z terminami ze słownika określeń potocznych: „… dziekankę? (urlop od zajęć, …)”."""
    return _UNIVERSITY.sub("", question).strip() + (f" ({', '.join(expansions)})" if expansions else "")


def rrf(rankings: Iterable[list[int]], k: int = 60) -> list[int]:
    """Reciprocal Rank Fusion: suma 1 / (k + miejsce) ze wszystkich rankingów."""
    scores: dict[int, float] = defaultdict(float)
    for ranking in rankings:
        for position, index in enumerate(ranking, start=1):
            scores[index] += 1 / (k + position)
    return sorted(scores, key=lambda index: -scores[index])


def split_windows(text: str, size: int) -> list[str]:
    """Okna do embeddingów: długi przepis dzielony na granicach zdań i wierszy na części do `size` znaków."""
    if len(text) <= size:
        return [text]
    windows, current = [], ""
    for piece in re.split(r"\n|(?<=[.;:])\s+", text):
        while len(piece) > size:
            windows += [current] if current else []
            windows.append(piece[:size])
            current, piece = "", piece[size:]
        if current and len(current) + 1 + len(piece) > size:
            windows.append(current)
            current = piece
        else:
            current = f"{current} {piece}".strip()
    if current:
        windows.append(current)
    return windows


def _top(scores: np.ndarray, mask: np.ndarray, depth: int) -> list[int]:
    indices = np.flatnonzero(mask)
    if len(indices) > depth:
        indices = indices[np.argpartition(-scores[indices], depth)[:depth]]
    return indices[np.argsort(-scores[indices], kind="stable")].tolist()


def _load_refs(db_path: Path) -> dict[int, list[tuple[str | None, str]]]:
    db = sqlite3.connect(db_path)
    rows = db.execute("SELECT provision, target_work, target_unit FROM refs "
                      "WHERE resolved = 1 AND (target_work IS NULL OR target_work != 'inny')").fetchall()
    db.close()
    refs: dict[int, list[tuple[str | None, str]]] = defaultdict(list)
    for provision, work, unit in rows:
        if (work, unit) not in refs[provision]:
            refs[provision].append((work, unit))
    return refs


def _free_gpu() -> None:
    gc.collect()
    try:
        import torch

        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    except ImportError:
        pass


class Clock:
    def __init__(self) -> None:
        self.laps: dict[str, float] = {}
        self._last = time.perf_counter()

    def lap(self, name: str) -> None:
        now = time.perf_counter()
        self.laps[name] = round(now - self._last, 3)
        self._last = now
