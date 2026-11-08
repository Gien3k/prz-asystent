"""Układ treści przepisu w panelu podstawy prawnej: akapity i tabele.

Tekst z PDF nie ma struktury tabel. Wiersz tabeli opłat to „Informatyka 3870 3640”, nagłówek grupy to „Wydział
Elektrotechniki i Informatyki”, a nazwa kierunku bywa złamana („Geodezja i planowanie” / „przestrzenne 3510 3090”).
Tabelę rozpoznajemy po co najmniej trzech wierszach kończących się tą samą liczbą wartości (kwot, stawek, „-”), a nazwy
kolumn po linii nad tabelą, która dzieli się na tyle samo części zaczynających się tym samym słowem („studia I stopnia
studia II stopnia”). Tabele ze stron WWW mają już wiersze z separatorem „ | ” (`corpus.bip.page_content`).
Reszta tekstu zostaje akapitami. Zaznaczony cytat przenosimy na akapit albo na wiersze tabeli.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

_VALUE = re.compile(r"^(?:\d+(?:[.,]\d+)?|[-–—])$")
_DASH = ("-", "–", "—")
_UNITS = ("zł", "%", "€", "euro")
_LETTER = re.compile(r"[^\W\d_]")
MAX_COLUMNS = 6  # więcej wartości w wierszu to raczej kalendarz (harmonogram semestru) niż czytelna tabela
MIN_ROWS = 3
MAX_HEADING = 100  # dłuższa linia między wierszami to już akapit, nie nagłówek grupy
WIDE = 3  # tabela z co najmniej tyloma wartościami w wierszu (opłaty dla kilku rodzajów studiów) — rzadko proza


@dataclass
class _Line:
    start: int
    end: int
    text: str
    label: str | None = None  # wiersz tabeli: etykieta i wartości
    values: list[str] | None = None

    @property
    def is_row(self) -> bool:
        return self.values is not None

    def span_to(self, last: _Line) -> tuple[int, int]:
        return self.start, last.end


def layout(text: str, marked: list[list[int]] | None = None, paragraphs: Callable[[str], str] | None = None,
           find: Callable[[str, str], list[int] | None] | None = None) -> list[dict[str, Any]]:
    """Bloki treści: {"typ": "tekst", "tekst", "zaznaczenia"} i {"typ": "tabela", "kolumny", "wiersze"}.

    `marked`: zaznaczone fragmenty [od, do) w `text` (cytat bywa złożony z kilku kawałków: tytuł tabeli i jeden jej
    wiersz); `paragraphs`: łączenie linii akapitu (np. `reflow` dla tekstu prosto z PDF); `find`: odszukanie fragmentu
    w tekście akapitu po połączeniu linii (np. `highlight`)."""
    lines = _split_runs([_parse(match) for match in re.finditer(r"[^\n]+", text) if match.group().strip()])
    blocks: list[dict[str, Any]] = []
    pending: list[_Line] = []

    def flush() -> None:
        if pending:
            blocks.append(_paragraph(text, pending, marked, paragraphs, find))
            pending.clear()

    index = 0
    while index < len(lines):
        table = _pipe_table(lines, index) or _value_table(lines, index)
        if table is None:
            pending.append(lines[index])
            index += 1
            continue
        first, last, block = table
        # Linie nad tabelą, które weszły do niej (nazwy kolumn, pierwszy nagłówek grupy), nie trafiają do akapitu.
        del pending[len(pending) - (index - first):]
        flush()
        for row in block["wiersze"]:
            row["zaznaczony"] = _overlaps(row.pop("zakres"), marked)
        blocks.append(block)
        index = last + 1
    flush()
    return blocks


def _parse(match: re.Match[str]) -> _Line:
    raw = match.group()
    stripped = raw.strip()
    start = match.start() + (len(raw) - len(raw.lstrip()))
    line = _Line(start, start + len(stripped), stripped)
    if " | " not in stripped and (row := _split_row(stripped)):
        line.label, line.values = row
    return line


def _split_row(text: str) -> tuple[str, list[str]] | None:
    """„Informatyka 3870 3640” → („Informatyka”, ["3870", "3640"]); „Pokój 1-osobowy 750 zł” → (…, ["750 zł"])."""
    tokens = text.split()
    values: list[str] = []
    while tokens:
        if tokens[-1] in _UNITS and len(tokens) >= 2 and _VALUE.match(tokens[-2]) and tokens[-2] not in _DASH:
            values.insert(0, f"{tokens[-2]} {tokens[-1]}")
            del tokens[-2:]
        elif _VALUE.match(tokens[-1]):
            values.insert(0, tokens.pop())
        else:
            break
    label = " ".join(tokens)
    if not values or len(values) > MAX_COLUMNS or all(v in _DASH for v in values):
        return None
    if not _LETTER.search(label):
        # Same wartości („– - - - 2564”) to wiersz, którego nazwa stoi w liniach nad nim („Inżynieria” /
        # „mechaniczna dla” / „przemysłu lotniczego”); pojedyncza liczba to raczej numer strony.
        return ("", values) if not label and len(values) >= 2 else None
    return label, values


# Nagłówek grupy w tabeli opłat: „Wydział Chemiczny”, „Instytut …”.
_UNIT = re.compile(r"^(?:Wydział|Instytut|Kolegium|Filia|Szkoła)\b")


def _split_runs(lines: list[_Line]) -> list[_Line]:
    """Linie z wieloma wierszami tabeli naraz rozbite na wiersze. W PDF z 2019 r. po wierszu „– - - - 2564” cała reszta
    tabeli (siedem wydziałów) stoi w jednej linii: „… 2564 Lotnictwo i kosmonautyka 2808 2808 2564 2220 2564 …
    Wydział Chemiczny Biogospodarka 3300 - - - - …”; bez rozbicia była jednym pogrubionym akapitem. Szerokość wiersza
    to najczęstsza liczba wartości w zwykłych wierszach tekstu; rozbijamy tylko linie, które w całości dzielą się na
    nazwy z dokładnie tyloma wartościami."""
    widths = [len(line.values or []) for line in lines if line.is_row and len(line.label or "") <= MAX_HEADING]
    if len(widths) < MIN_ROWS:
        return lines
    width = max(set(widths), key=widths.count)
    if width < WIDE:
        return lines  # przy jednej–dwóch wartościach w wierszu rozbijalibyśmy prozę przy każdej liczbie („Art. 30062”)
    result: list[_Line] = []
    for line in lines:
        tokens = list(re.finditer(r"\S+", line.text))
        if sum(bool(_VALUE.match(token.group())) for token in tokens) < 2 * width or not (pieces := _run(line, tokens, width)):
            result.append(line)
            continue
        result += pieces
    return result


def _run(line: _Line, tokens: list[re.Match[str]], width: int) -> list[_Line] | None:
    pieces: list[_Line] = []

    def piece(first: int, last: int, values: list[str] | None = None) -> _Line:
        start, end = tokens[first].start(), tokens[last].end()
        part = _Line(line.start + start, line.start + end, line.text[start:end])
        if values is not None:
            part.label = " ".join(token.group() for token in tokens[first:last + 1 - len(values)])
            part.values = values
        return part

    name, position, rows = 0, 0, 0
    while position < len(tokens):
        if not _VALUE.match(tokens[position].group()):
            position += 1
            continue
        end = position
        while end < len(tokens) and _VALUE.match(tokens[end].group()):
            end += 1
        if end - position != width:
            return None
        # „Wydział Chemiczny Biogospodarka”: nagłówek do ostatniego wyrazu od wielkiej litery, potem nazwa kierunku
        # (pisana od wielkiej litery tylko w pierwszym wyrazie).
        if position > name and _UNIT.match(tokens[name].group()):
            capital = max((place for place in range(name + 1, position) if tokens[place].group()[:1].isupper()),
                          default=None)
            if capital is not None:
                pieces.append(piece(name, capital - 1))
                name = capital
        pieces.append(piece(name, end - 1, [token.group() for token in tokens[position:end]]))
        rows += 1
        name = position = end
    if name < len(tokens):
        pieces.append(piece(name, len(tokens) - 1))
    return pieces if rows >= 2 else None


def _value_table(lines: list[_Line], index: int) -> tuple[int, int, dict[str, Any]] | None:
    """Tabela zaczynająca się wierszem `index` (z nagłówkiem nad nim): (pierwsza linia, ostatnia linia, blok).
    Wiersz z samymi wartościami nie zaczyna tabeli: jego nazwa stoi nad nim, poza tabelą."""
    if not lines[index].is_row or not lines[index].label:
        return None
    width = len(lines[index].values or [])
    rows, last, position = 1, index, index
    while True:
        following = position + 1
        # Między wierszami najwyżej dwie linie (nagłówek grupy, złamana nazwa), w szerokiej tabeli trzy: „Inżynieria” /
        # „mechaniczna dla” / „przemysłu lotniczego”.
        gap = 3 if width >= WIDE else 2
        while (following < len(lines) and not lines[following].is_row and following - position <= gap
               and len(lines[following].text) <= MAX_HEADING):
            following += 1
        if following < len(lines) and lines[following].is_row and len(lines[following].values or []) == width:
            rows, last, position = rows + 1, following, following
        else:
            break
    if rows < (MIN_ROWS if width > 1 else 4):
        return None

    # Nad pierwszym wierszem: nazwy kolumn (do trzech linii wyżej) i nagłówki grup między nimi a tabelą.
    first, columns = index, None
    for above in range(index - 1, max(-1, index - 4), -1):
        line = lines[above]
        if line.is_row or len(line.text) > MAX_HEADING or line.text.endswith((".", ":", ";")):
            break
        if (split := _columns(line.text, width)) is not None:
            first, columns = above, split
            break
    if columns is None and index > 0 and _heading(lines[index - 1]):
        first = index - 1  # tabela bez nazw kolumn, z nagłówkiem grupy nad pierwszym wierszem

    body: list[dict[str, Any]] = []
    between: list[_Line] = []  # linie od poprzedniego wiersza: nagłówki grup i początek złamanej nazwy
    for position in range(first + (columns is not None), last + 1):
        line = lines[position]
        if not line.is_row:
            between.append(line)
            continue
        name: list[_Line] = []
        if not line.label or line.label[0].islower():
            # Złamana nazwa: „Geodezja i planowanie” / „przestrzenne 3510 3090”, „Inżynieria” / „mechaniczna dla” /
            # „przemysłu lotniczego” / „– - - - 2564” — linie od małej litery i jedna od wielkiej (nie nagłówek grupy).
            while between and between[-1].text[:1].islower():
                name.insert(0, between.pop())
            if between and not _UNIT.match(between[-1].text) and not between[-1].text.endswith((":", ".", ";")):
                name.insert(0, between.pop())  # „O zasięgu ogólnopolskim:” to nagłówek, nie początek nazwy
        body += [{"grupa": group.text, "zakres": (group.start, group.end)} for group in between]
        between = []
        label = " ".join([*(part.text for part in name), line.label or ""]).strip()
        body.append({"komorki": [label, *(line.values or [])], "zakres": (name[0] if name else line).span_to(line)})
    return first, last, {"typ": "tabela", "kolumny": ["", *columns] if columns else None, "wiersze": body}


def _pipe_table(lines: list[_Line], index: int) -> tuple[int, int, dict[str, Any]] | None:
    """Tabela ze strony WWW: kolejne linie „komórka | nazwa kolumny: wartość | …” (pierwsza to nazwy kolumn)."""
    if " | " not in lines[index].text:
        return None
    last = index
    while last + 1 < len(lines) and " | " in lines[last + 1].text:
        last += 1
    if last - index < 1:
        return None
    cells = [line.text.split(" | ") for line in lines[index : last + 1]]
    # Wiersze danych mają przy wartościach nazwy kolumn („green travel: 417 €”). Pierwsza linia bez takich nazw to
    # nagłówek tabeli; gdy fragment zaczyna się w środku tabeli, nazwy kolumn bierzemy z wartości.
    header = None if all(_named(cell) for cell in cells[0][1:]) else cells[0]
    rows = cells[header is not None :]
    names = [_named(cell) for cell in rows[0]] if rows else []
    columns = header if header is not None else ["", *(name or "" for name in names[1:])]
    body = []
    for line, row in zip(lines[index + (header is not None) : last + 1], rows):
        values = [_strip_name(cell, columns[place] if columns and place < len(columns) else "")
                  for place, cell in enumerate(row)]
        body.append({"komorki": values, "zakres": (line.start, line.end)})
    return index, last, {"typ": "tabela", "kolumny": columns, "wiersze": body}


def _named(cell: str) -> str | None:
    found = re.match(r"^([^:]{1,60}): (.+)$", cell)
    return found.group(1) if found else None


def _strip_name(cell: str, column: str) -> str:
    """„green travel: 417 €” pod kolumną „Ryczałt green travel” (albo „green travel”) → „417 €”."""
    name = _named(cell)
    if name and column and name.lower() in column.lower():
        return cell[len(name) + 2 :]
    return cell


def _columns(text: str, width: int) -> list[str] | None:
    """Nazwy kolumn z linii, która dzieli się na `width` części zaczynających się tym samym słowem:
    „studia I stopnia studia II stopnia” → ["studia I stopnia", "studia II stopnia"]."""
    words = text.split()
    if width < 2 or len(words) < width:
        return None
    starts = [place for place, word in enumerate(words) if word.lower() == words[0].lower()]
    if len(starts) != width:
        return None
    return [" ".join(words[start:end]) for start, end in zip(starts, [*starts[1:], len(words)])]


def _heading(line: _Line) -> bool:
    return (not line.is_row and len(line.text) <= 80 and line.text[:1].isupper()
            and not line.text.endswith((".", ":", ";", ",")))


def _paragraph(text: str, lines: list[_Line], marked: list[list[int]] | None,
               paragraphs: Callable[[str], str] | None,
               find: Callable[[str, str], list[int] | None] | None) -> dict[str, Any]:
    raw = "\n".join(line.text for line in lines)
    shown = paragraphs(raw) if paragraphs else raw
    selections: list[list[int]] = []
    for first, last in (marked or []) if find else []:
        start, end = max(first, lines[0].start), min(last, lines[-1].end)
        if start < end and (found := find(shown, text[start:end])):
            selections.append(found)
    return {"typ": "tekst", "tekst": shown, "zaznaczenia": sorted(selections)}


def _overlaps(span: tuple[int, int], marked: list[list[int]] | None) -> bool:
    return any(span[0] < last and first < span[1] for first, last in marked or [])
