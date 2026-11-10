"""Przełączniki nad tabelą i podpowiedzi „Zapytaj dalej”: każda niesie akcję na stanie (zasada Z7), którą resolver
wykonuje bez modelu. Napis to pełny zwrot z szablonu — nigdy wycinek pytania.
"""

from __future__ import annotations

from typing import Any

from ..answering.clarify import Choice
from .lexicon import genitive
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


def next_actions(resolution: Any, response: Any, profile: Any = None) -> list[Choice]:
    """2–3 podpowiedzi kolejnych pytań z kart odpowiedzi (akcje, bez modelu)."""
    if response.kind != "odpowiedz":
        return []
    state = getattr(resolution, "state", None)
    subject = state.subject if state is not None else None
    act = getattr(resolution, "act", None)
    found: list[Choice] = []
    card = getattr(response, "program", None)
    teachers = getattr(response, "teachers", None)
    subjects = getattr(response, "subjects", None)
    if teachers is not None and len(teachers.people) == 1:
        person = teachers.people[0].full
        term = teachers.term or ""
        if "zimowy" not in term:
            found.append(Choice("W tym semestrze", f"Jakie przedmioty prowadzi {person} w tym semestrze?",
                                {"typ": "intencja", "intencja": "przedmioty_osoby", "osoby": [person], "okres": "teraz"}))
        if "letni" not in term:
            found.append(Choice("W semestrze letnim", f"Jakie przedmioty prowadzi {person} w semestrze letnim?",
                                {"typ": "intencja", "intencja": "przedmioty_osoby", "osoby": [person],
                                 "okres": "letni"}))
        if act is None or act.intent != "konsultacje":
            found.append(Choice("Kiedy konsultacje?", f"Kiedy ma konsultacje {person}?",
                                {"typ": "intencja", "intencja": "konsultacje", "osoby": [person]}))
    elif card is not None and card.semester and card.courses:
        number = card.semester
        exams_only = act is not None and (act.intent == "egzaminy" or act.only_exams)
        limit = card.program.plan_semesters or card.program.semesters or 0
        where = " tego kierunku" if subject is not None and subject.mode != "self" else ""
        if exams_only:
            found.append(Choice(f"Cały plan {number}. semestru", f"Cały plan {number}. semestru",
                                {"typ": "intencja", "intencja": "plan_semestru"}))
            exams = [course for course in card.courses if course.assessment == "egzamin" and not course.block]
            if exams:
                first = exams[0]
                found.append(Choice(f"Kto prowadzi „{first.name}”?", f"Kto prowadzi „{first.name}”?",
                                    {"typ": "encja", "rodzaj": "przedmiot", "intencja": "prowadzacy",
                                     "klucz": course_key(first.mk, first.name, card.program.cycle)}))
            found.append(Choice("Ile zapłacę, jeśli nie zdam?", "Ile zapłacę, jeśli nie zdam?",
                                {"typ": "intencja", "intencja": "kalkulator_niezdania"}))
        else:
            found.append(Choice(f"Tylko egzaminy na {number}. semestrze", f"Tylko egzaminy na {number}. semestrze",
                                {"typ": "intencja", "intencja": "egzaminy"}))
            if number < limit:
                found.append(Choice(f"{number + 1}. semestr{where}", f"{number + 1}. semestr{where}",
                                    {"typ": "sloty", "ustaw": {"semestr": number + 1}}))
            elif number > 1:
                found.append(Choice(f"{number - 1}. semestr{where}", f"{number - 1}. semestr{where}",
                                    {"typ": "sloty", "ustaw": {"semestr": number - 1}}))
        if subject is not None and subject.mode != "self" and profile is not None:
            found.append(Choice("Wróć do mojego kierunku", "Wróć do mojego kierunku", {"typ": "podmiot", "na": "self"}))
        elif subject is not None and subject.mode == "self" and state.other_frame is not None and \
                not state.other_frame.empty and state.other_subject is not None and state.other_subject.mode != "self":
            label = state.other_subject.label
            found.append(Choice(f"Wróć do kierunku {genitive(label)}" if label else "Wróć do poprzedniego kierunku",
                                "Wróć do poprzedniego kierunku", {"typ": "podmiot", "na": "poprzedni"}))
    elif subjects is not None and subjects.cards:
        item = subjects.cards[0]
        key = course_key(item.course.mk, item.course.name, item.program.cycle)
        name = item.course.name
        options = (("zaliczenie", "Jak zaliczyć?", "przedmiot", "zaliczenie"),
                   ("literatura", "Literatura do przedmiotu", "przedmiot", "literatura"),
                   ("prowadzący", "Kto prowadzi?", "prowadzacy", None),
                   ("opłata", "Opłata za powtarzanie", "oplata_powtarzanie", None))
        for intent_name, label, intent, topic in options:
            if intent_name in subjects.intents:
                continue
            action = {"typ": "encja", "rodzaj": "przedmiot", "klucz": key, "intencja": intent}
            if topic:
                action["temat"] = topic
            found.append(Choice(label, f"{label} — „{name}”", action))
        coordinator = item.card.coordinator if item.card is not None else None
        if subjects.intents == ["prowadzący"] and coordinator:
            found = [Choice("Kiedy konsultacje?", f"Kiedy ma konsultacje {coordinator}?",
                            {"typ": "intencja", "intencja": "konsultacje", "osoby": [coordinator]}),
                     Choice("Inne przedmioty tej osoby", f"Jakie przedmioty prowadzi {coordinator}?",
                            {"typ": "intencja", "intencja": "przedmioty_osoby", "osoby": [coordinator]})] + found
    if subject is not None and subject.mode == "self" and state is not None and state.other_frame is not None and \
            state.other_subject is not None and state.other_subject.mode == "other_person" and \
            not any(choice.action.get("typ") == "podmiot" for choice in found if choice.action):
        label = genitive(state.other_subject.label) if state.other_subject.label else "tej osoby"
        found.append(Choice(f"Wróć do kierunku {label}", "Wróć do poprzedniego kierunku",
                            {"typ": "podmiot", "na": "poprzedni"}))
    return found[:MAX_SUGGESTIONS] if len(found) <= MAX_SUGGESTIONS else found[:MAX_SUGGESTIONS - 1] + found[-1:] \
        if found[-1].action and found[-1].action.get("typ") == "podmiot" else found[:MAX_SUGGESTIONS]
