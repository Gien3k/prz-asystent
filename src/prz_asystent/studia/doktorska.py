"""Program kształcenia Szkoły Doktorskiej z uchwały Senatu w BIP (moduł planów KRK nie ma Szkoły Doktorskiej).

Załącznik do uchwały (np. nr 14/2023, cykle od 2023/2024) ma: dyscypliny, czas kształcenia (8 semestrów), efekty
uczenia się (K_W…, K_U…, K_K… z odniesieniem do PRK poziomu 8), wykaz zajęć (semestr, jednostka, nazwa, godziny
W/C/L/P, suma, egzamin) z sumami za semestr (ostatnia kolumna — punkty ECTS) i treści programowe przedmiotów.
W magazynie studiów to program „Szkoła Doktorska” (kod SD) z jednym blokiem i kartami przedmiotów spoza KRK.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

CODE = "SD"
NAME = "Szkoła Doktorska"
LEVEL = "szkoła doktorska"

_ROW_START = re.compile(r"^([1-8])\s+([A-Z]{2})\b\s*(.*)$")
_NUMBERS = re.compile(r"(?:^|\s)(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+([TN])\s*$")
_SUM = re.compile(r"^Sumy za semestr:\s*(\d)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+(?:[.,]\d+)?)")
_TOTAL = re.compile(r"SUMY ZA WSZYSTKIE SEMESTRY:\s*(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+(?:[.,]\d+)?)")
_OUTCOME = re.compile(r"^(K_[WUK]\d{2})\b\s*(.*)$")
_PRK = re.compile(r"\b(P8S_[A-Z]{2})\s*$")
_COURSE_HEAD = re.compile(r"^(.+?)\s+((?:K_[WUK]\d{2},?\s*)+)$")


@dataclass
class DoctoralCourse:
    semester: int
    unit: str
    name: str
    lecture: int
    exercises: int
    laboratory: int
    project: int
    hours: int
    exam: bool


@dataclass
class DoctoralProgramme:
    disciplines: list[str] = field(default_factory=list)
    semesters: int | None = None
    courses: list[DoctoralCourse] = field(default_factory=list)
    semester_ects: dict[int, float] = field(default_factory=dict)
    total_hours: int | None = None
    total_ects: float | None = None
    outcomes: list[tuple[str, str, str]] = field(default_factory=list)  # (symbol, treść, PRK)
    contents: dict[str, tuple[str, str]] = field(default_factory=dict)  # nazwa → (efekty, treści)


def _clean(name: str) -> str:
    name = re.sub(r"\s+", " ", name).replace("￾", "-").strip()
    return re.sub(r"\s*\d\)(?:,\s*\d\))*\s*$", "", name).strip()  # przypisy „1),2)”


def parse(pages: list[str]) -> DoctoralProgramme:
    text = "\n".join(pages).replace("￾", "-")
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    result = DoctoralProgramme()
    # Dyscypliny: wiersze między „w dyscyplinach:” a „2. Kształcenie”.
    if "dyscyplinach:" in text:
        part = text.split("dyscyplinach:", 1)[1].split("2. Kształcenie", 1)[0]
        result.disciplines = [line.strip() for line in part.splitlines() if line.strip()]
    semesters = re.search(r"trwa\s+(\d+)\s+semestr", text)
    result.semesters = int(semesters.group(1)) if semesters else None
    # Efekty: symbol, treść (także w kolejnych wierszach), PRK na końcu.
    current: list[str] | None = None
    in_outcomes = False
    for line in lines:
        if line.startswith("4. Efekty"):
            in_outcomes = True
            continue
        if line.startswith("5. Realizacja") or line.startswith("Efekty uczenia się doktorant"):
            if current:
                result.outcomes.append(_outcome(current))
            in_outcomes, current = False, None
            continue
        if not in_outcomes:
            continue
        match = _OUTCOME.match(line)
        if match:
            if current:
                result.outcomes.append(_outcome(current))
            current = [match.group(1), match.group(2)]
        elif current is not None:
            current.append(line)
    # Wykaz zajęć: wiersz zaczyna się semestrem i jednostką; nazwa bywa w kilku wierszach, liczby na końcu.
    section = text.split("5.1 Wykaz zajęć", 1)[1].split("5.2 Treści programowe", 1)[0] if "5.1 Wykaz zajęć" in text \
        else ""
    pending: list[str] | None = None
    for line in [line.strip() for line in section.splitlines() if line.strip()]:
        summed = _SUM.match(line)
        if summed:
            result.semester_ects[int(summed.group(1))] = float(summed.group(8).replace(",", "."))
            pending = None
            continue
        total = _TOTAL.search(line)
        if total:
            result.total_hours = int(total.group(5))
            result.total_ects = float(total.group(7).replace(",", "."))
            continue
        start = _ROW_START.match(line)
        if start:
            pending = [start.group(1), start.group(2), start.group(3)]
        elif pending is not None:
            pending.append(line)
        else:
            continue
        joined = " ".join(pending[2:])
        numbers = _NUMBERS.search(joined)
        if numbers:
            name = _clean(joined[: numbers.start()])
            values = [int(value) for value in numbers.groups()[:5]]
            result.courses.append(DoctoralCourse(int(pending[0]), pending[1], name, *values,
                                                 numbers.group(6) == "T"))
            pending = None
    # Treści programowe: nagłówek „Nazwa K_W01, …” (nazwa bywa w dwóch wierszach), potem punkty „•”.
    if "5.2 Treści programowe" in text:
        names = {course.name for course in result.courses}
        body = [line.strip() for line in text.split("5.2 Treści programowe", 1)[1].splitlines() if line.strip()]
        name, effects, content = None, "", []
        index = 0
        while index < len(body):
            line = body[index]
            heading = None
            if not line.startswith("•"):
                # Nagłówek przedmiotu: nazwa i symbole efektów w jednym albo w kilku wierszach.
                for size in (1, 2, 3, 4):
                    joined = " ".join(body[index:index + size])
                    head = _COURSE_HEAD.match(joined)
                    if head and _known(head.group(1), names) and "•" not in joined:
                        heading = (_known(head.group(1), names), head.group(2).strip(" ,"), size)
                        break
            if heading:
                if name:
                    result.contents.setdefault(name, (effects, " ".join(content)))
                name, effects, content = heading[0], heading[1], []
                index += heading[2]
                continue
            if name and not content and re.match(r"^K_[WUK]\d{2}", line):
                effects += " " + line  # dalsze symbole efektów w kolejnym wierszu
            elif name:
                content.append(line)
            index += 1
        if name:
            result.contents.setdefault(name, (effects, " ".join(content)))
    return result


def _known(heading: str, names: set[str]) -> str | None:
    """Nazwa przedmiotu z wykazu zajęć, której nagłówek treści jest początkiem (albo całością) — nagłówek nie może
    zaczynać się od końca treści poprzedniego przedmiotu."""
    heading = _clean(heading).replace("naukowo- badawczej", "naukowo-badawczej")
    for name in names:
        if heading == name or (len(heading) >= 15 and name.startswith(heading)) or heading.startswith(name):
            return name
    return None


def _outcome(parts: list[str]) -> tuple[str, str, str]:
    symbol, rest = parts[0], " ".join(parts[1:])
    prk = _PRK.search(rest)
    text = rest[: prk.start()].strip() if prk else rest.strip()
    return symbol, re.sub(r"\s+", " ", text), prk.group(1) if prk else ""


def course_id(name: str, names: list[str]) -> str:
    """Stały identyfikator przedmiotu Szkoły Doktorskiej w magazynie (zamiast kodu karty KRK): SD01, SD02, …"""
    ordered = sorted(set(names))
    return f"{CODE}{ordered.index(name) + 1:02d}"


def find_file(root: Path, pattern: str) -> Path | None:
    regex = re.compile(pattern, re.IGNORECASE)
    return next((path for path in sorted(root.glob("**/*")) if path.is_file() and regex.search(path.name)), None)
