"""Kontrole odpowiedzi modelu i ostrzeżenia z metadanych bazy wersji.

Kontrole: cytat musi być w treści wskazanego przepisu (gdy jest w innym przepisie z listy, poprawiamy numer),
odwołania [n] muszą wskazywać przepisy z listy, liczby z odpowiedzi muszą występować w cytowanych przepisach,
a tekst nie może zawierać form zdradzających płeć osoby pytającej ani modelu.
"""

from __future__ import annotations

import json
import re
import sqlite3
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
import difflib
from difflib import SequenceMatcher
from itertools import combinations
from pathlib import Path

from ..retrieval.catalog import Catalog, Entry
from ..versions.references import keyword_present
from . import scoring
from .courses import course_problems
from .hints import Hint
from .prompt import Draft, Source, asks_one_requirement, covered, people_heading, validity
from .question import Period, polish_date

_MARKER = re.compile(r"\[(\d+(?:\s*[,;]\s*\d+)*)\]")
_UNIT_NUMBER = re.compile(r"(?:§|\bart\.|\bust\.|\bpkt\.?|\blit\.|\bnr|\bzałącznik\w*\s+nr)\s*\d+[a-z]?(?:/\d+)?",
                          re.IGNORECASE)
_THOUSANDS = re.compile(r"\b\d{1,3}(?:[  ]\d{3})+\b")
_NUMBER = re.compile(r"\d+(?:[.,]\d+)?")
_GENDERED = re.compile(
    r"\b\w+(?:łeś|łaś|łbyś|łabyś)\b"  # 2. osoba czasu przeszłego i trybu przypuszczającego: „zrobiłeś”, „mogłabyś”
    r"|\b(?:znalazł|sprawdził|przeanalizował|zauważył|przejrzał|ustalił|odnalazł|był|mógł|chciał)(?:em|am)\b"
    r"|\b(?:Pan|Pani|Pana|Panu|Panią)\b"
)
# Zasada 4 — wniosek z milczenia przepisów: „Regulamin nie wspomina o opłatach za siłownię, co sugeruje, że jest
# bezpłatna” (B012). Samo „przepisy tego nie określają” jest dobrą odpowiedzią; błędem jest wniosek, który po nim pada.
_SILENCE = re.compile(
    r"\bnie\s+(?:wspomina|mówi|określa|przewiduj|zawiera|reguluj|wymienia|podaj)\w*\b[^.]{0,140}?"
    r"(?:\bco\s+(?:sugeruje|oznacza|wskazuje|może\s+oznaczać|pozwala\s+przypuszczać)"
    r"|\b(?:więc|zatem)\s+(?:prawdopodobnie|zapewne|najpewniej|raczej|chyba|można\s+przyjąć)"
    r"|\bmożna\s+(?:więc\s+|zatem\s+)?(?:przyjąć|uznać|założyć|wnioskować|przypuszczać))"
    r"|\bskoro\s+[^.]{0,80}?\bnie\s+(?:wspomina|mówi|określa|przewiduj|zawiera|reguluj|wymienia|podaj)\w*",
    re.IGNORECASE)
# Forma 2. osoby czasu przeszłego albo trybu przypuszczającego mówi, jakiej płci jest osoba pytająca. Zamiast zgadywać
# — obie formy („ukończyłeś/ukończyłaś”), jak w formularzach uczelni; formy z ukośnikiem albo nawiasem zostają.
_SECOND_PERSON = re.compile(r"(?<![/\w])(\w+?)(łeś|łaś|łbyś|łabyś)\b(?![/(-])")
_BOTH_FORMS = re.compile(r"\b\w+(?:łeś|łbyś)/\w+(?:łaś|łabyś)\b")
_SZEDL_E = ("w", "z", "od", "nad", "ob", "pod", "roz", "ze")  # „wszedł” / „weszła”, „odszedł” / „odeszła”
# Model o sobie („Nie znalazłem przepisu…”): forma bezosobowa.
_IMPERSONAL = {"znalazł": "znaleziono", "odnalazł": "odnaleziono", "sprawdził": "sprawdzono",
               "przeanalizował": "przeanalizowano", "zauważył": "zauważono", "przejrzał": "przejrzano",
               "ustalił": "ustalono"}
_FIRST_PERSON = re.compile(rf"\b({'|'.join(_IMPERSONAL)})(?:em|am)\b", re.IGNORECASE)


@dataclass
class Checked:
    text: str  # odpowiedź z poprawionymi numerami odwołań
    citations: dict[int, str | None]  # numer przepisu → potwierdzony cytat (None: samo odwołanie)
    to_repair: list[str] = field(default_factory=list)  # problemy, o których poprawę prosimy model
    notes: list[str] = field(default_factory=list)  # pozostałe niezgodności (diagnostyka)


