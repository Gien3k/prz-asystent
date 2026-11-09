"""Analiza pytania przed wyszukiwaniem: dzień stanu prawnego, rocznik osoby pytającej i podział na podpytania.

Bielik wskazuje dosłowne fragmenty pytania („w 2020 roku”, „zaczynam studia w tym roku”), a znaczenie ustalają
reguły poniżej — ta sama zasada co przy datach wejścia w życie (Etap 2): model dobrze wskazuje właściwe zdanie,
ale myli się przy przeliczaniu dat. Fragment, którego nie ma w pytaniu, jest pomijany.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date

from pydantic import BaseModel, Field

from ..corpus.acts import MONTHS, first_date
from ..llm import LLMClient

_MONTHS_LOCATIVE = {
    "styczniu": 1, "lutym": 2, "marcu": 3, "kwietniu": 4, "maju": 5, "czerwcu": 6,
    "lipcu": 7, "sierpniu": 8, "wrześniu": 9, "październiku": 10, "listopadzie": 11, "grudniu": 12,
}
_ALL_MONTHS = {**MONTHS, **_MONTHS_LOCATIVE}
_MONTH_YEAR = re.compile(rf"\b({'|'.join(_ALL_MONTHS)})\s+((?:19|20)\d{{2}})\b", re.IGNORECASE)
_CYCLE = re.compile(r"\b((?:19|20)\d{2})\s*/\s*((?:19|20)?\d{2})\b")
_YEAR = re.compile(r"\b((?:19|20)\d{2})\b")
_ORDINAL = re.compile(r"\bna\s+(pierwszym|drugim|trzecim|czwartym|piątym)\s+roku\b", re.IGNORECASE)
_ORDINALS = {"pierwszym": 1, "drugim": 2, "trzecim": 3, "czwartym": 4, "piątym": 5}
_RELATIVE = re.compile(r"\b(zeszł\w*|ubiegł\w*|poprzedni\w*|tym|bieżąc\w*|obecn\w*|przyszł\w*|następn\w*)\s+rok",
                       re.IGNORECASE)
_SHIFTS = {"zeszł": -1, "ubiegł": -1, "poprzedni": -1, "tym": 0, "bieżąc": 0, "obecn": 0, "przyszł": 1, "następn": 1}
_STARTING_NOW = re.compile(r"\b(?:zaczyna\w*|rozpoczyna\w*)\b", re.IGNORECASE)
_ACT_EVENT = re.compile(r"\b(?:przyj|uchwal|podj|wyda|ogłos|wprowadz|zatwierdz)\w*", re.IGNORECASE)
_WORD = re.compile(r"\w+(?:/\w+)?")

ANALYSIS_PROMPT = (
    "Analizujesz pytanie dotyczące studiów na Politechnice Rzeszowskiej, zanim system wyszuka przepisy. "
    "Nie odpowiadasz na pytanie. Fragmenty przepisujesz z pytania dosłownie, bez zmian."
)


class Analysis(BaseModel):
    data_stanu_prawnego: str | None = Field(None, description=(
        "dosłowny fragment pytania mówiący, według jakiego dnia, miesiąca, roku albo roku akademickiego osoba "
        "pytająca chce poznać przepisy (np. „w 2020 roku”, „w roku akademickim 2021/2022”); null, gdy pytanie "
        "dotyczy obecnych przepisów, gdy data opisuje coś innego (np. kiedy uchwalono zmiany) albo gdy mówi tylko "
        "o tym, kiedy osoba pytająca zaczęła studia"))
    rozpoczecie_studiow: str | None = Field(None, description=(
        "dosłowny fragment pytania o tym, kiedy osoba pytająca zaczęła albo zaczyna studia lub na którym jest roku "
        "(np. „zaczynam studia w tym roku”, „studiuję od 2024 roku”, „rocznik 2026/2027”, „jestem na drugim "
        "roku”); null, gdy pytanie o tym nie mówi"))
    podpytania: list[str] = Field(default_factory=list, max_length=3, description=(
        "gdy pytanie dotyczy dwóch lub trzech odrębnych spraw: każda jako osobne krótkie pytanie (do 15 słów); "
        "w przeciwnym razie pusta lista"))


FOLLOW_UP_PROMPT = (
    "Dostajesz fragment rozmowy o studiach na Politechnice Rzeszowskiej i nowe pytanie. Przepisz nowe pytanie tak, "
    "żeby było zrozumiałe bez wcześniejszej rozmowy: uzupełnij, czego dotyczy. Jeśli już jest samodzielne, przepisz "
    "je bez zmian. Określenia czasu z nowego pytania (np. „teraz”, „rok wcześniej”, „w zeszłym semestrze”, „w 2024 "
    "i 2025 roku”) zostaw w tym samym brzmieniu — nie zamieniaj ich na daty ani lata. Nie odpowiadaj na nie."
)
# Dopisek, gdy osoba pytająca zmieniła w aplikacji dzień stanu prawnego od poprzedniego pytania.
NEW_DAY_NOTE = (
    " Osoba pytająca zmieniła dzień, według którego chce poznać przepisy, więc nie przenoś do nowego pytania dat, "
    "semestrów ani lat akademickich z wcześniejszej rozmowy."
)


class Standalone(BaseModel):
    pytanie: str = Field(description="nowe pytanie zrozumiałe bez wcześniejszej rozmowy")


@dataclass
class Turn:
    """Wcześniejsza wymiana w rozmowie: pytanie, rodzaj odpowiedzi i jej tekst."""

    question: str
    kind: str = "odpowiedz"
    answer: str = ""
    day: date | None = None  # dzień stanu prawnego wybrany w aplikacji przy tym pytaniu


STEP_DEADLINE = 12.0  # analiza pytania i przepisanie w rozmowie: dłużej — bez nich (API potrafiło stać ponad minutę)


def standalone(llm: LLMClient, question: str, history: list[Turn], new_day: bool = False) -> str:
    """Pytanie uzupełniające („A ile to kosztuje?”) przepisane na samodzielne na podstawie dwóch ostatnich wymian;
    `new_day`: osoba pytająca zmieniła dzień stanu prawnego, więc okresy z rozmowy nie przechodzą do pytania."""
    talk = "\n\n".join(f"Pytanie: {turn.question}\nOdpowiedź: {turn.answer[:500]}" for turn in history[-2:])
    rewritten = llm.structured(
        [{"role": "system", "content": FOLLOW_UP_PROMPT + (NEW_DAY_NOTE if new_day else "")},
         {"role": "user", "content": f"Rozmowa:\n{talk}\n\nNowe pytanie: {question}"}],
        Standalone, max_tokens=200, deadline=STEP_DEADLINE,
    ).pytanie.strip()
    return rewritten or question


@dataclass(frozen=True)
class Period:
    """Okres porównywany w pytaniu i dzień, według którego go wyszukujemy (środek semestru, dla bieżącego — dziś)."""

    label: str  # dla ludzi i modelu: „semestr zimowy 2024/2025”, „semestr letni 2023/2024 (rok 2024)”
    day: date
    start: date  # początek semestru: 1 października albo 1 marca
    end: date  # dzień po końcu semestru

    def covers(self, since: date | None, until: date | None) -> bool:
        """Czy brzmienie obowiązujące w [since, until) obowiązywało w tym okresie (w dniu wyszukiwania)."""
        return (since is None or since <= self.day) and (until is None or self.day < until)


@dataclass
class QuestionInfo:
    day: date | None = None  # dzień stanu prawnego wynikający z pytania
    moment: str | None = None  # fragment pytania, z którego wynika ten dzień
    cohort: str | None = None  # cykl kształcenia osoby pytającej, np. „2024/2025”
    subquestions: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)  # co przyjęto na podstawie pytania (pokazywane pod odpowiedzią)
    periods: list[Period] = field(default_factory=list)  # pytanie porównujące okresy: każdy wyszukujemy osobno


def analyze(llm: LLMClient, question: str, today: date) -> QuestionInfo:
    analysis = llm.structured(
        [{"role": "system", "content": ANALYSIS_PROMPT}, {"role": "user", "content": f"Pytanie: {question}"}],
        Analysis, max_tokens=600, deadline=STEP_DEADLINE,
    )
    return interpret(analysis, question, today)


def interpret(analysis: Analysis, question: str, today: date) -> QuestionInfo:
    """Znaczenie fragmentów wskazanych przez model; fragmentu spoza pytania nie bierzemy pod uwagę."""
    info = QuestionInfo()
    start = _quoted(analysis.rozpoczecie_studiow, question)
    if start:
        info.cohort = cohort_of(start, today)
        if info.cohort:
            info.notes.append(f"Przyjęty rocznik (cykl kształcenia): {info.cohort} — z fragmentu „{start}”.")
    moment = _quoted(analysis.data_stanu_prawnego, question)
    if moment and not (start and (moment in start or start in moment)) and not _describes_act(question, moment):
        info.day = legal_day(moment, today)
        if info.day:
            info.moment = moment
            info.notes.append(f"Stan prawny na {polish_date(info.day)} — z fragmentu „{moment}”.")
    info.subquestions = useful_subquestions(analysis.podpytania, question)
    # Pytanie porównujące lata albo semestry: zamiast jednego dnia stanu prawnego lista okresów (wyszukiwanie osobno
    # dla każdego, prompt z okresami). Dzień odpowiedzi to ostatni okres; podpytania z modelu zastępują okresy.
    if periods := comparison_periods(question, today):
        compare(info, periods)
    return info


def compare(info: QuestionInfo, periods: list[Period]) -> QuestionInfo:
    """Pytanie porównawcze: okresy zamiast dnia stanu prawnego i podpytań (dzień odpowiedzi to ostatni okres)."""
    info.periods = periods
    info.day, info.moment, info.subquestions = periods[-1].day, None, []
    info.notes = [note for note in info.notes if not note.startswith(("Stan prawny na", "Porównanie okresów"))]
    info.notes.append(f"Porównanie okresów: {'; '.join(period.label for period in periods)}.")
    return info


# Słowa, które przepisanie pytania dodaje bez nowej treści („na Politechnice Rzeszowskiej”, „studentów”).
_GENERIC_TOPIC = ("polit", "rzesz", "uczel", "akade", "studi", "stude", "semes", "okres", "jakie", "który", "któr",
                  "jaka", "wynos", "obecn", "porów", "wcześ", "teraz")


def adds_topic(rewritten: str, question: str) -> bool:
    """Czy przepisanie pytania porównawczego dodaje treść z rozmowy („ile wynosi stypendium teraz a rok wcześniej?” →
    „… stypendium rektora …”). Bez nowej treści pytanie było samodzielne, a przepisanie zmieniło tylko okresy."""
    def words(text: str) -> set[str]:
        return {word[:5] for word in re.findall(r"[^\W\d_]{5,}", _topic(text).lower())
                if word not in _FUNCTION_WORDS and not word.startswith(_GENERIC_TOPIC)}
    return bool(words(rewritten) - words(question))


# Podział pytania z analizy bywa pozorny: model dzieli na fragmenty („Ile wynosi opłata za miejsce w pokoju
# dwuosobowym” / „w akademiku” / „w roku 2026/2027”) albo odcina okres czy rocznik od tej samej sprawy („Ile kosztuje
# semestr informatyki…?” / „Jaki jest koszt semestru dla rocznika 2025/2026?”, „Czy mogę wziąć urlop dziekański?” /
# „Po którym roku mogę wziąć urlop dziekański?”). Takie części wyszukiwane osobno dokładały przepisy o czymś innym
# (cennik akademików przy opłacie za studia). Części z treścią spoza pytania („Jakie dokumenty są wymagane do
# potwierdzenia zamieszkania poza akademikiem?”) zostają: działają jak rozszerzenie zapytania — ich odrzucanie
# pogorszyło ewaluację (K007, P029, B012; część kontrolna). Wyrazy porównujemy po pierwszych 4 literach.
_FUNCTION_WORDS = {"czy", "jak", "jaki", "jaka", "jakie", "jaką", "jakim", "jakich", "jakiego", "kto", "kogo", "komu",
                   "kiedy", "gdzie", "który", "która", "które", "którym", "których", "którego", "ile", "ilu", "czym",
                   "czego", "może", "mogę", "można", "mogą", "musi", "muszę", "musisz", "trzeba", "należy", "jest",
                   "był", "była", "było", "się", "dla", "przy", "oraz", "lub", "albo", "przez", "bez", "też", "tak"}
_TIME_PREFIXES = {"rok", "roku", "rocz", "seme", "zimo", "letn", "cykl"}
_PREPOSITIONS = {"w", "we", "na", "do", "od", "z", "ze", "dla", "po", "przy", "o", "u", "za", "przez", "bez", "według"}
_ASKING = re.compile(r"(?:kiedy|jak\w*|któr\w*|czym|czego|kogo|komu|ile|ilu|co|gdzie|czyj\w*)$")


def useful_subquestions(parts: list[str], question: str = "") -> list[str]:
    """Podpytania z analizy, o ile to pełne pytania (bez fragmentów) i każde wnosi coś więcej niż okres albo rocznik
    (część, która ponad pozostałe dodaje tylko „rocznik 2025/2026” czy „po którym roku”, odpada). Zostają co najmniej
    dwie części albo żadna — wtedy wyszukujemy samo pytanie (wyszukiwane zawsze; podpytania dokładają wyniki).

    Z dwóch lub trzech takich części odpadają jeszcze te, które ponad pytanie (`question`) nie wnoszą żadnego słowa
    treści, tylko ogólniki: powtórzenie pytania, „Gdzie mogę znaleźć więcej informacji na ten temat?”, „Jakie są
    zasady dotyczące warunków na Politechnice Rzeszowskiej?” (audyt pokrycia, pytanie 1: to podpytanie przynosiło
    regulamin studiów podyplomowych). Część z nową treścią zostaje także sama („Jakie są koszty związane
    z wznowieniem studiów?”)."""
    parts = [part.strip() for part in parts if part.strip()][:3]
    if len(parts) < 2 or any(_fragment(part) for part in parts):
        return []  # fragment pytania („w akademiku”, „Dla studenta Politechniki Rzeszowskiej”), a nie pytanie
    words = [_prefixes(part) for part in parts]
    kept = []
    for index, part in enumerate(parts):
        own = words[index] - set().union(*(other for place, other in enumerate(words) if place != index))
        if not (own and own <= _TIME_PREFIXES):
            kept.append(part)
    if len(kept) < 2:
        return []
    if question:
        asked = _prefixes(question)
        kept = [part for part in kept if _prefixes(part) - asked - _VAGUE_PREFIXES]
    return kept


# Pierwsze 4 litery ogólników w podpytaniach: „zasady”, „dotyczące”, „informacji”, „więcej”, „znaleźć”, „temat”,
# „warunki”, „wymagania”, „szczegóły”, „związane”, „Politechnice Rzeszowskiej”, „uczelni”, „regulamin” — po
# ujednoliceniu oboczności jak w `_prefixes` („więcej” → „wiec”).
_VAGUE_PREFIXES = {"zasa", "doty", "info", "wiec", "znal", "dowi", "tema", "szcz", "regu", "poli", "rzes", "ucze",
                   "waru", "wyma", "wymo", "kryt", "zwia", "spos", "mozl", "opcj", "stud",
                   "ten", "tym", "tego", "tej", "tych", "temu"}


def _fragment(part: str) -> bool:
    words = part.split()
    if part[0].islower() or len(words) < 3:
        return True
    return words[0].lower() in _PREPOSITIONS and not _ASKING.match(words[1].lower().strip("?,."))


_FOLD = str.maketrans("óąę", "oae")  # oboczności: „powód” i „powodu”, „mąż” i „męża”


def _prefixes(text: str) -> set[str]:
    """Pierwsze 4 litery wyrazów treści (co najmniej trzyliterowych — także „roku” — bez słów pytających
    i posiłkowych); odmiana nie rozdziela „semestr” i „semestru”, „powód” i „powodu”."""
    return {word[:4].translate(_FOLD) for word in re.findall(r"[^\W\d_]{3,}", text.lower())
            if word not in _FUNCTION_WORDS}


# Pytanie porównawcze: słowo porównania albo dwa okresy połączone spójnikiem („w 2024 i 2025”, „2024/25 a 2025/26”,
# „od 2024 do 2026”). Same dwa lata w pytaniu to za mało („studiuję od 2024, ile zapłacę w 2026?”).
_COMPARISON = re.compile(r"porówn|zestawi|różni|różnic|zmieni\w*|zmian\w*|\bmiędzy\b|\bvs\.?\b|versus|\bw\s+latach\b",
                         re.IGNORECASE)
_PERIOD = r"(?:19|20)\d{2}(?:\s*/\s*(?:19|20)?\d{2})?"
_JOINED = re.compile(rf"{_PERIOD}\s*(?:r\.|roku|rok)?\s*(?:i|oraz|a|,|–|-|do)\s*(?:w\s+|roku\s+|r\.\s+)?{_PERIOD}",
                     re.IGNORECASE)
# Rok akademicki zapisany z łącznikiem („2024-2025”, „2024–2025”): kolejne lata to jeden rok akademicki, chyba że
# pytanie mówi o latach („w latach 2024–2025”).
_DASHED = re.compile(r"\b((?:19|20)\d{2})\s*[-–]\s*((?:19|20)\d{2})\b")
_YEARS_RANGE = re.compile(r"\blat(?:ach|a)?\b", re.IGNORECASE)
_WINTER = re.compile(r"zimow", re.IGNORECASE)
_SUMMER = re.compile(r"letni", re.IGNORECASE)
_SEMESTER = re.compile(r"semestr", re.IGNORECASE)
MAX_PERIODS = 6

# Względne określenia czasu, liczone od wybranego dnia stanu prawnego („ile wynosi stypendium teraz a rok
# wcześniej?”): nazwa, wzorzec i dopisek przy okresie. Kolejność: od najnowszego.
_RELATIVE_PERIODS = [
    ("teraz", re.compile(r"\b(?:teraz|obecnie|aktualnie|dzisiaj|dziś|w\s+(?:tym|obecnym|bieżącym|aktualnym)\s+"
                         r"semestrze|(?:obecn|bieżąc|aktualn)\w*\s+semestr\w*)\b", re.IGNORECASE), "obecnie"),
    ("ten rok", re.compile(r"\bw\s+(?:tym|obecnym|bieżącym|aktualnym)\s+roku(?:\s+akademickim)?\b|"
                           r"\b(?:obecn|bieżąc|aktualn)\w*\s+rok\w*\s+akademick\w*", re.IGNORECASE), "ten rok akademicki"),
    ("semestr wcześniej", re.compile(r"\bsemestr\s+(?:wcześniej|temu)\b|\b(?:poprzedni|zeszł|ubiegł|minion)\w*\s+"
                                     r"semestr\w*", re.IGNORECASE), "poprzedni semestr"),
    ("rok wcześniej", re.compile(r"\brok\s+(?:wcześniej|temu)\b|\bprzed\s+rokiem\b|\b(?:poprzedni|zeszł|ubiegł|minion)"
                                 r"\w*\s+rok\w*(?:\s+akademick\w*)?", re.IGNORECASE), "rok wcześniej"),
    ("dwa lata wcześniej", re.compile(r"\b(?:dwa|2)\s+lata\s+(?:wcześniej|temu)\b|\bprzed\s+dwoma\s+laty\b",
                                      re.IGNORECASE), "dwa lata wcześniej"),
]
# Jedno określenie względne („w zeszłym roku”) porównuje z obecnym okresem tylko przy wyraźnym porównaniu wartości;
# samo „zmiany” nie wystarcza („Jakie zmiany wprowadzono w zeszłym roku?” to pytanie o zmiany, nie o dwa okresy).
_AGAINST_NOW = re.compile(r"porówn|zestawi|\bniż\b|wzr[oó]s|spad|różni|zmieni\w*\s+się|\bvs\.?\b|versus",
                          re.IGNORECASE)

# Temat pytania porównawczego dla weryfikatora: bez okresów, słów porównania i spójników, które po nich zostają
# („Porównaj stypendium rektora w 2024 i 2025 roku” → „stypendium rektora”). Reranker ocenia „Porównaj stypendium
# rektora i” na −0,3, a „stypendium rektora” na 5,6 przy tych samych porozumieniach.
_GONE = "\x00"
_PERIOD_TEXT = re.compile(r"(?:19|20)\d{2}(?:\s*[/–-]\s*(?:19|20)?\d{2})?(?:\s*(?:r\.|roku\b|rok\b))?", re.IGNORECASE)
_COMPARISON_TEXT = re.compile(r"\b(?:porówna\w*|porównuj\w*|zestaw\w*|jak\s+(?:się\s+)?zmieni\w*(?:\s+się)?|"
                              r"czym\s+różni\w*(?:\s+się)?|co\s+się\s+zmieni\w*|różnic\w*|zmian\w*|versus|vs\.?|"
                              r",?\s*a\s+ile\b)",
                              re.IGNORECASE)
_LINKS = (r"(?:i|a|oraz|do|od|w|we|z|ze|na|za|po|roku|r\.|lat\w*|między|pomiędzy|semestr\w*|zimow\w*|letni\w*|"
          r"rok\w*\s+akademick\w*|wobec|względem|porównaniu|niż|jak|niż\s+w)")
_AROUND_GONE = re.compile(rf"(?:\s*\b{_LINKS}(?!\w))*\s*{_GONE}(?:\s*\b{_LINKS}(?!\w)|\s*{_GONE})*", re.IGNORECASE)


def comparison_topic(question: str) -> str:
    return _topic(question) or question


def _topic(question: str) -> str:
    text = question
    for _, pattern, _ in _RELATIVE_PERIODS:
        text = pattern.sub(_GONE, text)
    text = _COMPARISON_TEXT.sub(_GONE, _PERIOD_TEXT.sub(_GONE, text))
    text = _AROUND_GONE.sub(" ", text)
    text = re.sub(r",+([?.!])", r"\1", re.sub(r"\s+([?.!,])", r"\1", re.sub(r"\s{2,}", " ", text)))
    return text.strip(" ,")


def comparison_periods(question: str, today: date) -> list[Period]:
    """Okresy porównywane w pytaniu, po kolei. Rok kalendarzowy Y to dwa okresy, bo porozumienia stypendialne
    (`swiadczenia-ustalenia`) są na semestr: letni (Y-1)/Y (od 1 marca, dzień 15 kwietnia Y) i zimowy Y/(Y+1) (od
    1 października, dzień 15 listopada Y). Rok akademicki Y/(Y+1): zimowy i letni. Pytanie o semestr zimowy albo letni
    — tylko ten semestr; o zimowy i letni jednego roku akademickiego — te dwa. Dzień trwającego semestru to najwyżej
    dziś. Określenia względne liczymy od `today` (wybranego dnia stanu prawnego): „teraz” — trwający semestr, „w tym
    roku akademickim” — jego semestry, które już się zaczęły, „semestr wcześniej” — poprzedni semestr, „rok wcześniej”
    / „w zeszłym roku” — oba semestry poprzedniego roku akademickiego, „dwa lata temu” — sprzed dwóch lat. Pusta
    lista, gdy pytanie nie porównuje co najmniej dwóch okresów."""

    def semester(kind: str, first_year: int, note: str | None = None) -> tuple[str, Period]:
        start = date(first_year, 10, 1) if kind == "zimowy" else date(first_year + 1, 3, 1)
        end = date(first_year + 1, 3, 1) if kind == "zimowy" else date(first_year + 1, 10, 1)
        middle = date(start.year, 11, 15) if kind == "zimowy" else date(start.year, 4, 15)
        day = today if start <= today < middle else middle
        label = f"semestr {kind} {_cycle(first_year)}" + (f" ({note})" if note else "")
        return kind, Period(label, day, start, end)

    # Bieżący rok akademicki i semestr wybranego dnia (zimowy od 1 października do końca lutego).
    current = today.year if today.month >= 10 else today.year - 1
    winter_now = today.month >= 10 or today.month < 3

    def relative(name: str, note: str) -> list[tuple[str, Period]]:
        if name == "teraz":
            return [semester("zimowy" if winter_now else "letni", current, note)]
        if name == "ten rok":
            return [option for option in (semester("zimowy", current, note), semester("letni", current, note))
                    if option[1].start <= today]
        if name == "semestr wcześniej":
            return [semester("letni", current - 1, note) if winter_now else semester("zimowy", current, note)]
        back = 1 if name == "rok wcześniej" else 2
        return [semester("zimowy", current - back, note), semester("letni", current - back, note)]

    said = [(name, note) for name, pattern, note in _RELATIVE_PERIODS if pattern.search(question)]
    if not _YEARS_RANGE.search(question):
        question = _DASHED.sub(lambda m: f"{m.group(1)}/{m.group(2)}" if int(m.group(2)) == int(m.group(1)) + 1
                               else m.group(0), question)
    mentions: list[tuple[str, int]] = []
    taken: list[tuple[int, int]] = []
    for match in _CYCLE.finditer(question):
        mentions.append(("cykl", int(match.group(1))))
        taken.append(match.span())
    for match in _YEAR.finditer(question):
        if not any(start <= match.start() < end for start, end in taken):
            mentions.append(("rok", int(match.group(1))))
    mentions = sorted(set(mentions), key=lambda item: (item[1], item[0] == "rok"))
    named = _SEMESTER.search(question) is not None
    winter, summer = named and bool(_WINTER.search(question)), named and bool(_SUMMER.search(question))
    both_semesters = len(mentions) == 1 and mentions[0][0] == "cykl" and winter and summer
    if said:
        # Określenie względne z innym okresem („teraz a rok wcześniej”, „teraz i w 2024 roku”) — porównanie;
        # samo „w zeszłym roku” — tylko przy wyraźnym porównaniu wartości, wtedy z obecnym semestrem.
        if len(said) + len(mentions) < 2:
            if not _AGAINST_NOW.search(question) or said[0][0] in ("teraz", "ten rok"):
                return []
            said.insert(0, ("teraz", "obecnie"))
    elif not (len(mentions) >= 2 or both_semesters) or not (_COMPARISON.search(question) or _JOINED.search(question)
                                                            or both_semesters):
        return []
    candidates: list[tuple[str, Period]] = []
    for kind, year in mentions:
        if kind == "cykl":
            candidates += [semester("zimowy", year), semester("letni", year)]
        else:
            candidates += [semester("letni", year - 1, f"rok {year}"), semester("zimowy", year, f"rok {year}")]
    for name, note in said:
        candidates += relative(name, note)
    periods: list[Period] = []
    for name, period in candidates:
        if winter != summer and (name == "zimowy") != winter:
            continue  # pytanie tylko o semestr zimowy albo tylko o letni
        if period.start not in {known.start for known in periods}:
            periods.append(period)
    periods = sorted(periods, key=lambda period: period.start)
    # Najwyżej 6 okresów; przy nadmiarze zostają najnowsze (z obecnym semestrem, z którym zwykle porównujemy).
    return periods[-MAX_PERIODS:] if said else periods[:MAX_PERIODS]


def legal_day(fragment: str, today: date) -> date | None:
    """Dzień stanu prawnego: dokładna data, początek roku akademickiego, połowa miesiąca albo 1 lipca danego roku."""
    if exact := first_date(fragment):
        return exact
    if cycle := _CYCLE.search(fragment):
        # „rekrutacja na rok 2026/2027” trwa przed tym rokiem (nabór do 30 września): stan na lipiec, nie na październik.
        if re.search(r"rekrutac|nab[oó]r|przyjęci\w*\s+na\s+studia", fragment, re.IGNORECASE):
            return date(int(cycle.group(1)), 7, 1)
        # „w semestrze letnim 2025/2026” to wiosna drugiego roku: porozumienia na semestr letni obowiązują od 1 marca.
        if re.search(r"semestr\w*\s+letni|letni\w*\s+semestr", fragment, re.IGNORECASE):
            return date(int(cycle.group(1)) + 1, 3, 1)
        return date(int(cycle.group(1)), 10, 1)
    if month_year := _MONTH_YEAR.search(fragment):
        return date(int(month_year.group(2)), _ALL_MONTHS[month_year.group(1).lower()], 15)
    if year := _YEAR.search(fragment):
        return date(int(year.group(1)), 7, 1)
    if relative := _RELATIVE.search(fragment):
        shift = _shift(relative.group(1))
        if not shift:
            return None  # „w tym roku”: obowiązuje dzień wybrany w aplikacji
        if "akademick" in fragment.lower():
            return date(academic_year(today) + shift, 10, 1)
        return date(today.year + shift, 7, 1)
    return None


def cohort_of(fragment: str, today: date) -> str | None:
    """Cykl kształcenia z wypowiedzi o rozpoczęciu studiów, np. „od 2024 roku” → „2024/2025”."""
    if cycle := _CYCLE.search(fragment):
        first = int(cycle.group(1))
        return f"{first}/{first + 1}"
    if ordinal := _ORDINAL.search(fragment):
        return _cycle(academic_year(today) - (_ORDINALS[ordinal.group(1).lower()] - 1))
    if month_year := _MONTH_YEAR.search(fragment):
        year, month = int(month_year.group(2)), _ALL_MONTHS[month_year.group(1).lower()]
        # Studia zaczynające się w semestrze letnim (luty–czerwiec) należą do cyklu z poprzedniego roku.
        return _cycle(year - 1 if 2 <= month <= 6 else year)
    if year := _YEAR.search(fragment):
        return _cycle(int(year.group(1)))
    if relative := _RELATIVE.search(fragment):
        return _cycle(academic_year(today) + _shift(relative.group(1)))
    if _STARTING_NOW.search(fragment):
        return _cycle(academic_year(today))
    return None


def academic_year(day: date) -> int:
    """Rok, w którym zaczął się rok akademicki trwający w dniu `day` (od 1 października)."""
    return day.year if day.month >= 10 else day.year - 1


def polish_date(day: date) -> str:
    month = next(name for name, number in MONTHS.items() if number == day.month)
    return f"{day.day} {month} {day.year} r."


def _cycle(first_year: int) -> str:
    return f"{first_year}/{first_year + 1}"


def _shift(word: str) -> int:
    lowered = word.lower()
    return next(shift for prefix, shift in _SHIFTS.items() if lowered.startswith(prefix))


def _describes_act(question: str, fragment: str) -> bool:
    """Data tuż po słowach o przyjęciu aktu („zmiany, które Senat przyjął w kwietniu 2026”) mówi, kiedy akt
    przyjęto, a nie według jakiego dnia odpowiadać. Model pomijał to mimo polecenia."""
    text, part = _norm(question), _norm(fragment)
    position = text.find(part)
    return bool(_ACT_EVENT.search(text[max(0, position - 40) : position] + " " + part))


def said(fragment: str, question: str) -> bool:
    """Czy fragment (np. okres wskazany w pytaniu przepisanym z rozmowy) padł w słowach osoby pytającej."""
    return _quoted(fragment, question) is not None


def _quoted(fragment: str | None, question: str) -> str | None:
    """Fragment pytania wskazany przez model. Model cytuje niedokładnie („studiuję od 2024 roku” zamiast „Studiuję
    zaocznie budownictwo … od 2024 roku”, „rocznik” zamiast „rocznika”), więc wystarczy, że jego wyrazy występują
    w pytaniu w tej samej kolejności (także w innej formie). Zwraca odpowiadający fragment samego pytania."""
    words = _WORD.findall((fragment or "").lower())
    if not words:
        return None
    tokens = [(match.group(0).lower(), match.start(), match.end()) for match in _WORD.finditer(question)]
    position, start, end = 0, None, 0
    for word in words:
        while position < len(tokens) and not _same_word(tokens[position][0], word):
            position += 1
        if position == len(tokens):
            return None
        start = tokens[position][1] if start is None else start
        end = tokens[position][2]
        position += 1
    span = question[start:end]
    return span if len(_WORD.findall(span)) <= len(words) + 6 else None  # wyrazy rozrzucone po całym pytaniu


def _same_word(token: str, word: str) -> bool:
    return token == word or (len(word) >= 3 and token.startswith(word)) or (len(token) >= 3 and word.startswith(token))


def _norm(text: str) -> str:
    return " ".join(text.lower().split())
