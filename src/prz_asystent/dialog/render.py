"""Opisy stanu rozmowy: rama słownie, pasek „Rozmawiamy o: …” w aplikacji i wiersz kontekstu dla drogi prawnej.

Opis jest tylko do pokazania — żadna decyzja nie powstaje z jego ponownego czytania (stan niesie sloty).
"""

from __future__ import annotations

from typing import Any

from .state import ConversationState, Frame, Subject

LEVELS_SHORT = {"pierwszego stopnia": "I st.", "drugiego stopnia": "II st.", "jednolite magisterskie": "jednolite"}
ORIGIN_WORDS = {"domyslny": "przyjęty domyślnie", "wyliczony": "wyliczony z kalendarza"}


def who(subject: Subject, capital: bool = False) -> str:
    """„Twój współlokator”, „Twoja koleżanka”, „ta osoba”."""
    if subject.mode != "other_person" or not subject.label or subject.label == "ta osoba":
        text = "ta osoba"
    else:
        text = f"{'Twoja' if subject.gender == 'f' else 'Twój'} {subject.label}"
    return text[0].upper() + text[1:] if capital else text


def frame_text(frame: Frame, semester: bool = True, origins: bool = False) -> str:
    """„Mechanika i budowa maszyn (WBMiL), II st., stacjonarne, rocznik 2026/2027, 2. semestr”."""
    if frame.empty:
        return ""
    parts = [frame.programme + (f" ({frame.faculty})" if frame.faculty else "")]
    if frame.level:
        parts.append(LEVELS_SHORT.get(frame.level, frame.level))
    if frame.form:
        parts.append(frame.form)
    if frame.cycle:
        note = ORIGIN_WORDS.get(frame.origin.get("cycle", "")) if origins else None
        parts.append(f"rocznik {frame.cycle}" + (f" ({note})" if note else ""))
    if semester and frame.semester:
        note = ORIGIN_WORDS.get(frame.origin.get("semester", "")) if origins else None
        parts.append(f"{frame.semester}. semestr" + (f" ({note})" if note else ""))
    return ", ".join(parts)


def bar(state: ConversationState) -> dict[str, Any] | None:
    """Pasek nad polem pytania: widoczny, gdy rozmowa nie dotyczy studiów osoby pytającej."""
    if state.subject.mode == "self" or state.frame.empty:
        return None
    who_text = state.subject.label or "kierunek"
    return {"tekst": f"Rozmawiamy o: {who_text} — {frame_text(state.frame)}", "podmiot": state.subject.mode,
            "powrot": {"etykieta": "Wróć do moich studiów", "akcja": {"typ": "podmiot", "na": "self"}}}


def context_line(state: ConversationState) -> str | None:
    """Wiersz kontekstu dla odpowiedzi pisanej przez model (droga prawna); tylko gdy stan nie jest pusty."""
    if state.frame.empty or state.turn <= 1 and state.subject.mode == "self":
        return None
    text = f"[Kontekst rozmowy: omawiamy kierunek {frame_text(state.frame)}"
    if state.subject.mode == "other_person":
        text += f" — osoba: {state.subject.label or 'inna osoba'}"
    return text + "]"
