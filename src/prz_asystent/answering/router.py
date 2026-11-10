"""Rodzaje pytań o dane studiów (nazwy intencji).

Dawny router (przepisywanie pytania na postać kanoniczną przez model) zastąpił interpreter tury
(`dialog/interpret.py`): jedno wywołanie modelu zwraca deltę slotów i intencję, a nie przepisane zdanie, i tylko wtedy,
gdy leksykon nie rozumie całej wiadomości. Nazwy rodzajów zostają te same (rejestr `dialog/intents.py`).
"""

from __future__ import annotations

from typing import Literal

Kind = Literal["program", "plan_semestru", "egzaminy", "przedmiot", "prowadzacy", "przedmioty_osoby", "konsultacje",
               "formularz", "oplata_powtarzanie", "kalkulator_niezdania", "zagadnienia_dyplomowe", "tresci",
               "specjalnosci", "przepisy"]
