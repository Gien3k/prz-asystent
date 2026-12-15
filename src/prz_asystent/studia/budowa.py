"""Budowa data/studia.sqlite z plików pobranych z KRK (spis, plany, karty), części 1 programów z uchwał Senatu
(data/raw/programy/programy.json z `python -m prz_asystent.programs buduj`) i słownika programów USOS
(data/raw/krk/usos-programy.json z `python -m prz_asystent.studia usos`). Raport: reports/studia.md.

Baza powstaje od nowa z plików (karty pobrane w locie też mają plik w data/raw/krk/karty), więc budowa jest powtarzalna.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

import yaml

from ..versions.store import DB_PATH as CORPUS_DB
from . import pobieranie
from .karta import parse_card
from .krk import Plan
from .store import SCHEMA, STUDIA_PATH, Studia, cycle_name, insert_card, key, plan_url

BIP_PROGRAMS = Path("data/raw/programy/programy.json")
USOS_PROGRAMS = Path("data/raw/krk/usos-programy.json")
REPORT = Path("reports/studia.md")
_PRACTICE = re.compile(r"^praktyk", re.IGNORECASE)


def _faculties(config_path: Path = pobieranie.PLAN_CONFIG) -> list[dict]:
    data = yaml.safe_load(config_path.read_text(encoding="utf-8")) if config_path.exists() else {}
    return data.get("wydzialy") or []


def _mode(values: list):
    values = [value for value in values if value]
    return Counter(values).most_common(1)[0][0] if values else None


def build(path: Path = STUDIA_PATH, corpus_db: Path = CORPUS_DB) -> int:
    spis = pobieranie.load_spis()
    blocks = pobieranie.active_blocks(spis)
    plans = pobieranie.load_plans(blocks)
    faculties = {item["krk"]: item for item in _faculties()}
    temporary = path.with_suffix(".tmp")
    temporary.unlink(missing_ok=True)
    db = sqlite3.connect(temporary)
    db.executescript(SCHEMA)
    db.execute("INSERT INTO meta VALUES ('zbudowano', ?)", (date.today().isoformat(),))
    for code, item in faculties.items():
        db.execute("INSERT INTO wydzialy VALUES (?, ?, ?, ?)", (code, item["skrot"], item["nazwa"], item.get("strona")))

    # Programy: (kierunek KRK, stopień, forma, cykl) z bloków, które mają stronę planu.
    groups: dict[tuple[str, str, str, str], list[pobieranie.BlockRef]] = defaultdict(list)
    names: dict[str, tuple[str, str]] = {}
    for block in blocks:
        if block in plans:
            groups[(block.W + block.K, block.level or "", block.form or "", cycle_name(block.year))].append(block)
            names[block.W + block.K] = (block.W, block.programme)
    for code, (faculty, name) in sorted(names.items()):
        db.execute("INSERT INTO kierunki VALUES (?, ?, ?)", (code, faculties.get(faculty, {}).get("skrot", faculty),
                                                             name))
    bip = _bip_programs()
    report_rows: list[str] = []
    program_id = 0
    for (code, level, form, cycle), members in sorted(groups.items()):
        program_id += 1
        first = members[0]
        member_plans: list[Plan] = [plans[block] for block in members]
        rows = [row for plan in member_plans for row in plan.rows]
        practice = [row for row in rows if _PRACTICE.match(row.name)]
        faculty_name = faculties.get(first.W, {}).get("nazwa", "")
        values = {
            "semestry": max((row.semester for row in rows), default=None),
            "ects": _mode([plan.total_ects for plan in member_plans]),
            "godziny": _mode([plan.total_hours for plan in member_plans]),
            "tytul": None,
            "praktyka_semestr": ", ".join(sorted({str(row.semester) for row in practice})) or None,
            "praktyka_godziny": _mode([row.hours for row in practice]) or None,
            "praktyka_ects": _mode([row.ects for row in practice]),
            "uchwala": "plan studiów w KRK",
            "url": plan_url(first.W, first.K, first.S, cycle),
            "zrodlo": "KRK",
        }
        official = bip.get((key(first.programme), level, form, cycle, faculty_name))
        if official:
            for field, source in (("semestry", "semesters"), ("ects", "ects"), ("godziny", "hours"),
                                  ("tytul", "title"), ("praktyka_semestr", "practice_semester"),
                                  ("praktyka_godziny", "practice_hours"), ("praktyka_ects", "practice_ects")):
                if official.get(source):
                    values[field] = official[source]
            values.update(uchwala=official["resolution"], url=official["url"], zrodlo="KRK i uchwała Senatu (BIP)")
            krk_hours = _mode([plan.total_hours for plan in member_plans])
            if official.get("hours") and krk_hours and official["hours"] != krk_hours:
                report_rows.append(f"| {first.programme} | {level} | {form} | {cycle} | {official['hours']} | "
                                   f"{sorted({plan.total_hours or 0 for plan in member_plans})} |")
        db.execute("INSERT INTO programy VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                   (program_id, code, first.programme, level, form, cycle, faculty_name,
                    member_plans[0].profile, values["semestry"], values["ects"], values["godziny"], values["tytul"],
                    values["praktyka_semestr"], values["praktyka_godziny"], values["praktyka_ects"],
                    values["uchwala"], values["url"], values["zrodlo"]))
        for block in members:
            plan = plans[block]
            db.execute("INSERT INTO bloki VALUES (?, ?, ?, ?, ?, ?, ?)",
                       (block.S, cycle, program_id, block.name, plan.total_hours, plan.total_ects,
                        plan_url(block.W, block.K, block.S, cycle)))
            db.executemany("INSERT INTO plan VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                           [(block.S, cycle, row.semester, row.mk, row.name, row.unit, row.unit_name, row.lecture,
                             row.exercises, row.laboratory, row.project, row.hours, row.ects, int(row.exam),
                             row.obligatory, row.card_format) for row in plan.rows])

    # Karty: każda para (mk, cykl) z planów. Plik strony tego rocznika istnieje — karta własna (osoby z niej);
    # nie istnieje — treść i osoby z najbliższego cyklu, który ma plik (najpierw nowszego), `osoby_cykl` = tamten cykl.
    # Sekcje (i indeks pełnotekstowy) współdzielimy między cyklami tylko przy identycznej treści stron.
    sources = pobieranie.card_sources(plans)
    formats = {(row.mk, cycle_name(block.year)): row.card_format for block, plan in plans.items() for row in plan.rows
               if row.mk}
    parsed: dict[tuple[str, str], object] = {}
    stored: dict[tuple[str, str], str] = {}  # (mk, rok strony) → cykl, pod którym są jej sekcje
    digests: dict[tuple[str, str], str] = {}  # (mk, skrót treści sekcji) → cykl z tymi sekcjami
    cards = aliases = 0
    years_of: dict[str, list[str]] = defaultdict(list)
    for mk, year in sources:
        years_of[mk].append(year)
    for (mk, year), source in sorted(sources.items()):
        chosen = pobieranie.nearest_page(mk, year, years_of[mk], source)
        if chosen is None:
            continue
        file = pobieranie.card_path(mk, chosen)
        if (mk, chosen) not in parsed:
            parsed[(mk, chosen)] = parse_card(file.read_text(encoding="utf-8"))
        card = parsed[(mk, chosen)]
        if not card.title:
            continue
        fetched = date.fromtimestamp(os.path.getmtime(file)).isoformat()
        sections_cycle = stored.get((mk, chosen))
        fresh = sections_cycle is None
        if fresh:
            digest = hashlib.sha1(repr(sorted(card.all_sections().items())).encode("utf-8")).hexdigest()
            sections_cycle = digests.get((mk, digest))
            fresh = sections_cycle is None
            sections_cycle = sections_cycle or cycle_name(chosen)
            digests.setdefault((mk, digest), sections_cycle)
            stored[(mk, chosen)] = sections_cycle
        insert_card(db, mk, cycle_name(year), sections_cycle, card, formats.get((mk, cycle_name(year))),
                    fetched, sections=fresh, people=cycle_name(chosen))
        cards += 1
        aliases += chosen != year
    # Karty pobrane w locie dla przedmiotów spoza bloków aktywnych (inny cykl) — też zostają.
    for file in sorted(pobieranie.CARDS_DIR.glob("*/*.html")):
        year, mk = file.parent.name, file.stem
        if (mk, year) in sources:
            continue
        card = parse_card(file.read_text(encoding="utf-8"))
        if card.title:
            insert_card(db, mk, cycle_name(year), cycle_name(year), card, None,
                        date.fromtimestamp(os.path.getmtime(file)).isoformat())
            cards += 1
    # Tytuł zawodowy programu z kart (gdy nie ma go z uchwały).
    db.execute("UPDATE programy SET tytul = (SELECT k.tytul FROM bloki b JOIN plan p ON p.blok = b.blok AND "
               "p.cykl = b.cykl JOIN karty k ON k.mk = p.mk AND k.cykl = p.cykl WHERE b.program = programy.id AND "
               "k.tytul IS NOT NULL AND k.tytul != '' LIMIT 1) WHERE tytul IS NULL")
    usos = _usos_programmes(db)
    extra = {"efekty": _outcomes(db, blocks), "terminy": _terms(db)}
    extra.update(_faculty_data(db, {item["krk"]: item["skrot"] for item in faculties.values()}))
    extra["szkola_doktorska"] = _doctoral(db, program_id)
    db.commit()
    db.close()
    extra["semestry_poprawione"] = len(fix_semesters(temporary))
    temporary.replace(path)
    dropped = _drop_corpus_tables(corpus_db)
    _report(path, len(groups), cards, aliases, usos, report_rows, dropped, extra)
    from .dociaganie import update_report

    update_report(REPORT, path)
    return 0


def fix_semesters(path: Path) -> list[tuple[int, int, int]]:
    """Liczba semestrów w metryczce programu = liczba semestrów siatki planu (plan wspólny i specjalności, bez bloków
    roboczych i grup wyboru). Najwyższy numer semestru ze wszystkich bloków zawyżał ją, gdy blok pominięty („Nowa grupa
    raportowa” na MiBM, II st.) miał wiersze na semestrze, którego plan nie ma (4 zamiast 3 przy 90 ECTS).
    Wynik: (id programu, było, jest)."""
    store = Studia(path)
    # Tylko metryczki z planu w KRK: liczba semestrów z uchwały Senatu (BIP) jest urzędowa i zostaje.
    changed = [(row.id, row.semesters, row.plan_semesters) for row in store.rows
               if row.plan_semesters and row.semesters != row.plan_semesters and row.source == "KRK"]
    if changed:
        db = sqlite3.connect(path)
        try:
            db.executemany("UPDATE programy SET semestry = ? WHERE id = ?", [(new, ident) for ident, _, new in changed])
            db.commit()
        finally:
            db.close()
    return changed


def _outcomes(db: sqlite3.Connection, blocks: list[pobieranie.BlockRef]) -> int:
    """Efekty kierunkowe bloków z pobranych stron EFK=T (data/raw/krk/efekty)."""
    from .krk import outcomes

    count = 0
    for block in blocks:
        if block.outcomes_path.exists():
            rows = outcomes(block.outcomes_path.read_text(encoding="utf-8"))
            db.executemany("INSERT INTO efekty_kierunkowe VALUES (?, ?, ?, ?, ?)",
                           [(block.S, cycle_name(block.year), row.symbol, row.text, row.prk) for row in rows])
            count += bool(rows)
    return count


def _terms(db: sqlite3.Connection) -> int:
    """Semestry z kalendarza USOS (data/raw/usos/terminy.json z `studia terminy`)."""
    from .usos import TERMS

    if not TERMS.exists():
        return 0
    rows = [(term["id"], (term.get("name") or {}).get("pl") or term["id"], term["start_date"], term["end_date"],
             term.get("finish_date") or term["end_date"])
            for term in json.loads(TERMS.read_text(encoding="utf-8")) if re.search(r"-[ZL]$", term["id"])]
    db.executemany("INSERT OR REPLACE INTO terminy VALUES (?, ?, ?, ?, ?)", rows)
    return len(rows)


def _faculty_data(db: sqlite3.Connection, faculty_short: dict[str, str]) -> dict[str, int]:
    """Wykaz formularzy i zagadnienia na egzamin dyplomowy z plików pobranych przez `studia wydzialy`."""
    from . import wydzialy

    config = wydzialy.load_config()
    forms = wydzialy.forms(config)
    from .tytuly import display_title, overrides

    known = overrides()
    db.executemany("INSERT INTO formularze VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                   [(form.wydzial, form.tytul, form.sprawa, form.kategoria, form.plik, form.format, form.url,
                     form.strona, form.kierunek, form.stopien, int(form.uczelniany),
                     display_title(form.tytul, form.plik, form.sprawa, form.kategoria, known)) for form in forms])
    topics = wydzialy.topics(config, faculty_short)
    db.executemany("INSERT INTO zagadnienia VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                   [(topic.kierunek, topic.stopien, topic.blok, topic.sekcja, topic.numer, topic.tresc, topic.wydzial,
                     topic.tytul, topic.url, topic.strona, topic.zrodlo, topic.mk) for topic in topics])
    return {"formularze": len(forms), "zagadnienia": len(topics),
            "zagadnienia_kierunki": len({(topic.kierunek, topic.stopien) for topic in topics})}


def _doctoral(db: sqlite3.Connection, last_id: int) -> int:
    """Program Szkoły Doktorskiej z uchwały Senatu (corpus/wydzialy.yaml, `szkola_doktorska`): program na każdy
    aktywny cykl, jeden blok, przedmioty z wykazu zajęć, karty z treściami programowymi i efekty uczenia się."""
    from ..corpus import pdftext
    from . import doktorska, wydzialy

    config = wydzialy.load_config().get("szkola_doktorska")
    path = wydzialy.source_file(config) if config else None
    if path is None:
        return 0
    programme = doktorska.parse(pdftext.extract_pages(path))
    if not programme.courses:
        return 0
    names = [course.name for course in programme.courses]
    fetched = date.fromtimestamp(os.path.getmtime(path)).isoformat()
    db.execute("INSERT INTO kierunki VALUES (?, ?, ?)", (doktorska.CODE, "PRz", doktorska.NAME))
    for offset, year in enumerate(config.get("cykle") or [], start=1):
        cycle = cycle_name(year)
        program_id = last_id + offset
        db.execute("INSERT INTO programy VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                   (program_id, doktorska.CODE, doktorska.NAME, doktorska.LEVEL, "stacjonarne", cycle,
                    "Politechnika Rzeszowska (Szkoła Doktorska)", None, programme.semesters, programme.total_ects,
                    programme.total_hours, None, None, None, None, config["uchwala"], config["strona"],
                    "uchwała Senatu (Szkoła Doktorska)"))
        db.execute("INSERT INTO bloki VALUES (?, ?, ?, ?, ?, ?, ?)",
                   (doktorska.CODE, cycle, program_id, doktorska.NAME, programme.total_hours, programme.total_ects,
                    config["strona"]))
        db.executemany("INSERT INTO plan VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                       [(doktorska.CODE, cycle, course.semester, doktorska.course_id(course.name, names), course.name,
                         course.unit, None, course.lecture, course.exercises, course.laboratory, course.project,
                         course.hours, 0, int(course.exam), "", None) for course in programme.courses])
        db.executemany("INSERT INTO efekty_kierunkowe VALUES (?, ?, ?, ?, ?)",
                       [(doktorska.CODE, cycle, symbol, text, prk) for symbol, text, prk in programme.outcomes])
        for name in sorted(set(names)):
            mk = doktorska.course_id(name, names)
            db.execute("INSERT INTO karty VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                       (mk, cycle, cycle_name(config["cykle"][0]), name, None, "obowiązkowy", None, None, None, None,
                        "", None, config["strona"], fetched))
    first = cycle_name(config["cykle"][0])
    outcome_text = dict((symbol, text) for symbol, text, _ in programme.outcomes)
    for name in sorted(set(names)):
        mk = doktorska.course_id(name, names)
        effects, content = programme.contents.get(name, ("", ""))
        sections = {"tresci": content.replace(" • ", "\n• ").strip()}
        if effects:
            sections["efekty"] = "\n".join(f"{symbol}: {outcome_text.get(symbol, '')}".strip(": ")
                                           for symbol in re.findall(r"K_[WUK]\d{2}", effects))
        for section, text in sections.items():
            if text:
                db.execute("INSERT INTO karty_sekcje VALUES (?, ?, ?, ?)", (mk, first, section, text))
                db.execute("INSERT INTO karty_fts VALUES (?, ?, ?, ?, ?)", (mk, first, section, name, text))
    return len(config.get("cykle") or [])


def _bip_programs() -> dict[tuple[str, str, str, str, str], dict]:
    """Część 1 programów z uchwał Senatu (klucz: nazwa, stopień, forma, cykl, wydział)."""
    if not BIP_PROGRAMS.exists():
        return {}
    found = {}
    for item in json.loads(BIP_PROGRAMS.read_text(encoding="utf-8")):
        found[(key(item["name"]), item["level"], item["form"], item["cycle"], item["faculty"])] = item
    return found


def _usos_programmes(db: sqlite3.Connection) -> int:
    if not USOS_PROGRAMS.exists():
        return 0
    rows = json.loads(USOS_PROGRAMS.read_text(encoding="utf-8"))
    db.executemany("INSERT OR REPLACE INTO usos_programy VALUES (?, ?, ?, ?, ?, ?, ?)",
                   [(row["id"], row.get("nazwa"), row.get("kierunek"), row.get("stopien"), row.get("forma"),
                     row.get("wydzial"), row.get("uwagi")) for row in rows])
    return sum(1 for row in rows if row.get("kierunek"))


def _drop_corpus_tables(corpus_db: Path) -> list[str]:
    """Dawne tabele programów w korpusie prawnym (przed magazynem studiów) — usuwamy."""
    if not corpus_db.exists():
        return []
    db = sqlite3.connect(corpus_db)
    try:
        names = [row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name IN "
                                              "('programs', 'courses')")]
        for name in names:
            db.execute(f"DROP TABLE {name}")
        db.commit()
        if names:
            db.execute("VACUUM")
        return names
    finally:
        db.close()


def _report(path: Path, programmes: int, cards: int, aliases: int, usos: int, mismatches: list[str],
            dropped: list[str], extra: dict[str, int] | None = None) -> None:
    db = sqlite3.connect(path)
    try:
        per_faculty = db.execute(
            "SELECT k.wydzial, COUNT(DISTINCT p.id), COUNT(DISTINCT b.blok || b.cykl), "
            "(SELECT COUNT(*) FROM plan pl JOIN bloki bb ON bb.blok = pl.blok AND bb.cykl = pl.cykl JOIN programy pp "
            " ON pp.id = bb.program JOIN kierunki kk ON kk.kod = pp.kierunek WHERE kk.wydzial = k.wydzial), "
            "(SELECT COUNT(DISTINCT pl.mk || '/' || pl.cykl) FROM plan pl JOIN bloki bb ON bb.blok = pl.blok AND "
            " bb.cykl = pl.cykl JOIN programy pp ON pp.id = bb.program JOIN kierunki kk ON kk.kod = pp.kierunek "
            " WHERE kk.wydzial = k.wydzial AND pl.mk IS NOT NULL), "
            "(SELECT COUNT(DISTINCT ka.mk || '/' || ka.cykl) FROM karty ka JOIN plan pl ON pl.mk = ka.mk AND "
            " pl.cykl = ka.cykl JOIN bloki bb ON bb.blok = pl.blok AND bb.cykl = pl.cykl JOIN programy pp ON "
            " pp.id = bb.program JOIN kierunki kk ON kk.kod = pp.kierunek WHERE kk.wydzial = k.wydzial) "
            "FROM kierunki k JOIN programy p ON p.kierunek = k.kod JOIN bloki b ON b.program = p.id "
            "GROUP BY k.wydzial ORDER BY k.wydzial").fetchall()
        bip = db.execute("SELECT COUNT(*) FROM programy WHERE zrodlo LIKE '%BIP%'").fetchone()[0]
        sections = db.execute("SELECT COUNT(*) FROM karty_sekcje").fetchone()[0]
    finally:
        db.close()
    lines = ["# Magazyn studiów", "",
             f"Raport generuje `python -m prz_asystent.studia buduj` ({date.today().isoformat()}). Baza: "
             f"`{path.as_posix()}` — poza indeksem wyszukiwania przepisów. Źródła: publiczny KRK (plany i karty "
             "przedmiotów, cykle aktywne), część 1 programów z uchwał Senatu dla 2026/2027 (BIP), słownik programów "
             "USOS.", "",
             f"Programy (kierunek, stopień, forma, cykl): {programmes}, w tym z danymi z uchwał Senatu: {bip}. Karty "
             f"(przedmiot, cykl): {cards}, z czego {aliases} wspólnych ze starszym albo nowszym cyklem "
             f"(deduplikacja). Sekcje kart: {sections}. Programy USOS przypisane do kierunków KRK: {usos}.", "",
             "| Wydział | Programy | Bloki w cyklach | Wiersze planów | Karty potrzebne (przedmiot, cykl) | Karty w "
             "magazynie |", "|---|---|---|---|---|---|"]
    lines += [f"| {faculty} | {count} | {blocks} | {rows} | {needed} | {have} |"
              for faculty, count, blocks, rows, needed, have in per_faculty]
    if extra:
        lines += ["", "## Dane wydziałów, kalendarz i Szkoła Doktorska", "",
                  f"- efekty kierunkowe: {extra.get('efekty', 0)} bloków w cyklach z tabelą efektów (KRK, EFK=T);",
                  f"- formularze (wykaz, decyzja 3): {extra.get('formularze', 0)} pozycji;",
                  f"- zagadnienia na egzamin dyplomowy: {extra.get('zagadnienia', 0)} zagadnień dla "
                  f"{extra.get('zagadnienia_kierunki', 0)} par (kierunek, stopień);",
                  f"- semestry z kalendarza USOS: {extra.get('terminy', 0)};",
                  f"- Szkoła Doktorska (uchwała Senatu): programy w {extra.get('szkola_doktorska', 0)} cyklach."]
    if mismatches:
        lines += ["", "## Kontrola: łączna liczba godzin z uchwały a suma planu w KRK", "",
                  "Rozbieżność trafia tylko do raportu; w odpowiedzi liczby z uchwały (część 1), przedmioty z KRK.",
                  "", "| Kierunek | Stopień | Forma | Cykl | Uchwała | KRK (bloki) |", "|---|---|---|---|---|---|",
                  *mismatches]
    if dropped:
        lines += ["", f"Usunięte z korpusu prawnego dawne tabele programów: {', '.join(dropped)}."]
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[4:6]))


def show_programme(name: str) -> int:
    store = Studia()
    found = store.find(name)
    if not found:
        print("Nie ma takiego kierunku w magazynie (python -m prz_asystent.studia buduj).")
        return 1
    for row in found:
        print(f"## {row.name} ({row.code}), {row.level}, {row.form}, cykl {row.cycle} — {row.faculty}; {row.resolution}")
        kinds = ", ".join(f"{name} ({row.kinds.get(ident) or 'bez rodzaju'})" for ident, name in row.blocks.items())
        print(f"   semestry {row.semesters} (z planu {row.plan_semesters}, start "
              f"{'lato' if row.summer_start else 'zima'}), ECTS {row.ects}, godziny {row.hours}, tytuł {row.title}; "
              f"bloki: {kinds}")
        for course in row.courses[:400]:
            block = f" [{course.block}]" if course.block else (" [do wyboru]" if course.choice else "")
            print(f"   {course.semester}. {course.name} (mk {course.mk}): {course.hours} godz. (W {course.lecture}, "
                  f"C {course.exercises}, L {course.laboratory}, P {course.project}), {course.ects:g} ECTS, "
                  f"{course.assessment}{block}")
    return 0
