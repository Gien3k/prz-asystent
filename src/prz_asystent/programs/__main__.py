"""Programy studiów z uchwał Senatu (corpus/programy.yaml) — osobny magazyn, poza indeksem wyszukiwania przepisów.

Uruchom z katalogu projektu:
  .venv\\Scripts\\python.exe -I -m prz_asystent.programs pobierz   # uchwały i załączniki do data/raw/programy
  .venv\\Scripts\\python.exe -I -m prz_asystent.programs buduj     # tabele programs i courses, raport reports/programy.md
  .venv\\Scripts\\python.exe -I -m prz_asystent.programs pokaz informatyka "pierwszego stopnia" stacjonarne
  .venv\\Scripts\\python.exe -I -m prz_asystent.programs spis-krk [2026 …]  # spis KRK do data/raw/krk/spis-<rok>.json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import yaml

from ..corpus import bip, pdftext
from ..corpus.http import PoliteClient
from ..studia.store import CourseRow, ProgramRow, key
from .parse import ELECTIVE, Program, parse_program

CONFIG_PATH = Path("corpus/programy.yaml")
RAW_DIR = Path("data/raw/programy")
REPORT_PATH = Path("reports/programy.md")
OUTPUT_PATH = Path("data/raw/programy/programy.json")
MIN_TEXT = 1000  # mniej znaków w całym pliku — skan bez warstwy tekstowej


def main(argv: list[str] | None = None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Programy studiów z uchwał Senatu.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("pobierz", help="pobierz uchwały i załączniki z BIP")
    commands.add_parser("buduj", help="przetwórz programy z uchwał: data/raw/programy/programy.json i raport")
    args = parser.parse_args(argv)
    config = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))
    if args.command == "pobierz":
        return download(config)
    return build(config)


def _folder(session: dict) -> Path:
    return RAW_DIR / session["path"].rstrip("/").rsplit("/", 1)[-1]


def _belongs(filename: str, number: int) -> bool:
    return re.search(rf"(?:^|_)nr_{number}_\d{{4}}", filename) is not None


def download(config: dict) -> int:
    client = PoliteClient()
    try:
        for session in config["posiedzenia"]:
            files = bip.page_files(client, {"path": session["path"]})
            for file in files:
                if not any(_belongs(file.filename, number) for number in session["uchwaly"]):
                    continue
                local = _folder(session) / file.filename
                if not local.exists():
                    local.parent.mkdir(parents=True, exist_ok=True)
                    local.write_bytes(client.get(file.url).content)
                print(f"{local.as_posix()} ({local.stat().st_size // 1024} KB)")
    finally:
        client.close()
    return 0


_RESOLUTION = re.compile(r"UCHWAŁA\s+Nr\s+(\d+/\d{4})\s+SENATU.{0,80}?z\s+dnia\s+(\d{1,2}\s+\w+\s+\d{4})\s*r\.",
                         re.IGNORECASE)
_CYCLE = re.compile(r"cykl\s+kształcenia\s+rozpoczynający\s+się\s+od\s+roku\s+akademickiego\s+(\d{4}/\d{4})"
                    r"|studiów\s+rozpoczynających\s+się\s+od\s+roku\s+akademickiego\s+(\d{4}/\d{4})", re.IGNORECASE)
# Do „, cykl kształcenia”: nazwa wydziału może mieć przecinek („Budownictwa, Inżynierii Środowiska i Architektury”).
_FACULTY = re.compile(r"prowadzon\w+\s+na\s+Wydziale\s+(.+?),?\s+cykl\s+kształcenia", re.IGNORECASE)


def _text(path: Path) -> str:
    return "\n".join(pdftext.extract_pages(path))


def resolution_info(text: str) -> tuple[str | None, str | None, str | None, str | None]:
    """Numer, data, cykl kształcenia i wydział z treści uchwały („… prowadzonych na Wydziale Elektrotechniki
    i Informatyki, cykl kształcenia rozpoczynający się od roku akademickiego 2026/2027”)."""
    flat = " ".join(text.split())
    head = _RESOLUTION.search(flat)
    cycle = _CYCLE.search(flat)
    faculty = _FACULTY.search(flat)
    return (head.group(1) if head else None, head.group(2) if head else None,
            next((group for group in cycle.groups() if group), None) if cycle else None,
            f"Wydział {faculty.group(1).strip()}" if faculty else None)


def faculty_name(locative: str) -> str:
    """„Wydział Elektrotechniki i Informatyki” bez zmian; z miejscownika: „Wydział Chemicznym” → „Wydział Chemiczny”,
    „Wydział Mechaniczno-Technologicznym w Stalowej Woli” → „Wydział Mechaniczno-Technologiczny w Stalowej Woli”."""
    head, _, rest = locative.partition(" ")
    first, _, tail = rest.partition(" ")
    if head == "Wydział" and first.endswith("ym"):
        return " ".join(part for part in (head, first[:-2] + "y", tail) if part)
    return locative


def build(config: dict) -> int:
    rows: list[ProgramRow] = []
    report = ["# Programy studiów", "",
              "Raport generuje `python -m prz_asystent.programs buduj`. Wynik: `data/raw/programy/programy.json` — "
              "część 1 programów, którą `python -m prz_asystent.studia buduj` łączy z planami z KRK w magazynie "
              "studiów (`data/studia.sqlite`). Kontrola: łączna liczba godzin "
              "z części 1 programu a suma godzin przedmiotów wspólnych i jednego bloku tematycznego (bez przedmiotów "
              "do wyboru i praktyk).", "",
              "| Uchwała | Kierunek | Stopień | Forma | Cykl | Wydział | Semestry | ECTS | Godziny | Wspólne + blok "
              "| Zajęcia | Praktyka | Uwagi |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    skipped: list[str] = []
    for session in config["posiedzenia"]:
        folder = _folder(session)
        url = bip.BIP_BASE + session["path"]
        overrides = session.get("wydzialy") or {}
        for number in session["uchwaly"]:
            resolutions = [path for path in sorted(folder.glob("uchwala_*.pdf")) if _belongs(path.name, number)]
            if not resolutions:
                skipped.append(f"uchwała {number}: brak pliku (uruchom `pobierz`)")
                continue
            resolution, adopted, cycle, faculty = resolution_info(_text(resolutions[0]))
            faculty = overrides.get(number) or (faculty_name(faculty) if faculty else None)
            for attachment in sorted(folder.glob("zalacznik*.pdf")):
                if not _belongs(attachment.name, number):
                    continue
                text = _text(attachment)
                if len(text) < MIN_TEXT:
                    skipped.append(f"uchwała {resolution}: `{attachment.name}` — skan bez warstwy tekstowej")
                    continue
                program = parse_program(text)
                for plan in program.forms:
                    row = _row(program, plan, cycle, faculty, f"uchwała Senatu nr {resolution} z {adopted} r.", url)
                    rows.append(row)
                    report.append(_report_line(resolution, program, plan, row))
    # Dla tego samego kierunku, stopnia, formy i cyklu zostaje program z uchwały późniejszej (ostatni na liście).
    chosen: dict[tuple[str, str, str, str], ProgramRow] = {}
    for row in rows:
        chosen[(key(row.name), row.level, row.form, row.cycle)] = row
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps([_json(row) for row in chosen.values()], ensure_ascii=False, indent=1),
                           encoding="utf-8")
    report += ["", f"Programów (kierunek, stopień, forma, cykl): {len(chosen)}, "
               f"{sum(len(row.courses) for row in chosen.values())} zajęć w wykazach."]
    if config.get("weryfikacja"):
        report += ["", "## Ręczna kontrola z tekstem PDF", "", *[f"- {line}" for line in config["weryfikacja"]]]
    if skipped:
        report += ["", "## Pominięte", "", *[f"- {line}" for line in skipped]]
    REPORT_PATH.write_text("\n".join(report) + "\n", encoding="utf-8")
    print(f"Programów: {len(chosen)}, pominięte pliki: {len(skipped)}. Raport: {REPORT_PATH}, dane: {OUTPUT_PATH}")
    return 0


def _json(row: ProgramRow) -> dict:
    """Część 1 programu (bez wykazu zajęć — przedmioty bierzemy z KRK)."""
    return {"name": row.name, "level": row.level, "form": row.form, "cycle": row.cycle, "faculty": row.faculty,
            "profile": row.profile, "semesters": row.semesters, "ects": row.ects, "hours": row.hours,
            "title": row.title, "practice_semester": row.practice_semester, "practice_hours": row.practice_hours,
            "practice_ects": row.practice_ects, "resolution": row.resolution, "url": row.url,
            "courses": len(row.courses)}


def _row(program: Program, plan, cycle: str | None, faculty: str | None, resolution: str, url: str) -> ProgramRow:
    return ProgramRow(
        id=0, name=program.name, level=program.level, form=plan.form, cycle=cycle or "", faculty=faculty or "",
        profile=program.profile, semesters=plan.semesters, ects=program.ects, hours=plan.hours, title=program.title,
        practice_semester=", ".join(map(str, plan.practice_semesters)) or None, practice_hours=plan.practice_hours,
        practice_ects=plan.practice_ects, resolution=resolution, url=url,
        courses=[CourseRow(c.semester, c.name, c.hours, c.lecture, c.exercises, c.laboratory, c.project, c.ects,
                           "egzamin" if c.exam else "zaliczenie", c.block) for c in plan.courses])


def _report_line(resolution: str | None, program: Program, plan, row: ProgramRow) -> str:
    common = sum(c.hours for c in plan.courses if c.block is None)
    blocks = sorted({c.block for c in plan.courses if c.block not in (None, ELECTIVE)})
    totals = sorted({common + sum(c.hours for c in plan.courses if c.block == block) for block in blocks}) or [common]
    shown = "–".join(map(str, sorted({totals[0], totals[-1]})))
    notes = list(program.warnings)
    if plan.hours and plan.hours not in totals and not (plan.practice_hours
                                                        and plan.hours - (plan.practice_hours or 0) in totals):
        notes.append("suma godzin inna niż w części 1 (przedmioty do wyboru albo praktyka poza wykazem)")
    practice = (f"{row.practice_hours or '—'} godz., {row.practice_ects or '—'} ECTS, sem. {row.practice_semester}"
                if row.practice_hours or row.practice_semester else "—")
    return (f"| {resolution} | {program.name} | {program.level} | {plan.form} | {row.cycle} | {row.faculty} "
            f"| {plan.semesters} | {program.ects} | {plan.hours} | {shown} | {len(plan.courses)} | {practice} "
            f"| {'; '.join(notes) or '—'} |")


if __name__ == "__main__":
    raise SystemExit(main())
