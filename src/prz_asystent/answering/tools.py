"""Narzędzia z danych studiów i przepisów, bez modelu językowego (Etap 2 rozwoju):

- pulpit startowy według roli z profilu USOS (`dashboard`);
- kalkulator „co mnie czeka, jeśli nie zdam?” (`calculator`): dług ECTS wobec limitu z § 42 regulaminu studiów, opłata
  za powtarzanie (godziny z planu × stawka wydziału z zał. 4), przedmioty kontynuowane w kolejnym semestrze, formularze;
- powiązanie zagadnień dyplomowych z przedmiotami kierunku (`linked_topics`) dla trenera obrony;
- wyszukiwarka treści kształcenia (`content_search`): „gdzie na moim kierunku jest Python?”;
- porównanie specjalności i przedmiotów do wyboru (`compare`).

Każde narzędzie zwraca słownik gotowy dla aplikacji (karta) i krótki tekst odpowiedzi; rozmowa wywołuje je przez
`answer` (pytanie → narzędzie), a aplikacja rysuje kartę z pola `narzedzie` odpowiedzi.
"""

from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass, field, replace
from datetime import date
from functools import lru_cache
from typing import Any

from ..programs.match import Studies, matching_courses, programs_for, speciality_core, without_program
from ..retrieval.catalog import Catalog, Entry
from ..studia.store import CourseRow, ProgramRow, Studia, _connect
from . import fees
from .people import courses_word
from .studies import current_semester
from .subjects import _content_words

DEBT_LIMIT = 8  # dług dopuszczalny w semestrze (regulamin studiów, § 42 ust. 2)
LEVELS = {"pierwszego stopnia": "I st.", "drugiego stopnia": "II st."}
# Przepisy, na które powołuje się kalkulator (dzieło, jednostka).
CALC_RULES = (("regulamin-studiow", "§42/ust2"), ("regulamin-studiow", "§42/ust3"), ("regulamin-studiow", "§42/ust9"),
              ("zasady-oplat", "§16"))

_FAIL = re.compile(r"\bco\s+(?:je[śs]li|jak|gdy|będzie|mnie\s+czeka|się\s+stanie|grozi)\b[^?]*\b(?:nie\s+zda|nie\s+zalicz"
                   r"|oblej|obla|uwal)\w*|\bmam\s+warun\w*\s+z\b|\bkalkulator\w*|\b(?:nie\s+zda(?:m|łem|łam)|oblał[ae]m"
                   r"|uwalił[ae]m)\b[^?]*\bco\b|\bdług\w*\s+ECTS\b.*\b(?:ile|limit|mogę)", re.IGNORECASE)
_CONTENT = re.compile(r"\bgdzie\b[^?]{0,60}\b(?:jest|są|będzie|uczą|ucz[ęy]\s+się|naucz\w*|mam)\b"
                      r"|\bna\s+(?:jakich|których|jakim|którym)\s+(?:przedmio|zajęci)\w*"
                      r"|\b(?:jakie|które|jaki|który)\s+przedmio\w*\s+(?:uczą|uczy|dotycz|obejmuj|zawiera)\w*"
                      r"|\bczego\s+(?:się\s+)?naucz\w*\s+o\b|\bna\s+(?:jakim|którym|jakich|których)\s+kierunk\w*",
                      re.IGNORECASE)
_EVERYWHERE = re.compile(r"\bna\s+(?:jakim|którym|jakich|których)\s+kierunk\w*|\bna\s+PRz\b|\bna\s+politechnice\b",
                         re.IGNORECASE)
_COMPARE = re.compile(r"\bspecjalnoś\w*\b[^?:]*\b(?:porówn|różni|wybra|wybier|lepsz)\w*"
                      r"|\b(?:porówn|różni|wybra|wybier)\w*\b[^?:]*\bspecjalnoś\w*"
                      r"|\b(?:jak[aąi]|któr[aąe]|jakie\s+są)\s+specjalnoś\w*", re.IGNORECASE)
_ELECTIVES = re.compile(r"\b(?:do\s+wyboru|obieraln\w*|wybieraln\w*)\b", re.IGNORECASE)
_ASK_WORDS = {"gdzie", "kieru", "moim", "mojej", "moich", "naucz", "nauce", "ucza", "uczą", "jest", "bedzi", "będzi",
              "polit", "jakim", "ktory", "który", "jakic", "czego", "temat", "zagad", "cos", "coś"}


def asks_fail(question: str) -> bool:
    return bool(_FAIL.search(question))


def asks_content(question: str) -> bool:
    return bool(_CONTENT.search(question)) and not re.search(r"\bformularz|\bwnios|\bpodani|\bdziekanat", question, re.I)


