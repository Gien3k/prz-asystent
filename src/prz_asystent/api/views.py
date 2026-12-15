"""Dane dla aplikacji: odpowiedź z podstawą prawną, brzmienia przepisu na dzień, historia przepisu i oś czasu."""

from __future__ import annotations

import html
import json
import re
import sqlite3
from datetime import date, timedelta
from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path
from typing import Any
from urllib.parse import quote

from ..answering.assistant import Response
from ..answering.courses import missing_course, same_word
from ..answering.prompt import Source, card_titles, people_heading, validity
from ..answering.question import polish_date
from ..corpus.sync import HISTORY_START
from ..retrieval.catalog import Catalog, Entry, parent_of
from ..retrieval.search import Hit
from ..versions.store import similarity
from .layout import layout

_MARKER = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")
SAME_PROVISION = 0.5  # poniżej tego podobieństwa pod tym samym numerem stał inny przepis
BIP = "https://bip.prz.edu.pl"
ISAP = "https://isap.sejm.gov.pl/isap.nsf/DocDetails.xsp?id=W{journal}{year}{position:07d}"
# Dokumenty, których nowe teksty zaznaczamy na osi czasu (ustawa zmienia się zbyt często, by pokazać każdy tekst).
TIMELINE_WORKS = ("regulamin-studiow", "statut", "regulamin-swiadczen", "zasady-oplat", "regulamin-szkoly-doktorskiej")


class Library:
    """Pliki dokumentów i ich strony źródłowe: link do lokalnej kopii PDF (z numerem strony) i do BIP albo ISAP;
    krótkie nazwy dzieł do wyświetlania („Regulamin studiów” zamiast pełnego tytułu)."""

    def __init__(self, db_path: Path, short: dict[str, str]) -> None:
        db = sqlite3.connect(db_path)
        rows = db.execute("SELECT id, path, origin FROM documents").fetchall()
        db.close()
        self.paths = {document: Path(path) for document, path, _ in rows if path}
        self.origins = {document: origin for document, _, origin in rows}
        self.short = short

    def pdf(self, document: str) -> Path | None:
        path = self.paths.get(document)
        return path if path is not None and path.suffix.lower() == ".pdf" and path.exists() else None

    def pdf_url(self, document: str, page: int | None) -> str | None:
        if self.pdf(document) is None:
            return None
        return f"/dokumenty/{quote(document)}" + (f"#page={page}" if page else "")

    def source_url(self, document: str) -> str | None:
        origin = self.origins.get(document) or ""
        if found := re.fullmatch(r"(DU|MP)/(\d{4})/(\d+)", origin):
            return ISAP.format(journal=found.group(1), year=found.group(2), position=int(found.group(3)))
        if origin.startswith("http"):
            return origin  # strona uczelni spoza BIP (np. porozumienia na stronach dla studentów)
        return BIP + origin if origin.startswith("/") else None


