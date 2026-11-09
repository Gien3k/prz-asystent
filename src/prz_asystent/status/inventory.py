"""Stan danych projektu na żywo: co jest pobrane, a czego brakuje względem planu rozbudowy
(corpus/plan-dokumentow.yaml). Tylko odczyt: bazy otwierane w trybie read-only, bez sieci i bez modeli.

Bez danych osobowych: historia rozmów (data/historia.sqlite) i dzienniki zapytań nie są czytane.
"""

from __future__ import annotations

import json
import sqlite3
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path
from typing import Any

import yaml

PLAN_PATH = Path("corpus/plan-dokumentow.yaml")
SOURCES_PATH = Path("corpus/sources.yaml")
REVIEW_PATH = Path("corpus/do_weryfikacji.yaml")
CORPUS_DB = Path("data/korpus.sqlite")
STUDIA_DB = Path("data/studia.sqlite")
KRK_DIR = Path("data/raw/krk")
PROGRAMS_REPORT = Path("reports/programy.md")

JEST, CZESCIOWO, BRAK, POMINIETE = "jest", "czesciowo", "brak", "pominiete"
MANUAL = {"zrobione": JEST, "czesciowo": CZESCIOWO, "częściowo": CZESCIOWO, "brak": BRAK,
          "pominiete": POMINIETE, "pominięte": POMINIETE}
LEVEL_SHORT = {"pierwszego stopnia": "I", "drugiego stopnia": "II", "jednolite magisterskie": "jm"}
FORM_SHORT = {"stacjonarne": "st", "niestacjonarne": "nst"}


def programme_name(name: str) -> str:
    """Nazwa kierunku z wielkiej litery (KRK podaje kierunki WMT małą literą: „zarządzanie i inżynieria produkcji”)."""
    return name[:1].upper() + name[1:] if name else name


def cycle_name(year: str) -> str:
    return f"{year}/{int(year) + 1}"


def status_of(have: int, need: int) -> str:
    if need and have >= need:
        return JEST
    return CZESCIOWO if have else BRAK


def _connect(path: Path) -> sqlite3.Connection | None:
    """Baza tylko do odczytu (strona nie blokuje budowy korpusu); brak pliku — None."""
    if not path.exists():
        return None
    return sqlite3.connect(f"file:{path.resolve().as_posix()}?mode=ro", uri=True)


def _tables(connection: sqlite3.Connection) -> dict[str, set[str]]:
    names = [row[0] for row in connection.execute("select name from sqlite_master where type='table'")]
    return {name: {row[1] for row in connection.execute(f"pragma table_info([{name}])")} for name in names}


def _yaml(path: Path) -> Any:
    return yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else None


def _modified(path: Path) -> str | None:
    return datetime.fromtimestamp(path.stat().st_mtime).isoformat(timespec="minutes") if path.exists() else None