def asks_compare(question: str) -> bool:
    if re.search(r"\(specjalność:", question):  # wybór specjalności przyciskiem — to pytanie o listę zajęć
        return False
    return bool(_COMPARE.search(question)) or bool(_ELECTIVES.search(question) and re.search(
        r"\bczym\b|\bróżni\w*|\bporówn\w*|\bjakie\s+(?:mam|są)\b", question, re.IGNORECASE))


def _program(store: Studia, found: Studies) -> ProgramRow | None:
    if not found.name:
        return None
    if not found.cycle:
        cycles = sorted({row.cycle for row in store.find(found.name, found.level, found.form, code=found.code)})
        if not cycles:
            return None
        found = replace(found, cycle=cycles[-1])
    rows = programs_for(found, store)
    return next((row for row in rows if row.form == "stacjonarne"), rows[0]) if rows else None


def _label(row: ProgramRow) -> str:
    return f"{row.name} ({LEVELS.get(row.level, row.level)}, {row.form}, cykl {row.cycle})"


def _course(course: CourseRow) -> dict[str, Any]:
    return {"nazwa": course.name, "mk": course.mk, "semestr": course.semester, "godziny": course.hours,
            "ects": course.ects, "zaliczenie": course.assessment, "blok": course.block}


# --- kalkulator „co, jeśli nie zdam?”

_PART = re.compile(r"\s+(\d+|I{1,3}|IV|V|VI)$")
_ROMAN = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6}


def _base(name: str) -> tuple[str, int | None]:
    match = _PART.search(name)
    if not match:
        return name.lower(), None
    part = match.group(1)
    return name[: match.start()].lower(), int(part) if part.isdigit() else _ROMAN[part]


def continued(course: CourseRow, later: list[CourseRow], store: Studia, cycle: str) -> str | None:
    """Przedmiot kolejnego semestru, który kontynuuje `course` (§ 42 ust. 3): kolejna część o tej samej nazwie
    („Matematyka 1” → „Matematyka 2”) albo przedmiot, którego wymagania wstępne w karcie wymieniają nazwę `course`."""
    name, part = _base(course.name)
    for other in later:
        other_name, other_part = _base(other.name)
        if other_name == name and part is not None and other_part == part + 1:
            return other.name
    plain = re.sub(r"\s+", " ", _PART.sub("", course.name)).lower()
    if len(plain) < 8:
        return None
    for other in later:
        card = store.card(other.mk, cycle, fetch=False) if other.mk else None
        if card is not None and plain in re.sub(r"\s+", " ", card.sections.get("wymagania", "")).lower():
            return other.name
    return None


def calculator(store: Studia, catalog: Catalog, found: Studies, day: date, question: str = "",
               semester: int | None = None, chosen_names: set[str] | None = None) -> dict[str, Any] | None:
    """Dane kalkulatora dla semestru osoby: przedmioty z ECTS, godzinami i opłatą za powtarzanie, limit długu,
    przedmioty kontynuowane, formularze wydziału. Sumy liczy aplikacja po zaznaczeniu przedmiotów (i funkcja `totals`)."""
    row = _program(store, found)
    if row is None:
        return None
    number = semester or current_semester(found, store, day)[0]
    if not number:
        return None
    plan = row.semester_plan(found.block, number)
    courses = {course.name: course for course in plan.courses if course.ects}
    if not courses:
        return None
    later = [course for course in row.courses_in(found.block) if course.semester == number + 1]
    rates = fees.rates(catalog, row.cycle) if row.cycle not in fees.OLD_CYCLES else None
    rate = rates.of(row.faculty) if rates is not None and row.form == "stacjonarne" else None
    chosen = chosen_names if chosen_names is not None else (
        {course.name for course in matching_courses(question, replace(row, courses=list(courses.values())),
                                                    exclude=found.name)} if question else set())
    items = []
    for course in courses.values():
        items.append({**_course(course), "oplata": round(course.hours * rate, 2) if rate else None,
                      "kontynuacja": continued(course, later, store, row.cycle), "wybrany": course.name in chosen})
    short = getattr(store, "faculty_of", {}).get(row.code)
    forms = [{"tytul": form.title, "url": form.url, "format": form.format, "sprawa": form.matter}
             for form in store.forms(short, ["dlug", "powtarzanie"])][:4] if short else []
    return {"rodzaj": "kalkulator", "program": _label(row), "kierunek": row.name, "cykl": row.cycle, "semestr": number,
            "limit": DEBT_LIMIT, "stawka": rate, "wydzial": short, "forma": row.form, "przedmioty": items,
            "formularze": forms, "specjalnosc": row.blocks.get(found.block) if row.speciality(found.block) else None,
            "bez_specjalnosci": not plan.complete}


