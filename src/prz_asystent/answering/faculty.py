"""Dane wydziałów w odpowiedzi: wydział osoby pytającej (pytanie, kierunek albo profil), karta „Formularze” (wykaz
formularzy z linkami, decyzja 3) i karta „Zagadnienia na egzamin dyplomowy” (kierunek i stopień).

Formularze i zagadnienia to nie przepisy: model dostaje je jako wskazówkę (bez numeru przepisu), a aplikacja pokazuje
osobne karty z linkami do plików i stron wydziałów. Zasady sprawy (terminy, warunki) nadal pochodzą z przepisów.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import yaml

from ..programs.match import Studies, asked_level, programs_for
from ..studia.store import FormRow, Studia, TopicRow, key
from .hints import Hint

PLAN_PATH = Path("corpus/plan-dokumentow.yaml")
CONFIG_PATH = Path("corpus/wydzialy.yaml")

# Wydział w pytaniu: skrót (z rozróżnianiem wielkości liter) albo nazwa w odmianie („na Wydziale Chemicznym”).
FACULTY_WORDS: dict[str, tuple[str, str]] = {
    "WEiI": (r"\bWEiI\b", r"\bwydzia\w*\s+elektrotechniki\b|\belektrotechniki\s+i\s+informatyki\b"),
    "WZ": (r"\bWZ\b", r"\bwydzia\w*\s+zarządzania\b"),
    "WCh": (r"\bWCh\b", r"\bwydzia\w*\s+chemiczn\w*"),
    "WBIŚiA": (r"\bWBI[ŚS]i?A\b", r"\bwydzia\w*\s+budownictwa\b"),
    "WMiFS": (r"\bWMiFS\b", r"\bwydzia\w*\s+matematyki\b|\bmatematyki\s+i\s+fizyki\s+stosowanej\b"),
    "WMT": (r"\bWMT\b", r"\bwydzia\w*\s+mechaniczno-technologiczn\w*|\bstalow\w*\s+wol\w*"),
    "WBMiL": (r"\bWBMiL\b", r"\bwydzia\w*\s+budowy\s+maszyn\b|\bbudowy\s+maszyn\s+i\s+lotnictwa\b"),
}


def faculties(path: Path = PLAN_PATH) -> dict[str, dict[str, str]]:
    """Skrót → {krk, nazwa, strona} z planu rozbudowy (pamięć według ścieżki bezwzględnej)."""
    return _faculties(path.resolve())


@lru_cache(maxsize=8)
def _faculties(path: Path) -> dict[str, dict[str, str]]:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else {}
    return {item["skrot"]: item for item in data.get("wydzialy") or []}


def asked_faculty(question: str) -> str | None:
    for short, (abbreviation, name) in FACULTY_WORDS.items():
        if re.search(abbreviation, question) or re.search(name, question, re.IGNORECASE):
            return short
    return None


def programme_code(found: Studies, store: Studia) -> str | None:
    """Kod kierunku KRK osoby (profil USOS albo jednoznaczna nazwa z pytania)."""
    if found.code or not found.name:
        return found.code
    codes = {row.code for row in programs_for(found, store) or store.find(found.name)}
    return codes.pop() if len(codes) == 1 else None


def faculty_of(question: str, found: Studies, store: Studia) -> str | None:
    """Wydział osoby pytającej: z pytania, z kierunku (pytanie albo profil, kod KRK → wydział), z nazwy wydziału
    w profilu USOS. None — wydział nieznany."""
    named = asked_faculty(question)
    if named:
        return named
    code = programme_code(found, store)
    owners = getattr(store, "faculty_of", {})  # magazyn bez tabeli kierunków (testy, starszy plik) — bez wydziału
    if code and owners.get(code) in faculties():
        return owners[code]
    if found.faculty:
        for short, item in faculties().items():
            if key(item["nazwa"]) == key(found.faculty) or short.lower() == found.faculty.lower():
                return short
    return None


# --- formularze --------------------------------------------------------------------------------------------------------

# Pytanie o sam formularz (nazwa, skąd go pobrać), a nie o zasady sprawy: „Jak tworzona jest lista rankingowa na
# podstawie wniosków o stypendium?” albo „Kiedy można złożyć wniosek…?” to pytania o przepisy (ewaluacja: P020, P030).
FORM_TRIGGER = re.compile(
    r"\bjak\w*\s+(?:wniosek|wnioski|wniosku|podani\w*|formularz\w*|druk\w*|pism\w*)"
    r"|\bjak\w*\s+dokument\w*\s+(?:\w+\s+){0,2}(?:złożyć|wypełnić|dostarczyć|przynieść)"
    r"|\bskąd\s+(?:\w+\s+){0,2}(?:wziąć|pobrać|ściągnąć)|\bgdzie\s+(?:\w+\s+){0,1}(?:znajdę|znaleźć|jest|są|pobrać)"
    r"\s+(?:\w+\s+){0,2}(?:wnios|podani|formularz|druk|wz[oó]r|oświadczeni|skierowani)"
    r"|\bwz[oó]r\w*\s+(?:wniosku|podania|oświadczenia|umowy|skierowania|pisma)|\bformularz\w*|\bdruk(?:i|u|iem|ów)?\b"
    r"|\bdo\s+pobrania|\bjak\s+(?:napisać|wypełnić)\s+(?:wniosek|podanie|pismo)|\bna\s+jakim\s+(?:druku|formularzu)"
    r"|\bco\s+(?:mam|trzeba|należy|muszę)\s+(?:złożyć|wypełnić|napisać)", re.IGNORECASE)
MAX_FORMS = 6
_FORM_NOUN = re.compile(r"\bwnios\w*|\bpodani\w*|\bformularz\w*|\bdruk\w*|\bwz[oó]r\w*|\bpism\w*|\boświadczeni\w*",
                        re.IGNORECASE)
ALL_FORMS = 40  # wykaz wszystkich formularzy wydziału
_ALL_FORMS = re.compile(r"\bwnioski\b|\bformularze\b|\bdruki\b|\bwszystkie\b", re.IGNORECASE)


def matters(path: Path = CONFIG_PATH) -> dict[str, dict[str, str]]:
    """Kategorie spraw formularzy z corpus/wydzialy.yaml (pamięć według ścieżki bezwzględnej)."""
    return _matters(path.resolve())


@lru_cache(maxsize=8)
def _matters(path: Path) -> dict[str, dict[str, str]]:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else {}
    return (data.get("formularze") or {}).get("sprawy") or {}


def asked_matters(question: str) -> list[str]:
    found = []
    for name, matter in matters().items():
        if name != "inne" and re.search(matter["pytanie"], question, re.IGNORECASE):
            found.append(name)
    # Wznowienie w celu obrony zawiera ogólne „wznowienie”; dyplom — duplikat i odpis.
    if "wznowienie_obrona" in found and "wznowienie" in found:
        found.remove("wznowienie")
    return found


@dataclass
class FormsCard:
    matters: list[str]
    faculty: str | None
    forms: list[FormRow] = field(default_factory=list)
    pages: dict[str, str] = field(default_factory=dict)  # skrót wydziału → strona „do pobrania”

    @property
    def faculty_name(self) -> str | None:
        return faculties().get(self.faculty or "", {}).get("nazwa")


def forms_card(question: str, store: Studia, faculty: str | None, programme: str | None = None,
               level: str | None = None) -> FormsCard | None:
    """Karta formularzy dla pytania o wniosek, podanie albo druk w sprawie rozpoznanej w pytaniu. `programme` (kod
    KRK) i `level`: formularze ze stron kierunku (praktyki na WZ) — tylko kierunku i stopnia osoby."""
    wanted = asked_matters(question)
    # Druk wymieniony razem z rozpoznaną sprawą („potrzebuję wniosek o podanie na IOS”) — karta z plikiem także bez
    # słów „skąd pobrać”.
    if not FORM_TRIGGER.search(question) and not (wanted and _FORM_NOUN.search(question)):
        return None
    if not wanted and faculty and _ALL_FORMS.search(question):
        # „Wnioski do dziekanatu mojego wydziału” (kafelek pulpitu): wszystkie formularze ze strony wydziału.
        rows = [row for row in store.forms(faculty) if row.faculty == faculty]
        pages = {short: item.get("sekcje", {}).get("formularze") for short, item in faculties().items()
                 if item.get("sekcje", {}).get("formularze")}
        return FormsCard(["wnioski i formularze wydziału"], faculty, rows[:ALL_FORMS], pages) if rows else None
    if not wanted:
        return None
    rows = store.forms(faculty, wanted)
    if faculty and not any(row.faculty == faculty for row in rows):
        rows = store.forms(None, wanted)  # wydział nie ma takiego formularza na stronie — wzór ogólnouczelniany
    if not rows and not faculty:
        # Bez wspólnego wzoru (np. IOS: każdy wydział ma własny plik) — formularz każdego wydziału.
        every = store.forms(None, wanted) or [row for short in faculties() for row in store.forms(short, wanted)
                                              if row.faculty == short]
        seen: set[str] = set()
        rows = [row for row in every if not (row.faculty in seen or seen.add(row.faculty))]
    own = [row for row in rows if not row.programme or not programme or row.programme == programme]
    rows = [row for row in own if not row.level or not level or row.level == level] or own or rows
    if not rows:
        return None
    # Najpierw formularze wydziału, potem ogólnouczelniane, w kolejności spraw z pytania i stron wydziału.
    rows.sort(key=lambda row: (row.faculty != faculty, wanted.index(row.matter) if row.matter in wanted else 99))
    pages = {short: item.get("sekcje", {}).get("formularze") for short, item in faculties().items()
             if item.get("sekcje", {}).get("formularze")}
    return FormsCard(wanted, faculty, rows[:MAX_FORMS], pages)


def forms_data(card: FormsCard) -> str:
    names = [matters().get(matter, {}).get("nazwa", matter) for matter in card.matters]
    lines = ["Wykaz formularzy ze stron wydziałów i uczelni (to nie przepis z listy: nie wskazuj go numerem przepisu; "
             "aplikacja pokaże kartę „Formularze” z linkami do plików). Sprawa: " + "; ".join(names) + "."]
    if card.faculty:
        lines.append(f"Wydział osoby pytającej: {card.faculty_name} ({card.faculty}).")
    for form in card.forms:
        where = (f"{faculties().get(form.faculty, {}).get('nazwa', 'strona uczelni')}" if form.faculty != "PRz"
                 else "strona uczelni (świadczenia)")
        shared = ", wzór ogólnouczelniany (taki sam na stronach wydziałów)" if form.shared else ""
        lines.append(f"„{form.title}” — plik {form.format.upper()}, {where}{shared}.")
    if not card.faculty:
        lines.append("Wydział osoby pytającej nie jest znany: plik jest na stronie „do pobrania” jej wydziału "
                     "(na karcie są strony wszystkich wydziałów).")
    return "\n".join(lines)


FORMS_INSTRUCTION = (
    "Podaj dokładną nazwę formularza z tego wykazu (w cudzysłowie, jak w wykazie) i napisz, że do pobrania jest na "
    "stronie wydziału (link na karcie „Formularze”); wniosek składa się w dziekanacie, chyba że przepis z listy mówi "
    "inaczej. Nie podawaj nazw innych formularzy (np. ze stron o pracy dyplomowej czy praktykach), jeśli nie dotyczą "
    "sprawy z pytania. Zasady sprawy (terminy, warunki, kto decyduje) podawaj tylko z przepisów z listy z ich numerami.")


def forms_hint(card: FormsCard) -> Hint:
    """Wskazówka „formularz”: tytuły z wykazu w `expected` — kontrola (checks.form_problems) wymaga nazwy z wykazu
    i odsyła do poprawki nazwy formularzy spoza niego."""
    data = forms_data(card)
    return Hint("formularz", data + "\n" + FORMS_INSTRUCTION, 0, basis=data,
                expected=[form.title for form in card.forms])


def missing_form(text: str, card: FormsCard) -> str | None:
    """Tytuł pierwszego formularza, którego odpowiedź nie nazywa (najważniejsze wyrazy tytułu)."""
    if not card.forms:
        return None
    title = card.forms[0].title
    words = [word for word in re.findall(r"\w{4,}", title.lower()) if word not in {"wniosek", "oświadczenie", "podanie"}]
    lowered = text.lower()
    return None if all(word[:5] in lowered for word in words[:3]) else title


# --- zagadnienia na egzamin dyplomowy -----------------------------------------------------------------------------

TOPIC_TRIGGER = re.compile(
    r"\bzagadnie\w*|\bpyta\w*\s+(?:na|do|z)\s+(?:egzamin\w*|obron\w*)|\bco\s+(?:jest|będzie|obowiązuje|trzeba\s+umieć)"
    r"\s+na\s+(?:egzamin\w*\s+(?:dyplomow|inżynier|magister|licencjac)\w*|obron\w*)|\bz\s+czego\s+(?:jest|będzie|"
    r"pytaj\w*)|\bczego\s+(?:się\s+)?uczyć\s+(?:na|do|przed)\s+(?:obron|egzamin\w*\s+(?:dyplom|inżynier|magister))"
    r"|\bzakres\w*\s+(?:egzamin\w*\s+dyplomow|obron)", re.IGNORECASE)
_DIPLOMA = re.compile(r"\bdyplomow\w*|\bobron\w*|\binżyniersk\w*|\bmagistersk\w*|\blicencjack\w*|\bweryfikac\w*",
                      re.IGNORECASE)
MAX_TOPICS = 40


def asks_topics(question: str) -> bool:
    return bool(TOPIC_TRIGGER.search(question) and _DIPLOMA.search(question))


@dataclass
class TopicsCard:
    programme: str  # nazwa kierunku
    code: str
    level: str | None
    topics: list[TopicRow] = field(default_factory=list)
    block: str | None = None
    links: dict[int, list[dict]] = field(default_factory=dict)  # indeks zagadnienia → przedmioty kierunku (trener)

    @property
    def sources(self) -> list[tuple[str, str]]:
        """(tytuł, link) źródeł: pliki i strony wydziału, moduł zagadnień KRK."""
        found: dict[str, str] = {}
        for topic in self.topics:
            found.setdefault(topic.title, topic.url or topic.page)
        return list(found.items())


def topics_card(question: str, store: Studia, found: Studies) -> TopicsCard | None:
    if not asks_topics(question) or not found.name:
        return None
    rows = programs_for(found, store) or store.find(found.name, code=found.code)
    codes = [row.code for row in rows]
    if not codes:
        return None
    level = asked_level(question) or found.level
    for code in dict.fromkeys(codes):
        topics = store.topics(code, level)
        if not topics and level:
            continue
        if topics:
            block_name = None
            if found.block:
                names = {name for row in rows if row.code == code for name in [row.blocks.get(found.block)] if name}
                block_name = next(iter(names), None)
            if block_name:
                own = [topic for topic in topics if not topic.block or _same_block(topic.block, block_name)]
                topics = own or topics
            from .tools import linked_topics

            every = store.topics(code, level)
            positions = {(topic.text, topic.block, topic.section): index for index, topic in enumerate(every)}
            found_links = linked_topics(store, code, level)
            links = {place: found_links[index] for place, topic in enumerate(topics)
                     if (index := positions.get((topic.text, topic.block, topic.section))) in found_links}
            return TopicsCard(rows[0].name, code, level, topics, block_name, links)
    return None


def _same_block(source: str, name: str) -> bool:
    words = {word[:5] for word in re.findall(r"\w{4,}", source.lower())}
    return bool(words & {word[:5] for word in re.findall(r"\w{4,}", name.lower())})


def topics_data(card: TopicsCard) -> str:
    level = f", studia {card.level}" if card.level else ""
    lines = [f"Zagadnienia na egzamin dyplomowy — {card.programme}{level} (to nie przepis z listy: nie wskazuj ich "
             "numerem przepisu; aplikacja pokaże kartę „Zagadnienia na egzamin dyplomowy” z pełną listą i źródłem). "
             f"Źródła: " + "; ".join(title for title, _ in card.sources) + f". Liczba zagadnień: {len(card.topics)}."]
    section = None
    for topic in card.topics[:MAX_TOPICS]:
        label = " — ".join(part for part in (topic.block, topic.section) if part)
        if label and label != section:
            lines.append(f"[{label}]")
            section = label
        lines.append(f"{topic.number}. {topic.text}")
    if len(card.topics) > MAX_TOPICS:
        lines.append(f"(… i {len(card.topics) - MAX_TOPICS} kolejnych na karcie)")
    return "\n".join(lines)


TOPICS_INSTRUCTION = (
    "Odpowiedz na podstawie tej listy: podaj, skąd pochodzi (strona wydziału albo KRK) i ile zagadnień obejmuje, "
    "wymień kilka przykładowych (dokładnie jak na liście) i napisz, że pełna lista jest na karcie. Nie wymyślaj "
    "zagadnień spoza listy. Zasady egzaminu dyplomowego (skład komisji, ocena) podawaj tylko z przepisów z listy.")


def topics_hint(card: TopicsCard) -> Hint:
    data = topics_data(card)
    return Hint("zagadnienia", data + "\n" + TOPICS_INSTRUCTION, 0, basis=data)
