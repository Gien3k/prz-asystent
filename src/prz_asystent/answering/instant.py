"""Odpowiedzi natychmiastowe: pytania czysto o dane z magazynu studiów dostają tekst złożony w kodzie (1–2 zdania
podsumowania i lista), bez analizy pytania i bez odpowiedzi modelu — całą treść niesie karta danych pod odpowiedzią.

Dotyczy pytań prostych (bez dat, lat, porównań i łączenia spraw): lista zajęć semestru, przedmioty prowadzącego
i konsultacje, kto prowadzi przedmiot, zagadnienia na egzamin dyplomowy, formularz do pobrania, opłata za powtarzanie
wyliczona z planu i stawki. Pytania wymagające interpretacji przepisów albo karty przedmiotu pisze model.

Te same szablony są odpowiedzią awaryjną, gdy model nie zdąży w limicie czasu. Podpowiedzi kolejnych pytań (`suggestions`)
też wynikają tylko z kart — każda niesie pełne pytanie wysyłane jak wybór (bez przepisywania z rozmowy).
"""

from __future__ import annotations

import re
from collections import Counter

from . import fees
from .clarify import Choice
from .faculty import FormsCard, TopicsCard, asks_topics
from .people import TeachersCard, asks_person_courses, asks_who_teaches, courses_word, in_term
from .prompt import Source
from .studies import EXAM_TAIL, ProgramCard, semester_request, with_semester
from .subjects import Subjects

LEVELS = {"pierwszego stopnia": "I st.", "drugiego stopnia": "II st."}
LIST_LIMIT = 6  # tyle pozycji wypisujemy w tekście; dłuższe listy — przykłady i odesłanie do tabeli
# Pytanie nieproste: rok albo data, okresy, zmiany przepisów, porównania, kilka spraw naraz — analizuje je model.
_NOT_PLAIN = re.compile(r"(?<![/\d])(?:19|20)\d{2}(?![/\d])|\brok(?:u|iem|ach)?\b|\bzmieni\w*|\bzmian\w*|\bporówn\w*|\bróżni\w*|\bod\s+kiedy\b"
                        r"|\bdo\s+kiedy\b|\bczy\s+mog[ęe]\b|\bczy\s+muszę\b|\bco\s+grozi\b|\bregulamin\w*|\bprzepis\w*"
                        r"|\bdlaczego\b|\bjak\s+(?:zaliczyć|zdać|dostać|uzyskać|złożyć|napisać|wygląda)\b|\?.+\?", re.IGNORECASE)
_DOWNLOAD = re.compile(r"\bskąd\b|\bgdzie\b|\bdo\s+pobrania\b|\bpobra\w+|\blink\w*|\bpotrzeb\w+|\bszukam\b"
                       r"|\bdaj\b|\bpoproszę\b|\bchc[ęe]\b|\bwyślij\b|\bpokaż\b|\bmasz\b", re.IGNORECASE)
CONSULTATIONS = re.compile(r"\bkonsultacj\w*|\bdyżur\w*", re.IGNORECASE)


_CYCLE = re.compile(r"\b(20\d{2})\s*/\s*(?:20)?(\d{2})\b")


def cycle_in(question: str) -> str | None:
    """Rocznik podany wprost w pytaniu („rocznik 2024/2025”, „2024/25”) — bez analizy pytania przez model."""
    match = _CYCLE.search(question)
    if not match or int(match.group(2)) != (int(match.group(1)) + 1) % 100:
        return None
    return f"{match.group(1)}/{int(match.group(1)) + 1}"


def plain(question: str) -> bool:
    """Pytanie proste: bez dat, okresów, porównań i łączenia spraw (analiza pytania przez model nic by nie dodała)."""
    return len(question) <= 220 and not _NOT_PLAIN.search(question)


def candidate(question: str) -> bool:
    """Pytanie, na które może odpowiedzieć sam szablon z danych (rozstrzyga to dopiero zbudowana karta)."""
    if not plain(question):
        return False
    return bool(semester_request(question)[0] or asks_person_courses(question)
                or (asks_who_teaches(question) and re.match(r"\W*(?:a\s+)?kto\b", question, re.IGNORECASE))
                or CONSULTATIONS.search(question) or asks_topics(question) or _DOWNLOAD.search(question)
                or (fees.asks_repeat_fee(question) and fees.asks_amount(question)))


