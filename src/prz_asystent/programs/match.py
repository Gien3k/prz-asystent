"""Kierunek, stopień, forma i przedmioty z pytania (albo z profilu studiów) — klucz magazynu programów."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, replace
from functools import lru_cache
from pathlib import Path

import yaml

from ..studia.store import CourseRow, ProgramRow, Studia as Programs, key

GLOSSARY_PATH = Path("corpus/slownik.yaml")


def _case(pattern: str) -> int:
    """Wzorzec ze skrótem pisanym wielkimi literami („AiR”, „ZIP”, „IŚT”) — z rozróżnianiem wielkości liter."""
    return 0 if re.search(r"[A-ZŁŚŻ][a-z]?[A-ZŁŚŻ]", pattern) else re.IGNORECASE


def _aliases(path: Path = GLOSSARY_PATH) -> tuple[dict[str, list[str]], dict[str, list[re.Pattern[str]]],
                                                   list[tuple[re.Pattern[str], list[str]]]]:
    """Nazwy potoczne z corpus/slownik.yaml: kierunki z kontekstem (klucz nazwy → wzorce), kierunki wprost (klucz
    nazwy → skompilowane wzorce) i przedmioty (wzorzec → nazwy przedmiotów). Pamięć według ścieżki bezwzględnej
    (katalog roboczy bywa inny, np. w testach)."""
    return _load_aliases(path.resolve())


@lru_cache(maxsize=8)
def _load_aliases(path: Path) -> tuple[dict[str, list[str]], dict[str, list[re.Pattern[str]]],
                                       list[tuple[re.Pattern[str], list[str]]]]:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else {}
    contextual = {key(name): list(patterns) for name, patterns in (data.get("kierunki") or {}).items()}
    direct = {key(name): [re.compile(pattern, _case(pattern)) for pattern in patterns]
              for name, patterns in (data.get("kierunki_wprost") or {}).items()}
    courses = [(re.compile(pattern, _case(pattern)), list(names))
               for pattern, names in (data.get("przedmioty") or {}).items()]
    return contextual, direct, courses


@dataclass(frozen=True)
class Studies:
    """Studia osoby pytającej (profil z USOS albo pytanie): części klucza magazynu, każda może być nieznana."""

    name: str | None = None  # kierunek
    level: str | None = None  # pierwszego stopnia | drugiego stopnia | jednolite magisterskie
    form: str | None = None  # stacjonarne | niestacjonarne
    cycle: str | None = None
    faculty: str | None = None
    semester: int | None = None
    usos: str | None = None  # id programu w USOS (z profilu)
    code: str | None = None  # kierunek w KRK (wydział + kierunek, np. EF) — z mapowania id USOS
    block: str | None = None  # blok (specjalność, S z KRK) wybrany w profilu
    start: str | None = None  # semestr rozpoczęcia z USOS: „Z” (październik) albo „L” (luty, marzec)
    from_profile: bool = False  # kierunek z profilu osoby pytającej (pytanie go nie zmienia)


def _stem(word: str) -> str:
    """Wzorzec odmiany wyrazu nazwy: „Informatyka” → „informat\\w*” (na informatyce, informatykę)."""
    word = word.lower()
    return re.escape(word[: max(4, len(word) - 3)]) + r"\w*" if len(word) > 4 else re.escape(word) + r"\w*"


def name_pattern(name: str) -> str:
    return r"\s+".join(_stem(word) for word in re.findall(r"\w+", name))


# Inna osoba niż pytająca („mój współlokator z MiBM”, „koleżanka studiuje na budownictwie”) — także z literówką
# („wspólokator”). Członkowie rodziny i „ktoś” tylko razem ze słowami o studiach (pytanie o dochód męża przy
# stypendium socjalnym dotyczy osoby pytającej).
PERSON = (r"(?:wsp[oó][lł]{1,2}okator\w*|współmieszka\w*|kole(?:g(?!ium)\w*|żank\w*|dz\w*)|znajom(?:y|a|ego|ej|ym|ych"
          r"|i|emu)\b|przyjaci\w*|ziom\w*|dziewczyn\w*|chłopa(?:k|ka|kiem|kowi)\b|kuzyn\w*|partner(?:a|ka|ki|ce|owi"
          r"|em|ką)?\b|brat(?:a|u|em|owi)?\b|siostr\w*|syn(?:a|owi|em)?\b|cór(?:ka|ki|ce|kę|ką)\b|mąż\b|męża\b"
          r"|żon(?:a|y|ie|ę|ą)\b|ktoś\b|kogoś\b|komuś\b)")
_PERSON = re.compile(rf"\b{PERSON}", re.IGNORECASE)
_STUDY_WORDS = re.compile(r"\bzaj[eę]ci\w*|\bprzedmio\w*|\bplan\w*\s+(?:zaj|stud)|\bsemestr\w*|\bkierun\w*|\bstudiuj\w*"
                          r"|\bstudi(?:a|ów|ach)\b|\begzamin\w*|\bprowadz\w*|\bwykład\w*|\bćwicze\w*|\blaborat\w*"
                          r"|\bprogram\w*\s+studiów|\bjest\s+na\s+\w+|\b(?:ma|mają)\s+(?:teraz\s+)?zaj", re.IGNORECASE)


def other_person(question: str) -> bool:
    """Pytanie o studia innej osoby niż pytająca („jakie zajęcia ma mój współlokator z MiBM?”) — profil studiów
    osoby pytającej (USOS) jej nie dotyczy."""
    return bool(_PERSON.search(question)) and bool(_STUDY_WORDS.search(question))


# Kierunek w pytaniu tylko ze wskazówką: „na informatyce”, „kierunek matematyka”, „studiuję zarządzanie”,
# „informatyka I stopnia”, „ile trwa informatyka”, „współlokator z mechaniki i budowy maszyn”, „jestem z budownictwa”
# — „powtarzanie matematyki” to przedmiot, nie kierunek.
_FORM_WORD = r"(?:(?:zaoczn|dzienn|stacjonarn|niestacjonarn)\w*\s+)?"
_STRONG = (rf"\bkierun\w*\s+(?:studiów\s+)?|\bstudiuj\w*\s+(?:na\s+)?{_FORM_WORD}"
           rf"|\b{PERSON}[\s,]+(?:[^\W\d_]+[\s,]+){{0,3}}?(?:z|ze|na|od|w|we)\s+(?:kierunku\s+)?{_FORM_WORD}"
           rf"|\b(?:jestem|jest|są|jesteś|byłe?m|była?m?)\s+(?:teraz\s+)?(?:z|ze|na)\s+(?:kierunku\s+)?{_FORM_WORD}"
           rf"|\bstudent(?:ka|ki|ce|ów|ach|om|ami|em|a|owi)?\s+(?:z|ze|na)\s+(?:kierunku\s+)?{_FORM_WORD}")
_BEFORE = (rf"(?:\bna\s+(?:kierunku\s+)?{_FORM_WORD}|{_STRONG}|\btrwa(?:ją)?\s+(?:studia\s+(?:na\s+)?)?"
           rf"|\b(?:z|ze|dla)\s+kierunku\s+|\bprogram(?:u|ie|em|y|ów)?\s+(?:studiów\s+)?(?:na\s+|dla\s+)?"
           rf"(?:kierunku\s+)?|\bplan(?:u|ie|em|y|ów)?\s+(?:zajęć\s+|studiów\s+)?(?:na\s+|dla\s+|z\s+)?(?:kierunku\s+)?"
           rf"|\bstudi(?:a|ów|ach)\s+(?:na\s+)?{_FORM_WORD}"
           rf"|\bsemestr\w*\s+(?:studiów\s+)?{_FORM_WORD}|\brok\w*\s+(?:studiów\s+)?{_FORM_WORD})")
_AFTER = r"(?=\s+(?:I|II|pierwsz\w+|drug\w+)\s+stopni|\s+(?:stacjonarn|niestacjonarn|zaoczn|dzienn))"
# „z mechaniki i budowy maszyn” bez innej wskazówki — tylko nazwy wielowyrazowe i nie po słowach o zajęciach
# („egzamin z inżynierii materiałowej” to przedmiot).
_COURSE_BEFORE = re.compile(r"\b(?:egzamin\w*|zaliczen\w*|zaliczy\w*|kolokw\w*|ocen\w*|wykład\w*|ćwicze\w*|laborat\w*"
                            r"|projekt\w*|przedmio\w*|kurs\w*|zajęci\w*|zajęć|lekcj\w*|sprawdzian\w*|test\w*|kartkówk\w*"
                            r"|poprawk\w*|warun\w*|powtarza\w*|materiał\w*|notatk\w*|książ\w*|podręcz\w*)\s*$",
                            re.IGNORECASE)


def _content_words(name: str) -> int:
    return len([word for word in re.findall(r"\w+", name) if len(word) > 2])


def _mentions(name: str) -> list[re.Pattern[str]]:
    """Wzmianki o kierunku: nazwa z KRK i nazwy potoczne ze słownika — po „na”, „kierunek”, „studiuję”, po słowach
    o innej osobie („współlokator z”) albo przed stopniem i formą — oraz skróty i nazwy jednoznaczne same w sobie
    („AiR”, „w szkole doktorskiej”)."""
    return _compiled_mentions(name, GLOSSARY_PATH.resolve())


@lru_cache(maxsize=512)
def _compiled_mentions(name: str, path: Path) -> list[re.Pattern[str]]:
    contextual, direct, _ = _load_aliases(path)
    pattern = "(?:" + "|".join([name_pattern(name)] + contextual.get(key(name), [])) + ")"
    return [re.compile(rf"{_BEFORE}{pattern}\b", re.IGNORECASE), re.compile(rf"\b{pattern}{_AFTER}", re.IGNORECASE),
            *direct.get(key(name), [])]


def _bare_mention(name: str, question: str) -> bool:
    """Nazwa wielowyrazowa po „z”, „ze”, „dla”, „o” („współlokator z mechaniki i budowy maszyn”, „plan dla inżynierii
    i analizy danych”) — nie po słowach o zajęciach („egzamin z inżynierii materiałowej”)."""
    if _content_words(name) < 2:
        return False
    for match in _bare_pattern(name).finditer(question):
        if not _COURSE_BEFORE.search(question[: match.start()]):
            return True
    return False


@lru_cache(maxsize=256)
def _bare_pattern(name: str) -> re.Pattern[str]:
    return re.compile(rf"\b(?:z|ze|dla|o|od)\s+({name_pattern(name)})\b", re.IGNORECASE)


def _fold(text: str) -> str:
    return text.lower().translate(str.maketrans("ąćęłńóśźż", "acelnoszz"))


def _near(word: str, stem: str) -> bool:
    """Wyraz z literówką pasuje do rdzenia nazwy: jedna zamiana, brak, nadmiar albo przestawienie liter (rdzenie od
    6 liter, ta sama pierwsza litera) — „inforamtyce” do „informat”, „budownitwie” do „budowni”."""
    word, stem = _fold(word), _fold(stem)
    if len(stem) < 6 or not word or word[0] != stem[0]:
        return False
    head = word[: len(stem) + 1]
    for size in (len(stem) - 1, len(stem), len(stem) + 1):
        part = head[:size]
        if part == stem:
            return True
        if abs(len(part) - len(stem)) <= 1 and _distance(part, stem) <= 1:
            return True
    return False


def _distance(first: str, second: str) -> int:
    """Odległość edycyjna z przestawieniem sąsiednich liter (Damerau–Levenshtein, wariant ograniczony)."""
    rows = [[0] * (len(second) + 1) for _ in range(len(first) + 1)]
    for i in range(len(first) + 1):
        rows[i][0] = i
    for j in range(len(second) + 1):
        rows[0][j] = j
    for i in range(1, len(first) + 1):
        for j in range(1, len(second) + 1):
            cost = 0 if first[i - 1] == second[j - 1] else 1
            rows[i][j] = min(rows[i - 1][j] + 1, rows[i][j - 1] + 1, rows[i - 1][j - 1] + cost)
            if i > 1 and j > 1 and first[i - 1] == second[j - 2] and first[i - 2] == second[j - 1]:
                rows[i][j] = min(rows[i][j], rows[i - 2][j - 2] + 1)
    return rows[-1][-1]


_STRONG_CONTEXT = re.compile(rf"(?:{_STRONG}|\bna\s+kierunku\s+{_FORM_WORD})", re.IGNORECASE)


def _fuzzy_mention(name: str, question: str) -> bool:
    """Nazwa kierunku z literówką po wyraźnej wskazówce („na kierunku inforamtyka”, „współlokator z budownitwa”):
    każdy wyraz nazwy (poza spójnikami) pasuje do kolejnego wyrazu pytania z co najwyżej jedną literówką."""
    words = [word.lower() for word in re.findall(r"\w+", name)]
    stems = [word[: max(4, len(word) - 3)] if len(word) > 4 else word for word in words]
    if not any(len(stem) >= 6 for stem in stems):
        return False
    for context in _STRONG_CONTEXT.finditer(question):
        following = re.findall(r"\w+", question[context.end():])[: len(words)]
        if len(following) < len(words):
            continue
        if all(_near(word, stem) if len(stem) >= 6 else _fold(word).startswith(_fold(stem))
               for word, stem in zip(following, stems)):
            return True
    return False


_ROMAN = {"I": "1", "II": "2", "III": "3", "IV": "4", "V": "5"}


def _numbers(text: str) -> set[str]:
    """Numery z nazwy albo pytania, także rzymskie („Fizyka II” → 2, „analiza 1” → 1)."""
    return (set(re.findall(r"(?<![\d,.])\b\d\b(?![\d,.])", text))
            | {_ROMAN[roman] for roman in re.findall(r"\b(I{1,3}|IV|V)\b", text)})


def expand_course_aliases(question: str, courses: list[CourseRow]) -> str:
    """Nazwy potoczne przedmiotów ze słownika („analiza 1”, „bazki”, „AiSD”) zamienione na nazwę przedmiotu z planu
    programu: pierwsza nazwa ze słownika, od której zaczyna się nazwa jakiegoś przedmiotu programu (z tym samym
    numerem, także rzymskim: „Analiza matematyczna 1” pasuje do „Analiza matematyczna I”)."""
    _, _, aliases = _aliases()
    own = [(course.name.lower(), course.name) for course in courses]
    for pattern, names in aliases:
        match = pattern.search(question)
        if not match:
            continue
        # Najpierw przedmiot z tym samym numerem, potem bez numeru („Analiza matematyczna i algebra liniowa”).
        chosen = next((name for strict in (True, False) for name in names
                       if any(lower.startswith(re.sub(r"\s+(?:\d|I{1,3}|IV|V)$", "", match.expand(name)).lower())
                              and (not strict or not _numbers(match.expand(name))
                                   or _numbers(match.expand(name)) & _numbers(original))
                              for lower, original in own)), None)
        if chosen is not None:
            question = question[: match.start()] + match.expand(chosen) + question[match.end():]
    return question


def mentioned_programs(question: str, programs: Programs) -> list[str]:
    """Nazwy kierunków z magazynu wskazane w pytaniu (najdłuższe nazwy najpierw, bez nazw zawartych w dłuższych)."""
    found: list[str] = []
    for name in programs.names:
        if any(pattern.search(question) for pattern in _mentions(name)) or _bare_mention(name, question):
            if not any(key(name) in key(longer) for longer in found):
                found.append(name)
    if not found:
        # Literówka w nazwie po wyraźnej wskazówce („współlokator z budownitwa”, „na kierunku inforamtyka”).
        found = [name for name in programs.names if _fuzzy_mention(name, question)][:1]
    return found


def without_program(question: str, name: str | None) -> str:
    """Pytanie bez wzmianki o kierunku („… na matematyce I stopnia” → „… I stopnia”): jej słowa nie wskazują
    przedmiotu („Analizy matematycznej 1 na matematyce”). Nazwę wielowyrazową („Inżynieria i analiza danych”)
    usuwamy w każdym miejscu pytania — przepisane pytanie z rozmowy podaje ją bez „na kierunku”."""
    for pattern in _mentions(name) if name else []:
        question = pattern.sub(" ", question)
    if name and len(re.findall(r"\w+", name)) >= 2:
        question = re.sub(rf"\b{name_pattern(name)}\b", " ", question, flags=re.IGNORECASE)
    return question


# Semestr, rok i stopień studiów w pytaniu („na 2 semestrze”, „semestr II”, „drugim semestrze”, „II stopnia”) — to
# nie numery ani słowa nazw przedmiotów („Przedmiot wybieralny II”).
_ORDINAL = r"(?:pierwsz|drug|trzec|czwart|piąt|szóst|siódm|ósm|dziewiąt|dziesiąt)\w*"
_ROMAN_NUMBER = r"(?-i:[IVX]{1,4})"  # wielkimi literami („i” to spójnik)
STUDY_PERIOD = re.compile(rf"\b(?:\d{{1,2}}|{_ROMAN_NUMBER})\s*\.?\s*(?:-\s*[a-ząęó]{{1,4}}\s+)?"
                          rf"(?:semestr|rok|stopi?e?[nń])\w*"
                          rf"|\b(?:semestr|rok)\w*\s+(?:nr\s+)?(?:\d{{1,2}}|{_ROMAN_NUMBER})\b"
                          rf"|\b{_ORDINAL}\s+(?:semestr|rok|stopi?e?[nń])\w*", re.IGNORECASE)


def without_study_period(question: str) -> str:
    return STUDY_PERIOD.sub(" ", question)


def asked_level(question: str) -> str | None:
    if re.search(r"\b(?:II|drug\w+)\s+stopni|\bmagister(?:k|c|sk)\w*|\buzupełniając", question, re.IGNORECASE):
        return "drugiego stopnia"
    if re.search(r"\b(?:I|pierwsz\w+)\s+stopni|\binżynier(?:[kc]|sk)\w*|\blicencja[tc]\w*", question, re.IGNORECASE):
        return "pierwszego stopnia"
    return None


def asked_form(question: str) -> str | None:
    if re.search(r"\bniestacjonarn\w*|\bzaoczn\w*", question, re.IGNORECASE):
        return "niestacjonarne"
    if re.search(r"\bstacjonarn\w*|\bdzienn\w*", question, re.IGNORECASE):
        return "stacjonarne"
    return None


_FACULTY_SHORT = re.compile(r"\b(?:WEiI|WZ|WCh|WBIŚiA|WMiFS|WMT|WBMiL)\b")


def studies(question: str, programs: Programs, profile: Studies | None = None,
            cycle: str | None = None) -> Studies:
    """Studia z pytania, uzupełnione profilem: pytanie ma pierwszeństwo (kierunek, stopień, forma, cykl). Pytanie
    o inną osobę („mój współlokator z MiBM”) — bez profilu osoby pytającej. Specjalność z pytania („(specjalność:
    Pilotaż)”, wybór pod odpowiedzią) ma pierwszeństwo przed specjalnością z profilu."""
    found = _studies(question, programs, Studies() if other_person(question) else (profile or Studies()), cycle)
    if found.name and hasattr(programs, "find"):
        rows = programs.find(found.name, found.level, found.form, found.cycle, code=found.code)
        if (block := asked_speciality(question, rows)) is not None:
            found = replace(found, block=block)
    return found


def speciality_core(name: str) -> str:
    """Nazwa specjalności bez oznaczenia z KRK: „AA - Inżynieria systemów informatycznych” → „Inżynieria systemów
    informatycznych”, „BT 1. Zarządzanie finansami” → „Zarządzanie finansami”."""
    return re.sub(r"^[A-ZĄĆĘŁŃÓŚŹŻ]{1,4}(?:\s*\d+)?\s*[-–.:]\s*", "", name).strip() or name


def asked_speciality(question: str, rows: list[ProgramRow]) -> str | None:
    """Specjalność (S z KRK) nazwana w pytaniu: „specjalność: Pilotaż”, „na specjalności inżynieria systemów
    informatycznych”; jednowyrazowa nazwa tylko po słowie „specjalność”."""
    marked = re.search(r"\bspecjalnoś\w*\s*:?\s*[„\"]?(.+?)[”\"]?\s*(?:\)|$|[,;?])", question, re.IGNORECASE)
    for row in rows:
        for ident, name in sorted(row.specialities.items(), key=lambda item: -len(item[1])):
            core = speciality_core(name)
            if marked and key(marked.group(1)) in (key(core), key(name)):
                return ident
            if _content_words(core) >= 2 and re.search(rf"\b{name_pattern(core)}\b", question, re.IGNORECASE):
                return ident
            if marked and re.search(rf"\b{name_pattern(core)}\b", marked.group(1), re.IGNORECASE):
                return ident
    return None


def _studies(question: str, programs: Programs, profile: Studies, cycle: str | None) -> Studies:
    names = mentioned_programs(question, programs)
    # Id programu z USOS wskazuje kierunek w KRK wprost (nazwa z USOS bywa inna: „Informatyka, st. I-go stopnia”).
    mapped = programs.programme_of_usos(profile.usos) if profile.usos else None
    own_name = next((row.name for row in programs.rows if row.code == mapped[0]), profile.name) if mapped \
        else profile.name
    # Pytanie wymienia kierunek osoby („jakie mam zajęcia na infie?”) — dalej jej profil: specjalność, semestr.
    asked_faculty = _FACULTY_SHORT.search(question)
    own_faculty = getattr(programs, "faculty_of", {}).get(mapped[0]) if mapped else None
    own = bool(names) and bool(own_name) and key(names[0]) == key(own_name) \
        and asked_level(question) in (None, mapped[1] if mapped else profile.level) \
        and (asked_faculty is None or own_faculty is None or asked_faculty.group(0) == own_faculty)
    name = names[0] if names else profile.name
    from_profile = not names or own
    code = level = form = None
    if from_profile and mapped:
        code, level, form = mapped
        name = own_name
    return Studies(name=name,
                   level=asked_level(question) or (profile.level if from_profile else None) or level,
                   form=asked_form(question) or (profile.form if from_profile else None) or form,
                   cycle=cycle or profile.cycle,
                   # Skrót wydziału w pytaniu („ZIP na WMT”) ma pierwszeństwo przed profilem.
                   faculty=(asked.group(0) if (asked := _FACULTY_SHORT.search(question))
                            else profile.faculty if from_profile else None),
                   # Inny rocznik w pytaniu niż w profilu — semestr z profilu go nie dotyczy.
                   semester=profile.semester if from_profile and (not cycle or cycle == profile.cycle) else None,
                   usos=profile.usos if from_profile else None,
                   code=code,
                   block=profile.block if from_profile else None,
                   start=profile.start if from_profile and (not cycle or cycle == profile.cycle) else None,
                   from_profile=from_profile and bool(profile.name or profile.usos))


def same_faculty(row: ProgramRow, faculty: str, programs: Programs) -> bool:
    """Wydział programu to wydział z profilu albo pytania: skrót („WMT”) albo nazwa, także dłuższa z USOS („Wydział
    Mechaniczno-Technologiczny w Stalowej Woli” — w magazynie bez „w Stalowej Woli”)."""
    wanted, own = key(faculty), key(row.faculty or "")
    short = getattr(programs, "faculty_of", {}).get(row.code)
    return bool(own) and (wanted.startswith(own) or own.startswith(wanted)) or bool(short) and key(short) == wanted


def programs_for(found: Studies, programs: Programs) -> list[ProgramRow]:
    """Programy pasujące do znanych części klucza; bez kierunku — żadne. Ta sama nazwa kierunku na dwóch wydziałach
    („Zarządzanie i inżynieria produkcji”: WBMiL i WMT) — program wydziału osoby, gdy go znamy."""
    if not found.name:
        return []
    rows = programs.find(found.name, found.level, found.form, found.cycle, code=found.code)
    if found.faculty and not found.code:
        own = [row for row in rows if same_faculty(row, found.faculty, programs)]
        rows = own or rows
    return rows


# Słowa pytania, które nie wskazują przedmiotu.
_NOT_COURSE = {"powta", "powtó", "opłat", "zapła", "płacę", "koszt", "przed", "zajęć", "zajęc", "semes", "studi",
               "kieru", "warun", "niezd", "zalic", "egzam", "godzi", "punkt", "który", "którą", "jakie", "jaka",
               "wynos", "ects", "trwaj", "pierw", "drugi", "stopn", "stacj", "niest", "planu", "dyplo", "ukońc",
               "jeśli", "czy", "muszę", "będzi", "trzeb"}


MAX_SINGLE = 4  # najwięcej przedmiotów pasujących jednym wyrazem, które pokazujemy
_SHORT = {"ile", "mam", "czy", "jak", "się", "dla", "nie", "ich", "jej", "mój", "moj", "tak", "albo", "lub", "oraz",
          "też", "ten", "tej", "tym", "jest", "był"}


def _words(text: str) -> set[str]:
    """Rdzenie wyrazów (pierwsze 5 liter; krótsze wyrazy od 3 liter w całości), bez słów pytania o opłatę i program."""
    return {word[:5] for word in re.findall(r"[^\W\d_]{3,}", text.lower())
            if word not in _SHORT and word[:5] not in _NOT_COURSE}


def _same(asked: str, own: str) -> bool:
    """„baz” (z „baz danych”) pasuje do „bazy”; dłuższe — pierwsze 5 liter."""
    return own.startswith(asked) if len(asked) < 5 else asked == own


def numbered_match(question: str, courses: list[CourseRow]) -> bool:
    """Któryś z dopasowanych przedmiotów ma numer z pytania („fizyka 1” → „Fizyka 1”, nie „Fizyka współczesna”)."""
    asked = _numbers(without_study_period(question))
    return bool(asked) and any(asked & _numbers(course.name) for course in courses)


def best_programme(question: str, rows: list[ProgramRow], match: Callable[[ProgramRow], list[CourseRow]],
                   ) -> tuple[ProgramRow, list[CourseRow]] | None:
    """Bez stopnia w pytaniu: program kierunku, którego przedmiot pasuje do pytania — najpierw z numerem z pytania,
    potem stacjonarne."""
    found = [(row, courses) for row in sorted(rows, key=lambda row: row.form != "stacjonarne")
             if (courses := match(row))]
    if not found:
        return None
    return max(found, key=lambda item: numbered_match(question, item[1]))


def matching_courses(question: str, program: ProgramRow, exclude: str | None = None,
                     block: str | None = None, single_limit: int | None = MAX_SINGLE) -> list[CourseRow]:
    """Przedmioty programu, których nazwy mają najwięcej wspólnych wyrazów z pytaniem (rdzenie 5 liter): „Ile zapłacę
    za powtarzanie matematyki?” na informatyce → „Analiza matematyczna i algebra liniowa”, „Matematyka dyskretna”.
    Wzmianka o kierunku `exclude` („na matematyce”) się nie liczy, a numer z pytania („Analiza matematyczna 1”)
    zawęża wybór do przedmiotów z tym numerem. Puste, gdy żaden przedmiot nie pasuje."""
    text = expand_course_aliases(without_study_period(without_program(question, exclude)), program.courses_in(block))
    asked = _words(text)
    numbers = _numbers(text)
    if not asked:
        return []
    scored = []
    for course in program.courses_in(block):
        own = _words(course.name)
        matched = sum(1 for word in own if any(_same(question_word, word) for question_word in asked))
        if matched:
            # Najwięcej wspólnych wyrazów, a przy remisie — nazwa pokryta w największej części („Bazy danych” przed
            # „Integrowanie aplikacji .NET z systemami baz danych”).
            scored.append(((matched, matched / len(own)), course))
    if not scored:
        return []
    best = max(score for score, _ in scored)
    if best[0] >= 2:
        chosen = [course for score, course in scored if score == best]
    else:
        # Jeden wspólny wyraz („matematyki”): wszystkie takie przedmioty, a gdy jest ich więcej niż MAX_SINGLE —
        # żadnego (lepiej zapytać o nazwę niż zgadywać).
        chosen = [course for score, course in scored if score[0] == 1]
        if single_limit is not None and len({course.name for course in chosen}) > single_limit:
            return []
    numbered = [course for course in chosen if numbers & _numbers(course.name)]
    chosen = numbered or chosen
    unique: dict[tuple[str, int], CourseRow] = {}
    for course in chosen:
        unique.setdefault((course.name, course.semester), course)
    return list(unique.values())