def collect(root: Path = Path("."), today: date | None = None) -> dict[str, Any]:
    """Cały stan dla strony: podsumowanie i sekcje A–F planu."""
    today = today or date.today()
    plan = _yaml(root / PLAN_PATH) or {}
    works = (_yaml(root / SOURCES_PATH) or {}).get("works", {})
    corpus = _connect(root / CORPUS_DB)
    studia = _connect(root / STUDIA_DB)
    try:
        listings = _listings(studia)
        acts = _acts(plan, works, corpus, today, root, listings)
        krk = _krk(plan, studia, root)
        programs = _resolutions(plan, krk, studia, root)
        faculties = _faculties(plan, works, corpus, listings)
    finally:
        for connection in (corpus, studia):
            if connection is not None:
                connection.close()
    manual = {key: [{**item, "status": MANUAL.get(str(item.get("status", "brak")), BRAK)}
                    for item in plan.get(key, [])] for key in ("integracje", "poza_krk")}
    summary = [
        {"klucz": "akty", "etykieta": "Akty ogólnouczelniane", "mamy": acts["mamy_liczba"],
         "potrzeba": acts["mamy_liczba"] + len([a for a in acts["brakuje"] if a["status"] not in (JEST, POMINIETE)]),
         "jednostka": "dzieł"},
        {"klucz": "programy", "etykieta": "Programy z uchwał Senatu (BIP)", "mamy": programs["pokryte"],
         "potrzeba": programs["potrzebne"], "jednostka": "programów (kierunek, stopień, forma, cykl)"},
        {"klucz": "plany", "etykieta": "Plany studiów z KRK", "mamy": krk["sumy"]["bloki_pobrane"],
         "potrzeba": krk["sumy"]["bloki"], "jednostka": "planów bloków (specjalności) w cyklach"},
        {"klucz": "karty", "etykieta": "Karty przedmiotów z KRK", "mamy": krk["sumy"]["karty_pobrane"],
         "potrzeba": krk["sumy"]["karty"], "jednostka": "kart (przedmiot, cykl)"},
        {"klucz": "efekty", "etykieta": "Efekty kierunkowe", "mamy": krk["sumy"]["efekty_pobrane"],
         "potrzeba": krk["sumy"]["bloki"], "jednostka": "planów bloków"},
        {"klucz": "wydzialy", "etykieta": "Dokumenty wydziałowe", "mamy": faculties["pobrane"],
         "potrzeba": faculties["potrzebne"], "jednostka": "sekcji stron wydziałów"},
        {"klucz": "integracje", "etykieta": "Integracje i pozycje spoza KRK",
         "mamy": sum(item["status"] == JEST for key in manual for item in manual[key]),
         "potrzeba": sum(item["status"] != POMINIETE for key in manual for item in manual[key]),
         "jednostka": "pozycji"},
    ]
    return {"policzono": datetime.now().isoformat(timespec="seconds"), "dzien": today.isoformat(),
            "podsumowanie": summary, "akty": acts, "programy": programs, "krk": krk, "wydzialy": faculties,
            **manual}


def _listings(studia: sqlite3.Connection | None) -> dict[str, Counter]:
    """Wykaz formularzy i zagadnienia w magazynie studiów: liczby pozycji na wydział (formularze ogólnouczelniane —
    klucz „uczelniane”)."""
    found: dict[str, Counter] = {"formularze": Counter(), "zagadnienia": Counter()}
    if studia is None:
        return found
    tables = _tables(studia)
    if {"wydzial", "uczelniany"} <= tables.get("formularze", set()):
        for faculty, shared, count in studia.execute(
                "select wydzial, uczelniany, count(*) from formularze group by wydzial, uczelniany"):
            found["formularze"][faculty] += count
            if shared:
                found["formularze"]["uczelniane"] += count
    if "wydzial" in tables.get("zagadnienia", set()):
        found["zagadnienia"].update(dict(studia.execute("select wydzial, count(*) from zagadnienia group by wydzial")))
    return found


def _acts(plan: dict, works: dict, corpus: sqlite3.Connection | None, today: date, root: Path,
          listings: dict[str, Counter] | None = None) -> dict[str, Any]:
    documents: dict[str, tuple[int, str | None]] = {}
    in_force: dict[str, int] = {}
    corpus_info: dict[str, Any] = {}
    if corpus is not None:
        documents = {work: (count, newest) for work, count, newest in corpus.execute(
            "select work, count(*), max(act_date) from documents group by work")}
        day = today.isoformat()
        in_force = dict(corpus.execute(
            "select work, count(*) from provisions where valid_from <= ? and (valid_to is null or valid_to > ?) "
            "group by work", (day, day)))
        corpus_info = {"dokumenty": corpus.execute("select count(*) from documents").fetchone()[0],
                       "brzmienia": corpus.execute("select count(*) from provisions").fetchone()[0],
                       "obowiazujace": sum(in_force.values()), "zmieniono": _modified(root / CORPUS_DB)}
    have = []
    for work_id, work in works.items():
        count, newest = documents.get(work_id, (0, None))
        have.append({"dzielo": work_id, "tytul": work.get("short") or work.get("title"), "dokumenty": count,
                     "obowiazujace": in_force.get(work_id, 0), "najnowszy_akt": newest,
                     "wydzial": work.get("wydzial"), "status": JEST if count else BRAK})
    missing = []
    for item in plan.get("akty", []):
        work_id = item.get("dzielo")
        count = documents.get(work_id, (0, None))[0] if work_id else 0
        if item.get("wykaz") == "formularze":
            # Wykaz formularzy (decyzja 3) jest w magazynie studiów, nie w korpusie: wzory ogólnouczelniane.
            count = (listings or {}).get("formularze", Counter())["uczelniane"]
        status = JEST if count else (CZESCIOWO if work_id in works else BRAK)
        if item.get("pominiete") and not count:
            status = POMINIETE  # świadomie pominięte (np. brak aktu w BIP) — poza liczbą potrzebnych
        missing.append({**item, "status": status, "dokumenty": count})
    review = _yaml(root / REVIEW_PATH) or []
    pending = [item for item in review if isinstance(item, dict) and item.get("status") in (None, "do weryfikacji")]
    general = [item for item in have if not item["wydzial"]]
    # Pozycje spoza korpusu (wykaz formularzy w magazynie studiów) liczą się do „mamy”, gdy są.
    listed = sum(item["status"] == JEST for item in missing if item.get("wykaz"))
    return {"korpus": corpus_info, "mamy": general,
            "mamy_liczba": sum(item["status"] == JEST for item in general) + listed,
            "brakuje": missing, "do_weryfikacji": len(pending)}


