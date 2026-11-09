"""Dane wydziałów w magazynie studiów: wykaz formularzy i zagadnienia na egzamin dyplomowy (corpus/wydzialy.yaml).

- formularze (decyzja 3): tytuł, wydział, kategoria sprawy, plik i link do pobrania — bez treści pustych formularzy;
  formularz ogólnouczelniany to wzór, który leży (pod tą samą nazwą pliku) na stronach co najmniej czterech wydziałów;
- zagadnienia: listy zagadnień i pytań na egzamin dyplomowy z plików i stron wydziałów oraz z modułu zagadnień
  dyplomowych KRK (plany.pl, D=T; zagadnienia przypisane do przedmiotów), z kierunkiem i stopniem studiów.

Pobieranie jednorazowe (`studia wydzialy`), wznawialne: strony w data/raw/wydzialy/strony, pliki w
data/raw/wydzialy/pliki, strony KRK w data/raw/krk/zagadnienia. Budowa magazynu (`studia buduj`) czyta te pliki bez
sieci.
"""

from __future__ import annotations

import html
import re
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import yaml

from ..corpus import bip, pdftext
from .krk import BASE as KRK_PLANS, SPIS_DIR, text as plain

CONFIG = Path("corpus/wydzialy.yaml")
RAW = Path("data/raw/wydzialy")
PAGES = RAW / "strony"
FILES = RAW / "pliki"
KRK_TOPICS = SPIS_DIR / "zagadnienia"
GENERAL = "PRz"  # formularze ze stron uczelni (poza wydziałami)
SHARED_MIN = 4  # wzór na stronach tylu wydziałów to formularz ogólnouczelniany


def load_config(path: Path = CONFIG) -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else {}


def page_path(url: str, root: Path = PAGES) -> Path:
    parts = urlparse(url)
    name = re.sub(r"[^\w.-]+", "_", parts.path.strip("/")) or "index"
    return root / parts.netloc / f"{name}.html"


def file_path(url: str, filename: str, root: Path = FILES) -> Path:
    return root / urlparse(url).netloc / filename


def _site(url: str) -> str:
    parts = urlparse(url)
    return f"{parts.scheme}://{parts.netloc}"


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


# --- pobieranie -------------------------------------------------------------------------------------------------------


def download(config: dict[str, Any], client: Any, krk_client: Any | None = None,
             log: Callable[[str], None] = print) -> dict[str, int]:
    """Strony z formularzami, strony i pliki z zagadnieniami oraz moduł zagadnień KRK; pliki już pobrane pomija."""
    counts = Counter()
    pages = {page["url"] for pages in (config.get("formularze", {}).get("strony") or {}).values() for page in pages}
    topics = list((config.get("zagadnienia") or {}).get("pliki") or [])
    if config.get("szkola_doktorska"):
        topics.append(config["szkola_doktorska"])  # program Szkoły Doktorskiej: ta sama obsługa strony i pliku
    pages |= {item["strona"] for item in topics}
    for url in sorted(pages):
        path = page_path(url)
        if path.exists():
            counts["strony_byly"] += 1
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(client.get(url).text, encoding="utf-8")
        counts["strony"] += 1
        log(f"strona {url}")
    for item in topics:
        if not item.get("plik"):
            continue
        found = _matching_file(item)
        if found is None:
            log(f"brak pliku {item['plik']} na stronie {item['strona']}")
            counts["brak_pliku"] += 1
            continue
        target = file_path(item["strona"], found.filename)
        if target.exists():
            counts["pliki_byly"] += 1
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(client.get(found.url).content)
        counts["pliki"] += 1
        log(f"plik {found.filename}")
    if krk_client is not None:
        counts.update(download_krk_topics((config.get("zagadnienia") or {}).get("krk") or [], krk_client, log))
    return dict(counts)


def source_file(item: dict[str, Any], pages_root: Path = PAGES, files_root: Path = FILES) -> Path | None:
    """Pobrany plik źródła (`strona` + wzorzec nazwy `plik`) albo None."""
    found = _matching_file(item, pages_root)
    if found is None:
        return None
    path = file_path(item["strona"], found.filename, files_root)
    return path if path.exists() else None