def _names(names: list[str]) -> str:
    return "\n".join(f"- {name}" for name in names)


def _head(card: ProgramCard, repeat: bool) -> str:
    """Metryczka programu raz w rozmowie; w kolejnych turach sam semestr."""
    row = card.program
    if repeat:
        return f"{card.semester}. semestr"
    level = LEVELS.get(row.level, row.level)
    return f"{row.name} ({level}, {row.form}, cykl {row.cycle}), {card.semester}. semestr"


def semester_answer(card: ProgramCard, asked: str = "", repeat: bool = False, own: bool = True) -> str | None:
    """Lista zajęć semestru: liczba przedmiotów, suma godzin i ECTS, egzaminy; pełna lista jest w tabeli karty."""
    if not card.semester or not card.courses:
        return None
    common = [course for course in card.courses if not course.block]
    complete = card.plan is not None and card.plan.complete
    mine = common if not complete and len(common) < len(card.courses) else card.courses
    exams = list(dict.fromkeys(course.name for course in mine if course.assessment == "egzamin"))
    head = _head(card, repeat)
    if EXAM_TAIL in asked:
        if not exams:
            return f"{head}: żaden przedmiot obowiązkowy nie kończy się egzaminem — wszystkie kończą się zaliczeniem."
        return (f"{head} — egzaminem {'kończą' if len(exams) > 1 else 'kończy'} się:\n{_names(exams)}\n\n"
                "Pozostałe przedmioty kończą się zaliczeniem (forma zaliczenia każdego jest w tabeli poniżej).")
    count = len({course.name for course in mine})
    # O specjalność pytamy przyciskami; „Twoje studia” tylko przy własnym kierunku (cudzych studiów tam nie ma).
    choose = ("Wybierz specjalność przyciskiem poniżej" + (" albo ustaw ją na stałe w „Twoje studia”." if own else
                                                          ", a pokażę jej pełny plan."))
    parts = []
    if complete:
        parts.append(f"{head}: w planie jest {count} {courses_word(count)} — {card.plan.hours} godz. zajęć "
                     f"i {card.plan.ects:g} ECTS.")
    elif common:
        specs = len(card.program.specialities)
        parts.append(f"{head}: {count} {courses_word(count)} wspólnych dla wszystkich specjalności (w tabeli poniżej). "
                     f"Reszta zależy od specjalności — kierunek ma ich {specs}. {choose}")
    else:
        parts.append(f"{head}: na tym semestrze wszystkie przedmioty zależą od specjalności. {choose}")
    if exams:
        parts.append(f"Egzaminy ({len(exams)}):\n{_names(exams)}")
    tail = []
    if card.options:
        tail.append("Są też przedmioty do wyboru (jeden wariant w miejsce pozycji planu).")
    if card.assumed_cycle:
        tail.append(f"Pytanie nie podaje rocznika — to plan cyklu {card.program.cycle}; dla innego rocznika może się "
                    "różnić.")
    if complete:
        tail.append("Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.")
    return "\n\n".join(parts + [" ".join(tail)])


def teachers_answer(card: TeachersCard, asked: str = "") -> str | None:
    """Przedmioty osoby (krótka lista albo podsumowanie z przykładami), konsultacje, prowadzący przedmiotu."""
    if card.people and CONSULTATIONS.search(asked) and len(card.people) == 1:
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
                        programmes[re.sub(r"\s+\(.*$", "", label)] += 1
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


