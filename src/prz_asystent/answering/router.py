"""Rozumienie pytania o dane studiów przez model: pytanie w dowolnym brzmieniu → postać kanoniczna.

Wzorce w kodzie rozpoznają pytania o dane (plan semestru, prowadzący, formularze, opłaty…) po sformułowaniach, więc
zawodzą na parafrazach („jakie miałem zajęcia”, „potrzebuję wniosek o podanie na IOS”). Gdy wzorce nie znajdą danych,
model przepisuje pytanie na jedną z postaci kanonicznych — tych, które kod obsługuje pewnie (pokryte scenariuszami
audytu) — zachowując kierunek, stopień, formę, rocznik, semestr, przedmiot, osobę i to, czyje to studia. Kod sprawdza
potem, czy postać kanoniczna daje kartę danych; jeśli nie, pytanie idzie zwykłą drogą (przepisy).

Model tylko rozumie język; dane i liczby zawsze pochodzą z magazynu studiów i przepisów.
"""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, Field

from ..llm import LLMClient, LLMError

ROUTER_DEADLINE = 8.0  # sekundy; po czasie pytanie idzie zwykłą drogą

Kind = Literal["program", "plan_semestru", "egzaminy", "przedmiot", "prowadzacy", "konsultacje", "formularz", "oplata_powtarzanie",
               "kalkulator_niezdania", "zagadnienia_dyplomowe", "tresci", "specjalnosci", "przepisy"]

