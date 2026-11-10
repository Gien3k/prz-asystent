"""Odpowiedzi natychmiastowe: pytania czysto o dane z magazynu studiów dostają tekst złożony w kodzie (1–2 zdania
podsumowania i lista), bez analizy pytania i bez odpowiedzi modelu — całą treść niesie karta danych pod odpowiedzią.

Dotyczy pytań prostych (bez dat, lat, porównań i łączenia spraw): lista zajęć semestru, przedmioty prowadzącego
i konsultacje, kto prowadzi przedmiot, zagadnienia na egzamin dyplomowy, formularz do pobrania, opłata za powtarzanie
wyliczona z planu i stawki. Pytania wymagające interpretacji przepisów albo karty przedmiotu pisze model.

Te same szablony są odpowiedzią awaryjną, gdy model nie zdąży w limicie czasu. O tym, czego pytanie dotyczy,
decyduje odczyt tury (`dialog.lexicon.Reading` — flagi), a nie tekst: ten moduł go nie czyta. Początek odpowiedzi
w rozmowie (nawiązanie do zmiany od poprzedniej tury) przychodzi z `dialog.bridge`.
"""

from __future__ import annotations

from collections import Counter
from typing import Any

from . import fees
from .faculty import FormsCard, TopicsCard
from .people import TeachersCard, courses_word, in_term
from .prompt import Source
from .studies import ProgramCard
from .subjects import Subjects

LEVELS = {"pierwszego stopnia": "I st.", "drugiego stopnia": "II st."}
LIST_LIMIT = 6  # tyle pozycji wypisujemy w tekście; dłuższe listy — przykłady i odesłanie do tabeli


def _names(names: list[str]) -> str:
    return "\n".join(f"- {name}" for name in names)


def _head(card: ProgramCard, repeat: bool) -> str:
    """Metryczka programu raz w rozmowie; w kolejnych turach sam semestr."""
    row = card.program
    if repeat:
        return f"{card.semester}. semestr"
    level = LEVELS.get(row.level, row.level)
    return f"{row.name} ({level}, {row.form}, cykl {row.cycle}), {card.semester}. semestr"


def semester_answer(card: ProgramCard, exams: bool = False, repeat: bool = False, own: bool = True,
                    lead: str | None = None, note: str | None = None, who: str | None = None) -> str | None:
    """Lista zajęć semestru: liczba przedmiotów, suma godzin i ECTS, egzaminy; pełna lista jest w tabeli karty.
    `lead`: początek z nawiązaniem do rozmowy (zamiast metryczki), `note`: zdanie o założeniu (semestr domyślny),
    `who`: podmiot zdania („Twój współlokator ma”)."""
    if not card.semester or not card.courses:
        return None
    common = [course for course in card.courses if not course.block]
    complete = card.plan is not None and card.plan.complete
    mine = common if not complete and len(common) < len(card.courses) else card.courses
    exam_names = list(dict.fromkeys(course.name for course in mine if course.assessment == "egzamin"))
    head = lead or _head(card, repeat)
    lead_note = f"\n\n{note}" if note else ""
    if exams:
        if not exam_names:
            return (f"{head}: żaden przedmiot obowiązkowy nie kończy się egzaminem — wszystkie kończą się "
                    f"zaliczeniem.{lead_note}")
        return (f"{head} — egzaminem {'kończą' if len(exam_names) > 1 else 'kończy'} się:\n{_names(exam_names)}\n\n"
                "Pozostałe przedmioty kończą się zaliczeniem (forma zaliczenia każdego jest w tabeli poniżej)."
                + lead_note)
    count = len({course.name for course in mine})
    # O specjalność pytamy przyciskami; „Twoje studia” tylko przy własnym kierunku (cudzych studiów tam nie ma).
    choose = ("Wybierz specjalność przyciskiem poniżej" + (" albo ustaw ją na stałe w „Twoje studia”." if own else
                                                          ", a pokażę jej pełny plan."))
    has = f"{who} " if who else ""
    parts = []
    if complete:
        if who:
            parts.append(f"{head}: {has}{count} {courses_word(count)} — {card.plan.hours} godz. zajęć "
                         f"i {card.plan.ects:g} ECTS.")
        else:
            parts.append(f"{head}: w planie jest {count} {courses_word(count)} — {card.plan.hours} godz. zajęć "
                         f"i {card.plan.ects:g} ECTS.")
    elif common:
        specs = len(card.program.specialities)
        shared = "wspólny" if count == 1 else "wspólne" if courses_word(count) == "przedmioty" else "wspólnych"
        parts.append(f"{head}: {has}{count} {courses_word(count)} {shared} dla wszystkich specjalności (w tabeli "
                     f"poniżej). Reszta zależy od specjalności — kierunek ma ich {specs}. {choose}")
    else:
        parts.append(f"{head}: {'u ' + who.removesuffix(' ma') + ' ' if who else ''}na tym semestrze wszystkie "
                     f"przedmioty zależą od specjalności. {choose}")
    if note:
        parts.append(note)
    if exam_names:
        parts.append(f"Egzaminy ({len(exam_names)}):\n{_names(exam_names)}")
    tail = []
    if card.options:
        tail.append("Są też przedmioty do wyboru (jeden wariant w miejsce pozycji planu).")
    if card.assumed_cycle:
        tail.append(f"Pytanie nie podaje rocznika — to plan cyklu {card.program.cycle}; dla innego rocznika może się "
                    "różnić.")
    if complete:
        tail.append("Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.")
    return "\n\n".join(parts + [" ".join(tail)])


