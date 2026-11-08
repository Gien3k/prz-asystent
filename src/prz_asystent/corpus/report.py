"""Raport kontrolny korpusu (reports/korpus.md): oś czasu każdego dokumentu i rozbieżności do przejrzenia.

Uruchom z katalogu projektu:  .venv\\Scripts\\python.exe -I -m prz_asystent.corpus.report
"""

from __future__ import annotations

import sys
from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

import yaml

from . import acts, timeline
from .inventory import Document, load
from .sync import CORPUS_DIR, HISTORY_START

REPORT_PATH = Path("reports/korpus.md")
ROLE_NAMES = {
    "akt_bazowy": "akt bazowy",
    "zmiana": "zmiana",
    "tekst_jednolity": "tekst jednolity",
    "tekst": "tekst regulacji",
    "tekst_ujednolicony": "tekst ujednolicony",
    "zalacznik": "załącznik",
    "formularz": "formularz",
}


@dataclass
class WorkReport:
    lines: list[str] = field(default_factory=list)
    issues: int = 0
    notices: int = 0


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    sources = yaml.safe_load((CORPUS_DIR / "sources.yaml").read_text(encoding="utf-8"))
    documents = load(CORPUS_DIR / "inventory.yaml")
    llm_path = CORPUS_DIR / "llm_dates.yaml"
    llm_dates = yaml.safe_load(llm_path.read_text(encoding="utf-8")) if llm_path.exists() else {}
    text, issues, notices = build(documents, sources["works"], date.today(), llm_dates or {})
    REPORT_PATH.parent.mkdir(exist_ok=True)
    REPORT_PATH.write_text(text, encoding="utf-8")
    print(f"Raport: {REPORT_PATH} (do przejrzenia: {issues}, informacji: {notices})")
    return 0


def build(
    documents: list[Document], works: dict[str, Any], today: date, llm_dates: dict[str, Any] | None = None
) -> tuple[str, int, int]:
    llm_dates = llm_dates or {}
    summary = ["| Dokument | Plików w korpusie | Do przejrzenia | Informacje |", "|---|---|---|---|"]
    sections: list[str] = []
    total_issues = total_notices = 0
    for work_id, work in works.items():
        docs = [document for document in documents if document.work == work_id]
        report = _work_report(work_id, work, docs, today, llm_dates)
        in_corpus = sum(1 for document in docs if document.path)
        summary.append(f"| [{work['title']}](#{work_id}) | {in_corpus} | {report.issues} | {report.notices} |")
        sections += report.lines
        total_issues += report.issues
        total_notices += report.notices
    unassigned = [document for document in documents if document.work not in works]
    header = [
        "# Raport korpusu",
        "",
        f"Stan na {today.isoformat()}. Historia od {HISTORY_START.isoformat()}. "
        "Raport generuje `python -m prz_asystent.corpus.report` na podstawie `corpus/inventory.yaml`; "
        "poprawki wpisuje się do `corpus/overrides.yaml`.",
        "",
        f"Daty wejścia w życie sprawdzone drugi raz przez Bielika: {len(llm_dates)} aktów."
        if llm_dates
        else "Daty nie były jeszcze sprawdzane przez Bielika (`python -m prz_asystent.corpus.llm_dates`).",
        "",
        *summary,
        "",
    ]
    if unassigned:
        header += ["**Dokumenty nieprzypisane do żadnego dzieła:** "
                   + ", ".join(f"`{document.filename}`" for document in unassigned), ""]
        total_issues += len(unassigned)
    return "\n".join(header + sections) + "\n", total_issues, total_notices


def _work_report(
    work_id: str, work: dict[str, Any], docs: list[Document], today: date, llm_dates: dict[str, Any]
) -> WorkReport:
    report = WorkReport()
    lines = report.lines
    lines += ["", f'<a id="{work_id}"></a>', "", f"## {work['title']}", ""]
    in_corpus = [document for document in docs if document.path or (document.source == "eli" and document.role == "zmiana")]

    if docs and docs[0].source == "eli":
        lines += _eli_summary(docs, today)
    elif work.get("versioning") == "kohorta":
        lines += _cohort_table(in_corpus, today, report)
    else:
        lines += _timeline_table(in_corpus, report, work.get("history_start", HISTORY_START))

    listed = sorted(
        (document for document in in_corpus if document.path),
        key=lambda document: (document.act_date or date.min, document.filename or ""),
    )
    lines += ["", "### Dokumenty w korpusie", "", "| Data aktu | Akt | Rola | Wejście w życie | Stosowanie od | Plik |",
              "|---|---|---|---|---|---|"]
    for document in listed:
        lines.append(
            f"| {_fmt(document.act_date)} | {_act_label(document)} | {ROLE_NAMES.get(document.role, document.role)} "
            f"| {_fmt(document.effective_from)} | {_fmt(document.applies_from)} | `{document.filename}` |"
        )

    issues, notices = [], []
    for document in listed:
        document_issues, document_notices = _check(document, in_corpus, today, llm_dates.get(document.id))
        issues += [f"- `{document.filename}`: {text}" for text in document_issues]
        notices += [f"- `{document.filename}`: {text}" for text in document_notices]
    report.issues += len(issues)
    report.notices += len(notices)
    if issues:
        lines += ["", "### Do przejrzenia", "", *issues]
    if notices:
        lines += ["", "### Informacje", "", *notices]

    skipped = Counter(document.note for document in docs if not document.path and document.note
                      and document.note.startswith("pominięty"))
    if skipped:
        lines += ["", "Pominięte: " + "; ".join(f"{reason.removeprefix('pominięty: ')} ({count})"
                                              for reason, count in skipped.items()) + "."]
    return report