def check(draft: Draft, listed: list[Source], context: str,
          periods: list[tuple[Period, list[Source]]] | None = None, hints: list[Hint] | None = None) -> Checked:
    """`context`: pytanie i dzień stanu prawnego — liczby z nich też mogą paść w odpowiedzi. `periods`: porównywane
    okresy z przepisami najlepiej pasującymi w każdym z nich (pytanie porównawcze). `hints`: wskazówki celowane
    z wiadomości dla modelu (answering/hints.py) — odpowiedź ma się do nich stosować."""
    by_number = {source.number: source for source in listed}
    citations: dict[int, str | None] = {}
    renumbered: dict[int, int] = {}
    notes: list[str] = []
    for evidence in draft.przepisy:
        source = by_number.get(evidence.nr)
        if source is not None and contains(source.hit.entry.text, evidence.cytat, exact=True):
            citations.setdefault(source.number, evidence.cytat)
            continue
        # Cytat dosłownie z innego przepisu ma pierwszeństwo przed przybliżonym dopasowaniem do wskazanego: porozumienia
        # z kolejnych semestrów różnią się tylko datami i kwotami (pytanie porównujące okresy).
        owner = next((s for s in listed if contains(s.hit.entry.text, evidence.cytat, exact=True)), None)
        if owner is None and source is not None and contains(source.hit.entry.text, evidence.cytat):
            citations.setdefault(source.number, evidence.cytat)
            continue
        owner = owner or next((s for s in listed if contains(s.hit.entry.text, evidence.cytat)), None)
        if owner is not None:
            citations.setdefault(owner.number, evidence.cytat)
            renumbered[evidence.nr] = owner.number
            notes.append(f"cytat przypisany do [{evidence.nr}] pochodzi z [{owner.number}]: poprawiono numer")
        elif source is not None:
            citations.setdefault(source.number, None)
            notes.append(f"cytatu z [{evidence.nr}] nie ma w treści przepisu: „{evidence.cytat}”")
        else:
            notes.append(f"przepisu [{evidence.nr}] nie ma na liście")
    text = neutral_forms(list_lines(_MARKER.sub(lambda match: _renumber(match, renumbered), draft.odpowiedz)))
    text = PERIOD_TAG.sub("", text)  # oznaczenie z listy przepisów przepisane do odpowiedzi porównawczej
    # Przepis z listy wymieniony w odpowiedzi z nazwy („określone w § 31 ust. 4”) zamiast numerem [n]: też trafia do
    # podstawy prawnej, o ile ta nazwa wskazuje jeden przepis z listy.
    labels: dict[str, list[int]] = {}
    for source in listed:
        labels.setdefault(" ".join(source.hit.entry.display.split()), []).append(source.number)
    for number in _named(text, labels):
        citations.setdefault(number, None)
    to_repair = []
    for number in markers(text):
        if number in by_number:
            citations.setdefault(number, None)
        else:
            to_repair.append(f"odwołanie [{number}] wskazuje przepis spoza listy")
    for number in neighbour_sources(text, listed, citations):
        citations.setdefault(number, None)
        notes.append(f"zdanie z treścią przepisu [{number}] bez odwołania do niego: dodano go do podstawy")
    cited_text = " ".join(f"{by_number[n].hit.entry.text} {validity(by_number[n].hit)}"
                          for n in citations) + " " + context
    known = numbers(cited_text)
    to_repair += [f"liczby {value} nie ma w cytowanych przepisach" for value in numbers(without_list_numbers(text))
                  - known if _checked_number(value)]
    # Formy z `neutral_forms` (obie formy, bezosobowe) nie wymagają poprawki; pozostałe („byłem”, „Pan”) — tak.
    to_repair += [f"forma zdradzająca płeć: „{match.group(0)}” — przepisz to zdanie bezosobowo (np. „po ukończeniu "
                  "studiów”, „osoba, która ukończyła”, „można”, „należy”)"
                  for match in _GENDERED.finditer(_BOTH_FORMS.sub(" ", text))]
    # Usuwamy samo zgadywanie: bez prośby o zostawienie reszty Bielik wyrzucał cały tekst z cytatami i odpowiadał
    # „podstawa: brak” (B012: „nie określają, czy siłownia jest za darmo”, bez tego, kto może z niej korzystać), co
    # system bierze za odmowę.
    to_repair += [f"wniosek z tego, o czym przepisy milczą („{' '.join(match.group(0).split())}”): napisz wprost, że "
                  "przepisy z listy tego nie określają, i nie zgaduj, jak jest; resztę odpowiedzi — to, co przepisy mówią "
                  "o tej sprawie — zostaw z numerami przepisów i cytatami" for match in _SILENCE.finditer(text)]
    # Zasada 5: przepis, który jeszcze nie obowiązuje, tylko z datą wejścia w życie („Tak, dostaniesz…” bez daty
    # przedstawiało przyszłe brzmienie ustawy jak obowiązujące).
    future: dict[str, list[int]] = {}
    for number in citations:
        start = re.search(r"obowiązuje od (.+? \d{4}) r\.", validity(by_number[number].hit))
        if by_number[number].hit.upcoming and start and start.group(1) not in text:
            future.setdefault(start.group(1), []).append(number)
    to_repair += [f"przepisy {', '.join(f'[{n}]' for n in group)} jeszcze nie obowiązują: napisz, że zaczną "
                  f"obowiązywać {day} r., i nie przedstawiaj ich jako obowiązujących" for day, group in future.items()]
    # Pytanie o jeden warunek („jaka średnia na dyplom z wyróżnieniem”), a przepis stawia kilka łącznie —
    # odpowiedź ma powiedzieć, że to nie jedyny warunek, i wymienić pozostałe. Samo polecenie Bielik pomijał.
    to_repair += consent_problems(text, {number: by_number[number].hit.entry.text for number in citations})
    named: set[int] = set()  # przepisy, o których warunki już prosimy (kolejne kontrole ich nie powtarzają)
    # Przepis „spełni odpowiednio …” z punktem wskazanym dla sytuacji z pytania: o jego warunki prosi kontrola
    # wskazówki, a nie ogólne prośby o „istotę warunków” (te wskazywały pierwszy punkt, czyli inną sytuację).
    named |= {hint.number for hint in hints or [] if hint.kind == "odpowiednio"}
    for number in citations:
        missing = partial_conditions(by_number[number].hit.entry.text, text)
        if missing:
            named.add(number)
            to_repair.append(f"przepis [{number}] stawia kilka warunków, które trzeba spełnić łącznie, a odpowiedź "
                             f"podaje tylko część z nich: dopisz, że to nie jedyny warunek, i wymień pozostałe jako "
                             f"listę, każdy w osobnej linii zaczynającej się od „- ” "
                             f"({'; '.join(_beginning(point) for point in missing)})")
    # Kilka warunków łącznych wymienionych w jednym zdaniu czyta się źle: prośba o listę. Bez przepisów „spełni
    # odpowiednio”: ich punkty zależą od sytuacji (roku studiów), a jako lista wyglądały na wymagane naraz.
    if not _LIST_LINE.search(text) and not any("warunków, które trzeba" in problem for problem in to_repair):
        for number in citations:
            found = joint_conditions(by_number[number].hit.entry.text)
            if (found and len(found[1]) >= 3 and not re.search(r"\bodpowiednio\b", found[0], re.IGNORECASE)
                    and sum(_covered(point, found[0], text) for point in found[1]) >= 2):
                to_repair.append(f"przepis [{number}] stawia kilka warunków, które trzeba spełnić łącznie, a odpowiedź "
                                 f"wymienia je w jednym zdaniu: zapisz te warunki jako listę, każdy w osobnej linii "
                                 f"zaczynającej się od „- ”, bez zmiany ich treści i z numerem przepisu")
                break
    # Ogólnik zamiast warunków („spełnić inne wymagania określone w przepisach (§ 31 ust. 4)”), choć przepis je wymienia.
    for problem, number in vague_conditions(text, listed, citations, labels, context):
        if number not in named:
            to_repair.append(problem)
            named.add(number)
    # Pytanie o próg („jaką średnią trzeba mieć, żeby dostać stypendium rektora”), a warunki łączne tej samej sprawy
    # stoją w innym przepisie z listy, którego odpowiedź nie cytuje (miejsce na liście rankingowej, zaliczony rok).
    if asks_one_requirement(context) and not any("warunków, które trzeba" in problem for problem in to_repair):
        for source in listed:
            if source.number in citations or source.number in named:
                continue
            found = joint_conditions(source.hit.entry.text)
            if found is None or len(_stems(found[0]) & _stems(context) - _GENERIC) < 2:
                continue
            if all(not _covered(point, found[0], text) for point in found[1]):
                # Jednym zdaniem i razem ze wstępem („zajmie odpowiednie miejsce na liście rankingowej oraz …”):
                # przepisywanie wszystkich punktów wydłużało odpowiedź i gubiło to, co we wstępie.
                lead = _lead(found)
                if re.search(r"\bodpowiednio\b", lead, re.IGNORECASE):
                    # „spełni odpowiednio następujące warunki”: punkty zależą od sytuacji (roku studiów); wyliczone
                    # w prośbie trafiały do odpowiedzi jako warunki obowiązujące wszystkich naraz, a prośba
                    # o streszczenie wstępu — wklejała cały przepis. Prosimy tylko o to, czego brakuje.
                    wanted = _essence(found, text)
                    if not wanted:
                        continue
                    what = "Dopisz " + " oraz ".join(wanted) + "."
                else:
                    what = f"Przepis: „{lead}” ({'; '.join(_beginning(point, 8) for point in found[1])})."
                to_repair.append(f"przepis [{source.number}] stawia dla tej sprawy jeszcze inne warunki, a odpowiedź "
                                 f"ich nie podaje: dopisz jednym zdaniem, że to nie jedyny warunek i od czego jeszcze to "
                                 f"zależy, z odwołaniem [{source.number}]. {what}")
                named.add(source.number)
                break
    # Próg w sprawie rozstrzyganej punktacją albo listą rankingową (scoring): odpowiedź ma wyjaśnić, jak działa ocena —
    # tylko elementami, które są w przepisach tej sprawy z listy. Po kontroli warunków łącznych, żeby nie prosić
    # dwa razy o to samo.
    if asks_one_requirement(context):
        found = scoring.detect(context, listed, citations)
        # Kategorię progu poznajemy po pytaniu i cytowanym przepisie z progiem, bez samych przepisów z punktacją (te
        # wymieniają wszystkie kategorie, więc wskazywały przypadkową).
        threshold = " ".join(by_number[n].hit.entry.text for n in citations if n in by_number
                             and n not in (found.points if found else ()))
        # Lista rankingowa jest już w prośbie o warunki z jej przepisu (wstęp „zajmie odpowiednie miejsce …”).
        gaps = (scoring.missing(found, text, context, threshold, skip_ranking=set(found.ranking) <= named)
                if found else [])
        if gaps:
            to_repair.append("pytanie dotyczy progu w sprawie rozstrzyganej punktacją albo listą rankingową, a odpowiedź "
                             "nie wyjaśnia, jak działa ocena: dopisz krótko, z numerami przepisów, że sam próg nie "
                             "przesądza o przyznaniu, oraz: " + "; ".join(gaps) + ". Nie dopisuj niczego, czego te "
                             "przepisy nie mówią")
    if citations:  # odmowa (bez przepisów) nie musi omawiać okresów
        cited = [by_number[n] for n in citations if n in by_number]
        to_repair += subject_problems(cited, listed, context)
        to_repair += hint_problems(text, hints or [], citations)
        to_repair += period_problems(text, periods or [], cited, context)
        # Kwota z tabeli opłat dla kierunku, którego w niej nie ma (słowo tylko w nazwie wydziału) albo który na
        # pytanym poziomie studiów ma kreskę. `context` zaczyna się od pytania.
        to_repair += course_problems(context, text, cited)
        text = attach_markers(text, cited, citations, [period for period, _ in periods or []], context)
    else:
        # Odpowiedź o opłacie z profilem studiów przechodziła bez przepisów (karta programu), więc bez podstawy
        # prawnej: wyliczenie sprawdzamy i tak, a o przepisy wyliczenia prosimy.
        fee = [hint for hint in hints or [] if hint.kind == "oplata"]
        to_repair += hint_problems(text, fee, citations)
        to_repair += [f"powołaj się na przepisy wyliczenia: stawka godzinowa z tabeli [{hint.number}] i zasada "
                      "liczenia opłaty — numery przepisów podaje wskazówka przy pytaniu" for hint in fee if hint.number]
    return Checked(text, dict(sorted(citations.items())), to_repair, notes)


# Przepis, którego podmiot określa inny ustęp: „Osoba, o której mowa w ust. 1, podlega obowiązkowi ubezpieczenia…”
# (art. 325 ust. 2 ustawy — ust. 1 dotyczy cudzoziemca, któremu uczelnia powierza pracę).
_SUBJECT_BY_REFERENCE = re.compile(
    r"\b(?:osob\w*|student\w*|pracowni\w*|doktorant\w*|nauczyciel\w*|cudzoziem\w*|słuchacz\w*|absolwent\w*|"
    r"kandydat\w*|uczestni\w*)\s*,?\s*o\s+któr\w+\s+mowa\s+w\s+ust\.\s*(\d+[a-z]?)\b", re.IGNORECASE)
# Grupy osób, które ustęp odsyłania zawęża, i jak je rozpoznać w pytaniu (student to grupa domyślna pytań).
_NARROWED = (
    ("cudzoziemców", re.compile(r"cudzoziem", re.IGNORECASE)),
    ("pracowników uczelni", re.compile(r"\bpracowni\w*|zatrudni\w*|powierz\w*\s+(?:\w+\s+)?prac\w*|stosunk\w*\s+pracy",
                                       re.IGNORECASE)),
    ("doktorantów", re.compile(r"doktorant", re.IGNORECASE)),
    ("nauczycieli akademickich", re.compile(r"nauczyciel\w*\s+akademick", re.IGNORECASE)),
    ("słuchaczy studiów podyplomowych", re.compile(r"słuchacz|podyplom", re.IGNORECASE)),
    ("kandydatów na studia", re.compile(r"kandydat", re.IGNORECASE)),
)


