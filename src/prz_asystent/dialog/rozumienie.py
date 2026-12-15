"""Rozumienie wiadomości (reports/plan-prawdziwe-ai.md, część 4): jedno wywołanie Bielika zwraca pełne
przeformułowanie wiadomości (`rozumiem`) i listę zadań (do trzech), każde z własnym zakresem i wzmiankami zapisanymi
tak, jak napisała je osoba. Łączenie wzmianek z magazynem, zakres i czas rozstrzyga ugruntowanie (kod), a nie model.

Polecenie systemowe jest stałe (pamięć kontekstu serwera modelu obejmie je w całości); zmienny jest tylko blok
kontekstu: konto, czego dotyczy rozmowa, ostatnia encja, pokazane listy, dwie poprzednie wymiany i wiadomość.
Błąd modelu albo przekroczenie czasu: `None` — tura kończy się pytaniem doprecyzowującym (zasada A5).
"""

from __future__ import annotations

from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, Field

from ..llm import LLMError
from .jezyk import oneline
from .state import ConversationState, Frame

DEADLINE = 6.0
MAX_TOKENS = 300
MAX_TASKS = 3
LIST_SHOWN = 15

Operacja = Literal["plan", "egzaminy", "program", "przedmiot", "kto_prowadzi", "zajecia_osoby", "konsultacje",
                   "formularz", "oplata", "kalkulator", "zagadnienia", "gdzie_temat", "specjalnosci", "przepisy"]
Akt = Literal["prosba", "powitanie", "podziekowanie", "korekta", "o_asystencie", "niejasne"]


class Zadanie(BaseModel):
    co: Operacja
    przedmiot: str | None = Field(None, description="dosłownie z wiadomości, z literówką")
    osoba: str | None = Field(None, description="nazwisko z wiadomości, np. „dr Kowalik”")
    numery: list[int] = Field(default_factory=list, description="pozycje z listy „Pokazane”")
    to_samo: bool = Field(False, description="ta sama encja co w „Ostatnio”")
    aspekt: Literal["zaliczenie", "literatura", "tresci", "wymagania", "ects"] | None = None
    temat: str | None = Field(None, description="sprawa formularza albo temat treści kształcenia")
    czyje: Literal["bez_zmian", "moje", "inna_osoba", "kierunek"] = "bez_zmian"
    kto: str | None = Field(None, description="jak osoba nazywa kogoś innego, np. „współlokator”")
    kierunek: str | None = None
    wydzial: str | None = Field(None, description="skrót albo „mój”")
    stopien: Literal["I", "II", "jednolite"] | None = None
    forma: Literal["stacjonarne", "niestacjonarne"] | None = None
    rocznik: str | None = Field(None, description="np. „2024/2025”")
    rok: int | None = Field(None, description="przesunięcie roku akademickiego: −1 w tamtym roku, −2 dwa lata temu")
    semestr: int | None = None
    semestr_zmiana: int | None = Field(None, description="+1 w kolejnym semestrze, −1 poprzedni, +2 rok wyżej")
    okres: Literal["teraz", "zimowy", "letni", "caly"] | None = None
    pytanie: str | None = Field(None, description="tylko „przepisy”: pełne pytanie zrozumiałe bez rozmowy")


class Zrozumienie(BaseModel):
    rozumiem: str = Field(description="pełne przeformułowanie z rozwiązanymi odniesieniami")
    akt: Akt
    zadania: list[Zadanie] = Field(default_factory=list, max_length=MAX_TASKS)


