"""Dwuznaczna kontynuacja (reports/plan-prawdziwe-ai.md, 5.3: „przyjęte znaczenie … ma przycisk drugiej
interpretacji”): po zajęciach prowadzącego krótkie „a u mojego współlokatora na mechanice?” to albo zajęcia tej osoby
na tym kierunku, albo plan zajęć współlokatora. Rozstrzyga osoba — dopytanie z dwiema akcjami na stanie.

Rozpoznanie na polach zadania i stanie (bez czytania wiadomości): poprzednia operacja o osobie z jedną osobą, jedyne
zadanie to operacja o programie innej osoby z samym kierunkiem — bez semestru, stopnia, formy, rocznika i okresu
(wtedy prośba o plan jest wyraźna: „jakie zajęcia ma … na 2 semestrze”).
"""

from __future__ import annotations

from ..answering.clarify import Choice, Clarification
from .jezyk import genitive, person
from .linker import Pewne
from .operacje import Wynik, operacja
from .plan import ZadanieU
from .rozumienie import Zadanie
from .state import ConversationState, Frame, Subject
from .ugruntowanie import Kontekst

DETAILS = ("semestr", "semestr_zmiana", "rok", "okres", "stopien", "forma", "rocznik", "przedmiot", "osoba")


def zapytaj(state: ConversationState, tasks: list[Zadanie], kx: Kontekst) -> tuple[ZadanieU, Wynik] | None:
    """(zadanie, wynik dopytania) przy dwuznacznej kontynuacji, inaczej None."""
    last = state.last_act
    if len(tasks) != 1 or last is None or len(last.people) != 1 or operacja(last.intent).rodzaj != "osoba":
        return None
    t = tasks[0]
    if t.czyje != "inna_osoba" or operacja(t.co).rodzaj != "program" or not t.kierunek or any(
            getattr(t, name) for name in DETAILS):
        return None
    found = kx.linker.kierunki(t.kierunek)
    if not isinstance(found, Pewne):
        return None
    programme, teacher = found.nazwy[0], last.people[0]
    label, gender = person(t.kto)
    who = label or "ta osoba"
    choices = [
        Choice(f"{teacher} na kierunku {programme}", f"Jakie przedmioty prowadzi {teacher} na kierunku {programme}?",
               {"typ": "intencja", "intencja": last.intent, "osoby": [teacher], "gdzie": programme}),
        Choice(f"Plan zajęć — {who} ({programme})", f"Plan zajęć: {who}, {programme}",
               {"typ": "sloty", "intencja": t.co, "ustaw": {"kierunek": programme},
                "podmiot": {"na": "other_person", "etykieta": who, "rodzaj": gender}}),
    ]
    whose = genitive(who) if label else "tej osoby"
    text = (f"Chodzi o zajęcia, które {teacher} prowadzi na kierunku {programme}, czy o plan zajęć {whose}? "
            "Wybierz przyciskiem poniżej.")
    z = ZadanieU(t.co, Frame(), Subject("other_person", who, gender), wzmianka=t.kierunek)
    return z, Wynik(t.co, "dopytanie", dopytanie=Clarification(text, choices, "intencja"), zadanie=z)
