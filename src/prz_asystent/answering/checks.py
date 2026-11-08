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
from difflib import SequenceMatcher
from pathlib import Path

from ..retrieval.catalog import Catalog, Entry
from ..versions.references import keyword_present
from . import scoring
from .prompt import Draft, Source, asks_one_requirement, people_heading, validity
from .question import polish_date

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
RECENT_DAYS = 180


@dataclass
class Checked:
    text: str  # odpowiedź z poprawionymi numerami odwołań
    citations: dict[int, str | None]  # numer przepisu → potwierdzony cytat (None: samo odwołanie)
    to_repair: list[str] = field(default_factory=list)  # problemy, o których poprawę prosimy model
    notes: list[str] = field(default_factory=list)  # pozostałe niezgodności (diagnostyka)


def check(draft: Draft, listed: list[Source], context: str) -> Checked:
    """`context`: pytanie i dzień stanu prawnego — liczby z nich też mogą paść w odpowiedzi."""
    by_number = {source.number: source for source in listed}
    citations: dict[int, str | None] = {}
    renumbered: dict[int, int] = {}
    notes: list[str] = []
    for evidence in draft.przepisy:
        source = by_number.get(evidence.nr)
        if source is not None and contains(source.hit.entry.text, evidence.cytat):
            citations.setdefault(source.number, evidence.cytat)
            continue
        owner = next((s for s in listed if contains(s.hit.entry.text, evidence.cytat)), None)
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
    to_repair += [f"liczby {value} nie ma w cytowanych przepisach" for value in numbers(text) - known
                  if _checked_number(value)]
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
    named: set[int] = set()  # przepisy, o których warunki już prosimy (kolejne kontrole ich nie powtarzają)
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
    return Checked(text, dict(sorted(citations.items())), to_repair, notes)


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


def contains(text: str, quote: str) -> bool:
    """Czy cytat występuje w tekście: dosłownie (po ujednoliceniu odstępów i wielkości liter) albo z drobnymi
    różnicami (co najmniej 85% słów cytatu w tej samej kolejności)."""
    quote_words, text_words = _words(quote), _words(text)
    if not quote_words:
        return False
    if " ".join(quote_words) in " ".join(text_words):
        return True
    blocks = SequenceMatcher(None, quote_words, text_words, autojunk=False).get_matching_blocks()
    return sum(block.size for block in blocks) >= 0.85 * len(quote_words)


def markers(text: str) -> list[int]:
    return [int(number) for match in _MARKER.finditer(text) for number in re.split(r"\s*[,;]\s*", match.group(1))]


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
    return "[" + ", ".join(str(renumbered.get(n, n)) for n in numbers_in) + "]"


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
    for source in cited:
        entry = source.hit.entry
        if (not source.hit.upcoming and entry.kind == "przepis" and not entry.cycle and not entry.is_file
                and entry.changed and entry.valid_from and 0 <= (day - entry.valid_from).days <= RECENT_DAYS):
            # Bez aktów według cyklu kształcenia i plików z okresem (cennik na rok, porozumienie na semestr): każdy
            # jest nowy z założenia, a okres widać przy przepisie.
            found.append(f"{named(source)}: brzmienie zmieniło się niedawno (obowiązuje od "
                         f"{polish_date(entry.valid_from)}).")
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