def subject_teachers_answer(subjects: Subjects) -> str | None:
    """„Kto prowadzi przedmiot X?” z kartą przedmiotu: koordynator i prowadzący z karty."""
    if subjects.intents != ["prowadzący"] or not subjects.cards or subjects.cards[0].card is None:
        return None
    item = subjects.cards[0]
    card = item.card
    if not card.coordinator and not card.teachers:
        return None
    lines = ([f"- koordynator: {card.coordinator}"] if card.coordinator else []) + [f"- {line}" for line in
                                                                                    card.teachers[:8]]
    return (f"Przedmiot „{item.course.name}” ({item.program.name}, semestr {item.course.semester}) — według karty "
            "przedmiotu KRK:\n" + "\n".join(lines))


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
             forms: FormsCard | None, topics: TopicsCard | None, asked: str = "", repeat: bool = False,
             own: bool = True) -> str | None:
    """Tekst z danych kart (bez opłaty — ta potrzebuje numerów przepisów): odpowiedź natychmiastowa albo awaryjna."""
    if teachers is not None and (text := teachers_answer(teachers, asked)):
        return text
    if card is not None and (text := semester_answer(card, asked, repeat, own)):
        return text
    if subjects is not None and (text := subject_teachers_answer(subjects)):
        return text
    if topics is not None and (text := topics_answer(topics)):
        return text
    if forms is not None and (text := forms_answer(forms)):
        return text
    return None


def instant(asked: str, card: ProgramCard | None, teachers: TeachersCard | None, subjects: Subjects | None,
            forms: FormsCard | None, topics: TopicsCard | None, repeat: bool = False, own: bool = True) -> str | None:
    """Odpowiedź natychmiastowa dla pytania prostego; None — pytanie pisze model."""
    if teachers is not None:
        return teachers_answer(teachers, asked)
    if card is not None and card.semester and semester_request(asked)[0]:
        return semester_answer(card, asked, repeat, own)
    if subjects is not None:
        return subject_teachers_answer(subjects)
    if topics is not None and asks_topics(asked):
        return topics_answer(topics)
    if forms is not None and _DOWNLOAD.search(asked):
        return forms_answer(forms)
    return None


def suggestions(asked: str, card: ProgramCard | None, teachers: TeachersCard | None, subjects: Subjects | None,
                own: bool = True) -> list[Choice]:
    """2–3 podpowiedzi kolejnych pytań wynikające z karty (pełne pytania, wysyłane jak wybór)."""
    found: list[Choice] = []
    if teachers is not None and len(teachers.people) == 1:
        person = teachers.people[0].full
        if not teachers.term or "zimowy" not in teachers.term:
            found.append(Choice("W tym semestrze", f"Jakie przedmioty prowadzi {person} w tym semestrze?"))
        if not teachers.term or "letni" not in teachers.term:
            found.append(Choice("W semestrze letnim", f"Jakie przedmioty prowadzi {person} w semestrze letnim?"))
        if not CONSULTATIONS.search(asked):
            found.append(Choice("Konsultacje", f"Kiedy ma konsultacje {person}?"))
    elif card is not None and card.semester and card.courses and semester_request(asked)[0]:
        base = asked.split(EXAM_TAIL)[0].rstrip(" ?.") + "?"
        if EXAM_TAIL not in asked:
            found.append(Choice("Z czego jest egzamin?", base.rstrip("?") + EXAM_TAIL))
        limit = card.program.plan_semesters or card.program.semesters or 0
        if card.semester < limit:
            found.append(Choice(f"{card.semester + 1}. semestr", with_semester(base, card.semester + 1)))
        if card.semester > 1:
            found.append(Choice(f"{card.semester - 1}. semestr", with_semester(base, card.semester - 1)))
    elif subjects is not None and subjects.cards:
        item = subjects.cards[0]
        level = LEVELS.get(item.program.level, item.program.level)
        where = "" if own else f" na kierunku {item.program.name} {level.replace('st.', 'stopnia')}"
        name = item.course.name
        options = (("zaliczenie", "Jak zaliczyć?", f"Jak zaliczyć przedmiot „{name}”{where}?"),
                   ("literatura", "Literatura", f"Jaka jest literatura do przedmiotu „{name}”{where}?"),
                   ("prowadzący", "Kto prowadzi?", f"Kto prowadzi przedmiot „{name}”{where}?"),
                   ("opłata", "Opłata za powtarzanie", f"Ile zapłacę za powtarzanie przedmiotu „{name}”{where}?"))
        found += [Choice(label, question) for intent, label, question in options if intent not in subjects.intents]
    return found[:3]