PROMPT = """Rozumiesz nową wiadomość w rozmowie z asystentem studentów Politechniki Rzeszowskiej i zapisujesz ją \
jako JSON. Nie odpowiadasz na pytanie.

Asystent ma w bazie: plany studiów wszystkich kierunków (przedmioty każdego semestru, godziny, ECTS, egzaminy), karty \
przedmiotów (zaliczenie, literatura, treści, prowadzący), prowadzących z konsultacjami, zagadnienia na egzamin \
dyplomowy, formularze dziekanatów i stawki opłat za powtarzanie zajęć. Osobno ma przepisy (regulaminy, zarządzenia, \
ustawę).

Operacje (pole „co”):
- plan — jakie zajęcia (przedmioty) są na semestrze, plan na semestr;
- egzaminy — z których przedmiotów semestru są egzaminy;
- program — parametry kierunku: ile semestrów, ECTS, godzin, praktyki, tytuł zawodowy, program studiów;
- przedmiot — jeden przedmiot: zaliczenie (także „egzamin czy zaliczenie”), literatura, treści, wymagania, ECTS \
i godziny (pole „aspekt”), „co z przedmiotem X”;
- kto_prowadzi — kto prowadzi, uczy albo koordynuje przedmiot (zawsze o przedmiot, nie o osobę);
- zajecia_osoby — co prowadzi osoba, czego uczy, „kto to jest dr X”;
- konsultacje — kiedy osoba ma konsultacje albo dyżur, jak się z nią skontaktować;
- formularz — wniosek, podanie, druk, wzór pisma; sprawa w polu „temat”;
- oplata — ile kosztuje powtarzanie wskazanego przedmiotu (z nazwy albo z listy); ogólne pytania o opłaty (stawki, \
czesne, legitymacja, akademik) to przepisy;
- kalkulator — co będzie, jeśli osoba nie zda przedmiotów (dług ECTS, warunek, koszt);
- zagadnienia — lista zagadnień i pytań na egzamin dyplomowy (z czego pytają na obronie); przebieg obrony, terminy \
i komisja to przepisy;
- gdzie_temat — na którym przedmiocie jest temat albo czy uczą czegoś (SAP, docker); temat w polu „temat”;
- specjalnosci — porównanie i wybór specjalności, przedmioty obieralne i wybieralne;
- przepisy — zasady, prawa i obowiązki, terminy, sesja, stypendia, urlopy (zasady, nie druk), skreślenia, rekrutacja, \
akademiki, opłaty inne niż za powtarzanie przedmiotu.

Zasady:
1. Najpierw „rozumiem”: jedno pełne zdanie z rozwiązanymi „go”, „ten”, „tam”, „w tamtym roku”. „rozumiem” może \
zawierać kontekst, ale pola zadań wypełniaj tylko z nowej wiadomości.
2. Każda prośba to osobne zadanie (najwyżej trzy), także w trybie rozkazującym („daj”, „pokaż”, „dodatkowo”, „i \
jeszcze”). Każdy przedmiot i każda osoba to osobne zadanie.
3. Wzmianki (przedmiot, osoba, kierunek, temat, kto) przepisuj dosłownie z nowej wiadomości, w tej samej odmianie \
i z literówkami. Wpisz je zawsze, gdy wiadomość coś nazywa — także przedmiot albo osobę, których nie znasz (nie \
oceniasz, czy istnieją). Nie poprawiaj ich i nie wpisuj nazw z kontekstu.
4. Zakres (czyje, kto, kierunek, wydzial, stopien, forma, rocznik, semestr) wypełniaj tylko tym, co mówi nowa \
wiadomość; nie przepisuj konta ani rozmowy (puste pole = bez zmian). Kierunek nazwany w wiadomości wpisz zawsze. \
„Na moim wydziale” to wydzial „mój”; „u mnie”, „na moim kierunku”, „moje studia” to czyje „moje”; współlokator, \
koleżanka, brat to czyje „inna_osoba” i kto. Inżynierskie i licencjat to stopien „I”, magisterskie — „II”; zaoczne \
to forma „niestacjonarne”.
5. Pozycja z listy „Pokazane” („ten pierwszy”, „drugi”, „pierwszy z nich”, „te dwa”, „ostatni” — −1, „przedostatni” \
— −2) to zawsze „numery”, nigdy „to_samo”. Odwołanie bez pozycji do encji z „Ostatnio” („go”, „ten przedmiot”, „ta \
osoba”, „a kto to prowadzi?”, „a w tamtym roku”) to „to_samo”: true. Wiadomość bez nowej prośby („a na 3?”, „a u \
mnie?”, „a egzaminy?”, „a w zimowym?”) powtarza operację z „Poprzednio” z nowym zakresem.
6. Czas względny zapisuj liczbami: „rok” (−1 „w tamtym roku”, „rok temu”, „w zeszłym roku”; −2 „dwa lata temu”; \
+1 „w przyszłym roku”, „za rok”), „semestr_zmiana” (+1 „w kolejnym semestrze”, −1 „poprzedni”, „w poprzednim \
semestrze”, +2 „rok wyżej”). Zajęcia osoby w czasie to „okres”: „w tym semestrze” — teraz, „w zimowym” — zimowy, \
„w letnim” — letni, „we wszystkich semestrach” — caly.
7. Przepisy: pole „pytanie” — pełne pytanie zrozumiałe bez rozmowy. Pytanie o zasady razem z drukiem („jak dostać IOS \
i jaki wniosek złożyć?”) to dwa zadania: przepisy i formularz.
8. Powitanie, podziękowanie (także „ok”, „super”), „nie o to mi chodziło”, pytanie o asystenta („kim jesteś”, „co \
potrafisz”, „w czym możesz pomóc”) i wiadomość bez sensu: tylko „akt”, bez zadań.

Przykłady (kontekst skrócony):

Konto: Inżynieria i analiza danych, II st., WMiFS, 2. semestr. Wiadomość: cześć
{"rozumiem": "Osoba się wita.", "akt": "powitanie", "zadania": []}

Konto: Inżynieria i analiza danych, II st., WMiFS. Wiadomość: potrzebuje wniosku o IOS
{"rozumiem": "Potrzebuję wniosku o indywidualną organizację studiów.", "akt": "prosba", "zadania": [{"co": \
"formularz", "temat": "IOS"}]}

Poprzednio: U: potrzebuje wniosku o IOS → formularz. Wiadomość: a kto prowadzi pracownię problemową 2?
{"rozumiem": "Kto prowadzi przedmiot Pracownia problemowa 2?", "akt": "prosba", "zadania": [{"co": "kto_prowadzi", \
"przedmiot": "pracownię problemową 2"}]}

Ostatnio: przedmiot „Pracownia problemowa II”. Wiadomość: a w tamtym roku
{"rozumiem": "Kto prowadził Pracownię problemową II rok wcześniej?", "akt": "prosba", "zadania": [{"co": \
"kto_prowadzi", "to_samo": true, "rok": -1}]}

Konto: WMiFS, II st. Wiadomość: a kto prowadzi sztuczną inteligęcję na moim wydziale ale na studiach inżynierskich, \
dodatkowo daj mi wniosek o IOS
{"rozumiem": "Kto prowadzi sztuczną inteligencję na studiach inżynierskich mojego wydziału? Daj mi też wniosek o IOS.", \
"akt": "prosba", "zadania": [{"co": "kto_prowadzi", "przedmiot": "sztuczną inteligęcję", "wydzial": "mój", \
"stopien": "I"}, {"co": "formularz", "temat": "IOS"}]}

Konto: Inżynieria i analiza danych, II st. Wiadomość: jakie zajęcia ma mój współlokator z mechaniki i budowy maszyn
{"rozumiem": "Jakie zajęcia ma współlokator na kierunku Mechanika i budowa maszyn?", "akt": "prosba", "zadania": \
[{"co": "plan", "czyje": "inna_osoba", "kto": "współlokator", "kierunek": "mechaniki i budowy maszyn"}]}

Poprzednio: U: co mam w tym semestrze → plan (2. semestr). Wiadomość: a na 3?
{"rozumiem": "Jakie zajęcia są na 3. semestrze?", "akt": "prosba", "zadania": [{"co": "plan", "semestr": 3}]}

Rozmowa dotyczy: kierunku Informatyka, I st., stacjonarne, 3. semestr. Poprzednio: … → plan. Wiadomość: nie, jednak \
zaoczne
{"rozumiem": "Jakie zajęcia są na 3. semestrze Informatyki na studiach niestacjonarnych?", "akt": "prosba", \
"zadania": [{"co": "plan", "forma": "niestacjonarne"}]}

Pokazane: przedmioty: 1) Analiza danych przemysłowych; 2) Analizy statystyczne; … Wiadomość: te dwa pierwsze — jak je \
zaliczyć?
{"rozumiem": "Jak zaliczyć Analizę danych przemysłowych i Analizy statystyczne?", "akt": "prosba", "zadania": \
[{"co": "przedmiot", "numery": [1, 2], "aspekt": "zaliczenie"}]}

Konto: Inżynieria i analiza danych, II st. Wiadomość: jakie mam zajęcia w tym semestrze i czy mogę z nich wziąć IOS?
{"rozumiem": "Jakie mam zajęcia w tym semestrze i czy mogę dostać indywidualną organizację studiów?", "akt": \
"prosba", "zadania": [{"co": "plan", "okres": "teraz"}, {"co": "przepisy", "pytanie": "Czy mogę dostać indywidualną \
organizację studiów?"}]}

Wiadomość: pokaż mój plan, daj wniosek o urlop i powiedz kto prowadzi drzewa decyzyjne
{"rozumiem": "Pokaż mój plan, daj wniosek o urlop i powiedz, kto prowadzi Drzewa decyzyjne.", "akt": "prosba", \
"zadania": [{"co": "plan"}, {"co": "formularz", "temat": "urlop"}, {"co": "kto_prowadzi", "przedmiot": "drzewa \
decyzyjne"}]}

Ostatnio: przedmiot „Statystyka wielowymiarowa”. Wiadomość: a dwa lata temu kto go prowadził?
{"rozumiem": "Kto prowadził Statystykę wielowymiarową dwa lata wcześniej?", "akt": "prosba", "zadania": [{"co": \
"kto_prowadzi", "to_samo": true, "rok": -2}]}

Wiadomość: Jakie były opłaty za studia niestacjonarne dla rocznika 2023/2024?
{"rozumiem": "Jakie były opłaty za studia niestacjonarne dla rocznika 2023/2024?", "akt": "prosba", "zadania": \
[{"co": "przepisy", "pytanie": "Jakie były opłaty za studia niestacjonarne dla rocznika 2023/2024?"}]}

Wiadomość: kim jesteś?
{"rozumiem": "Osoba pyta, kim jest asystent.", "akt": "o_asystencie", "zadania": []}

Wiadomość: hmm
{"rozumiem": "Nie wiadomo, o co chodzi.", "akt": "niejasne", "zadania": []}

Konto: Inżynieria i analiza danych, II st. Wiadomość: coś o SAP?
{"rozumiem": "Czy na moim kierunku jest coś o SAP?", "akt": "prosba", "zadania": [{"co": "gdzie_temat", "temat": \
"SAP"}]}

Rozmowa dotyczy: studiów innej osoby (współlokator): Mechanika i budowa maszyn. Poprzednio: … → plan. Wiadomość: \
a u mnie?
{"rozumiem": "Jakie zajęcia są w tym semestrze na moich studiach?", "akt": "prosba", "zadania": [{"co": "plan", \
"czyje": "moje"}]}

Ostatnio: osoba dr inż. Andrzej Paszkiewicz. Poprzednio: … → zajecia_osoby. Wiadomość: a w tym semestrze?
{"rozumiem": "Jakie przedmioty prowadzi dr inż. Andrzej Paszkiewicz w tym semestrze?", "akt": "prosba", "zadania": \
[{"co": "zajecia_osoby", "to_samo": true, "okres": "teraz"}]}

Pokazane: przedmioty: 1) Analiza danych przemysłowych; 2) Analizy statystyczne; 3) Drzewa decyzyjne. Wiadomość: kto \
prowadzi przedostatni?
{"rozumiem": "Kto prowadzi Analizy statystyczne?", "akt": "prosba", "zadania": [{"co": "kto_prowadzi", "numery": \
[-2]}]}

Poprzednio: U: z czego mam egzaminy → egzaminy (2. semestr). Wiadomość: a w poprzednim?
{"rozumiem": "Z których przedmiotów były egzaminy w poprzednim semestrze?", "akt": "prosba", "zadania": [{"co": \
"egzaminy", "semestr_zmiana": -1}]}

Ostatnio: przedmiot „Statystyka wielowymiarowa”. Wiadomość: czego uczy dr Nowak?
{"rozumiem": "Jakie przedmioty prowadzi dr Nowak?", "akt": "prosba", "zadania": [{"co": "zajecia_osoby", "osoba": \
"dr Nowak"}]}

Konto: brak profilu studiów. Wiadomość: jakie zajęcia są na 2 semestrze budownictwa
{"rozumiem": "Jakie zajęcia są na 2. semestrze kierunku Budownictwo?", "akt": "prosba", "zadania": [{"co": "plan", \
"kierunek": "budownictwa", "semestr": 2}]}

Wiadomość: ile kosztuje powtarzanie zajęć i ile zapłacę za powtórkę fizyki?
{"rozumiem": "Ile wynoszą opłaty za powtarzanie zajęć i ile zapłacę za powtarzanie Fizyki?", "akt": "prosba", \
"zadania": [{"co": "przepisy", "pytanie": "Ile wynoszą opłaty za powtarzanie zajęć?"}, {"co": "oplata", "przedmiot": \
"fizyki"}]}

Pokazane: przedmioty: 1) Statystyka wielowymiarowa; 2) Analizy statystyczne | osoby: 1) dr hab. Leszek Olszowy; \
2) dr Mirosław Liana. Wiadomość: kiedy ten pierwszy ma konsultacje?
{"rozumiem": "Kiedy konsultacje ma dr hab. Leszek Olszowy?", "akt": "prosba", "zadania": [{"co": "konsultacje", \
"numery": [1]}]}

Pokazane: przedmioty: 1) Analiza danych przemysłowych; … (razem 11). Wiadomość: a ten dwudziesty?
{"rozumiem": "Co z dwudziestym przedmiotem z listy?", "akt": "prosba", "zadania": [{"co": "przedmiot", "numery": \
[20]}]}

Pokazane: przedmioty: 1) Analiza danych przemysłowych; 2) Analizy statystyczne; … Wiadomość: ile zapłacę jak nie \
zdam tych dwóch pierwszych?
{"rozumiem": "Co będzie i ile zapłacę, jeśli nie zdam Analizy danych przemysłowych i Analiz statystycznych?", \
"akt": "prosba", "zadania": [{"co": "kalkulator", "numery": [1, 2]}]}

Wiadomość: jakie przedmioty miałem na drugim roku w semestrze letnim
{"rozumiem": "Jakie przedmioty były na 4. semestrze?", "akt": "prosba", "zadania": [{"co": "plan", "semestr": 4}]}

Wiadomość: jak zaliczyć mechanikę kwantową dla elfów
{"rozumiem": "Jak zaliczyć przedmiot Mechanika kwantowa dla elfów?", "akt": "prosba", "zadania": [{"co": \
"przedmiot", "przedmiot": "mechanikę kwantową dla elfów", "aspekt": "zaliczenie"}]}"""