def totals(data: dict[str, Any], names: list[str] | None = None) -> dict[str, Any]:
    """Wynik dla wybranych przedmiotów (tak samo liczy aplikacja): dług ECTS, status wobec limitu, opłata, kontynuacje."""
    picked = [item for item in data["przedmioty"] if (item["nazwa"] in names if names is not None else item["wybrany"])]
    debt = sum(item["ects"] for item in picked)
    blocked = [item for item in picked if item["kontynuacja"]]
    fee = sum(item["oplata"] for item in picked) if picked and all(item["oplata"] is not None for item in picked) else None
    return {"wybrane": [item["nazwa"] for item in picked], "dlug": debt, "w_limicie": debt <= data["limit"],
            "oplata": fee, "kontynuowane": [(item["nazwa"], item["kontynuacja"]) for item in blocked]}


def _money(value: float) -> str:
    return f"{value:,.2f}".replace(",", " ").replace(".00", "").replace(".", ",")


def calculator_text(data: dict[str, Any]) -> str:
    result = totals(data)
    if not result["wybrane"]:
        return (f"Kalkulator dla {data['semestr']}. semestru ({data['kierunek']}): zaznacz poniżej przedmioty, których "
                f"możesz nie zaliczyć — policzę dług ECTS wobec limitu {data['limit']} ECTS [1], opłatę za powtarzanie "
                "i wskażę wniosek.")
    lines = []
    for item in data["przedmioty"]:
        if item["nazwa"] in result["wybrane"]:
            fee = f", powtarzanie: {item['godziny']} godz. × {_money(data['stawka'])} zł = {_money(item['oplata'])} zł" \
                if item["oplata"] is not None else ""
            lines.append(f"- {item['nazwa']} — {item['ects']:g} ECTS{fee}")
    status = (f"mieścisz się w limicie długu dopuszczalnego ({data['limit']} ECTS w semestrze) — możliwy wpis na kolejny "
              "semestr z długiem [1]" if result["w_limicie"] else
              f"przekraczasz limit długu dopuszczalnego ({data['limit']} ECTS w semestrze) [1] — bez zaliczenia części "
              "zajęć grozi powtarzanie semestru albo skreślenie; decyzję podejmuje dziekan")
    parts = ["Niezaliczone przedmioty:\n" + "\n".join(lines),
             f"Dług: {result['dlug']:g} ECTS — {status}."]
    if result["kontynuowane"]:
        parts.append("Uwaga — dług nie może wynikać z zajęć kontynuowanych w następnym semestrze [2]:\n" + "\n".join(
            f"- {name} → {following}" for name, following in result["kontynuowane"]))
    if result["oplata"] is not None:
        parts.append(f"Opłata za powtarzanie razem: {_money(result['oplata'])} zł (godziny z planu × stawka wydziału) "
                     "[3], [4].")
    elif data["forma"] != "stacjonarne":
        parts.append("Na studiach niestacjonarnych opłatę za powtarzanie ustala dziekan [4].")
    if data["formularze"]:
        parts.append("Wniosek do pobrania jest na karcie poniżej.")
    return "\n\n".join(parts)


def calc_entries(catalog: Catalog, day: date) -> list[Entry]:
    """Przepisy kalkulatora obowiązujące w dniu `day` (w kolejności CALC_RULES; brakujące pomijamy)."""
    allowed = catalog.in_force(day)
    found = []
    for work, unit in CALC_RULES:
        entry = next((entry for index, entry in enumerate(catalog.entries)
                      if allowed[index] and entry.work == work and entry.unit == unit), None)
        if entry is not None:
            found.append(entry)
    return found


# --- trener obrony: zagadnienia powiązane z przedmiotami kierunku

_TOPIC_STOP = {"defin", "własn", "przyk", "pojęc", "podst", "rodza", "omówi", "omów", "wymie", "scha", "chara", "metod",
               "zasad", "zasto", "budow", "dział", "oraz", "anali", "proce", "syste", "eleme", "klasy", "wybra", "ogóln",
               "różni", "poda", "podać", "opisa", "przed", "wyjaś", "czym", "jakie", "jest", "typy", "model"}


def _stems(text: str) -> set[str]:
    return {word[:5] for word in re.findall(r"[^\W\d_]{4,}", text.lower())}


LINKS_TABLE = "zagadnienia_powiazania"


