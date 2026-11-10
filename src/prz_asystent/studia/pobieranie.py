"""Jednorazowe pobranie stron planów i kart przedmiotów z KRK do data/raw/krk (bez okresowego odświeżania).

- plany: data/raw/krk/plany/<rok>/<S>.html — bloki (specjalności) roczników, które teraz studiują (cykle aktywne
  z corpus/plan-dokumentow.yaml), bez stron-aliasów wydziałów;
- karty: data/raw/krk/karty/<rok>/<mk>.html — deduplikacja między cyklami: karta przedmiotu (mk) ze starszego cyklu,
  którego wiersze planu mają te same parametry (nazwa, godziny W/C/L/P, ECTS, egzamin) co w nowszym cyklu, to ta sama
  karta — nie pobieramy jej drugi raz (`card_sources`);
- kolejność kart: najpierw przedmioty z semestrów realizowanych w bieżącym roku akademickim, potem z poprzedniego roku,
  na końcu pozostałe.

Tempo: jedno zapytanie naraz, losowa przerwa (domyślnie 1,5–4 s). Pliki już pobrane są pomijane, więc pobieranie da się
przerwać i wznowić, także po jednym wydziale. Nagłówek User-Agent przeglądarki (zmienna KRK_USER_AGENT go zmienia).
"""

from __future__ import annotations

import os
import random
import time
from collections import defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import httpx
import yaml

from .krk import BASE, SPIS_DIR, Plan, plan_rows, programme_name

BROWSER_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0.0.0 "
              "Safari/537.36")
CARD_URL = "https://krk.prz.edu.pl/karta.pl"
PLANS_DIR = SPIS_DIR / "plany"
CARDS_DIR = SPIS_DIR / "karty"
OUTCOMES_DIR = SPIS_DIR / "efekty"
PLAN_CONFIG = Path("corpus/plan-dokumentow.yaml")
DEFAULT_ACTIVE = {"pierwszego stopnia": {"2023", "2024", "2025", "2026"}, "drugiego stopnia": {"2025", "2026"}}
_RETRY = {429, 500, 502, 503, 504}


def _configured_agent() -> str:
    """KRK_USER_AGENT z .env (ustawienia aplikacji), gdy nie ma go w zmiennych środowiska."""
    try:
        from ..config import Settings

        return Settings().krk_user_agent
    except Exception:  # bez .env albo z błędnym .env — nagłówek przeglądarki
        return ""


class KrkClient:
    """Klient KRK: losowa przerwa przed każdym zapytaniem, ponowienia przy błędach przejściowych."""

    def __init__(self, delay: tuple[float, float] = (1.5, 4.0), user_agent: str | None = None, timeout_s: float = 30.0,
                 attempts: int = 3, sleep: Callable[[float], None] = time.sleep,
                 transport: httpx.BaseTransport | None = None) -> None:
        agent = user_agent or os.environ.get("KRK_USER_AGENT") or _configured_agent() or BROWSER_UA
        self._client = httpx.Client(headers={"User-Agent": agent, "Accept-Language": "pl-PL,pl;q=0.9"},
                                    timeout=timeout_s, follow_redirects=True, transport=transport)
        self.delay, self.attempts, self._sleep = delay, attempts, sleep
        self._last = 0.0

    def get(self, url: str, params: dict[str, str] | None = None) -> str:
        for attempt in range(1, self.attempts + 1):
            wait = random.uniform(*self.delay) - (time.monotonic() - self._last)
            if wait > 0 and self.delay[1] > 0:
                self._sleep(wait)
            self._last = time.monotonic()
            try:
                response = self._client.get(url, params=params)
            except httpx.TransportError:
                if attempt == self.attempts:
                    raise
                continue
            if response.status_code in _RETRY and attempt < self.attempts:
                self._sleep(5.0 * attempt)
                continue
            response.raise_for_status()
            return response.text
        raise AssertionError("pętla zawsze kończy się zwrotem albo wyjątkiem")

    def close(self) -> None:
        self._client.close()


