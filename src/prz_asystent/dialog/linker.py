"""Linker encji (reports/plan-prawdziwe-ai.md, 5.1): wzmianka zapisana tak, jak napisała ją osoba („sztuczną
inteligęcję”, „Paszkiewcz”, „pracownię problemową 2”), łączona z encjami magazynu studiów.

Wynik to `Pewne` (jedna nazwa bazowa), `Kilka` (kandydaci do odpowiedzi o wszystkich albo do dopytania) albo `Brak`
(najbliższe trafienia do pokazania osobie). Linker niczego nie zgaduje z rozmowy: encja z poprzedniej tury wchodzi
tylko przez odwołanie wskazane przez model (`to_samo`, `numery`), w ugruntowaniu, a nie tutaj (zasada A3).

Normalizacja: małe litery, bez znaków diakrytycznych, liczby rzymskie jako arabskie (numer części rozstrzyga:
„pracownia problemowa 2” nie trafia w „Pracownia problemowa I”). Podobieństwo wyrazów: wspólny rdzeń (odmiana),
skrót będący początkiem wyrazu albo trigramy znaków (literówki). Nazwy potoczne przedmiotów („bazki”, „AiSD”)
i kierunków („MiBM”) — ze słownika danych `corpus/slownik.yaml`.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any

from ..programs.match import expand_course_aliases, mentioned_programs
from ..studia import osoby

PEWNE = 0.80  # pokrycie wzmianki, od którego jedna nazwa bazowa jest pewna
BRAK = 0.55  # poniżej — nie znaleziono
TYPO_PROGRAMME = 0.60  # kierunek: jedyna pasująca nazwa z takim pokryciem to literówka, nie inny kierunek
TOKEN_MIN = 0.55  # podobieństwo wyrazów, od którego wyraz wzmianki jest „w nazwie”
NEAREST = 3

_WORD = re.compile(r"[^\W_]+", re.UNICODE)
_DASH = re.compile(r"\s+[-–]\s+")
_ROMAN = {"i": 1, "ii": 2, "iii": 3, "iv": 4, "v": 5, "vi": 6, "vii": 7, "viii": 8, "ix": 9, "x": 10}
_FOLD = str.maketrans({"ł": "l", "Ł": "l"})
STOP = {"i", "w", "we", "z", "ze", "do", "na", "o", "od", "dla", "oraz", "po", "a", "u", "the", "of", "and", "in",
        "przedmiot", "przedmiotu", "przedmiotem", "przedmioty", "zajecia", "zajec", "kurs", "kursu"}
TITLES = {"dr", "hab", "inz", "prof", "mgr", "lic", "doc", "pan", "pani", "pana", "pania", "panem", "prz", "doktor",
          "doktora", "profesor", "profesora", "magister"}
STRONG_SELF = {("moim", "kierunku"), ("moj", "kierunek"), ("mojego", "kierunku"), ("moich", "studiach"),
               ("moje", "studia"), ("moich", "studiow"), ("moj", "rocznik"), ("moim", "roczniku"),
               ("mojej", "specjalnosci"), ("mojego", "rocznika"), ("na", "moich")}
_SELF = {"moj", "moim", "mojego", "moja", "mojej", "moje", "swoj", "swoim", "swojego", "nasz", "naszym"}
_STUDY_WORDS = ("inzynier", "licencja", "magister", "stacjonar", "niestacjonar", "zaoczn", "dzienn", "studi",
                "kierun", "stopni", "stopien", "pierwsz", "drug")


def letters(text: str) -> list[str]:
    """Wyrazy z liter (bez liczb i podkreślników) w brzmieniu z tekstu."""
    return [word for word in _WORD.findall(text) if not word.isdigit()]


def stems(text: str, length: int = 5) -> frozenset[str]:
    """Rdzenie wyrazów bez znaków diakrytycznych („statystykę” → „staty”), liczby jako „#” (bank przykładów)."""
    return frozenset("#" if word.isdigit() else word[:length] for word in _WORD.findall(fold(text)))


def fold(text: str) -> str:
    """Małe litery bez znaków diakrytycznych („Inżynieria” → „inzynieria”)."""
    text = unicodedata.normalize("NFKD", text.translate(_FOLD).lower())
    return "".join(char for char in text if not unicodedata.combining(char))


@lru_cache(maxsize=50000)
def _trigrams(word: str) -> frozenset[str]:
    padded = f" {word} "
    return frozenset(padded[index:index + 3] for index in range(len(padded) - 2))


def _edits(a: str, b: str) -> int:
    """Odległość edycyjna z przestawieniem sąsiednich liter („logsityki” — „logistyki”: 1)."""
    previous2: list[int] = []
    previous = list(range(len(b) + 1))
    for i, left in enumerate(a, 1):
        current = [i] + [0] * len(b)
        for j, right in enumerate(b, 1):
            current[j] = min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (left != right))
            if i > 1 and j > 1 and left == b[j - 2] and a[i - 2] == right:
                current[j] = min(current[j], previous2[j - 2] + 1)
        previous2, previous = previous, current
    return previous[-1]