def response_json(response: Response, library: Library) -> dict[str, Any]:
    """Odpowiedź dla aplikacji. Podstawa prawna jest numerowana od 1 (model widział dłuższą listę przepisów),
    a odwołania [n] w tekście są przenumerowane tak samo."""
    shown = {citation.source.number: place for place, citation in enumerate(response.citations, start=1)}
    text = _MARKER.sub(lambda match: "[" + ", ".join(str(shown.get(int(number), number))
                                                     for number in re.split(r"\s*,\s*", match.group(1))) + "]",
                       structured(polish_quotes(response.text)))
    related = getattr(response, "related", None) or []
    asked = response.asked or response.question
    return {
        "rodzaj": response.kind,
        "tekst": text,
        "pytanie": response.question,
        "pytanie_rozumiane": asked,
        # „Rozumiem: …” nad odpowiedzią: prośba łączona albo przyjęte założenie (decyzja 5 planu); zawsze też
        # w pierwszym kroku rozumowania.
        "rozumiem": getattr(response, "understood", None),
        "dzien": response.day.isoformat(),
        "dzien_slownie": polish_date(response.day),
        "rocznik": response.cohort,
        "przyjeto": response.notes,
        # Pytanie porównujące okresy: dzień odpowiedzi to ostatni okres, a aplikacja pokazuje wszystkie.
        "okresy": [{"etykieta": period.label, "dzien": period.day.isoformat(), "od": period.start.isoformat(),
                    "do": (period.end - timedelta(days=1)).isoformat()} for period in response.periods],
        # Kroki rozumowania (zwinięte nad odpowiedzią), jak w zdarzeniach „krok” strumienia.
        "rozumowanie": [step.data() for step in response.steps],
        "ostrzezenia": response.warnings,
        "podstawa": [source_json(citation.source, library, citation.quote, shown[citation.source.number],
                                 answer=f"{asked}\n{text}")
                     for citation in response.citations],
        # Przepisy poboczne (dalekie w wynikach wyszukiwania): zwinięta sekcja „Zobacz też” pod podstawą prawną.
        "zobacz_tez": [source_json(citation.source, library, citation.quote, len(shown) + place)
                       for place, citation in enumerate(related, start=1)],
        "czas": response.seconds,
        "natychmiastowa": bool(getattr(response, "instant", False)),
        # Karta narzędzia (kalkulator „jeśli nie zdam”, treści kształcenia, porównanie specjalności).
        "narzedzie": getattr(response, "tool", None),
        # Podpowiedzi kolejnych pytań z kart danych (pełne pytania, wysyłane z polem `wybor`).
        "sugestie": [{"etykieta": choice.label, "pytanie": choice.question, "akcja": getattr(choice, "action", None)}
                     for choice in getattr(response, "suggestions", None) or []],
        # Stan rozmowy (odsyłany z kolejnym pytaniem), przełączniki nad tabelą i pasek „Rozmawiamy o: …”.
        "stan": state_json(getattr(response, "state", None)),
        "przelaczniki": getattr(response, "switches", None) or [],
        "kontekst": getattr(response, "context", None),
        "zrozumienie": {"droga": getattr(response, "via", ""), "model": getattr(response, "llm_calls", 0)},
        "czesci": getattr(response, "parts", 1),
        # Karta „Program studiów” (magazyn programów, nie przepis) i rocznik z profilu USOS (z przyciskami zmiany).
        "program": program_json(response.program) if getattr(response, "program", None) else None,
        # Karty przedmiotów z KRK (plan i karta przedmiotu, nie przepis) — osobne karty i panel z sekcjami.
        "karty_przedmiotow": subjects_json(response.subjects) if getattr(response, "subjects", None) else [],
        # Wykaz formularzy (strony wydziałów) i zagadnienia na egzamin dyplomowy — osobne karty, nie przepisy.
        "formularze": forms_json(response.forms) if getattr(response, "forms", None) else None,
        "zagadnienia": topics_json(response.topics) if getattr(response, "topics", None) else None,
        # Koordynatorzy i prowadzący z kart KRK (pytanie o osobę albo o przedmiot bez kierunku) — osobna karta.
        "prowadzacy": teachers_json(response.teachers) if getattr(response, "teachers", None) else None,
        "rocznik_z_profilu": bool(getattr(response, "cohort_from_profile", False)),
        "profil": getattr(response, "profile", None),
        # Przyciski wyboru: dopytanie (wydział, stopień, semestr, osoba, przedmiot) albo przełączenie wariantu pod
        # odpowiedzią; `pytanie` — pełne pytanie wysyłane po kliknięciu (z polem `wybor`).
        "wybory": [{"etykieta": choice.label, "pytanie": choice.question, "akcja": getattr(choice, "action", None)}
                   for choice in getattr(response, "choices", None) or []],
    }


_NUMBERED = re.compile(r"(?<![\w(])(\d{1,2})[.)]\s+(?=[„\"'A-ZĄĆĘŁŃÓŚŹŻ])")


def structured(text: str) -> str:
    """Wyliczenie wciśnięte w jedno zdanie („…: 1) A, 2) B, 3) C.”) rozbite na linie listy — aplikacja rysuje je jako
    listę. Tylko ciąg numerów od 1 (co najmniej 3 pozycje) w akapicie bez własnych linii listy."""
    paragraphs = []
    for paragraph in text.split("\n\n"):
        marks = list(_NUMBERED.finditer(paragraph))
        numbers = [int(mark.group(1)) for mark in marks]
        if "\n" in paragraph or len(marks) < 3 or numbers != list(range(1, len(marks) + 1)):
            paragraphs.append(paragraph)
            continue
        lead = paragraph[: marks[0].start()].rstrip()
        items = []
        for index, mark in enumerate(marks):
            end = marks[index + 1].start() if index + 1 < len(marks) else len(paragraph)
            items.append(paragraph[mark.end():end].strip())
        # Zdanie po ostatniej pozycji („Pełna lista jest w tabeli…”) wraca do zwykłego akapitu.
        last, _, tail = items[-1].partition(". ")
        if tail:
            items[-1] = last + "."
        lines = [f"{number}. {item.rstrip(' ,;')}" for number, item in enumerate(items, start=1)]
        paragraphs.append((lead + "\n" if lead else "") + "\n".join(lines) + ("\n\n" + tail.strip() if tail else ""))
    return "\n\n".join(paragraphs)


def state_json(state: Any) -> dict[str, Any] | None:
    if state is None:
        return None
    from ..dialog.state import to_json

    return to_json(state)


def cards_json(response: Any) -> dict[str, Any]:
    """Same karty danych (zdarzenie „karty” strumienia: aplikacja pokazuje je, zanim model napisze tekst)."""
    return {
        "program": program_json(response.program) if response.program else None,
        "karty_przedmiotow": subjects_json(response.subjects) if response.subjects else [],
        "formularze": forms_json(response.forms) if response.forms else None,
        "zagadnienia": topics_json(response.topics) if response.topics else None,
        "prowadzacy": teachers_json(response.teachers) if response.teachers else None,
    }


