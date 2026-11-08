"""Pytania o próg albo pojedynczy warunek w sprawach rozstrzyganych punktacją albo listą rankingową (stypendium rektora,
rekrutacja, Erasmus+, miejsca w domach studenckich, nagrody).

Na pytanie „jaką średnią muszę mieć, żeby dostać stypendium rektora?” Bielik podawał sam próg (4,001) i ogólnik
„musisz też spełnić inne wymagania”, choć przepisy z listy mówią więcej: średnia daje najwyżej 100 punktów, doliczają
się punkty za osiągnięcia naukowe, artystyczne i sportowe, a rozstrzyga miejsce na liście rankingowej. Ogólna reguła
w poleceniu systemowym kazała jednak dopisywać warunki także przy pytaniach o opłaty, więc wszystko tutaj wynika
z treści przepisów przekazanych modelowi: podpowiedź przy pytaniu (prompt.answer_messages) i kontrola odpowiedzi
(checks.check) pojawiają się tylko wtedy, gdy przepisy tej sprawy z listy opisują punktację albo listę rankingową.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .prompt import Source

# Punktacja tylko w zwrotach o ocenie: „punkty za wyróżniające wyniki”, „max 100 punktów”, „suma punktów”, „punkty
# kwalifikacyjne”, „metodą punktową”, „punktacja”, „100 pkt”. Nie: „liczba punktów przewidziana w programie studiów”
# (punkty ECTS bez tego słowa), „punkty ECTS”, „ust. 1 pkt 3” (punkt przepisu).
_POINTS = re.compile(
    r"\bpunkt\w*\s+za\b|\b(?:maks\w*|max\.?|najwyżej)\s+\d+\s*(?:punkt\w*|pkt)|\bsum\w*\s+punkt\w*"
    r"|\bpunkt\w*\s+kwalifikacyjn\w*|\bmetod\w*\s+punktow\w*|\bpunktacj\w*|\d\s*pkt\b(?!\.?\s*\d)"
    r"|\b(?:przyzna\w*|otrzym\w*|uzysk\w*)\s+(?:\d+\s+)?punkt\w*\b(?!\s+ECTS)",  # \b: bez cofania do „punktó”
    re.IGNORECASE)
_RANKING = re.compile(r"\branking\w*", re.IGNORECASE)
# Ograniczona liczba miejsc albo świadczeń: „nie więcej niż 10% studentów”, „limit miejsc”, „w ramach limitu”.
_LIMIT = re.compile(r"\bnie więcej niż\s+\d+\s*%|\blimit\w*\s+miejsc|\bw ramach limitu", re.IGNORECASE)
_SCORE = re.compile(r"(\d+)\s*(?:punkt\w*|pkt)\b", re.IGNORECASE)
_ITEM = re.compile(r"(?:^|\n)\s*\d+\)\s+")
_HEAD_END = re.compile(r"\s+[–—-]\s+|:\s|,\s")  # „wyróżniające wyniki w nauce – 100 punktów, z uwzględnieniem ust. 2”
# Wyrazy pytań o wymagania, które same nie mówią, jakiej sprawy dotyczy pytanie (jak w checks).
_GENERIC = {"trzeb", "potrz", "wymag", "musze", "musis", "należ", "warun", "minim", "wysta", "stude", "studi",
            "dosta", "otrzy", "uzysk", "jakie", "jakim", "jakiej"}
_SEARCH = ("wyszukiwanie", "wskazany")  # powody trafień wyszukiwania (pozostałe to kontekst: paragraf, odesłania)

@dataclass
class Category:
    number: int  # numer przepisu z punktacją na liście
    name: str  # „wyróżniające wyniki w nauce”, „osiągnięcia naukowe”
    points: str | None  # najwyższa liczba punktów, np. „100”
    stems: set[str]  # rdzenie, które odróżniają tę kategorię od pozostałych


@dataclass
class Scoring:
    points: list[int]  # numery przepisów z punktacją tej sprawy
    ranking: list[int]  # numery przepisów z listą rankingową
    categories: list[Category]  # kategorie z wyliczenia punktacji (np. wyniki w nauce, osiągnięcia naukowe)
    limit: list[int] = field(default_factory=list)  # numery przepisów z limitem miejsc albo świadczeń

    def criterion(self, text: str) -> Category | None:
        """Kategoria, której dotyczy pytanie: najwięcej wspólnych rdzeni z `text` (pytanie i przepis z progiem);
        None przy remisie albo braku wspólnych rdzeni — wtedy nie zgadujemy."""
        own = stems(text)
        scored = sorted(((len(category.stems & own), index) for index, category in enumerate(self.categories)),
                        reverse=True)
        if not scored or scored[0][0] == 0 or (len(scored) > 1 and scored[1][0] == scored[0][0]):
            return None
        return self.categories[scored[0][1]]


def stems(text: str) -> set[str]:
    """Przybliżone rdzenie (pierwsze 5 liter wyrazów co najmniej pięcioliterowych), jak w checks._stems."""
    return {word[:5] for word in re.findall(r"[^\W\d_]{5,}", text.lower())}


def detect(question: str, listed: list[Source], cited: Iterable[int] = ()) -> Scoring | None:
    """Punktacja i lista rankingowa sprawy, o którą pyta pytanie: przepisy z listy z dokumentu najlepszego wyniku
    wyszukiwania (albo cytowanych przepisów), które dotyczą tematu pytania (co najmniej dwa wspólne rdzenie poza
    wyrazami ogólnymi, np. „stypendium rektora”). Tylko najlepszy wynik: przy pytaniu o dyplom z wyróżnieniem trzecie
    miejsce zajmowała średnia do stypendium rektora z Regulaminu świadczeń, a wspólny rdzeń „wyróż” wystarczał, żeby
    wziąć jego punktację za punktację dyplomu. None, gdy żaden przepis nie opisuje punktacji ani listy rankingowej."""
    hits = sorted((s for s in listed if s.hit.reason.startswith(_SEARCH)), key=lambda s: -s.hit.score)[:1]
    numbers = set(cited)
    works = {s.hit.entry.work for s in hits} | {s.hit.entry.work for s in listed if s.number in numbers}
    topic = stems(question) - _GENERIC
    relevant = [s for s in listed if s.hit.entry.work in works and len(stems(s.hit.entry.text) & topic) >= 2]
    points = [s for s in relevant if _POINTS.search(s.hit.entry.text)]
    ranking = [s.number for s in relevant if _RANKING.search(s.hit.entry.text)]
    if not points and not ranking:
        return None
    limit = [s.number for s in relevant if _LIMIT.search(s.hit.entry.text)]
    return Scoring([s.number for s in points], ranking, [c for s in points for c in _categories(s)], limit)


def _categories(source: Source) -> list[Category]:
    """Punkty wyliczenia z liczbą punktów („1) wyróżniające wyniki w nauce – 100 punktów”): nazwa kategorii i jej
    najwyższa liczba punktów. Wspólny początek nazw („przedstawione przez studenta i uznane przez rektora …
    osiągnięcia naukowe”) skracamy do ostatniego wspólnego wyrazu: „osiągnięcia naukowe”."""
    items = [item.strip() for item in _ITEM.split(source.hit.entry.text)[1:]]
    found = [(_HEAD_END.split(item, 1)[0], score.group(1)) for item in items if (score := _SCORE.search(item))]
    if len(found) < 2:
        return []
    words = [re.sub(r"\s*\([^)]*\)", "", head).split() for head, _ in found]
    names = []
    for own in words:
        common = max((_prefix(own, other) for other in words if other is not own), default=0)
        names.append(" ".join(own[common - 1:] if common >= 3 else own))
    counts: dict[str, int] = {}
    for name in names:
        for stem in stems(name):
            counts[stem] = counts.get(stem, 0) + 1
    return [Category(source.number, name, points, {stem for stem in stems(name) if counts[stem] <= len(names) / 2})
            for name, (_, points) in zip(names, found)]


def _prefix(a: list[str], b: list[str]) -> int:
    length = 0
    while length < min(len(a), len(b)) and a[length].lower() == b[length].lower():
        length += 1
    return length


def _refs(numbers: Iterable[int]) -> str:
    return ", ".join(f"[{number}]" for number in sorted(set(numbers)))


def hint(scoring: Scoring) -> str:
    """Podpowiedź przy pytaniu: tylko elementy, które te przepisy rzeczywiście zawierają."""
    parts = []
    if scoring.ranking:
        parts.append(f"że sam próg nie przesądza o przyznaniu, bo rozstrzyga miejsce na liście rankingowej "
                     f"{_refs(scoring.ranking)}")
    if scoring.categories:
        parts.append(f"ile najwyżej punktów daje to kryterium i jakie inne kryteria albo osiągnięcia doliczają się do "
                     f"wyniku {_refs(c.number for c in scoring.categories)}")
    elif scoring.points:
        parts.append(f"jak liczy się punkty {_refs(scoring.points)}")
    if scoring.limit:
        parts.append(f"jaki jest limit miejsc albo świadczeń {_refs(scoring.limit)}")
    return ("Uwaga: przepisy " + _refs(scoring.points + scoring.ranking) + " opisują ocenę punktową albo listę "
            "rankingową w tej sprawie. Podaj próg, o który pyta pytanie, a potem wyjaśnij krótko, jak działa ocena: "
            + "; ".join(parts) + ". Pisz tylko to, co mówią te przepisy.")


def missing(scoring: Scoring, answer: str, question: str, cited: str = "", skip_ranking: bool = False) -> list[str]:
    """Elementy oceny z przepisów, których odpowiedź nie podaje. Kategorię, której dotyczy próg, poznajemy po pytaniu
    i treści cytowanych przepisów z progiem (`cited`, bez samych przepisów z punktacją); pytanie o punkty („ile punktów
    trzeba zdobyć”) nie dotyczy jednej kategorii. `skip_ranking`: o listę rankingową prosi już inna kontrola."""
    own = stems(answer)
    gaps = []
    if scoring.ranking and not skip_ranking and not any(stem.startswith("ranki") for stem in own):
        gaps.append(f"o przyznaniu rozstrzyga miejsce na liście rankingowej {_refs(scoring.ranking)}")
    asks_points = re.search(r"\bpunkt|\bpkt\b", question, re.IGNORECASE)
    criterion = None if asks_points else scoring.criterion(f"{question} {cited}")
    if criterion and criterion.points and not re.search(rf"(?<!\d){criterion.points}(?!\d)", answer):
        gaps.append(f"kryterium „{criterion.name}” daje najwyżej {criterion.points} pkt [{criterion.number}]")
    others = [c for c in scoring.categories if c is not criterion]
    if criterion and others and not any(c.stems & own for c in others):
        names = ", ".join(c.name for c in others)
        gaps.append(f"do wyniku doliczają się też punkty za: {names} {_refs(c.number for c in others)}")
    return gaps
