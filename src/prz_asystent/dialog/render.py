"""Opisy stanu rozmowy: rama słownie, pytanie w pełnym brzmieniu (do historii i „Pytanie rozumiane jako”), blok
kontekstu dla interpretera modelu, wiersz kontekstu dla drogi prawnej i pasek „Rozmawiamy o: …” w aplikacji.

Pełne brzmienie pytania jest tylko opisem: żadna decyzja nie powstaje z jego ponownego czytania (stan niesie sloty).
"""

from __future__ import annotations

from typing import Any

from .state import ConversationState, Frame, Subject

LEVELS_SHORT = {"pierwszego stopnia": "I st.", "drugiego stopnia": "II st.", "jednolite magisterskie": "jednolite"}
ORIGIN_WORDS = {"domyslny": "przyjęty domyślnie", "wyliczony": "wyliczony z kalendarza"}


def who(subject: Subject, capital: bool = False) -> str:
    """„Twój współlokator”, „Twoja koleżanka”, „ta osoba”."""
    if subject.mode != "other_person" or not subject.label:
        text = "ta osoba"
    elif subject.label == "ta osoba":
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


def context_block(state: ConversationState, profile_frame: Frame | None, last: tuple[str, str] | None,
                  utterance: str, label: str | None = None) -> str:
    """Wiadomość dla interpretera modelu: rama, konto osoby pytającej, pokazane encje, poprzednia wymiana."""
    lines = ["[Kontekst rozmowy]"]
    if not state.frame.empty:
        if state.subject.mode == "other_person":
            subject = f"{state.subject.label or 'inna osoba'} osoby pytającej — kierunek "
        elif state.subject.mode == "programme":
            subject = "kierunek (nie studia osoby pytającej) "
        else:
            subject = "studia osoby pytającej — kierunek "
        lines.append(f"Rozmawiamy o: {subject}{frame_text(state.frame, origins=True)}.")
    else:
        lines.append("Rozmawiamy o: (nic jeszcze nie ustalono).")
    if profile_frame is not None and not profile_frame.empty:
        lines.append(f"Konto osoby pytającej: {frame_text(profile_frame)}.")
    for kind, title in (("przedmiot", "Pokazane przedmioty"), ("osoba", "Pokazane osoby")):
        items = state.lists.get(kind, ())[:15]
        if items:
            lines.append(f"{title}: " + "; ".join(f"{entity.position}) {entity.label or entity.key}"
                                                  for entity in items))
    for kind, title in (("przedmiot", "Przedmiot w centrum uwagi"), ("osoba", "Osoba w centrum uwagi")):
        entity = state.focus.get(kind)
        if entity is not None:
            lines.append(f"{title}: {entity.label or entity.key}")
    if state.last_act is not None:
        from .intents import spec

        found = spec(state.last_act.intent)
        if found is not None:
            lines.append(f"Poprzednie pytanie dotyczyło: {found.label}.")
    if last is not None:
        question, answer = last
        lines.append(f"Poprzednia wymiana: Pytanie: {question[:200]} Odpowiedź: {' '.join(answer.split())[:300]}")
    lines += ["", f"Nowa wiadomość: {utterance}"]
    return "\n".join(lines)


def _where(frame: Frame, subject: Subject) -> str:
    """Rama w pełnym brzmieniu („kierunek …, WBMiL, studia drugiego stopnia, stacjonarne”): pytanie z historii
    (dawne rozmowy bez stanu) daje po odtworzeniu tę samą ramę."""
    if frame.empty or subject.mode == "self":
        return ""
    parts = [f"kierunek {frame.programme}"] + [part for part in (
        frame.faculty, f"studia {frame.level}" if frame.level else None, frame.form,
        f"rocznik {frame.cycle}" if frame.cycle and frame.origin.get("cycle") in ("pytanie", "wybor") else None)
        if part]
    return f" ({', '.join(parts)})"