def program_json(card: Any) -> dict[str, Any]:
    """Karta „Program studiów”: parametry programu, przedmioty z pytania i uchwała Senatu z odnośnikiem do BIP."""
    row = card.program
    plan = getattr(card, "plan", None)
    partial = bool(getattr(card, "semester", None) and plan is not None and not plan.complete
                   and not getattr(card, "block", None))
    return {
        "kierunek": row.name, "stopien": row.level, "forma": row.form, "cykl": row.cycle, "wydzial": row.faculty,
        "profil": row.profile, "semestry": row.semesters, "ects": row.ects, "godziny": row.hours, "tytul": row.title,
        "praktyka": {"godziny": row.practice_hours, "ects": row.practice_ects, "semestr": row.practice_semester}
        if (row.practice_hours or row.practice_ects or row.practice_semester) else None,
        "uchwala": row.resolution, "url": row.url, "cykl_przyjety": card.assumed_cycle,
        "semestr_biezacy": getattr(card, "semester", None),
        # Skąd numer semestru: pytanie | profil | kalendarz; bez semestru przy pytaniu o zajęcia semestru — prośba
        # o ustawienie semestru w „Twoje studia”.
        "semestr_zrodlo": getattr(card, "semester_source", None),
        "semestr_nieznany": bool(getattr(card, "semester_unknown", False)),
        "specjalnosc": row.blocks.get(card.block) if getattr(card, "block", None) else None,
        # Bez wybranej specjalności tabela pokazuje tylko przedmioty wspólne (specjalność wybiera się przyciskiem);
        # tabela z przedmiotami wszystkich specjalności naraz była nieczytelna.
        # Kolejność (pozycja w pierwszej kolumnie) ma jedno źródło z pamięcią rozmowy: „ten pierwszy” to pozycja 1.
        "przedmioty": [{**_course_json(course), "pozycja": number} for number, course in
                       enumerate((course for course in card.courses if not partial or not course.block), 1)],
        "specjalnosci_do_wyboru": len(row.specialities) if partial else 0,
        # Warianty do wyboru w semestrze (osoba realizuje jeden) — osobno, bez sumowania godzin i ECTS.
        "do_wyboru": [{**_course_json(option), "miejsce": plan.slot(option) if plan is not None else None}
                      for option in getattr(card, "options", []) for plan in [getattr(card, "plan", None)]],
        "razem": {"godziny": card.plan.hours, "ects": card.plan.ects}
        if getattr(card, "plan", None) is not None and card.courses and card.plan.complete else None,
    }


def _course_json(course: Any) -> dict[str, Any]:
    return {"nazwa": course.name, "semestr": course.semester, "godziny": course.hours, "wyklad": course.lecture,
            "cwiczenia": course.exercises, "laboratorium": course.laboratory, "projekt": course.project,
            "ects": course.ects, "zaliczenie": course.assessment, "blok": course.block,
            "mk": getattr(course, "mk", None)}


def forms_json(card: Any) -> dict[str, Any]:
    """Karta „Formularze”: formularze sprawy z linkami do plików i strony „do pobrania” wydziałów."""
    from ..answering.faculty import faculties, matters

    known = faculties()
    return {
        "sprawy": [matters().get(matter, {}).get("nazwa", matter) for matter in card.matters],
        "wydzial": card.faculty, "wydzial_nazwa": card.faculty_name,
        "formularze": [{"tytul": form.shown, "wydzial": form.faculty, "format": form.format, "url": form.url,
                        "strona": form.page, "uczelniany": form.shared,
                        "wydzial_nazwa": known.get(form.faculty, {}).get("nazwa", "Politechnika Rzeszowska")}
                       for form in card.forms],
        # Bez wydziału osoby pytającej — strony „do pobrania” wszystkich wydziałów.
        "strony": [] if card.faculty else [{"wydzial": short, "url": url} for short, url in card.pages.items()],
    }


def teachers_json(card: Any) -> dict[str, Any]:
    """Karta „Prowadzący”: osoby z przedmiotami (rola, kierunki, semestry) albo przedmioty z koordynatorami."""
    return {
        "osoby": [{"nazwa": person.name, "pelna": person.full,
                   "przedmioty": [{"nazwa": item.name, "role": item.roles, "kierunki": item.programmes[:3],
                                   "semestry": sorted(item.semesters), "cykle": sorted(item.cycles),
                                   "mk": getattr(item, "mk", None), "cykl": getattr(item, "cycle", None)}
                                  for item in person.courses]} for person in card.people],
        "konsultacje": list(getattr(card, "consultations", None) or []),
        "zakres": getattr(card, "term", None),
        "przedmioty": [{"nazwa": course.name, "kierunek": course.programme, "cykl": course.cycle,
                        "koordynatorzy": course.coordinators, "prowadzacy": course.teachers}
                       for course in card.courses],
    }


def topics_json(card: Any) -> dict[str, Any]:
    """Karta „Zagadnienia na egzamin dyplomowy”: kierunek, stopień, źródła i pełna lista (grupy: blok, przedmiot)."""
    groups: list[dict[str, Any]] = []
    links = getattr(card, "links", None) or {}
    for index, topic in enumerate(card.topics):
        label = " — ".join(part for part in (topic.block, topic.section) if part) or None
        if not groups or groups[-1]["naglowek"] != label:
            groups.append({"naglowek": label, "zagadnienia": [], "mk": topic.mk})
        groups[-1]["zagadnienia"].append(topic.text)
        # Trener obrony: przedmioty kierunku, z których pochodzi zagadnienie (klik otwiera kartę z treściami i literaturą).
        groups[-1].setdefault("przedmioty", []).append(links.get(index, []))
    return {"kierunek": card.programme, "kod": card.code, "stopien": card.level, "blok": card.block,
            "liczba": len(card.topics), "zrodla": [{"tytul": title, "url": url} for title, url in card.sources],
            "grupy": groups}