LEVELS = {"pierwszego stopnia": "I st.", "drugiego stopnia": "II st.", "jednolite magisterskie": "jednolite"}
LABELS = {"plan": "plan", "plan_semestru": "plan", "egzaminy": "egzaminy", "program": "program",
          "przedmiot": "przedmiot", "kto_prowadzi": "kto_prowadzi", "prowadzacy": "kto_prowadzi",
          "zajecia_osoby": "zajecia_osoby", "przedmioty_osoby": "zajecia_osoby", "konsultacje": "konsultacje",
          "formularz": "formularz", "oplata": "oplata", "oplata_powtarzanie": "oplata", "kalkulator": "kalkulator",
          "kalkulator_niezdania": "kalkulator", "zagadnienia": "zagadnienia", "zagadnienia_dyplomowe": "zagadnienia",
          "gdzie_temat": "gdzie_temat", "tresci": "gdzie_temat", "specjalnosci": "specjalnosci",
          "przepisy": "przepisy"}


def polish_day(day: date) -> str:
    return f"{day.day:02d}.{day.month:02d}.{day.year}"


def _term(day: date) -> str:
    start = day.year if day.month >= 10 else day.year - 1
    kind = "zimowy" if day.month >= 10 or day.month <= 2 else "letni"
    return f"semestr {kind} {start}/{start + 1}"