SUBJECT_CHARS = 150


def subject_problems(cited: list[Source], listed: list[Source], context: str) -> list[str]:
    """Przepis cytowany na poparcie odpowiedzi dotyczy osoby z innego ustępu („osoba, o której mowa w ust. 1”),
    a ten ustęp zawęża ją do grupy, o którą pytanie nie pyta (pyt. 15 audytu: art. 325 ust. 2 — cudzoziemcy, którym
    uczelnia powierza pracę — jako podstawa zgłaszania studentów do ubezpieczenia zdrowotnego)."""
    problems = []
    for source in cited:
        entry = source.hit.entry
        match = _SUBJECT_BY_REFERENCE.search(entry.text)
        if match is None:
            continue
        target = f"{entry.parent}/ust{match.group(1)}"
        referenced = next((s for s in listed if s.hit.entry.work == entry.work and s.hit.entry.unit == target), None)
        if referenced is None:
            continue
        # Grupa z początku ustępu (jego podmiot), nie ze wzmianki w dalszej treści.
        opening = referenced.hit.entry.text[:SUBJECT_CHARS]
        narrowed = [name for name, pattern in _NARROWED if pattern.search(opening) and not pattern.search(context)]
        if narrowed:
            problems.append(f"przepis [{source.number}] dotyczy osoby, o której mowa w ust. {match.group(1)} "
                            f"(przepis [{referenced.number}]: {', '.join(narrowed)}), a pytanie nie dotyczy tej grupy: "
                            f"nie opieraj na nim odpowiedzi — usuń zdania z odwołaniem [{source.number}] albo napisz "
                            f"wprost, że ten przepis dotyczy tylko tej grupy")
    return problems


def hint_problems(text: str, hints: list[Hint], citations: dict[int, str | None]) -> list[str]:
    """Czy odpowiedź stosuje się do wskazówek celowanych (answering/hints.py)."""
    problems = []
    first = _first_sentence(text)
    for hint in hints:
        if hint.kind == "wyjatek":
            clause = hint.expected[0]
            wanted = numbers(clause) or None
            starts = (wanted <= numbers(first)) if wanted else len(_stems(clause) & _stems(first)) >= 3
            if not starts:
                problems.append(f"przepis [{hint.number}] ma osobną zasadę dla sytuacji z pytania („{clause}”): "
                                f"zacznij odpowiedź od tej zasady, z odwołaniem [{hint.number}]; regułę ogólną podaj "
                                "najwyżej jako uzupełnienie")
        elif hint.kind == "odpowiednio" and hint.number in citations:
            chosen = hint.expected[0]
            wrong = [point for point in hint.avoid if _mentions_point(point, chosen, hint.lead, text)]
            if wrong:
                problems.append(f"przepis [{hint.number}] wymienia warunki „odpowiednio” — każdy punkt dotyczy innej "
                                f"sytuacji; w sytuacji z pytania stosuje się tylko punkt „{_beginning(chosen, 12)}”: "
                                f"nie podawaj jako warunku {'; '.join(f'„{_beginning(p, 8)}”' for p in wrong)} i nie "
                                "łącz punktów spójnikiem „oraz”")
            elif not _covered(chosen, hint.lead, text):
                problems.append(f"podaj warunek z przepisu [{hint.number}], który dotyczy sytuacji z pytania: "
                                f"„{_beginning(chosen, 16)}”")
        elif hint.kind == "grupy":
            both = re.search(r"\bstudent", text, re.IGNORECASE) and re.search(r"\bdoktorant", text, re.IGNORECASE)
            if not both:
                marks = ", ".join(f"[{n}]" for n in hint.numbers)
                problems.append(f"pytanie nie wskazuje, czy chodzi o studenta, czy doktoranta, a przepisy [{hint.number}] "
                                f"i {marks} regulują to osobno: odpowiedz krótko osobno dla studentów i dla doktorantów, "
                                "z numerami przepisów")
        elif hint.kind == "oplata":
            problems += fee_problems(text, hint)
        elif hint.kind == "program" and hint.lead:
            # Kierunek ma w programie swój profil; przepisy o drugim profilu (np. praktyki co najmniej 6 miesięcy na
            # profilu praktycznym) go nie dotyczą.
            other = {"ogólnoakademicki": "praktyczn", "praktyczny": "ogólnoakademick"}.get(hint.lead)
            if other and re.search(rf"\bprofil\w*\s+{other}", text, re.IGNORECASE):
                problems.append(f"program studiów z pytania ma profil {hint.lead}: nie podawaj zasad ani wymagań "
                                f"dla innego profilu studiów — usuń to zdanie albo napisz, że dotyczy innego profilu")
        if hint.kind == "program":
            problems += programme_problems(text, hint)
            problems += semester_problems(text, hint)
        elif hint.kind == "przedmiot":
            problems += course_card_problems(text, hint)
        elif hint.kind == "formularz":
            problems += form_problems(text, hint)
        elif hint.kind == "dochod":
            # Kwota i przedział są w tabeli progów: bez odwołania do niej liczby nie mają podstawy (dokument
            # „Dochód uprawniający…” podaje tylko próg, a model cytował go przy kwocie z tabeli).
            if not set(map(_canonical, hint.expected)) <= numbers(text) or hint.number not in citations:
                quote = f" i cytatem „{hint.lead}”" if hint.lead else ""
                problems.append(f"podaj kwotę wyliczoną z tabeli progów w przepisie [{hint.number}]: "
                                f"{' / '.join(hint.expected)} zł (wskazówka przy pytaniu), z odwołaniem [{hint.number}]"
                                f"{quote}")
    return problems


# Zasady z regulaminu studiów, których karta przedmiotu zwykle nie podaje („jeden termin poprawkowy”, „wgląd do pracy
# w ciągu 3 dni”): w odpowiedzi opartej na karcie tylko z odwołaniem do przepisu z listy.
_RULES = re.compile(r"\bpoprawk\w*|\bpoprawkow\w*|\btermin\w*\s+(?:zasadnicz|poprawk|egzamin)\w*|\bwgląd\w*|\bsesj\w*"
                    r"|\bkomisyjn\w*|\bregulamin\w*|\bdwóch\s+terminów|\bdrugi\w*\s+termin\w*", re.IGNORECASE)
_SENTENCES = re.compile(r"[^.!?\n]+[.!?]?")


def _unsupported_rules(text: str, hint: Hint) -> list[str]:
    """Zdania z zasadą regulaminową (poprawka, termin, sesja, wgląd) bez odwołania do przepisu i bez podstawy
    w karcie przedmiotu (`basis`: same dane karty; polecenie we wskazówce wymienia „poprawki” i „wgląd”)."""
    card = (hint.basis or hint.text).lower()
    found = []
    for sentence in _SENTENCES.findall(text):
        if _MARKER.search(sentence):
            continue
        rule = _RULES.search(sentence)
        if rule and rule.group(0).lower()[:6] not in card:
            found.append(" ".join(sentence.split()))
    return found


def course_card_problems(text: str, hint: Hint) -> list[str]:
    """Odpowiedź z karty przedmiotu (answering/subjects.py): zasada regulaminowa bez podstawy — model dopisywał je
    z pamięci („student ma prawo do jednego terminu poprawkowego”)."""
    return [f"zdanie „{sentence[:120]}” podaje zasadę, której nie ma w karcie przedmiotu, bez odwołania do przepisu: "
            "usuń je albo powołaj się na przepis z listy z jego numerem" for sentence in _unsupported_rules(text, hint)]


# Warunek zgody organu w przepisie („za zgodą dziekana”, „po uzyskaniu zgody rektora”) i zgoda w odpowiedzi
# („za zgodą”, „zgoda dziekana”; nie „zgodnie z”).
_CONSENT = re.compile(r"\b(?:za|po\s+uzyskaniu|po\s+wyrażeniu)\s+(?:uprzedniej\s+|pisemnej\s+)?zgod\w*\s+(?:\w+\s+)?"
                      r"(?:dziekana|rektora|prorektora|promotora|kierownika|prowadzącego|rady|opiekuna)\w*",
                      re.IGNORECASE)
_CONSENT_GIVEN = re.compile(r"\bzgod(?:a|y|ą|zie|ę)\b|\bzgodzi\w*", re.IGNORECASE)
_YES = re.compile(r"^\W*tak\b", re.IGNORECASE)


def consent_problems(text: str, cited: dict[int, str]) -> list[str]:
    """Odpowiedź twierdząca („Tak, …”) bez warunku zgody, który stawia cytowany przepis, jest za szeroka (ewaluacja:
    P014 — „Tak, może ubiegać się o stypendium rektora…” bez „za zgodą dziekana” z § 31 ust. 7). Odpowiedzi
    nietwierdzące pomijamy: tam zgoda bywa warunkiem innej sytuacji niż ta z pytania."""
    if not _YES.match(text) or _CONSENT_GIVEN.search(text):
        return []
    for number, provision in cited.items():
        found = _CONSENT.search(provision)
        if found:
            return [f"przepis [{number}] stawia warunek „{' '.join(found.group(0).split())}” — odpowiedź twierdząca "
                    f"musi go podać, z odwołaniem [{number}]"]
    return []


def _course_key(name: str) -> set[str]:
    return {word[:5] for word in re.findall(r"\w{4,}", name.lower())}


