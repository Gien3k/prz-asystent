"""Przełączniki nad tabelą i podpowiedzi „Zapytaj dalej”: każda niesie akcję na stanie (zasada Z7), którą tura
wykonuje bez modelu (`dialog/akcje.py`). Napis to pełny zwrot z szablonu — nigdy wycinek pytania.
"""

from __future__ import annotations

from typing import Any

from ..answering.clarify import Choice
from .jezyk import genitive
from .state import course_key

MAX_SUGGESTIONS = 3


def switches(resolution: Any, response: Any, store: Any = None) -> list[dict[str, Any]]:
    """Grupy przełączników (semestr, forma, rocznik) z zaznaczoną bieżącą wartością."""
    card = getattr(response, "program", None)
    found: list[dict[str, Any]] = []
    if card is None or not card.semester or response.kind != "odpowiedz":
        return found
    row = card.program
    limit = row.plan_semesters or row.semesters or 0
    if limit > 1:
        found.append({"slot": "semestr", "etykieta": "Semestr", "opcje": [
            {"etykieta": f"{number}. semestr", "aktywna": number == card.semester,
             "akcja": {"typ": "sloty", "ustaw": {"semestr": number}}} for number in range(1, min(limit, 12) + 1)]})
    if store is not None and hasattr(store, "find"):
        frame = getattr(getattr(resolution, "state", None), "frame", None)
        form_given = frame is not None and frame.origin.get("form") in ("pytanie", "wybor", "profil")
        forms = sorted({other.form for other in store.find(row.name, row.level, cycle=row.cycle, code=row.code or None)})
        if len(forms) > 1 and not form_given:
            found.append({"slot": "forma", "etykieta": "Forma", "opcje": [
                {"etykieta": f"Studia {form}", "aktywna": form == row.form,
                 "akcja": {"typ": "sloty", "ustaw": {"forma": form}}} for form in forms]})
        if card.assumed_cycle or (frame is not None and frame.origin.get("cycle") in ("wyliczony", "domyslny")):
            cycles = sorted({other.cycle for other in store.find(row.name, row.level, row.form, code=row.code or None)})
            if len(cycles) > 1:
                found.append({"slot": "rocznik", "etykieta": "Rocznik", "opcje": [
                    {"etykieta": f"Rocznik {cycle}", "aktywna": cycle == row.cycle,
                     "akcja": {"typ": "sloty", "ustaw": {"rocznik": cycle}}} for cycle in cycles]})
    return found


def _person_suggestions(teachers: Any, act: Any) -> list[Choice]:
    person = teachers.people[0].full
    term = teachers.term or ""
    found = []
    if "zimowy" not in term:
        found.append(Choice("W tym semestrze", f"Jakie przedmioty prowadzi {person} w tym semestrze?",
                            {"typ": "intencja", "intencja": "zajecia_osoby", "osoby": [person], "okres": "teraz"}))
    if "letni" not in term:
        found.append(Choice("W semestrze letnim", f"Jakie przedmioty prowadzi {person} w semestrze letnim?",
                            {"typ": "intencja", "intencja": "zajecia_osoby", "osoby": [person], "okres": "letni"}))
    if act is None or act.intent != "konsultacje":
        found.append(Choice("Kiedy konsultacje?", f"Kiedy ma konsultacje {person}?",
                            {"typ": "intencja", "intencja": "konsultacje", "osoby": [person]}))
    return found


def _exam_suggestions(card: Any) -> list[Choice]:
    number = card.semester
    found = [Choice(f"Cały plan {number}. semestru", f"Cały plan {number}. semestru",
                    {"typ": "intencja", "intencja": "plan"})]
    exams = [course for course in card.courses if course.assessment == "egzamin" and not course.block]
    if exams:
        first = exams[0]
        found.append(Choice(f"Kto prowadzi „{first.name}”?", f"Kto prowadzi „{first.name}”?",
                            {"typ": "encja", "rodzaj": "przedmiot", "intencja": "kto_prowadzi",
                             "klucz": course_key(first.mk, first.name, card.program.cycle)}))
    found.append(Choice("Ile zapłacę, jeśli nie zdam?", "Ile zapłacę, jeśli nie zdam?",
                        {"typ": "intencja", "intencja": "kalkulator"}))
    return found


def _other_programme(state: Any) -> bool:
    """Czy w stanie jest zapamiętany kierunek innej osoby (powrót „do kierunku siostry”)."""
    return state is not None and state.other_frame is not None and not state.other_frame.empty and \
        state.other_subject is not None and state.other_subject.mode != "self"