def subjects_json(subjects: Any) -> list[dict[str, Any]]:
    """Karty „Karta przedmiotu”: dane z planu (semestr, godziny, ECTS, zaliczenie), koordynator i prowadzący, sekcje
    karty (do panelu bocznego) i odnośnik do karty w KRK."""
    from ..studia.karta import SECTION_NAMES
    from ..studia.store import card_url

    found = []
    for item in subjects.cards:
        course, program, card = item.course, item.program, item.card
        sections = card.sections if card is not None else {}
        found.append({
            "mk": course.mk, "literatura": literature(sections.get("literatura", "")),
            "nazwa": course.name, "kierunek": program.name, "stopien": program.level, "forma": program.form,
            "cykl": program.cycle, "semestr": course.semester, "godziny": course.hours, "wyklad": course.lecture,
            "cwiczenia": course.exercises, "laboratorium": course.laboratory, "projekt": course.project,
            "ects": course.ects, "zaliczenie": course.assessment, "blok": course.block,
            "jednostka": card.unit if card else None, "koordynator": card.coordinator if card else None,
            "prowadzacy": card.teachers if card else [],
            # Odnośnik zawsze z `C=` rocznika programu (nie strony, z której pochodzi treść karty).
            "url": card_url(course.mk, program.cycle, course.card_format or _card_format(card)) if course.mk
            else program.url,
            "karta": card is not None, "fragment": item.snippet,
            # Osoby z karty innego rocznika (strony rocznika programu nie ma w magazynie): znaczek w aplikacji.
            "pozyczona": bool(card is not None and card.borrowed),
            "osoby_cykl": card.people_cycle if card is not None else None,
            "pokazane": [key for key in item.sections if key in sections],
            "sekcje": [{"klucz": key, "nazwa": name, "tekst": sections[key]}
                       for key, name in SECTION_NAMES.items() if key in sections and key != "informacje"],
        })
    return found


def _card_format(card: Any) -> str | None:
    url = getattr(card, "url", "") or ""
    marker = "format="
    if marker not in url:
        return None
    return url.split(marker, 1)[1].split("&", 1)[0] or None


_STRAIGHT_QUOTES = (re.compile(r"(?<![\w„])'([^'\n]{1,80}?)'(?!\w)"), re.compile(r'(?<![\w„])"([^"\n]{1,120}?)"(?!\w)'))


def polish_quotes(text: str) -> str:
    """Proste cudzysłowy z modelu ('bardzo dobry', "zaliczenie") zamienione na polskie („bardzo dobry”)."""
    for pattern in _STRAIGHT_QUOTES:
        text = pattern.sub("„\\1”", text)
    return text


def source_json(source: Source, library: Library, quote_text: str | None = None,
                number: int | None = None, answer: str | None = None) -> dict[str, Any]:
    entry = source.hit.entry
    item = entry_json(entry, library, source.hit.upcoming, quote_text)
    if answer:
        answer_rows(item["bloki"], answer)
    card = {
        "numer": number or source.number,
        "naglowek": people_heading(entry, item["dokument"]),
        **item,
        "cytat": quote_text,
        "zaznaczenie": highlight(item["tekst"], quote_text) if quote_text else None,
    }
    return {**card, **card_preview(card)}


def card_preview(source: dict[str, Any]) -> dict[str, Any]:
    """Podgląd na karcie podstawy prawnej pod odpowiedzią: wycinek tabeli z zaznaczonym wierszem (`tabela_podglad`,
    np. opłata dla kierunku). Karta przepisu bez tabeli jest zwarta — oznaczenie i dokument, treść z cytatem
    w panelu po kliknięciu (podgląd cytatu na karcie usunięty 8.11.2026: przy kilku kartach zajmował więcej miejsca
    niż odpowiedź).

    Liczony tylko z pól, które historia rozmów też zapisuje (`bloki`), więc dawne rozmowy dostają podgląd przy
    otwarciu (app: GET /api/rozmowy/{id})."""
    return {"tabela_podglad": table_preview(source.get("bloki") or [])}