PROMPT = """Rozpoznajesz, czego dotyczy pytanie zadane asystentowi Politechniki Rzeszowskiej, i przepisujesz je na \
wzór. Nie odpowiadasz na pytanie.

System ma w bazie: plany studiów (przedmioty każdego semestru, godziny, ECTS, egzaminy), karty przedmiotów (zaliczenie, \
literatura, treści, prowadzący), prowadzących z konsultacjami, zagadnienia na egzamin dyplomowy, formularze dziekanatu \
(wnioski, podania, druki) i stawki opłat za powtarzanie zajęć. Osobno ma przepisy (regulaminy, zarządzenia, ustawę).

Wybierz rodzaj i przepisz pytanie DOKŁADNIE według wzoru tego rodzaju. Zachowaj z pytania: kierunek, stopień \
(inżynierskie/licencjackie = I stopnia, magisterskie = II stopnia), formę, rocznik, numer semestru, nazwę przedmiotu, \
nazwisko z tytułem oraz to, czyje to studia („mój współlokator z …”, „koleżanka na …” — zostaw te słowa). Czas przeszły \
i przyszły („miałem”, „będę miał”) zamień na teraźniejszy. Niczego nie dodawaj od siebie: numer semestru wpisz tylko wtedy, gdy podaje go pytanie, a litery ze wzorów (N, X) \
zawsze zastąp słowami z pytania.

Rodzaje i wzory:
- program — parametry kierunku z programu studiów: ile trwa, ile semestrów, ECTS, godzin, praktyki, tytuł zawodowy: „Ile semestrów trwa [kierunek] [stopień]?”, „Ile godzin praktyki zawodowej jest na [kierunek]?”
- plan_semestru — jakie zajęcia/przedmioty są (były, będą) na semestrze, także razem z pytaniem o egzaminy: \
„Jakie zajęcia są na N semestrze [kierunek, stopień…]?”; bez numeru semestru: „Jakie mam zajęcia w tym semestrze?”; \
o inną osobę: „Jakie zajęcia ma na N semestrze mój współlokator z [kierunek] [stopień]?”
- egzaminy — tylko z czego są egzaminy w całym semestrze (pytanie NIE wymienia przedmiotu): „Jakie mam zajęcia w tym \
semestrze — z których przedmiotów jest egzamin?” albo z numerem semestru z pytania: „Jakie zajęcia są na 3 semestrze — \
z których przedmiotów jest egzamin?”
- przedmiot — pytanie wymienia przedmiot z nazwy: zaliczenie, egzamin czy zaliczenie, literatura, treści, ECTS, \
godziny, semestr albo prowadzący tego przedmiotu: „Jak zaliczyć przedmiot „X”?”, „Czy z przedmiotu „X” jest egzamin?”, \
„Jaka jest literatura do przedmiotu „X”?”, „Kto prowadzi przedmiot „X”?”, „Ile ECTS ma przedmiot „X”?”, „Ile godzin ma \
przedmiot „X” i w którym jest semestrze?”
- prowadzacy — jakie przedmioty prowadzi osoba: „Jakie przedmioty prowadzi [tytuł nazwisko] [w tym semestrze]?”
- konsultacje — kiedy osoba ma konsultacje, jak się z nią skontaktować: „Kiedy ma konsultacje [tytuł nazwisko]?”
- formularz — potrzebny wniosek, podanie, druk, wzór pisma: „Skąd pobrać wniosek o [sprawa]?” (sprawa np.: urlop \
dziekański, indywidualną organizację studiów (IOS), wpis warunkowy, powtarzanie zajęć, wznowienie studiów, zmianę \
tematu pracy dyplomowej, rezygnację ze studiów, rozłożenie opłaty na raty); wszystkie: „Skąd pobrać wnioski do \
dziekanatu mojego wydziału?”
- oplata_powtarzanie — ile kosztuje powtarzanie przedmiotu: „Ile zapłacę za powtarzanie przedmiotu „X”?”
- kalkulator_niezdania — co będzie, jeśli nie zda przedmiotów, warunek, dług ECTS: „Co jeśli nie zdam przedmiotu \
„X”?” (tylko przedmioty wymienione w pytaniu; bez nazw przedmiotów: „Kalkulator: co jeśli nie zdam przedmiotu?”)
- zagadnienia_dyplomowe — pytania/zagadnienia na obronę, egzamin dyplomowy: „Jakie są zagadnienia na egzamin \
dyplomowy [kierunek, stopień]?”
- tresci — gdzie/na jakim przedmiocie uczy się tematu albo technologii: „Gdzie na moim kierunku jest [temat]?”; \
o całą uczelnię: „Na jakim kierunku na PRz jest [temat]?”
- specjalnosci — porównanie albo wybór specjalności, przedmioty do wyboru: „Porównaj specjalności na moim kierunku”, \
„Jakie mam przedmioty do wyboru i czym się różnią?”
- przepisy — wszystko inne: zasady, prawa i obowiązki, terminy, stypendia, urlopy (zasady, nie druk), skreślenia, \
rekrutacja, akademiki, praca na uczelni, ogólne informacje. Wtedy pytanie = null.

Kwoty stypendiów, czesne, terminy sesji i wszystko „w tym semestrze”, co nie jest listą zajęć ani przedmiotami \
prowadzącego, to „przepisy”. Gdy pytanie łączy zasady z drukiem („jak dostać IOS i jaki wniosek złożyć?”), wybierz „przepisy”."""


class Canon(BaseModel):
    rodzaj: Kind = Field(description="rodzaj pytania")
    pytanie: str | None = Field(None, description="pytanie przepisane według wzoru rodzaju; null dla rodzaju „przepisy”")


LEGAL = "przepisy"
_TEMPLATE = re.compile(r"\bN\s+semestr|„[XY]”|\"[XY]\"|\[[^\]]*\]")


_FIELD = re.compile(r"^(?:temat|sprawa|kierunek\b.*|stopień|tytuł nazwisko|w tym semestrze)$", re.IGNORECASE)


def faithful(question: str, canon: str) -> bool:
    """Postać kanoniczna nie dodaje numeru semestru, którego pytanie nie podaje, i nie zawiera resztek wzoru („N
    semestrze”, „X”, nawiasy kwadratowe)."""
    from .studies import asked_semester

    if _TEMPLATE.search(canon):
        return False
    number = asked_semester(canon)
    return number is None or number == asked_semester(question) or bool(_YEAR_WORDS.search(question))