def config(path: Path = PLAN_CONFIG) -> tuple[dict[str, set[str]], dict[str, str]]:
    """Cykle aktywne (stopień → lata rozpoczęcia) i aliasy wydziałów w KRK z planu rozbudowy."""
    data = yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else {}
    active = {level: set(map(str, years)) for level, years in (data.get("cykle_aktywne") or {}).items()}
    return active or DEFAULT_ACTIVE, dict(data.get("krk_aliasy") or {})


def faculty_codes(names: Iterable[str] | None, path: Path = PLAN_CONFIG) -> list[str] | None:
    """Kody wydziałów w KRK z kodów albo skrótów („WCh WMT WBIŚiA” → C K B); wielkość liter bez znaczenia."""
    if names is None:
        return None
    data = yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else {}
    short = {str(item["skrot"]).lower(): str(item["krk"]) for item in (data.get("wydzialy") or [])}
    codes = []
    for name in names:
        code = short.get(name.lower(), name.upper() if len(name) == 1 else None)
        if code is None:
            raise SystemExit(f"Nieznany wydział: {name} (kody KRK: B C E F K M Z albo skróty: "
                             f"{', '.join(item['skrot'] for item in data.get('wydzialy') or [])})")
        codes.append(code)
    return codes


@dataclass(frozen=True)
class BlockRef:
    """Blok (specjalność) w cyklu: klucz strony planu w KRK i opis ze spisu."""

    year: str
    W: str
    K: str
    S: str
    programme: str
    level: str | None
    form: str | None
    name: str

    @property
    def path(self) -> Path:
        return PLANS_DIR / self.year / f"{self.S}.html"

    @property
    def params(self) -> dict[str, str]:
        return {"lng": "PL", "W": self.W, "K": self.K, "KW": "", "TK": "html", "S": self.S, "P": "", "C": self.year,
                "erasmus": "", "O": ""}

    @property
    def url(self) -> str:
        return f"{BASE}?" + "&".join(f"{key}={value}" for key, value in self.params.items())

    @property
    def outcomes_path(self) -> Path:
        return OUTCOMES_DIR / self.year / f"{self.S}.html"

    @property
    def outcomes_params(self) -> dict[str, str]:
        """Strona „Efekty uczenia się” bloku (link EFK=T przy bloku na stronie kierunku)."""
        return {"lng": "PL", "W": self.W, "K": self.K, "S": self.S, "P": "", "KW": "", "TK": "html", "EFK": "T",
                "C": self.year, "erasmus": "", "O": ""}


def load_spis(directory: Path = SPIS_DIR) -> dict[str, dict]:
    import json

    return {path.stem.removeprefix("spis-"): json.loads(path.read_text(encoding="utf-8"))
            for path in sorted(directory.glob("spis-*.json"))}


def active_blocks(spis: dict[str, dict], faculties: Iterable[str] | None = None,
                  years: Iterable[str] | None = None, plan_config: Path = PLAN_CONFIG) -> list[BlockRef]:
    """Bloki roczników, które teraz studiują (stopień aktywny w danym cyklu), bez stron-aliasów wydziałów."""
    active, aliases = config(plan_config)
    wanted = set(faculties or ())
    chosen = set(years or ())
    found: list[BlockRef] = []
    for year, data in sorted(spis.items(), reverse=True):
        if chosen and year not in chosen:
            continue
        seen: set[str] = set()
        for programme in data["wydzialy"]:
            if programme["W"] in aliases or (wanted and programme["W"] not in wanted):
                continue
            for block in programme["bloki"]:
                if block["S"] in seen or year not in active.get(block.get("stopien") or "", set()):
                    continue
                seen.add(block["S"])
                found.append(BlockRef(year, programme["W"], programme["K"], block["S"],
                                      programme_name(programme["kierunek"]),
                                      block.get("stopien"), block.get("forma"), block["blok"]))
    return found


