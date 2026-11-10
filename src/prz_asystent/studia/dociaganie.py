"""Dociąganie kart przedmiotów rocznika w tle: karty pożyczone z innego cyklu (osoby z cudzej strony KRK).

Odpowiedź z listą przedmiotów (karta osoby, lista semestru z koordynatorami) nie czeka na KRK: brakujące karty tej
listy trafiają do kolejki, a jeden wątek pobiera je po kolei (jedno zapytanie naraz, przerwa 1,5–4 s jak przy
pobieraniu hurtowym, najwyżej `PER_QUESTION` kart z jednego pytania). Następne pytanie dostaje już dane właściwe.

Hurtowo: `python -I -m prz_asystent.studia karty-rocznikow --wydzialy WMiFS WEiI --cykle 2025` (`run_borrowed`).
"""

from __future__ import annotations

import logging
import threading
from collections import deque
from collections.abc import Callable
from pathlib import Path

from .store import STUDIA_PATH, Studia, _connect, cycle_name, ensure_schema

log = logging.getLogger(__name__)

PER_QUESTION = 40
QUEUE_LIMIT = 400


class Backfill:
    """Kolejka (mk, cykl) do pobrania w jednym wątku tła. `client_factory` tworzy klienta KRK (nagłówek przeglądarki,
    przerwa między zapytaniami) — w testach atrapa."""

    def __init__(self, store: Studia, client_factory: Callable[[], object] | None = None) -> None:
        self.store = store
        self.client_factory = client_factory
        self._queue: deque[tuple[str, str, str | None]] = deque()
        self._known: set[tuple[str, str]] = set()
        self._lock = threading.Lock()
        self._worker: threading.Thread | None = None
        self.done = 0

    def add(self, keys: list[tuple[str, str, str | None]]) -> int:
        """Dopisanie kart (mk, cykl, format) z jednego pytania; zwraca liczbę nowych w kolejce."""
        added = 0
        with self._lock:
            for mk, cycle, card_format in keys[:PER_QUESTION]:
                if (mk, cycle) in self._known or len(self._queue) >= QUEUE_LIMIT or not mk.isdigit():
                    continue
                self._known.add((mk, cycle))
                self._queue.append((mk, cycle, card_format))
                added += 1
            if added and (self._worker is None or not self._worker.is_alive()):
                self._worker = threading.Thread(target=self._run, name="dociaganie-kart", daemon=True)
                self._worker.start()
        return added

    def pending(self) -> int:
        with self._lock:
            return len(self._queue)

    def _run(self) -> None:
        from .pobieranie import CARD_URL, KrkClient

        client = self.client_factory() if self.client_factory else KrkClient()
        try:
            while True:
                with self._lock:
                    if not self._queue:
                        return
                    mk, cycle, card_format = self._queue.popleft()
                try:
                    page = client.get(CARD_URL, params={"mk": mk, "format": card_format or "v1_html",
                                                        "C": cycle[:4]})
                    if self.store.store_page(mk, cycle, page, card_format):
                        self.done += 1
                except Exception as error:  # noqa: BLE001 — sieć: karta zostaje pożyczona, kolejka idzie dalej
                    log.warning("Dociąganie karty mk=%s (%s) nie powiodło się: %s", mk, cycle,
                                error.__class__.__name__)
        finally:
            close = getattr(client, "close", None)
            if close is not None:
                close()


def run_borrowed(faculties: list[str] | None, years: list[str] | None, limit: int | None = None,
                 path: Path = STUDIA_PATH, log_line: Callable[[str], None] = print) -> dict[str, int]:
    """Pobranie hurtowe stron kart rocznika dla par (mk, cykl) z kartą pożyczoną; po każdej stronie wiersz karty
    i prowadzący w magazynie od razu (bez przebudowy). Wznawialne: istniejące pliki są pomijane."""
    from . import pobieranie

    db = _connect(path, write=True)
    try:
        ensure_schema(db)
    finally:
        db.close()
    blocks = pobieranie.active_blocks(pobieranie.load_spis(), pobieranie.faculty_codes(faculties), years)
    plans = pobieranie.load_plans(blocks)
    jobs = pobieranie.borrowed_jobs(blocks, plans, years)
    store = Studia(path)
    changed = {"pobrane": 0, "osoby_inne": 0, "zadania": len(jobs)}

    def saved(job: pobieranie.CardJob, page: str) -> None:
        cycle = cycle_name(job.year)
        before = store._read_card(job.mk, cycle)
        if store.store_page(job.mk, cycle, page, job.card_format):
            after = store._read_card(job.mk, cycle)
            if before is not None and after is not None and (before.coordinator, before.teachers) != (
                    after.coordinator, after.teachers):
                changed["osoby_inne"] += 1

    client = pobieranie.KrkClient()
    try:
        fetched, skipped = pobieranie.download_cards(jobs, client, log=log_line, limit=limit, saved=saved)
    finally:
        client.close()
    changed["pobrane"], changed["pominiete"] = fetched, skipped
    return changed