def _matching_file(item: dict[str, Any], pages_root: Path = PAGES) -> bip.BipFile | None:
    path = page_path(item["strona"], pages_root)
    if not path.exists():
        return None
    pattern = re.compile(item["plik"], re.IGNORECASE)
    return next((found for found in bip.parse_files(_read(path), _site(item["strona"]))
                 if pattern.search(found.filename)), None)


def krk_topics_url(faculty: str, programme: str | None = None) -> str:
    if programme is None:
        return f"{KRK_PLANS}?lng=PL&W={faculty}&TK=html&P=&C=&erasmus=&D=T"
    return f"{KRK_PLANS}?lng=PL&W={faculty}&TK=html&K={programme}&P=&C=&erasmus=&KW=&D=T&DS=T"


_KRK_PROGRAMME = re.compile(r'href="plany\.pl\?([^"]*D=T[^"]*)"[^>]*>(.*?)</a>', re.DOTALL)


def download_krk_topics(faculties: list[str], client: Any, log: Callable[[str], None] = print) -> Counter:
    """Moduł zagadnień dyplomowych KRK: strona wydziału (lista kierunków) i strona każdego kierunku."""
    counts: Counter = Counter()
    for faculty in faculties:
        index = KRK_TOPICS / f"{faculty}.html"
        if not index.exists():
            index.parent.mkdir(parents=True, exist_ok=True)
            index.write_text(client.get(krk_topics_url(faculty)), encoding="utf-8")
            counts["krk_strony"] += 1
        for code, name in krk_programmes(_read(index)):
            path = KRK_TOPICS / f"{faculty}{code}.html"
            if path.exists():
                counts["krk_byly"] += 1
                continue
            path.write_text(client.get(krk_topics_url(faculty, code)), encoding="utf-8")
            counts["krk_strony"] += 1
            log(f"zagadnienia KRK {faculty}{code} {name}")
    return counts


def krk_programmes(page: str) -> list[tuple[str, str]]:
    """Kierunki na stronie wydziału w module zagadnień KRK: (kod K, nazwa)."""
    found = []
    for query, label in _KRK_PROGRAMME.findall(page):
        code = re.search(r"(?:^|&)K=([^&]+)", html.unescape(query))
        if code:
            found.append((code.group(1), plain(label)))
    return found


# --- formularze -------------------------------------------------------------------------------------------------------


@dataclass
class Form:
    wydzial: str
    tytul: str
    sprawa: str
    kategoria: str
    plik: str
    url: str
    strona: str
    kierunek: str | None = None
    stopien: str | None = None
    uczelniany: bool = False

    @property
    def format(self) -> str:
        return Path(self.plik).suffix.lstrip(".").lower()


def _fold(value: str) -> str:
    """Małe litery bez polskich znaków (porównywanie nazw plików i tytułów)."""
    value = unicodedata.normalize("NFKD", value.replace("ł", "l").replace("Ł", "L"))
    return "".join(char for char in value if not unicodedata.combining(char)).lower()


def stem_key(filename: str) -> str:
    """Nazwa pliku bez rozszerzenia, numeru porządkowego, dat i przyrostków wersji („01_wniosek_o_…_260109_3.docx”
    → „wniosek_o_…”) — ten sam wzór na stronach różnych wydziałów."""
    stem = Path(filename).stem.lower()
    stem = re.sub(r"^(?:\d{1,2}_)+", "", stem)
    stem = re.sub(r"(?:[_-](?:\d{1,6}|[a-z]))+$", "", stem)
    return stem.strip("_-")


_JUNK_LABEL = re.compile(r"^(?:wz[oó]r|pl|pdf|docx?|\W*|zał\.?\s*\d*|link.*|pobierz.*|wariant \d.*)$", re.IGNORECASE)


