"""Wyciąganie tekstu z plików PDF (pypdfium2, licencja Apache/BSD), dokumentów Worda (.doc przez antiword, .docx
z XML) i sprawdzonych przepisań skanów (OCR w corpus/ocr)."""

from __future__ import annotations

import re
import shutil
import subprocess
import zipfile
from pathlib import Path
from xml.etree import ElementTree

import pypdfium2 as pdfium

# Poniżej tej średniej liczby znaków na stronę uznajemy, że PDF to skan bez warstwy tekstowej.
MIN_CHARS_PER_PAGE = 200
# Przepisania skanów bez warstwy tekstowej (OCR sprawdzony z obrazem strony): <nazwa pliku PDF bez rozszerzenia>.txt,
# strony rozdziela znak \f. Zastępują tekst PDF, więc serwer nie potrzebuje OCR.
OCR_DIR = Path("corpus/ocr")
TEXT_SUFFIXES = {".pdf", ".txt", ".doc", ".docx"}
_WORD = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def extract_pages(path: Path) -> list[str]:
    suffix = path.suffix.lower()
    if suffix == ".txt":
        return [path.read_text(encoding="utf-8")]  # treść strony WWW zapisana przez corpus.sync: jedna „strona”
    if suffix == ".doc":
        return [_doc_text(path)]
    if suffix == ".docx":
        return [_docx_text(path)]
    ocr = OCR_DIR / f"{path.stem}.txt"
    if ocr.exists():
        return ocr.read_text(encoding="utf-8").split("\f")
    pdf = pdfium.PdfDocument(path)
    try:
        pages = []
        for page in pdf:
            textpage = page.get_textpage()
            pages.append(textpage.get_text_range())
            textpage.close()
            page.close()
        return pages
    finally:
        pdf.close()


def has_text_layer(pages: list[str]) -> bool:
    return bool(pages) and sum(len(page.strip()) for page in pages) / len(pages) >= MIN_CHARS_PER_PAGE


def _doc_text(path: Path) -> str:
    """Tekst dokumentu Word 97–2003 przez antiword (w Git for Windows: mingw64/bin) w UTF-8."""
    program = shutil.which("antiword") or next(
        (str(candidate) for candidate in (Path("C:/Program Files/Git/mingw64/bin/antiword.exe"),) if candidate.exists()),
        None)
    if program is None:
        raise RuntimeError(f"Do odczytu {path.name} potrzebny jest program antiword")
    result = subprocess.run([program, "-m", "UTF-8.txt", "-w", "0", str(path)], capture_output=True, check=True)
    return result.stdout.decode("utf-8", errors="replace")


def _docx_text(path: Path) -> str:
    """Tekst dokumentu .docx: akapity w kolejności, wiersz tabeli jako jedna linia (komórki rozdzielone spacją)."""
    with zipfile.ZipFile(path) as archive:
        root = ElementTree.fromstring(archive.read("word/document.xml"))
    lines: list[str] = []

    def paragraph_text(element: ElementTree.Element) -> str:
        parts = []
        for node in element.iter():
            if node.tag == f"{_WORD}t" and node.text:
                parts.append(node.text)
            elif node.tag == f"{_WORD}tab":
                parts.append(" ")
            elif node.tag in (f"{_WORD}br", f"{_WORD}cr"):
                parts.append("\n")
        return "".join(parts)

    body = root.find(f"{_WORD}body")
    for block in body if body is not None else []:
        if block.tag == f"{_WORD}p":
            lines.append(paragraph_text(block))
        elif block.tag == f"{_WORD}tbl":
            for row in block.iter(f"{_WORD}tr"):
                cells = [" ".join(paragraph_text(p) for p in cell.iter(f"{_WORD}p")).strip()
                         for cell in row.iter(f"{_WORD}tc")]
                lines.append(" ".join(cell for cell in cells if cell))
    return "\n".join(re.sub(r"[ \t]+", " ", line).strip() for line in lines)