@lru_cache(maxsize=200000)
def word_similarity(a: str, b: str) -> float:
    """Podobieństwo dwóch wyrazów po `fold`: ten sam wyraz 1; wspólny rdzeń (odmiana: różnią się tylko końcówki)
    0,95; skrót będący początkiem wyrazu 0,85; inaczej większa z miar: współczynnik Dice trigramów albo odległość
    edycyjna (literówki, także przestawione litery) przy tej samej pierwszej literze."""
    if a == b:
        return 1.0
    shorter, longer = min(len(a), len(b)), max(len(a), len(b))
    prefix = 0
    for left, right in zip(a, b):
        if left != right:
            break
        prefix += 1
    if prefix >= 4 and prefix >= shorter - 2 and prefix >= longer - 3:
        return 0.95
    if prefix >= 7 and prefix >= shorter - 3:
        return 0.90  # ten sam rdzeń, inny przyrostek („matematykę” — „matematyczna”, „statystykę” — „statystyczne”)
    if len(a) >= 3 and b.startswith(a):
        return 0.85
    one, two = _trigrams(a), _trigrams(b)
    dice = 2 * len(one & two) / (len(one) + len(two))
    if dice < TOKEN_MIN and shorter >= 5 and a[0] == b[0] and longer - shorter <= 3:
        # Literówka: najwyżej 1 zmiana w krótkich wyrazach, 2 do 10 liter, 3 w dłuższych („logsityki”,
        # „budownoctwie”, ale nie „botanikę” — „badanie”).
        edits = _edits(a, b)
        if edits <= (1 if longer <= 6 else 2 if longer <= 10 else 3):
            dice = max(dice, 1 - edits / longer - 0.05)
    return dice


@dataclass(frozen=True)
class Nazwa:
    """Nazwa po normalizacji: wyrazy treściowe i numer części."""

    tekst: str
    wyrazy: tuple[str, ...]
    numer: int | None

    @property
    def baza(self) -> str:
        return " ".join(self.wyrazy) + (f" {self.numer}" if self.numer is not None else "")


def _number(token: str, mention: bool) -> int | None:
    if token.isdigit() and len(token) <= 2:
        return int(token)
    if (token.isupper() or mention) and token.lower() in _ROMAN:
        return _ROMAN[token.lower()]
    return None


@lru_cache(maxsize=20000)
def prepare(text: str, mention: bool = False) -> Nazwa:
    """Wyrazy treściowe i numer części: ostatni wyraz członu przed myślnikiem („Przedmiot wybieralny I - Historia
    matematyki” — numer 1), liczba albo liczba rzymska (w nazwach z magazynu tylko wielkimi literami, we wzmiance —
    także małymi, bo osoby piszą „pracownia problemowa ii”)."""
    head, *tail = _DASH.split(text, 1)
    tokens = _WORD.findall(head)
    number = _number(tokens[-1], mention) if len(tokens) > 1 else None
    if number is not None:
        tokens = tokens[:-1]
    words = [fold(token) for token in tokens + [word for part in tail for word in _WORD.findall(part)]]
    words = [word for word in words if word not in STOP and len(word) >= 2 and not word.isdigit()]
    return Nazwa(text, tuple(words), number)


def coverage(mention: Nazwa, name: Nazwa) -> tuple[float, float]:
    """(pokrycie: jaka część wyrazów wzmianki jest w nazwie, ścisłość: jaka część wyrazów nazwy jest we wzmiance)."""
    if not mention.wyrazy or not name.wyrazy:
        return 0.0, 0.0
    if mention.numer is not None and name.numer is not None and mention.numer != name.numer:
        return 0.0, 0.0
    # Pokrycie ważone podobieństwem: wyraz dopasowany słabo (literówka) liczy się mniej niż ten sam wyraz.
    similar = [max(word_similarity(word, own) for own in name.wyrazy) for word in mention.wyrazy]
    found = sum(value if value < 0.95 else 1.0 for value in similar if value >= TOKEN_MIN)
    exact = sum(1 for own in name.wyrazy if max(word_similarity(word, own) for word in mention.wyrazy) >= TOKEN_MIN)
    strict = exact / len(name.wyrazy)
    if name.numer is not None and mention.numer is None:
        strict *= 0.9  # „sieci komputerowe” — każda część jest tak samo dobra, żadna dokładna
    if mention.numer is not None and name.numer is None:
        # Numer części we wzmiance („analiza 1”) to wyraz bez pary w nazwie bez numeru („Analiza macierzowa”).
        return found / (len(mention.wyrazy) + 1), strict
    return found / len(mention.wyrazy), strict


@dataclass(frozen=True)
class Trafienie:
    rodzaj: str  # przedmiot | osoba | kierunek | wydzial | sprawa
    klucz: str  # przedmiot: „mk|cykl” (state.course_key); osoba: pełny zapis; kierunek: nazwa; sprawa: klucz
    nazwa: str
    pokrycie: float
    scislosc: float
    program: Any = field(default=None, compare=False)  # ProgramRow (przedmiot)
    kurs: Any = field(default=None, compare=False)  # CourseRow (przedmiot)
    osoba: tuple[str, str, str] | None = None  # (imię, nazwisko, pełny zapis)
    poza_zakresem: bool = False  # przedmiot spoza zakresu szukania (cały magazyn)

    @property
    def baza(self) -> str:
        return prepare(self.nazwa).baza


@dataclass
class Pewne:
    trafienia: list[Trafienie]

    @property
    def nazwy(self) -> list[str]:
        return list(dict.fromkeys(hit.nazwa for hit in self.trafienia))


@dataclass
class Kilka:
    kandydaci: list[Trafienie]

    @property
    def nazwy(self) -> list[str]:
        return list(dict.fromkeys(hit.nazwa for hit in self.kandydaci))


@dataclass
class Brak:
    wzmianka: str
    najblizsze: list[Trafienie] = field(default_factory=list)

    @property
    def nazwy(self) -> list[str]:
        return list(dict.fromkeys(hit.nazwa for hit in self.najblizsze))


Dopasowanie = Pewne | Kilka | Brak