def form_title(found: bip.BipFile) -> str:
    """Tytuł formularza: pierwszy sensowny opis z linku albo nazwa pliku zamieniona na tekst."""
    for label in found.labels:
        label = re.sub(r"\s+", " ", label).strip(" ,;:/–-")
        if label.count("(") != label.count(")"):
            label = label.strip("()").strip(" ,;:/–-")
        label = re.sub(r"\s*\((?:do pobrania|sposób|\s*$).*$", "", label, flags=re.IGNORECASE)  # „(do pobrania: …”
        label = re.sub(r"^(?:[A-Z]{2,3}|Wz|Wl)_\s*", "", label)  # przedrostki kierunków WZ: „BW_raport”, „IPB_Raport”
        label = label.replace("_", " ").strip(" ,;:/–-")
        if len(label) >= 8 and not _JUNK_LABEL.match(label) and not label.lower().endswith((".pdf", ".docx", ".doc")):
            return label[0].upper() + label[1:]
    text = stem_key(found.filename).replace("_", " ").replace("-", " ")
    return re.sub(r"\s+", " ", text).strip().capitalize()


def classify(title: str, filename: str, matters: dict[str, dict[str, str]]) -> str:
    folded = _fold(f"{title} {filename}")
    for key, matter in matters.items():
        if re.search(matter["tytul"], folded, re.IGNORECASE) or re.search(matter["tytul"], title, re.IGNORECASE):
            return key
    return "inne"


def forms(config: dict[str, Any], pages_root: Path = PAGES) -> list[Form]:
    """Formularze ze stron pobranych przez `download` (bez sieci). Na stronie wydziału ten sam formularz w kilku
    formatach to jedna pozycja (pierwszy format na stronie, zwykle edytowalny .docx)."""
    section = config.get("formularze") or {}
    wanted = re.compile(section.get("wzor") or ".")
    unwanted = re.compile(section.get("nie") or "(?!)")
    not_described = re.compile(section.get("nie_opis") or "(?!)")
    matters = section.get("sprawy") or {}
    found: list[Form] = []
    for faculty, pages in (section.get("strony") or {}).items():
        seen: set[str] = set()
        for page in pages:
            path = page_path(page["url"], pages_root)
            if not path.exists():
                continue
            for item in bip.parse_files(_read(path), _site(page["url"])):
                described = " ".join(item.labels[:2]) + " " + item.filename
                label = item.labels[0] if item.labels else ""
                # Nazwa pliku „zalacznik_nr_1_do_zarzadzenia_nr_39” z opisem „Skierowanie” to formularz: nazwa pliku
                # wyklucza tylko wtedy, gdy opis nie wskazuje formularza.
                if not wanted.search(described) or unwanted.search(label) \
                        or (unwanted.search(item.filename) and not wanted.search(label)) \
                        or not_described.search(" ".join(item.labels)):
                    continue
                title = form_title(item)
                # Ten sam formularz na kilku stronach wydziału to jedna pozycja — ale strony kierunków (praktyki WZ)
                # mają własne kopie skierowania czy umowy, więc klucz obejmuje kierunek strony.
                scope = f"{page.get('kierunek') or ''}/{page.get('stopien') or ''}"
                keys = {f"{scope}:{_fold(title)}", f"{scope}:{stem_key(item.filename)}"}
                if keys & seen:
                    continue
                seen |= keys
                kind = page.get("kategoria", "dziekanat")
                matter = classify(title, item.filename, matters)
                if kind == "praktyki" and matter in ("inne", "zaswiadczenie", "zwolnienie_z_oplat"):
                    matter = "praktyki"
                elif kind == "stypendia":
                    matter = "stypendia"
                found.append(Form(faculty, title, matter, kind, item.filename, item.url, page["url"],
                                  page.get("kierunek"), page.get("stopien")))
    faculties_of: dict[str, set[str]] = defaultdict(set)
    for form in found:
        faculties_of[stem_key(form.plik)].add(form.wydzial)
    for form in found:
        form.uczelniany = form.wydzial == GENERAL or len(faculties_of[stem_key(form.plik)]) >= SHARED_MIN
    return found


# --- zagadnienia ------------------------------------------------------------------------------------------------------


@dataclass
class Topic:
    wydzial: str
    kierunek: str
    stopien: str | None
    blok: str | None
    sekcja: str | None
    numer: int
    tresc: str
    tytul: str
    url: str | None
    strona: str
    zrodlo: str  # „strona wydziału” | „KRK”
    mk: str | None = None  # karta przedmiotu (zagadnienia KRK są przypisane do przedmiotów)