def _timeline_table(docs: list[Document], report: WorkReport, history_start: date) -> list[str]:
    events = timeline.events(docs)
    # Pokazujemy stan obowiązujący na początku historii (ostatnie wcześniejsze zdarzenie) i wszystko później.
    before = [event for event in events if event.start <= history_start]
    shown = ([before[-1]] if before else []) + [event for event in events if event.start > history_start]
    lines = ["### Oś czasu", "", "| Od | Zdarzenie | Tekst do indeksu |", "|---|---|---|"]
    if not shown or shown[0].start > history_start:
        lines.append(f"| {_fmt(history_start)} | brak w spisie aktu obowiązującego w tym dniu | ✘ do pozyskania |")
        report.issues += 1
    for event in shown:
        lines.append(f"| {_fmt(event.start)} | {_event_label(event)} | {_text_label(event)} |")
    return lines


def _event_label(event: timeline.Event) -> str:
    document = event.document
    if event.reverts:
        return f"koniec przepisu czasowego z {_act_label(document)}"
    if document.role in {"akt_bazowy", "zmiana"}:
        return f"{_act_label(document)} ({ROLE_NAMES[document.role]})"
    approximate = "" if document.label_valid_from else ", data przybliżona: data aktu"
    return f"{ROLE_NAMES[document.role]} bez aktu w spisie{approximate}"


def _text_label(event: timeline.Event) -> str:
    if event.text is event.document and event.text_kind == "akt_bazowy":
        return f"✔ tekst w akcie bazowym `{event.text.filename}`"
    if event.text is event.document:
        return f"✔ `{event.text.filename}`"
    if event.text is not None:
        return f"✔ {ROLE_NAMES[event.text_kind]} `{event.text.filename}`"
    if event.text_kind == "w_akcie":
        return f"◐ akt wspomina tekst jednolity: do wyodrębnienia z `{event.document.filename}`"
    return "✘ do złożenia w Etapie 4 (poprzednie brzmienie + zmiany)"


def _cohort_table(docs: list[Document], today: date, report: WorkReport) -> list[str]:
    lines = ["### Akty według cyklu kształcenia", "", "| Cykl | Akt | Zmiany |", "|---|---|---|"]
    by_cycle: dict[str, list[Document]] = {}
    for document in docs:
        if document.cycle:
            by_cycle.setdefault(document.cycle, []).append(document)
    for cycle in sorted(by_cycle):
        group = by_cycle[cycle]
        bases = [document for document in group if document.role == "akt_bazowy"]
        changes = [document for document in group if document.role == "zmiana"]
        lines.append(f"| {cycle} | {', '.join(_act_label(d) for d in bases) or '—'} "
                     f"| {', '.join(_act_label(d) for d in changes) or '—'} |")
    current = today.year if today >= date(today.year, 10, 1) else today.year - 1
    expected = {f"{year}/{year + 1}" for year in range(HISTORY_START.year, current + 2)}
    missing = sorted(cycle for cycle in expected - set(by_cycle) if cycle <= f"{current}/{current + 1}")
    if missing:
        lines += ["", f"**Brak aktów dla cykli:** {', '.join(missing)}."]
        report.issues += len(missing)
    return lines


def _eli_summary(docs: list[Document], today: date) -> list[str]:
    base = next((document for document in docs if document.role == "akt_bazowy"), None)
    if base is None:  # wyciąg (`current_only`): sam tekst ujednolicony, bez aktu bazowego i zmian
        unified = next((d for d in docs if d.role == "tekst_ujednolicony"), None)
        return [f"Wyciąg z tekstu ujednoliconego: `{unified.filename}` ({unified.note})."] if unified else []
    consolidated = sorted((d for d in docs if d.role == "tekst_jednolity"), key=lambda d: d.act_date or date.min)
    unified = next((d for d in docs if d.role == "tekst_ujednolicony"), None)
    latest = consolidated[-1].act_date if consolidated else None
    later = sorted((d for d in docs if d.role == "zmiana" and latest and d.effective_from and d.effective_from > latest),
                   key=lambda d: d.effective_from or date.min)
    lines = [f"Akt: {base.act_number}, wejście w życie {_fmt(base.effective_from)}.", ""]
    lines += ["| Tekst jednolity | Data obwieszczenia |", "|---|---|"]
    lines += [f"| {d.act_number} | {_fmt(d.act_date)} |" for d in consolidated]
    if unified:
        lines += ["", f"Tekst ujednolicony: `{unified.filename}` ({unified.note})."]
    changes = sum(1 for d in docs if d.role == "zmiana")
    lines += ["", f"Akty zmieniające: {changes}. Zmiany z terminem późniejszym niż ostatni tekst jednolity:", ""]
    for document in later:
        status = "jeszcze nie obowiązuje" if document.effective_from > today else "obowiązuje"
        lines.append(f"- {document.act_number or document.origin}: od {_fmt(document.effective_from)} ({status})")
    if not later:
        lines.append("- brak")
    return lines


