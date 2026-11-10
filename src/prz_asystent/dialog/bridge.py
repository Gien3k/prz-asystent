"""Nawiązanie do rozmowy: pierwsze zdanie odpowiedzi z danych według tego, co się zmieniło od poprzedniej tury.

Metryczka kierunku w nawiasie pojawia się raz na ramę, a nie w każdej turze. Każde przejście ma 2–3 warianty
szablonu wybierane numerem tury (bez losowości — testy są powtarzalne). Slot przyjęty domyślnie albo wyliczony jest
nazwany w drugim zdaniu.
"""

from __future__ import annotations

from typing import Any

from .render import LEVELS_SHORT, who

ORDINALS = {1: "Pierwszy", 2: "Drugi", 3: "Trzeci", 4: "Czwarty", 5: "Piąty", 6: "Szósty", 7: "Siódmy", 8: "Ósmy",
            9: "Dziewiąty", 10: "Dziesiąty"}
COUNTS = {2: "Dwie", 3: "Trzy", 4: "Cztery", 5: "Pięć"}


def _pick(options: list[str], turn: int) -> str:
    return options[turn % len(options)]


def has(subject: Any) -> str:
    """Podmiot zdania: „masz”, „Twój współlokator ma”, „w planie jest”."""
    if subject.mode == "self":
        return "masz"
    if subject.mode == "other_person":
        return f"{who(subject)} ma"
    return "w planie jest"


def _metric(row: Any, faculty: str | None = None) -> str:
    level = LEVELS_SHORT.get(row.level, row.level)
    place = f"{faculty}, " if faculty else ""
    return f"{place}{level}, {row.form}"


def semester_lead(resolution: Any, card: Any, store: Any = None) -> tuple[str | None, str | None]:
    """(początek odpowiedzi o liście semestru, zdanie o założeniu) — None: początek jak w pytaniu bez rozmowy."""
    if resolution is None or getattr(resolution, "fresh", False) and not resolution.transition.subject_changed \
            and not resolution.assumed:
        return None, None
    row = card.program
    faculty = (getattr(store, "faculty_of", {}) or {}).get(row.code) if store is not None and row.code else None
    subject = resolution.state.subject
    transition = resolution.transition
    turn = resolution.state.turn
    number = card.semester
    changed = set(transition.changed) - {"code", "faculty", "speciality"}
    if "cycle" in changed and (transition.changed["cycle"][0] in (row.cycle, None) or card.assumed_cycle) and \
            resolution.state.frame.origin.get("cycle") in ("wyliczony", None):
        changed.discard("cycle")  # rocznik wyliczony od nowa dla nowego semestru — ten sam albo pierwszy raz
    note = None
    if resolution.assumed.get("semester") == "domyslny":
        person = who(subject) if subject.mode == "other_person" else "ta osoba"
        note = (f"Nie wiem, na którym semestrze jest {person}, więc pokazuję {number}. semestr. Inny wybierzesz "
                "przełącznikiem nad tabelą.")
    if transition.returned_self:
        lead = _pick([f"Wracając do Twojego kierunku ({row.name}) — w {number}. semestrze",
                      f"Wracając do Twojego kierunku ({row.name}) — na {number}. semestrze"], turn)
        return lead, note
    if transition.new_frame or transition.subject_changed:
        lead = f"{row.name} ({_metric(row, faculty)}), {number}. semestr"
        return lead, note
    if changed == {"semester"}:
        lead = _pick([f"Na {number}. semestrze tego kierunku ({row.name}, {LEVELS_SHORT.get(row.level, row.level)})",
                      f"W {number}. semestrze ({row.name}, {LEVELS_SHORT.get(row.level, row.level)})"], turn)
        return lead, note
    if changed == {"form"}:
        return _pick([f"Na studiach {row.form} ten sam semestr ({number}.)",
                      f"Studia {row.form}, {number}. semestr"], turn), note
    if changed == {"cycle"}:
        return f"Rocznik {row.cycle}, {number}. semestr", note
    if changed and "programme" in changed:
        return f"Na kierunku {row.name} ({_metric(row, faculty)}) {number}. semestr", note
    if not changed:
        return f"{number}. semestr", note
    return f"{row.name} ({_metric(row, faculty)}), {number}. semestr", note


def reference_lead(resolution: Any) -> str | None:
    """„Pierwszy na liście to „…”.” — związana encja z odwołania, żeby pomyłka była widoczna."""
    if resolution is None:
        return None
    entity = resolution.transition.reference
    courses = resolution.courses or []
    if entity is None:
        return None  # przedmioty wskazane nazwą albo przez model — bez „… na liście to …”
    if len(courses) > 1:
        names = " i ".join(f"„{course.name}”" for course in courses[:4])
        return f"{COUNTS.get(len(courses), str(len(courses)))} pozycje z listy to {names}."
    if entity is not None and entity.position and entity.label:
        ordinal = ORDINALS.get(entity.position, f"{entity.position}.")
        return f"{ordinal} na liście to „{entity.label}”."
    return None


def lead(resolution: Any, response: Any, store: Any = None) -> str | None:
    """Pierwsze zdanie odpowiedzi z danych (bez listy semestru — tę buduje szablon z `semester_lead`)."""
    if resolution is None:
        return None
    if resolution.transition.returned_self and response.program is None:
        return "Wracając do Twoich studiów."
    return reference_lead(resolution)
