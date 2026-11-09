"""Karta przedmiotu z publicznego KRK (karta.pl?mk=…&format=v1_html|html&C=rok): pola podstawowe i sekcje.

Oba warianty strony mają ten sam układ: pola „Nazwa:” → wartość (span.infoval) i sekcje h4#item-1 … item-9.
Sekcje: cel kształcenia, literatura, wymagania wstępne, efekty uczenia się, treści programowe, nakład pracy, sposób
ustalania ocen, przykładowe zadania, powiązanie z badaniami. Tabele zamieniamy na wiersze „komórka | komórka”.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass, field

# Sekcje: klucz → początek nagłówka h4 na karcie.
SECTIONS = {
    "cel": "Cel kształcenia",
    "wymagania": "Wymagania wstępne",
    "efekty": "Efekty uczenia się",
    "tresci": "Treści programowe",
    "naklad": "Nakład pracy studenta",
    "ocenianie": "Sposób ustalania ocen",
    "zadania": "Przykładowe zadania",
    "badania": "Treści zajęć powiazane",
}
SECTION_NAMES = {"informacje": "Podstawowe informacje", "prowadzacy": "Koordynator i prowadzący",
                 "cel": "Cel kształcenia", "literatura": "Literatura", "wymagania": "Wymagania wstępne",
                 "efekty": "Efekty uczenia się", "tresci": "Treści programowe", "naklad": "Nakład pracy studenta",
                 "ocenianie": "Sposób ustalania ocen", "zadania": "Przykładowe zadania",
                 "badania": "Powiązanie z badaniami naukowymi"}


@dataclass
class Card:
    title: str
    info: dict[str, str] = field(default_factory=dict)
    teachers: list[str] = field(default_factory=list)  # „semestr 2: dr inż. …”
    sections: dict[str, str] = field(default_factory=dict)

    def field(self, label: str) -> str | None:
        return self.info.get(label)

    @property
    def coordinator(self) -> str | None:
        """Koordynator albo koordynatorzy („Imię i nazwisko koordynatora 1:”, „… 2:” na kartach z kilkoma osobami)."""
        names = [value for label, value in self.info.items() if label.startswith("Imię i nazwisko koordynatora")]
        return ", ".join(names) or None

    @property
    def consultations(self) -> str | None:
        return self.field("Terminy konsultacji koordynatora")

    @property
    def unit(self) -> str | None:
        return self.field("Nazwa jednostki prowadzącej zajęcia")

    @property
    def cycle(self) -> str | None:
        return self.field("Cykl kształcenia")

    @property
    def degree_title(self) -> str | None:
        return self.field("Tytuł otrzymywany po ukończeniu studiów")

    def all_sections(self) -> dict[str, str]:
        """Sekcje do zapisu i wyszukiwania, z „informacje” (pola podstawowe) i „prowadzacy”."""
        people = [f"Koordynator: {self.coordinator}" if self.coordinator else "",
                  f"Konsultacje koordynatora: {self.consultations}" if self.consultations else "",
                  *[f"Prowadzący — {teacher}" for teacher in self.teachers]]
        info = "\n".join(f"{label}: {value}" for label, value in self.info.items()
                         if not label.startswith(("Imię i nazwisko koordynatora", "Terminy konsultacji koordynatora")))
        found = {"informacje": info, "prowadzacy": "\n".join(line for line in people if line)}
        found.update(self.sections)
        return {key: value for key, value in found.items() if value}


def to_text(fragment: str) -> str:
    """HTML sekcji jako tekst: wiersze tabel „a | b”, akapity i listy w osobnych wierszach."""
    fragment = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", fragment)
    fragment = re.sub(r"\s+", " ", fragment)  # podział na wiersze wyznaczają znaczniki, nie źródło HTML
    fragment = re.sub(r"(?i)</t[dh]>", " | ", fragment)
    fragment = re.sub(r"(?i)<br\s*/?>|</(?:tr|p|div|li|h\d|caption)>", "\n", fragment)
    fragment = html.unescape(re.sub(r"<[^>]+>", " ", fragment))
    lines = []
    for line in fragment.splitlines():
        line = re.sub(r"\s+", " ", line).strip().strip("|").strip()
        line = re.sub(r"(?:\s*\|\s*)+$", "", line)
        if line and line not in ("-", "(-)", "( - )"):
            lines.append(re.sub(r"\s*\|\s*", " | ", line))
    return "\n".join(lines)


def parse_card(page: str) -> Card:
    body = page[page.find("<body"):] if "<body" in page else page
    title = re.search(r"<h3[^>]*>(.*?)</h3>", body, re.DOTALL)
    card = Card(to_text(title.group(1)) if title else "")
    first = body.find('id="item-2"')
    basics = body[:first] if first > 0 else body
    after_consultations = False
    for label, value in re.findall(r'<span class="infoval">(.*?)</span>\s*</div>\s*<div[^>]*>(.*?)</div>\s*'
                                   r'<div style="clear', basics, re.DOTALL):
        label = to_text(label).rstrip(":").strip()
        value = to_text(value).replace("\n", "; ")
        if not label:
            continue
        coordinator = label.startswith("Imię i nazwisko koordynatora")
        if re.match(r"semestr\s+\d", label, re.IGNORECASE) or (after_consultations and not coordinator
                                                                and label not in card.info):
            card.teachers.append(f"{label}: {value}")
            continue
        card.info[label] = value
        after_consultations = after_consultations or label.startswith("Terminy konsultacji")
    # Sekcje h4#item-N: od nagłówka do następnego h4 (albo do okna dialogowego efektów).
    heads = list(re.finditer(r'<h4 id="item-(\d+)"[^>]*>(.*?)</h4>', body, re.DOTALL))
    for index, head in enumerate(heads):
        if index + 1 < len(heads):
            end = heads[index + 1].start()
        else:
            dialog = re.compile(r'<[^>]*id="efect-dialog').search(body, head.end())
            end = dialog.start() if dialog else len(body)
        content = body[head.end(): end]
        heading = to_text(head.group(2))
        key = next((name for name, start in SECTIONS.items() if heading.startswith(start)), None)
        if key is None:
            continue
        if key == "cel":
            split = re.split(r"<h5>\s*Wykaz literatury", content, maxsplit=1)
            card.sections["cel"] = to_text(split[0])
            if len(split) > 1:
                card.sections["literatura"] = to_text("<h5>Wykaz literatury" + split[1])
            continue
        if key == "badania":
            flag = heading.rsplit(" ", 1)[-1].lower()
            text = to_text(content)
            card.sections["badania"] = (f"Treści zajęć powiązane z badaniami naukowymi: {flag}"
                                        + (f"\n{text}" if text else ""))
            continue
        card.sections[key] = to_text(content)
    return card