@dataclass(frozen=True)
class ZakresSzukania:
    """Gdzie szukać przedmiotu, po kolei: pokazane w rozmowie, program ramy, wydział i stopień z wiadomości, cały
    magazyn (trafienia z oznaczeniem „poza zakresem”)."""

    pokazane: tuple[tuple[Any, Any], ...] = ()  # (ProgramRow, CourseRow)
    programy: tuple[Any, ...] = ()  # ProgramRow programu ramy (jeden rocznik albo kilka)
    wydzial: str | None = None  # skrót („WMiFS”)
    stopien: str | None = None  # „pierwszego stopnia”
    forma: str | None = None
    caly_magazyn: bool = True
    blok: str | None = None  # specjalność ramy: najpierw przedmioty wspólne i tej specjalności

    @property
    def opis(self) -> str:
        short = {"pierwszego stopnia": "I stopień", "drugiego stopnia": "II stopień",
                 "jednolite magisterskie": "jednolite magisterskie"}
        parts = [part for part in (self.wydzial, short.get(self.stopien or "", self.stopien), self.forma) if part]
        if parts:
            return ", ".join(parts)
        if self.programy:
            return self.programy[0].name
        return "w magazynie"


def _decide(hits: list[Trafienie], mention: str, floor: float = BRAK) -> Dopasowanie:
    """`Pewne` przy pokryciu od PEWNE i jednej nazwie bazowej (albo jednej nazwie w całości we wzmiance), `Brak`
    poniżej `floor` (BRAK; w całym magazynie — PEWNE), reszta — `Kilka` (najlepsze najpierw)."""
    ranked = sorted(hits, key=lambda hit: (-hit.pokrycie, -hit.scislosc, hit.nazwa))
    kept = [hit for hit in ranked if hit.pokrycie >= floor]
    if not kept:
        return Brak(mention, [hit for hit in ranked if hit.pokrycie > 0.2][:NEAREST])
    top = [hit for hit in kept if hit.pokrycie >= PEWNE]
    return _among_top(top) if top else Kilka(kept)


def _among_top(top: list[Trafienie]) -> Dopasowanie:
    """Pewne trafienia: jedna nazwa bazowa; najściślejsza nazwa w całości we wzmiance; części jednego przedmiotu
    („Mechanika lotu 1”, „2”) bez numeru we wzmiance — tylko one jako kandydaci; inaczej wszystkie."""
    if len({hit.baza for hit in top}) == 1:
        return Pewne(top)
    best = max(hit.scislosc for hit in top)
    exact = [hit for hit in top if hit.scislosc >= 0.999 or (best >= 0.75 and hit.scislosc == best)]
    if not exact or best < 0.75:
        return Kilka(top)
    if len({hit.baza for hit in exact}) == 1 and not any(hit.scislosc == best and hit.baza != exact[0].baza
                                                         for hit in top):
        return Pewne(exact)
    if len({prepare(hit.nazwa).wyrazy for hit in exact}) == 1:
        return Kilka(exact)
    return Kilka(top)