def table_preview(blocks: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Wycinek pierwszej tabeli z zaznaczonym wierszem: nazwy kolumn, nagłówek grupy nad wierszem („Wydział …”),
    zaznaczony wiersz (z drugim zaznaczonym tuż obok, np. dwa kierunki) albo najwyżej jeden sąsiedni wiersz tej samej
    grupy — poprzedni, a gdy go nie ma, następny. None, gdy żadna tabela nie ma zaznaczonego wiersza."""
    for block in blocks:
        if block.get("typ") != "tabela":
            continue
        rows = block["wiersze"]
        marked = [place for place, row in enumerate(rows) if row.get("zaznaczony") and "komorki" in row]
        if not marked:
            continue
        first = marked[0]
        if len(marked) > 1 and marked[1] - first == 1:
            chosen = [first, marked[1]]
        else:
            neighbour = next((place for place in (first - 1, first + 1)
                              if 0 <= place < len(rows) and "komorki" in rows[place]), None)
            chosen = [first] if neighbour is None else sorted([first, neighbour])
        group = next((place for place in range(chosen[0] - 1, -1, -1) if "grupa" in rows[place]), None)
        shown = [{"grupa": rows[group]["grupa"]}] if group is not None else []
        shown += [{"komorki": rows[place]["komorki"], "zaznaczony": place in marked} for place in chosen]
        return {"kolumny": block.get("kolumny"), "wiersze": shown}
    return None


def entry_json(entry: Entry, library: Library, upcoming: bool = False, quote_text: str | None = None) -> dict[str, Any]:
    since, until = (entry.since, entry.until) if entry.since else (entry.valid_from, entry.valid_to)
    short = library.short.get(entry.work, entry.work)
    title, subtitle = card_titles(entry, short)
    fragment = bool(_FRAGMENT.search(entry.unit))
    marked = highlights(entry.text, quote_text) if quote_text else None
    return {
        "dzielo": entry.work,
        "dokument": short,
        "tytul": title,  # karta i panel: wiersz wyróżniony …
        "podtytul": subtitle,  # … i wiersz pod nim
        "jednostka": entry.unit,
        "oznaczenie": entry.display,
        "tekst": reflow(entry.text) if fragment else entry.text,
        # Panel: akapity i tabele (wiersze tabel opłat, stawek, Erasmusa) z zaznaczonym cytatem.
        "bloki": layout(entry.text, marked, reflow if fragment else None, highlight),
        "obowiazywanie": validity(Hit(entry, 0.0, "", upcoming=upcoming)),
        "od": since.isoformat() if since else None,
        "do": until.isoformat() if until else None,
        "przyszly": upcoming,
        "tytul_dokumentu": entry.document_title,
        # Strona WWW jednostki, a nie akt prawny: oznaczenie na karcie i w panelu.
        "informacja": (f"Informacja jednostki: {entry.unit_info}"
                       + (f" (strona WWW, stan z {entry.fetched.strftime('%d.%m.%Y')})" if entry.fetched else "")
                       if entry.unit_info else None),
        "pdf": library.pdf_url(entry.document, entry.page),
        "zrodlo": library.source_url(entry.document),
    }


_FRAGMENT = re.compile(r"(?:^|/)fragment\d+$")  # część dokumentu bez paragrafów: tekst prosto z PDF
_ITEM = re.compile(r"(?:\d+[a-z]?[.)]|[a-z]\)|[IVX]+\.|§\s*\d|[-–—•▪●*\uf0a7\uf0b7\uf0d8])(?:\s|$)")
_ABBREVIATION = re.compile(r"\b(?:r|nr|ust|pkt|art|lit|poz|im|zm|późn|tj|np|ok|ds|ul|pok|godz|tel|dr|hab|inż|mgr|"
                           r"prof)\.$", re.IGNORECASE)


def reflow(text: str) -> str:
    """Tekst z PDF bez struktury (porozumienia, komunikaty, procedury) jest łamany jak w pliku. Łączymy wiersze
    przerwane w środku zdania; zostaje podział przed punktami wyliczeń, po dwukropku, średniku i końcu zdania
    oraz w wierszach tabel (wiersz kończący się liczbą)."""
    lines: list[str] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if lines and _continues(lines[-1], line):
            lines[-1] = f"{lines[-1]} {line}"
        else:
            lines.append(line)
    return "\n".join(lines)


def _continues(previous: str, line: str) -> bool:
    if _ITEM.match(line) or previous.endswith((":", ";")) or " | " in previous or " | " in line:
        return False  # „ | ”: wiersz tabeli ze strony WWW
    if previous.endswith((".", "!", "?")) and not _ABBREVIATION.search(previous):
        return False
    if line[0].islower():
        return True
    if _AMOUNT_END.search(previous):
        return False  # „… wynosi 1400 zł” / „Przewodniczący Samorządu …”, „Informatyka 3450 zł” / „Mechanika …”
    return previous[-1].islower() or previous[-1] in ",(–-"


_AMOUNT_END = re.compile(r"\d\s*(?:zł|złotych|euro|€|%)$")


def highlight(text: str, fragment: str) -> list[int] | None:
    """Położenie cytatu w treści przepisu [od, do) — bez względu na odstępy i wielkość liter, do granic wyrazów
    (model ucina długi cytat w pół słowa)."""
    words = re.findall(r"\w+", fragment)
    if not words:
        return None
    found = re.search(r"\W+".join(map(re.escape, words)), text, re.IGNORECASE)
    if not found:
        return None
    start, end = found.span()
    while start > 0 and text[start - 1].isalnum():
        start -= 1
    while end < len(text) and text[end].isalnum():
        end += 1
    return [start, end]


def highlights(text: str, fragment: str, minimum: int = 3) -> list[list[int]]:
    """Położenia cytatu w treści. Cytat bywa sklejony z kilku miejsc przepisu (tytuł tabeli i jeden jej wiersz),
    więc gdy nie ma go w całości, zaznaczamy kolejne najdłuższe ciągi jego wyrazów (co najmniej `minimum`)."""
    if whole := highlight(text, fragment):
        return [whole]
    words = re.findall(r"\w+", fragment)
    found: list[list[int]] = []
    position, start = 0, 0
    while start + minimum <= len(words):
        for end in range(len(words), start + minimum - 1, -1):
            match = re.compile(r"\W+".join(map(re.escape, words[start:end])), re.IGNORECASE).search(text, position)
            if match:
                found.append(_whole_words(text, *match.span()))
                position, start = match.end(), end
                break
        else:
            start += 1
    return found


_AMOUNT = re.compile(r"(\d[\d  ]*(?:[.,]\d+)?)\s*(?:zł|złotych|złote|€|euro|EUR|%)", re.IGNORECASE)
_COHORT = re.compile(r"\d{4}/\d{4}")


def answer_rows(blocks: list[dict[str, Any]], answer: str) -> list[dict[str, Any]]:
    """Zaznaczenie w tabeli z kwoty podanej w odpowiedzi: wiersz z tą kwotą (przy kilku — ten, którego nazwa pasuje
    do pytania i odpowiedzi, np. „Informatyka” do „informatyki”) i nagłówek jego grupy („Wydział …”).

    Cytat od modelu bywa tytułem tabeli z ucięciem w pół wiersza; wyszukany w tekście zaznaczał wtedy inny wydział
    niż ten z odpowiedzią, a wiersz z kwotą wcale. Gdy kwota z odpowiedzi jest w tabeli, zaznaczenia wynikają z niej,
    a zaznaczenia akapitów (tytuł tabeli) znikają. `answer`: pytanie i odpowiedź (kwoty tylko z jednostką)."""
    amounts = {_number(match.group(1)) for match in _AMOUNT.finditer(_COHORT.sub(" ", answer))}
    if not amounts:
        return blocks
    words = _label_stems(answer)
    question = answer.split("\n", 1)[0]
    chosen = False
    for block in blocks:
        if block["typ"] != "tabela":
            continue
        if missing_course(question, block):
            # Kierunek z pytania jest tylko w nazwie wydziału („Architektura” w „Wydział Budownictwa, Inżynierii
            # Środowiska i Architektury”): wiersz z tą kwotą to inny kierunek, więc go nie zaznaczamy.
            continue
        rows = block["wiersze"]
        candidates = [place for place, row in enumerate(rows)
                      if "komorki" in row and any(_number(cell) in amounts for cell in row["komorki"][1:])]
        scores = {place: len(_label_stems(rows[place]["komorki"][0]) & words) for place in candidates}
        best = max(scores.values(), default=0)
        picked = [place for place in candidates if scores[place] == best] if best else \
            (candidates if len(candidates) == 1 else [])
        if not picked:
            continue
        chosen = True
        marked = set(picked)
        for place in picked:
            group = next((before for before in range(place - 1, -1, -1) if "grupa" in rows[before]), None)
            if group is not None:
                marked.add(group)
        for place, row in enumerate(rows):
            row["zaznaczony"] = place in marked
    if chosen:
        for block in blocks:
            if block["typ"] == "tekst":
                block["zaznaczenia"] = []
    return blocks


def _number(text: str) -> float | None:
    found = re.search(r"\d+(?:[.,]\d+)?", re.sub(r"[  ]", "", text))
    return float(found.group().replace(",", ".")) if found else None


def _label_stems(text: str) -> set[str]:
    return {word[:5].casefold() for word in re.findall(r"[^\W\d_]{4,}", text)}


def _whole_words(text: str, start: int, end: int) -> list[int]:
    while start > 0 and text[start - 1].isalnum():
        start -= 1
    while end < len(text) and text[end].isalnum():
        end += 1
    return [start, end]


def provision_at(catalog: Catalog, library: Library, work: str, unit: str, day: date) -> list[dict[str, Any]]:
    """Brzmienie przepisu (i jego części) obowiązujące w dniu `day`."""
    mask = catalog.in_force(day)
    upcoming = catalog.upcoming(day)
    return [entry_json(catalog.entries[index], library, bool(upcoming[index]))
            for index in catalog.by_parent.get((work, parent_of(unit)), [])
            if (mask[index] or upcoming[index]) and _within(catalog.entries[index].unit, unit)]


def provision_history(catalog: Catalog, library: Library, work: str, unit: str,
                      row: str | None = None) -> list[dict[str, Any]]:
    """Kolejne brzmienia przepisu, od najstarszego (z brzmieniem „po zmianie” z tekstu ujednoliconego). Teksty
    dokumentu powtarzające to samo brzmienie dają jedną pozycję. Gdy pod tym numerem stał wcześniej inny przepis
    (zmiana numeracji), pozycja dostaje odpowiednik z ówczesnego tekstu (jak `prz_asystent.versions historia`).
    `row`: wiersz tabeli z odpowiedzi („Informatyka”) — brzmienie z tabelą dostaje `wycinek` z tym wierszem i jego
    nagłówkiem grupy, zamiast całej tabeli wszystkich wydziałów w panelu."""
    indexes = catalog.by_unit.get((work, unit.replace("@po_zmianie", "")), [])
    versions = sorted((catalog.entries[index] for index in indexes), key=lambda e: (e.valid_from or date.min, e.provision))
    shown: list[tuple[Entry, dict[str, Any]]] = []
    for entry in versions:
        item = entry_json(entry, library, entry.status == "po_zmianie")
        if not any((other["tekst"], other["od"]) == (item["tekst"], item["od"]) for _, other in shown):
            shown.append((entry, item))
    following: Entry | None = None  # brzmienie następne w czasie (albo jego odpowiednik)
    for entry, item in reversed(shown):
        if (following is not None and following.document != entry.document
                and similarity(entry.text, following.text) < SAME_PROVISION):
            match = _counterpart(catalog, entry.document, following.text)
            if match is not None:
                item["odpowiednik"] = {"oznaczenie": match.display, "tekst": match.text}
                following = match
                continue
        following = entry
    if row:
        for _, item in shown:
            item["wycinek"] = row_excerpt(item["bloki"], row)
    return [item for _, item in shown]


def row_excerpt(blocks: list[dict[str, Any]], label: str) -> dict[str, Any] | None:
    """Wycinek tabel z wierszami o nazwie `label` (ta sama nazwa mimo odmiany: „Mechanika i budowa maszyn” na dwóch
    wydziałach — oba wiersze z nagłówkami grup). Bez wierszy, gdy tabela jest, a takiego wiersza w niej nie ma;
    None, gdy przepis nie ma tabeli (panel pokazuje wtedy całą treść)."""
    tables = [block for block in blocks if block["typ"] == "tabela"]
    if not tables:
        return None
    wanted = _name_words(label)
    for block in tables:
        rows = block["wiersze"]
        found = [place for place, item in enumerate(rows) if "komorki" in item
                 and _same_name(_name_words(item["komorki"][0]), wanted)]
        if not found:
            continue
        shown: list[dict[str, Any]] = []
        for place in found:
            group = next((before for before in range(place - 1, -1, -1) if "grupa" in rows[before]), None)
            if group is not None and {"grupa": rows[group]["grupa"]} not in shown:
                shown.append({"grupa": rows[group]["grupa"]})
            shown.append({"komorki": rows[place]["komorki"], "zaznaczony": True})
        return {"kolumny": block.get("kolumny"), "wiersze": shown}
    return {"kolumny": None, "wiersze": []}


def _name_words(text: str) -> list[str]:
    return re.findall(r"[^\W\d_]{3,}", text.casefold())


def _same_name(words: list[str], wanted: list[str]) -> bool:
    return bool(words) and len(words) == len(wanted) and all(same_word(a, b) or a == b for a, b in zip(words, wanted))


def _counterpart(catalog: Catalog, document: str, text: str) -> Entry | None:
    """Przepis dokumentu najbardziej podobny do `text`, o ile dość podobny: odpowiednik po zmianie numeracji."""
    best, best_ratio = None, SAME_PROVISION
    matcher = SequenceMatcher(None, autojunk=False)
    matcher.set_seq2(text)  # dane o `text` liczone raz dla całego dokumentu
    words = _words(text)
    if len(words) < 5:
        return None  # „5a. (uchylony)” pasuje do każdego uchylonego przepisu
    for index in catalog.by_document.get(document, []):
        other = catalog.entries[index]
        if other.kind != "przepis":
            continue
        # Wstępny odsiew po wspólnych wyrazach: porównanie znak po znaku z każdym przepisem ustawy trwało sekundy.
        shared = _words(other.text)
        if len(words & shared) < 0.3 * len(words | shared):
            continue
        matcher.set_seq1(other.text)
        if matcher.real_quick_ratio() >= best_ratio and (ratio := matcher.ratio()) >= best_ratio:
            best, best_ratio = other, ratio
    return best


@lru_cache(maxsize=50_000)
def _words(text: str) -> frozenset[str]:
    return frozenset(re.findall(r"\w+", text.lower()))


def timeline(db_path: Path, titles: dict[str, str]) -> dict[str, Any]:
    """Oś czasu: dni, od których obowiązują nowe teksty regulaminów i statutu, oraz ogłoszone zmiany ustawy."""
    db = sqlite3.connect(db_path)
    placeholders = ",".join("?" * len(TIMELINE_WORKS))
    rows = db.execute(f"SELECT work, start, events FROM states WHERE approximate = 0 AND cycle IS NULL "
                      f"AND work IN ({placeholders}) ORDER BY start", TIMELINE_WORKS).fetchall()
    future = db.execute("SELECT DISTINCT effective FROM provisions WHERE effective IS NOT NULL "
                        "AND status = 'po_zmianie' ORDER BY effective").fetchall()
    db.close()
    first = HISTORY_START.isoformat()
    markers = [{"dzien": start, "dzielo": work, "dokument": titles.get(work, work),
                "opis": f"{'Najstarszy tekst w bazie' if start == first else 'Nowy tekst'}: {titles.get(work, work)}",
                "zdarzenie": (json.loads(events) or [""])[0]}
               for work, start, events in rows if start >= first]
    markers += [{"dzien": day, "dzielo": "ustawa-pswin", "dokument": titles.get("ustawa-pswin", "ustawa"),
                 "opis": "Wchodzą w życie ogłoszone zmiany ustawy o szkolnictwie wyższym i nauce",
                 "zdarzenie": ""} for (day,) in future]
    return {"od": HISTORY_START.isoformat(), "znaczniki": sorted(markers, key=lambda marker: marker["dzien"])}


TIMELINE_SLOT = "<!-- znaczniki osi czasu -->"  # miejsce na znaczniki w logowanie.html


def timeline_marks(data: dict[str, Any]) -> str:
    """Znaczniki osi czasu na stronę logowania: każdy dzień nowego tekstu dokumentu uczelni albo zmian ustawy raz,
    z opisem w podpowiedzi. Położenie na osi wylicza skrypt strony (login.js), bo zależy od dzisiejszej daty, a bliskie
    znaczniki łączy w jeden przy danej szerokości osi — stąd data i opis osobno (podpowiedź łączonego znacznika
    wymienia akty dzień po dniu)."""
    marks: list[str] = []
    seen: set[tuple[str, str]] = set()
    for marker in data["znaczniki"]:
        if (marker["dzien"], marker["dzielo"]) in seen:
            continue
        seen.add((marker["dzien"], marker["dzielo"]))
        kind = "ustawa" if marker["dzielo"] == "ustawa-pswin" else "uczelnia"
        day = polish_date(date.fromisoformat(marker["dzien"]))
        description = marker["opis"] + (f" ({marker['zdarzenie']})" if marker.get("zdarzenie") else "")
        marks.append(f'<span class="band-mark" data-day="{html.escape(marker["dzien"])}" data-kind="{kind}" '
                     f'style="--i: {len(marks)}" title="{html.escape(f"{day} {description}")}" '
                     f'data-date="{html.escape(day)}" data-desc="{html.escape(description)}"></span>')
    return "\n        ".join(marks)


def _within(unit: str, wanted: str) -> bool:
    return unit == wanted or unit.startswith(wanted + "/")


CATALOG = "https://katalog.prz.edu.pl/F/?func=find-b&find_code=WRD&request="
_BOOK = re.compile(r"^\s*\d+\s*\|\s*(.+)$")


def literature(text: str) -> list[dict[str, Any]]:
    """Sekcja „literatura” karty jako lista: nagłówki grup („Literatura do samodzielnego studiowania”) i pozycje
    (autor, tytuł, wydawnictwo, rok) z linkiem wyszukiwania tytułu i autora w katalogu Biblioteki PRz."""
    from urllib.parse import quote_plus

    found: list[dict[str, Any]] = []
    for line in text.splitlines():
        match = _BOOK.match(line)
        if not match:
            if line.strip() and "|" not in line and not line.startswith("Wykaz literatury"):
                found.append({"naglowek": line.strip()})
            continue
        parts = [part.strip(" .-") for part in match.group(1).split("|")]
        author, title = (parts + ["", ""])[:2]
        if not title:
            author, title = "", author
        if not title:
            continue
        surname = re.sub(r"\s*\(.*?\)", "", author).split(",")[0].split()[-1] if author.split() else ""
        query = " ".join(part for part in (re.sub(r"[^\w\s-]", " ", title)[:80], surname) if part)
        found.append({"autor": author, "tytul": title, "wydawca": parts[2] if len(parts) > 2 else "",
                      "rok": parts[3] if len(parts) > 3 else "", "url": CATALOG + quote_plus(query)})
    return found


def subject_json(store: Any, mk: str, cycle: str) -> dict[str, Any] | None:
    """Karta przedmiotu po kodzie (kliknięcie w wiersz planu albo tabeli prowadzącego): dane z planu programu,
    w którym jest przedmiot, i sekcje karty z magazynu (brakującą kartę magazyn pobiera z KRK, gdy to włączone)."""
    from ..answering.subjects import SubjectCard, Subjects

    if not cycle:  # bez cyklu (zagadnienia dyplomowe): najnowszy cykl, w którego planie jest przedmiot
        cycle = max((row.cycle for row in store.rows if any(course.mk == mk for course in row.courses)), default="")
    programs = store.programmes_of(mk, cycle)
    if not programs:
        return None
    program = next((row for row in programs if row.form == "stacjonarne"), programs[0])
    course = next(course for course in program.courses if course.mk == mk)
    # Karta pokazuje koordynatora i prowadzących: karta pożyczona z innego rocznika — pobranie z `C=` tego rocznika.
    card = store.card(mk, cycle, course.card_format, people=True)
    sections = ["cel", "ocenianie", "prowadzacy", "tresci", "literatura", "wymagania"]
    return subjects_json(Subjects(cards=[SubjectCard(program, course, card, sections)], program=program))[0]


def teacher_json(store: Any, name: str, day: date) -> dict[str, Any] | None:
    """Profil prowadzącego (kliknięcie w nazwisko na karcie przedmiotu): przedmioty w bieżącym semestrze, wszystkie
    przedmioty i konsultacje z kart."""
    from ..answering.people import teachers_card
    from ..dialog.linker import Pewne, linker_for

    exact = [person for person in store.people() if person[2] == name] if hasattr(store, "people") else []
    found = linker_for(store).osoby(name) if not exact else None
    people = exact or ([hit.osoba for hit in found.trafienia] if isinstance(found, Pewne) else [])
    if len(people) != 1:
        return None
    now = teachers_card("", store, None, day, people=people, term="teraz")
    if now is None or len(now.people) != 1:
        return None
    every = teachers_card("", store, None, day, people=people)
    data = teachers_json(now)
    person = data["osoby"][0]
    return {"nazwa": person["nazwa"], "pelna": person["pelna"], "semestr": now.term, "teraz": person["przedmioty"],
            "wszystkie": teachers_json(every)["osoby"][0]["przedmioty"] if every and every.people else [],
            "konsultacje": data["konsultacje"]}