def save_links(store: Studia) -> tuple[int, int]:
    """Powiązania zagadnień z przedmiotami wszystkich kierunków zapisane w magazynie (tabela `zagadnienia_powiazania`),
    żeby trener obrony nie liczył ich przy pierwszym pytaniu. Zwraca (powiązane, wszystkie zagadnienia)."""
    pairs = sorted({(row.code, row.level) for row in store.rows})
    rows, linked, total = [], 0, 0
    for code, level in pairs:
        topics = store.topics(code, level)
        if not topics:
            continue
        links = _compute_links(store, code, level)
        total += len(topics)
        linked += len(links)
        rows += [(code, level, index, name, mk, cycle, semester) for index, found in links.items()
                 for name, mk, cycle, semester in found]
    db = sqlite3.connect(store.path)
    try:
        with db:
            db.execute(f"DROP TABLE IF EXISTS {LINKS_TABLE}")
            db.execute(f"CREATE TABLE {LINKS_TABLE} (kierunek TEXT, stopien TEXT, pozycja INTEGER, nazwa TEXT, mk TEXT, "
                       "cykl TEXT, semestr INTEGER)")
            db.executemany(f"INSERT INTO {LINKS_TABLE} VALUES (?, ?, ?, ?, ?, ?, ?)", rows)
            db.execute(f"CREATE INDEX {LINKS_TABLE}_klucz ON {LINKS_TABLE} (kierunek, stopien)")
    finally:
        db.close()
    _topic_links.cache_clear()
    return linked, total


@lru_cache(maxsize=128)
def _topic_links(store: Studia, code: str, level: str | None) -> dict[int, list[tuple[str, str, str, int]]]:
    """Powiązania z tabeli magazynu (polecenie `studia powiazania`), a bez niej — liczone przy pierwszym odczycie."""
    if level is not None and store.path.exists():
        db = _connect(store.path)
        try:
            saved = db.execute(f"SELECT pozycja, nazwa, mk, cykl, semestr FROM {LINKS_TABLE} WHERE kierunek = ? AND "
                               "stopien = ? ORDER BY pozycja", (code, level)).fetchall()
            known = db.execute(f"SELECT 1 FROM {LINKS_TABLE} LIMIT 1").fetchone()
        except sqlite3.Error:
            saved, known = [], None
        finally:
            db.close()
        if known:
            links: dict[int, list[tuple[str, str, str, int]]] = {}
            for index, name, mk, cycle, semester in saved:
                links.setdefault(index, []).append((name, mk, cycle, semester))
            return links
    return _compute_links(store, code, level)


def _compute_links(store: Studia, code: str, level: str | None) -> dict[int, list[tuple[str, str, str, int]]]:
    rows = [row for row in store.rows if row.code == code and (level is None or row.level == level)]
    if not rows:
        return {}
    cycle = max(row.cycle for row in rows)
    row = next((r for r in rows if r.cycle == cycle and r.form == "stacjonarne"), None) or \
        next(r for r in rows if r.cycle == cycle)
    courses = {course.name: course for course in row.courses if course.mk}
    skip = re.compile(r"praca\s+dyplomowa|seminarium|praktyk|język\s+obcy|wychowanie\s+fizyczne|przedmiot\s+wybieraln",
                      re.IGNORECASE)
    pool = [course for course in courses.values() if not skip.search(course.name)]
    names = [(course, _stems(course.name) - _TOPIC_STOP) for course in pool]
    by_mk = {course.mk: course for course in pool}
    links: dict[int, list[tuple[str, str, str, int]]] = {}
    for index, topic in enumerate(store.topics(code, level)):
        if topic.mk and topic.mk in by_mk:
            chosen = [by_mk[topic.mk]]
        else:
            stems = _stems(topic.text) - _TOPIC_STOP
            # 1) nazwa przedmiotu zawarta w zagadnieniu albo co najmniej dwa wspólne rdzenie nazwy;
            scored = sorted(((len(own & stems) / len(own), len(own & stems), course) for course, own in names
                             if own and (own <= stems or len(own & stems) >= 2)), key=lambda item: (-item[0], -item[1]))
            chosen = [item[2] for item in scored[:1]]
            if not chosen and stems:
                # 2) treści kart przedmiotów kierunku (pełnotekstowo): trafienie ze wszystkimi wyrazami zagadnienia
                # (do 4 najdłuższych) albo — przy wyszukiwaniu „dowolny wyraz” — z co najmniej dwoma we fragmencie.
                words = sorted({word for word in re.findall(r"[^\W\d_]{5,}", topic.text.lower())
                                if word[:5] in stems}, key=len, reverse=True)[:4]
                for hit in store.search(words, pool, cycle, limit=3):
                    course = by_mk.get(hit.mk)
                    seen = _stems(hit.snippet + " " + hit.name)
                    if course is not None and sum(word[:5] in seen for word in words) >= min(2, len(words)):
                        chosen = [course]
                        break
        if chosen:
            links[index] = [(course.name, course.mk, cycle, course.semester) for course in chosen]
    return links


