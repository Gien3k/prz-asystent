"""Odczyt list plików ze stron BIP Politechniki Rzeszowskiej.

Adresy plików na BIP zawierają jednorazowe identyfikatory, które zmieniają się przy każdym
wejściu na stronę. Stała jest nazwa pliku, więc to ona identyfikuje dokument, a świeży adres
odczytujemy ze strony tuż przed pobraniem.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import unquote, urljoin, urlparse

from bs4 import BeautifulSoup, Tag

from .http import PoliteClient

BIP_BASE = "https://bip.prz.edu.pl"
_FILE_EXTENSION = re.compile(r"\.(pdf|docx?|odt|rtf)$", re.IGNORECASE)
_SIZE_SUFFIX = re.compile(r"\s*\(\s*[\d.,]+\s*[KMG]?B\s*,\s*\w+\s*\)\s*$")
_SEPARATORS = " -–—|:"


@dataclass
class BipFile:
    filename: str
    url: str
    # Tytuły i opisy pliku ze wszystkich miejsc strony, w kolejności wystąpienia.
    labels: list[str] = field(default_factory=list)


def page_url(page: dict[str, Any]) -> str:
    """Adres strony ze źródłami: ścieżka na BIP (`path`) albo pełny adres strony uczelni (`url`, np. strony dla
    studentów na prz.edu.pl — ten sam system i ten sam układ plików)."""
    return page.get("url") or BIP_BASE + page["path"]


_CONTENT = ("#module-descriptionversioned-content", "#module-description-content")  # BIP; strony działów


def page_content(html: str) -> str:
    """Treść strony bez menu i stopki (np. stawki Erasmusa podane tylko w HTML): akapity, wiersze tabel i punkty list
    w osobnych liniach; pusty tekst, gdy strona nie ma bloku treści."""
    soup = BeautifulSoup(html, "html.parser")
    content = next((found for selector in _CONTENT if (found := soup.select_one(selector))), None)
    if content is None:
        return ""
    for hidden in content(["script", "style"]):
        hidden.decompose()
    # Wiersz tabeli w jednej linii, komórki rozdzielone „ | ”, od drugiej kolumny z nazwą kolumny z pierwszego wiersza:
    # „od 500 do 1999 km | ryczałt "green travel": 417 € …” — wiersz zrozumiały także we fragmencie bez nagłówka.
    for table in content.find_all("table"):
        header: list[str] = []
        for number, row in enumerate(table.find_all("tr")):
            cells = [" ".join(cell.get_text(" ").split()) for cell in row.find_all(["td", "th"])]
            if number == 0:
                # Nazwa kolumny to ostatni wiersz komórki nagłówka: „Dofinansowanie kosztów utrzymania …” /
                # „Miesięczna stawka stypendium w EURO” → „Miesięczna stawka stypendium w EURO”.
                header = [next((line for line in reversed(_cell_lines(cell)) if line), "")
                          for cell in row.find_all(["td", "th"])]
            elif len(cells) == len(header):
                cells = [cells[0]] + [f"{name}: {cell}" if name and cell else cell
                                      for name, cell in zip(header[1:], cells[1:])]
            row.replace_with(" | ".join(cell for cell in cells if cell) + "\n")
    for block in content.find_all(["p", "li", "h1", "h2", "h3", "h4", "div", "br"]):
        block.insert_after("\n")
    lines = (" ".join(line.split()) for line in content.get_text("").splitlines())
    return "\n".join(line for line in lines if line)


def _cell_lines(cell: Tag) -> list[str]:
    """Wiersze komórki tabeli rozdzielone akapitami albo <br>."""
    for line_break in cell.find_all("br"):
        line_break.replace_with("\n")
    for block in cell.find_all(["p", "div"]):
        block.insert_after("\n")
    return [" ".join(line.split()) for line in cell.get_text("").splitlines()]


def parse_files(html: str, base: str = BIP_BASE) -> list[BipFile]:
    """Zwraca pliki z treści strony i z listy „Pliki do pobrania”, bez powtórzeń nazw plików."""
    soup = BeautifulSoup(html, "html.parser")
    content = soup.select_one("#module-descriptionversioned-content") or soup
    files: dict[str, BipFile] = {}
    for link in content.find_all("a", href=True):
        url = urljoin(base, link["href"])
        filename = unquote(urlparse(url).path.rsplit("/", 1)[-1])
        if not _FILE_EXTENSION.search(filename):
            continue
        entry = files.setdefault(filename, BipFile(filename=filename, url=url))
        for label in (_SIZE_SUFFIX.sub("", _clean(link.get_text(" "))), _description(soup, link)):
            if label and label not in entry.labels:
                entry.labels.append(label)
    return list(files.values())


def page_files(client: PoliteClient, page: dict[str, Any]) -> list[BipFile]:
    """Pliki strony ze źródłami, jej podstron pasujących do `subpages` (np. „…-rok-akad-2026-27”: adres podstrony
    zmienia się co rok) i pliki z listy `archived`, bez powtórzeń nazw plików."""
    url = page_url(page)
    site = "/".join(url.split("/")[:3])
    html = client.get(url).text
    files = parse_files(html, site)
    if pattern := page.get("subpages"):
        links = {urljoin(site, link["href"]) for link in BeautifulSoup(html, "html.parser").find_all("a", href=True)
                 if re.search(pattern, link["href"])}
        for link in sorted(links):
            files += parse_files(client.get(link).text, site)
    files += archived_files(page.get("archived", []), files, site)
    # Pliki, do których strona nie ma zwykłego odnośnika (np. zarządzenie o pracach dyplomowych na stronie wydziału).
    files += [BipFile(filename=unquote(urlparse(url).path.rsplit("/", 1)[-1]), url=url) for url in page.get("files", [])]
    return list({file.filename: file for file in reversed(files)}.values())[::-1]


def archived_files(paths: list[str], files: list[BipFile], site: str = BIP_BASE) -> list[BipFile]:
    """Pliki zdjęte ze strony (np. porozumienia z poprzednich semestrów; nazwy z web.archive.org), które nadal leżą
    na serwerze: adres to przedrostek „…/fcp/<identyfikator>/1/public/” bieżącego pliku z tego samego serwera
    (strona bywa linkiem do pliku na BIP) i ścieżka pliku."""
    prefix = next((file.url.split("/public/", 1)[0] for file in files
                   if file.url.startswith(site) and "/public/" in file.url), None)
    if prefix is None:
        return []
    return [BipFile(filename=path.rsplit("/", 1)[-1], url=f"{prefix}/public/{path}") for path in paths]


def _description(soup: BeautifulSoup, link: Tag) -> str:
    """Opis pliku: element wskazany przez aria-describedby albo reszta akapitu wokół odnośnika."""
    described_by = link.get("aria-describedby")
    if described_by:
        element = soup.find(id=described_by)
        return _clean(element.get_text(" ")) if element else ""
    container = link.find_parent(["p", "li", "td"])
    if container is None:
        return ""
    text = _clean(container.get_text(" "))
    own = _clean(link.get_text(" "))
    if own and own in text:
        text = text.replace(own, " ", 1)
    return _SIZE_SUFFIX.sub("", _clean(text)).strip(_SEPARATORS)


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("\xa0", " ")).strip()