_NUMBERED = re.compile(r"^\s*(?:\d{1,3}|[IVX]{1,5})\s*[.)]\s*(?=\S)|^\s*\d{1,3}\s+(?=[A-ZŁŚŻŹĆŃÓĘĄ])|^\s*[•\-–]\s+")
_HEADER = re.compile(r"(?i)^(?:przedmiot|blok|modu[lł]|specjalno[sś][cć]|grupa|cz[eę][sś][cć]|zakres|dzia[lł]|"
                     r"zagadnienia\s+(?:z|dla|kierunkowe|og[oó]lne|specjalno)|pytania\s+(?:z|dla|kierunkowe|og[oó]lne))")
_NOISE = re.compile(r"(?i)^(?:strona\s+\d+|\d+\s*/\s*\d+|\d+|\d{4}-\d{2}-\d{2}|\(\s*\d+\s+pyta\w*\s*\))$")


def topic_items(text: str) -> list[tuple[str | None, str]]:
    """Zagadnienia z tekstu listy: (sekcja, treść). Numerowane punkty łączą się z wierszami kontynuacji; wiersze
    nagłówków („Przedmiot: …”, „Blok …”, krótkie wiersze bez kropki przed punktami) to sekcje. Lista bez numeracji —
    każdy niepusty wiersz to zagadnienie."""
    lines = [re.sub(r"\s+", " ", line).strip() for line in text.replace("\f", "\n").splitlines()]
    lines = [line for line in lines if line and not _NOISE.match(line)]
    numbered = sum(bool(_NUMBERED.match(line)) for line in lines)
    items: list[tuple[str | None, str]] = []
    section: str | None = None
    if numbered >= 3:
        current: list[str] | None = None
        for line in lines:
            if _NUMBERED.match(line):
                if current:
                    items.append((section, " ".join(current)))
                current = [_NUMBERED.sub("", line, count=1).strip()]
            elif _HEADER.match(line) or (current is None and len(line) < 120):
                if current:
                    items.append((section, " ".join(current)))
                    current = None
                section = line.rstrip(":")
            elif current is not None:
                current.append(line)
        if current:
            items.append((section, " ".join(current)))
    else:
        for line in lines:
            if _HEADER.match(line) or line.endswith(":"):
                section = line.rstrip(":")
            elif len(line) >= 6:
                items.append((section, line))
    return [(section, re.sub(r"\s+", " ", item).strip()) for section, item in items if len(item.strip()) >= 4]


_LEVEL_WORDS = (("drugiego stopnia", re.compile(r"(?i)\bII\s*(?:-?go\s*)?st(?:\.|opie[nń])|magister|drugiego")),
                ("pierwszego stopnia", re.compile(r"(?i)\bI\s*(?:-?go\s*)?st(?:\.|opie[nń])|in[zż]ynier|licencja|"
                                                  r"pierwszego")))


def _level(text: str) -> str | None:
    for level, pattern in _LEVEL_WORDS:
        if pattern.search(text):
            return level
    return None


def page_topics(item: dict[str, Any], page: str) -> list[Topic]:
    """Zagadnienia z treści strony wydziału (WBMiL): nagłówki „Zagadnienia dyplomowe dla kierunku … I stopień
    Specjalność: …” wyznaczają stopień i blok kolejnych wierszy."""
    text = bip.page_content(page)
    lines = text.splitlines()[1:]  # pierwszy wiersz: tytuł strony
    topics: list[Topic] = []
    level = item.get("stopien")
    block = item.get("blok")
    title = text.splitlines()[0] if text else item["strona"]
    number = 0
    for line in lines:
        if _NOISE.match(line.strip()):
            continue
        if re.search(r"(?i)zagadnienia\s+(?:dyplomowe|do\s+weryfikacji|na\s+egzamin)|^\s*specjalno|^\s*kierunek\b"
                     r"|^\s*studia\s+(?:stacjonarne|niestacjonarne)|^\s*przedmioty\s+wsp[oó]lne", line) \
                or re.match(r"(?i)^(?:studia\s+)?(?:I|II|pierwszego|drugiego)\s*(?:-?go)?\s*stop", line):
            level = _level(line) or level
            special = re.search(r"(?i)specjalno[sś][cć]\s*:?\s*(.+)$", line)
            if special:
                block = special.group(1).strip()
            continue
        if re.match(r"(?i)^red\.\s", line) or len(line) < 6:
            continue
        number += 1
        topics.append(Topic(item["wydzial"], item["kierunek"], level, block, None, number,
                            _NUMBERED.sub("", line, count=1).strip(), title, None, item["strona"], "strona wydziału"))
    return topics


