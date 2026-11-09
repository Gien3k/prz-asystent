"""Publiczny moduł planów KRK (krk.prz.edu.pl/plany.pl): spis wydziałów → kierunków → bloków (specjalności) → kodów
kart przedmiotów oraz parser wiersza planu studiów.

Edytor KRK (ek.pl) wymaga logowania, ale plany i karty (karta.pl?mk=…&C=…) są publiczne; parametr C to rok
rozpoczęcia cyklu kształcenia (C=2024 — cykl 2024/2025). Spis: data/raw/krk/spis-<rok>.json (strona „Stan danych”,
magazyn studiów); strony planów i kart pobiera studia.pobieranie.
"""

from __future__ import annotations

import html
import json
import re
from dataclasses import asdict, dataclass, field
from datetime import date
from pathlib import Path

from ..corpus.http import PoliteClient

BASE = "https://krk.prz.edu.pl/plany.pl"
SPIS_DIR = Path("data/raw/krk")
LEVELS = ("pierwszego stopnia", "drugiego stopnia", "jednolite magisterskie")
FORMS = ("niestacjonarne", "stacjonarne")  # kolejność: „stacjonarne” jest częścią „niestacjonarne”

_LINK = re.compile(r'<a[^>]+href="plany\.pl\?([^"]*)"[^>]*>(.*?)</a>', re.DOTALL)
_CARD = re.compile(r"karta\.pl\?mk=(\d+)&(?:amp;)?format=\w+")