class Linker:
    """Indeks nazw z magazynu studiów (przedmioty, osoby, kierunki) budowany przy pierwszym użyciu."""

    def __init__(self, store: Any) -> None:
        self.store = store
        self._people: list[tuple[str, str, str]] | None = None
        self._all: dict[str, list[tuple[Any, Any]]] | None = None

    # --- przedmioty

    @staticmethod
    def _group(pairs: list[tuple[Any, Any]]) -> dict[str, list[tuple[Any, Any]]]:
        """Nazwa przedmiotu → (program, przedmiot), bez powtórzeń tego samego programu."""
        grouped: dict[str, list[tuple[Any, Any]]] = {}
        seen: set[tuple[str, int]] = set()
        for row, course in pairs:
            if (course.name, id(row)) in seen:
                continue
            seen.add((course.name, id(row)))
            grouped.setdefault(course.name, []).append((row, course))
        return grouped

    def _everything(self) -> dict[str, list[tuple[Any, Any]]]:
        if self._all is None:
            self._all = self._group([(row, course) for row in getattr(self.store, "rows", []) for course in row.courses])
        return self._all

    def _course_hits(self, mention: str, grouped: dict[str, list[tuple[Any, Any]]],
                     outside: bool = False) -> list[Trafienie]:
        from .state import course_key

        wanted = prepare(mention, mention=True)
        courses = [pairs[0][1] for pairs in grouped.values()]
        expanded = expand_course_aliases(mention, courses) if courses else mention
        alias = prepare(expanded, mention=True) if expanded != mention else None
        hits: list[Trafienie] = []
        for name_text, pairs in grouped.items():
            name = prepare(name_text)
            found, strict = coverage(wanted, name)
            if alias is not None:
                found, strict = max((found, strict), coverage(alias, name))
            if found <= 0.2:
                continue
            hits += [Trafienie("przedmiot", course_key(course.mk, course.name, row.cycle), course.name, found, strict,
                               row, course, poza_zakresem=outside) for row, course in pairs]
        return hits

    def _tiers(self, zakres: ZakresSzukania) -> list[tuple[dict[str, list[tuple[Any, Any]]], bool]]:
        """Poziomy szukania po kolei: pokazane, specjalność ramy, program ramy, wydział i stopień, cały magazyn."""
        tiers: list[tuple[dict[str, list[tuple[Any, Any]]], bool]] = []
        if zakres.pokazane:
            tiers.append((self._group(list(zakres.pokazane)), False))
        if zakres.programy and zakres.blok:
            tiers.append((self._group([(row, course) for row in zakres.programy
                                       for course in row.courses_in(zakres.blok)]), False))
        if zakres.programy:
            tiers.append((self._group([(row, course) for row in zakres.programy for course in row.courses]), False))
        if zakres.wydzial or zakres.stopien:
            rows = [row for row in getattr(self.store, "rows", [])
                    if (not zakres.wydzial or self._faculty(row) == zakres.wydzial)
                    and (not zakres.stopien or row.level == zakres.stopien)
                    and (not zakres.forma or row.form == zakres.forma)]
            tiers.append((self._group([(row, course) for row in rows for course in row.courses]), False))
        if zakres.caly_magazyn:
            tiers.append((self._everything(), True))
        return tiers

    def przedmioty(self, wzmianka: str, zakres: ZakresSzukania | None = None) -> Dopasowanie:
        nearest: list[Trafienie] = []
        for grouped, outside in self._tiers(zakres or ZakresSzukania()):
            # Poza zakresem rozmowy tylko trafienia pewne: częściowe („Teoria pola elektromagnetycznego” dla
            # „kwantowej teorii pola”) to najbliższe, a nie kandydaci.
            result = _decide(self._course_hits(wzmianka, grouped, outside), wzmianka, PEWNE if outside else BRAK)
            if not isinstance(result, Brak):
                return result
            nearest += [hit for hit in result.najblizsze if hit.nazwa not in {item.nazwa for item in nearest}]
        return Brak(wzmianka, sorted(nearest, key=lambda hit: -hit.pokrycie)[:NEAREST])

    def czesciowe(self, wzmianka: str, programy: tuple[Any, ...], floor: float = 0.5) -> list[Trafienie]:
        """Trafienia w programach z pokryciem wzmianki od `floor` (najlepsze najpierw) — dla kierunków
        anglojęzycznych, gdzie polska wzmianka („mechanikę budowli”) pokrywa tylko część angielskiej nazwy."""
        hits = self._course_hits(wzmianka, self._group([(row, course) for row in programy for course in row.courses]))
        return sorted((hit for hit in hits if hit.pokrycie >= floor),
                      key=lambda hit: (-hit.pokrycie, -hit.scislosc, hit.nazwa))

    def _faculty(self, row: Any) -> str | None:
        return (getattr(self.store, "faculty_of", {}) or {}).get(row.code) if row.code else None

    # --- osoby

    def people(self) -> list[tuple[str, str, str]]:
        if self._people is None:
            self._people = list(self.store.people()) if hasattr(self.store, "people") else []
        return self._people

    def _typo_surnames(self, words: list[str]) -> list[tuple[str, str, str]]:
        """Literówka w nazwisku: jedna zmiana (dwie w długich nazwiskach), ta sama pierwsza litera — „Paszkiewcz”,
        „Paskziewicz”, ale nie „Wójcicki” dla „Wójcik”. Najbliższe nazwiska ex aequo."""
        scored = []
        for person in self.people():
            last = fold(person[1])
            allowed = 1 if len(last) <= 8 else 2
            best = max((1 - _edits(fold(word), last) / max(len(last), 1) for word in words
                        if fold(word)[:1] == last[:1] and _edits(fold(word), last) <= allowed), default=0.0)
            if best > 0:
                scored.append((best, person))
        top = max((score for score, _ in scored), default=0.0)
        return [person for score, person in scored if score >= top - 1e-9]

    def _nearest_people(self, wzmianka: str, words: list[str]) -> Brak:
        nearest = sorted(((max((word_similarity(fold(word), fold(person[1])) for word in words), default=0.0), person)
                          for person in self.people()), key=lambda item: -item[0])[:NEAREST]
        return Brak(wzmianka, [Trafienie("osoba", person[2], person[2], score, score, osoba=person)
                               for score, person in nearest if score > 0.4])

    def osoby(self, wzmianka: str) -> Dopasowanie:
        """Nazwisko w odmianie (`osoby.same_surname`), zawężane imieniem i tytułem; bez trafienia — literówka
        (trigramy nazwiska z tą samą pierwszą literą)."""
        raw = _WORD.findall(wzmianka)
        words = [word for word in raw if fold(word) not in TITLES and not word.isdigit()]
        if not words:
            return Brak(wzmianka)
        matched = [person for person in self.people() if any(osoby.same_surname(word, person[1]) for word in words)]
        fuzzy = not matched
        matched = matched or self._typo_surnames(words)
        if not matched:
            return self._nearest_people(wzmianka, words)
        first = [person for person in matched
                 if any(osoby.fold(osoby.stem(word)) == osoby.fold(osoby.stem(person[0])) for word in words)]
        matched = first or matched
        titles = {fold(word) for word in raw} & {"dr", "hab", "prof", "mgr"}
        if titles:
            titled = [person for person in matched if titles <= {fold(word) for word in _WORD.findall(person[2])}]
            if not titled:
                # „dr Kowalski”, a w kartach jest tylko „mgr inż. Kamil Kowalski” — inna osoba albo stary tytuł:
                # nie podstawiamy, tylko pokazujemy jako najbliższą.
                return Brak(wzmianka, [Trafienie("osoba", person[2], person[2], 0.7, 0.7, osoba=person)
                                       for person in matched[:NEAREST]])
            matched = titled
        hits = [Trafienie("osoba", person[2], person[2], 0.9 if fuzzy else 1.0, 1.0, osoba=person) for person in matched]
        return Pewne(hits) if len(hits) == 1 else Kilka(hits)

    # --- kierunki, wydziały, sprawy

    def kierunki(self, wzmianka: str) -> Dopasowanie:
        """Nazwa kierunku w odmianie albo skrót ze słownika (`programs.match.mentioned_programs`), sprawdzona
        pokryciem; bez trafienia — wyrazy nazw kierunków (literówki)."""
        # Stopień, forma i słowa o studiach przy nazwie („informatyki inżynierskiej”, „studia magisterskie z logistyki”)
        # rozstrzyga ugruntowanie ze slotów — nie są częścią nazwy kierunku.
        wanted = prepare(wzmianka, mention=True)
        wanted = Nazwa(wanted.tekst, tuple(word for word in wanted.wyrazy if not word.startswith(_STUDY_WORDS)
                                           and word not in _SELF), wanted.numer)
        # Wzmianka od modelu to już nazwa kierunku: nazwy potoczne ze słownika („infie”, „biotechu”), dopuszczane
        # w pytaniu tylko po „na” albo „kierunek”, sprawdzamy w tym kontekście.
        named = (mentioned_programs(wzmianka, self.store) or mentioned_programs(f"na {wzmianka}", self.store)
                 if hasattr(self.store, "names") else [])
        if not wanted.wyrazy and not named:
            return None  # „mój kierunek”, „studia inżynierskie” — bez nazwy kierunku
        names = named
        # Dopasowanie po rdzeniu bywa zbyt śmiałe („budownoctwie” → „budowa maszyn”): zostaje, gdy pokrycie wzmianki
        # nazwą jest pełne albo wzmianka to skrót spoza słów nazwy („MiBM”).
        names = [name for name in names if coverage(wanted, prepare(name))[0] >= PEWNE
                 or not any(word_similarity(word, own) >= TOKEN_MIN for word in wanted.wyrazy
                            for own in prepare(name).wyrazy)]
        if names:
            hits = [Trafienie("kierunek", name, name, 1.0, 1.0) for name in names]
            return Pewne(hits[:1]) if len(hits) == 1 else Kilka(hits)
        hits = [Trafienie("kierunek", name, name, *coverage(wanted, prepare(name)))
                for name in getattr(self.store, "names", [])]
        found = _decide([hit for hit in hits if hit.pokrycie > 0.2], wzmianka)
        if isinstance(found, Kilka) and len(found.kandydaci) == 1 and found.kandydaci[0].pokrycie >= TYPO_PROGRAMME:
            return Pewne(found.kandydaci)  # literówka w jedynej pasującej nazwie („budownoctwie”, „inforamtyka”)
        return found

    def kotwica(self, rodzaj: str, wzmianka: str, wiadomosc: str) -> str:
        """Wzmianka przedmiotu albo kierunku w brzmieniu z wiadomości: bez oparcia w wiadomości — przepisany fragment
        (`_window`), a dla kierunku nazwa wskazana w samej wiadomości (skrót albo nazwa potoczna ze słownika: „Ile
        semestrów ma EiT?”); bez nich zostaje wzmianka modelu (linker da wtedy „nie znaleziono” z najbliższymi)."""
        if not wiadomosc or zakotwiczona(wzmianka, wiadomosc):
            return wzmianka
        window = _window(wzmianka, wiadomosc)
        if window is not None:
            return window
        if rodzaj == "kierunek" and hasattr(self.store, "names"):
            named = mentioned_programs(wiadomosc, self.store)
            if len(named) == 1:
                return named[0]
        return wzmianka

    def przedmiot_ze_slownika(self, wiadomosc: str, zakres: ZakresSzukania) -> str | None:
        """Nazwa potoczna przedmiotu ze słownika w wiadomości („numerki”, „GK”) jako nazwa z programu zakresu — gdy
        model nie podał wzmianki przedmiotu, a operacja jej wymaga. Tylko słownik i tylko programy zakresu."""
        courses = [course for row in zakres.programy for course in row.courses] + [
            course for _, course in zakres.pokazane]
        if not courses:
            return None
        expanded = expand_course_aliases(wiadomosc, courses)
        if expanded == wiadomosc:
            return None
        lowered, asked = expanded.lower(), wiadomosc.lower()
        added = {course.name for course in courses if course.name.lower() in lowered and course.name.lower() not in asked}
        return max(added, key=len) if added else None

    @staticmethod
    def wlasne_studia(wiadomosc: str) -> bool:
        """Mocny zwrot o własnych studiach osoby pytającej (plan 5.2: `czyje: moje` potwierdzone zwrotem z listy):
        „u mnie”, „na moim kierunku”, „na moich studiach”, „mój rocznik”…"""
        words = [fold(word) for word in _WORD.findall(wiadomosc)]
        pairs = set(zip(words, words[1:]))
        return bool(pairs & STRONG_SELF) or any(word in ("mnie", "moich") and before == "u" for before, word in pairs)

    @staticmethod
    def inne_kierunki(wzmianka: str) -> bool:
        """„inne”, „na innych kierunkach”, „pozostałe” — wszystkie kierunki poza kierunkiem rozmowy."""
        return any(fold(word).startswith(("inn", "pozostal", "reszt")) for word in _WORD.findall(wzmianka))

    def sloty_wiadomosci(self, wiadomosc: str) -> dict[str, Any]:
        """Sloty zapisane w wiadomości wprost (pola zadania rozumienia): stopień („I stopnia”, „magisterski”), forma
        („zaocznie”), semestr („na 2 semestrze”) i kierunek (jedna nazwa albo skrót ze słownika). Ugruntowanie
        uzupełnia nimi zadanie, gdy model ich nie podał (model gubi sloty, które sam ma w `rozumiem`)."""
        from ..programs.match import asked_form, asked_level

        found: dict[str, Any] = {}
        level = {"pierwszego stopnia": "I", "drugiego stopnia": "II"}.get(asked_level(wiadomosc) or "")
        if level:
            found["stopien"] = level
        if form := asked_form(wiadomosc):
            found["forma"] = form
        if semester := semestr_wiadomosci(wiadomosc):
            found["semestr"] = semester
        named = mentioned_programs(wiadomosc, self.store) if hasattr(self.store, "names") else []
        if len(named) == 1:
            found["kierunek"] = named[0]
        if faculty := self._faculty_named(wiadomosc):
            found["wydzial"] = faculty
        cycles = {token.strip(".,;:?!()„”\"") for token in wiadomosc.split()} if wiadomosc else set()
        cycles = {token for token in cycles if _CYCLE.match(token) and "/" in token}
        if len(cycles) == 1:
            found["rocznik"] = cycles.pop()
        return found

    def _faculty_named(self, wiadomosc: str) -> str | None:
        """Skrót wydziału zapisany w wiadomości („na WMT”) — jeden albo None."""
        from ..answering.faculty import faculties

        shorts = {fold(short): short for short in set((getattr(self.store, "faculty_of", {}) or {}).values())
                  | set(faculties())}
        named = {shorts[fold(word)] for word in _WORD.findall(wiadomosc) if fold(word) in shorts and len(word) >= 2}
        return named.pop() if len(named) == 1 else None

    def przedmiot_w_wiadomosci(self, wiadomosc: str, zakres: ZakresSzukania) -> str | None:
        """Nazwa przedmiotu z programu zakresu zapisana w wiadomości, gdy model jej nie wpisał („a kto prowadził
        informatykę kwantową w tamtym semestrze?”): okno wyrazów, które daje pewne trafienie z niemal całą nazwą
        przedmiotu we wzmiance; kilka różnych nazw — None. Bez całego magazynu."""
        if not zakres.programy:
            return None
        scope = ZakresSzukania(programy=zakres.programy, blok=zakres.blok, caly_magazyn=False)
        raw = _WORD.findall(wiadomosc)
        # Wyrazy nazwy kierunku („na elektrotechnice”) nie są wzmianką przedmiotu („Elektrotechnika”).
        programme = {word for row in zakres.programy for word in prepare(row.name).wyrazy}
        found: dict[str, int] = {}
        for size in range(1, min(SKELETON_WINDOW, len(raw)) + 1):
            for start in range(len(raw) - size + 1):
                window = " ".join(raw[start:start + size])
                words = [fold(word) for word in raw[start:start + size] if fold(word) not in STOP]
                if not words or all(any(word_similarity(word, own) >= ANCHOR_MIN for own in programme)
                                    for word in words):
                    continue
                hit = self.przedmioty(window, scope)
                if isinstance(hit, Pewne) and all(item.scislosc >= 0.75 for item in hit.trafienia):
                    found[window] = len(window)
        if not found:
            return None
        best = max(found, key=found.get)
        names = {tuple(self.przedmioty(window, scope).nazwy) for window in found
                 if not any(window != other and window in other for other in found)}
        return best if len(names) == 1 else None

    def wydzialy(self, wzmianka: str, own: str | None = None) -> Dopasowanie:
        """Skrót („WMT”), nazwa („mechaniczno-technologiczny”, „w Stalowej Woli”) albo „mój” (wydział z profilu)."""
        from ..answering.faculty import faculties

        words = [fold(word) for word in _WORD.findall(wzmianka)]
        if own and any(word in _SELF for word in words):
            return Pewne([Trafienie("wydzial", own, own, 1.0, 1.0)])
        shorts = sorted(set((getattr(self.store, "faculty_of", {}) or {}).values()) | set(faculties()))
        exact = [short for short in shorts if fold(short) in words or fold(short) == fold(wzmianka).strip()]
        if exact:
            return Pewne([Trafienie("wydzial", short, short, 1.0, 1.0) for short in exact[:1]])
        wanted = prepare(wzmianka, mention=True)
        hits = []
        for short, item in faculties().items():
            name = item.get("nazwa") or short
            found, strict = coverage(wanted, prepare(name + " " + (item.get("miasto") or "")))
            if found > 0.2:
                hits.append(Trafienie("wydzial", short, name, found, strict))
        return _decide(hits, wzmianka)

    def sprawy(self, wzmianka: str) -> Dopasowanie:
        """Sprawa formularza: wzorce spraw z `corpus/wydzialy.yaml` (dane), a bez nich — nazwa sprawy."""
        from ..answering.faculty import asked_matters, matters

        found = asked_matters(wzmianka)
        everything = matters()
        if found:
            return Pewne([Trafienie("sprawa", key, everything[key].get("nazwa", key), 1.0, 1.0) for key in found])
        wanted = prepare(wzmianka, mention=True)
        hits = []
        for key, matter in everything.items():
            if key == "inne":
                continue
            name = matter.get("nazwa", key)
            found_share, strict = coverage(wanted, prepare(name))
            if found_share > 0.2:
                hits.append(Trafienie("sprawa", key, name, found_share, strict))
        result = _decide(hits, wzmianka)
        if isinstance(result, Kilka):
            return Pewne(result.kandydaci[:1]) if result.kandydaci[0].pokrycie >= PEWNE and len(
                result.kandydaci) == 1 else result
        return result