def linked_topics(store: Studia, code: str, level: str | None) -> dict[int, list[dict[str, Any]]]:
    """Indeks zagadnienia (kolejność `store.topics(code, level)`) → przedmioty kierunku, z których pochodzi (nazwa, kod
    karty, cykl, semestr): powiązanie z bazy (mk) albo dopasowanie po nazwie przedmiotu i treściach kart."""
    return {index: [{"nazwa": name, "mk": mk, "cykl": cycle, "semestr": semester} for name, mk, cycle, semester in found]
            for index, found in _topic_links(store, code, level).items()}


# --- wyszukiwarka treści kształcenia

def _terms(question: str, exclude: str | None) -> list[str]:
    from ..programs.match import without_study_period

    text = re.sub(_EVERYWHERE, " ", without_study_period(without_program(question, exclude)))
    text = re.sub(r"\b(?:rocznik\w*|cykl\w*)?\s*20\d{2}\s*/\s*(?:20)?\d{2}|\b(?:I{1,3}|IV|V)\b|\bstopni\w*|\brocznik\w*"
                  r"|\b(?:nie)?stacjonarn\w*", " ", text)
    words = [word for word in _content_words(text, None) if word[:5] not in _ASK_WORDS and word not in _ASK_WORDS]
    # Skróty i nazwy technologii pisane wielkimi literami albo z cyframi („CAD”, „PLC”, „SQL”, „C++”).
    words += [word.lower() for word in re.findall(r"\b[A-Z][A-Z0-9+#]{1,6}\b", text) if word.lower() not in words
              and word not in ("PRZ", "ECTS")]
    return list(dict.fromkeys(words))


def _teacher(store: Studia, mk: str, cycle: str) -> str | None:
    card = store.card(mk, cycle, fetch=False)
    return card.coordinator if card is not None else None


def content_search(question: str, store: Studia, found: Studies, limit: int = 8) -> dict[str, Any] | None:
    """„Gdzie na moim kierunku jest Python?” — przedmioty programu osoby (albo kierunku z pytania), w których nazwie
    albo treściach, celach i efektach karty jest temat; „na jakim kierunku…” — cała baza (najnowszy cykl)."""
    everywhere = bool(_EVERYWHERE.search(question)) or not found.name
    words = _terms(question, found.name)
    if not words:
        return None
    if everywhere:
        return _search_all(words, store, limit)
    row = _program(store, found)
    if row is None:
        return None
    courses = row.courses_in(found.block)
    by_mk = {course.mk: course for course in courses if course.mk}
    results: dict[str, dict[str, Any]] = {}
    stems = {word[:5] for word in words}
    for course in courses:  # najpierw nazwy przedmiotów
        if course.mk and stems <= {stem for stem in _stems(course.name)} | {w.lower() for w in course.name.split()}:
            results.setdefault(course.mk, {**_course(course), "cykl": row.cycle, "fragment": None,
                                           "sekcja": "nazwa przedmiotu"})
    for hit in store.search(words, courses, row.cycle, limit=limit * 2):
        course = by_mk.get(hit.mk)
        if course is None or (hit.section == "literatura" and hit.mk not in results):
            continue  # sama literatura to nie treść kształcenia
        item = results.setdefault(hit.mk, {**_course(course), "cykl": row.cycle, "fragment": None, "sekcja": None})
        if item["fragment"] is None:
            item["fragment"], item["sekcja"] = " ".join(hit.snippet.split()), item["sekcja"] or hit.section
    found_items = sorted(results.values(), key=lambda item: (item["semestr"], item["nazwa"]))[:limit]
    for item in found_items:
        item["koordynator"] = _teacher(store, item["mk"], row.cycle)
    return {"rodzaj": "tresci", "temat": " ".join(words), "zakres": _label(row), "kierunek": row.name,
            "wyniki": found_items, "kierunki": []}


