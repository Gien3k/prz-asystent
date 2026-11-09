"""Profil studiów osoby zalogowanej (USOS API, zakres `studies`): rola i aktywne programy studiów.

Profil jest minimalny i żyje tylko w podpisanym ciasteczku przeglądarki (api/auth.py: ProfileCookies) — bez zapisu
w historii rozmów, bez numeru albumu, ocen i danych osobowych. Osoba może wybrać kierunek, poprawić wyliczony rocznik
albo wyłączyć używanie profilu. Pierwszeństwo ma zawsze to, co podano w pytaniu.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field, replace
from datetime import date
from typing import Any

from .programs.match import Studies

ROLES = {"student": "studenci", "doktorant": "doktoranci", "pracownik": "pracownicy"}
LEVELS = {"first_cycle": "pierwszego stopnia", "second_cycle": "drugiego stopnia",
          "long_cycle": "jednolite magisterskie", "phd_school": "szkoła doktorska", "third_cycle": "studia doktoranckie"}
MAX_PROGRAMMES = 4  # w ciasteczku (ok. 4 KB) najwyżej tyle programów
_CYCLE = re.compile(r"^\d{4}/\d{4}$")


@dataclass
class Programme:
    kierunek: str
    wydzial: str | None = None
    stopien: str | None = None
    forma: str | None = None
    cykl: str | None = None
    semestr: int | None = None
    kod: str | None = None  # id programu w USOS (np. „EF-DI”) — klucz do kierunku w KRK
    blok: str | None = None  # blok (specjalność) wybrany w „Twoje studia” (identyfikator S z KRK)
    start: str | None = None  # semestr rozpoczęcia z daty przyjęcia w USOS: „Z” (październik) albo „L” (luty, marzec)


@dataclass
class Profile:
    rola: str | None  # student | doktorant | pracownik
    programy: list[Programme] = field(default_factory=list)
    wybrany: int = 0  # indeks programu, którego dotyczą pytania
    cykl: str | None = None  # rocznik poprawiony przez osobę (zamiast wyliczonego z daty przyjęcia)
    wlaczony: bool = True  # czy używać profilu w odpowiedziach
    semestr: int | None = None  # semestr ustawiony przez osobę w „Twoje studia” (zamiast wyliczonego)

    @property
    def programme(self) -> Programme | None:
        return self.programy[self.wybrany] if 0 <= self.wybrany < len(self.programy) else None

    @property
    def cycle(self) -> str | None:
        programme = self.programme
        return self.cycle_override or (programme.cykl if programme else None)

    @property
    def cycle_override(self) -> str | None:
        return self.cykl if self.cykl and _CYCLE.match(self.cykl) else None

    @property
    def group(self) -> str | None:
        """Grupa osób (corpus/grupy.yaml) dla wyszukiwania; None — profil wyłączony albo rola nieznana."""
        return ROLES.get(self.rola or "") if self.wlaczony else None

    def studies(self) -> Studies | None:
        """Studia z profilu jako część klucza magazynu programów; None — profil wyłączony albo bez programu."""
        programme = self.programme
        if not self.wlaczony or programme is None:
            return None
        # Rocznik poprawiony przez osobę: etap z USOS i semestr rozpoczęcia dotyczą rocznika z USOS.
        usos = not self.cycle_override
        return Studies(name=programme.kierunek, level=programme.stopien, form=programme.forma, cycle=self.cycle,
                       faculty=programme.wydzial, semester=self.semester, usos=programme.kod,
                       block=programme.blok, start=programme.start if usos else None)

    @property
    def semester(self) -> int | None:
        """Semestr osoby: ustawiony w „Twoje studia”, a bez tego — etap z USOS (gdy rocznik jest z USOS)."""
        programme = self.programme
        if self.semestr:
            return self.semestr
        return programme.semestr if programme is not None and not self.cycle_override else None

    def describe(self) -> str:
        """Opis do wiadomości dla modelu: „student, Informatyka, studia pierwszego stopnia, stacjonarne, Wydział …,
        cykl kształcenia 2024/2025, semestr 5”."""
        programme = self.programme
        parts = [self.rola or ""]
        if programme:
            parts += [programme.kierunek, f"studia {programme.stopien}" if programme.stopien else "",
                      programme.forma or "", programme.wydzial or "",
                      f"cykl kształcenia {self.cycle}" if self.cycle else "",
                      f"semestr {self.semester}" if self.semester else ""]
        return ", ".join(part for part in parts if part)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Profile:
        programmes = [Programme(**{key: item.get(key) for key in Programme.__dataclass_fields__})
                      for item in (data.get("programy") or [])[:MAX_PROGRAMMES] if isinstance(item, dict)
                      and item.get("kierunek")]
        role = data.get("rola") if data.get("rola") in ROLES else None
        chosen = data.get("wybrany") if isinstance(data.get("wybrany"), int) else 0
        cycle = data.get("cykl") if isinstance(data.get("cykl"), str) and _CYCLE.match(data["cykl"]) else None
        semester = data.get("semestr") if isinstance(data.get("semestr"), int) and 1 <= data["semestr"] <= 12 else None
        return cls(role, programmes, chosen if 0 <= chosen < max(len(programmes), 1) else 0, cycle,
                   bool(data.get("wlaczony", True)), semester)

    def changed(self, chosen: int | None = None, cycle: str | None = None, enabled: bool | None = None,
                clear_cycle: bool = False, block: str | None = None, clear_block: bool = False,
                semester: int | None = None) -> Profile:
        """Profil po zmianie w widoku „Twoje studia” (wybrany kierunek, poprawiony rocznik, blok, semestr, włączenie).
        `semester`: 0 — powrót do semestru wyliczonego (USOS albo kalendarz)."""
        updated = replace(self, programy=[replace(programme) for programme in self.programy])
        if chosen is not None and 0 <= chosen < len(self.programy):
            updated.wybrany = chosen
            updated.cykl = None  # poprawka rocznika dotyczyła poprzedniego kierunku
            updated.semestr = None
        if clear_cycle:
            updated.cykl = None
            updated.semestr = None
        elif cycle is not None and _CYCLE.match(cycle):
            if cycle != self.cykl:
                updated.semestr = None  # semestr ustawiony dla innego rocznika
            updated.cykl = cycle
        if semester is not None and 0 <= semester <= 12:
            updated.semestr = semester or None
        if enabled is not None:
            updated.wlaczony = enabled
        current = updated.programme
        if current is not None and (clear_block or block is not None):
            current.blok = None if clear_block else block
        return updated


def start_of(admission: str | None) -> str | None:
    """Semestr rozpoczęcia studiów z daty przyjęcia: od stycznia do czerwca — letni („L”: nabór na studia II stopnia
    od lutego albo marca), od lipca — zimowy („Z”: październik)."""
    try:
        day = date.fromisoformat((admission or "")[:10])
    except ValueError:
        return None
    return "L" if day.month <= 6 else "Z"


def cycle_of(admission: str | None) -> str | None:
    """Cykl kształcenia z daty przyjęcia na program: przyjęcie od lipca — rok akademicki, który się zaczyna
    („2024-09-20” → „2024/2025”); przyjęcie zimą i wiosną (semestr letni) — trwający („2025-02-15” → „2024/2025”)."""
    try:
        day = date.fromisoformat((admission or "")[:10])
    except ValueError:
        return None
    first = day.year if day.month >= 7 else day.year - 1
    return f"{first}/{first + 1}"


def _pl(value: Any) -> str | None:
    """Tekst polski z LangDict USOS ({"pl": …, "en": …}) albo sam tekst."""
    if isinstance(value, dict):
        return (value.get("pl") or value.get("en") or "").strip() or None
    return value.strip() if isinstance(value, str) and value.strip() else None


# Nazwa programu w USOS bywa z dopiskami: „Informatyka, studia stacjonarne pierwszego stopnia”, „informatyka –
# stacjonarne I stopnia (inż.)” — kierunek to część przed przecinkiem, myślnikiem albo nawiasem.
_NAME_TAIL = re.compile(r"\s*(?:,|\s[-–—]\s|\().*$")


def kierunek(name: str) -> str:
    base = _NAME_TAIL.sub("", name).strip()
    return base[:1].upper() + base[1:] if base else name


def _form(value: str | None) -> str | None:
    text = (value or "").lower()
    if "niestacjonarn" in text or "part-time" in text or "zaoczn" in text:
        return "niestacjonarne"
    if "stacjonarn" in text or "full-time" in text:
        return "stacjonarne"
    return None


def _semester(stages: Any) -> int | None:
    """Ostatni etap programu z numerem semestru („semestr 5”, „5 semestr”, „rok 3, semestr 5”); None — nie wiadomo."""
    found = None
    roman = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6, "VII": 7, "VIII": 8, "IX": 9, "X": 10}
    for stage in stages if isinstance(stages, list) else []:
        name = _pl(stage.get("name") if isinstance(stage, dict) else None) or (
            _pl((stage.get("stage") or {}).get("name")) if isinstance(stage, dict) else None) or ""
        match = re.search(r"\bsem(?:estr\w*|\.)?\s*(\d{1,2}|[IVX]{1,4})\b|\b(\d{1,2}|[IVX]{1,4})\s*\.?\s*semestr",
                          name, re.IGNORECASE)
        if match:
            value = match.group(1) or match.group(2)
            found = int(value) if value.isdigit() else roman.get(value.upper(), found)
    return found


def role_of(user: dict[str, Any]) -> str | None:
    """Rola z users/user: aktywny doktorant, aktywny student, pracownik (także nauczyciel akademicki)."""
    if user.get("phd_student_status") == 2:
        return "doktorant"
    if user.get("student_status") == 2:
        return "student"
    if user.get("staff_status") in (1, 2):
        return "pracownik"
    return None


def from_usos(user: dict[str, Any], student_programmes: list[dict[str, Any]],
              programmes: dict[str, dict[str, Any]]) -> Profile:
    """Profil z odpowiedzi USOS API: users/user, progs/student (aktywne programy) i progs/programme dla każdego."""
    found: list[Programme] = []
    primary: int | None = None
    for item in student_programmes:
        if item.get("status") not in (None, "active"):
            continue
        programme_id = str((item.get("programme") or {}).get("id") or "")
        details = programmes.get(programme_id, {})
        name = _pl(details.get("name")) or _pl((item.get("programme") or {}).get("description"))
        if not name:
            continue
        found.append(Programme(
            kierunek=kierunek(name),
            wydzial=_pl((details.get("faculty") or {}).get("name")),
            stopien=LEVELS.get(details.get("level") or ""),
            forma=_form(_pl(details.get("mode_of_studies"))) or _form(name),
            cykl=cycle_of(item.get("admission_date")),
            semestr=_semester(item.get("stages")),
            kod=programme_id or None,
            start=start_of(item.get("admission_date")),
        ))
        if item.get("is_primary") and primary is None:
            primary = len(found) - 1
    return Profile(role_of(user), found[:MAX_PROGRAMMES], primary if primary is not None and primary < MAX_PROGRAMMES
                   else 0)