# „Na pierwszym roku”, „w semestrze zimowym”, „na 3 semie” — numer semestru wynika z pytania, choć nie pada wprost.
_YEAR_WORDS = re.compile(r"\brok\w*|\bzimow\w*|\bletni\w*|\bsem(?:ie|a|u)?\b|\d", re.IGNORECASE)


def canonical(llm: LLMClient, question: str, profile: str | None = None) -> tuple[str, str | None] | None:
    """(rodzaj, pytanie kanoniczne) dla pytania o dane; („przepisy”, None) — pytanie o przepisy; None — błąd modelu
    albo przekroczony czas (wtedy decydują wzorce w kodzie)."""
    note = f"\nOsoba pytająca (profil): {profile}." if profile else ""
    try:
        found = llm.structured([{"role": "system", "content": PROMPT},
                                {"role": "user", "content": f"Pytanie: {question}{note}"}],
                               Canon, max_tokens=200, deadline=ROUTER_DEADLINE)
    except (LLMError, Exception):  # noqa: BLE001 — rozumienie pytania jest dodatkiem: błąd to zwykła droga odpowiedzi
        return None
    if not isinstance(found, Canon):
        return None
    if found.rodzaj == LEGAL or not (found.pytanie or "").strip():
        return LEGAL, None
    # Model zostawia czasem nawiasy ze wzoru wokół treści („jest [SAP]?”): nawiasy zdejmujemy, a nawias z samą nazwą
    # pola wzoru („[temat]”, „[kierunek]”) zostaje i odrzuca postać kanoniczną niżej.
    found.pytanie = re.sub(r"\[([^\]]+)\]", lambda match: match.group(0) if _FIELD.search(match.group(1))
                           else match.group(1), found.pytanie)
    if not faithful(question, found.pytanie):
        return None  # postać kanoniczna z dopisanym semestrem albo resztką wzoru — decydują wzorce w kodzie
    return found.rodzaj, found.pytanie.strip().replace('"', "„", 1).replace('"', "”", 1)


def preserve(question: str, canon: str, programs: object) -> str | None:
    """Postać kanoniczna z kompletem parametrów pytania: kierunek, stopień, forma, rocznik i skrót wydziału z pytania,
    których model nie przeniósł, dopisuje kod (w nawiasie, jak przy wyborze przyciskiem). None — model zmienił sens:
    dodał kierunek, którego pytanie nie wymienia, albo zgubił (dodał) to, że chodzi o inną osobę."""
    from ..programs.match import _FACULTY_SHORT, asked_form, asked_level, mentioned_programs, other_person
    from .instant import cycle_in

    asked, kept = mentioned_programs(question, programs), mentioned_programs(canon, programs)
    if any(name not in asked for name in kept) or other_person(question) != other_person(canon):
        return None
    missing = [f"kierunek {name}" for name in asked[:1] if name not in kept]
    faculty = _FACULTY_SHORT.search(question)
    if faculty and faculty.group(0) not in canon:
        missing.append(faculty.group(0))
    level, form, cycle = asked_level(question), asked_form(question), cycle_in(question)
    # Stopień, forma albo rocznik dopisane przez model („…z inżynierii materiałowej I stopnia”) zmieniają pytanie:
    # o brakujący parametr asystent ma dopytać, a nie przyjąć go po cichu.
    if (not level and asked_level(canon)) or (not form and asked_form(canon)) or (not cycle and cycle_in(canon)):
        return None
    if level and asked_level(canon) != level:
        missing.append(f"studia {level}")
    if form and asked_form(canon) != form:
        missing.append(form)
    if cycle and cycle_in(canon) != cycle:
        missing.append(f"rocznik {cycle}")
    if not missing:
        return canon
    return f"{canon.rstrip(' ?.!')} ({', '.join(missing)})?"
