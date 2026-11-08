"""Parser struktury aktów prawnych: części dokumentu, drzewo jednostek i fragmenty do indeksu.

Numerację rozpoznajemy z kontrolą kolejności: linia „3.” jest ustępem tylko wtedy, gdy spodziewamy się
ust. 3 (albo 2a po ust. 2). Dzięki temu „§ 38 ust. 2 stosuje się…” na początku linii albo rok „2023.”
nie tworzą fałszywych jednostek.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass, field

from .lines import Line

_DZIAL = re.compile(r"^DZIAŁ\s+([IVXLC]+[a-z]?)\.?\s*(.*)$")
_ROZDZIAL = re.compile(r"^Rozdział\s+([IVXLC]+|\d+[a-z]?)\b\.?\s*(.*)$")
# Po numerze może stać odsyłacz do przypisu z Dziennika Ustaw, np. „§ 20.13) 1. Wzór…”.
_PARAGRAF = re.compile(r"^§\s*(\d+[a-z]*)\.?(?:\d+\))?(?:\s+(.*))?$")
# „Art. 179.45) …”: numer przypisu; powtórzony numer artykułu z przypisem to przyszłe brzmienie (jak przy ustępach).
_ARTYKUL = re.compile(r"^Art\.\s*(\d+[a-z]*)\.(?:(?P<note>\d+)\))?\s*(?P<text>.*)$")
# Spacja po numerze bywa zgubiona w PDF („10.Nie dopuszcza się…”); wtedy ustęp poznajemy po wielkiej literze.
# „2.16) …”: numer przypisu przy ustępie; w tekście jednolitym powtórzony numer z przypisem to brzmienie, które
# wejdzie w życie później („16) W brzmieniu ustalonym przez …, która wchodzi w życie z dniem …”).
# Numer z przypisem stoi w PDF tekstów jednolitych często sam w linii („5.96)”, „3)70)”), a treść jest w następnej.
_USTEP = re.compile(
    r"^(\d+[a-z]*)\.(?:(?P<note>\d+)\)(?:\s+|$|(?=[A-ZĄĆĘŁŃÓŚŹŻ]))|\s+|(?=[A-ZĄĆĘŁŃÓŚŹŻ]))(?P<text>.*)$")
_PUNKT = re.compile(r"^(\d+[a-z]*)\)(?:(?P<note>\d+)\)(?:\s+|$)|\s+)(?P<text>.*)$")
_LITERA = re.compile(r"^([a-z])\)(?:(?P<note>\d+)\)(?:\s+|$)|\s+)(?P<text>.*)$")
_TIRET = re.compile(r"^[–—-]\s+(.*)$")
# „Załącznik nr 1 do zarządzenia …” albo sam „Załącznik nr 1” w osobnej linii.
_ATTACHMENT = re.compile(r"^(?:ZAŁĄCZNIK|Załącznik)(?:\s+(?:nr|Nr|NR)\.?\s*(\d+[a-z]?))?(?:\s+do\b|\s*$)")
_ATTACHMENT_ACT = re.compile(r"\bdo\s+(?:zarządzenia|uchwały)\s+(?:nr|Nr|NR)\.?\s*(\d+/\d{4})")  # „… do zarządzenia nr 17/2026”
# Treść po numerze paragrafu musi zaczynać się jak przepis, a nie jak odesłanie („§ 38 ust. 2 …”).
# Odesłanie łamane w PDF tak, że linia zaczyna się od „§ 1 Kodeksu pracy …” (regulamin pracy), też nie jest paragrafem.
_PARAGRAF_TEXT_START = re.compile(r"^(?!(?:Kodeks\w*|Konstytucji)\b)(?:[A-ZĄĆĘŁŃÓŚŹŻ(„\"]|\d+[a-z]?\.(?:\d+\))?\s)")
# Linia przed „§ 29.” kończy się spójnikiem albo przyimkiem („… z uwzględnieniem ust. 2-3 i 7 oraz” / „§ 29.”):
# to dalszy ciąg odesłania złamanego w PDF, a nie nowy paragraf (regulamin pracy, § 28 ust. 1).
_UNFINISHED = re.compile(r"(?:\b(?:oraz|i|lub|albo|w|we|z|ze|do|na|o|od|po|przez|według|mowa)|,)$")
# „Otrzymują: wszystkie jednostki…” kończy treść zarządzenia; dalej są załączniki (np. tabele opłat).
_DISTRIBUTION = re.compile(r"^Otrzymują\b")
# Linia spisu treści: kropki prowadzące albo krótki tytuł zakończony numerem strony (ale nie „Rozdział 1”).
_TOC_DOTS = re.compile(r"(?:\.{4,}|…{2,})\s*(\d{1,3})$")
_TOC_TITLE = re.compile(r"^(?!(?:Rozdział|DZIAŁ|§|Art\.)\s*\S+$)(.{3,100}?\D)\s(\d{1,3})$")
_SIGNATURE = re.compile(r"^(?:Rektor|Prorektor|Przewodnicząc[ay])\b.{0,60}(?:prof\.|dr)", re.IGNORECASE)
_SENTENCE_END = re.compile(r"[.;:]$")
_ABBREVIATIONS = {"ust.", "art.", "pkt", "pkt.", "lit.", "nr", "r.", "tj.", "np.", "ok.", "dz.", "u.", "poz.", "§"}
_CHUNK_CHARS = 1200  # wielkość fragmentu dla części bez paragrafów (np. formularze)

# Poziomy zagnieżdżenia: jednostka może mieć dzieci tylko o wyższym poziomie.
LEVELS = {
    "dzial": 0, "rozdzial": 1, "oddzial": 2, "paragraf": 3, "artykul": 3, "tekst": 3,
    "ustep": 4, "punkt": 5, "litera": 6, "tiret": 7,
}
_PREFIXES = {"ustep": "{}. ", "punkt": "{}) ", "litera": "{}) ", "tiret": "– "}
# Tekst ujednolicony Kancelarii Sejmu: „[” otwiera brzmienie obowiązujące do czasu zmiany,
# „<” brzmienie, które dopiero wejdzie w życie.
_STATUS = {"[": "przed_zmiana", "<": "po_zmianie"}
_CLOSING = {"przed_zmiana": "]", "po_zmianie": ">"}
_STATUS_LABELS = {"przed_zmiana": " (brzmienie przed zmianą)", "po_zmianie": " (brzmienie po zmianie)"}
_BLOCK_LINES = 120  # najdłuższy blok w tekście ujednoliconym ustawy ma 56 linii


@dataclass
class Unit:
    kind: str
    number: str = ""
    title: str = ""  # nazwa działu, rozdziału albo oddziału
    text: str = ""  # własny tekst jednostki, bez dzieci
    page: int = 0
    children: list[Unit] = field(default_factory=list)
    status: str = ""  # „przed_zmiana” albo „po_zmianie” w tekście ujednoliconym
    note: str = ""  # numer przypisu z datą wejścia w życie przyszłego brzmienia (tekst jednolity)

    def append(self, text: str) -> None:
        # Przepisy to proza łamana w PDF, więc łączymy spacją; tekst poza strukturą (tabele, formularze)
        # zachowuje podział na wiersze, np. „Informatyka 3450”.
        separator = "\n" if self.kind == "tekst" else " "
        self.text = f"{self.text}{separator}{text}".strip()


@dataclass
class Segment:
    """Część pliku: akt, regulacja w załączniku albo kolejny załącznik."""

    id: str
    heading: str
    page: int
    attachment_number: str | None = None
    preamble: list[str] = field(default_factory=list)  # tytuł i podstawa prawna, bez spisu treści
    root: Unit = field(default_factory=lambda: Unit("korzen"))
    body_chars: int = 0  # znaki treści (do sprawdzania, czy nic nie zginęło)
    pre_body: list[Line] = field(default_factory=list, repr=False)  # wszystkie linie przed pierwszą jednostką


@dataclass
class Chunk:
    id: str  # np. „§54/ust3”, „zal13/§2”, „art75/ust4”
    segment: str
    unit: str  # np. „§ 54 ust. 3”
    path: list[str]  # nagłówki nad jednostką, np. ["Rozdział 7 …", "Ukończenie studiów"]
    text: str
    page: int
    note: str = ""  # numer przypisu z datą wejścia w życie brzmienia po zmianie (tekst jednolity)


@dataclass
class ParsedText:
    segments: list[Segment]
    warnings: list[str]


def parse(lines: list[Line], future_notes: frozenset[str] = frozenset()) -> ParsedText:
    """`future_notes`: numery przypisów tekstu jednolitego o zmianie, która wejdzie w życie po dniu tekstu: punkt
    albo litera dodane z takim przypisem są brzmieniem po zmianie."""
    parser = _Parser(lines, future_notes)
    parser.run()
    for segment in parser.segments:
        if segment.root.children:
            segment.preamble = [line.text for line in segment.pre_body if _toc_page(line.text) is None]
        else:
            # Część bez paragrafów (formularz, tabela kryteriów): cała jej treść to tekst, łącznie z liniami
            # kończącymi się liczbą, które w spisie treści byłyby numerami stron.
            segment.root.children = [Unit("tekst", text=line.text, page=line.page) for line in segment.pre_body]
            segment.body_chars = sum(len(line.text) for line in segment.pre_body)
    segments = [segment for segment in parser.segments if segment.root.children or segment.preamble]
    _name_segments(segments)
    # Obwieszczenie przytacza wybrane artykuły innych ustaw, więc przerwy w numeracji są tam naturalne.
    warnings = [f"{s.id or 'tekst'}: {message}" for s, message in parser.warnings if s.id != "obwieszczenie"]
    return ParsedText(segments, warnings)


class _Parser:
    def __init__(self, lines: list[Line], future_notes: frozenset[str] = frozenset()) -> None:
        self.lines = lines
        self.future_notes = future_notes
        self.segments: list[Segment] = []
        self.warnings: list[tuple[Segment, str]] = []
        self.stack: list[Unit] = []
        self.body_started = False
        self.last_top: Unit | None = None
        self.title_lines: set[int] = set()
        self.marker = ""  # „[” albo „<” przed bieżącą linią tekstu ujednoliconego
        self.block = ""  # otwarty blok „<2b. … 2c. … 2f. …>”: dalsze jednostki bloku mają ten sam status
        self._new_segment("", lines[0].page if lines else 1)

    @property
    def segment(self) -> Segment:
        return self.segments[-1]

    def run(self) -> None:
        index = 0
        while index < len(self.lines):
            index = self._consume(index)

    def _consume(self, index: int) -> int:
        line = self.lines[index]
        if index in self.title_lines and self.body_started:
            return index + 1  # dalsza część nagłówka załącznika (`_inner_heading`)
        if self.body_started and (attachment := _ATTACHMENT.match(line.text)):
            if attachment.group(1) is None or attachment.group(1) != self.segment.attachment_number:
                inner = self._inner_heading(index)
                heading = f"{line.text} — {self.lines[inner].text}" if inner is not None else line.text
                self._new_segment(heading, line.page, attachment.group(1))
            return index + 1  # powtórzony na kolejnej stronie nagłówek tego samego załącznika pomijamy
        if self.body_started and _DISTRIBUTION.match(line.text):
            self._new_segment("Załączniki", line.page, attachment_number="")
            return index + 1
        if self.body_started and self._toc_block_at(index):
            # Spis treści w środku pliku (np. regulamin po uchwale) zaczyna nową część.
            self._new_segment("", line.page)
            while index < len(self.lines) and _toc_page(self.lines[index].text) is not None:
                index += 1
            return index
        pending = [line.text]
        while pending:
            self._classify(pending.pop(), line.page, index)
            if (rest := self._detach_merged()) is not None:
                pending.append(rest)
        return index + 1

    def _classify(self, text: str, page: int, index: int) -> None:
        if index in self.title_lines:
            return
        if not self.body_started and _toc_page(text) is not None:
            self.segment.pre_body.append(Line(text, page))
            return
        self.marker = ""
        if text[:1] in _STATUS and _is_structural(text[1:].lstrip()):
            self.marker, text = text[0], text[1:].lstrip()
            self.block = self.marker if self._block_closes(index, self.marker) else ""
        elif self.block and _is_structural(text):
            self.marker = self.block  # kolejny ustęp albo punkt bloku: „2c.” w „<2b. … 2c. … 2f. …>”
        if self.block and text.rstrip().endswith(_CLOSING[_STATUS[self.block]]):
            self.block = ""
        if match := _DZIAL.match(text):
            self._open(Unit("dzial", match.group(1), title=match.group(2) or self._title_after(index), page=page))
            return
        if match := _ROZDZIAL.match(text):
            self._open(Unit("rozdzial", match.group(1), title=match.group(2) or self._title_after(index), page=page))
            return
        if (match := _ARTYKUL.match(text)) and self._accepts_top(match.group(1), "artykul", page, match.group("note")):
            self._open_top("artykul", match.group(1), match.group("text"), page, match.group("note") or "")
            return
        if (
            (match := _PARAGRAF.match(text))
            and _PARAGRAF_TEXT_START.match(match.group(2) or "A")
            and not (self.body_started and index > 0 and _UNFINISHED.search(self.lines[index - 1].text))
            and self._accepts_top(match.group(1), "paragraf", page)
        ):
            self._open_top("paragraf", match.group(1), match.group(2) or "", page)
            return
        if not self.body_started:
            self.segment.pre_body.append(Line(text, page))
            return
        if _SIGNATURE.match(text):
            return
        self.segment.body_chars += len(text)
        if (title := self._oddzial_heading(text, index)) is not None:
            self._open(Unit("oddzial", title=title, page=page))
            return
        if self._try_numbered(text, page):
            return
        target = self.stack[-1] if self.stack else self.segment.root
        if target.kind in {"dzial", "rozdzial", "oddzial", "korzen"}:
            # Tekst bez numeru tuż pod nagłówkiem: osobna jednostka, żeby nie zginął w tytule.
            self._open(Unit("tekst", text=text, page=page))
        else:
            target.append(text)

    def _inner_heading(self, index: int) -> int | None:
        """Drugi nagłówek tego samego załącznika aktu zmieniającego: „Załącznik nr 2 do zarządzenia nr 17/2026” /
        „Załącznik nr 3 do Regulaminu wynagradzania …” (albo „… do zarządzenia nr 39/2021” po „Rektora PRz z dnia …”).
        Akt odsyła do swojej numeracji („w brzmieniu określonym w załączniku nr 2 do niniejszego zarządzenia”), więc
        to jeden załącznik o numerze z pierwszego nagłówka; drugi i linie między nimi pomijamy. Zwraca jego indeks."""
        own = _ATTACHMENT_ACT.search(self.lines[index].text)
        if own is None:
            return None
        for following in range(index + 1, min(index + 4, len(self.lines))):
            text = self.lines[following].text
            if (inner := _ATTACHMENT.match(text)) and inner.group(1):
                other = _ATTACHMENT_ACT.search(text)
                if other is not None and other.group(1) == own.group(1):
                    return None  # kolejny załącznik tego samego aktu
                self.title_lines.update(range(index + 1, following + 1))
                return following
            if len(text) >= 70:
                return None
        return None

    def _block_closes(self, index: int, marker: str) -> bool:
        """Czy blok otwarty w linii `index` („[” albo „<”) zamyka się, zanim otworzy się następny. Bez zamknięcia
        (znak w innym znaczeniu) status dotyczy tylko tej linii, żeby nie objął reszty dokumentu."""
        closing = _CLOSING[_STATUS[marker]]
        for following in self.lines[index: index + _BLOCK_LINES]:
            text = following.text
            if following is not self.lines[index] and text[:1] in _STATUS and _is_structural(text[1:].lstrip()):
                return False
            if text.rstrip().endswith(closing):
                return True
        return False

    # --- jednostki najwyższego poziomu: § i art. ---

    def _accepts_top(self, number: str, kind: str, page: int, note: str | None = None) -> bool:
        last = self.last_top
        if last is None or last.kind != kind:
            return last is None or number == "1"
        if (self.marker == "<" or note) and _key(number) == _key(last.number):
            return True  # nowe brzmienie tego samego przepisu w tekście ujednoliconym albo jednolitym (z przypisem)
        if _key(number) <= _key(last.number):
            if number == "1":  # numeracja od nowa: kolejna część dokumentu (np. regulamin po uchwale)
                self._new_segment("", page)
                return True
            return False
        gap = _key(number)[0] - _key(last.number)[0]
        if gap > 3:
            return False  # zbyt duży skok: to raczej odesłanie niż nowa jednostka
        if gap > 1:
            self.warnings.append((self.segment, f"po {_label(last)} jest {_label_of(kind, number)}"))
        return True

    def _open_top(self, kind: str, number: str, rest: str, page: int, note: str = "") -> None:
        self.body_started = True
        status = _STATUS.get(self.marker, "")
        last = self.last_top
        if note and last is not None and last.kind == kind and _key(number) == _key(last.number):
            status = status or "po_zmianie"  # „Art. 179.45) …” po „Art. 179.44) …”
            last.status = last.status or "przed_zmiana"
        unit = Unit(kind, number, page=page, status=status, note=note)
        self._open(unit)
        self.last_top = unit
        self.segment.body_chars += len(rest)
        if not rest:
            return
        if (match := _USTEP.match(rest)) and match.group(1) == "1":
            self._open(Unit("ustep", "1", text=match.group("text"), page=page, status=status))
        else:
            unit.text = rest

    # --- ustępy, punkty, litery, tirety ---

    def _try_numbered(self, text: str, page: int) -> bool:
        for kind, pattern in (("ustep", _USTEP), ("punkt", _PUNKT), ("litera", _LITERA)):
            if not (match := pattern.match(text)):
                continue
            parent = self._parent_for(kind)
            # „<3. …” po „[3. …]”: nowe brzmienie tego samego ustępu w tekście ujednoliconym; „2.16) …” po „2. …”:
            # przyszłe brzmienie w tekście jednolitym, z datą w przypisie 16.
            note = match.groupdict().get("note") or ""
            repeated = match.group(1) == _last_number(parent, kind)
            future_version = repeated and (self.marker == "<" or bool(note))
            if match.group(1) in _expected_next(parent, kind) or future_version:
                status = _STATUS.get(self.marker, "") or ("po_zmianie" if future_version else "")
                if not status and kind != "ustep" and note in self.future_notes:
                    status = "po_zmianie"  # dodany punkt, który wejdzie w życie później (art. 68 ust. 1 pkt 12)
                if future_version and note:
                    current = next(c for c in reversed(parent.children) if c.kind == kind and c.number == match.group(1))
                    current.status = current.status or "przed_zmiana"
                unit = Unit(kind, match.group(1), text=match.group("text"), page=page, status=status, note=note)
                self._open(unit, parent)
                return True
        if (match := _TIRET.match(text)) and self.stack:
            parent = self._parent_for("tiret")
            # Część wspólna po punkcie, który zamyka brzmienie przed albo po zmianie („<12) psychologa>” /
            # „– uwzględnia się standardy kształcenia.”), należy do całego wyliczenia, a nie do tego punktu.
            if parent.status and parent.text.rstrip().endswith(_CLOSING[parent.status]) and parent in self.stack:
                position = self.stack.index(parent)
                parent = self.stack[position - 1] if position > 0 else parent
            self._open(Unit("tiret", text=match.group(1), page=page), parent)
            return True
        return False

    def _parent_for(self, kind: str) -> Unit:
        """Najgłębsza otwarta jednostka, która może zawierać jednostkę danego rodzaju."""
        for unit in reversed(self.stack):
            if LEVELS[unit.kind] < LEVELS[kind]:
                return unit
        return self.segment.root

    def _detach_merged(self) -> str | None:
        """Odcina od ostatniej jednostki sklejony z nią kolejny ustęp („… studiów. 2. Student …”).

        Zwraca odcięty tekst do ponownego przetworzenia albo None. Nie dzieli odesłań („w ust. 4. Dalej…”).
        """
        if not self.body_started or not self.stack:
            return None
        unit = self.stack[-1]
        for number in sorted(_expected_next(self._parent_for("ustep"), "ustep")):
            for match in re.finditer(rf"\s(?={re.escape(number)}\.\s*[A-ZĄĆĘŁŃÓŚŹŻ])", unit.text):
                before = unit.text[: match.start()]
                previous_word = before.rsplit(" ", 1)[-1].lower()
                if before.endswith(".") and previous_word not in _ABBREVIATIONS and not previous_word[:-1].isdigit():
                    rest = unit.text[match.end():]
                    unit.text = before
                    return rest
        return None

    # --- nagłówki ---

    def _title_after(self, index: int) -> str:
        """Tytuł działu lub rozdziału w następnej linii („Rozdział 2” / „Prawa i obowiązki studenta”)."""
        if index + 1 >= len(self.lines):
            return ""
        following = self.lines[index + 1].text
        if _is_structural(following) or _SENTENCE_END.search(following) or len(following) > 120:
            return ""
        self.title_lines.add(index + 1)
        if self._title_continues(index + 2):
            self.title_lines.add(index + 2)
            return f"{following} {self.lines[index + 2].text}"
        return following

    def _title_continues(self, index: int) -> bool:
        """Druga linia tytułu („Zasady wyboru, powoływania i odwoływania” / „organów Uczelni”, Statut): krótka, od
        małej litery, bez końca zdania, a zaraz po niej paragraf albo artykuł. Bez tego zostawała osobnym przepisem."""
        if index + 1 >= len(self.lines):
            return False
        text, following = self.lines[index].text, self.lines[index + 1].text
        return (text[:1].islower() and len(text) <= 100 and not _SENTENCE_END.search(text) and not _is_structural(text)
                and (_opens_top(following) or bool(_ROZDZIAL.match(following))))

    def _oddzial_heading(self, text: str, index: int) -> str | None:
        """Krótki nagłówek tematyczny przed paragrafem, np. „Urlop od zajęć”, także w dwóch liniach („Sposób
        wyznaczania i zmiany promotora, promotorów lub promotora” / „pomocniczego”, Regulamin Szkoły Doktorskiej
        2022 — bez tego doklejał się do ostatniego punktu poprzedniego paragrafu). Zwraca tytuł albo None."""
        if len(text) > 100 or _SENTENCE_END.search(text) or not text[:1].isupper():
            return None
        if index + 1 >= len(self.lines):
            return None
        following = self.lines[index + 1].text
        next_is_top = _opens_top(following)
        two_lines = not next_is_top and self._title_continues(index + 1)
        if not (next_is_top or two_lines):
            return None
        current = self.stack[-1] if self.stack else None
        if not (current is None or not current.text or _SENTENCE_END.search(current.text)):
            return None
        if two_lines:
            self.title_lines.add(index + 1)
            return f"{text} {following}"
        return text

    def _toc_block_at(self, index: int) -> bool:
        """Trzy kolejne pozycje spisu treści z niemalejącymi numerami stron."""
        pages = [_toc_page(line.text) for line in self.lines[index : index + 3]]
        return len(pages) == 3 and None not in pages and pages == sorted(pages)

    # --- drzewo ---

    def _open(self, unit: Unit, parent: Unit | None = None) -> None:
        if parent is not None:
            while self.stack and self.stack[-1] is not parent:
                self.stack.pop()
        else:
            while self.stack and LEVELS[self.stack[-1].kind] >= LEVELS[unit.kind]:
                self.stack.pop()
        container = self.stack[-1] if self.stack else self.segment.root
        container.children.append(unit)
        self.stack.append(unit)

    def _new_segment(self, heading: str, page: int, attachment_number: str | None = None) -> None:
        self.segments.append(Segment(id="", heading=heading, page=page, attachment_number=attachment_number))
        self.stack = []
        # Załącznik nie ma spisu treści ani preambuły: jego treść zaczyna się od razu po nagłówku.
        self.body_started = bool(heading)
        self.last_top = None


def _toc_page(text: str) -> int | None:
    """Numer strony, jeśli linia wygląda jak pozycja spisu treści; inaczej None."""
    if match := _TOC_DOTS.search(text):
        return int(match.group(1))
    if not (match := _TOC_TITLE.match(text)):
        return None
    before = match.group(1).rstrip()
    if before.endswith((",", ";", ":", "§")) or before.rsplit(" ", 1)[-1] in _ABBREVIATIONS:
        return None  # np. „… o którym mowa w ust. 2” albo „… poz. 1668” to treść, nie spis treści
    return int(match.group(2))


def _last_number(parent: Unit, kind: str) -> str | None:
    return next((child.number for child in reversed(parent.children) if child.kind == kind), None)


def _expected_next(parent: Unit, kind: str) -> set[str]:
    """Numery, które mogą teraz wystąpić: kolejny, wariant z literą (2a po 2) albo 1 na początku."""
    last = _last_number(parent, kind)
    if last is None:
        return {"a"} if kind == "litera" else {"1"}
    if kind == "litera":
        return {chr(ord(last) + 1)} if last < "z" else set()
    base, suffix = _key(last)
    return {str(base + 1), f"{base}{chr(ord(suffix[-1]) + 1)}" if suffix else f"{base}a"}


def _key(number: str) -> tuple[int, str]:
    match = re.match(r"(\d+)([a-z]*)", number)
    return (int(match.group(1)), match.group(2)) if match else (0, number)


def _status_label(unit: Unit) -> str:
    return _STATUS_LABELS.get(unit.status, "")


def _unmarked(text: str, *statuses: str) -> str:
    """Bez znaku zamykającego brzmienie w tekście ujednoliconym: „…na tych studiach.]”, „…do dyplomu.>”."""
    for status in statuses:
        closing = _CLOSING.get(status)
        if closing and text.rstrip().endswith(closing):
            return text.rstrip()[:-1].rstrip()
    return text


def _label(unit: Unit) -> str:
    return _label_of(unit.kind, unit.number)


def _label_of(kind: str, number: str) -> str:
    return f"§ {number}" if kind == "paragraf" else f"art. {number}"


def _opens_top(text: str) -> bool:
    """Linia zaczyna paragraf albo artykuł — a nie odesłanie złamane w PDF („§ 17 ust. 8.” po „… stosuje się
    odpowiednio”, Statut z 2019 r.), po którym nagłówek tematyczny byłby w rzeczywistości końcem zdania."""
    paragraph = _PARAGRAF.match(text)
    return bool(paragraph and _PARAGRAF_TEXT_START.match(paragraph.group(2) or "A")) or bool(_ARTYKUL.match(text))


def _is_structural(text: str) -> bool:
    return any(p.match(text) for p in (_DZIAL, _ROZDZIAL, _PARAGRAF, _ARTYKUL, _USTEP, _PUNKT, _ATTACHMENT))


def walk(unit: Unit) -> Iterator[Unit]:
    for child in unit.children:
        yield child
        yield from walk(child)


def _name_segments(segments: list[Segment]) -> None:
    """Nazwy części: załączniki numerowane „zal<N>”, największa część bez numeru to tekst główny („”)."""
    sizes = {id(s): sum(1 for u in walk(s.root) if u.kind in {"paragraf", "artykul"}) for s in segments}
    unnumbered = [s for s in segments if s.attachment_number is None]
    main = max(unnumbered, key=lambda s: (sizes[id(s)], s.body_chars), default=None)
    used: set[str] = set()
    for segment in segments:
        if segment is main:
            name = ""
        elif segment.attachment_number is not None:
            name = f"zal{segment.attachment_number}"
        elif any("OBWIESZCZENIE" in line.upper() for line in segment.preamble[:8]):
            name = "obwieszczenie"
        elif segment.preamble and re.match(r"(?i)(uchwała|zarządzenie)", segment.preamble[0]):
            name = "akt"
        else:
            name = "czesc"
        candidate, suffix = name, 2
        while candidate in used:
            candidate, suffix = f"{name}-{suffix}", suffix + 1
        segment.id = candidate
        used.add(candidate)


# --- fragmenty do indeksu ---


def chunks(parsed: ParsedText) -> list[Chunk]:
    result: list[Chunk] = []
    for segment in parsed.segments:
        if any(unit.kind in {"paragraf", "artykul"} for unit in walk(segment.root)):
            result += _structured_chunks(segment)
        else:
            result += _plain_chunks(segment)
    return result


def _structured_chunks(segment: Segment) -> list[Chunk]:
    result: list[Chunk] = []

    def visit(unit: Unit, path: list[str]) -> None:
        if unit.kind in {"dzial", "rozdzial", "oddzial"}:
            name = {"dzial": "Dział", "rozdzial": "Rozdział"}.get(unit.kind)
            heading = f"{name} {unit.number} {unit.title}".strip() if name else unit.title
            for child in unit.children:
                visit(child, [*path, heading])
            return
        if unit.kind in {"paragraf", "artykul"}:
            future = "@po_zmianie" if unit.status == "po_zmianie" else ""
            local = (f"§{unit.number}" if unit.kind == "paragraf" else f"art{unit.number}") + future
            label = _label(unit) + _status_label(unit)
            ustepy = [child for child in unit.children if child.kind == "ustep"]
            if not ustepy:
                if not unit.status and (pair := _versions(unit)):
                    for status, text, note in pair:
                        suffix = "@po_zmianie" if status == "po_zmianie" else ""
                        result.append(_chunk(segment, local + suffix, label + _STATUS_LABELS[status], path, text,
                                             unit.page, note or unit.note))
                    return
                result.append(_chunk(segment, local, label, path, _unmarked(_render(unit), unit.status), unit.page,
                                     unit.note))
                return
            # Tekst przed ustępami i punkty spoza ustępów, żeby żadna treść paragrafu nie zginęła.
            intro = _render(Unit(unit.kind, text=unit.text, children=[c for c in unit.children if c.kind != "ustep"]))
            if intro:
                result.append(_chunk(segment, local, label, path, _unmarked(intro, unit.status), unit.page, unit.note))
            for ustep in ustepy:
                if not ustep.status and not unit.status and (pair := _versions(ustep, f"{ustep.number}. ")):
                    for status, text, note in pair:
                        suffix = "@po_zmianie" if status == "po_zmianie" else ""
                        result.append(_chunk(segment, f"{local}/ust{ustep.number}{suffix}",
                                             f"{label} ust. {ustep.number}{_STATUS_LABELS[status]}", path, text,
                                             ustep.page, note or ustep.note or unit.note))
                    continue
                ustep_future = "@po_zmianie" if ustep.status == "po_zmianie" and not future else ""
                result.append(_chunk(segment, f"{local}/ust{ustep.number}{ustep_future}",
                                     f"{label} ust. {ustep.number}{_status_label(ustep)}", path,
                                     _unmarked(_render(ustep, f"{ustep.number}. "), ustep.status, unit.status),
                                     ustep.page, ustep.note or unit.note))
            return
        if unit.kind == "tekst":
            number = sum(1 for chunk in result if chunk.id.split("/")[-1].startswith("tekst")) + 1
            result.append(_chunk(segment, f"tekst{number}", f"tekst {number}", path, _render(unit), unit.page))

    for child in segment.root.children:
        visit(child, [])
    return result


def _plain_chunks(segment: Segment) -> list[Chunk]:
    """Części bez paragrafów (np. formularze) dzielimy na kawałki o podobnej długości."""
    pieces, current = [], ""
    for child in segment.root.children:
        text = _render(child, _PREFIXES.get(child.kind, "").format(child.number))
        if current and len(current) + len(text) > _CHUNK_CHARS:
            pieces.append(current)
            current = ""
        current = f"{current}\n{text}".strip()
    if current:
        pieces.append(current)
    title = segment.heading or (segment.preamble[0] if segment.preamble else "")
    return [
        _chunk(segment, f"fragment{number}", f"fragment {number}", [title] if title else [], text, segment.page)
        for number, text in enumerate(pieces, start=1)
    ]


def _render(unit: Unit, own_prefix: str = "", without: str = "") -> str:
    """Tekst jednostki razem z dziećmi i ich oznaczeniami („1) …”, „a) …”, „– …”). `without`: bez dzieci o tym
    statusie, a dzieci z brzmieniem przed albo po zmianie bez znaku zamykającego („…;]”) — jedna wersja przepisu."""
    parts = [f"{own_prefix}{unit.text}".strip()] if unit.text or own_prefix else []
    for child in unit.children:
        if without and child.status == without:
            continue
        text = _render(child, _PREFIXES.get(child.kind, "").format(child.number), without)
        parts.append(_unmarked(text, child.status) if without and child.status else text)
    return "\n".join(part for part in parts if part)


def _versions(unit: Unit, own_prefix: str = "") -> list[tuple[str, str, str]] | None:
    """Brzmienia przed i po zmianie przepisu, w którym zmienia się tylko punkt albo litera („[4) …]” / „<4) …>”,
    dodany „<12) psychologa>”): (status, tekst, przypis z datą wejścia w życie). None, gdy nic się nie zmienia."""
    changed = [child for child in walk(unit) if child.status]
    if not changed:
        return None
    note = next((child.note for child in changed if child.status == "po_zmianie" and child.note), "")
    return [("przed_zmiana", _render(unit, own_prefix, without="po_zmianie"), ""),
            ("po_zmianie", _render(unit, own_prefix, without="przed_zmiana"), note)]


def _chunk(segment: Segment, local_id: str, unit: str, path: list[str], text: str, page: int, note: str = "") -> Chunk:
    prefix = f"{segment.id}/" if segment.id else ""
    label = f"{segment.id} {unit}" if segment.id else unit
    return Chunk(id=f"{prefix}{local_id}", segment=segment.id, unit=label, path=path, text=text, page=page, note=note)