_ORDINALS = {"pierwsz": 1, "drug": 2, "trzec": 3, "czwart": 4, "piat": 5, "szost": 6, "siodm": 7, "osm": 8,
             "dziewiat": 9, "dziesiat": 10}
_YEAR = re.compile(r"(?<!\d)(20\d{2})(?!\d)")


ANCHOR_MIN = 0.80  # podobieństwo wyrazu wzmianki do wyrazu wiadomości, od którego wzmianka ma w niej oparcie


def _content(text: str) -> list[str]:
    """Wyrazy treściowe bez spójników i numerów części (o numerze rozstrzyga `prepare` i pokrycie)."""
    return [fold(word) for word in _WORD.findall(text)
            if fold(word) not in STOP and fold(word) not in _ROMAN and not word.isdigit()]


def zakotwiczona(wzmianka: str, wiadomosc: str) -> bool:
    """Czy wzmianka od modelu ma oparcie w wiadomości: każdy wyraz treściowy wzmianki jest (w odmianie albo
    z literówką) wśród wyrazów wiadomości. Rozwinięty skrót („LiK” → „Lingwistyka stosowana”) albo nazwa przepisana
    po swojemu („term dynamiki” dla „termodynamiki”) — nie."""
    words, message = _content(wzmianka), _content(wiadomosc)
    return bool(words) and all(any(word_similarity(word, own) >= ANCHOR_MIN for own in message) for word in words)