def _check(
    document: Document, docs: list[Document], today: date, llm: dict[str, Any] | None
) -> tuple[list[str], list[str]]:
    issues: list[str] = []
    notices: list[str] = []
    if llm:
        llm_issues, llm_notices = _compare_with_llm(document, llm)
        issues += llm_issues
        notices += llm_notices
    if document.text_layer is False:
        issues.append("skan bez warstwy tekstowej: wymaga OCR")
    if document.source == "bip" and document.role in {"akt_bazowy", "zmiana"}:
        if not document.effective_clauses and not document.verified:
            issues.append("w treści nie znaleziono klauzuli o wejściu w życie")
        elif document.effective_from is None:
            issues.append(f"nierozpoznana klauzula: „{document.effective_clauses[0]}”")
        bases = {d.act_number for d in docs if d.role == "akt_bazowy"}
        if document.amends and document.amends not in bases:
            issues.append(f"zmienia akt nr {document.amends}, którego nie ma w spisie")
    label_dates = acts.valid_from_dates(document.labels)
    if len(label_dates) > 1:
        issues.append("opisy na BIP podają różne daty obowiązywania: " + ", ".join(map(_fmt, label_dates)))
    if document.role in {"tekst_jednolity", "tekst"} and document.label_valid_from:
        parent = timeline.parent_act(document, docs)
        if parent and (parent_start := timeline.start_of(parent)) and parent_start != document.label_valid_from:
            issues.append(f"opis na BIP: obowiązuje od {_fmt(document.label_valid_from)}, "
                          f"a z aktu {parent.act_number} wynika {_fmt(parent_start)}")
    if document.role == "inny":
        issues.append("nierozpoznana rola dokumentu")
    if document.effective_until:
        notices.append(f"przepis czasowy: obowiązuje do {_fmt(document.effective_until)}")
    notices += [f"inny termin dla części przepisów: {exception}" for exception in document.effective_exceptions]
    if document.transitional:
        notices.append("zawiera przepisy przejściowe (do analizy w Etapie 4)")
    if (start := timeline.start_of(document)) and start > today:
        notices.append(f"przyjęty, jeszcze nie obowiązuje (od {_fmt(start)})")
    if document.applies_basis:
        notices.append(f"stosowanie od {_fmt(document.applies_from)}: {document.applies_basis}")
    if document.note:
        notices.append(f"uwaga: {document.note}")
    if document.verified:  # rozbieżność wyjaśniona ręcznie (opis w note)
        notices += [f"sprawdzone ręcznie: {issue}" for issue in issues]
        issues = []
    return issues, notices


def _compare_with_llm(document: Document, llm: dict[str, Any]) -> tuple[list[str], list[str]]:
    """Porównanie z odczytem Bielika (corpus/llm_dates.yaml).

    Bielik dobrze wskazuje właściwe zdanie, ale bywa, że źle opisuje termin (np. „z mocą od” wpisuje jako
    „do”). Dlatego do przejrzenia trafia tylko sytuacja, w której zacytowane przez niego zdanie, odczytane
    naszym parserem, daje inne daty niż reguły. Różnica w samej interpretacji modelu jest informacją.
    """
    if "blad" in llm:
        return [f"Bielik nie odczytał dat: {llm['blad']}"], []
    clause = str(llm.get("klauzula", ""))
    quoted = acts.parse_effective(clause)
    quoted_from = quoted.main_date or (document.act_date if quoted.main_event else None)
    term = str(llm.get("termin", ""))
    if term == "data":
        model_from = acts.first_date(llm.get("data_wejscia") or "")
    else:
        model_from = document.act_date if term.startswith("z dniem") else None
    model_until = acts.first_date(llm.get("obowiazuje_do") or "")
    quote = f"„{clause[:160]}”"
    ours = f"reguły: od {_fmt(document.effective_from)}, do {_fmt(document.effective_until)}"
    if (quoted_from, quoted.until) != (document.effective_from, document.effective_until):
        return [f"Bielik wskazał zdanie dające inne daty ({ours}): {quote}"], []
    if (model_from, model_until) != (document.effective_from, document.effective_until):
        return [], [f"Bielik opisał termin inaczej (od {_fmt(model_from)}, do {_fmt(model_until)}; {ours}), "
                    f"ale cytuje zdanie zgodne z regułami: {quote}"]
    return [], []


def _act_label(document: Document) -> str:
    if document.source == "eli":
        return document.act_number or document.origin
    if document.act_kind and document.act_number:
        return f"{document.act_kind.capitalize()} nr {document.act_number}"
    return document.labels[0] if document.labels else document.filename or document.id


def _fmt(day: date | None) -> str:
    return day.isoformat() if day else "—"


if __name__ == "__main__":
    sys.exit(main())