def download_plans(blocks: list[BlockRef], client: KrkClient, log: Callable[[str], None] = print) -> tuple[int, int]:
    fetched = skipped = 0
    for number, block in enumerate(blocks, 1):
        if block.path.exists():
            skipped += 1
            continue
        page = client.get(BASE, params=block.params)
        block.path.parent.mkdir(parents=True, exist_ok=True)
        block.path.write_text(page, encoding="utf-8")
        fetched += 1
        log(f"plan {number}/{len(blocks)}: {block.year} {block.W}{block.K} S={block.S} {block.programme} — "
            f"{block.name}")
    return fetched, skipped


def download_outcomes(blocks: list[BlockRef], client: KrkClient, log: Callable[[str], None] = print,
                      limit: int | None = None) -> tuple[int, int]:
    """Efekty kierunkowe: jedna strona na blok i cykl (data/raw/krk/efekty/<rok>/<S>.html)."""
    fetched = skipped = 0
    for number, block in enumerate(blocks, 1):
        if block.outcomes_path.exists():
            skipped += 1
            continue
        if limit is not None and fetched >= limit:
            break
        page = client.get(BASE, params=block.outcomes_params)
        block.outcomes_path.parent.mkdir(parents=True, exist_ok=True)
        block.outcomes_path.write_text(page, encoding="utf-8")
        fetched += 1
        log(f"efekty {number}/{len(blocks)}: {block.year} {block.W}{block.K} S={block.S} {block.programme} — "
            f"{block.name}")
    return fetched, skipped


def load_plans(blocks: Iterable[BlockRef]) -> dict[BlockRef, Plan]:
    return {block: plan_rows(block.path.read_text(encoding="utf-8")) for block in blocks if block.path.exists()}


def card_path(mk: str, year: str) -> Path:
    return CARDS_DIR / year / f"{mk}.html"


def card_sources(plans: dict[BlockRef, Plan]) -> dict[tuple[str, str], str]:
    """(mk, cykl) → cykl, z którego bierzemy kartę. Wiersze przedmiotu (nazwa, W/C/L/P, ECTS, egzamin) takie same jak
    w najbliższym nowszym cyklu z tym przedmiotem — ta sama karta, co tam."""
    signatures: dict[tuple[str, str], set] = defaultdict(set)
    for block, plan in plans.items():
        for row in plan.rows:
            if row.mk:
                signatures[(row.mk, block.year)].add(row.signature())
    years_of: dict[str, list[str]] = defaultdict(list)
    for mk, year in signatures:
        years_of[mk].append(year)
    sources: dict[tuple[str, str], str] = {}
    for mk, years in years_of.items():
        newer: str | None = None
        for year in sorted(years, reverse=True):
            same = newer is not None and signatures[(mk, year)] == signatures[(mk, newer)]
            sources[(mk, year)] = sources[(mk, newer)] if same and newer else year
            newer = year
    return sources


def nearest_page(mk: str, year: str, years: Iterable[str], source: str | None = None) -> str | None:
    """Rok strony karty dla (mk, rok): własna, gdy jest plik; bez niej — źródło z deduplikacji planu, potem najbliższy
    nowszy, potem najbliższy starszy rok z plikiem. None — żadnej strony tego przedmiotu."""
    if card_path(mk, year).exists():
        return year
    ordered = sorted(set(years) - {year}, key=lambda other: (int(other) < int(year), abs(int(other) - int(year))))
    for other in ([source] if source and source != year else []) + ordered:
        if card_path(mk, other).exists():
            return other
    return None