def teachers_answer(card: TeachersCard, consultations: bool = False) -> str | None:
    """Przedmioty osoby (krótka lista albo podsumowanie z przykładami), konsultacje, prowadzący przedmiotu."""
    if card.people and consultations and len(card.people) == 1:
        person = card.people[0]
        count = person.count or len(person.courses)
        if card.consultations:
            lead = f"Konsultacje — {person.full} (z kart przedmiotów KRK):\n" + _names(card.consultations[:3])
        else:
            lead = (f"Karty przedmiotów, które koordynuje {person.full}, nie podają godzin konsultacji — aktualne "
                    "terminy są na stronie katedry albo w USOS.")
        return lead + f"\n\nTa osoba ma w kartach {count} {courses_word(count)} — lista jest w tabeli poniżej."
    if card.people:
        blocks = []
        for person in card.people:
            count = person.count or len(person.courses)
            scope = " ".join(part for part in (in_term(card.term) if card.term else "", card.where or "") if part)
            total = card.totals.get(person.full)
            if not count:
                text = f"{person.full} nie ma {scope or 'w kartach'} przedmiotów w planach studiów."
            elif count <= LIST_LIMIT:
                lines = [f"- {item.name}" + (f" — {'; '.join(item.programmes[:2])}" if item.programmes else "")
                         for item in person.courses]
                text = (f"{person.full} prowadzi{(' ' + scope) if scope else ''} {count} {courses_word(count)} według "
                        "kart przedmiotów KRK:\n" + "\n".join(lines))
            else:
                programmes: Counter[str] = Counter()
                for item in person.courses:
                    for label in item.programmes[:3]:
                        programmes[label.split(" (", 1)[0]] += 1
                where = ", ".join(f"{name} ({number})" for name, number in programmes.most_common(4))
                text = (f"{person.full} prowadzi{(' ' + scope) if scope else ''} {count} {courses_word(count)} według "
                        f"kart przedmiotów KRK" + (f", najwięcej na kierunkach: {where}" if where else "")
                        + ". Na przykład:\n" + _names([item.name for item in person.courses[:5]])
                        + "\n\nPełna lista z kierunkami i semestrami jest w tabeli poniżej.")
            terms = card.in_terms.get(person.full, {})
            if total is not None and (total != count or not card.term) and terms:
                text += (f"\n\nŁącznie w kartach: {total}; " + "; ".join(f"{label}: {number}" for label, number
                                                                        in terms.items()) + ".")
            blocks.append(text)
        if card.consultations and len(card.people) == 1:
            blocks.append("Konsultacje (z kart przedmiotów):\n" + _names(card.consultations[:3]))
        if card.coverage:
            blocks.append("Karty przedmiotów części wydziałów są jeszcze pobierane (" + "; ".join(card.coverage)
                          + " kart), więc lista może być niepełna.")
        return "\n\n".join(blocks)
    if card.courses:
        lines = []
        for course in card.courses:
            people = []
            if course.coordinators:
                people.append("koordynator: " + ", ".join(course.coordinators))
            if course.teachers:
                people.append("prowadzący: " + "; ".join(course.teachers))
            lines.append(f"- {course.name} ({course.programme}) — " + ("; ".join(people) or "karta nie podaje osób"))
        return ("Według kart przedmiotów KRK:\n" + "\n".join(lines) + "\n\nPytanie nie wskazuje kierunku — na Twoim "
                "kierunku mogą to być inne osoby.")
    return None


def borrowed_note(card: Any, own_cycle: str) -> str | None:
    """Zastrzeżenie przy karcie pożyczonej z innego rocznika (strony rocznika pytania nie udało się pobrać)."""
    if card is None or not getattr(card, "borrowed", False):
        return None
    return (f"Według karty rocznika {card.people_cycle} — karty rocznika {own_cycle} nie mam, więc osoby mogą być "
            f"inne; sprawdź ją w KRK (odnośnik przy karcie).")


def subject_teachers_answer(subjects: Subjects, lead: str | None = None) -> str | None:
    """„Kto prowadzi przedmiot X?” z kartą przedmiotu: koordynator i prowadzący z karty (z rocznika pytania)."""
    if subjects.intents != ["prowadzący"] or not subjects.cards or subjects.cards[0].card is None:
        return None
    blocks = []
    for item in subjects.cards:
        card = item.card
        if card is None or not card.coordinator and not card.teachers:
            continue
        lines = ([f"- koordynator: {card.coordinator}"] if card.coordinator else []) + [f"- {line}" for line in
                                                                                        card.teachers[:8]]
        source = (f"według karty przedmiotu KRK (rocznik {card.people_cycle})" if card.borrowed
                  else "według karty przedmiotu KRK")
        text = (f"Przedmiot „{item.course.name}” ({item.program.name}, semestr {item.course.semester}) — {source}:\n"
                + "\n".join(lines))
        if note := borrowed_note(card, item.program.cycle):
            text += f"\n\n{note}"
        blocks.append(text)
    if not blocks:
        return None
    return ((lead + "\n\n") if lead else "") + "\n\n".join(blocks)