def _search_all(words: list[str], store: Studia, limit: int) -> dict[str, Any] | None:
    """Cała baza: kierunki (najnowszy cykl), w których kartach jest temat, z przykładowymi przedmiotami."""
    if not store.path.exists():
        return None
    latest = max(store.cycles)
    owners: dict[str, list[ProgramRow]] = {}
    for row in store.rows:
        if row.cycle == latest:
            for course in row.courses:
                if course.mk:
                    owners.setdefault(course.mk, []).append(row)
    terms = " AND ".join(f'"{word[:6]}"*' for word in words)
    db = _connect(store.path)
    try:
        rows = db.execute(
            "SELECT f.mk, f.nazwa, snippet(karty_fts, 4, '', '', ' … ', 18) FROM karty_fts f JOIN karty k ON k.mk = f.mk "
            "AND k.zrodlo_cykl = f.cykl AND k.cykl = ? WHERE karty_fts MATCH ? AND f.sekcja IN ('cel', 'tresci', 'efekty') "
            "ORDER BY bm25(karty_fts) LIMIT 400", (latest, terms)).fetchall()
    except sqlite3.Error:
        return None
    finally:
        db.close()
    programmes: dict[str, dict[str, Any]] = {}
    for mk, name, snippet in rows:
        for row in owners.get(mk, []):
            label = f"{row.name} ({LEVELS.get(row.level, row.level)})"
            item = programmes.setdefault(label, {"kierunek": label, "wydzial": store.faculty_of.get(row.code),
                                                 "przedmioty": {}})
            item["przedmioty"].setdefault(name, {"nazwa": name, "mk": mk, "cykl": latest,
                                                 "fragment": " ".join(snippet.split())})
    if not programmes:
        return None
    ranked = sorted(programmes.values(), key=lambda item: -len(item["przedmioty"]))[:limit]
    for item in ranked:
        item["liczba"] = len(item["przedmioty"])
        item["przedmioty"] = list(item["przedmioty"].values())[:3]
    return {"rodzaj": "tresci", "temat": " ".join(words), "zakres": f"wszystkie kierunki PRz (cykl {latest})",
            "kierunek": None, "wyniki": [], "kierunki": ranked}


def content_text(data: dict[str, Any]) -> str:
    if data["kierunki"]:
        lines = [f"- {item['kierunek']} — {item['liczba']} {courses_word(item['liczba'])}, np. "
                 f"{item['przedmioty'][0]['nazwa']}" for item in data["kierunki"][:6]]
        return (f"Temat „{data['temat']}” jest w kartach przedmiotów na kierunkach (najwięcej przedmiotów najpierw):\n"
                + "\n".join(lines) + "\n\nPrzedmioty z fragmentami kart są na karcie poniżej.")
    if not data["wyniki"]:
        return (f"W kartach przedmiotów programu {data['zakres']} nie ma tematu „{data['temat']}” — ani w nazwach, "
                "ani w treściach kształcenia.")
    count = len(data["wyniki"])
    lines = [f"- {item['nazwa']} (semestr {item['semestr']})" for item in data["wyniki"][:6]]
    return (f"Temat „{data['temat']}” — {count} {courses_word(count)} w programie {data['zakres']}:\n" + "\n".join(lines)
            + "\n\nFragmenty kart i prowadzący są na karcie poniżej; kliknij przedmiot, żeby otworzyć jego kartę.")


# --- porównanie specjalności i przedmiotów do wyboru

def compare(store: Studia, found: Studies, day: date, question: str = "") -> dict[str, Any] | None:
    """Specjalności programu obok siebie (tylko przedmioty różniące — bez wspólnych): liczba przedmiotów, ECTS,
    egzaminy, koordynatorzy, zagadnienia dyplomowe specjalności; albo — pytanie o przedmioty do wyboru — warianty
    do wyboru w semestrze osoby."""
    row = _program(store, found)
    if row is None:
        return None
    if _ELECTIVES.search(question) and not re.search(r"\bspecjalnoś", question, re.IGNORECASE):
        return _electives(store, row, found, day)
    if len(row.specialities) < 2:
        return _electives(store, row, found, day)
    topics = store.topics(row.code, row.level)
    columns = []
    for ident, name in sorted(row.specialities.items(), key=lambda item: speciality_core(item[1])):
        own = {course.name: course for course in row.courses if ident in course.blocks
               and not set(course.blocks) & (row.base | (set(row.specialities) - {ident}))}
        courses = sorted(own.values(), key=lambda course: (course.semester, course.name))
        people: dict[str, int] = {}
        for course in courses:
            card = store.card(course.mk, row.cycle, fetch=False) if course.mk else None
            for person in re.split(r",\s*(?=(?:prof|dr|mgr|doc)\b)", card.coordinator or "") if card else []:
                if person.strip():
                    people[person.strip()] = people.get(person.strip(), 0) + 1
        core = speciality_core(name)
        mine = [topic for topic in topics if topic.block and (core.lower() in topic.block.lower()
                                                              or topic.block.lower() in name.lower())]
        columns.append({"nazwa": core, "blok": ident, "przedmioty": [_course(course) for course in courses],
                        "liczba": len(courses), "ects": sum(course.ects for course in courses),
                        "egzaminy": sum(course.assessment == "egzamin" for course in courses),
                        "godziny": sum(course.hours for course in courses),
                        "osoby": [name for name, _ in sorted(people.items(), key=lambda item: -item[1])[:3]],
                        "zagadnienia": len(mine)})
    return {"rodzaj": "porownanie", "tryb": "specjalnosci", "program": _label(row), "kierunek": row.name,
            "cykl": row.cycle, "kolumny": columns}