def _spis(root: Path) -> dict[str, dict]:
    found = {}
    for path in sorted((root / KRK_DIR).glob("spis-*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        found[str(data["cykl"])] = data
    return found


def _downloaded(studia: sqlite3.Connection | None) -> dict[str, set]:
    """Co już jest w magazynie studiów (gdy powstanie): plany bloków, karty, efekty — z cyklem „2026/2027”."""
    empty: dict[str, set] = {"plan": set(), "karty": set(), "efekty": set(), "zagadnienia": set()}
    if studia is None:
        return empty
    tables = _tables(studia)
    # Plan bloku jest pobrany, gdy blok jest w `bloki`: 18 bloków w KRK jest pustych („Wzorcowa”, „Propozycje zmian”,
    # moduły językowe) i nie ma wierszy w `plan`.
    queries = {"plan": ("bloki", "blok", "cykl"), "karty": ("karty", "mk", "cykl"),
               "efekty": ("efekty_kierunkowe", "blok", "cykl")}
    for key, (table, first, second) in queries.items():
        if {first, second} <= tables.get(table, set()):
            empty[key] = {(str(a), str(b)) for a, b in studia.execute(f"select distinct {first}, {second} from {table}")}
    if "kierunek" in tables.get("zagadnienia", set()):
        empty["zagadnienia"] = {row[0] for row in studia.execute("select distinct kierunek from zagadnienia")}
    return empty


def _bip_programs(studia: sqlite3.Connection | None) -> set[tuple[str, str, str, str]]:
    """Programy z danymi z uchwał Senatu w magazynie studiów: (kod kierunku KRK, stopień, forma, cykl)."""
    if studia is None or "zrodlo" not in _tables(studia).get("programy", set()):
        return set()
    return {tuple(row) for row in studia.execute(
        "select kierunek, stopien, forma, cykl from programy where zrodlo like '%BIP%'")}


def _krk(plan: dict, studia: sqlite3.Connection | None, root: Path) -> dict:
    active = {level: set(map(str, years)) for level, years in plan.get("cykle_aktywne", {}).items()}
    aliases = plan.get("krk_aliasy", {})
    faculty_short = {item["krk"]: item["skrot"] for item in plan.get("wydzialy", [])}
    spis = _spis(root)
    got = _downloaded(studia)
    bip = _bip_programs(studia)
    # Programy z uchwał Senatu tylko dla cykli z planu (decyzja: z BIP bierzemy 2026/2027, starsze cykle — z KRK).
    bip_years = {str(item["cykl"]) for item in plan.get("uchwaly_programowe", [])}
    # Cykle, w których wariant bez danych z uchwały (skan bez tekstu albo uchwała spoza posiedzeń z planu) jest
    # pominięty, gdy kierunek ma w tym cyklu komplet planów i kart z KRK (decyzja 1: KRK głównym źródłem).
    krk_years = {str(item["cykl"]) for item in plan.get("uchwaly_programowe", []) if item.get("pokryte_z_krk")}
    rows: dict[tuple[str, str], dict] = {}
    for year, data in spis.items():
        cycle = cycle_name(year)
        seen: set[str] = set()
        for programme in data["wydzialy"]:
            faculty = aliases.get(programme["W"], programme["W"])
            key = (faculty, programme["K"])
            row = rows.setdefault(key, {"wydzial": faculty_short.get(faculty, faculty), "kod": faculty + programme["K"],
                                        "kierunek": programme_name(programme["kierunek"]), "warianty": set(),
                                        "cykle": {}})
            entry = row["cykle"].setdefault(year, {"bloki": 0, "bloki_pobrane": 0, "efekty_pobrane": 0,
                                                   "karty": set(), "warianty": set()})
            for block in programme["bloki"]:
                if block["S"] in seen or year not in active.get(block.get("stopien") or "", set()):
                    continue
                seen.add(block["S"])
                variant = (block.get("stopien"), block.get("forma"))
                row["warianty"].add(variant)
                entry["warianty"].add(variant)
                entry["bloki"] += 1
                entry["bloki_pobrane"] += (block["S"], cycle) in got["plan"]
                entry["efekty_pobrane"] += (block["S"], cycle) in got["efekty"]
                entry["karty"] |= set(block["karty"])
    totals = defaultdict(int)
    result = []
    for (faculty, code), row in sorted(rows.items(), key=lambda item: (item[1]["wydzial"], item[1]["kierunek"])):
        cycles = {}
        for year, entry in sorted(row["cykle"].items()):
            if not entry["bloki"]:
                continue
            cycle = cycle_name(year)
            cards = len(entry["karty"])
            cards_have = sum((card, cycle) in got["karty"] for card in entry["karty"])
            variants = sorted(entry["warianty"], key=str) if year in bip_years else []
            bip_have = sum((row["kod"], level, form, cycle) in bip for level, form in variants)
            complete = entry["bloki_pobrane"] == entry["bloki"] and cards_have == cards
            skipped = len(variants) - bip_have if year in krk_years and complete else 0
            cycles[year] = {"cykl": cycle, "bloki": entry["bloki"], "bloki_pobrane": entry["bloki_pobrane"],
                            "efekty_pobrane": entry["efekty_pobrane"], "karty": cards, "karty_pobrane": cards_have,
                            "bip": len(variants), "bip_pobrane": bip_have, "bip_pominiete": skipped}
            for name in ("bloki", "bloki_pobrane", "efekty_pobrane", "karty", "karty_pobrane", "bip", "bip_pobrane",
                         "bip_pominiete"):
                totals[name] += cycles[year][name]
        if not cycles:
            continue
        variants = sorted(row["warianty"], key=lambda v: (LEVEL_SHORT.get(v[0] or "", "?"), v[1] or ""))
        result.append({"wydzial": row["wydzial"], "kierunek": row["kierunek"], "kod": row["kod"],
                       "warianty": [f"{LEVEL_SHORT.get(level or '', '?')} {FORM_SHORT.get(form or '', '?')}"
                                    for level, form in variants],
                       "cykle": cycles, "zagadnienia": row["kod"] in got["zagadnienia"]})
    return {"kierunki": result, "sumy": {"bloki": totals["bloki"], "bloki_pobrane": totals["bloki_pobrane"],
                                         "efekty_pobrane": totals["efekty_pobrane"], "karty": totals["karty"],
                                         "karty_pobrane": totals["karty_pobrane"], "bip": totals["bip"],
                                         "bip_pobrane": totals["bip_pobrane"], "bip_pominiete": totals["bip_pominiete"]},
            "spis": [{"cykl": cycle_name(year), "pobrano": data.get("pobrano")} for year, data in sorted(spis.items())],
            "magazyn": (root / STUDIA_DB).exists()}


def _skipped(root: Path) -> list[str]:
    """Pominięte pliki programów (skany) z raportu `programs buduj` (sekcja „Pominięte”)."""
    path = root / PROGRAMS_REPORT
    if not path.exists():
        return []
    text = path.read_text(encoding="utf-8")
    section = text.split("## Pominięte", 1)[1] if "## Pominięte" in text else ""
    return [line[2:].strip() for line in section.splitlines() if line.startswith("- ")]


def _resolutions(plan: dict, krk: dict, studia: sqlite3.Connection | None, root: Path) -> dict:
    """Programy z uchwał Senatu dla cykli z planu: ile wariantów kierunków (ze spisu KRK) ma dane z uchwały."""
    counts: dict[str, int] = {}
    if studia is not None and "zrodlo" in _tables(studia).get("programy", set()):
        counts = dict(studia.execute("select cykl, count(*) from programy where zrodlo like '%BIP%' group by cykl"))
    cycles = []
    covered: list[str] = []
    for item in plan.get("uchwaly_programowe", []):
        year = str(item["cykl"])
        need = sum(row["cykle"].get(year, {}).get("bip", 0) for row in krk["kierunki"])
        have = sum(row["cykle"].get(year, {}).get("bip_pobrane", 0) for row in krk["kierunki"])
        skipped = sum(row["cykle"].get(year, {}).get("bip_pominiete", 0) for row in krk["kierunki"])
        covered += [f"{row['wydzial']} {row['kod']} {row['kierunek']} ({cycle_name(year)}): "
                    f"{row['cykle'][year]['bip_pominiete']} z {row['cykle'][year]['bip']} wariantów"
                    for row in krk["kierunki"] if row["cykle"].get(year, {}).get("bip_pominiete")]
        cycles.append({"cykl": cycle_name(year), "posiedzenia": item.get("posiedzenia", ""),
                       "programy": counts.get(cycle_name(year), 0), "pokryte": have, "potrzebne": need - skipped,
                       "pominiete_krk": skipped, "status": status_of(have, need - skipped)})
    return {"cykle": cycles, "pokryte": sum(c["pokryte"] for c in cycles),
            "potrzebne": sum(c["potrzebne"] for c in cycles), "pominiete": _skipped(root), "pokryte_z_krk": covered}


def _faculties(plan: dict, works: dict, corpus: sqlite3.Connection | None,
               listings: dict[str, Counter] | None = None) -> dict:
    """Sekcje stron wydziałów: dokumenty w korpusie (dzieła z `wydzial` i `kategoria`), a formularze i zagadnienia
    na egzamin dyplomowy — w magazynie studiów (wykaz, tabela `zagadnienia`). Sekcja zapisana w planie jako słownik
    z `pominiete` (np. strona bez treści) nie liczy się do potrzebnych."""
    documents: dict[str, int] = {}
    if corpus is not None:
        documents = dict(corpus.execute("select work, count(*) from documents group by work"))
    listings = listings or {"formularze": Counter(), "zagadnienia": Counter()}
    by_key: dict[tuple[str, str], list[str]] = defaultdict(list)
    for work_id, work in works.items():
        if work.get("wydzial") and work.get("kategoria"):
            by_key[(work["wydzial"], work["kategoria"])].append(work_id)
    categories = plan.get("kategorie", {})
    rows, have, need = [], 0, 0
    for faculty in plan.get("wydzialy", []):
        cells = {}
        for key, category in categories.items():
            section = (faculty.get("sekcje") or {}).get(key)
            skipped = section.get("pominiete") if isinstance(section, dict) else None
            link = section.get("url") if isinstance(section, dict) else section
            found = by_key.get((faculty["skrot"], key), [])
            count = sum(documents.get(work_id, 0) for work_id in found)
            if key == "formularze":
                count += listings["formularze"][faculty["skrot"]]
            elif key == "egzamin_dyplomowy":
                count += listings["zagadnienia"][faculty["skrot"]]
            if category.get("tylko_link"):
                status = "link"
            elif count:
                status = JEST
            elif skipped:
                status = POMINIETE
            elif found:
                status = CZESCIOWO
            else:
                status = BRAK if link else "nieznane"
            if status in (JEST, CZESCIOWO, BRAK):
                need += 1
                have += status == JEST
            cells[key] = {"status": status, "link": link, "dokumenty": count, "dziela": found,
                          **({"uwagi": skipped} if isinstance(skipped, str) else {})}
        rows.append({"skrot": faculty["skrot"], "nazwa": faculty["nazwa"], "strona": faculty.get("strona"),
                     "sekcje": cells})
    return {"kategorie": [{"klucz": key, **value} for key, value in categories.items()], "wiersze": rows,
            "pobrane": have, "potrzebne": need}