def _plan_suggestions(card: Any, act: Any, state: Any, profile: Any) -> list[Choice]:
    subject = state.subject if state is not None else None
    number = card.semester
    limit = card.program.plan_semesters or card.program.semesters or 0
    where = " tego kierunku" if subject is not None and subject.mode != "self" else ""
    if act is not None and (act.intent == "egzaminy" or act.only_exams):
        found = _exam_suggestions(card)
    else:
        found = [Choice(f"Tylko egzaminy na {number}. semestrze", f"Tylko egzaminy na {number}. semestrze",
                        {"typ": "intencja", "intencja": "egzaminy"})]
        other = number + 1 if number < limit else number - 1 if number > 1 else None
        if other is not None:
            found.append(Choice(f"{other}. semestr{where}", f"{other}. semestr{where}",
                                {"typ": "sloty", "ustaw": {"semestr": other}}))
    if subject is not None and subject.mode != "self" and profile is not None:
        found.append(Choice("Wróć do mojego kierunku", "Wróć do mojego kierunku", {"typ": "podmiot", "na": "self"}))
    elif subject is not None and subject.mode == "self" and _other_programme(state):
        label = state.other_subject.label
        found.append(Choice(f"Wróć do kierunku {genitive(label)}" if label else "Wróć do poprzedniego kierunku",
                            "Wróć do poprzedniego kierunku", {"typ": "podmiot", "na": "poprzedni"}))
    return found


SUBJECT_OPTIONS = (("zaliczenie", "Jak zaliczyć?", "przedmiot", "zaliczenie"),
                   ("literatura", "Literatura do przedmiotu", "przedmiot", "literatura"),
                   ("prowadzący", "Kto prowadzi?", "kto_prowadzi", None),
                   ("opłata", "Opłata za powtarzanie", "oplata", None))


def _subject_suggestions(subjects: Any) -> list[Choice]:
    item = subjects.cards[0]
    key = course_key(item.course.mk, item.course.name, item.program.cycle)
    found = []
    for intent_name, label, intent, topic in SUBJECT_OPTIONS:
        if intent_name in subjects.intents:
            continue
        action = {"typ": "encja", "rodzaj": "przedmiot", "klucz": key, "intencja": intent}
        if topic:
            action["temat"] = topic
        found.append(Choice(label, f"{label} — „{item.course.name}”", action))
    coordinator = item.card.coordinator if item.card is not None else None
    if subjects.intents == ["prowadzący"] and coordinator:
        found = [Choice("Kiedy konsultacje?", f"Kiedy ma konsultacje {coordinator}?",
                        {"typ": "intencja", "intencja": "konsultacje", "osoby": [coordinator]}),
                 Choice("Inne przedmioty tej osoby", f"Jakie przedmioty prowadzi {coordinator}?",
                        {"typ": "intencja", "intencja": "zajecia_osoby", "osoby": [coordinator]})] + found
    return found


def _trim(found: list[Choice]) -> list[Choice]:
    """Najwyżej MAX_SUGGESTIONS; powrót do poprzedniego kierunku (ostatni) zostaje zawsze."""
    if len(found) <= MAX_SUGGESTIONS:
        return found
    last = found[-1].action or {}
    return found[:MAX_SUGGESTIONS - 1] + found[-1:] if last.get("typ") == "podmiot" else found[:MAX_SUGGESTIONS]


def next_actions(resolution: Any, response: Any, profile: Any = None) -> list[Choice]:
    """2–3 podpowiedzi kolejnych pytań z kart odpowiedzi (akcje, bez modelu)."""
    if response.kind != "odpowiedz":
        return []
    state = getattr(resolution, "state", None)
    subject = state.subject if state is not None else None
    act = getattr(resolution, "act", None)
    card = getattr(response, "program", None)
    teachers = getattr(response, "teachers", None)
    subjects = getattr(response, "subjects", None)
    found: list[Choice] = []
    if teachers is not None and len(teachers.people) == 1:
        found = _person_suggestions(teachers, act)
    elif card is not None and card.semester and card.courses:
        found = _plan_suggestions(card, act, state, profile)
    elif subjects is not None and subjects.cards:
        found = _subject_suggestions(subjects)
    back = any(choice.action.get("typ") == "podmiot" for choice in found if choice.action)
    if subject is not None and subject.mode == "self" and state.other_frame is not None and \
            state.other_subject is not None and state.other_subject.mode == "other_person" and not back:
        label = genitive(state.other_subject.label) if state.other_subject.label else "tej osoby"
        found.append(Choice(f"Wróć do kierunku {label}", "Wróć do poprzedniego kierunku",
                            {"typ": "podmiot", "na": "poprzedni"}))
    return _trim(found)