def file_topics(item: dict[str, Any], path: Path, found: bip.BipFile | None) -> list[Topic]:
    pages = pdftext.extract_pages(path)
    title = (found.labels[0] if found and found.labels else path.stem.replace("_", " "))
    return [Topic(item["wydzial"], item["kierunek"], item.get("stopien"), item.get("blok"), section, number, text,
                  title, found.url if found else None, item["strona"], "strona wydziału")
            for number, (section, text) in enumerate(topic_items("\n".join(pages)), start=1)]


_KRK_HEAD = re.compile(r"<h[1-3][^>]*>(.*?)</h[1-3]>", re.DOTALL)
_KRK_COURSE = re.compile(r"Zagadnienia powiązane z przedmiotem\s*<a[^>]*karta\.pl\?mk=(\d+)[^>]*>(.*?)</a>", re.DOTALL)
_KRK_ITEM = re.compile(r"<li[^>]*>(.*?)</li>", re.DOTALL)


def krk_topics(faculty: str, code: str, page: str, short: str) -> list[Topic]:
    """Strona kierunku w module zagadnień dyplomowych KRK: nagłówek listy (stopień: egzamin inżynierski /
    licencjacki → I stopień, magisterski → II), przedmiot (karta) i jego zagadnienia."""
    body = page[page.find("<body"):]
    events = [(match.start(), "head", match) for match in _KRK_HEAD.finditer(body)]
    events += [(match.start(), "course", match) for match in _KRK_COURSE.finditer(body)]
    events += [(match.start(), "item", match) for match in _KRK_ITEM.finditer(body)]
    topics: list[Topic] = []
    title, level, course, mk = "", None, None, None
    number = 0
    url = krk_topics_url(faculty, code)
    for _, kind, match in sorted(events, key=lambda event: event[0]):
        if kind == "head":
            title = plain(match.group(1))
            level = _level(title)
        elif kind == "course":
            mk, course = match.group(1), plain(match.group(2))
        else:
            text = plain(match.group(1))
            if text:
                number += 1
                topics.append(Topic(short, faculty + code, level, None, course, number, text, title, url, url, "KRK",
                                    mk))
    return topics


def topics(config: dict[str, Any], faculty_short: dict[str, str], pages_root: Path = PAGES,
           files_root: Path = FILES, krk_root: Path = KRK_TOPICS) -> list[Topic]:
    """Wszystkie zagadnienia z pobranych plików i stron (bez sieci)."""
    section = config.get("zagadnienia") or {}
    found: list[Topic] = []
    for item in section.get("pliki") or []:
        page = page_path(item["strona"], pages_root)
        if not page.exists():
            continue
        if not item.get("plik"):
            found += page_topics(item, _read(page))
            continue
        pattern = re.compile(item["plik"], re.IGNORECASE)
        link = next((entry for entry in bip.parse_files(_read(page), _site(item["strona"]))
                     if pattern.search(entry.filename)), None)
        if link is None:
            continue
        path = file_path(item["strona"], link.filename, files_root)
        if path.exists():
            found += file_topics(item, path, link)
    for faculty in section.get("krk") or []:
        index = krk_root / f"{faculty}.html"
        if not index.exists():
            continue
        for code, _ in krk_programmes(_read(index)):
            path = krk_root / f"{faculty}{code}.html"
            if path.exists():
                found += krk_topics(faculty, code, _read(path), faculty_short.get(faculty, faculty))
    return found