def _window(wzmianka: str, wiadomosc: str) -> str | None:
    """Fragment wiadomości, który model przepisał: skrót z pierwszych liter wyrazów wzmianki („GK” dla „Geometrię
    i kreślenie”, „LiK” dla „Lotnictwo i kosmonautyka”) albo okno wyrazów o tych samych literach z literówką."""
    raw = _WORD.findall(wiadomosc)
    every = [fold(word) for word in _WORD.findall(wzmianka)]
    content = [word for word in every if word not in STOP]
    initials = {"".join(word[0] for word in every), "".join(word[0] for word in content)}
    short = next((word for word in raw if len(word) >= 2 and fold(word) in initials), None)
    if short is not None:
        return short
    joined = "".join(content)
    budget = max(1, len(joined) // 6)
    best: tuple[int, int, str] | None = None
    for size in range(1, len(content) + 2):
        for start in range(len(raw) - size + 1):
            window = raw[start:start + size]
            distance = _edits("".join(fold(word) for word in window if fold(word) not in STOP), joined)
            if distance <= budget and (best is None or (distance, size) < best[:2]):
                best = (distance, size, " ".join(window))
    return best[2] if best is not None else None


_CLASSES = ("wyklad", "cwiczen", "laborator", "projekt", "seminari", "zajec", "lektorat")


_GENERIC = ("przedmiot", "kurs", "niezdan", "niezaliczon", "punkt")


def ilosci(wzmianka: str, zajecia: bool = False) -> tuple[int | None, bool, str]:
    """(liczba godzin, czy podano ECTS, reszta wzmianki): „30 godzin wykładów z matematyki” → (30, False,
    „matematyki”), „45 h ćwiczeń” → (45, False, „”), „przedmiot za 10 ECTS” → (None, True, „”). Model wkłada liczby
    z wiadomości do wzmianki przedmiotu; bez nich — (None, False, wzmianka)."""
    tokens = _WORD.findall(wzmianka)
    hours, ects, used = None, False, set()
    for index, token in enumerate(tokens[:-1]):
        unit = fold(tokens[index + 1])
        if token.isdigit() and (unit.startswith("godz") or unit == "h") and hours is None:
            hours, used = int(token), used | {index, index + 1}
        elif token.isdigit() and unit in ("ects", "pkt") or unit.startswith("punkt"):
            ects, used = True, used | {index, index + 1}
    if hours is None and not ects and not zajecia:
        return None, False, wzmianka  # `zajecia`: liczba godzin jest w wiadomości — rodzaj zajęć też zdejmujemy
    rest = [word for number, word in enumerate(tokens) if number not in used
            and not fold(word).startswith(_CLASSES + _GENERIC) and fold(word) not in ("ects", "za", "po")
            and not word.isdigit()]
    while rest and fold(rest[0]) in STOP:
        rest.pop(0)
    return hours, ects, " ".join(rest)


def semestr_wiadomosci(wiadomosc: str) -> int | None:
    """Numer semestru zapisany w wiadomości („na 2 semestrze”, „drugi semestr”, „semestr 3”) — jeden albo None."""
    tokens = [fold(token) for token in _WORD.findall(wiadomosc)]
    found = set()
    for index, token in enumerate(tokens):
        if not token.startswith("semestr"):
            continue
        for near in tokens[max(0, index - 1):index] + tokens[index + 1:index + 2]:
            if near.isdigit() and 1 <= int(near) <= 12:
                found.add(int(near))
            found |= {number for stem, number in _ORDINALS.items() if near.startswith(stem)}
    return found.pop() if len(found) == 1 else None


ASPECTS = (("literatur", "literatura"), ("zalicz", "zaliczenie"), ("wymagan", "wymagania"), ("tresc", "tresci"),
           ("tematy", "tresci"), ("ects", "ects"), ("punkt", "ects"))


def aspekt(*texts: str | None) -> str | None:
    """Część karty, o którą chodzi („literatura”, „jak zaliczyć”, „wymagania wstępne”, „ile ECTS”) — z pola `pytanie`
    zadania albo z wiadomości, gdy model nie wypełnił `aspekt`; kilka różnych — None."""
    words = [fold(word) for text in texts if text for word in _WORD.findall(text)]
    found = {name for word in words for stem, name in ASPECTS if word.startswith(stem)}
    return found.pop() if len(found) == 1 else None


# --- dopasowanie wzmianek do magazynu


def mention_slots(mention: str) -> dict[str, str]:
    """Stopień i forma zapisane przy nazwie kierunku („informatyki inżynierskiej”, „logistyki zaocznej”)."""
    found = {}
    for slot, name, values in (("level", "stopien", ("pierwszego stopnia", "drugiego stopnia")),
                               ("form", "forma", ("niestacjonarne", "stacjonarne"))):
        for value in values:
            if evidence(slot, value, mention):
                found[name] = {"pierwszego stopnia": "I", "drugiego stopnia": "II"}.get(value, value)
                break
    return found


def _level_evidence(words: list[str], value: Any) -> bool:
    """„inżynierskie”, „inżynierka”, „na inżynierce”, „licencjat”, „drugi stopień” — nie „Inżynieria” z nazwy."""
    degree = any(word.startswith(("stopie", "stopni")) for word in words)
    if value == "pierwszego stopnia":
        return any(word.startswith(("inzyniersk", "inzynierk", "inzynierc", "licencja")) for word in words) or (
            degree and any(word.startswith("pierwsz") or word == "i" for word in words))
    if value == "drugiego stopnia":
        return any(word.startswith(("magistersk", "magisterk", "magisterc", "uzupelniaj")) or word == "magister"
                   for word in words) or (degree and any(word.startswith("drug") or word == "ii" for word in words))
    return False


def _semester_evidence(words: list[str], value: Any) -> bool:
    return str(value) in words or any(word.startswith(stem) and number == value
                                      for word in words for stem, number in _ORDINALS.items())


def evidence(slot: str, value: Any, *texts: str) -> bool:
    """Czy wartość slotu od modelu ma oparcie w wiadomości albo w przeformułowaniu modelu (`rozumiem`) — wartość
    sprzeczna z ramą bez takiego oparcia jest odrzucana (ugruntowanie, 5.2)."""
    from ..programs.match import asked_form, asked_level

    joined = " ".join(text for text in texts if text)
    words = [fold(word) for word in _WORD.findall(joined)]
    checks = {
        "level": lambda: asked_level(joined) == value or _level_evidence(words, value),
        "form": lambda: asked_form(joined) == value,
        "cycle": lambda: bool(value) and value[:4] in _YEAR.findall(joined),
        "semester": lambda: _semester_evidence(words, value),
        "faculty": lambda: any(word in _SELF for word in words) or fold(str(value)) in words,
    }
    check = checks.get(slot)
    return check() if check is not None else True


_CYCLE = re.compile(r"^(20\d{2})(?:/(?:20)?\d{2})?$")
SKELETON_WINDOW = 6  # najdłuższa wzmianka przedmiotu albo kierunku w wyrazach


def _exact(window: Nazwa, name: Nazwa) -> bool:
    """Wzmianka dokładnie równa nazwie: te same wyrazy treściowe (z odmianą) i ten sam numer części."""
    if len(window.wyrazy) != len(name.wyrazy) or window.numer != name.numer or not name.wyrazy:
        return False
    return all(word_similarity(a, b) >= 0.95 for a, b in zip(window.wyrazy, name.wyrazy))


def skeleton(text: str, names: dict[str, list[str]], surnames: set[str]) -> tuple[str, dict[str, list[Any]]]:
    """Szkielet wiadomości (reports/plan-prawdziwe-ai.md, 6.2): małe litery bez znaków diakrytycznych, bez
    przestankowania; wzmianki połączone **dokładnie** zastąpione typami — `{n}` (liczba), `{rocznik}`, `{przedmiot}`,
    `{kierunek}` (nazwy z `names`), `{osoba}` (nazwisko z `surnames`, z tytułami przed nim). Zwraca (szkielet,
    wartości typów w kolejności, w brzmieniu z wiadomości)."""
    tokens = [(match.group(), fold(match.group())) for match in re.finditer(r"\d+(?:/\d+)?|[^\W\d_]+", text)]
    prepared = {kind: [(name, prepare(name)) for name in items] for kind, items in names.items()}
    out: list[str] = []
    values: dict[str, list[Any]] = {}
    index = 0
    while index < len(tokens):
        raw, folded = tokens[index]
        if folded.isdigit() and len(folded) <= 2:
            out.append("{n}")
            values.setdefault("n", []).append(int(folded))
            index += 1
            continue
        if _CYCLE.match(folded):
            out.append("{rocznik}")
            values.setdefault("rocznik", []).append(raw)
            index += 1
            continue
        found = None
        for size in range(min(SKELETON_WINDOW, len(tokens) - index), 0, -1):
            words = " ".join(token for token, _ in tokens[index:index + size])
            window = prepare(words, mention=True)
            for kind in ("przedmiot", "kierunek"):
                if any(_exact(window, name) for _, name in prepared.get(kind, [])):
                    found = (kind, size, words)
                    break
            if found:
                break
        if found is None and folded not in TITLES and any(osoby.same_surname(raw, last) for last in surnames
                                                          if last[:1].lower() == folded[:1]):
            start = index
            while out and out[-1] in TITLES:
                out.pop()
                start -= 1
            found = ("osoba", 1, " ".join(token for token, _ in tokens[start:index + 1]))
        if found is not None:
            kind, size, words = found
            out.append("{" + kind + "}")
            values.setdefault(kind, []).append(words)
            index += size
            continue
        out.append(folded)
        index += 1
    return " ".join(out), values


_LINKERS: dict[int, Linker] = {}


def linker_for(store: Any) -> Linker:
    """Jeden indeks na magazyn (aplikacja i testy trzymają magazyn przez cały proces)."""
    found = _LINKERS.get(id(store))
    if found is None or found.store is not store:
        found = _LINKERS[id(store)] = Linker(store)
    return found
