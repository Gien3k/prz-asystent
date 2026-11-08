"""Wykrywa nowe akty: pliki na stronach BIP i zmiany ustaw w ELI, których nie ma w spisie korpusu.

Nowe pozycje trafiają do corpus/do_weryfikacji.yaml ze statusem „do weryfikacji” — nic nie jest pobierane ani
dopisywane do bazy. Po przejrzeniu: w razie potrzeby reguły w sources.yaml albo overrides.yaml, potem
`corpus.sync`, `structure parse`, `versions build` i ewaluacja (README, „Aktualizacja korpusu”).

Uruchom z katalogu projektu (np. raz w tygodniu z harmonogramu zadań):
  .venv\\Scripts\\python.exe -I -m prz_asystent.corpus.watch
  .venv\\Scripts\\python.exe -I -m prz_asystent.corpus.watch --kod-wyjscia   # kod 2, gdy są nowe akty
"""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path
from typing import Any

import yaml

from . import acts, bip, eli, inventory
from .http import PoliteClient
from .sync import CORPUS_DIR, _work_for

QUEUE_PATH = CORPUS_DIR / "do_weryfikacji.yaml"
_HEADER = ("# Akty wykryte przez `python -m prz_asystent.corpus.watch`, których nie ma jeszcze w korpusie.\n"
           "# Po przejrzeniu zmień status na „dodany” albo „pominięty” (z krótkim uzasadnieniem w polu uwagi).\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Wykrywa nowe akty na BIP i w ELI, których nie ma w korpusie.")
    parser.add_argument("--kod-wyjscia", action="store_true", help="zakończ z kodem 2, gdy wykryto nowe akty")
    args = parser.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")

    sources = yaml.safe_load((CORPUS_DIR / "sources.yaml").read_text(encoding="utf-8"))
    documents = inventory.load(CORPUS_DIR / "inventory.yaml")
    queue = load_queue(QUEUE_PATH)
    client = PoliteClient()
    try:
        found = [entry for page in sources["bip_pages"] for entry in bip_news(client, page, documents)]
        found += [entry for act in sources["eli_acts"] for entry in eli_news(client, act, documents)]
    finally:
        client.close()

    new = merge(queue, found, date.today())
    save_queue(QUEUE_PATH, queue)
    for entry in new:
        print(f"NOWY: {entry['dzielo'] or '?'} — {entry['opis']} ({entry['zrodlo']})")
    waiting = sum(1 for entry in queue if entry["status"] == "do weryfikacji")
    print(f"Nowych aktów: {len(new)}; do weryfikacji razem: {waiting} → {QUEUE_PATH}")
    return 2 if args.kod_wyjscia and new else 0


def bip_news(client: PoliteClient, page: dict[str, Any], documents: list[inventory.Document]) -> list[dict[str, Any]]:
    """Pliki ze strony BIP (albo strony uczelni dla studentów), których nie ma w spisie (ten sam plik bywa na
    kilku stronach — porównujemy nazwy)."""
    if page.get("content"):
        return []  # liczy się treść strony (odświeżana przy każdym sync), pliki obok to menu boczne
    known = {document.filename for document in documents if document.filename}
    news = []
    url = bip.page_url(page)
    for file in bip.page_files(client, {key: value for key, value in page.items() if key != "archived"}):
        work = _work_for(page, file.filename)
        if file.filename in known or work is None:
            continue
        info = acts.parse_title(file.labels, file.filename)
        news.append({"klucz": f"bip:{file.filename}", "dzielo": None if work == "nieprzypisane" else work,
                     "rodzaj": acts.role_for(info), "opis": " | ".join(file.labels) or file.filename,
                     "zrodlo": url})
    return news


def eli_news(client: PoliteClient, entry: dict[str, Any], documents: list[inventory.Document]) -> list[dict[str, Any]]:
    """Teksty jednolite i akty zmieniające ustawę (rozporządzenie) z API ELI Sejmu, których nie ma w spisie,
    oraz nowszy tekst ujednolicony Kancelarii Sejmu."""
    work, base_eli = entry["work"], entry["eli"]
    known = {document.origin for document in documents if document.work == work}
    base = eli.act(client, base_eli)
    news = []
    for kind, role in (("Inf. o tekście jednolitym", "tekst_jednolity"), ("Akty zmieniające", "zmiana")):
        for reference in eli.references(base, kind):
            if reference["id"] not in known:
                when = f", wchodzi w życie {reference['date']}" if reference.get("date") else ""
                news.append({"klucz": f"eli:{reference['id']}", "dzielo": work, "rodzaj": role,
                             "opis": f"{reference['id']}{when}", "zrodlo": f"{eli.ELI_API}/acts/{reference['id']}"})
    unified = next((d for d in documents if d.work == work and d.role == "tekst_ujednolicony"), None)
    # `changeDate` zmienia się też przy samych metadanych; liczy się tylko, gdy akt ma plik tekstu ujednoliconego.
    changed = (base.get("changeDate") or "")[:10] if eli.text_file(base, eli.UNIFIED) else ""
    if changed and (unified is None or unified.label_valid_from is None
                    or changed > unified.label_valid_from.isoformat()):
        news.append({"klucz": f"eli:{base_eli}:U:{changed}", "dzielo": work, "rodzaj": "tekst_ujednolicony",
                     "opis": f"nowszy tekst ujednolicony {base_eli}, stan na {changed}",
                     "zrodlo": f"{eli.ELI_API}/acts/{base_eli}"})
    return news


def merge(queue: list[dict[str, Any]], found: list[dict[str, Any]], today: date) -> list[dict[str, Any]]:
    """Dopisuje do kolejki pozycje, których w niej nie ma; zwraca dopisane."""
    keys = {entry["klucz"] for entry in queue}
    new = []
    for entry in found:
        if entry["klucz"] in keys:
            continue
        keys.add(entry["klucz"])
        entry = {**entry, "wykryto": today.isoformat(), "status": "do weryfikacji"}
        queue.append(entry)
        new.append(entry)
    return new


def load_queue(path: Path) -> list[dict[str, Any]]:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or [] if path.exists() else []


def save_queue(path: Path, queue: list[dict[str, Any]]) -> None:
    path.write_text(_HEADER + yaml.safe_dump(queue, allow_unicode=True, sort_keys=False, width=120), encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