def text(fragment: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", fragment))).strip()


def with_cycle(query: str, cycle: str) -> str:
    """Zapytanie z ustawionym cyklem (C=rok); linki KRK niosą C= puste albo z cyklem strony."""
    query = html.unescape(query)
    if re.search(r"(?:^|&)C=", query):
        return re.sub(r"(^|&)C=[^&]*", lambda match: f"{match.group(1)}C={cycle}", query)
    return f"{query}&C={cycle}"


def _param(query: str, name: str) -> str | None:
    match = re.search(rf"(?:^|&){name}=([^&]*)", html.unescape(query))
    return match.group(1) if match else None


def faculties(page: str) -> list[tuple[str, str, str]]:
    """Strona startowa: (zapytanie, kod wydziału W, nazwa)."""
    return [(query, _param(query, "W") or "", text(label)) for query, label in _LINK.findall(page)
            if _param(query, "W") and not _param(query, "K")]


def programme_name(name: str) -> str:
    """Nazwa kierunku z wielkiej litery: KRK podaje kierunki WMT małą literą („zarządzanie i inżynieria produkcji”)."""
    return name[:1].upper() + name[1:] if name else name


def programmes(page: str) -> list[tuple[str, str, str]]:
    """Strona wydziału: (zapytanie, kod kierunku K, nazwa z wielkiej litery); bez „powrót”."""
    return [(query, _param(query, "K") or "", programme_name(text(label))) for query, label in _LINK.findall(page)
            if _param(query, "K") and not _param(query, "S")]


@dataclass
class Block:
    S: str
    blok: str
    forma: str | None
    stopien: str | None
    karty: list[str] = field(default_factory=list)
    wiersze: int = 0
    profil: str | None = None


def blocks(page: str) -> list[tuple[str, Block]]:
    """Strona kierunku: bloki w kolejności strony; forma i stopień z nagłówków nad nimi. Linki „Efekty uczenia się”
    (EFK=T) pomijamy."""
    body = page[page.find("<body"):]
    found: list[tuple[str, Block]] = []
    form = level = None
    position = 0
    for match in _LINK.finditer(body):
        for word in re.findall("|".join(LEVELS + FORMS), text(body[position:match.start()])):
            if word in FORMS:
                form = word
            else:
                level = word
        position = match.end()
        query = html.unescape(match.group(1))
        if _param(query, "S") and _param(query, "EFK") != "T":
            found.append((query, Block(_param(query, "S") or "", text(match.group(2)), form, level)))
    return found


def plan(page: str, block: Block) -> Block:
    """Plan bloku: kody kart (bez powtórzeń), liczba wierszy z kartą i profil studiów."""
    cards = _CARD.findall(page)
    profile = re.search(r"Profil studiów:\s*(?:<[^>]+>\s*)*([^<]+)", page)
    block.karty = sorted(set(cards), key=int)
    block.wiersze = len(cards)
    block.profil = text(profile.group(1)) if profile else None
    return block


def spis(cycle: str, client: PoliteClient | None = None) -> dict:
    """Spis jednego cyklu (rok rozpoczęcia, np. „2026”)."""
    own = client is None
    client = client or PoliteClient(min_interval_s=0.25)
    try:
        result = []
        for query, faculty_code, faculty_name in faculties(client.get(BASE).text):
            page = client.get(f"{BASE}?{with_cycle(query, cycle)}").text
            for programme_query, code, name in programmes(page):
                programme_page = client.get(f"{BASE}?{with_cycle(programme_query, cycle)}").text
                found = []
                for block_query, block in blocks(programme_page):
                    found.append(plan(client.get(f"{BASE}?{with_cycle(block_query, cycle)}").text, block))
                result.append({"wydzial": faculty_name, "W": faculty_code, "kierunek": name, "K": code,
                               "bloki": [asdict(block) for block in found]})
                print(f"{cycle} {faculty_code} {code} {name}: bloki {len(found)}, karty "
                      f"{len({card for block in found for card in block.karty})}", flush=True)
        return {"cykl": cycle, "pobrano": date.today().isoformat(), "wydzialy": result}
    finally:
        if own:
            client.close()


@dataclass
class PlanRow:
    """Wiersz planu studiów: semestr, jednostka (skrót i nazwa), przedmiot z kodem karty (mk) i formatem jej strony."""

    semester: int
    unit: str
    unit_name: str | None
    name: str
    mk: str | None
    card_format: str | None
    lecture: int
    exercises: int
    laboratory: int
    project: int
    hours: int
    ects: float
    exam: bool
    obligatory: str  # kolumna „Oblig.” (pusta — zajęcia obowiązkowe w bloku)

    def signature(self) -> tuple:
        """Parametry, po których rozpoznajemy tę samą kartę w różnych cyklach (decyzja: nazwa, godziny W/C/L/P, ECTS,
        forma zaliczenia — bez semestru)."""
        return (self.name, self.lecture, self.exercises, self.laboratory, self.project, self.ects, self.exam)


@dataclass
class Plan:
    programme: str | None
    level: str | None
    profile: str | None
    form: str | None
    block: str | None
    rows: list[PlanRow]
    total_hours: int | None
    total_ects: float | None


def _number(value: str) -> float:
    value = text(value).replace(",", ".")
    try:
        return float(value) if value else 0.0
    except ValueError:
        return 0.0


def _header(page: str, label: str) -> str | None:
    match = re.search(rf"{label}:\s*(?:<[^>]+>\s*)*([^<]+)", page)
    return text(match.group(1)) if match else None


def plan_rows(page: str) -> Plan:
    """Tabela planu (oba warianty strony KRK): wiersze z 11 komórkami; „Sumy za semestr” i „SUMY ZA WSZYSTKIE
    SEMESTRY” to podsumowania (te drugie: godziny i ECTS całego planu bloku)."""
    rows: list[PlanRow] = []
    total_hours = total_ects = None
    for chunk in re.split(r"<tr[^>]*>", page):
        body = chunk.split("</tr>", 1)[0]
        cells = re.findall(r"<td[^>]*>(.*?)</td>", body, re.DOTALL)
        if "SUMY ZA WSZYSTKIE SEMESTRY" in body and len(cells) >= 9:
            total_hours, total_ects = int(_number(cells[5])), _number(cells[6])
            continue
        if len(cells) != 11 or not text(cells[0]).isdigit():
            continue
        unit_title = re.search(r'title="([^"]+)"', cells[1])
        card = re.search(r"karta\.pl\?mk=(\d+)&(?:amp;)?format=(\w+)", cells[2])
        numbers = [_number(cell) for cell in cells[3:9]]
        rows.append(PlanRow(int(text(cells[0])), text(cells[1]), html.unescape(unit_title.group(1)) if unit_title else None,
                            text(cells[2]), card.group(1) if card else None, card.group(2) if card else None,
                            *(int(value) for value in numbers[:5]), numbers[5], text(cells[9]).upper() == "T",
                            text(cells[10])))
    return Plan(_header(page, "Kierunek"), _header(page, "Poziom studiów"), _header(page, "Profil studiów"),
                _header(page, "Forma studiów"), _header(page, "Blok tematyczny"), rows, total_hours, total_ects)


@dataclass
class Outcome:
    """Efekt kierunkowy bloku (strona „Efekty uczenia się” planu, EFK=T): symbol, treść i odniesienia do PRK."""

    symbol: str
    text: str
    prk: str


def outcomes(page: str) -> list[Outcome]:
    """Tabela efektów kierunkowych (`table_efekty`): wiersze Symbol | Treść | Odniesienia do PRK."""
    table = page[page.find("table_efekty"):] if "table_efekty" in page else ""
    found = []
    for chunk in re.split(r"<tr[^>]*>", table)[1:]:
        cells = re.findall(r"<td[^>]*>(.*?)</td>", chunk.split("</tr>", 1)[0], re.DOTALL)
        if len(cells) >= 3 and text(cells[0]):
            found.append(Outcome(text(cells[0]), text(cells[1]), ", ".join(text(link) for link in
                                                                         re.findall(r"<a[^>]*>(.*?)</a>", cells[2]))
                                 or text(cells[2])))
    return found


def save(data: dict, directory: Path = SPIS_DIR) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"spis-{data['cykl']}.json"
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    return path
