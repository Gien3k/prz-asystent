"""Linie tekstu z PDF przygotowane do parsowania: bez numerów stron, stopek, ramek i dzielenia wyrazów."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass

# Linia powtarzająca się na co najmniej tylu stronach (po zamianie cyfr na #) jest nagłówkiem albo stopką.
_REPEAT_SHARE = 0.3
_EDGE_LINES = 3  # ile linii z góry i z dołu strony sprawdzamy pod kątem nagłówków i stopek
_DIGITS = re.compile(r"\d+")
_PAGE_NUMBER = re.compile(r"^(?:-\s*)?\d{1,3}(?:\s*-)?$|^(?:str(?:ona)?\.?\s*)?\d{1,3}\s*(?:/|z)\s*\d{1,3}$", re.IGNORECASE)
# Ramka na pierwszej stronie tekstu ujednoliconego z Kancelarii Sejmu, wpleciona w treść art. 2.
_ELI_BOX_START = re.compile(r"^Opracowano na$|^Opracowano na podstawie", re.IGNORECASE)
# Linie struktury („§ 19”, „Art. 5.”, „2.”) nigdy nie są nagłówkami stron, choć po zamianie cyfr wyglądają podobnie.
# Nagłówek numerowanego załącznika powtarza się na każdej jego stronie, ale pierwsze wystąpienie wyznacza
# początek załącznika (powtórzenia pomija parser).
_STRUCTURAL = re.compile(r"^(?:§|Art\.|Rozdział|DZIAŁ|\d+[a-z]?[.)]|Załącznik\s+nr|ZAŁĄCZNIK\s+(?:nr|NR))")
# Przypis w tekstach z Dziennika Ustaw, np. „13) Dodany przez § 1 pkt 3 rozporządzenia … (Dz. U. poz. 832)”.
_FOOTNOTE = re.compile(
    r"^\d+\)\s+(?:\d+\)\s+)*(?:Dodan|Zmienion|W brzmieniu|W tym brzmieniu|Uchylon|Ze zmian|Zmiany|Niniejsz|Utracił"
    r"|Stracił|Minister\s"
    # „10) Zdanie pierwsze w tym brzmieniu obowiązuje…”, „107) Dział dodany przez…”, „17) Oznaczenie ust. 1 nadane…”,
    # „52) Wprowadzenie do wyliczenia w brzmieniu ustalonym przez…”, „53) Zdanie pierwsze ze zmianą wprowadzoną…”
    r"|(?:Zdanie|Dział|Rozdział|Oznaczenie|Część|Wprowadzenie)\b.{0,60}?\b"
    r"(?:dodan|uchylon|brzmieni|nadan|zmienion|zmian|obowiązuj)"
    # Każdy przypis tekstu jednolitego odsyła do aktu „…, o której mowa w odnośniku 1.”
    r"|(?=.{0,200}?\bmowa\s+w\s+odnośniku\s+\d))"
)
_FOOTNOTE_AREA = 0.5  # przypisy szukamy w dolnej połowie strony
# Data wygenerowania tekstu ujednoliconego w nagłówku każdej strony („2026-10-16”): bez liter, więc nie łapie jej
# wykrywanie powtarzających się nagłówków.
_DATE_STAMP = re.compile(r"^\d{4}-\d{2}-\d{2}$")
# Notka na marginesie tekstu ujednoliconego o zmianie, która wejdzie w życie później, łamana na krótkie linie:
# „Dodany pkt 12 w” / „ust. 1 w art. 68” / „wejdzie w życie z” / „dn. 19.02.2027 r.” / „(Dz. U. z 2026 r.” / „poz. 187).”
_MARGIN_NOTE = re.compile(r"^(?:Dodan[aey]?|Nowe brzmieni[ea]|Uchylon[aey]?|Skreślon[aey]?|Zmienion[aey]?)\b")
_MARGIN_WIDTH = 25
_MARGIN_LINES = 14
_INVISIBLE = str.maketrans({"￾": None, "­": None, "﻿": None})
# Znaki z prywatnego obszaru Unicode, które dają PDF-y z Worda dla czcionek Symbol i Wingdings: myślnik, punktory,
# kratki i znaczniki formularzy, znaki wzorów. Bez zamiany wyświetlają się jako puste kwadraty, a model ich nie rozumie.
_SYMBOLS = str.maketrans({
    "": "–", "": "•", "": "▪", "": "➢", "": "☐", "": "∑", "": "=",
    "": "✓", "": "✗", "": "✓", "": "✗", "": " ",
})
# Odsyłacz do przypisu sklejony z numerem załącznika w tekstach z Dziennika Ustaw: „Załącznik nr 138)” to załącznik
# nr 1 z przypisem 38. Bez rozdzielenia parser nie rozpoznaje nagłówka i treść załącznika trafia do ostatniego §.
_ATTACHMENT_NOTE = re.compile(r"^((?:ZAŁĄCZNIK|Załącznik)\s+(?:nr|Nr|NR)\.?\s*)(\d+)\)$")
_ATTACHMENT_HEADING = re.compile(r"^(?:ZAŁĄCZNIK|Załącznik)\s+(?:nr|Nr|NR)\.?\s*\d+[a-z]?\b.{0,80}$")
# „3. (uchylony)26)”: odsyłacz do przypisu po uchylonym przepisie.
_REPEALED_NOTE = re.compile(r"(\((?:uchylon|skreślon)[aeiy]?\))(\d+)\)")


@dataclass(frozen=True)
class Line:
    text: str
    page: int  # numer strony PDF, od 1


def prepare(pages: list[str], footnotes: bool = False) -> list[Line]:
    """Linie ze wszystkich stron po usunięciu numerów stron, nagłówków, stopek i dzielenia wyrazów.

    `footnotes=True` (akty z Dziennika Ustaw) usuwa też przypisy: od pierwszej linii przypisu w dolnej
    połowie strony do końca strony, bo dalsze linie przypisu wyglądają jak zwykłe punkty („1) w zakresie…”),
    oraz notki na marginesie tekstu ujednoliconego o przyszłych zmianach (`margin_notes`).
    """
    per_page = _page_lines(pages)
    repeated = _repeated_edge_lines(per_page)
    known_notes = set(_footnotes(per_page)) if footnotes else set()
    pages_kept: list[list[str]] = []
    for page_lines in per_page:
        kept = [
            text
            for index, text in enumerate(page_lines)
            if not _is_page_artifact(text, index, len(page_lines), repeated)
        ]
        if footnotes:
            notes = {index for start, end in _margin_note_spans(kept) for index in range(start, end)}
            kept = _drop_footnotes([text for index, text in enumerate(kept) if index not in notes])
            kept = [_without_note_marks(text, known_notes) for text in kept]
        pages_kept.append([text for text in _drop_eli_box(kept) if not _calendar_grid(text)])
    _attachment_headings_first(pages_kept)
    lines = [Line(text, number) for number, kept in enumerate(pages_kept, start=1) for text in kept]
    return _join_hyphenated(lines)


def _attachment_headings_first(pages: list[list[str]]) -> None:
    """Nagłówki załączników zapisane w PDF po treści swojej strony (zarządzenie 25/2019: „Załącznik nr 4 …” jako
    ostatnia linia strony z tabelą zał. 4) idą na początek strony. Bez tego treść każdego załącznika trafiała pod
    numer następnego. Tylko przy takim układzie na co najmniej dwóch stronach albo na ostatniej stronie — pojedynczy
    nagłówek na dole strony może zaczynać załącznik z następnej strony."""
    ending = [index for index, kept in enumerate(pages) if len(kept) >= 2 and _ATTACHMENT_HEADING.match(kept[-1])
              and not _ATTACHMENT_HEADING.match(kept[0])]
    if len(ending) >= 2 or ending == [len(pages) - 1]:
        for index in ending:
            pages[index].insert(0, pages[index].pop())


def _calendar_grid(text: str) -> bool:
    """Wiersz siatki kalendarza z grafiki w harmonogramie roku („7 14 21 28 5 12 19 26 …”): same numery dni, rosnące
    o 1 albo o 7 (kolejne dni lub tygodnie) i zaczynające się od nowa z nowym miesiącem. Bez znaczenia dla odpowiedzi;
    w korpusie występuje tylko w harmonogramach (56 linii), opisy dni i legenda zostają."""
    tokens = text.split()
    if len(tokens) < 6 or not all(token.isdigit() and 1 <= int(token) <= 31 for token in tokens):
        return False
    steps = [int(b) - int(a) for a, b in zip(tokens, tokens[1:])]
    return sum(1 for step in steps if step in (1, 7) or step < 0) >= 0.7 * len(steps)


def _without_note_marks(text: str, notes: set[str]) -> str:
    """Usuwa odsyłacz do przypisu z nagłówka załącznika i po „(uchylony)”, gdy taki przypis jest w tekście.

    W „Załącznik nr 138)” numer załącznika to najkrótszy początek, po którym zostaje numer istniejącego przypisu.
    """
    if heading := _ATTACHMENT_NOTE.match(text):
        digits = heading.group(2)
        for split in range(1, len(digits)):
            if digits[split:] in notes:
                return f"{heading.group(1)}{digits[:split]}"
        return text
    return _REPEALED_NOTE.sub(lambda m: m.group(1) if m.group(2) in notes else m.group(0), text)


def margin_notes(pages: list[str]) -> list[str]:
    """Notki z marginesu tekstu ujednoliconego, np. „Dodany pkt 12 w ust. 1 w art. 68 wejdzie w życie z dn.
    19.02.2027 r. (Dz. U. z 2026 r. poz. 187).” — źródło dat wejścia w życie brzmień „po zmianie”."""
    return [" ".join(page_lines[start:end]) for page_lines in _page_lines(pages)
            for start, end in _margin_note_spans(page_lines)]


def footnotes(pages: list[str]) -> dict[str, str]:
    """Przypisy tekstu jednolitego: numer → treść, np. „16” → „W brzmieniu ustalonym przez art. 1 … ustawy z dnia
    …, która wchodzi w życie z dniem 1 stycznia 2027 r.” — źródło dat brzmień „2.16) …”."""
    return _footnotes(_page_lines(pages))


def _footnotes(per_page: list[list[str]]) -> dict[str, str]:
    found: dict[str, str] = {}
    for page_lines in per_page:
        start = int(len(page_lines) * _FOOTNOTE_AREA)
        first = next((i for i in range(start, len(page_lines)) if _FOOTNOTE.match(page_lines[i])), None)
        number = None
        for text in page_lines[first:] if first is not None else []:
            if _FOOTNOTE.match(text):
                number, _, text = text.partition(")")
                found[number] = text.strip()
            elif number is not None and not _PAGE_NUMBER.match(text):
                joined = found[number]
                found[number] = joined[:-1] + text if joined.endswith("-") else f"{joined} {text}"
    return found


def _page_lines(pages: list[str]) -> list[list[str]]:
    return [
        [text for line in page.replace("\r", "").split("\n")
         if (text := line.translate(_INVISIBLE).translate(_SYMBOLS).strip())]
        for page in pages
    ]


def _margin_note_spans(page_lines: list[str]) -> list[tuple[int, int]]:
    """Zakresy linii notek na marginesie: krótkie linie od „Dodany…”/„Nowe brzmienie…” do zamykającego „).”,
    o ile notka mówi o wejściu w życie."""
    spans: list[tuple[int, int]] = []
    index = 0
    while index < len(page_lines):
        if _MARGIN_NOTE.match(page_lines[index]) and len(page_lines[index]) <= _MARGIN_WIDTH:
            end = index + 1
            while (end < len(page_lines) and end - index < _MARGIN_LINES and len(page_lines[end]) <= _MARGIN_WIDTH
                   and not page_lines[end - 1].endswith(").")):
                end += 1
            if re.search(r"w\s+życie", " ".join(page_lines[index:end])):
                spans.append((index, end))
                index = end
                continue
        index += 1
    return spans


def _drop_footnotes(page_lines: list[str]) -> list[str]:
    start = int(len(page_lines) * _FOOTNOTE_AREA)
    first = next((i for i in range(start, len(page_lines)) if _FOOTNOTE.match(page_lines[i])), None)
    return page_lines if first is None else page_lines[:first]


def _repeated_edge_lines(per_page: list[list[str]]) -> set[str]:
    if len(per_page) < 4:
        return set()
    counter: Counter[str] = Counter()
    for page_lines in per_page:
        edges = set(page_lines[:_EDGE_LINES] + page_lines[-_EDGE_LINES:])
        counter.update(
            _DIGITS.sub("#", text)
            for text in edges
            if not _STRUCTURAL.match(text) and sum(char.isalpha() for char in text) >= 3
        )
    threshold = max(3, int(len(per_page) * _REPEAT_SHARE))
    return {pattern for pattern, count in counter.items() if count >= threshold}


def _is_page_artifact(text: str, index: int, count: int, repeated: set[str]) -> bool:
    at_edge = index < _EDGE_LINES or index >= count - _EDGE_LINES
    if not at_edge or _STRUCTURAL.match(text) and not _PAGE_NUMBER.match(text):
        return False
    return bool(_PAGE_NUMBER.match(text) or _DATE_STAMP.match(text)) or _DIGITS.sub("#", text) in repeated


def _drop_eli_box(lines: list[str]) -> list[str]:
    """Usuwa ramkę „Opracowano na podstawie: t.j. Dz. U. z … poz. …” złożoną z krótkich fragmentów."""
    result: list[str] = []
    in_box = False
    for text in lines:
        if _ELI_BOX_START.match(text):
            in_box = True
            continue
        if in_box and len(text) <= 30 and re.search(r"\d|poz\.|podstawie|t\.j\.|Dz\.", text):
            continue
        in_box = False
        result.append(text)
    return result


def _join_hyphenated(lines: list[Line]) -> list[Line]:
    """Łączy wyrazy przeniesione do następnej linii („prze-” + „kazania”)."""
    result: list[Line] = []
    for line in lines:
        previous = result[-1] if result else None
        if (
            previous is not None
            and re.search(r"[a-ząćęłńóśźż]-$", previous.text)
            and re.match(r"[a-ząćęłńóśźż]", line.text)
        ):
            head, _, rest = line.text.partition(" ")
            result[-1] = Line(previous.text[:-1] + head, previous.page)
            if rest:
                result.append(Line(rest, line.page))
            continue
        result.append(line)
    return result