def faculty_short(name: str | None) -> str | None:
    """Skrót wydziału („Wydział Matematyki i Fizyki Stosowanej” → „WMiFS”), jak na stronach wydziałów."""
    if not name or " " not in name:
        return name
    from ..answering.faculty import faculties
    from ..studia.store import key

    return next((short for short, item in faculties().items() if key(item.get("nazwa", "")) == key(name)
                 or key(name).startswith(key(item.get("nazwa", "")) or "\0")), name)


def frame_text(frame: Frame, semester: bool = True) -> str:
    """„Inżynieria i analiza danych, II st., stacjonarne, WMiFS, rocznik 2025/2026, 2. semestr”."""
    if frame.empty:
        return ""
    parts = [frame.programme]
    parts += [part for part in (LEVELS.get(frame.level or "", frame.level), frame.form, faculty_short(frame.faculty))
              if part]
    if frame.cycle:
        parts.append(f"rocznik {frame.cycle}")
    if semester and frame.semester:
        parts.append(f"{frame.semester}. semestr")
    return ", ".join(parts)


def _subject_line(state: ConversationState, profile_frame: Frame | None) -> str:
    frame, subject = state.frame, state.subject
    if frame.empty:
        return "(nic jeszcze nie ustalono)"
    if subject.mode == "other_person":
        return f"studiów innej osoby ({subject.label or 'ta osoba'}): {frame_text(frame)}"
    if subject.mode == "programme" or profile_frame is None or profile_frame.programme != frame.programme \
            or profile_frame.level != frame.level:
        return f"kierunku {frame_text(frame)}"
    changes = [f"{frame.semester}. semestr" if frame.semester != profile_frame.semester and frame.semester else "",
               f"rocznik {frame.cycle}" if frame.cycle != profile_frame.cycle and frame.cycle else "",
               frame.form if frame.form != profile_frame.form and frame.form else ""]
    changed = ", ".join(part for part in changes if part)
    return "własnych studiów" + (f" ({changed})" if changed else "")


