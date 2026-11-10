"""Rejestr intencji: wymagane sloty ramy, rodzaj argumentu, droga odpowiedzi. Nazwy jak w `answering/router.Kind`
(rodzaje pytań o dane) oraz „przepisy” i „rozmowa”.

Typ argumentu intencji rozstrzyga rodzaj encji w odwołaniu: „kto prowadzi ten pierwszy” szuka przedmiotu, „kiedy ten
pierwszy ma konsultacje” — osoby.
"""

from __future__ import annotations

from dataclasses import dataclass

from .lexicon import Reading
from .state import Act


@dataclass(frozen=True)
class IntentSpec:
    name: str
    needs: tuple[str, ...]  # sloty ramy
    argument: str | None  # przedmiot | osoba | None
    route: str  # dane | narzedzie | przepisy | rozmowa
    frame_intent: bool  # intencja bez argumentów: powtarzana w nowej ramie („a na 3?”, „a u mnie?”)
    label: str  # „Poprzednie pytanie dotyczyło: …”


REGISTRY: dict[str, IntentSpec] = {spec.name: spec for spec in (
    IntentSpec("plan_semestru", ("kierunek", "wariant", "semestr"), None, "dane", True, "listy zajęć semestru"),
    IntentSpec("egzaminy", ("kierunek", "wariant", "semestr"), None, "dane", True, "egzaminów semestru"),
    IntentSpec("program", ("kierunek", "wariant"), None, "dane", True, "programu studiów (metryczka)"),
    IntentSpec("przedmiot", ("kierunek",), "przedmiot", "dane", False, "karty przedmiotu"),
    IntentSpec("prowadzacy", ("kierunek",), "przedmiot", "dane", False, "prowadzącego przedmiot"),
    IntentSpec("przedmioty_osoby", (), "osoba", "dane", False, "przedmiotów prowadzącego"),
    IntentSpec("konsultacje", (), "osoba", "dane", False, "konsultacji prowadzącego"),
    IntentSpec("formularz", ("wydzial",), None, "dane", False, "formularza do pobrania"),
    IntentSpec("oplata_powtarzanie", ("kierunek", "forma", "rocznik"), "przedmiot", "dane", False,
               "opłaty za powtarzanie"),
    IntentSpec("kalkulator_niezdania", ("kierunek",), "przedmiot", "narzedzie", False, "kalkulatora niezdania"),
    IntentSpec("zagadnienia_dyplomowe", ("kierunek", "stopien"), None, "dane", True, "zagadnień dyplomowych"),
    IntentSpec("tresci", ("kierunek",), None, "narzedzie", False, "treści kształcenia"),
    IntentSpec("specjalnosci", ("kierunek",), None, "narzedzie", True, "porównania specjalności"),
    IntentSpec("przepisy", (), None, "przepisy", False, "przepisów"),
    IntentSpec("rozmowa", (), None, "rozmowa", False, "rozmowy"),
)}
DATA_INTENTS = tuple(name for name, spec in REGISTRY.items() if spec.route in ("dane", "narzedzie"))
SECTIONS = {"zaliczenie": "zaliczenie", "literatura": "literatura", "prowadzący": "prowadzący", "treści": "treści"}


def spec(intent: str | None) -> IntentSpec | None:
    return REGISTRY.get(intent or "")


def argument_of(intent: str | None) -> str | None:
    found = spec(intent)
    return found.argument if found else None


def route_of(intent: str | None) -> str:
    found = spec(intent)
    return found.route if found else "przepisy"


def reading_for(act: Act, text: str, semester: int | None = None) -> Reading:
    """Flagi potoku odpowiedzi dla intencji ze stanu (kontynuacja, przycisk, delta modelu) — bez czytania tekstu.
    `text` zostaje do pokazania i do kart szukających po słowach (formularz, temat)."""
    reading = Reading(text=act.topic if act.intent in ("formularz", "tresci") and act.topic else text, plain=True)
    if act.intent == "formularz" and act.topic:
        reading.text = f"Skąd pobrać wniosek — {act.topic}"  # sprawa z rozmowy („a o IOS?”) jako zapytanie karty
    intent = act.intent
    if intent in ("plan_semestru", "egzaminy"):
        reading.semester_list, reading.semester, reading.candidate = True, semester, True
        reading.exams = intent == "egzaminy" or act.only_exams
    elif intent == "program":
        reading.listing = True
    elif intent == "przedmiot":
        reading.course = True
        reading.subject_intents = [act.topic] if act.topic in SECTIONS else []
    elif intent == "prowadzacy":
        reading.course = reading.who_teaches = reading.who_start = reading.candidate = True
        reading.subject_intents = ["prowadzący"]
    elif intent in ("przedmioty_osoby", "konsultacje"):
        reading.person_courses = reading.candidate = True
        reading.consultations = intent == "konsultacje"
    elif intent == "oplata_powtarzanie":
        reading.fee = reading.fee_amount = reading.candidate = True
    elif intent == "kalkulator_niezdania":
        reading.tool = "kalkulator"
    elif intent == "specjalnosci":
        reading.tool = "specjalnosci"
    elif intent == "tresci":
        reading.tool = "tresci"
    elif intent == "formularz":
        reading.download = reading.candidate = True
    elif intent == "zagadnienia_dyplomowe":
        reading.topics = reading.candidate = True
    return reading