def _electives(store: Studia, row: ProgramRow, found: Studies, day: date) -> dict[str, Any] | None:
    number = current_semester(found, store, day)[0]
    semesters = [number] if number else sorted({course.semester for course in row.courses if course.choice})
    groups = []
    for semester in semesters:
        plan = row.semester_plan(found.block, semester)
        by_slot: dict[str, list[CourseRow]] = {}
        for option in plan.options:
            by_slot.setdefault(plan.slot(option) or "Przedmioty do wyboru", []).append(option)
        for slot, options in by_slot.items():
            items = []
            for option in options:
                card = store.card(option.mk, row.cycle, fetch=False) if option.mk else None
                label = option.name[len(slot):].strip(" -–:") if option.name.lower().startswith(slot.lower()) else option.name
                goal = " ".join((card.sections.get("cel", "") if card else "").split())[:220]
                items.append({**_course(option), "etykieta": label or option.name, "cykl": row.cycle,
                              "koordynator": card.coordinator if card else None, "cel": goal})
            groups.append({"semestr": semester, "miejsce": slot, "warianty": items})
    if not groups:
        return None
    return {"rodzaj": "porownanie", "tryb": "do_wyboru", "program": _label(row), "kierunek": row.name,
            "cykl": row.cycle, "grupy": groups[:8], "kolumny": []}


def compare_text(data: dict[str, Any]) -> str:
    if data["tryb"] == "do_wyboru":
        lines = [f"- {group['semestr']}. semestr, w miejsce „{group['miejsce']}”: "
                 + ", ".join(item["etykieta"] for item in group["warianty"][:5]) for group in data["grupy"][:5]]
        return (f"Przedmioty do wyboru ({data['kierunek']}) — realizujesz jeden wariant z każdej grupy:\n"
                + "\n".join(lines) + "\n\nCele przedmiotów i koordynatorzy są na karcie poniżej.")
    lines = [f"- {column['nazwa']}: {column['liczba']} {courses_word(column['liczba'])} specjalności, "
             f"{column['egzaminy']} egz., {column['ects']:g} ECTS" for column in data["kolumny"]]
    return (f"{data['kierunek']} ma {len(data['kolumny'])} specjalności. Różnią się tymi przedmiotami (bez "
            "przedmiotów wspólnych):\n" + "\n".join(lines) + "\n\nPrzedmioty każdej specjalności, koordynatorzy "
            "i zagadnienia dyplomowe są w zestawieniu poniżej.")


# --- rozmowa: pytanie → narzędzie

@dataclass
class ToolAnswer:
    text: str
    data: dict[str, Any]
    entries: list[Entry] = field(default_factory=list)  # przepisy do podstawy prawnej (kalkulator)


def answer(question: str, store: Studia, catalog: Catalog, found: Studies, day: date, tool: str | None = None,
           semester: int | None = None, chosen: set[str] | None = None) -> ToolAnswer | None:
    """Narzędzie dla pytania; None — pytanie nie jest do narzędzia albo brakuje danych (zwykła droga odpowiedzi).
    `tool` (kalkulator | specjalnosci | tresci), `semester`, `chosen`: wskazane w rozmowie (resolver)."""
    if (tool == "kalkulator" if tool else asks_fail(question)) and found.name:
        from .studies import asked_semester

        number = semester if tool else asked_semester(question)
        data = calculator(store, catalog, found, day, question if chosen is None else "", number, chosen)
        if data is not None:
            return ToolAnswer(calculator_text(data), data, calc_entries(catalog, day))
    if (tool == "specjalnosci" if tool else asks_compare(question)) and found.name:
        data = compare(store, found, day, question)
        if data is not None:
            return ToolAnswer(compare_text(data), data)
    if tool == "tresci" if tool else asks_content(question):
        data = content_search(question, store, found)
        if data is not None and (data["wyniki"] or data["kierunki"]):
            return ToolAnswer(content_text(data), data)
        if data is not None:
            # W programie osoby tematu nie ma: uczciwa odpowiedź i kierunki, na których jest (zamiast odmowy).
            wider = _search_all(_terms(question, found.name), store, 8)
            lead = (f"W kartach przedmiotów programu {data['zakres']} nie ma tematu „{data['temat']}” — ani w nazwach "
                    "przedmiotów, ani w celach, treściach i efektach kształcenia.")
            if wider is None:
                return ToolAnswer(lead + " Nie ma go też w kartach innych kierunków PRz.", data)
            return ToolAnswer(lead + " " + content_text(wider), wider)
    return None


