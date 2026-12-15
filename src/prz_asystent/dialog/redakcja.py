"""Redakcja odpowiedzi (reports/plan-prawdziwe-ai.md, 7.1): kompozytor składa tekst z wyników operacji — jedna
część na wynik, w kolejności zadań; pierwsze zdanie odpowiada wprost. Szablony per operacja i status (`ok`, `brak`,
`dopytanie`), warianty wybierane numerem tury (bez losowości — testy są powtarzalne). Założenie jest nazwane raz.

Treść tylko z kart i faktów wyników. W tekście nie ma nazw plików, podkreślników ani nazw pól. Akty rozmowy
(powitanie, podziękowanie, pytanie o asystenta, korekta, wiadomość niejasna) mają własne teksty z danymi konta.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from ..answering.clarify import Choice
from ..answering.faculty import FormsCard, TopicsCard
from ..answering.people import TeachersCard, in_term
from ..answering.studies import ProgramCard
from ..answering.subjects import Subjects
from . import jezyk
from .operacje import Wynik
from .plan import ZadanieU
from .state import ConversationState, Frame, Subject

LIST_LIMIT = 6  # tyle pozycji wypisujemy w tekście; dłuższe listy — przykłady i odesłanie do tabeli
ORDINALS = {1: "Pierwszy", 2: "Drugi", 3: "Trzeci", 4: "Czwarty", 5: "Piąty", 6: "Szósty", 7: "Siódmy", 8: "Ósmy",
            9: "Dziewiąty", 10: "Dziesiąty"}
COUNTS = {2: "Dwie", 3: "Trzy", 4: "Cztery", 5: "Pięć"}
CONNECTORS = ("A ", "Do tego ", "Jeszcze ")


@dataclass
class Kontekst:
    """Co redakcja wie o turze: stan przed turą, numer tury, konto, magazyn (skróty wydziałów)."""

    przed: ConversationState
    tura: int = 0
    konto: Frame | None = None
    store: Any = None
    extra: dict[str, Any] = field(default_factory=dict)


def _pick(options: list[str], turn: int) -> str:
    return options[turn % len(options)]


def _names(names: list[str]) -> str:
    return "\n".join(f"- {name}" for name in names)


def who(subject: Subject, capital: bool = False) -> str:
    """„Twój współlokator”, „Twoja koleżanka”, „ta osoba”."""
    if subject.mode != "other_person" or not subject.label or subject.label == "ta osoba":
        text = "ta osoba"
    else:
        text = f"{'Twoja' if subject.gender == 'f' else 'Twój'} {subject.label}"
    return text[0].upper() + text[1:] if capital else text


def _faculty(row: Any, store: Any) -> str | None:
    return (getattr(store, "faculty_of", {}) or {}).get(row.code) if store is not None and row.code else None


def _metric(row: Any, faculty: str | None = None) -> str:
    place = f"{faculty}, " if faculty else ""
    return f"{place}{jezyk.level_short(row.level)}, {row.form}"


# --- plan i egzaminy

def semester_lead(ctx: Kontekst, z: ZadanieU, card: ProgramCard) -> tuple[str | None, str | None]:
    """(początek odpowiedzi o liście semestru, zdanie o założeniu) — None: początek jak w pytaniu bez rozmowy."""
    before = ctx.przed
    note = next((item.powod for item in z.zalozenia if item.slot == "semestr"), None)
    subject_changed = before.subject != z.podmiot and not (
        before.subject.mode == z.podmiot.mode == "other_person" and z.podmiot.label in (None, before.subject.label))
    if before.turn == 0 and not subject_changed and not note:
        return None, None
    row = card.program
    faculty = _faculty(row, ctx.store)
    number = card.semester
    turn = ctx.tura
    if before.subject.mode != "self" and z.podmiot.mode == "self":
        return _pick([f"Wracając do Twojego kierunku ({row.name}) — w {number}. semestrze",
                      f"Wracając do Twojego kierunku ({row.name}) — na {number}. semestrze"], turn), note
    if before.frame.programme != row.name or subject_changed or before.frame.empty:
        return f"{row.name} ({_metric(row, faculty)}), {number}. semestr", note
    changed = {slot for slot in ("level", "form", "cycle", "semester")
               if before.frame.get(slot) != {"level": row.level, "form": row.form, "cycle": row.cycle,
                                             "semester": number}[slot]}
    if "cycle" in changed and (before.frame.cycle is None or card.assumed_cycle) and \
            before.frame.origin.get("cycle") in ("wyliczony", None):
        changed.discard("cycle")  # rocznik wyliczony od nowa dla nowego semestru — ten sam albo pierwszy raz
    if changed == {"semester"}:
        return _pick([f"Na {number}. semestrze tego kierunku ({row.name}, {jezyk.level_short(row.level)})",
                      f"W {number}. semestrze ({row.name}, {jezyk.level_short(row.level)})"], turn), note
    if changed == {"form"}:
        return _pick([f"Na studiach {row.form} ten sam semestr ({number}.)", f"Studia {row.form}, {number}. semestr"],
                     turn), note
    if changed == {"cycle"}:
        return f"Rocznik {row.cycle}, {number}. semestr", note
    if not changed:
        return f"{number}. semestr", note
    return f"{row.name} ({_metric(row, faculty)}), {number}. semestr", note


def has(subject: Subject) -> str:
    """Podmiot zdania: „masz”, „Twój współlokator ma”, „w planie jest”."""
    if subject.mode == "self":
        return "masz"
    if subject.mode == "other_person":
        return f"{who(subject)} ma"
    return "w planie jest"


def _head(card: ProgramCard, repeat: bool) -> str:
    row = card.program
    if repeat:
        return f"{card.semester}. semestr"
    return f"{row.name} ({jezyk.level_short(row.level)}, {row.form}, cykl {row.cycle}), {card.semester}. semestr"


def _exams_text(head: str, exam_names: list[str], note: str | None) -> str:
    lead_note = f"\n\n{note}" if note else ""
    if not exam_names:
        return f"{head}: żaden przedmiot obowiązkowy nie kończy się egzaminem — wszystkie kończą się zaliczeniem.{lead_note}"
    return (f"{head} — egzaminem {'kończą' if len(exam_names) > 1 else 'kończy'} się:\n{_names(exam_names)}\n\n"
            "Pozostałe przedmioty kończą się zaliczeniem (forma zaliczenia każdego jest w tabeli poniżej)." + lead_note)


def _semester_head(card: ProgramCard, head: str, count: int, common: list[Any], own: bool, whom: str | None) -> str:
    """Pierwsze zdanie: pełny plan z sumami albo część wspólna specjalności (reszta po wyborze specjalności)."""
    choose = ("Wybierz specjalność przyciskiem poniżej" + (" albo ustaw ją na stałe w „Twoje studia”." if own else
                                                          ", a pokażę jej pełny plan."))
    word = jezyk.courses_word(count)
    if card.plan is not None and card.plan.complete:
        holder = whom or "w planie jest"
        return f"{head}: {holder} {count} {word} — {card.plan.hours} godz. zajęć i {card.plan.ects:g} ECTS."
    if common:
        specs = len(card.program.specialities)
        shared = "wspólny" if count == 1 else "wspólne" if word == "przedmioty" else "wspólnych"
        holder = f"{whom} " if whom else ""
        return (f"{head}: {holder}{count} {word} {shared} dla wszystkich specjalności (w tabeli poniżej). Reszta "
                f"zależy od specjalności — kierunek ma ich {specs}. {choose}")
    holder = f"u {whom.removesuffix(' ma')} " if whom else ""
    return f"{head}: {holder}na tym semestrze wszystkie przedmioty zależą od specjalności. {choose}"


def semester_answer(card: ProgramCard, exams: bool = False, repeat: bool = False, own: bool = True,
                    lead: str | None = None, note: str | None = None, whom: str | None = None) -> str | None:
    """Lista zajęć semestru: liczba przedmiotów, suma godzin i ECTS, egzaminy; pełna lista jest w tabeli karty."""
    if not card.semester or not card.courses:
        return None
    common = [course for course in card.courses if not course.block]
    complete = card.plan is not None and card.plan.complete
    mine = common if not complete and len(common) < len(card.courses) else card.courses
    exam_names = list(dict.fromkeys(course.name for course in mine if course.assessment == "egzamin"))
    head = lead or _head(card, repeat)
    if exams:
        return _exams_text(head, exam_names, note)
    count = len({course.name for course in mine})
    parts = [_semester_head(card, head, count, common, own, whom)]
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
    return "\n\n".join(parts + [" ".join(tail)]).strip()


def _plan(result: Wynik, z: ZadanieU, ctx: Kontekst) -> str | None:
    card = result.karty.program
    lead, note = semester_lead(ctx, z, card)
    whom = has(z.podmiot) if lead and z.podmiot.mode == "other_person" else None
    repeat = ctx.przed.turn > 0 and ctx.przed.frame.programme == card.program.name
    return semester_answer(card, result.co == "egzaminy", repeat, own=z.podmiot.mode == "self", lead=lead,
                           note=note, whom=whom)


def _program(result: Wynik, z: ZadanieU, ctx: Kontekst) -> str:
    row = result.karty.program.program
    facts = [f"{row.semesters} semestrów" if row.semesters else "", f"{row.ects:g} ECTS" if row.ects else "",
             f"{row.hours} godzin zajęć" if row.hours else "", f"tytuł zawodowy: {row.title}" if row.title else ""]
    if row.practice_hours:
        facts.append(f"praktyka zawodowa: {row.practice_hours} godz." + (f" (semestr {row.practice_semester})"
                                                                           if row.practice_semester else ""))
    text = (f"{row.name} ({_metric(row, _faculty(row, ctx.store))}, cykl {row.cycle}): "
            + ", ".join(fact for fact in facts if fact) + ".")
    if result.karty.program.assumed_cycle:
        text += f" To program cyklu {row.cycle} — dla innego rocznika może się różnić."
    return text + " Szczegóły programu są w tabeli „Program studiów” poniżej."


# --- przedmioty i prowadzący

def borrowed_note(card: Any, own_cycle: str) -> str | None:
    if card is None or not getattr(card, "borrowed", False):
        return None
    return (f"Według karty rocznika {card.people_cycle} — karty rocznika {own_cycle} nie mam, więc osoby mogą być "
            f"inne; sprawdź ją w KRK (odnośnik przy karcie).")


def subject_teachers_answer(subjects: Subjects, lead: str | None = None) -> str | None:
    """„Kto prowadzi przedmiot X?”: koordynator i prowadzący z karty (z rocznika pytania); przedmiot bez karty KRK
    (lektoraty, przedmioty do wyboru bez wskazanego wariantu) — wprost, że karty z prowadzącymi nie ma."""
    if not subjects.cards:
        return None
    if all(item.card is None for item in subjects.cards):
        names = ", ".join(f"„{item.course.name}” (semestr {item.course.semester})" for item in subjects.cards)
        text = (f"Przedmiot {names} nie ma w KRK karty z koordynatorem ani prowadzącymi, więc nie podam osoby — "
                "prowadzącego wskaże plan zajęć w USOS albo dziekanat.")
        return ((lead + "\n\n") if lead else "") + text
    blocks = []
    programmes = {item.program.name for item in subjects.cards}
    for item in subjects.cards:
        card = item.card
        if card is None or not card.coordinator and not card.teachers:
            continue
        lines = ([f"- koordynator: {card.coordinator}"] if card.coordinator else []) + [f"- {line}" for line in
                                                                                        card.teachers[:8]]
        source = (f"według karty przedmiotu KRK (rocznik {card.people_cycle})" if card.borrowed
                  else "według karty przedmiotu KRK")
        where = f"{item.program.name}, {jezyk.level_short(item.program.level)}" if len(programmes) > 1 else \
            item.program.name
        text = (f"Przedmiot „{item.course.name}” ({where}, semestr {item.course.semester}) — {source}:\n"
                + "\n".join(lines))
        if note := borrowed_note(card, item.program.cycle):
            text += f"\n\n{note}"
        blocks.append(text)
    if not blocks:
        return None
    return ((lead + "\n\n") if lead else "") + "\n\n".join(blocks)


def reference_lead(z: ZadanieU) -> str | None:
    """„Pierwszy na liście to „…”.” — encja z odwołania porządkowego, żeby pomyłka była widoczna."""
    if not z.pozycje or not z.odwolanie:
        return None
    entities = z.odwolanie
    if len(entities) > 1:
        names = " i ".join(f"„{entity.label or entity.key}”" for entity in entities[:4])
        return f"{COUNTS.get(len(entities), str(len(entities)))} pozycje z listy to {names}."
    entity = entities[0]
    ordinal = ORDINALS.get(entity.position, f"{entity.position}.")
    return f"{ordinal} na liście to „{entity.label or entity.key}”."


def _who_teaches(result: Wynik, z: ZadanieU, ctx: Kontekst) -> str | None:
    subjects = result.karty.subjects
    programmes = sorted({item.program.name for item in subjects.cards})
    lead = reference_lead(z)
    if len(programmes) > 1 and z.zakres is not None:
        intro = (f"„{z.wzmianka}” — {z.zakres.opis}: " if z.wzmianka else "") + \
                f"pasujące przedmioty są na {len(programmes)} kierunkach ({', '.join(programmes)})."
        lead = intro[0].upper() + intro[1:] if not lead else f"{lead} {intro}"
    text = subject_teachers_answer(subjects, lead)
    if text and (assumed := [item.powod for item in result.zalozenia if item.slot == "znaczenie"]):
        text = f"{assumed[0]}\n\n{text}"
    return text


def _subject(result: Wynik, z: ZadanieU, ctx: Kontekst) -> str | None:
    if result.tekst:
        lead = reference_lead(z)
        return f"{lead}\n\n{result.tekst}" if lead else result.tekst
    lines = []
    for item in result.karty.subjects.cards:
        course = item.course
        parts = [f"{course.semester}. semestr", f"{course.ects:g} ECTS" if course.ects else "",
                 course.assessment or "", f"{course.hours} godz." if course.hours else ""]
        coordinator = item.card.coordinator if item.card is not None and item.card.coordinator else None
        lines.append(f"„{course.name}” ({item.program.name}): " + ", ".join(part for part in parts if part)
                     + (f"; koordynator: {coordinator}" if coordinator else "") + ".")
    lead = reference_lead(z)
    text = "\n".join(lines) + "\n\nSzczegóły (zaliczenie, literatura, treści) są na karcie przedmiotu poniżej."
    return f"{lead}\n\n{text}" if lead else text


def _consultations_text(card: TeachersCard) -> str:
    person = card.people[0]
    count = person.count or len(person.courses)
    if card.consultations:
        lead = f"Konsultacje — {person.full} (z kart przedmiotów KRK):\n" + _names(card.consultations[:3])
    else:
        lead = (f"Karty przedmiotów, które koordynuje {person.full}, nie podają godzin konsultacji — aktualne "
                "terminy są na stronie katedry albo w USOS.")
    return lead + f"\n\nTa osoba ma w kartach {count} {jezyk.courses_word(count)} — lista jest w tabeli poniżej."


def _person_text(card: TeachersCard, person: Any) -> str:
    """Przedmioty jednej osoby: krótka lista albo podsumowanie z kierunkami i przykładami; liczby w okresach."""
    count = person.count or len(person.courses)
    scope = " ".join(part for part in (in_term(card.term) if card.term else "", card.where or "") if part)
    teaches = (f"{person.full} prowadzi{(' ' + scope) if scope else ''} {count} {jezyk.courses_word(count)} "
               "według kart przedmiotów KRK")
    if not count:
        text = f"{person.full} nie ma {scope or 'w kartach'} przedmiotów w planach studiów."
    elif count <= LIST_LIMIT:
        lines = [f"- {item.name}" + (f" — {'; '.join(item.programmes[:2])}" if item.programmes else "")
                 for item in person.courses]
        text = f"{teaches}:\n" + "\n".join(lines)
    else:
        programmes: Counter[str] = Counter(label.partition(" (")[0] for item in person.courses
                                           for label in item.programmes[:3])
        where = ", ".join(f"{name} ({number})" for name, number in programmes.most_common(4))
        text = (teaches + (f", najwięcej na kierunkach: {where}" if where else "") + ". Na przykład:\n"
                + _names([item.name for item in person.courses[:5]])
                + "\n\nPełna lista z kierunkami i semestrami jest w tabeli poniżej.")
    total = card.totals.get(person.full)
    terms = card.in_terms.get(person.full, {})
    if total is not None and (total != count or not card.term) and terms:
        text += f"\n\nŁącznie w kartach: {total}; " + "; ".join(f"{label}: {number}" for label, number
                                                              in terms.items()) + "."
    return text


def teachers_answer(card: TeachersCard, consultations: bool = False) -> str | None:
    """Przedmioty osoby (krótka lista albo podsumowanie z przykładami), konsultacje, prowadzący przedmiotu."""
    if card.people and consultations and len(card.people) == 1:
        return _consultations_text(card)
    if not card.people:
        return None
    blocks = [_person_text(card, person) for person in card.people]
    if card.consultations and len(card.people) == 1:
        blocks.append("Konsultacje (z kart przedmiotów):\n" + _names(card.consultations[:3]))
    if card.coverage:
        blocks.append("Karty przedmiotów części wydziałów są jeszcze pobierane (" + "; ".join(card.coverage)
                      + " kart), więc lista może być niepełna.")
    return "\n\n".join(blocks)


def _people(result: Wynik, z: ZadanieU, ctx: Kontekst) -> str | None:
    text = teachers_answer(result.karty.teachers, consultations=result.co == "konsultacje")
    lead = reference_lead(z)
    if text and (assumed := [item.powod for item in result.zalozenia if item.slot == "znaczenie"]):
        text = f"{assumed[0]} {text}"
    return f"{lead}\n\n{text}" if lead and text else text


# --- formularze, zagadnienia, narzędzia

def forms_answer(card: FormsCard) -> str | None:
    if not card.forms:
        return None
    where = f"ze strony {card.faculty}" if card.faculty else "ze stron wydziałów"
    lines = [f"- {form.shown} ({jezyk.format_name(form.format)})" for form in card.forms[:LIST_LIMIT]]
    word = "Formularz" if len(lines) == 1 else "Formularze"
    if len(card.forms) > len(lines):
        where += f" (pierwsze {len(lines)} z {len(card.forms)})"
    return f"{word} do pobrania {where}:\n" + "\n".join(lines) + "\n\nLinki do plików są na karcie „Formularze” poniżej."


def topics_answer(card: TopicsCard) -> str | None:
    if not card.topics:
        return None
    level = f", studia {card.level}" if card.level else ""
    count = len(card.topics)
    few = count % 10 in (2, 3, 4) and count % 100 not in (12, 13, 14)
    return (f"Na egzamin dyplomowy na kierunku {card.programme}{level} {'są' if few else 'jest'} {count} "
            f"{'zagadnienia' if few else 'zagadnień'}. Pełna lista z podziałem na bloki i linkami do źródeł wydziału "
            "jest na karcie poniżej.")


def _forms(result: Wynik, z: ZadanieU, ctx: Kontekst) -> str | None:
    return forms_answer(result.karty.forms)


def _topics(result: Wynik, z: ZadanieU, ctx: Kontekst) -> str | None:
    return topics_answer(result.karty.topics)


def _text(result: Wynik, z: ZadanieU, ctx: Kontekst) -> str | None:
    lead = reference_lead(z)
    return f"{lead}\n\n{result.tekst}" if lead and result.tekst else result.tekst


SZABLONY = {"plan": _plan, "egzaminy": _plan, "program": _program, "przedmiot": _subject,
            "kto_prowadzi": _who_teaches, "zajecia_osoby": _people, "konsultacje": _people, "formularz": _forms,
            "zagadnienia": _topics, "oplata": _text, "kalkulator": _text, "gdzie_temat": _text,
            "specjalnosci": _text, "przepisy": _text}


def missing_text(result: Wynik) -> str:
    """„Nie znalazłem przedmiotu „…” na …. Najbliższe: …” albo powód z czasu."""
    info = result.brak
    if info is None:
        return "Nie znalazłem danych dla tej prośby."
    if info.kiedy and info.nazwa:
        text = (f"{info.kiedy[0].upper() + info.kiedy[1:]} przedmiotu „{info.nazwa}” na tych studiach nie było — "
                f"{info.powod}.")
        if info.dostepne:
            text += (f" Jest {'rocznik' if len(info.dostepne) == 1 else 'też'} {', '.join(info.dostepne)}"
                     + (f": {info.dodatkowo}" if info.dodatkowo else "") + " (karta pod przyciskiem poniżej).")
        if info.karta:
            text += f" Poniżej karta z rocznika {info.karta} (edycja, którą masz w planie)."
        return text
    if info.powod:
        return info.powod[0].upper() + info.powod[1:] + "."
    text = f"Nie znalazłem {info.czego}" + (f" ({info.gdzie})" if info.gdzie else "") + "."
    if info.najblizsze:
        text += " Najbliższe: " + ", ".join(f"„{name}”" for name in info.najblizsze) + "."
    return text


def compose(results: list[Wynik], ctx: Kontekst) -> str:
    """Tekst odpowiedzi z wyników: jedna część na wynik, w kolejności zadań."""
    parts = []
    for result in results:
        z = result.zadanie
        if result.status == "dopytanie":
            text = result.dopytanie.text if result.dopytanie is not None else "Doprecyzuj, proszę, o co chodzi."
        elif result.status == "brak":
            text = result.tekst if result.odpowiedz is not None and result.tekst else missing_text(result)
        else:
            text = SZABLONY[result.co](result, z, ctx) or missing_text(result)
        if text:
            parts.append(text)
    return "\n\n".join(parts)


# --- akty rozmowy

def account_line(frame: Frame | None, store: Any = None) -> str | None:
    if frame is None or frame.empty:
        return None
    semester = f"na {frame.semester}. semestrze " if frame.semester else "na "
    return (f"Jesteś {semester}kierunku {frame.programme} ({jezyk.level_short(frame.level)}, {frame.form}"
            + (f", rocznik {frame.cycle}" if frame.cycle else "") + ").")


def greeting(ctx: Kontekst) -> tuple[str, list[Choice]]:
    line = account_line(ctx.konto, ctx.store)
    if line:
        text = (f"Cześć! {line} W czym mogę pomóc? Mogę pokazać plan semestru, prowadzących i ich konsultacje, "
                "formularze dziekanatu albo odpowiedzieć na pytanie o przepisy.")
        choices = [Choice("Mój plan na ten semestr", "Mój plan na ten semestr",
                          {"typ": "intencja", "intencja": "plan"}),
                   Choice("Z czego mam egzaminy?", "Z czego mam egzaminy?", {"typ": "intencja", "intencja": "egzaminy"}),
                   Choice("Zagadnienia na obronę", "Zagadnienia na egzamin dyplomowy",
                          {"typ": "intencja", "intencja": "zagadnienia"})]
        return text, choices
    return ("Cześć! Pomogę w sprawach studiów na Politechnice Rzeszowskiej: plany studiów i prowadzący, formularze "
            "dziekanatu, regulaminy i inne przepisy. O co chcesz zapytać?"), []


ACT_TEXTS = {
    "podziekowanie": "Nie ma sprawy. Jeśli chcesz, pytaj dalej — o plan innego semestru, prowadzących, formularze albo "
                     "przepisy.",
    "o_asystencie": ("Jestem asystentem studentów Politechniki Rzeszowskiej. Znam plany studiów wszystkich kierunków, "
                     "karty przedmiotów i prowadzących (KRK), konsultacje, zagadnienia na egzamin dyplomowy, formularze "
                     "ze stron wydziałów oraz regulaminy, zarządzenia i ustawę — przy przepisach podaję cytaty."),
    "korekta": "Przepraszam, cofam ostatnią odpowiedź. Napisz, proszę, o co chodziło — innymi słowami albo dokładniej.",
    "niejasne": "Nie mam pewności, o co chodzi. Napisz, proszę, dokładniej — na przykład o plan semestru, prowadzącego "
                "przedmiot, formularz albo przepis.",
    "niezrozumiale": "Nie udało mi się teraz zrozumieć wiadomości. Spróbuj napisać ją jeszcze raz, innymi słowami.",
}


def act_text(act: str, ctx: Kontekst) -> tuple[str, list[Choice]]:
    if act == "powitanie":
        return greeting(ctx)
    choices: list[Choice] = []
    if act in ("niejasne", "korekta", "niezrozumiale") and ctx.konto is not None and not ctx.konto.empty:
        choices = [Choice("Mój plan na ten semestr", "Mój plan na ten semestr", {"typ": "intencja", "intencja": "plan"}),
                   Choice("Z czego mam egzaminy?", "Z czego mam egzaminy?", {"typ": "intencja", "intencja": "egzaminy"})]
    return ACT_TEXTS.get(act, ACT_TEXTS["niejasne"]), choices