def topics_answer(card: TopicsCard) -> str | None:
    if not card.topics:
        return None
    level = f", studia {card.level}" if card.level else ""
    count = len(card.topics)
    few = count % 10 in (2, 3, 4) and count % 100 not in (12, 13, 14)
    return (f"Na egzamin dyplomowy na kierunku {card.programme}{level} {'są' if few else 'jest'} {count} "
            f"{'zagadnienia' if few else 'zagadnień'}. Pełna lista "
            "z podziałem na bloki i linkami do źródeł wydziału jest na karcie poniżej.")


def forms_answer(card: FormsCard) -> str | None:
    if not card.forms:
        return None
    where = f"ze strony {card.faculty}" if card.faculty else "ze stron wydziałów"
    lines = [f"- {form.title} ({form.format})" for form in card.forms[:LIST_LIMIT]]
    word = "Formularz" if len(lines) == 1 else "Formularze"
    if len(card.forms) > len(lines):
        where += f" (pierwsze {len(lines)} z {len(card.forms)})"
    return f"{word} do pobrania {where}:\n" + "\n".join(lines) + "\n\nLinki do plików są na karcie „Formularze” poniżej."


def fee_answer(fee: fees.FeeCase, listed: list[Source]) -> tuple[str, list[int]] | None:
    """Wyliczenie opłaty za powtarzanie i numery przepisów z listy (zasada, stawki, decyzja dziekana)."""
    if not fee.expected or not fee.rate:
        return None
    lines = fees.calculation(fee) or [f"{fee.asked_hours} godz. × {fee.rate:g} zł = {fee.expected[0]} zł"]
    table = next((s.number for s in listed if fee.rates is not None
                  and s.hit.entry.provision == fee.rates.entry.provision), 0)
    rule = next((s.number for s in listed if s.hit.entry.work == "zasady-oplat" and s.hit.entry.unit == "§16"), 0)
    dean = next((s.number for s in listed if s.hit.entry.work == "zasady-oplat" and s.hit.entry.unit == "§18a/ust1"), 0)

    def ref(number: int) -> str:
        return f" [{number}]" if number else ""

    text = ("Opłata za powtarzanie zajęć:\n" + _names(lines) + f"\n\nZasada: liczba godzin powtarzanych zajęć × stawka "
            f"godzinowa{ref(rule)}. Stawka dla cyklu {fee.cycle}: {fee.rate:g} zł za godzinę{ref(table)}. Wysokość "
            f"indywidualnej opłaty określa dziekan{ref(dean)}; opłata nie zależy od punktów ECTS.")
    return text, [number for number in (rule, table, dean) if number]


def fallback(card: ProgramCard | None, teachers: TeachersCard | None, subjects: Subjects | None,
             forms: FormsCard | None, topics: TopicsCard | None, reading: Any = None, repeat: bool = False,
             own: bool = True, lead: str | None = None, note: str | None = None, who: str | None = None) -> str | None:
    """Tekst z danych kart (bez opłaty — ta potrzebuje numerów przepisów): odpowiedź natychmiastowa albo awaryjna."""
    if teachers is not None and (text := teachers_answer(teachers, bool(getattr(reading, "consultations", False)))):
        return text
    if card is not None and (text := semester_answer(card, bool(getattr(reading, "exams", False)), repeat, own, lead,
                                                     note, who)):
        return text
    if subjects is not None and (text := subject_teachers_answer(subjects)):
        return text
    if topics is not None and (text := topics_answer(topics)):
        return text
    if forms is not None and (text := forms_answer(forms)):
        return text
    return None


def instant(reading: Any, card: ProgramCard | None, teachers: TeachersCard | None, subjects: Subjects | None,
            forms: FormsCard | None, topics: TopicsCard | None, repeat: bool = False, own: bool = True,
            lead: str | None = None, note: str | None = None, who: str | None = None,
            reference: str | None = None) -> str | None:
    """Odpowiedź natychmiastowa dla pytania prostego; None — pytanie pisze model."""
    if teachers is not None:
        text = teachers_answer(teachers, reading.consultations)
        return f"{lead}\n\n{text}" if lead and text and not card else text
    if card is not None and card.semester and reading.semester_list:
        return semester_answer(card, reading.exams, repeat, own, lead, note, who)
    if subjects is not None:
        return subject_teachers_answer(subjects, reference)
    if topics is not None and reading.topics:
        return topics_answer(topics)
    if forms is not None and reading.download:
        return forms_answer(forms)
    return None
