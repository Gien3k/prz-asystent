"""Przegląd ręczny 30 rozmów (reports/plan-prawdziwe-ai.md, 9.4): pełne odpowiedzi z prawdziwym Bielikiem do
przeczytania przez osobę oceniającą — 14 dialogów `evaluation rozmowy` (z rozmową zgłoszoną 9.3) i 16 rozmów
wieloturowych audytu End-to-End o różnych wydziałach, kategoriach i zjawiskach (odwołania, czas, zmiana podmiotu,
dopytanie, prośby łączone, opłaty, przepisy).

Bez modelu: raport z ostatnich przebiegów `data/eval_runs/rozmowy-*.jsonl` i `data/eval_runs/audyt-*.jsonl`
(`python -I -m prz_asystent.evaluation przeglad`).
"""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path
from typing import Any

RUNS = Path("data/eval_runs")
REPORT = Path("reports/przeglad-rozmow.md")
AUDIT = ["R2-01", "R2-02", "R2-03", "R2-04", "R2-07", "R2-09", "R3-08", "R4-02", "R4-07", "R5-03", "R5-10",
         "R5-19", "R6-04", "R7-03", "R8-03", "R8-08"]
SOURCES = {"akcja": "przycisk", "pamiec": "pamięć szkieletów", "model": "model", "brak": "bez zrozumienia"}
CHECKS = ("asystent zrozumiał, o co chodzi", "fakty zgadzają się z kartami (nazwy, osoby, liczby)",
          "brzmienie naturalne, bez powtórzeń i zdań-ogólników", "przyciski i podpowiedzi mają sens")


def _latest(prefix: str) -> Path | None:
    runs = sorted(path for path in RUNS.glob(f"{prefix}-*.jsonl") if "przebieg" not in path.name)
    return runs[-1] if runs else None


def _lines(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _turn(number: int, question: str, kind: str, via: str, seconds: Any, text: str, cards: list[str],
          buttons: list[str], problems: list[str], understood: str | None = None) -> list[str]:
    source = SOURCES.get(via or "", via or "—")
    timing = f", {str(seconds).replace('.', ',')} s" if seconds is not None else ""
    lines = [f"{number}. **Osoba:** {question}", f"   - Asystent ({kind}, rozumienie: {source}{timing}):"]
    if understood and understood != question:
        lines.append(f"     - _Rozumiem:_ {understood}")
    lines += ["     > " + (line or " ") for line in (text or "(brak tekstu)").splitlines()]
    if cards:
        lines.append("     - Karty: " + "; ".join(cards))
    if buttons:
        lines.append("     - Przyciski: " + " · ".join(buttons[:8]))
    if problems:
        lines.append("     - ⚠ Kontrole automatyczne: " + "; ".join(problems))
    return lines


def _checklist() -> list[str]:
    return ["", "Ocena: " + " ".join(f"☐ {item}" for item in CHECKS), ""]


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    talks, audit = _latest("rozmowy"), _latest("audyt")
    if talks is None or audit is None:
        print("Brak przebiegów `evaluation rozmowy` albo `evaluation audyt` z Bielikiem.")
        return 1
    from ..studia.store import Studia
    from . import rozmowy
    from .audyt import build

    titles = {dialog.ident: dialog for dialog in rozmowy.dialogs()}
    scenarios = {scenario.id: scenario for scenario in build(Studia())}
    rows = {row["id"]: row for row in _lines(audit)}
    lines = ["# Przegląd ręczny 30 rozmów (Bielik, magazyn studiów)", "",
             f"Data: {date.today().isoformat()}. Rozmowy z prawdziwym modelem (`{talks.as_posix()}`, "
             f"`{audit.as_posix()}`), dzień w rozmowach: 9.11.2026. Każda tura: wiadomość, źródło zrozumienia (model, "
             "pamięć szkieletów albo przycisk), czas, pełny tekst odpowiedzi, karty i przyciski. Pod rozmową — "
             "pola do oceny. Raport: `python -I -m prz_asystent.evaluation przeglad`.", "",
             "## Rozmowy z `evaluation rozmowy` (14, w tym rozmowa zgłoszona 9.3)", ""]
    count = 0
    for row in _lines(talks):
        dialog = titles.get(row["dialog"])
        count += 1
        lines += [f"### {count}. {row['dialog']} — {dialog.title if dialog else ''}", ""]
        if dialog is not None and dialog.profile:
            spec = dialog.profile
            lines += [f"Profil USOS: {spec['kierunek']}, {spec.get('stopien', 'I')} st., {spec['wydzial']}, rocznik "
                      f"{spec.get('cykl')}, semestr {spec.get('semestr', '—')}.", ""]
        for number, turn in enumerate(row["tury"], 1):
            lines += _turn(number, turn["tura"], turn.get("rodzaj", "—"), turn.get("droga", ""), turn.get("sekundy"),
                           turn.get("tekst_pelny") or turn.get("tekst", ""), turn.get("karty", []),
                           turn.get("przyciski", []), turn.get("problemy", []), turn.get("rozumiane"))
        lines += _checklist()
    lines += ["## Rozmowy wieloturowe z audytu End-to-End (16)", ""]
    for ident in AUDIT:
        row = rows.get(ident)
        if row is None:
            continue
        count += 1
        scenario = scenarios.get(ident)
        lines += [f"### {count}. {ident} — {row['tytul']}", ""]
        if scenario is not None and scenario.profile:
            spec = scenario.profile
            lines += [f"Profil USOS: {spec['kierunek']}, {spec.get('stopien', 'I')} st., {spec['wydzial']}, rocznik "
                      f"{spec.get('cykl')}.", ""]
        for number, turn in enumerate(row["tury"], 1):
            question = f"[przycisk: {turn['clicked']}]" if turn.get("clicked") else turn["question"]
            lines += _turn(number, question, turn["kind"], turn.get("via", ""), turn.get("seconds"), turn["text"],
                           turn.get("cards", []), turn.get("choices", []), turn.get("problems", []),
                           turn.get("asked"))
        lines += _checklist()
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Raport: {REPORT} ({count} rozmów)")
    return 0 if count >= 30 else 1
