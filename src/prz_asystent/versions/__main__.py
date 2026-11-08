"""Baza wersji przepisów: budowa, stan prawny na dzień i historia przepisu.

Uruchom z katalogu projektu:
  .venv\\Scripts\\python.exe -I -m prz_asystent.versions build
  .venv\\Scripts\\python.exe -I -m prz_asystent.versions stan regulamin-studiow 2024-05-01 "§ 54 ust. 3"
  .venv\\Scripts\\python.exe -I -m prz_asystent.versions historia regulamin-studiow "§ 54 ust. 3"
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import date
from pathlib import Path
from typing import Any

import yaml

from ..corpus import pdftext
from ..corpus.inventory import Document, load
from ..corpus.sync import CORPUS_DIR, HISTORY_START
from ..structure.documents import load_chunks, unit_id
from ..structure.lines import footnotes, margin_notes, prepare
from ..structure.parser import Chunk
from . import changes
from .store import DB_PATH, Store, compare, similarity, work_versions, write

# Poniżej tego podobieństwa uznajemy, że pod tym samym numerem stał inny przepis (zmiana numeracji).
_SAME_PROVISION = 0.5

REPORT_PATH = Path("reports/wersje.md")
MANUAL_PATH = CORPUS_DIR / "zmiany_reczne.yaml"  # zmiany z aktów zmieniających nanoszone ręcznie


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Baza wersji przepisów.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("build", help="zbuduj bazę z corpus/inventory.yaml i data/parsed")
    state = commands.add_parser("stan", help="stan prawny dzieła w danym dniu")
    state.add_argument("work")
    state.add_argument("day", type=date.fromisoformat)
    state.add_argument("unit", nargs="?", default="")
    history = commands.add_parser("historia", help="kolejne brzmienia przepisu")
    history.add_argument("work")
    history.add_argument("unit")
    args = parser.parse_args(argv)
    if args.command == "build":
        return build()
    if args.command == "stan":
        return show_state(Store(), args.work, args.day, args.unit)
    return show_history(Store(), args.work, args.unit)


def build() -> int:
    sources = yaml.safe_load((CORPUS_DIR / "sources.yaml").read_text(encoding="utf-8"))
    documents = load(CORPUS_DIR / "inventory.yaml")
    cache: dict[str, list[Chunk]] = {}

    def cached(document: Document) -> list[Chunk]:
        if document.id not in cache:
            cache[document.id] = load_chunks(document)
        return cache[document.id]

    def text_of(document: Document) -> str:
        pages = pdftext.extract_pages(Path(document.path))
        return "\n".join(line.text for line in prepare(pages, footnotes=document.source == "eli"))

    manual = yaml.safe_load(MANUAL_PATH.read_text(encoding="utf-8")) or {} if MANUAL_PATH.exists() else {}
    for unknown in sorted(set(manual) - {document.id for document in documents}):
        print(f"Zmiany ręczne: nieznany akt {unknown} ({MANUAL_PATH})")
    versions = {
        work_id: work_versions(work_id, work, [d for d in documents if d.work == work_id], cached,
                               work.get("history_start", HISTORY_START), text_of, manual)
        for work_id, work in sources["works"].items()
    }
    for work_id, work_result in versions.items():
        # Składanie brzmień z aktów zmieniających: porównanie z tekstami jednolitymi i zmiany do naniesienia ręcznie.
        for line in work_result.checks:
            print(f"Zgodność: {line}")
        for line in work_result.problems:
            print(f"Nie naniesiono: {work_id}: {line}")
    for document in documents:
        if document.role == "tekst_ujednolicony" and document.path:
            # Notki na marginesie mówią, od kiedy obowiązują brzmienia „po zmianie”.
            dates = changes.effective_dates(margin_notes(pdftext.extract_pages(Path(document.path))))
            rows = [row for row in versions[document.work].rows if row.document == document.id and row.status]
            for row in rows:
                row.effective = changes.date_for(row.unit, dates)
            dated = sum(row.effective is not None for row in rows)
            print(f"{document.id}: {dated} z {len(rows)} brzmień przed i po zmianie z datą wejścia w życie zmiany")
        elif document.role == "tekst_jednolity" and document.path:
            # Brzmienia „2.16) …” wchodzą w życie z dniem podanym w przypisie 16; wtedy brzmienie przed zmianą traci moc.
            # Ustęp dodany z przypisem o późniejszym wejściu w życie („2b.17) …”) też jest brzmieniem po zmianie.
            rows = [row for row in versions[document.work].rows if row.document == document.id and (row.status or row.note)]
            if not rows:
                continue
            notes = footnotes(pdftext.extract_pages(Path(document.path)))
            # Para brzmień dostaje datę z przypisu brzmienia po zmianie; przypis obecnego brzmienia mówi o dawnej zmianie.
            dates = {row.unit.replace("@po_zmianie", ""): changes.footnote_date(notes.get(row.note, ""), notes)
                     for row in rows if row.status == "po_zmianie" and row.note}
            for row in rows:
                if row.status:
                    row.effective = dates.get(row.unit.replace("@po_zmianie", ""))
                elif (day := changes.footnote_date(notes.get(row.note, ""), notes)) and row.valid_from and day > row.valid_from:
                    row.status, row.effective = "po_zmianie", day
            rows = [row for row in rows if row.status]
            dated = sum(row.effective is not None for row in rows)
            print(f"{document.id}: {dated} z {len(rows)} brzmień przed i po zmianie z datą z przypisu")
    db = write(DB_PATH, documents, versions)
    REPORT_PATH.parent.mkdir(exist_ok=True)
    REPORT_PATH.write_text(report(db, sources["works"]), encoding="utf-8")
    for work_id in sources["works"]:
        provisions, = db.execute("SELECT COUNT(*) FROM provisions WHERE work = ?", (work_id,)).fetchone()
        states, = db.execute("SELECT COUNT(*) FROM states WHERE work = ?", (work_id,)).fetchone()
        print(f"{work_id}: stany {states}, przepisy {provisions}")
    print(f"Baza: {DB_PATH}, raport: {REPORT_PATH}")
    return 0


def show_state(store: Store, work: str, day: date, unit: str) -> int:
    state = store.state(work, day)
    if state is None:
        print(f"Brak stanu prawnego „{work}” na {day}.")
        return 1
    print(f"{work}: stan na {day} (od {state['start']}{' do ' + state['end'] if state['end'] else ''})")
    print(f"Brzmienie z: {_document_name(store, state['source'])}")
    if state["approximate"]:
        print("UWAGA: brzmienie przybliżone, bez zmian wprowadzonych przez: " + ", ".join(json.loads(state["pending"])))
    rows = store.at(work, day, unit_id(unit) if unit else "")
    if not unit:
        print(f"Przepisów: {len(rows)}")
        return 0
    if not rows:
        print(f"Nie znaleziono „{unit}”.")
        return 1
    for row in rows:
        print(f"\n{row['label']} (strona {row['page']})")
        print(row["text"])
        for ref in store.refs(row["id"]):
            mark = "✔" if ref["resolved"] else "✘" if ref["resolved"] is not None else "→"
            note = f" — UWAGA: {ref['suspicious']}" if ref["suspicious"] else ""
            print(f"  {mark} odesłanie {ref['raw']} → {ref['target_work'] or 'ten akt'}: {ref['target_unit']}{note}")
    return 0


def show_history(store: Store, work: str, unit: str) -> int:
    rows = store.history(work, unit_id(unit))
    if not rows:
        print(f"Nie znaleziono „{unit}” w {work}.")
        return 1
    previous = None
    for index, row in enumerate(rows):
        period = f"{row['valid_from'] or '…'} – {row['valid_to'] or 'obecnie'}"
        future = " (brzmienie, które wejdzie w życie)" if row["status"] == "po_zmianie" else ""
        print(f"\n{period}{future}: {_document_name(store, row['document'])}")
        following = rows[index + 1]["text"] if index + 1 < len(rows) else None
        if following is not None and similarity(row["text"], following) < _SAME_PROVISION:
            # Pod tym numerem stał wtedy inny przepis; szukamy odpowiednika późniejszego brzmienia.
            match = store.counterpart(row["document"], following)
            if match is not None and match[1] >= _SAME_PROVISION:
                found, ratio = match
                print(f"  pod tym numerem był wtedy inny przepis; odpowiednik: {found['label']} "
                      f"(podobieństwo {ratio:.0%})")
                print(found["text"])
                previous = found["text"]
                continue
        print("  bez zmian" if row["text"] == previous else row["text"])
        previous = row["text"]
    return 0


def _document_name(store: Store, document_id: str | None) -> str:
    if document_id is None:
        return "—"
    row = store.db.execute("SELECT title, filename FROM documents WHERE id = ?", (document_id,)).fetchone()
    return f"{row['title']} ({row['filename']})" if row else document_id


def report(db: sqlite3.Connection, works: dict[str, Any]) -> str:
    db.row_factory = sqlite3.Row
    lines = ["# Wersje przepisów", "",
             "Raport generuje `python -m prz_asystent.versions build`; baza: `data/korpus.sqlite`.", "",
             "| Dokument | Stany prawne | w tym przybliżone | Przepisy | Odesłania rozwiązane | Podejrzane odesłania |"
             " Definicje | Przepisy zależne od rocznika |",
             "|---|---|---|---|---|---|---|---|"]
    sections: list[str] = []
    for work_id, work in works.items():
        states = db.execute("SELECT * FROM states WHERE work = ? ORDER BY start", (work_id,)).fetchall()
        approximate = sum(state["approximate"] for state in states)
        provisions, = db.execute("SELECT COUNT(*) FROM provisions WHERE work = ? AND kind = 'przepis'",
                                 (work_id,)).fetchone()
        total, resolved = db.execute(
            "SELECT COUNT(*), SUM(resolved) FROM refs JOIN provisions p ON p.id = refs.provision "
            "WHERE p.work = ? AND refs.resolved IS NOT NULL", (work_id,)).fetchone()
        suspicious = db.execute(
            "SELECT p.label, p.document, refs.raw, refs.suspicious FROM refs JOIN provisions p ON p.id = refs.provision "
            "WHERE p.work = ? AND refs.suspicious IS NOT NULL AND p.valid_to IS NULL", (work_id,)).fetchall()
        definitions, = db.execute("SELECT COUNT(DISTINCT term) FROM definitions WHERE work = ?", (work_id,)).fetchone()
        cohort, = db.execute("SELECT COUNT(*) FROM provisions WHERE work = ? AND cohort IS NOT NULL AND valid_to IS NULL",
                             (work_id,)).fetchone()
        share = f"{(resolved or 0) / total:.0%} z {total}" if total else "—"
        lines.append(f"| [{work['title']}](#{work_id}) | {len(states)} | {approximate} | {provisions} | {share} "
                     f"| {len(suspicious)} | {definitions} | {cohort} |")
        sections += ["", f'<a id="{work_id}"></a>', "", f"## {work['title']}", "",
                     "| Od | Do | Brzmienie z | Nieuwzględnione zmiany |", "|---|---|---|---|"]
        for state in states:
            pending = json.loads(state["pending"])
            shown = ", ".join(pending[:3]) + (f" i {len(pending) - 3} innych" if len(pending) > 3 else "")
            cycle = f" (cykl {state['cycle']})" if state["cycle"] else ""
            sections.append(f"| {state['start']} | {state['end'] or '—'} | `{state['source']}`{cycle} "
                            f"| {'⚠ ' + shown if state['approximate'] else '—'} |")
        sections += _comparisons(db, work_id, states)
        unresolved = db.execute(
            "SELECT p.label, refs.raw, refs.target_unit FROM refs JOIN provisions p ON p.id = refs.provision "
            "WHERE p.work = ? AND refs.resolved = 0 AND p.valid_to IS NULL LIMIT 8", (work_id,)).fetchall()
        if unresolved:
            sections += ["", "Nierozwiązane odesłania (obecne brzmienie, do 8):", ""]
            sections += [f"- {row['label']}: „{row['raw']}” → `{row['target_unit']}`" for row in unresolved]
        if suspicious:
            sections += ["", "Podejrzane odesłania (obecne brzmienie):", ""]
            sections += [f"- {row['label']}: „{row['raw']}” — {row['suspicious']}" for row in suspicious]
    return "\n".join(lines + sections) + "\n"


def _comparisons(db: sqlite3.Connection, work_id: str, states: list[sqlite3.Row]) -> list[str]:
    """Zmiany między kolejnymi tekstami źródłowymi dzieła, ustęp po ustępie."""
    sources: list[str] = []
    for state in states:
        if state["source"] and not state["cycle"] and (not sources or sources[-1] != state["source"]):
            sources.append(state["source"])
    if len(sources) < 2:
        return []
    lines = ["", "Zmiany między kolejnymi tekstami (ustęp po ustępie):", "",
             "| Z tekstu | Na tekst | Bez zmian | Zmienione | Przenumerowane | Dodane | Usunięte |",
             "|---|---|---|---|---|---|---|"]
    examples: list[str] = []
    for old, new in zip(sources, sources[1:]):
        result = compare(_texts(db, old), _texts(db, new))
        lines.append(f"| `{_short(old)}` | `{_short(new)}` | {result.unchanged} | {len(result.changed)} "
                     f"| {len(result.moved)} | {len(result.added)} | {len(result.removed)} |")
        examples += [f"{_short(new)}: {before} → {after}" for before, after in result.moved[:3]]
    if examples:
        lines += ["", "Przykłady zmian numeracji: " + "; ".join(examples) + "."]
    return lines


def _texts(db: sqlite3.Connection, document: str) -> dict[str, str]:
    rows = db.execute("SELECT unit, text FROM provisions WHERE document = ? AND kind = 'przepis' "
                      "AND status != 'po_zmianie'", (document,)).fetchall()
    # Treść samej uchwały („akt/…”) i części wstępne („czesc…”) nie należą do brzmienia regulacji.
    return {row["unit"]: row["text"] for row in rows if not row["unit"].startswith(("akt/", "czesc"))}


def _short(document: str) -> str:
    return document.split("/", 1)[-1][:40]


if __name__ == "__main__":
    sys.exit(main())
