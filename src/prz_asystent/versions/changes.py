"""Daty wejścia w życie brzmień „po zmianie” z notek na marginesie tekstu ujednoliconego ustawy.

Notka „Nowe brzmienia ust. 2 i 2a w art. 77 wejdą w życie z dn. 1.01.2027 r. (…)” daje datę dla brzmień
art. 77 ust. 2 i 2a: od niej obowiązuje brzmienie po zmianie, a brzmienie przed zmianą przestaje. Gdy zmiana wchodzi
„z dniem określonym w komunikacie”, daty nie ma i brzmienie po zmianie pozostaje oznaczone jako przyszłe.
"""

from __future__ import annotations

import re
from datetime import date

_ARTICLE = re.compile(r"\bart\.\s*(\d+[a-z]*)")
_UST = re.compile(r"\bust\.\s*(\d+[a-z]*)(?:\s*[–-]\s*(\d+[a-z]*))?((?:\s*(?:,|\bi\b)\s*\d+[a-z]*)*)")
_DATE = re.compile(r"\bz\s+dn\.\s*(\d{1,2})\.(\d{1,2})\.(\d{4})")
_NUMBER = re.compile(r"(\d+)([a-z]*)")


def parse_note(note: str) -> tuple[list[str], date | None]:
    """Przepisy (id jednostek) i data z notki: („Dodany ust. 4b w art. 74 …”) → ([„art74/ust4b”], None)."""
    parts = re.split(r"\bwejd(?:zie|ą)\b", note, maxsplit=1)
    head, tail = parts[0], parts[1] if len(parts) > 1 else ""
    articles = _ARTICLE.findall(head)
    if not articles:
        return [], None
    article = f"art{articles[-1]}"
    paragraphs = [number for match in _UST.finditer(head) for number in _numbers(match)]
    units = [f"{article}/ust{number}" for number in paragraphs] or [article]
    found = _DATE.search(tail)
    return units, date(int(found.group(3)), int(found.group(2)), int(found.group(1))) if found else None


def effective_dates(notes: list[str]) -> dict[str, date]:
    """Przepis → data wejścia w życie jego brzmienia po zmianie (tylko notki z datą)."""
    dates: dict[str, date] = {}
    for note in notes:
        units, day = parse_note(note)
        if day is not None:
            dates.update(dict.fromkeys(units, day))
    return dates


_MONTHS = ["stycznia", "lutego", "marca", "kwietnia", "maja", "czerwca", "lipca", "sierpnia", "września",
           "października", "listopada", "grudnia"]
_IN_FORCE = re.compile(r"w(?:chodzi|chodzą|ejdzie|ejdą|eszła|eszło|eszły|szedł|eszli)\s+w\s+życie\s+z\s+dniem\s+"
                       r"(\d{1,2})\s+(\w+)\s+(\d{4})")
_ACT_IN_FORCE = re.compile(r"któr[ay]\s+" + _IN_FORCE.pattern)  # data wejścia w życie całej ustawy zmieniającej
_REFERENCED = re.compile(r"o\s+której\s+mowa\s+w\s+odnośniku\s+(\d+)")
_UNTIL = re.compile(r"\bobowiązuj[eą]\s+do\b")


def footnote_date(footnote: str, notes: dict[str, str] | None = None) -> date | None:
    """Data z przypisu tekstu jednolitego: „…, która wchodzi w życie z dniem 1 stycznia 2027 r.” → 2027-01-01.

    Przy dwóch datach liczy się ostatnia — dotyczy samego przepisu, a pierwsza całej ustawy zmieniającej („…ustawy …,
    która wejdzie w życie z dniem 19 maja 2028 r.; wejdzie w życie z dniem 19 lutego 2027 r.”). Przypis bez własnej
    daty („W brzmieniu ustalonym przez … ustawy, o której mowa w odnośniku 26.”) dostaje z `notes` datę wejścia
    w życie ustawy opisanej w tamtym przypisie."""
    days = [day for found in _IN_FORCE.finditer(footnote) if (day := _day(found))]
    if days:
        return days[-1]
    # „W tym brzmieniu obowiązuje do wejścia w życie zmiany, o której mowa w odnośniku 121.” — data z odnośnika to
    # koniec obecnego brzmienia, a nie początek nowego.
    if notes is not None and not _UNTIL.search(footnote) and (referenced := _REFERENCED.search(footnote)):
        act = _ACT_IN_FORCE.search(notes.get(referenced.group(1), ""))
        return _day(act) if act else None
    return None


def _day(found: re.Match[str]) -> date | None:
    if found.group(2) not in _MONTHS:
        return None
    return date(int(found.group(3)), _MONTHS.index(found.group(2)) + 1, int(found.group(1)))


def date_for(unit: str, dates: dict[str, date]) -> date | None:
    """Data dla przepisu z tekstu ujednoliconego: najdokładniejsza pasująca notka („art179” obejmuje ust. 1–10)."""
    base = unit.replace("@po_zmianie", "")
    matching = [target for target in dates if base == target or base.startswith(target + "/")]
    return dates[max(matching, key=len)] if matching else None


def _numbers(match: re.Match[str]) -> list[str]:
    """„2 i 2a” → [2, 2a]; „2b–2f” → [2b, 2c, 2d, 2e, 2f]; „2–4” → [2, 3, 4]."""
    first, last, rest = match.groups()
    numbers = _range(first, last) if last else [first]
    return numbers + re.findall(r"\d+[a-z]*", rest or "")


def _range(first: str, last: str) -> list[str]:
    number, letter = _NUMBER.fullmatch(first).groups()
    last_number, last_letter = _NUMBER.fullmatch(last).groups()
    if number != last_number:
        return [str(value) for value in range(int(number), int(last_number) + 1)]
    letters = [chr(code) for code in range(ord(letter or "a"), ord(last_letter or "a") + 1)]
    return ([number] if not letter else []) + [number + suffix for suffix in letters]