def _last_line(state: ConversationState) -> str | None:
    act = state.last_act
    course = state.focus.get("przedmiot")
    person = state.focus.get("osoba")
    parts = []
    if course is not None:
        coordinator = f" (koordynator {person.label or person.key})" if person is not None else ""
        parts.append(f"przedmiot „{course.label or course.key}”{coordinator}")
    elif person is not None:
        parts.append(f"osoba {person.label or person.key}")
    if not parts and act is not None:
        label = LABELS.get(act.intent, act.intent)
        if label == "przepisy" and act.topic:
            parts.append(f"pytanie o przepisy („{act.topic[:160]}”)")
        elif label == "formularz" and act.topic:
            from .pamiec_rozmowy import matter_name

            parts.append(f"formularz ({matter_name(act.topic)[:80]})")
        elif label in ("plan", "egzaminy") and state.frame.semester:
            parts.append(f"{label} {state.frame.semester}. semestru")
        else:
            parts.append(label)
    return "; ".join(parts) or None


def _shown_line(state: ConversationState) -> str:
    parts = []
    for kind, title in (("przedmiot", "przedmioty"), ("osoba", "osoby")):
        items = state.lists.get(kind, ())[:LIST_SHOWN]
        if items:
            more = len(state.lists.get(kind, ())) - len(items)
            parts.append(f"{title}: " + "; ".join(f"{entity.position}) {entity.label or entity.key}" for entity in items)
                         + (f"; … (razem {len(items) + more})" if more > 0 else ""))
    return " | ".join(parts) or "(brak listy)"