_CHOICE = re.compile(r"\bwyb[oó]r\w*|\bwybier\w*|\bwybra\w*|\bwybieraln\w*|\bobieraln\w*|\bjed(?:en|n\w+)\s+z\b",
                     re.IGNORECASE)


def semester_missing(text: str, hint: Hint) -> list[str]:
    """Przedmioty obowiązkowe semestru (wskazówka „program” z listą semestru), których odpowiedź nie wymienia —
    porównanie rdzeni wyrazów, więc odmiana („Statystykę wielowymiarową”) nie przeszkadza."""
    stems = _stems_of(text)

    def absent(stem: str) -> bool:
        # Literówka w KRK („Zjęcia wybieralne 2”) — model pisze poprawnie („Zajęcia”): rdzeń podobny wystarczy.
        return stem not in stems and not difflib.get_close_matches(stem, stems, n=1, cutoff=0.75)

    return [name for name in hint.expected if any(absent(stem) for stem in _course_key(name))]


PROGRAMME_CONFLICT = "odpowiedź przypisuje dane innemu kierunkowi"  # początek problemu (błąd krytyczny)
SEMESTER_LIST = "wymień wszystkie przedmioty obowiązkowe"  # początek problemu: braki na liście zajęć semestru
_PROGRAMME_CONTEXT = (r"(?:\bkierun\w*\s+(?:studiów\s+)?[„\"]?|\bna\s+(?:kierunku\s+)?[„\"]?|\bstudi\w*\s+(?:na\s+)?[„\"]?"
                      r"|\bdla\s+(?:kierunku\s+)?[„\"]?|\bz\s+kierunku\s+[„\"]?)")


def programme_conflicts(text: str, hint: Hint) -> list[str]:
    """Kierunki inne niż kierunek karty „Program studiów”, które odpowiedź wymienia jako kierunek tych zajęć
    („przedmioty dla kierunku Mechanika i budowa maszyn”, gdy dane dotyczą Inżynierii i analizy danych). Nazwy
    wielowyrazowe liczą się w każdym miejscu, jednowyrazowe — po „kierunek”, „na”, „studia”, „dla”."""
    from ..programs.match import name_pattern

    if not hint.programme or not hint.rivals:
        return []
    found = []
    for rival in hint.rivals:
        pattern = name_pattern(rival)
        multi = len([word for word in re.findall(r"\w+", rival) if len(word) > 2]) >= 2
        if re.search(rf"{_PROGRAMME_CONTEXT}{pattern}\b", text, re.IGNORECASE) or (
                multi and re.search(rf"\b{pattern}\b", text, re.IGNORECASE)):
            found.append(rival)
    return found


def programme_problems(text: str, hint: Hint) -> list[str]:
    wrong = programme_conflicts(text, hint)
    if not wrong:
        return []
    return [f"{PROGRAMME_CONFLICT} ({', '.join(f'„{name}”' for name in wrong)}), a dane z karty „Program studiów” "
            f"dotyczą kierunku „{hint.programme}”: podaj nazwę kierunku z danych i nie przypisuj tych zajęć innemu "
            "kierunkowi"]


def semester_problems(text: str, hint: Hint) -> list[str]:
    """Lista zajęć semestru: wszystkie przedmioty obowiązkowe z danych programu, a warianty do wyboru jako opcje
    (bez nich odpowiedź „masz zajęcia: Historia matematyki” myliła wariant do wyboru z planem)."""
    if not hint.expected:
        return []
    problems = []
    missing = semester_missing(text, hint)
    if missing:
        problems.append(f"{SEMESTER_LIST} semestru z danych programu — brakuje: "
                        + ", ".join(f"„{name}”" for name in missing))
    stems = _stems_of(text)
    options = [label for label in hint.avoid if _course_key(label) and not _course_key(label) - stems]
    if options and not _CHOICE.search(text):
        problems.append("przedmioty " + ", ".join(f"„{label}”" for label in options) + " to warianty do wyboru (osoba "
                        "realizuje jeden z nich): napisz to wprost i nie wymieniaj ich jako zajęć obowiązkowych")
    return problems


# Nazwa formularza w cudzysłowie („Wniosek o …”, „Podanie o …”, „Oświadczenie …”).
_FORM_NAME = re.compile(r"[„\"']([^”\"']{6,160})[”\"']")
_FORM_WORD = re.compile(r"\b(?:wniosek|wniosku|podani\w*|formularz\w*|oświadczeni\w*|druk\w*|skierowani\w*)\b",
                        re.IGNORECASE)


def _form_key(text: str) -> set[str]:
    return {word[:5] for word in re.findall(r"\w{4,}", text.lower())} - {"wnios", "podan", "formu", "druku"}