# --- pulpit startowy

def dashboard(profile: Any, store: Studia, day: date) -> dict[str, Any]:
    """Ekran startowy według roli i kierunku z profilu: podsumowanie bieżącego semestru i kafelki akcji (pytanie
    wysyłane do rozmowy albo — `wpisz` — szablon do uzupełnienia w polu pytania)."""
    role = getattr(profile, "rola", None) if profile is not None and profile.wlaczony else None

    def tile(label: str, question: str, kind: str = "pytanie") -> dict[str, str]:
        return {"etykieta": label, kind: question}

    if role == "pracownik":
        return {"rola": role, "naglowek": "Pulpit pracownika", "podsumowanie": None, "kafelki": [
            tile("Moje przedmioty w tym semestrze", "Jakie przedmioty prowadzi dr … w tym semestrze?", "wpisz"),
            tile("Pensum dydaktyczne", "Jakie jest roczne pensum dydaktyczne nauczyciela akademickiego?"),
            tile("Urlop wypoczynkowy", "Ile dni urlopu wypoczynkowego przysługuje nauczycielowi akademickiemu?"),
            tile("Ocena okresowa", "Jak przebiega ocena okresowa nauczyciela akademickiego?")]}
    if role == "doktorant":
        return {"rola": role, "naglowek": "Pulpit doktoranta", "podsumowanie": None, "kafelki": [
            tile("Program Szkoły Doktorskiej", "Jakie przedmioty są w programie Szkoły Doktorskiej?"),
            tile("Ocena śródokresowa", "Kiedy w szkole doktorskiej przeprowadza się ocenę śródokresową?"),
            tile("Stypendium doktoranckie", "Ile wynosi stypendium doktoranckie?"),
            tile("Zmiana promotora", "Czy doktorant może zmienić promotora?")]}
    mine = profile.studies() if profile is not None and profile.wlaczony else None
    from ..programs.match import studies as resolve

    found = resolve("", store, mine) if mine is not None else Studies()
    row = _program(store, found) if found.name else None
    if row is None:
        return {"rola": role, "naglowek": None, "podsumowanie": None, "kafelki": [],
                "zacheta": "Ustaw kierunek w „Twoje studia”, a pokażę Twój semestr, egzaminy i skróty do narzędzi."
                if profile is not None else None}
    number = current_semester(found, store, day)[0]
    summary = None
    level = LEVELS.get(row.level, row.level)
    if number:
        plan = row.semester_plan(found.block, number)
        courses = [course for course in plan.courses if plan.complete or not course.block]
        names = {course.name for course in courses}
        exams = len({course.name for course in courses if course.assessment == "egzamin"})
        summary = (f"Twój {number}. semestr ({row.name}, {level}): {len(names)} {courses_word(len(names))} · "
                   f"{exams} {'egzamin' if exams == 1 else 'egzaminy' if 2 <= exams <= 4 else 'egzaminów'}"
                   + (f" · {plan.ects:g} ECTS" if plan.complete else " · wybierz specjalność, żeby zobaczyć całość"))
    tiles = [tile("Mój plan i egzaminy w tym semestrze", "Jakie mam zajęcia w tym semestrze?"),
             tile("Kalkulator: co, jeśli nie zdam przedmiotu?", "Kalkulator: co jeśli nie zdam przedmiotu?")]
    if store.topics(row.code, row.level):
        tiles.append(tile("Trener obrony (zagadnienia dyplomowe)", "Jakie są zagadnienia na egzamin dyplomowy?"))
    if len(row.specialities) > 1:
        tiles.append(tile("Porównaj specjalności", "Porównaj specjalności na moim kierunku"))
    elif any(course.choice for course in row.courses):
        tiles.append(tile("Przedmioty do wyboru", "Jakie mam przedmioty do wyboru i czym się różnią?"))
    tiles.append(tile("Wnioski i dziekanat mojego wydziału", "Skąd pobrać wnioski do dziekanatu mojego wydziału?"))
    return {"rola": role or "student", "naglowek": f"{row.name}, {level}", "podsumowanie": summary, "kafelki": tiles,
            "zacheta": None if number else "Nie mogę ustalić bieżącego semestru — ustaw go w „Twoje studia”."}
