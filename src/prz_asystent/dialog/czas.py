"""Czas w rozmowie o studiach (reports/plan-prawdziwe-ai.md, 5.3): rok akademicki dnia, semestr rocznika, edycja
przedmiotu (przedmiot i rocznik dają rok akademicki i porę zajęć) i przesunięcia „w tamtym roku”, „dwa lata temu”,
„w kolejnym semestrze”.

| `rok: -1` przy operacji | Znaczenie |
|---|---|
| plan, egzaminy własnych studiów | ten sam rocznik, semestr o 2 niższy; poniżej 1 — studia jeszcze się nie zaczęły |
| kto_prowadzi, przedmiot, konsultacje | poprzednia edycja: ten sam przedmiot w roczniku o 1 starszym |
| zajecia_osoby | semestry roku akademickiego o 1 wcześniejszego |
| przepisy | zostaje w pytaniu (dzień stanu prawnego ustala analiza pytania) |

Funkcje nie czytają tekstu: dostają liczby od modelu (`rok`, `semestr_zmiana`) i rekordy magazynu.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any

from ..answering.question import academic_year


def rok_akademicki(dzien: date) -> int:
    """Rok rozpoczęcia roku akademickiego trwającego w dniu `dzien` (od 1 października)."""
    return academic_year(dzien)


def nazwa_roku(start: int) -> str:
    """2026 → „2026/2027”."""
    return f"{start}/{start + 1}"


def przesun_rocznik(rocznik: str, lata: int) -> str | None:
    """„2025/2026” i −1 → „2024/2025”."""
    if not rocznik or not rocznik[:4].isdigit():
        return None
    return nazwa_roku(int(rocznik[:4]) + lata)


def semestr_rocznika(store: Any, rocznik: str | None, dzien: date, letni: bool = False) -> int | None:
    """Bieżący semestr studiów rocznika (kalendarz semestrów USOS w magazynie)."""
    if not rocznik or not hasattr(store, "semester_of"):
        return None
    return store.semester_of(rocznik, dzien, summer=letni)


@dataclass(frozen=True)
class Edycja:
    """Kiedy przedmiot ma zajęcia w danym roczniku: rok akademicki i semestr kalendarza („zimowy”/„letni”)."""

    rocznik: str
    rok: str  # „2026/2027”
    pora: str  # zimowy | letni


def edycja(row: Any, course: Any) -> Edycja | None:
    """Edycja przedmiotu `course` programu `row` (rocznik programu): semestr planu i początek studiów (II stopień od
    lata) dają rok akademicki i porę zajęć."""
    if not row.cycle or not row.cycle[:4].isdigit() or not course.semester:
        return None
    index = int(row.cycle[:4]) * 2 + bool(getattr(row, "summer_start", False)) + course.semester - 1
    return Edycja(row.cycle, nazwa_roku(index // 2), "letni" if index % 2 else "zimowy")


@dataclass
class WynikCzasu:
    """Wynik przesunięcia: wartość albo powód braku (do tekstu odpowiedzi) i dostępne roczniki (do przycisków)."""

    wartosc: Any = None
    powod: str | None = None
    dostepne: list[str] = field(default_factory=list)
    opis: str | None = None  # przyjęte znaczenie, nazwane w tekście („rok wcześniej: rocznik 2024/2025”)


def semestr_przesuniety(semestr: int | None, rok: int = 0, zmiana: int = 0, limit: int | None = None,
                        wlasne: bool = True) -> WynikCzasu:
    """Plan i egzaminy: `rok` przesuwa o dwa semestry, `zmiana` o jeden. Poniżej 1 — studia jeszcze się nie
    zaczęły (przy własnych studiach — w drugiej osobie), powyżej planu — plan się kończy."""
    if semestr is None:
        return WynikCzasu(powod="nie wiem, od którego semestru liczyć")
    target = semestr + 2 * rok + zmiana
    if target < 1:
        if rok:
            when = "rok temu" if rok == -1 else f"{-rok} {'lata' if -rok in (2, 3, 4) else 'lat'} temu"
            return WynikCzasu(powod=f"{when} nie było {'Cię' if wlasne else 'tej osoby'} jeszcze na tych studiach "
                                    f"(teraz {semestr}. semestr)")
        return WynikCzasu(powod=f"{semestr}. semestr jest pierwszy — wcześniejszego nie ma")
    if limit and target > limit:
        return WynikCzasu(powod=f"plan studiów kończy się na {limit}. semestrze")
    what = (f"rok {'wcześniej' if rok < 0 else 'później'}" if rok else
            f"semestr {'wcześniej' if zmiana < 0 else 'później'}" if zmiana else None)
    return WynikCzasu(target, opis=f"{what}: {target}. semestr" if what else None)


def _missing_cycle(cycles: list[str], wanted: str | None) -> str:
    if cycles and wanted and wanted < cycles[0]:
        return f"pierwszy rocznik tych studiów w planach to {cycles[0]}"
    if cycles and wanted and wanted > cycles[-1]:
        return f"najnowszy rocznik w planach to {cycles[-1]}"
    return f"rocznika {wanted} nie ma w planach"


def ten_sam_przedmiot(courses: Any, course: Any) -> Any:
    """Przedmiot programu o tym samym kodzie (a bez kodu — tej samej nazwie)."""
    return next((own for own in courses if course.mk and own.mk == course.mk), None) or next(
        (own for own in courses if own.name == course.name), None)


def poprzednia_edycja(store: Any, row: Any, course: Any, lata: int) -> WynikCzasu:
    """Ten sam przedmiot (kod albo nazwa) w programie tego samego kierunku, stopnia i formy w roczniku przesuniętym
    o `lata`; bez takiego rocznika — powód („pierwszy rocznik tych studiów to 2025/2026”) i dostępne roczniki."""
    rows = [other for other in getattr(store, "rows", []) if other.name == row.name and other.level == row.level
            and other.form == row.form and (not row.code or other.code == row.code)]
    cycles = sorted({other.cycle for other in rows})
    wanted = przesun_rocznik(row.cycle, lata)
    others = [cycle for cycle in cycles if cycle != row.cycle]
    target = next((other for other in rows if other.cycle == wanted), None)
    if target is None:
        return WynikCzasu(powod=_missing_cycle(cycles, wanted), dostepne=others)
    found = ten_sam_przedmiot(target.courses, course)
    if found is None:
        return WynikCzasu(powod=f"w roczniku {wanted} nie ma przedmiotu „{course.name}”", dostepne=others)
    return WynikCzasu((target, found), opis=f"poprzednia edycja: rocznik {wanted}" if lata < 0 else
                      f"kolejna edycja: rocznik {wanted}", dostepne=others)


def rok_osoby(dzien: date, rok: int) -> int:
    """Zajęcia osoby: rok akademicki przesunięty o `rok` (start roku)."""
    return rok_akademicki(dzien) + rok


def rocznik_na_semestrze(store: Any, row: Any, semestr: int, dzien: date) -> str | None:
    """Rocznik programu (kierunek, stopień, forma), który w dniu `dzien` jest na semestrze `semestr` albo najbliżej
    niego — edycja przedmiotu poza własnym programem osoby (dzisiejsze `cohort_on_semester`)."""
    from ..answering.studies import cohort_on_semester
    from ..programs.match import Studies

    found = Studies(name=row.name, level=row.level, form=row.form, code=row.code)
    return cohort_on_semester(found, store, semestr, dzien)