def coverage(path: Path = STUDIA_PATH) -> list[tuple[str, int, int]]:
    """(cykl, karty własne, karty pożyczone) dla przedmiotów z planów."""
    db = _connect(path)
    try:
        return [tuple(row) for row in db.execute(
            "SELECT k.cykl, SUM(k.osoby_cykl = k.cykl), SUM(k.osoby_cykl != k.cykl) FROM karty k "
            "WHERE EXISTS (SELECT 1 FROM plan p WHERE p.mk = k.mk AND p.cykl = k.cykl) GROUP BY k.cykl ORDER BY k.cykl")]
    finally:
        db.close()


def differing_people(path: Path = STUDIA_PATH) -> tuple[int, int]:
    """(pary kart własnych tego samego przedmiotu w kolejnych cyklach, z nich z innymi osobami)."""
    db = _connect(path)
    try:
        rows = db.execute("SELECT mk, cykl, coalesce(koordynator, '') || '|' || coalesce(prowadzacy, '') FROM karty "
                          "WHERE osoby_cykl = cykl ORDER BY mk, cykl").fetchall()
    finally:
        db.close()
    pairs = differ = 0
    for (mk, _, people), (next_mk, _, next_people) in zip(rows, rows[1:]):
        if mk == next_mk:
            pairs += 1
            differ += people != next_people
    return pairs, differ


SECTION = "## Karty przedmiotów per rocznik"
COMMAND = ("python -I -m prz_asystent.studia karty-rocznikow --wydzialy WEiI WMT WCh WBIŚiA WBMiL WZ "
           "--cykle 2025 2024 2023 2026")


def report_section(path: Path = STUDIA_PATH) -> list[str]:
    """Sekcja raportu reports/studia.md: karty własne i pożyczone per cykl, różnice osób, polecenie dociągnięcia."""
    from . import pobieranie

    lines = [SECTION, "",
             "Karta własna rocznika: osoby (koordynator, prowadzący, konsultacje) ze strony KRK z `C=` tego rocznika. "
             "Pożyczona: strony rocznika jeszcze nie pobrano, osoby z karty innego cyklu (`karty.osoby_cykl`) — "
             "odpowiedź to zaznacza, a pytanie o osoby jednego przedmiotu pobiera stronę rocznika w locie.", "",
             "| Cykl | Karty własne | Karty pożyczone |", "|---|---|---|"]
    lines += [f"| {cycle} | {own} | {other} |" for cycle, own, other in coverage(path)]
    pairs, differ = differing_people(path)
    lines += ["", f"Pary kart własnych tego samego przedmiotu w kolejnych cyklach: {pairs}, z innymi osobami: {differ}.",
              "", "Do dociągnięcia (pary przedmiot–rocznik z kartą pożyczoną, według wydziałów):", "",
              "| Wydział | Do pobrania | W tym cykle |", "|---|---|---|"]
    spis = pobieranie.load_spis()
    for faculty in ("WMiFS", "WEiI", "WMT", "WCh", "WBIŚiA", "WBMiL", "WZ"):
        try:
            codes = pobieranie.faculty_codes([faculty])
        except SystemExit:  # wydziału nie ma w konfiguracji planów (np. magazyn testowy)
            continue
        blocks = pobieranie.active_blocks(spis, codes, None)
        jobs = pobieranie.borrowed_jobs(blocks, pobieranie.load_plans(blocks))
        years: dict[str, int] = {}
        for job in jobs:
            years[job.year] = years.get(job.year, 0) + 1
        lines.append(f"| {faculty} | {len(jobs)} | " + ", ".join(f"{year}: {count}" for year, count in
                                                             sorted(years.items(), reverse=True)) + " |")
    lines += ["", "Pobieranie w tle (nagłówek przeglądarki, przerwa 1,5–4 s, wznawialne; magazyn od razu, bez przebudowy):",
              "", f"```\n{COMMAND}\n```"]
    return lines


def update_report(report: Path = Path("reports/studia.md"), path: Path = STUDIA_PATH) -> None:
    """Sekcja kart per rocznik w raporcie magazynu (zastępuje poprzednią albo dopisuje na końcu)."""
    text = report.read_text(encoding="utf-8") if report.exists() else "# Magazyn studiów\n"
    head = text.split(SECTION, 1)[0].rstrip() + "\n\n"
    tail = ""
    if SECTION in text:
        rest = text.split(SECTION, 1)[1]
        following = rest.find("\n## ")
        tail = rest[following:].lstrip("\n") if following >= 0 else ""
    report.write_text(head + "\n".join(report_section(path)) + "\n" + (("\n" + tail) if tail else ""),
                      encoding="utf-8")