def context_block(state: ConversationState, profile_frame: Frame | None, day: date,
                  history: list[tuple[str, str]], utterance: str) -> str:
    """Wiadomość użytkownika do modelu: zwięzły opis stanu z danych (nie z tekstu odpowiedzi) i nowa wiadomość."""
    lines = [f"Dziś: {polish_day(day)}, {_term(day)}."]
    if profile_frame is not None and not profile_frame.empty:
        lines.append(f"Konto: {frame_text(profile_frame)}.")
    else:
        lines.append("Konto: brak profilu studiów.")
    lines.append(f"Rozmowa dotyczy: {_subject_line(state, profile_frame)}.")
    if (last := _last_line(state)) is not None:
        lines.append(f"Ostatnio: {last}.")
    lines.append(f"Pokazane: {_shown_line(state)}")
    if state.pending is not None:
        what = ", ".join(state.pending.missing) or "szczegóły"
        lines.append(f"Trwa dopytanie: o {what} ({LABELS.get(state.pending.act.intent, state.pending.act.intent)}).")
    if history:
        entries = [f"U: {oneline(question)[:160]} → {summary}" for question, summary in history[-2:]]
        lines.append("Poprzednio: " + "\n            ".join(entries))
    lines.append(f"Wiadomość: {oneline(utterance)[:600]}")
    return "\n".join(lines)