def foreign_forms(text: str, hint: Hint) -> list[str]:
    """Nazwy formularzy w cudzysłowie, których nie ma w wykazie z wskazówki („wniosek o dopuszczenie do obrony” przy
    pytaniu o urlop — ze strony wydziału o pracy dyplomowej)."""
    titles = [_form_key(title) for title in hint.expected]
    found = []
    for name in _FORM_NAME.findall(text):
        if not _FORM_WORD.search(name):
            continue
        own = _form_key(name)
        if own and not any(len(own & title) >= max(1, min(len(own), len(title)) // 2) for title in titles):
            found.append(name)
    return found


def form_problems(text: str, hint: Hint) -> list[str]:
    """Formularz z wykazu (answering/faculty.py): odpowiedź ma podać jego nazwę i nie podawać formularzy spoza wykazu."""
    if not hint.expected:
        return []
    problems = [f"„{name}” to inny formularz niż w wykazie — podaj formularz z wykazu: „{hint.expected[0]}”"
                for name in foreign_forms(text, hint)]
    if not any(len(_form_key(title) - _stems_of(text)) == 0 for title in hint.expected):
        problems.append(f"podaj dokładną nazwę formularza z wykazu: „{hint.expected[0]}”")
    return problems


def _stems_of(text: str) -> set[str]:
    return {word[:5] for word in re.findall(r"\w{4,}", text.lower())}


def strip_foreign_forms(text: str, hint: Hint) -> tuple[str, list[str]]:
    """Odpowiedź bez zdań z formularzem spoza wykazu (po poprawce, gdy model go nie usunął)."""
    removed = []
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        if foreign_forms(sentence, hint):
            removed.append(sentence)
            text = text.replace(sentence, "", 1)
    return re.sub(r"\s{2,}", " ", text).strip(), removed


# Odesłanie do profilu osoby pytającej — przy cudzych studiach (inna osoba, inny kierunek) mylące.
_OWN_PROFILE = re.compile(r"Twoje\s+studia|w\s+Twoim\s+profilu", re.IGNORECASE)


def strip_own_profile(text: str) -> tuple[str, list[str]]:
    """Odpowiedź o cudzych studiach bez zdań odsyłających do „Twoje studia” albo profilu osoby pytającej (także
    w tekście modelu). Linie listy zostają; usuwane jest tylko zdanie z odesłaniem."""
    removed = []
    lines = []
    for line in text.split("\n"):
        kept = []
        for sentence in re.split(r"(?<=[.!?])\s+", line):
            if _OWN_PROFILE.search(sentence):
                removed.append(sentence)
            else:
                kept.append(sentence)
        lines.append(" ".join(kept))
    return ("\n".join(lines).strip() if removed else text), removed


def strip_course_rules(text: str, hint: Hint) -> tuple[str, list[str]]:
    """Odpowiedź bez zdań z zasadą regulaminową bez podstawy (po poprawce, gdy model ich nie usunął)."""
    removed = _unsupported_rules(text, hint)
    for sentence in removed:
        text = re.sub(r"\s*" + re.escape(sentence).replace(r"\ ", r"\s+"), "", text, count=1)
    return text.strip(), removed


# Kwota w złotych w odpowiedzi („1620 zł”, „1 620,00 zł”, „27 zł za godzinę”).
_MONEY = re.compile(r"(\d{1,3}(?:[  ]\d{3})+|\d+)(?:[,.](\d{1,2}))?\s*(?:zł|złotych|PLN)\b", re.IGNORECASE)
# Opłata liczona od punktów ECTS („5 ECTS × …”, „za każdy punkt ECTS”, „… zł za punkt”).
_PER_ECTS = re.compile(r"\bECTS\s*[×x*]|[×x*]\s*\d+\s*(?:punkt\w*\s+)?ECTS|\bza\s+(?:każdy\s+|1\s+)?punkt\w*(?:\s+ECTS)?\b"
                       r"|zł\w*\s+za\s+(?:każdy\s+)?punkt", re.IGNORECASE)


def missing_amounts(text: str, hint: Hint) -> list[str]:
    """Kwoty wyliczone w kodzie (answering/fees.py), których odpowiedź nie podaje."""
    found = numbers(text)
    return [value for value in hint.expected if _canonical(value) not in found]


def fee_problems(text: str, hint: Hint) -> list[str]:
    """Kontrola liczb w odpowiedzi o opłatę za powtarzanie (wyliczenie w answering/fees.py): wyliczone kwoty muszą
    paść, inne kwoty w złotych nie mogą (poza stawkami i kwotami z wyliczenia), a opłata nie może zależeć od ECTS."""
    problems = []
    found = {_canonical((amount + ("," + cents if cents else "")).replace(" ", "").replace(" ", ""))
             for amount, cents in _MONEY.findall(text)}
    allowed = set(map(_canonical, hint.allowed))
    if missing_amounts(text, hint):
        problems.append("podaj kwotę wyliczoną we wskazówce przy pytaniu (liczba godzin × stawka godzinowa): "
                        + ", ".join(f"{value} zł" for value in hint.expected))
    if allowed and (other := sorted(found - allowed)):
        problems.append(f"kwoty {', '.join(f'{value} zł' for value in other)} nie wynikają z wyliczenia opłaty "
                        "(liczba godzin × stawka godzinowa ze wskazówki przy pytaniu): podaj tylko kwoty z wyliczenia")
    if _PER_ECTS.search(text):
        problems.append("opłata za powtarzanie zajęć nie zależy od punktów ECTS (zasady pobierania opłat, § 16): "
                        "nie licz jej od ECTS — tylko liczba godzin × stawka godzinowa")
    return problems


def _mentions_point(point: str, chosen: str, lead: str, answer: str) -> bool:
    """Odpowiedź podaje punkt innej sytuacji: co najmniej dwa (i połowa) rdzenie wyrazów, które ma tylko ten punkt —
    nie wybrany punkt ani wstęp („zaliczy co najmniej pierwszy rok …” obok „studiuje na pierwszym roku …”)."""
    own = _stems(point) - _stems(chosen) - _stems(lead)
    found = own & _stems(answer)
    return len(found) >= 2 and len(found) >= len(own) / 2


def _first_sentence(text: str) -> str:
    """Pierwsze zdanie odpowiedzi (bez odwołań [n]); kropka po skrócie albo w liczbie nie kończy zdania."""
    plain = _MARKER.sub("", text).strip()
    for part in _SENTENCE_BREAK.split(plain):
        if part.strip():
            return part
    return plain


# Wstęp do warunków łącznych: „pod warunkiem, że spełnił niżej wymienione warunki:”, „spełniający łącznie warunki:”.
# Wyliczenie możliwości („w przypadku: 1) choroby, 2) …”) nim nie jest.
_CONDITIONS = re.compile(
    r"pod warunkiem,? że[^.;:]{0,80}:"  # „pod warunkiem, że spełnił niżej wymienione warunki:”
    r"|spełni\w*[^.;:]{0,40}(?:warunk|wymaga)\w*:"  # „spełnia łącznie następujące warunki:”
    r"|\bwarunk(?:iem|ami)\b[^.;:]{0,80}\b(?:jest|są):"  # „Warunkiem dopuszczenia do obrony pracy dyplomowej jest:”
    r"|występują łącznie:",
    re.IGNORECASE)
_ALTERNATIVES = re.compile(r"\bjed(?:en|nego|nym)\s+z\b|co najmniej jed|\bktór\w*kolwiek|\blub\b", re.IGNORECASE)
_POINT = re.compile(r"(?:^|\n)\s*(\d+)\)\s+")
_LIST_LINE = re.compile(r"^\s*[-–•]\s+\S", re.MULTILINE)  # punkt listy w odpowiedzi


# Wyrazy pytań o wymagania, które same nie mówią, jakiej sprawy dotyczy pytanie.
_GENERIC = {"trzeb", "potrz", "wymag", "musze", "musis", "należ", "warun", "minim", "wysta", "stude", "studi",
            "dosta", "otrzy", "uzysk", "jakie"}


_INLINE_LIST = re.compile(r":[ \t]+-[ \t]+([^\n]+)")
_INLINE_ITEM = re.compile(r"[,;]?[ \t]+-[ \t]+(?=[„\"a-ząćęłńóśźż])")


def list_lines(text: str) -> str:
    """Wyliczenie po dwukropku zapisane przez model w jednej linii („Pozostałe warunki to: - a, - b, - c.”) w osobnych
    liniach („- a” …), tak jak lista ma wyglądać w aplikacji. Pojedynczy myślnik po dwukropku zostaje."""
    def split(match: re.Match[str]) -> str:
        items = _INLINE_ITEM.split(match.group(1))
        if len(items) < 2:
            return match.group(0)
        return ":\n" + "\n".join(f"- {item.strip()}" for item in items)

    return _INLINE_LIST.sub(split, text)


def joint_conditions(provision: str) -> tuple[str, list[str]] | None:
    """Wstęp i punkty warunków, które trzeba spełnić łącznie („pod warunkiem, że spełnił niżej wymienione warunki:
    1) … 2) …”); None, gdy przepis ich nie stawia albo wystarczy jeden z warunków."""
    lead = _CONDITIONS.search(provision)
    if lead is None or not _POINT.match(provision, lead.end()) or _ALTERNATIVES.search(lead.group(0)):
        return None  # „spełnia jeden z następujących warunków:” — wystarczy którykolwiek
    points = [point.strip(" ;.\n") for point in _POINT.split(provision[lead.end():])[2::2]]
    return (provision[: lead.end()], points) if len(points) >= 2 else None


def partial_conditions(provision: str, answer: str) -> list[str] | None:
    """Punkty z warunkami łącznymi, których odpowiedź nie obejmuje — gdy obejmuje co najmniej jeden (czyli mówi o tych
    warunkach), a nie wszystkie; inaczej None. Bez przepisów „spełni odpowiednio następujące warunki”: ich punkty
    dotyczą różnych sytuacji (lat studiów), więc wystarczy istota warunku, a nie wszystkie punkty naraz."""
    found = joint_conditions(provision)
    if found is None or re.search(r"\bodpowiednio\b", found[0], re.IGNORECASE):
        return None
    missing = [point for point in found[1] if not _covered(point, found[0], answer)]
    return missing if 0 < len(missing) < len(found[1]) else None


def _named(text: str, labels: dict[str, list[int]]) -> list[int]:
    """Przepisy z listy wymienione w tekście z nazwy („określone w § 31 ust. 4”), gdy nazwa wskazuje jeden przepis."""
    flat = " ".join(text.split())
    found = []
    for label, numbers_ in labels.items():
        # Bez „§ 31 ust. 45”, „§ 31 ust. 4a” i bez „§ 31”, gdy po nim idzie „ust.” innego przepisu.
        mentioned = re.search(re.escape(label) + r"(?!\d|[a-z]\b|\s*(?:ust|pkt|lit)\b)", flat)
        if label.startswith(("§", "art.")) and len(numbers_) == 1 and mentioned:
            found.append(numbers_[0])
    return found


# Ogólnik w miejscu warunków: „spełnić inne wymagania określone w przepisach”, „pozostałe warunki z § 31”, „warunki
# wskazane w regulaminie”. Nie: „inne warunki, takie jak …”, „pozostałe warunki: …” (wymienia je) ani „nie ma innych
# warunków”.
_VAGUE = re.compile(
    r"\b(?:inn|pozostał|dodatkow)\w*\s+(?:wymaga|warunk|kryteri)\w*"
    r"(?![^.\n]{0,12}(?::|\btak\w*\s+jak\b|\bm\.\s?in\.|\bczyli\b|\bnp\.|\bw tym\b))"
    r"|\b(?:wymaga|warunk|kryteri)\w*\s+(?:określon|wskazan|wymienion|zawart|przewidzian)\w*\s+w\s+"
    r"(?:przepisach|regulamin\w*|ustaw\w*|§|art\.|\[)",
    re.IGNORECASE)
_SUBJECT = re.compile(r"^.*?\b(?:któr[yaeą]|kto)\b\s*", re.IGNORECASE | re.DOTALL)
_TAIL = re.compile(r",?\s*(?:oraz|i|a także)?\s*spełni\w*\s+(?:odpowiednio\s+)?(?:\w+\s+){0,3}(?:warunk|wymaga)\w*:$",
                   re.IGNORECASE)


def vague_conditions(text: str, listed: list[Source], citations: dict[int, str | None],
                     labels: dict[str, list[int]], context: str) -> list[tuple[str, int]]:
    """Ogólnik zamiast warunków z przepisu, który je wymienia: prośby o poprawkę z pominiętymi warunkami i numer
    przepisu. Przepis to ten wskazany w zdaniu z ogólnikiem ([n] albo „§ 31 ust. 4”), a bez wskazania — przepis
    z warunkami łącznymi tej samej sprawy z listy. Przy „spełni odpowiednio następujące warunki” (punkty dla różnych
    lat studiów) prosimy o istotę warunku, np. zaliczenie co najmniej pierwszego roku, bez wyliczania wszystkich
    punktów."""
    by_number = {source.number: source for source in listed}
    works = {by_number[n].hit.entry.work for n in citations if n in by_number}
    problems: list[tuple[str, int]] = []
    # Zdanie kończy się przed wielką literą: „pozostałe warunki z § 54 ust. 3 [1]” to jedno zdanie mimo „ust.”.
    for sentence in re.split(r"(?<=[.!?])\s+(?=[A-ZĄĆĘŁŃÓŚŹŻ„])|\n+", text):
        match = _VAGUE.search(sentence)
        # „Przepisy nie stawiają innych warunków” to nie ogólnik (ale „średnia nie niższa niż 4,600 i pozostałe
        # warunki” — tak): przeczenie najwyżej dwa wyrazy przed nim.
        if match is None or re.search(r"\b(?:nie|brak)\s+(?:\w+\s+){0,2}$", sentence[: match.start()], re.IGNORECASE):
            continue
        targets = [n for n in markers(sentence) if n in by_number] + _named(sentence, labels)
        if not targets:
            targets = [s.number for s in listed if s.hit.entry.work in works and joint_conditions(s.hit.entry.text)
                       and len(_stems(s.hit.entry.text) & _stems(context) - _GENERIC) >= 2]
        for number in dict.fromkeys(targets):
            found = joint_conditions(by_number[number].hit.entry.text)
            if found is None or number in {n for _, n in problems}:
                continue
            lead = _lead(found)
            phrase = " ".join(match.group(0).split())
            if re.search(r"\bodpowiednio\b", lead, re.IGNORECASE):
                wanted = _essence(found, text)
                if wanted:
                    problems.append((f"ogólnik „{phrase}” zamiast warunków z przepisu [{number}]: nazwij je wprost, "
                                     f"z odwołaniem [{number}] — {' oraz '.join(wanted)}", number))
                continue
            omitted = [point for point in found[1] if not _covered(point, found[0], text)]
            if omitted:
                problems.append((f"ogólnik „{phrase}” zamiast warunków z przepisu [{number}]: nazwij je wprost, "
                                 f"z odwołaniem [{number}] („{lead}” {'; '.join(_beginning(p) for p in omitted)})",
                                 number))
    return problems


def _lead(found: tuple[str, list[str]]) -> str:
    """Wstęp warunków bez numeru ustępu: „Stypendium rektora … może otrzymać student, który zajmie … oraz spełni …:”."""
    return re.sub(r"^\s*\d+[a-z]?\.\s*", "", found[0].rsplit("\n", 1)[-1]).strip()


def _essence(found: tuple[str, list[str]], answer: str) -> list[str]:
    """Czego brakuje w odpowiedzi z przepisu „… spełni odpowiednio następujące warunki: 1) … 2) …”: rdzeń wstępu
    („zajmie odpowiednie miejsce na liście rankingowej”), gdy odpowiedź go nie podaje, i istota warunków (pierwszy
    punkt, np. „zaliczy co najmniej pierwszy rok studiów”), gdy nie podaje żadnego — bez wyliczania punktów dla
    poszczególnych lat studiów."""
    core = _TAIL.sub("", _SUBJECT.sub("", _lead(found))).strip(" ,")
    wanted = []
    if core and len(_stems(core) & _stems(answer) - _GENERIC) < 2:
        wanted.append(f"„{core}”")
    if not any(_covered(point, found[0], answer) for point in found[1]):
        wanted.append(f"istotę pozostałych warunków jednym zdaniem, np. „{_beginning(found[1][0], 10)}”, bez wyliczania "
                      "punktów dla poszczególnych lat studiów i bez ogólników w rodzaju „inne wymagania określone "
                      "w regulaminie”")
    return wanted


def _covered(point: str, lead: str, answer: str) -> bool:
    """Odpowiedź obejmuje punkt, gdy zawiera co najmniej 30% (i nie mniej niż dwa) rdzeni jego wyrazów, pomijając
    wyrazy ze wstępu („dyplom”, „warunki”), wspólne dla wszystkich punktów."""
    own = _stems(point) - _stems(lead)
    return bool(own) and len(own & _stems(answer)) >= max(2, 0.3 * len(own))


def neutral_forms(text: str) -> str:
    """Formy zdradzające płeć zamienione bez pytania modelu: 2. osoba — obie formy („Jeśli ukończyłeś/ukończyłaś
    studia…”, „mógłbyś/mogłabyś”), model o sobie — forma bezosobowa („Nie znaleziono przepisu”)."""
    text = _SECOND_PERSON.sub(_both_forms, text)

    def impersonal(match: re.Match[str]) -> str:
        word = _IMPERSONAL[match.group(1).lower()]
        return word.capitalize() if match.group(0)[0].isupper() else word

    return _FIRST_PERSON.sub(impersonal, text)


def _both_forms(match: re.Match[str]) -> str:
    stem, ending = match.group(1), match.group(2)
    lower = stem.lower()
    if ending in ("łeś", "łbyś"):  # forma męska → żeńska
        if lower.endswith("szed"):  # „poszedłeś” / „poszłaś”, „wszedłeś” / „weszłaś”
            prefix = stem[:-4]
            other = prefix + ("esz" if prefix.lower() in _SZEDL_E else "sz")
        elif lower.endswith("ą"):  # „wziąłeś” / „wzięłaś”
            other = stem[:-1] + "ę"
        elif lower.endswith("móg"):  # „mógłbyś” / „mogłabyś”
            other = stem[:-2] + "og"
        else:
            other = stem
        return f"{match.group(0)}/{other}{'łaś' if ending == 'łeś' else 'łabyś'}"
    if lower.endswith("esz") and stem[:-3].lower() in _SZEDL_E:  # „weszłaś” / „wszedłeś”
        other = stem[:-3] + "szed"
    elif lower.endswith("sz") and len(stem) > 2:  # „poszłaś” / „poszedłeś”
        other = stem[:-2] + "szed"
    elif lower.endswith("ę"):
        other = stem[:-1] + "ą"
    elif lower.endswith("mog") and ending == "łabyś":
        other = stem[:-2] + "óg"
    else:
        other = stem
    return f"{other}{'łeś' if ending == 'łaś' else 'łbyś'}/{match.group(0)}"


_SENTENCE_END = re.compile(r"(?<=[.!?])\s+|\n+")
NEIGHBOUR_MIN = 6  # najmniej wspólnych rdzeni zdania z przepisem, którego odpowiedź nie wskazuje


def neighbour_sources(text: str, listed: list[Source], citations: dict[int, str | None]) -> list[int]:
    """Przepisy z paragrafu cytowanego przepisu, z których wyraźnie pochodzi treść zdania odpowiedzi, choć odpowiedź
    ich nie wskazuje (P020: „Lista jest uszeregowana od najwyższej do najniższej…” to § 37 ust. 5, a odwołania były
    do ust. 1 i 2, bo cały paragraf był w prompcie jako kontekst). Wymagamy wyraźnej przewagi nad wskazanymi."""
    by_number = {source.number: source for source in listed}
    cited = [number for number in citations if number in by_number]
    paragraphs = {(by_number[n].hit.entry.work, by_number[n].hit.entry.parent) for n in cited}
    candidates = [s for s in listed if s.number not in citations
                  and (s.hit.entry.work, s.hit.entry.parent) in paragraphs]
    added: list[int] = []
    for sentence in _SENTENCE_END.split(text):
        own = _stems(_MARKER.sub("", sentence))
        if len(own) < NEIGHBOUR_MIN or not candidates:
            continue
        marked = [n for n in markers(sentence) if n in by_number] or cited
        best = max(candidates, key=lambda s: len(own & _stems(s.hit.entry.text)))
        overlap = len(own & _stems(best.hit.entry.text))
        strongest = max((len(own & _stems(by_number[n].hit.entry.text)) for n in marked), default=0)
        if overlap >= NEIGHBOUR_MIN and overlap >= 2 * strongest and best.number not in added:
            added.append(best.number)
    return added


def _stems(text: str) -> set[str]:
    """Przybliżone rdzenie wyrazów (pierwsze 5 liter wyrazów co najmniej pięcioliterowych): „dyplomową” i „dyplom”
    → „dyplo”; odmiana nie przeszkadza w porównaniu."""
    return {word[:5] for word in re.findall(r"[^\W\d_]{5,}", text.lower())}


def _beginning(point: str, words: int = 14) -> str:
    parts = point.split()
    return " ".join(parts[:words]) + ("…" if len(parts) > words else "")


_SEMESTER_STEM = {"zimowy": "zimow", "letni": "letni"}
PERIOD_TAG = re.compile(r"\s*\((?:okres porównania|nie obowiązuje w żadnym z porównywanych okresów)[^)]*\)",
                         re.IGNORECASE)


def period_sentences(text: str, period: Period) -> list[str]:
    """Zdania odpowiedzi o okresie: z jego rokiem akademickim („2025/2026”, „2025/26”) i rodzajem semestru
    („w semestrze zimowym 2025/2026”, „w semestrze zimowym i letnim 2024/2025”)."""
    first = period.start.year if period.start.month >= 10 else period.start.year - 1
    cycle = re.compile(rf"\b{first}\s*/\s*(?:{first + 1}|{(first + 1) % 100:02d})\b")
    stem = _SEMESTER_STEM[period.label.split()[1]]
    return [sentence for sentence in re.split(r"(?<=[.!?])\s+|\n+", text)
            if cycle.search(sentence) and stem in sentence.lower()]


def mentions_period(text: str, period: Period) -> bool:
    return bool(period_sentences(text, period))


# Zdanie mówiące, że dla okresu nie ma danych („przepisy nie podają wysokości”, „brak danych”).
_NO_DATA = re.compile(r"\bnie\s+(?:ma\b|było\b|podaj\w*|określa\w*|zawiera\w*|obejmuj\w*|wskazuj\w*|znaleziono)|\bbrak\w*\b",
                      re.IGNORECASE)


def period_problems(text: str, periods: list[tuple[Period, list[Source]]], cited: list[Source],
                    context: str = "") -> list[str]:
    """Kontrole odpowiedzi porównawczej: każdy okres jest omówiony, a to, co odpowiedź mówi o okresie, opiera się na
    cytowanym przepisie z tego okresu — albo zdanie mówi wprost, że danych nie ma. Liczby w zdaniu o okresie muszą być
    w cytowanych przepisach z okresów, o których to zdanie mówi (zdanie o dwóch okresach — w przepisach któregoś z
    nich). Bielik pomijał okres przy czterech semestrach, pisał, że kwota w semestrze bez porozumienia w systemie
    „jest taka sama”, i przypisywał semestrom 2023/2024 kwotę z porozumienia na 2024/2025."""
    problems = []
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", text):
        about = [period for period, _ in periods if sentence in period_sentences(text, period)]
        backing = [source for source in cited if covered(source.hit, about)]
        if not about or not backing:
            continue  # zdanie bez okresu albo okres bez przepisu (osobny problem niżej)
        own = " ".join(f"{period.label} {polish_date(period.start)} {polish_date(period.end)}" for period in about)
        known = numbers(" ".join(f"{s.hit.entry.text} {validity(s.hit)}" for s in backing) + f" {own} {context}")
        labels = ", ".join(period.label for period in about)
        problems += [f"liczby {value} w zdaniu o okresie {labels} nie ma w cytowanych przepisach z tego okresu: podaj "
                     "dla tego okresu tylko to, co mówią przepisy z tego okresu, albo napisz, że dla niego w dokumentach "
                     "dostępnych w systemie nie ma tych danych" for value in sorted(numbers(sentence) - known)
                     if _checked_number(value)]
    for period, found in periods:
        sentences = period_sentences(text, period)
        if not sentences:
            where = f" — co mówi o nim przepis [{found[0].number}] —" if found else ""
            problems.append(f"odpowiedź pomija okres {period.label}: dopisz osobne zdanie o tym okresie{where} albo, "
                            "gdy przepisy z listy nie podają dla niego tego, o co pyta pytanie, napisz, że dla tego "
                            "okresu w dokumentach dostępnych w systemie nie ma tych danych")
        elif not any(covered(source.hit, [period]) for source in cited) and not any(map(_NO_DATA.search, sentences)):
            problems.append(f"odpowiedź mówi o okresie {period.label}, ale żaden cytowany przepis nie obowiązywał w tym "
                            "okresie: wskaż przepis z tego okresu (przy przepisach podano „okres porównania”) albo "
                            "napisz, że dla tego okresu w dokumentach dostępnych w systemie nie ma tych danych; nie "
                            "przenoś na ten okres kwot ani warunków z innych okresów")
    return problems


# Granica zdań: kropka, wykrzyknik albo pytajnik i nowe zdanie od wielkiej litery („2024 r. W semestrze…”), a nie
# skrót w środku zdania („§ 5 ust. 1”, „od 1 października 2024 r. do…”, „ul. Powstańców”, „np. Portugalia”).
# Separator w grupie — tekst wraca bez zmian.
# Jednoliterowy skrót poza „r.” („p. I” — piętro) też nie kończy zdania, a liczba rzymska nie zaczyna nowego.
_INSIDE = ("ul", "im", "np", "prof", "dr", "św", "al", "pl", "tzw", "tj", "ok", "godz", "mgr", "inż", "hab", "in", "zob")
_SENTENCE_BREAK = re.compile("(" + "".join(rf"(?<!\b{word}\.)" for word in _INSIDE)
                             + r"(?<!\b[a-qs-ząćęłńóśźż]\.)(?<=[.!?])\s+(?=[A-ZĄĆĘŁŃÓŚŹŻ„(])(?![IVX]+\b))")
_ENDING = re.compile(r"^(.*?)([.!?:;…]*)(\s*)$", re.DOTALL)
# Zdanie kończy się skrótem („28 lutego 2025 r.”, „itp.”): odwołanie po kropce skrótu, żeby jej nie zgubić.
_ABBREVIATION_END = re.compile(r"\b(?:r|itp|itd|tzw|np|ust|pkt|lit|tj|ok|godz|zm|poz|nr|art|im|ul|al|pl|zob)\.$",
                               re.IGNORECASE)
MAX_ATTACHED = 2


def attach_markers(text: str, cited: list[Source], quotes: dict[int, str | None], periods: list[Period],
                   context: str = "") -> str:
    """Odwołania [n] dopisane do zdań, które ich nie mają, a podają liczby (kwoty, daty, procenty): do cytowanych
    przepisów, w których te liczby są — w odpowiedzi porównawczej tylko do przepisów z okresów, o których mówi zdanie.
    Zdanie bez liczb (poza punktami listy — model stawia odwołanie na końcu listy) dostaje przepis, którego treść
    wyraźnie powtarza (`_by_content`). Bielik w porównaniach, a często też przy kwotach, pisał odpowiedź bez odwołań,
    więc zdań nie dało się kliknąć. Zdanie o braku danych, liczby z pytania i z oznaczeń okresów nie wskazują
    przepisu; zdanie, którego liczb nie da się przypisać najwyżej dwóm przepisom, zostaje bez odwołania. Zbiór
    cytowanych przepisów się nie zmienia."""
    from_question = numbers(context)
    known = {source.number: numbers(f"{source.hit.entry.text} {validity(source.hit)}") for source in cited}
    quoted = {number: numbers(quote) for number, quote in quotes.items() if quote}
    lines = []
    for line in text.split("\n"):
        point = bool(re.match(r"\s*(?:[-–•*]|\d+[.)])\s", line))
        pieces = _SENTENCE_BREAK.split(line)
        for index in range(0, len(pieces), 2):  # nieparzyste pozycje to separatory
            sentence = pieces[index]
            if not sentence.strip() or _MARKER.search(sentence) or _NO_DATA.search(sentence):
                continue
            about = [period for period in periods if period_sentences(sentence, period)]
            own = " ".join(f"{period.label} {polish_date(period.start)} {polish_date(period.end)}" for period in about)
            wanted = {value for value in numbers(sentence) if _checked_number(value)} - from_question - numbers(own)
            sources = [source for source in cited if not about or covered(source.hit, about)]
            if wanted:
                chosen = _covering(wanted, sources, known, quoted)
            else:
                chosen = [] if point else _by_content(sentence, sources)
            if chosen:
                body, punctuation, space = _ENDING.match(sentence).groups()
                marker = f"[{', '.join(str(number) for number in chosen)}]"
                if _ABBREVIATION_END.search(body + punctuation[:1]):
                    pieces[index] = f"{body}{punctuation} {marker}{space}"
                else:
                    pieces[index] = f"{body} {marker}{punctuation}{space}"
        lines.append("".join(pieces))
    return "\n".join(lines)


def _by_content(sentence: str, sources: list[Source]) -> list[int]:
    """Zdanie bez liczb: przepis, którego treść wyraźnie powtarza — jak przy sąsiednim ustępie co najmniej
    `NEIGHBOUR_MIN` wspólnych rdzeni i dwa razy więcej niż z następnym przepisem („pod warunkiem zaliczenia co najmniej
    pierwszego roku studiów” → § 46 ust. 8); inaczej bez odwołania."""
    own = _stems(sentence) - _GENERIC
    if len(own) < NEIGHBOUR_MIN:
        return []
    scored = sorted(((len(own & _stems(source.hit.entry.text)), source.number) for source in sources), reverse=True)
    if scored and scored[0][0] >= NEIGHBOUR_MIN and (len(scored) == 1 or scored[0][0] >= 2 * scored[1][0]):
        return [scored[0][1]]
    return []


def _covering(wanted: set[str], sources: list[Source], known: dict[int, set[str]],
              quoted: dict[int, set[str]]) -> list[int]:
    """Numery przepisów, w których są wszystkie liczby zdania: jeden albo dwa przepisy z każdą z nich (przy kilku —
    te z liczbami w potwierdzonym cytacie), a gdy żaden nie ma wszystkich — jedyna para, która razem je ma i w której
    każdy przepis wnosi coś swojego („wzrosło z 1300 zł do 1350 zł”)."""
    full = [source.number for source in sources if wanted <= known[source.number]]
    if full:
        if len(full) > MAX_ATTACHED:
            full = [number for number in full if wanted <= quoted.get(number, set())]
        return sorted(full) if 1 <= len(full) <= MAX_ATTACHED else []  # w wielu przepisach — nie wiadomo, który
    pairs = [(first.number, second.number) for first, second in combinations(sources, 2)
             if wanted <= known[first.number] | known[second.number]
             and wanted & known[first.number] - known[second.number]
             and wanted & known[second.number] - known[first.number]]
    return sorted(pairs[0]) if len(pairs) == 1 else []


def contains(text: str, quote: str, exact: bool = False) -> bool:
    """Czy cytat występuje w tekście: dosłownie (po ujednoliceniu odstępów, interpunkcji i wielkości liter) albo,
    gdy nie `exact`, z drobnymi różnicami — co najmniej 85% słów cytatu w tej samej kolejności, a różnice nie
    dotyczą liczb (cytat „od 1 marca 2025 r.” nie potwierdza porozumienia, w którym jest „od 1 marca 2026 r.”)."""
    quote_words, text_words = _words(quote), _words(text)
    if not quote_words:
        return False
    if " ".join(quote_words) in " ".join(text_words):
        return True
    if exact:
        return False
    blocks = SequenceMatcher(None, quote_words, text_words, autojunk=False).get_matching_blocks()
    if sum(block.size for block in blocks) < 0.85 * len(quote_words):
        return False
    matched = {index for block in blocks for index in range(block.a, block.a + block.size)}
    return not any(word.isdigit() for index, word in enumerate(quote_words) if index not in matched)


def markers(text: str) -> list[int]:
    return [int(number) for match in _MARKER.finditer(text) for number in re.split(r"\s*[,;]\s*", match.group(1))]


_ENUMERATOR = re.compile(r"(?<![\d,.(])(\d{1,2})[.)]\s+(?=\S)")  # „1. …”, „1) …” — numeracja listy


def without_list_numbers(text: str) -> str:
    """Tekst bez numeracji listy („1. Analiza…, 2. …, 10. …”): tylko pełny ciąg od 1 — pojedyncza liczba na końcu
    zdania („wynosi 15. Następnie…”) zostaje do sprawdzenia."""
    found = {int(match.group(1)) for match in _ENUMERATOR.finditer(text)}
    run = set()
    while len(run) + 1 in found:
        run.add(len(run) + 1)
    if len(run) < 2:
        return text
    return _ENUMERATOR.sub(lambda match: " " if int(match.group(1)) in run else match.group(0), text)


def numbers(text: str) -> set[str]:
    """Liczby z tekstu bez oznaczeń przepisów („§ 54”, „ust. 3”, „[2]”), ujednolicone: „3 650” → „3650”,
    „4,600” → „4,6”."""
    text = _MARKER.sub(" ", _UNIT_NUMBER.sub(" ", text))
    text = _THOUSANDS.sub(lambda match: re.sub(r"\s", "", match.group(0)), text)
    return {_canonical(value) for value in _NUMBER.findall(text)}


def _canonical(value: str) -> str:
    value = value.replace(".", ",")
    return value.rstrip("0").rstrip(",") if "," in value else value


def _checked_number(value: str) -> bool:
    """Sprawdzamy kwoty, średnie, terminy i lata; małe liczby całkowite bywają w tekście słowami („dwa semestry”)."""
    return "," in value or int(value) >= 10


def _renumber(match: re.Match[str], renumbered: dict[int, int]) -> str:
    numbers_in = [int(n) for n in re.split(r"\s*[,;]\s*", match.group(1))]
    return "[" + ", ".join(str(n) for n in dict.fromkeys(renumbered.get(n, n) for n in numbers_in)) + "]"


def _words(text: str) -> list[str]:
    return re.findall(r"\w+", text.lower())


# --- ostrzeżenia ---


@dataclass
class Metadata:
    """Stany prawne dzieł i podejrzane odesłania z bazy wersji (do ostrzeżeń pod odpowiedzią)."""

    # dzieło → (od, do, oczekujące akty, tekst z dnia, przepisy dotknięte zmianami albo None — dowolne)
    states: dict[str, list[tuple[date, date | None, list[str], date | None, list[str] | None]]]
    suspicious: dict[int, list[tuple[str, str, str]]]  # przepis → (odesłanie, przepis docelowy, powód)

    @classmethod
    def load(cls, db_path: Path) -> Metadata:
        db = sqlite3.connect(db_path)
        states: dict[str, list] = {}
        query = ("SELECT s.work, s.start, s.end, s.pending, d.act_date, s.scope FROM states s LEFT JOIN documents d "
                 "ON d.id = s.source WHERE s.cycle IS NULL AND s.approximate = 1")
        for work, start, end, pending, source_date, scope in db.execute(query):
            states.setdefault(work, []).append((date.fromisoformat(start), date.fromisoformat(end) if end else None,
                                                json.loads(pending or "[]"),
                                                date.fromisoformat(source_date) if source_date else None,
                                                None if scope is None else json.loads(scope)))
        suspicious: dict[int, list[tuple[str, str, str]]] = {}
        query = "SELECT provision, raw, target_unit, suspicious FROM refs WHERE suspicious IS NOT NULL"
        for provision, raw, target, reason in db.execute(query):
            suspicious.setdefault(provision, []).append((raw, target, reason))
        db.close()
        return cls(states, suspicious)

    def pending(self, work: str, day: date) -> tuple[list[str], date | None, list[str] | None] | None:
        """Akty, których zmian nie ma w tekście dzieła obowiązującym w dniu `day` (gdy brzmienie jest przybliżone),
        dzień tekstu źródłowego i przepisy, których te zmiany dotyczą (None — dowolne)."""
        for start, end, pending, source_date, scope in self.states.get(work, []):
            if start <= day and (end is None or day < end):
                return pending, source_date, scope
        return None


def warnings(cited: list[Source], day: date, cohort: str | None, metadata: Metadata, catalog: Catalog) -> list[str]:
    """Ostrzeżenia pod odpowiedzią; dokumenty nazwane krótko („Regulamin studiów”), jak w podstawie prawnej."""

    def named(source: Source) -> str:
        return people_heading(source.hit.entry, catalog.short.get(source.hit.entry.work, source.title))

    found: list[str] = []
    upcoming: dict[tuple[str, str, str], list[Source]] = {}  # ustępy jednego artykułu w jednym ostrzeżeniu
    for source in cited:
        if source.hit.upcoming:
            upcoming.setdefault((source.hit.entry.work, source.hit.entry.parent, validity(source.hit)), []).append(source)
    for (_, _, state), group in upcoming.items():
        found.append(_sentence(f"{_joined_headings(group, named)}: {state.removeprefix('JESZCZE NIE OBOWIĄZUJE: ')}"))
    # Bez ostrzeżenia „brzmienie zmieniło się niedawno” (usunięte 8.11.2026): przy Regulaminie świadczeń, zmienianym
    # co semestr, pojawiało się pod większością odpowiedzi, a okres obowiązywania i tak widać przy każdym przepisie
    # i w historii brzmień w panelu.
    for source in cited:
        entry = source.hit.entry
        for raw, target, reason in metadata.suspicious.get(entry.provision, []):
            likely = likely_target(entry, target, reason, catalog)
            hint = f"; chodzi prawdopodobnie o {likely}" if likely else ""
            found.append(f"{named(source)}: odesłanie „{raw}” wygląda na błąd w samym przepisie ({reason}{hint}).")
        if entry.cohort and not cohort:
            found.append(f"{named(source)}: przepis dotyczy tylko części studentów („{entry.cohort}”).")
    for work in dict.fromkeys(s.hit.entry.work for s in cited if s.hit.entry.kind == "przepis"):
        approximate = metadata.pending(work, day)
        if approximate and approximate[0]:
            pending, source_date, scope = approximate
            # Pliki z własnym okresem (cenniki, porozumienia) to osobne dokumenty: nienaniesione zmiany tekstu
            # głównego (np. regulaminu domów studenckich) ich nie dotyczą.
            units = [s.hit.entry.unit for s in cited if s.hit.entry.work == work and not s.hit.entry.is_file]
            if not units or scope is not None and not any(_within(unit, scope) for unit in units):
                continue  # nienaniesione zmiany dotyczą innych przepisów (np. załączników w osobnych plikach)
            since = f" z {polish_date(source_date)}" if source_date else ""
            found.append(f"{catalog.short.get(work, work)}: na ten dzień baza ma tekst{since} bez zmian wprowadzonych "
                         f"przez: {_act_list(pending)}; brzmienie przepisu może się różnić.")
    return list(dict.fromkeys(found))


def _within(unit: str, scope: list[str]) -> bool:
    """Czy przepis należy do zakresu zmian: „§29” obejmuje „§29/ust8”, „zal8/” — cały załącznik."""
    return any(unit.startswith(item) if item.endswith("/") else unit == item or unit.startswith(item + "/")
               for item in scope)


def likely_target(entry: Entry, target: str, reason: str, catalog: Catalog) -> str | None:
    """Przepis, do którego odesłanie prawdopodobnie miało prowadzić: jedyny w sąsiednich paragrafach (±2) tej samej
    wersji dokumentu, który zawiera brakujące pojęcie (np. „wzór” średniej o paragraf dalej niż skala ocen)."""
    keyword, number = re.search(r"„(\w+)”", reason), re.match(r"§(\d+)", target)
    if keyword is None or number is None:
        return None
    found = {}
    for index in catalog.by_document.get(entry.document, []):
        other = catalog.entries[index]
        paragraph = re.match(r"§(\d+)", other.unit)
        if (other.kind == "przepis" and paragraph and other.provision != entry.provision
                and abs(int(paragraph.group(1)) - int(number.group(1))) <= 2
                and keyword_present(keyword.group(1), other.text)):
            found[other.unit] = other.display
    return next(iter(found.values())) if len(found) == 1 else None


def _sentence(text: str) -> str:
    """Kropka na końcu, bez podwójnej po skrócie „r.”."""
    return text if text.endswith(".") else text + "."


def _joined_headings(group: list[Source], named: Callable[[Source], str]) -> str:
    """„…, art. 179 ust. 1 (brzmienie po zmianie)” i kolejne ustępy → „…, art. 179 ust. 1, 5, 8 (brzmienie po zmianie)”."""
    if len(group) == 1:
        return named(group[0])
    numbers = [re.search(r"\bust\. (\S+)", source.hit.entry.display) for source in group]
    if not all(numbers):
        return "; ".join(named(source) for source in group)
    first = named(group[0])
    joined = ", ".join(match.group(1) for match in numbers)
    return first.replace(f"ust. {numbers[0].group(1)}", f"ust. {joined}", 1)


def _act_list(names: list[str], limit: int = 3) -> str:
    """„DU/2024/1897” → „Dz.U. 2024 poz. 1897”; przy długiej liście pierwsze trzy i liczba pozostałych."""
    readable = [re.sub(r"^DU/(\d{4})/(\d+)$", r"Dz.U. \1 poz. \2", name) for name in names]
    if len(readable) <= limit:
        return ", ".join(readable)
    return ", ".join(readable[:limit]) + f" i {len(readable) - limit} innych"