def canonical(act: Any, frame: Frame, subject: Subject, courses: list[Any] | None, people: list[tuple] | None,
              fallback: str) -> str:
    """Pytanie w pełnym brzmieniu z intencji i ramy (opis; nie jest ponownie czytane)."""
    intent = act.intent
    where = _where(frame, subject)
    semester = frame.semester
    course = courses[0].name if courses else None
    person = people[0][2] if people else None
    mine = subject.mode == "self"
    whom = who(subject) if subject.mode == "other_person" else None
    if intent == "plan_semestru" and semester:
        if whom:
            return f"Jakie zajęcia ma na {semester}. semestrze {whom}{where}?"
        return (f"Jakie zajęcia mam na {semester}. semestrze?" if mine
                else f"Jakie zajęcia są na {semester}. semestrze{where}?")
    if intent == "plan_semestru":
        if whom:
            return f"Jakie zajęcia ma {whom}{where}?"
        return "Jakie zajęcia mam w tym semestrze?" if mine else f"Jakie zajęcia są w planie{where}?"
    if intent == "egzaminy":
        number = f"{semester}. semestru " if semester else "tego semestru "
        if whom:
            return f"Z których przedmiotów {number}ma egzamin {whom}{where}?"
        return f"Z których przedmiotów {number}jest egzamin{where}?"
    if intent == "program":
        return f"Jaki jest program studiów{where or (' ' + frame.programme if frame.programme else '')}?"
    if intent == "prowadzacy" and course:
        names = " i ".join(f"„{item.name}”" for item in courses[:3])
        return f"Kto prowadzi przedmiot {names}{where}?"
    if intent == "przedmiot" and course:
        topic = getattr(act, "topic", None)
        if topic == "zaliczenie":
            return f"Jak zaliczyć przedmiot „{course}”{where}?"
        if topic == "literatura":
            return f"Jaka jest literatura do przedmiotu „{course}”{where}?"
        return f"Co mówi karta przedmiotu „{course}”{where}?"
    if intent == "oplata_powtarzanie" and course:
        return f"Ile zapłacę za powtarzanie przedmiotu „{course}”{where}?"
    if intent == "kalkulator_niezdania":
        if courses:
            return "Ile zapłacę, jeśli nie zdam: " + ", ".join(f"„{item.name}”" for item in courses[:4]) + "?"
        return f"Ile zapłacę, jeśli nie zdam przedmiotów {semester or ''}. semestru?".replace(" . ", " ")
    if intent == "konsultacje" and person:
        return f"Kiedy ma konsultacje {person}?"
    if intent == "przedmioty_osoby" and person:
        scope = {"teraz": " w tym semestrze", "letni": " w semestrze letnim", "zimowy": " w semestrze zimowym",
                 "wszystkie": " we wszystkich semestrach"}.get(getattr(act, "term", None) or "", "")
        return f"Jakie przedmioty prowadzi {person}{scope}?"
    if intent == "zagadnienia_dyplomowe":
        return f"Jakie są zagadnienia na egzamin dyplomowy{where}?"
    if intent == "specjalnosci":
        return f"Czym różnią się specjalności{where}?"
    return fallback


def joined(question: str, answer: str) -> str:
    """Odpowiedź na dopytanie (rocznik, kierunek, przedmiot) dołączona do pytania, które uzupełnia."""
    return f"{question.strip()} ({answer.strip()})"


def legal_followup(previous: str, utterance: str, frame: Frame, subject: Subject) -> str:
    """Kontynuacja pytania o przepisy bez modelu: nowa wiadomość, poprzednie pytanie i rama."""
    context = frame_text(frame, semester=False)
    tail = f"; {context}" if context else ""
    return f"{utterance.strip().rstrip(' ?.!')} (w nawiązaniu do pytania: „{previous.strip()}”{tail})?"


def describe(state: ConversationState) -> str:
    """Opis ramy do „Nie mam pewności, o co pytasz w sprawie: …”."""
    if state.frame.empty:
        return "Twoich studiów"
    if state.subject.mode == "other_person":
        return f"studiów: {who(state.subject)} — {frame_text(state.frame)}"
    return frame_text(state.frame)