def messages(block: str, examples: str = "") -> list[dict[str, str]]:
    """Polecenie stałe; przykłady z banku (dobrane do wiadomości) przed blokiem kontekstu w wiadomości użytkownika."""
    return [{"role": "system", "content": PROMPT}, {"role": "user", "content": examples + block}]


def clean(found: Zrozumienie) -> Zrozumienie:
    """Zadania tylko przy prośbie, najwyżej trzy; puste napisy jako brak wartości."""
    tasks = []
    for task in found.zadania[:MAX_TASKS] if found.akt == "prosba" else []:
        update: dict[str, Any] = {}
        for name in ("przedmiot", "osoba", "temat", "kto", "kierunek", "wydzial", "rocznik", "pytanie"):
            value = getattr(task, name)
            if isinstance(value, str):
                value = value.strip()[:300] or None
                update[name] = value
        update["numery"] = [number for number in task.numery if -20 <= number <= 60 and number != 0][:8]
        for name, low, high in (("rok", -6, 6), ("semestr", 1, 12), ("semestr_zmiana", -12, 12)):
            value = getattr(task, name)
            if value is None or not low <= value <= high or value == 0:
                value = None
            update[name] = value
        tasks.append(task.model_copy(update=update))
    if found.akt == "prosba" and not tasks:
        return found.model_copy(update={"akt": "niejasne", "zadania": []})
    return found.model_copy(update={"zadania": tasks, "rozumiem": found.rozumiem.strip()[:400]})


def zrozum(llm: Any, block: str, examples: str = "") -> Zrozumienie | None:
    """Jedno wywołanie modelu (temperatura 0, do MAX_TOKENS tokenów, DEADLINE s); błąd albo przekroczenie czasu —
    None (zasada A5: pytanie doprecyzowujące zamiast zgadywania)."""
    try:
        found = llm.structured(messages(block, examples), Zrozumienie, max_tokens=MAX_TOKENS, deadline=DEADLINE)
    except LLMError:
        return None
    return clean(found) if isinstance(found, Zrozumienie) else None