def borrowed_jobs(blocks: list[BlockRef], plans: dict[BlockRef, Plan], years: Iterable[str] | None = None,
                  today: date | None = None) -> list[CardJob]:
    """Karty rocznika, które magazyn ma dziś z cudzej strony (pliku strony tego rocznika brak): (mk, rok bloku),
    w kolejności jak `card_jobs` (semestry bieżącego roku akademickiego, potem poprzedniego)."""
    current = academic_year(today)
    wanted_years = {str(year) for year in years} if years else None
    wanted: dict[tuple[str, str], dict] = {}
    for block in blocks:
        plan = plans.get(block)
        if plan is None or (wanted_years is not None and block.year not in wanted_years):
            continue
        for row in plan.rows:
            if not row.mk or not row.mk.isdigit() or card_path(row.mk, block.year).exists():
                continue
            entry = wanted.setdefault((row.mk, block.year), {"priority": 2, "format": None, "programmes": set()})
            entry["priority"] = min(entry["priority"], semester_priority(block.year, [row.semester], current))
            entry["programmes"].add(block.W + block.K)
            entry["format"] = entry["format"] or row.card_format or "v1_html"
    jobs = [CardJob(mk, year, entry["format"], entry["priority"], tuple(sorted(entry["programmes"])))
            for (mk, year), entry in wanted.items()]
    return sorted(jobs, key=lambda job: (job.priority, -int(job.year), int(job.mk)))


def academic_year(today: date | None = None) -> int:
    """Rok rozpoczęcia bieżącego roku akademickiego (od września)."""
    today = today or date.today()
    return today.year if today.month >= 9 else today.year - 1


def semester_priority(year: str, semesters: Iterable[int], current: int) -> int:
    """0 — przedmiot z semestru realizowanego w bieżącym roku akademickim, 1 — z poprzedniego roku, 2 — pozostałe."""
    study_year = current - int(year) + 1
    now = {2 * study_year - 1, 2 * study_year}
    before = {2 * study_year - 3, 2 * study_year - 2}
    semesters = set(semesters)
    return 0 if semesters & now else 1 if semesters & before else 2


@dataclass(frozen=True)
class CardJob:
    mk: str
    year: str  # cykl, z którego pobieramy kartę (po deduplikacji)
    card_format: str
    priority: int
    programmes: tuple[str, ...]

    @property
    def path(self) -> Path:
        return card_path(self.mk, self.year)


def card_jobs(blocks: list[BlockRef], plans: dict[BlockRef, Plan], today: date | None = None) -> list[CardJob]:
    """Karty do pobrania dla wskazanych bloków (z deduplikacją po cyklach), w kolejności priorytetu."""
    sources = card_sources(plans)
    current = academic_year(today)
    wanted: dict[tuple[str, str], dict] = {}
    for block in blocks:
        plan = plans.get(block)
        if plan is None:
            continue
        for row in plan.rows:
            if not row.mk:
                continue
            source = sources.get((row.mk, block.year), block.year)
            entry = wanted.setdefault((row.mk, source), {"priority": 2, "format": None, "programmes": set()})
            entry["priority"] = min(entry["priority"], semester_priority(block.year, [row.semester], current))
            entry["programmes"].add(block.W + block.K)
            if source == block.year or entry["format"] is None:
                entry["format"] = row.card_format or "v1_html"
    jobs = [CardJob(mk, year, entry["format"], entry["priority"], tuple(sorted(entry["programmes"])))
            for (mk, year), entry in wanted.items()]
    return sorted(jobs, key=lambda job: (job.priority, -int(job.year), int(job.mk)))


def download_cards(jobs: list[CardJob], client: KrkClient, log: Callable[[str], None] = print,
                   limit: int | None = None, saved: Callable[[CardJob, str], None] | None = None) -> tuple[int, int]:
    """Pobranie kart (pomijanie istniejących plików — wznawialne). `saved(zadanie, strona)`: po każdym pliku (np.
    zapis karty własnej rocznika w magazynie od razu, bez przebudowy)."""
    fetched = skipped = 0
    for number, job in enumerate(jobs, 1):
        if job.path.exists():
            skipped += 1
            continue
        if limit is not None and fetched >= limit:
            break
        page = client.get(CARD_URL, params={"mk": job.mk, "format": job.card_format, "C": job.year})
        job.path.parent.mkdir(parents=True, exist_ok=True)
        job.path.write_text(page, encoding="utf-8")
        fetched += 1
        if saved is not None:
            saved(job, page)
        log(f"karta {number}/{len(jobs)}: mk={job.mk} cykl {job.year} (priorytet {job.priority}, "
            f"{', '.join(job.programmes)})")
    return fetched, skipped
