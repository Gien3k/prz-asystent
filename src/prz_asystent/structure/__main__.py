"""Parsowanie struktury dokumentów korpusu i podgląd przepisów.

Uruchom z katalogu projektu:
  .venv\\Scripts\\python.exe -I -m prz_asystent.structure parse
  .venv\\Scripts\\python.exe -I -m prz_asystent.structure show zal_do_uch_28_2026 "§ 54 ust. 3"
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Any

from ..corpus.inventory import Document, load
from .documents import PARSED_DIR, parse_document, unit_id
from .parser import Chunk, ParsedText, Unit, walk

INVENTORY = Path("corpus/inventory.yaml")
REPORT_PATH = Path("reports/struktura.md")
# Dokumenty z pełnym tekstem regulacji; akty zmieniające czytamy osobno w Etapie 4.
TEXT_ROLES = {"tekst_jednolity", "tekst", "akt_bazowy", "zalacznik", "tekst_ujednolicony"}


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Struktura dokumentów korpusu.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("parse", help="przetwórz wszystkie dokumenty z pełnym tekstem")
    show = commands.add_parser("show", help="pokaż przepis z dokumentu")
    show.add_argument("document", help="id dokumentu albo jego jednoznaczny fragment")
    show.add_argument("unit", help="np. „§ 54 ust. 3”, „art. 75 ust. 4”, „zal13 § 2”")
    args = parser.parse_args(argv)

    documents = [d for d in load(INVENTORY) if d.role in TEXT_ROLES and d.path and d.text_layer]
    if args.command == "parse":
        return parse_all(documents)
    return show_unit(documents, args.document, args.unit)


def parse_all(documents: list[Document]) -> int:
    rows = ["| Dokument | Rola | Części | § / art. | Fragmenty | Pokrycie | Ostrzeżenia |", "|---|---|---|---|---|---|---|"]
    details: list[str] = []
    for document in documents:
        parsed, parsed_chunks = parse_document(document)
        target = PARSED_DIR / f"{document.id}.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(_to_json(document, parsed, parsed_chunks), ensure_ascii=False, indent=1),
                          encoding="utf-8")
        tops = [_tops_summary(segment.id, segment.root) for segment in parsed.segments]
        body = sum(segment.body_chars for segment in parsed.segments)
        covered = sum(len(chunk.text) for chunk in parsed_chunks)
        coverage = f"{min(covered / body, 1):.1%}" if body else "—"
        parts = ", ".join(segment.id or "tekst" for segment in parsed.segments)
        rows.append(f"| `{document.id}` | {document.role} | {parts} | {'; '.join(t for t in tops if t)} "
                    f"| {len(parsed_chunks)} | {coverage} | {len(parsed.warnings)} |")
        if parsed.warnings:
            details += [f"- `{document.id}`: {warning}" for warning in parsed.warnings]
        print(f"{document.id}: części {len(parsed.segments)}, fragmenty {len(parsed_chunks)}, "
              f"ostrzeżenia {len(parsed.warnings)}")
    report = ["# Struktura dokumentów", "",
              "Raport generuje `python -m prz_asystent.structure parse`; wynik: `data/parsed/`.", "", *rows]
    if details:
        report += ["", "## Ostrzeżenia", "", *details]
    REPORT_PATH.parent.mkdir(exist_ok=True)
    REPORT_PATH.write_text("\n".join(report) + "\n", encoding="utf-8")
    print(f"Raport: {REPORT_PATH}")
    return 0


def show_unit(documents: list[Document], query: str, unit: str) -> int:
    matching = [d for d in documents if query in d.id]
    if len(matching) != 1:
        print(f"Pasujących dokumentów: {len(matching)}; podaj dokładniejszy fragment id.")
        for document in matching[:10]:
            print(f"  {document.id}")
        return 1
    document = matching[0]
    _, parsed_chunks = parse_document(document)
    wanted = unit_id(unit)
    found = [c for c in parsed_chunks if c.id == wanted] or [c for c in parsed_chunks if c.id.startswith(wanted + "/")]
    if not found:
        print(f"Nie znaleziono „{unit}” (szukano id „{wanted}”) w {document.id}.")
        return 1
    for chunk in found:
        print(f"{document.id} — {chunk.unit} (strona {chunk.page})")
        if chunk.path:
            print("  " + " › ".join(chunk.path))
        print(chunk.text + "\n")
    return 0


def _tops_summary(segment_id: str, root: Unit) -> str:
    tops = [u for u in walk(root) if u.kind in {"paragraf", "artykul"}]
    if not tops:
        return ""
    sign = "§" if tops[0].kind == "paragraf" else "art."
    name = f"{segment_id}: " if segment_id else ""
    return f"{name}{len(tops)} ({sign} {tops[0].number}–{tops[-1].number})"


def _to_json(document: Document, parsed: ParsedText, parsed_chunks: list[Chunk]) -> dict[str, Any]:
    return {
        "document": document.id,
        "work": document.work,
        "role": document.role,
        "warnings": parsed.warnings,
        "segments": [
            {"id": s.id, "heading": s.heading, "page": s.page, "preamble": s.preamble, "tree": asdict(s.root)}
            for s in parsed.segments
        ],
        "chunks": [asdict(chunk) for chunk in parsed_chunks],
    }


if __name__ == "__main__":
    sys.exit(main())
