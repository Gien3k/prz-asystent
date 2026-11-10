# Plan naprawy konwersacji: stan rozmowy zamiast przepisywania tekstu

Data: 10.11.2026. Stan kodu: commit `55881c3`. Dokument jest specyfikacją do wdrożenia przez model wykonawczy.
Diagnoza powstała bez zmian w kodzie i bez wywołań Bielika; do KRK poszło jedno zapytanie (karta `mk=14796`, `C=2025`).

## 0. Najkrótsze streszczenie

Asystent nie ma stanu rozmowy. Kontekst istnieje tylko jako tekst pytania, który kolejne reguły doklejają
i rozbierają wyrażeniami regularnymi („stan zapisany w zdaniu”), albo jako parafraza pisana przez model. Gdy żadna
reguła nie pasuje, a model nie przepisze pytania, kod po cichu wraca do profilu USOS. Stąd plan Inżynierii
i analizy danych w odpowiedzi na pytanie o współlokatora.

Naprawa ma pięć części:

1. `ConversationState`: podmiot rozmowy, rama studiów (sloty z pochodzeniem), pamięć pokazanych encji, ostatnia intencja.
2. Jeden resolver przed wyborem drogi. Odpowiada bez modelu tylko wtedy, gdy rozumie całą wiadomość; w pozostałych
   przypadkach jedno wywołanie Bielika zwraca tę samą strukturę (deltę slotów), a nie przepisane zdanie.
3. Przyciski niosą akcje na stanie, a nie tekst do ponownego parsowania. Tekst odpowiedzi nawiązuje do tego, co się
   zmieniło od poprzedniej tury.
4. Karty przedmiotów rozdzielone po `(mk, cykl)`: odnośnik zawsze z `C=` rocznika pytania, dane osób tylko z karty
   tego rocznika albo z wyraźnym zastrzeżeniem.
5. Testy rozmów wieloturowych i strażnik, który nie pozwala dopisywać decyzji opartych na surowym tekście.

## 1. Diagnoza

### 1.1. Odtworzenie zgłoszonej rozmowy

Rozmowa odtworzona lokalnie z atrapą modelu (profil: Inżynieria i analiza danych, II st., 2025/2026, semestr 2)
i porównana z dziennikiem `data/logs/zapytania-2026-11.jsonl` z 10.11, 08:20–08:21.

| Tura | Wiadomość | Co się stało | Przyczyna w kodzie |
|---|---|---|---|
| 1 | „jakie zajęcia ma mój współlokator z mechaniki i budowy maszyn” | Dopytanie o wariant | Poprawnie |
| 2 | klik „WBMiL (Rzeszów), II stopień, stacjonarne” | 11,3 s (analiza 2,4 + wyszukiwanie 0,5 + weryfikacja 3,1 + odpowiedź 5,3); ogólnik o programie | Przycisk wysyła pytanie z dopiskiem w nawiasie. Bez numeru semestru `semester_request` nie widzi listy semestru, więc karta jest metryczką programu, a tekst pisze model |
| 3 | „a jakie zajęcia ma w 2 semestrze?” | Plan Inżynierii i analizy danych; 3,2 s czekania na model, pole „rozumiane” puste | Żadna z 7 reguł kontynuacji nie pasuje. `standalone` nie zmienił pytania. `quick.candidate` widzi wzorzec „zajęcia … semestrze”, `other_person(asked)` jest fałszem, więc wchodzi profil |
| 4 | „a kto prowadzi ten pierwszy?” | Odmowa | `ordinal_reference` wymaga słowa „przedmiot” albo „z nich”; `_picked_course` szuka pozycji po nazwach w tekście odpowiedzi |
| 5 | „a u mnie?” | Pytanie „rozumiane jako: Jakie przedmioty prowadzi Mechanika Mi…” | `follow_up_teacher` wziął nazwę kierunku za nazwisko |

Wniosek: w turze 3 dwa wywołania modelu (`standalone` i `canonical`) kosztowały 3,2 s i niczego nie wniosły.
Kontekst zginął, bo jedynym jego nośnikiem był tekst.

Uwaga poboczna do sprawdzenia przy wdrożeniu: ogólnik z tury 2 mówił o 4 semestrach i 90 ECTS. W magazynie program
WBMiL, II st., stacjonarne ma `semestry = 4` (najwyższy numer semestru we wszystkich blokach), a `plan_semesters`
(plan wspólny i specjalności) daje 3, co zgadza się z 90 ECTS. Metryczka powinna podawać liczbę z `plan_semesters`.

### 1.2. Jak dziś działa „pamięć”

- **Brak obiektu stanu.** `Assistant.ask` dostaje `history: list[Turn]`, gdzie `Turn` to pytanie, rodzaj, tekst
  odpowiedzi i dzień. Aplikacja wysyła 4 ostatnie tury (`state.turns.slice(-4)`), a `standalone` czyta 2 ostatnie,
  z odpowiedzią uciętą do 500 znaków.
- **Stan zapisany w zdaniu.** Wybory z przycisków są doklejane do pytania: `with_choice(asked, "kierunek …, WBMiL,
  studia …")`, `with_semester(question, n)`. Dwanaście miejsc w kodzie tak robi. Każda tura rozbiera ten tekst od
  nowa. Przykłady z diagnozy: `with_semester("a na drugim?", 3)` daje „a na drugim na 3. semestrze?”, a
  `with_semester("… w sem 2", 3)` daje „… w sem 2 na 3. semestrze?”. Tak powstają zepsute przyciski i sugestie.
- **Łańcuch reguł kontynuacji** w `assistant.py`, wiersze 185–234: `intent_clarification`, `follow_up_semester`,
  `follow_up_exams`, `follow_up_teacher`, `ordinal_reference` z `_picked_course`, `follow_up_pronoun_course`,
  `self_contained`, potem `standalone` i trzy bezpieczniki (`borrowed_person`, okresy, `adds_topic`). Każda reguła
  patrzy na tekst bieżącej wiadomości i teksty wcześniejszych pytań.
- **Szybka ścieżka strzela po częściowym dopasowaniu.** `quick.candidate(asked)` jest prawdą, gdy pasuje
  którykolwiek wzorzec. Nie sprawdza, czy reszta zdania została zrozumiana ani o kim jest rozmowa.
- **Wszystkie karty przyjmują tekst.** `studies(asked, …)`, `program_card(question, …)`, `teachers_card(question, …)`,
  `subject_cards(question, …)` wyciągają parametry z pytania. Dlatego jedynym sposobem przekazania kontekstu jest
  przepisanie zdania.
- **Skala.** W 12 modułach warstwy rozumienia jest 200 wywołań `re.*` i 25 funkcji `asks_*`, `follow_up_*`,
  `asked_*`.
- **Czas.** Sama odpowiedź z danych trwa 7–232 ms (pomiar bez modelu). W produkcji szybka ścieżka i tak czeka
  1,7–3,3 s na router.

### 1.3. Karty przedmiotów między rocznikami

`pobieranie.card_sources` zakłada, że przedmiot o tej samej nazwie, godzinach, ECTS i formie zaliczenia w dwóch
cyklach ma tę samą kartę, i bierze ją z najnowszego cyklu. Założenie jest fałszywe dla osób.

Sprawdzenie w KRK, `karta.pl?mk=14796&format=html` (Informatyka kwantowa, WMiFS):

| Parametr | Koordynator | Reszta karty |
|---|---|---|
| `C=2025` (cykl 2025/2026) | dr Ryszard Stagraczyński | Identyczna |
| `C=2026` (cykl 2026/2027) | dr inż. Marcin Kowalik | Identyczna |

Różnią się tylko sekcje „informacje” i „prowadzący”. W magazynie wiersz `karty(14796, 2025/2026)` ma
`zrodlo_cykl = 2026/2027`, koordynatora Kowalika i `url` z `C=2026`.

Stan `data/studia.sqlite` (zbudowany 9.11.2026):

| Cykl | Przedmioty w planach (mk) | Z kartą z innego cyklu | Wiersze planu z cudzą kartą |
|---|---|---|---|
| 2023/2024 | 3351 | 3087 | 6371 z 7622 |
| 2024/2025 | 3495 | 3170 | 6379 z 7936 |
| 2025/2026 | 5644 | 4782 | 9710 z 12 263 |
| 2026/2027 | 5716 | 13 (Szkoła Doktorska, spoza KRK) | 28 z 12 277 |

- W cyklach 2023–2025 z cudzej karty pochodzi 22 460 z 27 821 wierszy planu i 20 751 z 23 063 wierszy tabeli
  `prowadzacy`.
- Do dociągnięcia jest 11 013 par `(mk, cykl)`. Podział na wydziały (2025/26 + 2024/25 + 2023/24):

| Wydział | 2025/26 | 2024/25 | 2023/24 | Razem | Czas przy średnio 2,75 s |
|---|---|---|---|---|---|
| WMiFS | 146 | 139 | 146 | 431 | ok. 20 min |
| WEiI | 505 | 366 | 408 | 1279 | ok. 59 min |
| WMT | 301 | 231 | 142 | 674 | ok. 31 min |
| WCh | 615 | 282 | 258 | 1155 | ok. 53 min |
| WBIŚiA | 719 | 408 | 410 | 1537 | ok. 70 min |
| WBMiL | 1161 | 906 | 896 | 2963 | ok. 2 h 16 min |
| WZ | 1322 | 825 | 827 | 2974 | ok. 2 h 16 min |

- Jak często osoby się różnią: wśród przedmiotów, które mają prawdziwe karty z dwóch cykli, koordynator albo
  prowadzący różni się w 55 z 444 par 2025–2026 (12%), 57 z 150 par 2024–2026 (38%) i 52 z 129 par 2023–2026 (40%).
  Próba jest obciążona (to przedmioty, których plan się zmienił), więc to rząd wielkości, nie pomiar.
- `Studia.card()` pobiera kartę w locie tylko wtedy, gdy nie ma wiersza `(mk, cykl)`. Wiersz z cudzą kartą istnieje,
  więc prawdziwa karta nigdy się nie dociąga.
- `card_row_values` zapisuje `url` z cyklem źródła, a `views.subjects_json` pokazuje ten `url`.

## 2. Zasady architektury

Poniższe zasady są wiążące. Każda ma test w części 7.

- **Z1. Jedno miejsce czytania tekstu.** Surowy tekst wiadomości czytają tylko `dialog/lexicon.py` (leksykon)
  i interpreter modelu. Reszta kodu decyduje na typach: `ConversationState`, `Mentions`, `Act`, `Resolution`.
- **Z2. Zasada pokrycia.** Droga bez modelu jest dozwolona tylko wtedy, gdy leksykon wyjaśnił każdy wyraz treściowy
  wiadomości i wyszła dokładnie jedna intencja z kompletem argumentów. Częściowe dopasowanie oznacza wywołanie modelu.
- **Z3. Leksykon jest pamięcią podręczną modelu, nie źródłem prawdy.** Nowe sformułowanie nie wymaga nowej reguły:
  trafia do modelu, który zwraca tę samą strukturę. Wpis do leksykonu dodaje się dla szybkości, gdy sformułowanie
  jest częste, i tylko jako dane w `leksykon.yaml`.
- **Z4. Podmiot jest lepki.** Rozmowa o innej osobie albo innym kierunku nie wraca do profilu USOS bez wyraźnego
  sygnału osoby pytającej. Błąd modelu, przekroczenie czasu i brak dopasowania nie są takim sygnałem.
- **Z5. Aktualizacja różnicowa.** Tura zmienia tylko sloty, które wymienia. Pozostałe zostają.
- **Z6. Odwołania tylko do pokazanych encji.** „Ten pierwszy”, „z niego”, „te dwa egzaminy” wiążą się z listą, którą
  asystent pokazał. Gdy wiązanie nie jest jednoznaczne, asystent pyta przyciskami z nazwami kandydatów.
- **Z7. Przyciski niosą akcje.** Każdy przycisk wysyła łatkę stanu (`akcja`). Napis przycisku jest pełnym zwrotem
  z szablonu. Żaden przycisk nie powstaje przez wycinanie i doklejanie fragmentów pytania.
- **Z8. Założenia są widoczne i odwracalne jednym kliknięciem.** Slot przyjęty domyślnie albo wyliczony jest nazwany
  w tekście i ma przełącznik.
- **Z9. Dane osób są z karty rocznika pytania.** Odnośnik do KRK ma `C=` rocznika pytania. Dane z karty innego
  rocznika są oznaczone.
- **Z10. Model pilnowany przez kod.** Wartość slotu z odpowiedzi modelu, której nie ma w wiadomości, jest odrzucana.
  To uogólnienie dzisiejszych `faithful` i `preserve`.

## 3. Filar 1: `ConversationState`

Nowy pakiet `src/prz_asystent/dialog/`. Plik `dialog/state.py`:

```python
STATE_VERSION = 1
Origin = Literal["pytanie", "wybor", "profil", "rozmowa", "domyslny", "wyliczony"]

@dataclass(frozen=True)
class Subject:                       # subject_mode
    mode: Literal["self", "other_person", "programme"] = "self"
    label: str | None = None         # lemat z leksykonu: „współlokator”, „koleżanka”, „brat”
    gender: Literal["m", "f"] | None = None   # do „Twój/Twoja”

@dataclass(frozen=True)
class Frame:                         # active_filter
    programme: str | None = None     # nazwa kierunku z magazynu
    code: str | None = None          # kod kierunku w KRK (np. „FDP”) — rozstrzyga wydział
    faculty: str | None = None       # skrót wydziału
    level: str | None = None         # pierwszego stopnia | drugiego stopnia | jednolite magisterskie
    form: str | None = None          # stacjonarne | niestacjonarne
    cycle: str | None = None         # „2025/2026”
    semester: int | None = None
    speciality: str | None = None    # identyfikator bloku (S)
    origin: Mapping[str, Origin] = field(default_factory=dict)   # slot → skąd wartość

    def program_row(self, store) -> ProgramRow | None: ...       # jednoznaczny wiersz magazynu albo None
    def to_studies(self, from_profile: bool) -> Studies: ...     # most do istniejących kart
    def diff(self, other: "Frame") -> dict[str, tuple]: ...      # slot → (było, jest)

@dataclass(frozen=True)
class Entity:
    kind: Literal["przedmiot", "osoba", "przepis", "wariant", "formularz", "zagadnienie", "specjalnosc"]
    key: str        # przedmiot: „mk|cykl”; osoba: pełny zapis z tabeli prowadzacy; przepis: „dzieło|jednostka”
    position: int   # numer na liście pokazanej osobie (od 1), zgodny z kolejnością w aplikacji
    groups: tuple[str, ...] = ()     # np. („egzaminy”,), („wspolne”,), („koordynatorzy”,)
    # label nie jest częścią stanu przesyłanego przez klienta: odtwarza go serwer z klucza (rehydrate)

@dataclass(frozen=True)
class Act:
    intent: str                      # nazwy jak w router.Kind + „rozmowa”
    courses: tuple[str, ...] = ()    # klucze encji
    people: tuple[str, ...] = ()
    topic: str | None = None         # tekst: sprawa formularza, temat treści kształcenia
    only_exams: bool = False

@dataclass(frozen=True)
class Pending:                       # asystent czeka na odpowiedź na dopytanie
    act: Act
    missing: tuple[str, ...]         # np. („wariant”,), („przedmiot”,)
    options: tuple[Entity, ...] = () # warianty pokazane na przyciskach

@dataclass(frozen=True)
class ConversationState:
    version: int = STATE_VERSION
    turn: int = 0
    subject: Subject = Subject()
    frame: Frame = Frame()
    lists: Mapping[str, tuple[Entity, ...]] = field(default_factory=dict)   # ostatnia pokazana lista każdego rodzaju
    focus: Mapping[str, Entity] = field(default_factory=dict)               # ostatnia pojedyncza encja każdego rodzaju
    last_act: Act | None = None            # ostatnia obsłużona intencja z argumentami
    last_frame_act: Act | None = None      # ostatnia intencja bez argumentów (plan, egzaminy, program)
    pending: Pending | None = None
    other_frame: Frame | None = None       # rama sprzed przełączenia podmiotu — do przycisku „Wróć do…”
    other_subject: Subject | None = None
```

Reguły pamięci (`dialog/memory.py`, funkcja `remember(state, response) -> ConversationState`), wywoływana po
zbudowaniu odpowiedzi:

| Odpowiedź zawiera | Zapis w stanie |
|---|---|
| Kartę programu z listą semestru | `lists["przedmiot"]` w kolejności tabeli; grupa „egzaminy” dla przedmiotów z egzaminem, „wspolne” dla wspólnych |
| Jedną kartę przedmiotu | `focus["przedmiot"]`; lista przedmiotów bez zmian |
| Kilka kart przedmiotów | `lists["przedmiot"]` |
| Kartę prowadzących | Jedna osoba: `focus["osoba"]`; kilka: `lists["osoba"]`; ich przedmioty: `lists["przedmiot"]` |
| Kartę przedmiotu z koordynatorem | Dodatkowo `focus["osoba"]`, gdy osoba jest jedna |
| Cytowane przepisy | `lists["przepis"]` |
| Dopytanie z przyciskami | `pending` z wariantami |
| Formularze, zagadnienia | `lists["formularz"]`, `lists["zagadnienie"]` |

- Lista danego rodzaju jest zastępowana tylko nową listą tego samego rodzaju. Pojedyncza karta jej nie kasuje, więc
  po „kto prowadzi ten pierwszy?” działa „a ten drugi?”.
- Zmiana kierunku w ramie czyści `lists["przedmiot"]` i `focus["przedmiot"]`.
- Kolejność ma jedno źródło: serwer nadaje `pozycja`, aplikacja pokazuje numer w pierwszej kolumnie tabeli. Limit:
  60 encji na listę.

Serializacja i transport:

- `Response.state` trafia do `response_json` jako pole `stan`. Aplikacja trzyma ostatni `stan` i odsyła go z kolejnym
  pytaniem (`QuestionIn.stan`, limit 16 kB). `stan` jest też częścią tury zapisanej w historii rozmów, więc otwarcie
  dawnej rozmowy go przywraca.
- Stan niesie tylko klucze. `rehydrate(state, store, catalog)` po stronie serwera sprawdza każdy klucz w magazynie,
  usuwa nieznane i odtwarza nazwy. Nazwy przysłane przez klienta są ignorowane, więc do modelu nie trafia tekst
  spoza magazynu.
- Inna `version`, niepoprawny JSON albo brak pola: `state_from_history(historia, …)` odtwarza stan przez przejście
  resolverem (bez modelu) po przesłanych turach. Dzięki temu dawne rozmowy i testy z samym `history` działają.

## 4. Filar 2: resolver kontekstu

### 4.1. Leksykon

`dialog/leksykon.yaml` (dane) i `dialog/lexicon.py` (`scan(text, store, state, profile) -> Mentions`).

```python
@dataclass(frozen=True)
class Mention:
    kind: str        # patrz tabela
    value: Any
    span: tuple[int, int]
    strength: Literal["strong", "weak"] = "strong"

@dataclass(frozen=True)
class Mentions:
    items: tuple[Mention, ...]
    residue: tuple[str, ...]          # wyrazy treściowe, których nic nie wyjaśniło
```

| Rodzaj wzmianki | Źródło słownictwa | Przykłady |
|---|---|---|
| `kierunek`, `wydzial`, `specjalnosc` | Magazyn i słownik skrótów (dzisiejsze `programs/match.py`) | „z mechaniki i budowy maszyn”, „MiBM”, „WBMiL” |
| `stopien`, `forma`, `rocznik` | Zamknięte listy | „magisterskie”, „na zaocznych”, „2024/2025” |
| `semestr` | Liczebniki; wartość bezwzględna, bieżąca albo względna | „na 2”, „w tym semestrze”, „rok wyżej” (+2), „w poprzednim” (−1), „letni” |
| `przedmiot` | Przedmioty programu z ramy i pokazane listy | „informatykę kwantową” |
| `osoba` | Indeks osób z tabeli `prowadzacy` | „dr Kowalik” |
| `inna_osoba` | Lista z `match.PERSON` przeniesiona do YAML, z lematem i rodzajem | „współlokator”, „koleżanka” |
| `ja` | Mocne i słabe | Mocne: „u mnie”, „mój kierunek”, „moje studia”, „mam zajęcia”. Słabe: sam czasownik w 1. osobie („zapłacę”, „mogę”) |
| `odwolanie` | Liczebniki porządkowe, zaimki, liczba, grupa | „ten pierwszy”, „z niego”, „te dwa egzaminy”, „oba”, „ostatni” |
| `intencja` | Lematy przypisane do intencji | „zajęcia”, „egzamin”, „prowadzi”, „konsultacje”, „wniosek” |
| `wypelniacz` | Lista wyrazów funkcyjnych | „a”, „jakie”, „to”, „proszę” |

- Istniejące wzorce nazw kierunków, przedmiotów, stopni i semestrów przenosi się do leksykonu bez zmiany znaczenia.
  To rozpoznawanie encji ze słownika danych i zostaje. Znika decydowanie o przebiegu rozmowy na podstawie tekstu.
- `residue` liczy się po odjęciu wszystkich wzmianek i wypełniaczy. Niepusta reszta oznacza brak pewności (Z2).

### 4.2. Rejestr intencji

`dialog/intents.py`. Nazwy są takie jak w `router.Kind`.

| Intencja | Wymagane sloty ramy | Argumenty | Droga | Obsługa (istniejący kod) |
|---|---|---|---|---|
| `plan_semestru` | kierunek, wariant, semestr | – | dane | `program_card`, `quick.semester_answer` |
| `egzaminy` | jak wyżej | – | dane | to samo z `only_exams` |
| `program` | kierunek, wariant | – | dane | `program_card` (metryczka, lista przedmiotów) |
| `przedmiot` | kierunek | przedmiot ×1 | dane albo dane + model | `subject_cards` |
| `prowadzacy` | kierunek | przedmiot ×1..n | dane | `quick.subject_teachers_answer` |
| `przedmioty_osoby` | – | osoba ×1 | dane | `teachers_card` |
| `konsultacje` | – | osoba ×1 | dane | `quick.teachers_answer` |
| `formularz` | wydział | sprawa (tekst) | dane | `forms_card` |
| `oplata_powtarzanie` | kierunek, forma, rocznik | przedmiot ×1..n | dane + przepisy | `fees` |
| `kalkulator_niezdania` | kierunek | przedmiot ×1..n | narzędzie | `tools.calculator` |
| `zagadnienia_dyplomowe` | kierunek, stopień | – | dane | `topics_card` |
| `tresci` | kierunek | temat (tekst) | narzędzie | `tools.content_search` |
| `specjalnosci` | kierunek | – | narzędzie | `tools.compare` |
| `przepisy` | – | – | wyszukiwanie + model | dzisiejsza droga prawna |
| `rozmowa` | – | – | szablon | nowe („dzięki”, „ok”) |

Typ argumentu intencji rozstrzyga rodzaj encji w odwołaniu: „kto prowadzi ten pierwszy” szuka przedmiotu, „kiedy ten
pierwszy ma konsultacje” szuka osoby.

### 4.3. `resolve_turn_intent_and_state`

`dialog/resolver.py`:

```python
@dataclass
class Resolution:
    state: ConversationState     # stan po zrozumieniu tury (przed zapamiętaniem odpowiedzi)
    act: Act
    missing: list[str]           # czego brakuje po zastosowaniu wartości domyślnych
    assumed: dict[str, str]      # slot → powód przyjęcia (do tekstu i przełączników)
    route: Literal["dane", "narzedzie", "przepisy", "dopytanie", "rozmowa"]
    via: Literal["akcja", "leksykon", "model", "awaryjnie"]
    transition: Transition       # zmiana podmiotu i slotów względem poprzedniej tury
    standalone: str | None       # pełne pytanie dla drogi prawnej
    turn_profile: Profile | None # profil użyty w tej turze; None przy cudzych studiach
    llm_calls: int

def resolve_turn_intent_and_state(state, utterance, action, profile, day, store, interpret=None) -> Resolution:
    # 0. Przycisk: łatka stanu, bez czytania tekstu.
    if action is not None:
        return finish(apply_action(state, action), via="akcja")

    mentions = lexicon.scan(utterance, store, state, profile)

    # 1. Odpowiedź na dopytanie („drugi stopień”, „ten drugi”, „stacjonarne”).
    if state.pending and (filled := answer_pending(state.pending, mentions)):
        return finish(filled, via="leksykon")

    draft = Draft(
        subject=decide_subject(state, mentions, profile),        # tabela 4.4
        slots=slot_delta(mentions),                              # tylko sloty wymienione w wiadomości
        intent=one_intent(mentions) or inherited_intent(state, mentions),
        refs=bind_references(state, mentions),                   # tabela 4.6
    )
    certain = not mentions.residue and draft.intent is not None and draft.refs.unambiguous

    # 2. Model tylko wtedy, gdy kod nie rozumie całej wiadomości.
    if not certain and interpret is not None:
        delta = interpret(state, utterance, profile)             # 4.7; None przy błędzie albo po czasie
        if delta is not None:
            draft = merge(draft, guard(delta, mentions, state))  # Z10
            return finish(apply(state, draft), via="model")
        return finish(apply(state, draft), via="awaryjnie")      # stan zostaje (Z4); bez intencji → dopytanie
    return finish(apply(state, draft), via="leksykon" if certain else "awaryjnie")
```

`finish` łączy ramę (4.5), stosuje wartości domyślne (5.1), wylicza `missing`, `route`, `transition` i wiersz
kontekstu. Resolver nie robi zapytań sieciowych; budżet bez modelu to 20 ms.

### 4.4. Podmiot rozmowy

Reguły w kolejności; pierwsza pasująca wygrywa.

| Nr | Warunek | Skutek |
|---|---|---|
| S1 | Akcja `podmiot` (przycisk „Wróć do mojego kierunku”, „Mój kierunek”) | Jak w akcji |
| S2 | Wzmianka `inna_osoba` | `other_person` z etykietą; profil wyłączony z tury; rama: tylko sloty z wiadomości |
| S3 | Mocne `ja` | `self`; rama z profilu; sloty z tej samej wiadomości nakładają się jako delta |
| S4 | Wzmianka `kierunek` inna niż w ramie, bez `inna_osoba` | Rama zgodna z profilem (kierunek, stopień, forma): `self`. W przeciwnym razie `programme`, etykieta osoby znika |
| S5 | Słabe `ja`, podmiot nie jest `self`, intencja o danych, brak odwołania do pokazanej encji | `self`, oznaczone jako założenie: tekst zaczyna się od „Wracając do Twojego kierunku”, pod odpowiedzią przycisk powrotu do poprzedniej ramy |
| S6 | Słabe `ja` i intencja `przepisy` | Podmiot i rama bez zmian; w tej jednej turze `turn_profile` to profil osoby pytającej |
| S7 | Pozostałe | Bez zmian (Z4) |

Przy każdej zmianie podmiotu poprzednia rama trafia do `other_frame`, żeby powrót był jednym kliknięciem. Gdy
podmiot nie jest `self`, `turn_profile` jest `None`: rocznik, semestr i specjalność z USOS nie wchodzą do odpowiedzi.

### 4.5. Łączenie ramy (delta)

| Zmieniony slot | Zostaje | Przeliczane albo czyszczone |
|---|---|---|
| semestr | Wszystko | Rocznik, jeśli był `wyliczony`: `cohort_on_semester` dla nowego semestru |
| rocznik | Wszystko | – |
| forma | Kierunek, stopień, semestr | Wiersz programu; specjalność zostaje, jeśli istnieje w tej formie |
| stopień | Kierunek, forma | Rocznik `wyliczony`; semestr, jeśli przekracza plan; specjalność |
| specjalność | Wszystko | – |
| kierunek | Stopień, forma, semestr, jeśli nowy kierunek ma taki wariant | Wydział, kod, specjalność, rocznik `wyliczony`; pokazane przedmioty |

Slot przeniesiony z poprzedniej tury dostaje pochodzenie `rozmowa`. Slot, którego nowy kierunek nie ma, trafia do
`missing`.

Powrót do `self`: kierunek, stopień, forma, rocznik i specjalność z profilu. Semestr zostaje z rozmowy, jeśli podała
go osoba pytająca (`pytanie` albo `wybor`) i istnieje w jej programie; w przeciwnym razie bieżący semestr z profilu.

Kontynuacja bez intencji („a u mnie?”, „a na 3?”, „a na zaocznych?”): powtarza się `last_frame_act` w nowej ramie.
Kontynuacja z samym odwołaniem („a ten drugi?”): powtarza się `last_act` z nowym argumentem.

### 4.6. Wiązanie odwołań

| Odwołanie | Wiązanie |
|---|---|
| Nazwa przedmiotu albo osoby | Najpierw pokazane listy, potem program z ramy, potem cały magazyn (dzisiejsze dopasowania) |
| Liczebnik porządkowy z rzeczownikiem („drugi egzamin”) | Pozycja w grupie o tej nazwie |
| Liczebnik porządkowy bez rzeczownika | Lista rodzaju wymaganego przez intencję; jeśli tekst ostatniej odpowiedzi wyliczał grupę (np. egzaminy), pozycja w tej grupie |
| Zaimek („go”, „z niego”, „u niej”) | `focus` rodzaju wymaganego przez intencję; bez niego lista jednoelementowa |
| Liczba i grupa („te dwa egzaminy”, „oba”) | Pierwsze n encji grupy; „oba” wymaga dokładnie dwóch |
| „ostatni” | Ostatnia pozycja |

Tekst odpowiedzi zawsze nazywa związaną encję („Pierwszy na liście to „…” — …”), więc pomyłka jest widoczna. Gdy
pozycja jest poza listą, lista jest pusta albo dwie grupy dają różne encje bez podpowiedzi z rzeczownika, wynik to
`dopytanie` z przyciskami kandydatów (akcje typu `encja`).

Semestr wymieniony przy intencji z argumentem-przedmiotem („kto prowadził informatykę kwantową w tamtym
semestrze?”) nie zmienia ramy i służy tylko do wyboru między przedmiotami o tej samej nazwie.

### 4.7. Interpreter modelu

`dialog/interpret.py`. Jedno wywołanie zastępuje `question.standalone` i `router.canonical`.

```python
INTERPRET_DEADLINE = 8.0

class TurnDelta(BaseModel):          # schemat płaski: dostawca gubi modele zagnieżdżone
    intencja: Literal[<intencje z 4.2>, "niejasne"]
    podmiot: Literal["bez_zmian", "ja", "inna_osoba", "inny_kierunek"]
    osoba: str | None                # jak pytający nazywa inną osobę
    kierunek: str | None             # dosłownie z wiadomości
    wydzial: str | None
    stopien: Literal["pierwszego stopnia", "drugiego stopnia", "jednolite magisterskie"] | None
    forma: Literal["stacjonarne", "niestacjonarne"] | None
    rocznik: str | None
    semestr: int | None
    semestr_przesuniecie: int | None # „rok wyżej” = 2, „poprzedni” = -1
    przedmioty: list[int]            # numery z listy „Pokazane przedmioty”
    przedmiot_nazwa: str | None      # przedmiot nazwany wprost, spoza listy
    osoby: list[int]
    osoba_nazwisko: str | None
    temat: str | None
    pytanie_samodzielne: str | None  # tylko dla „przepisy”: pełne pytanie zrozumiałe bez rozmowy
```

Wiadomość dla modelu (blok budowany przez `render.context_block(state, profile)`):

```
[Kontekst rozmowy]
Rozmawiamy o: współlokator osoby pytającej — kierunek Mechanika i budowa maszyn (WBMiL), studia drugiego stopnia,
stacjonarne, rocznik 2026/2027 (przyjęty domyślnie), semestr 1 (przyjęty domyślnie).
Konto osoby pytającej: Inżynieria i analiza danych (WMiFS), studia drugiego stopnia, stacjonarne, rocznik 2025/2026,
semestr 2.
Pokazane przedmioty: 1) …; 2) …; 3) …        (najwyżej 15)
Pokazane osoby: 1) …
Poprzednie pytanie dotyczyło: listy zajęć semestru.
Poprzednia wymiana: Pytanie: … Odpowiedź: … (do 300 znaków)

Nowa wiadomość: a jakie zajęcia ma w 2 semestrze?
```

Polecenie systemowe: wypełnij tylko to, co wynika z nowej wiadomości; nie przepisuj wartości z kontekstu; `podmiot`
zmieniaj tylko wtedy, gdy wiadomość mówi o kimś innym niż dotąd.

`guard(delta, mentions, state)` (Z10):

- slot z wartością, której leksykon nie znajduje w wiadomości, jest usuwany;
- numery spoza pokazanych list są usuwane, a `przedmiot_nazwa` i `osoba_nazwisko` muszą się dać dopasować w magazynie;
- `podmiot = "ja"` przy podmiocie innym niż `self` wymaga wzmianki `ja` (mocnej albo słabej);
- `intencja = "przepisy"` zawsze blokuje odpowiedź z danych (dzisiejsze `legal_only`).

Błąd modelu albo przekroczenie czasu: wynik awaryjny z leksykonu na zachowanym stanie. Bez intencji asystent pyta
„Nie mam pewności, o co pytasz w sprawie: (opis ramy)” i daje przyciski najbliższych intencji. Nigdy nie wraca do profilu.

Pierwsza tura pytania o przepisy (stan pusty): interpreter i `analyze(question)` startują równolegle, jak dziś router,
więc czas i treść zapytań do modelu przy pytaniach jednoturowych się nie zmieniają.

### 4.8. Kontekst dla odpowiedzi pisanej przez model

Droga `przepisy` dostaje `Resolution.standalone` jako pytanie do wyszukiwania. Do wskazówek w wiadomości użytkownika
(mechanizm `hints`, bez zmiany głównego polecenia systemowego) dochodzi jeden wiersz, tylko gdy stan nie jest pusty:

```
[Kontekst rozmowy: omawiamy kierunek Mechanika i budowa maszyn, II st., stacjonarne, WBMiL, semestr 2 — osoba: współlokator]
```

Przy pytaniach jednoturowych wiersza nie ma, więc zapytania do modelu w ewaluacji 142 pytań są bajt w bajt takie
jak dziś.

### 4.9. Zmiany w `Assistant.ask`

```python
def ask(self, question, day=None, cohort=None, history=None, progress=None, profile=None,
        chosen=False, instant=True, state=None, action=None) -> Response:
    state = rehydrate(state, self.programs, self.searcher.catalog) if state else \
        state_from_history(history, profile, day, self.programs)
    interpret = partial(dialog.interpret, self.llm) if isinstance(self.llm, LLMClient) else None
    res = resolve_turn_intent_and_state(state, question, action, profile, day, self.programs, interpret)

    if res.route == "dopytanie":   response = self._clarify(res)
    elif res.route == "rozmowa":   response = self._small_talk(res)
    elif res.route in ("dane", "narzedzie"):
        response = self._data_answer(res) or self._legal_answer(res)    # karta bez danych → droga prawna
    else:                          response = self._legal_answer(res)

    response.state = remember(res.state, response)
    response.lead = bridge.lead(res)                         # 5.2
    response.switches = suggest.switches(res, response)      # 5.1
    response.suggestions = suggest.next_actions(res, response)   # 5.3
    return response
```

- `_data_answer(res)` to dzisiejszy środek `ask` (od wiersza 319) z trzema zmianami: `found_studies =
  res.state.frame.to_studies(...)` zamiast `studies(asked, …)`; flagi z `res.act` zamiast `semester_request(asked)`,
  `asks_course_list(asked)`, `asks_*`; karty dostają encje, a nie tekst.
- Nowe parametry kart: `subject_cards(..., courses: list[CourseRow] | None)`, `teachers_card(..., people: list[str] |
  None)`, `program_card(..., semester, only_exams)`. Dopasowanie po tekście zostaje w nich tylko jako droga dla
  nazwy podanej wprost i jest wywoływane z leksykonu.
- `_legal_answer(res)` to dzisiejsza droga od `analyze` w dół z pytaniem `res.standalone`.
- Do usunięcia po przejściu testów: `follow_up_semester`, `follow_up_exams`, `follow_up_teacher`,
  `follow_up_pronoun_course`, `ordinal_reference`, `nth_course`, `_picked_course`, `self_contained`,
  `borrowed_person`, `_last_teacher`, `intent_clarification`, `with_semester`, `with_choice`, `strip_choice`,
  `quick.candidate`, `quick.suggestions`, `question.standalone`, `router.canonical`, `router.faithful`,
  `router.preserve`, parametry `route` i `probe`.
- Liczba wywołań modelu na zrozumienie tury: 0 albo 1 (dziś do 3: `standalone`, `canonical`, `analyze`).

### 4.10. API i aplikacja

- `QuestionIn`: nowe pola `stan: dict | None` i `akcja: dict | None`. `historia` zostaje (tekst ostatniej wymiany
  dla modelu). `wybor` zostaje dla przycisków w dawnych rozmowach.
- `response_json`: `stan`, `przelaczniki`, `sugestie` z akcjami, `kontekst` (opis ramy do paska).
- Akcje:

```json
{"typ": "sloty", "ustaw": {"semestr": 3}}
{"typ": "sloty", "ustaw": {"wydzial": "WBMiL", "stopien": "drugiego stopnia", "forma": "stacjonarne"}}
{"typ": "intencja", "intencja": "egzaminy"}
{"typ": "encja", "rodzaj": "przedmiot", "klucz": "14796|2025/2026", "intencja": "prowadzacy"}
{"typ": "podmiot", "na": "self"}
{"typ": "podmiot", "na": "poprzedni"}
```

- `app.js`: `ask(label, { action })` wysyła `akcja` i `stan`; dymek osoby pokazuje napis przycisku. Stan trzymany
  w `state.dialog`, przywracany z ostatniej tury przy otwarciu rozmowy.
- Pasek kontekstu nad polem pytania, widoczny gdy podmiot nie jest `self`: „Rozmawiamy o: współlokator — Mechanika
  i budowa maszyn, II st., 2. semestr” i przycisk „Wróć do moich studiów”.

## 5. Filar 3: naturalność

### 5.1. Wartości domyślne i przełączniki

`dialog/suggest.py`, funkcja `switches(res, response)`. Polityka braków:

| Brak | Zachowanie |
|---|---|
| Wariant kierunku (wydział, stopień) | Dopytanie z przyciskami (jak dziś), z zapamiętaną intencją w `pending` |
| Semestr przy cudzych studiach | 1. semestr, pochodzenie `domyslny`; przełącznik semestrów nad tabelą |
| Semestr przy własnych studiach | Bieżący z profilu albo kalendarza (jak dziś) |
| Forma | Stacjonarne, przełącznik formy |
| Rocznik | `cohort_on_semester`, pochodzenie `wyliczony`; przełącznik roczników, gdy plan różni się między nimi |
| Specjalność | Przedmioty wspólne i przyciski specjalności (jak dziś) |

Skutek dla zgłoszonej rozmowy: po kliknięciu wariantu asystent kończy zapamiętaną intencję `plan_semestru`
z semestrem domyślnym i odpowiada z danych, bez modelu. Tekst: „Nie wiem, na którym semestrze jest Twój
współlokator, więc pokazuję **1. semestr**. Inny wybierzesz przełącznikiem nad tabelą.”

Przełączniki w odpowiedzi (`przelaczniki`), rysowane nad tabelą jako grupa przycisków z zaznaczoną bieżącą wartością:

```json
{"slot": "semestr", "opcje": [
  {"etykieta": "1. semestr", "aktywna": true,  "akcja": {"typ": "sloty", "ustaw": {"semestr": 1}}},
  {"etykieta": "2. semestr", "aktywna": false, "akcja": {"typ": "sloty", "ustaw": {"semestr": 2}}}]}
```

Liczba semestrów pochodzi z `plan_semesters` programu (WBMiL, II st., stacjonarne ma plan na 3 semestry).

Kontrola w `checks`: przy podmiocie innym niż `self` tekst odpowiedzi (także pisanej przez model) nie może zawierać
„Twoje studia” ani „w Twoim profilu”; takie zdanie jest usuwane.

### 5.2. Nawiązanie do rozmowy

`dialog/bridge.py`, `lead(res) -> str`: pierwsze zdanie odpowiedzi z danych, wybierane według `res.transition`.
Metryczka w nawiasie pojawia się raz na ramę, a nie w każdej turze.

| Przejście | Początek odpowiedzi (przykład) |
|---|---|
| Nowa rama | „**Mechanika i budowa maszyn** (WBMiL, II st., stacjonarne), 1. semestr: …” |
| Zmienił się tylko semestr | „Na **2. semestrze** tego kierunku (Mechanika i budowa maszyn, II st.) Twój współlokator ma **X przedmiotów** …” |
| Zmieniła się tylko forma | „Na studiach **niestacjonarnych** ten sam semestr wygląda tak: …” |
| Zmienił się tylko rocznik | „Rocznik **2024/2025** ma na 2. semestrze …” |
| Zmienił się kierunek | „Na **budownictwie** (II st., stacjonarne) 2. semestr to …” |
| Powrót do siebie | „Wracając do Twojego kierunku (Inżynieria i analiza danych) — w 2. semestrze masz …” |
| Odwołanie do encji | „Pierwszy na liście to **„…”** — koordynatorem jest …” |
| Ta sama rama, inna intencja | Bez metryczki: „Egzaminem kończą się trzy przedmioty: …” |

- Podmiot zdania z tabeli: `self` → „masz”; `other_person` → „Twój współlokator ma” / „Twoja koleżanka ma”
  (rodzaj z leksykonu); `programme` → forma bezosobowa („w planie jest”).
- Każde przejście ma 2–3 warianty szablonu wybierane numerem tury (bez losowości, żeby testy były powtarzalne).
- Slot `domyslny` albo `wyliczony` jest nazwany w drugim zdaniu.
- `quick.semester_answer`, `teachers_answer` i pozostałe dostają `lead` zamiast własnego `_head`.

### 5.3. Sugestie „Zapytaj dalej”

`suggest.next_actions(res, response) -> list[Suggestion]`, gdzie `Suggestion` to `label` i `action`. Najwyżej 3,
z tabeli według intencji i stanu:

| Po odpowiedzi | Sugestie |
|---|---|
| Plan semestru n | „Tylko egzaminy na n. semestrze”; „(n+1). semestr tego kierunku” albo „(n−1). semestr…”; przy podmiocie innym niż `self` i istniejącym profilu: „Wróć do mojego kierunku” |
| Egzaminy | „Cały plan n. semestru”; „Kto prowadzi „pierwszy egzamin”?”; „Ile zapłacę, jeśli nie zdam?” |
| Karta przedmiotu | „Jak zaliczyć?”, „Literatura”, „Kto prowadzi?”, „Opłata za powtarzanie” (bez już pokazanych) |
| Prowadzący przedmiotu (jedna osoba) | „Konsultacje (nazwisko)”; „Inne przedmioty tej osoby” |
| Karta osoby | „W tym semestrze”, „W semestrze letnim”, „Konsultacje” |
| Po przełączeniu na `self` | „Wróć do kierunku współlokatora” |

Każda sugestia to akcja, którą resolver wykonuje bez modelu. Test własności sprawdza, że żadna nie kończy się odmową
ani dopytaniem.

## 6. Filar 4: karty przedmiotów per rocznik

### 6.1. Odnośnik

- `store.card_row_values`: `url = card_url(mk, cycle, card_format)` (cykl wiersza, nie źródła).
- `views.subjects_json`, `/api/przedmiot`, karta prowadzących: `url` zawsze liczony z cyklu programu z ramy;
  zapisany `card.url` nie jest używany.

### 6.2. Schemat

Nowa kolumna `karty.osoby_cykl TEXT`: cykl strony, z której pochodzą `koordynator`, `prowadzacy`, `konsultacje`.

- `zrodlo_cykl` zostaje wskaźnikiem na sekcje i indeks pełnotekstowy. Sekcje współdzieli się między cyklami tylko po
  porównaniu skrótu treści prawdziwych stron, nie na podstawie planu.
- Karta jest pożyczona, gdy `osoby_cykl != cykl`. `CardRow.borrowed` to udostępnia.
- `budowa.build`: plik `karty/<rok>/<mk>.html` istnieje → karta własna (`osoby_cykl = cykl`); nie istnieje → dane
  z najbliższego nowszego cyklu, `osoby_cykl` = tamten cykl. `card_sources` przestaje decydować o tym, czego nie
  pobierać.

### 6.3. Odpowiedź z karty pożyczonej

- Intencje `prowadzacy`, `konsultacje`, `przedmiot` dla jednego przedmiotu: `Studia.card(mk, cycle, people=True)`.
  Karta pożyczona i włączone `krk_on_demand` → pobranie `C=<rok cyklu>` (jedno zapytanie, limit 4 s), zapis pliku
  i wiersza jako karty własnej, podmiana wierszy `prowadzacy` dla `(mk, cykl)`.
- Pobranie wyłączone albo nieudane: odpowiedź z zastrzeżeniem i odnośnikiem z właściwym `C=`:
  „Według karty rocznika 2026/2027 koordynatorem jest … Karty Twojego rocznika (2025/2026) nie mam — sprawdź ją
  w KRK.” W JSON `pozyczona: true`, w aplikacji znaczek „dane z rocznika 2026/2027”.
- Listy (karta osoby, lista semestru z koordynatorami): bez pobierania w trakcie odpowiedzi. Wiersze z kart
  pożyczonych są oznaczone, a brakujące karty tej listy trafiają do kolejki `studia/dociaganie.py`: jeden wątek,
  jedno zapytanie naraz, przerwa 1,5–4 s, najwyżej 40 kart na pytanie. Kolejne pytanie dostaje już dane właściwe.

### 6.4. Dociągnięcie hurtowe

Nowe polecenie:

```
python -I -m prz_asystent.studia karty-rocznikow --wydzialy WMiFS WEiI --cykle 2025 [--limit N]
```

- Zadania: pary `(mk, cykl)` z kartą pożyczoną; kolejność jak w `card_jobs` (semestry bieżącego roku, potem
  poprzedniego). Klient `KrkClient` bez zmian: nagłówek przeglądarki, przerwa 1,5–4 s, pomijanie istniejących plików,
  wznawialne.
- Etap 1: WMiFS i WEiI, cykl 2025 (651 kart, ok. 30 min), potem cykle 2024 i 2023 tych wydziałów (1059 kart, ok. 49 min).
- Etap 2, osobną decyzją użytkownika: pozostałe wydziały (9303 karty, ok. 7 h). WBMiL był dotąd wstrzymany.
- Po pobraniu: `buduj` i `powiazania`; raport w `reports/studia.md` z liczbą kart własnych i pożyczonych per cykl
  oraz liczbą kart, w których osoby różnią się między cyklami.

## 7. Filar 5: testy „prawdziwej rozmowy”

### 7.1. Pliki

- `tests/test_rozmowa.py`: dialogi poniżej z atrapą modelu; wzorce liczone niezależnie z SQL (jak
  `tests/test_scenariuszy_studia.py`). Pomocnik `talk(helper, profile)` przenosi `response.state` do kolejnej tury
  i liczy wywołania modelu.
- `tests/test_stan.py`: serializacja, `rehydrate`, `state_from_history`, tabela łączenia ramy, wiązanie odwołań.
- `tests/test_karty_rocznikow.py`: filar 4 z atrapą pobierania.
- `tests/test_straznik.py`: strażnik zasad Z1 i Z7.
- `src/prz_asystent/evaluation/rozmowy.py` i polecenie `evaluation rozmowy`: te same dialogi z Bielikiem, raport
  `reports/audyt-rozmow.md`. Wymagane 100%.

### 7.2. Dialogi

Profil P: Inżynieria i analiza danych, WMiFS, II st., stacjonarne, 2025/2026, semestr 2. Dzień: 9.11.2026.
„0 wywołań” oznacza zero wywołań modelu i czas serwera poniżej 0,3 s.

**D1. Zgłoszona rozmowa (profil P)**

| Tura | Wiadomość | Oczekiwane |
|---|---|---|
| 1 | jakie zajęcia ma mój współlokator z mechaniki i budowy maszyn | Dopytanie o wariant; podmiot `other_person`, etykieta „współlokator”; `pending.act = plan_semestru` |
| 2 | klik „WBMiL (Rzeszów), II stopień, stacjonarne” | 0 wywołań; plan MiBM, WBMiL, II st., semestr 1 (`domyslny`); przełącznik semestrów 1–3; tekst zawiera „współlokator”, nie zawiera „Twoje studia” ani „ECTS łącznie” |
| 3 | a jakie zajęcia ma w 2 semestrze? | 0 wywołań; plan MiBM semestr 2 (nie Inżynieria i analiza danych); tekst zaczyna się od nawiązania z „2. semestrze”; sugestie: „Tylko egzaminy na 2. semestrze”, „3. semestr tego kierunku”, „Wróć do mojego kierunku” |
| 4 | a kto prowadzi ten pierwszy? | Karta przedmiotu z pozycji 1 pokazanej listy; tekst nazywa przedmiot |
| 5 | a ten drugi? | Ta sama intencja, pozycja 2 |
| 6 | a u mnie? | Podmiot `self`; plan Inżynierii i analizy danych, semestr 2; tekst zaczyna się od „Wracając do Twojego kierunku” |
| 7 | a z czego mam egzaminy? | Trzy egzaminy semestru 2 z SQL |
| 8 | ile zapłacę jak nie zdam tych dwóch pierwszych? | Kalkulator dla dwóch pierwszych egzaminów z tury 7 |
| 9 | klik „Wróć do kierunku współlokatora” | Rama z tury 3 (MiBM, semestr 2) |

**D2. Prowadzący między rocznikami (profil P, atrapa pobierania: `C=2025` Stagraczyński, `C=2026` Kowalik)**

| Tura | Wiadomość | Oczekiwane |
|---|---|---|
| 1 | kto prowadzi informatykę kwantową? | dr Ryszard Stagraczyński; odnośnik z `C=2025`; karta własna po pobraniu |
| 2 | a w roczniku 2026/2027? | Zmienia się tylko rocznik; dr inż. Marcin Kowalik; `C=2026` |
| 3 | kiedy ma konsultacje? | Osoba z `focus`: Kowalik |
| 4 | a u mnie kto to prowadzi? | Rocznik 2025/2026; Stagraczyński |
| 5 | (pobieranie wyłączone, świeży magazyn) kto prowadzi informatykę kwantową? | Zastrzeżenie o karcie rocznika 2026/2027; `pozyczona: true`; odnośnik z `C=2025` |

**D3. Zmiana zdania i odpowiedź na dopytanie (bez profilu)**

| Tura | Wiadomość | Oczekiwane |
|---|---|---|
| 1 | jakie zajęcia są na 3 semestrze informatyki | Dopytanie o stopień |
| 2 | pierwszy stopień | 0 wywołań; plan Informatyki, I st., semestr 3, forma stacjonarna (`domyslny`) |
| 3 | nie, jednak zaoczne | Zmienia się tylko forma |
| 4 | a rok wyżej? | Semestr 5 |
| 5 | a rocznik 2024/2025? | Zmienia się tylko rocznik |
| 6 | a egzaminy? | Egzaminy semestru 5, rocznik 2024/2025, niestacjonarne |

**D4. Skróty myślowe (profil P)**: „co mam w tym semestrze” → „a na 1?” → „a egzaminy?” → „a na 3?” →
„a poprzedni?” (semestr 2). Każda tura 0 wywołań; rama zmienia tylko semestr; po „a egzaminy?” intencja zostaje,
więc „a na 3?” i „a poprzedni?” dają egzaminy semestru 3 i 2 (`last_frame_act`).

**D5. Lepkość podmiotu przez dygresję prawną (profil P, atrapa interpretera)**

| Tura | Wiadomość | Oczekiwane |
|---|---|---|
| 1–2 | jak D1, tury 1–2 | – |
| 3 | a co to jest wpis warunkowy? | Droga `przepisy`; podmiot bez zmian; wiersz kontekstu we wskazówkach |
| 4 | czy on może go dostać po 1 semestrze? | `przepisy`; `turn_profile` puste (bez rocznika z USOS) |
| 5 | czy ja mogę wziąć urlop dziekański? | `przepisy`; `turn_profile` = P; rama nadal MiBM |
| 6 | dzięki | `rozmowa`; stan bez zmian |
| 7 | a jakie ma egzaminy na 2? | Egzaminy MiBM, semestr 2; 0 wywołań |

**D6. Lista osób i zaimki (profil P)**: „kto prowadzi Statystykę wielowymiarową i Analizy statystyczne?” → dwie
karty; „kiedy ten pierwszy ma konsultacje?” → koordynator pierwszej; „jakie jeszcze przedmioty prowadzi?” → karta tej
osoby; „a ten drugi?” → karta drugiej osoby.

**D7. Odwołanie niejednoznaczne**: po liście semestru „a ten dwudziesty?” (poza listą) → dopytanie z przyciskami;
„kto prowadzi ten?” bez `focus` → dopytanie; nigdy odmowa i nigdy zgadywanie.

**D8. Kierunek podany wprost jest lepki (bez profilu)**: „ile semestrów ma budownictwo I stopnia?” → „a jakie są
zajęcia na 2?” (budownictwo, I st., semestr 2) → „a na architekturze?” (zmiana kierunku; stopień i semestr zostają).

**D9. Zgubione sformułowania z dziennika (profil P)**: po „co mam w tym semestrze” pytanie „a kto prowadził
informatykę kwantową w tamtym semestrze?” → karta przedmiotu z semestru 1 programu osoby; brak okresu „semestr zimowy
2024/2025” w pytaniu rozumianym; brak odmowy.

**D10. Model zawodzi (profil P)**: w ramie MiBM interpreter zgłasza `LLMError` na „a co oni tam w ogóle robią po
sesji?” → dopytanie albo odpowiedź w ramie MiBM; `via = "awaryjnie"`; rama i podmiot bez zmian.

**D11. Model zmyśla (profil P)**: atrapa zwraca deltę z `stopien = "pierwszego stopnia"` dla wiadomości bez stopnia →
slot odrzucony; atrapa zwraca `podmiot = "ja"` dla „a na 3 semestrze?” w ramie MiBM → odrzucone.

**D12. Zasada pokrycia**: „Jakie mam zajęcia w tym semestrze?” → 0 wywołań; „Ile wynosi stypendium rektora w tym
semestrze?” → 1 wywołanie interpretera, droga `przepisy`, brak karty programu.

**D13. Transport stanu (API)**: `POST /api/pytanie` zwraca `stan`; drugie pytanie z samym `stan`, bez `historia`,
kontynuuje D1; stan z nieistniejącym `mk`, obcą nazwą encji albo inną wersją jest oczyszczany i nie powoduje błędu;
rozmowa otwarta z historii odtwarza stan.

**D14. Przyciski**: dla każdego stanu z D1–D8 każda sugestia i każdy przełącznik: napis ma co najmniej dwa wyrazy
albo jest pełną nazwą własną, nie zaczyna się małą literą i nie jest gołą nazwą slotu („semestr”); wykonanie akcji
daje odpowiedź (nie odmowę, nie dopytanie) bez wywołania modelu.

### 7.3. Testy własności i strażnik

- **Lepkość:** dla 30 wiadomości bez wzmianki `ja` i bez `inna_osoba` w ramie cudzej podmiot po turze się nie zmienia,
  także gdy interpreter zwraca błąd.
- **Delta:** dla każdej pary (rama, zmieniony slot) z tabeli 4.5 pozostałe sloty są równe poprzednim.
- **Odnośniki:** dla każdej karty w odpowiedziach D1–D9 `url` zawiera `C=` równe rokowi cyklu ramy.
- **Czas:** tury oznaczone „0 wywołań” mieszczą się w 0,3 s na serwerze.
- **Strażnik (`tests/test_straznik.py`), analiza AST:**
  - w `answering/assistant.py`, `answering/instant.py`, `answering/clarify.py` i `dialog/*` poza `lexicon.py`
    i `interpret.py` nie ma importu `re`, wywołań `re.*` ani porównań `in` / `startswith` / `split` na zmiennych
    `question`, `asked`, `utterance`, `text`;
  - funkcje z listy usunięć w 4.9 nie istnieją;
  - liczba wywołań `re.*` w pozostałych modułach warstwy rozumienia jest zapisana w `tests/data/straznik.json`
    (dziś 200) i może tylko maleć.

### 7.4. Bramki odbioru

| Pomiar | Wymagane |
|---|---|
| `pytest` | Wszystkie dotychczasowe (820) i nowe przechodzą |
| `evaluation rozmowy` (z Bielikiem) | 100% dialogów |
| `evaluation audyt` | 252 z 252 |
| `evaluation parafrazy` i `--kontrola` | 66 z 66 i 25 z 25 |
| `evaluation run --system odpowiedzi --split wszystkie` | Nie niżej niż dziś: trafne cytaty 72%, wymagane 90%, kluczowe 93%, zachowanie 99% |
| Pytania o przedmioty | 28 z 28 |
| Przeglądarka bez okna, komputer i telefon, jasny i ciemny | D1 w całości: przełącznik semestrów, pasek kontekstu, sugestie, znaczek karty pożyczonej; bez przewijania w poziomie |

## 8. Kolejność wdrożenia

Każdy etap kończy się zielonym `pytest`. Etapy 1–3 nie zmieniają zachowania drogi prawnej.

| Etap | Zakres | Sprawdzenie |
|---|---|---|
| A | Filar 4 bez pobierania: odnośnik `C=`, kolumna `osoby_cykl`, `borrowed`, zastrzeżenie w odpowiedzi, pobranie pojedynczej karty w locie | `test_karty_rocznikow.py`, D2 |
| B | `dialog/state.py`, `memory.py`, transport `stan` w API i aplikacji; stan zapisywany, jeszcze nieużywany | `test_stan.py`, D13 |
| C | `lexicon.py` z YAML (przeniesienie wzorców encji), `intents.py`, `resolver.py` bez modelu; `ask` używa resolvera dla dróg `dane` i `narzedzie`, stary łańcuch zostaje jako droga zapasowa | D1, D3, D4, D8, D12 |
| D | Akcje przycisków, przełączniki, sugestie, nawiązania, pasek kontekstu | D14, przeglądarka |
| E | `interpret.py` zamiast `standalone` i `canonical`; wiersz kontekstu dla drogi prawnej | D5, D9, D10, D11; ewaluacja 142 |
| F | Usunięcie starego łańcucha i funkcji z listy 4.9; strażnik | `test_straznik.py`; audyt 252, parafrazy |
| G | Dociągnięcie kart WMiFS i WEiI, `buduj`, raport | Raport w `reports/studia.md` |
| H | `evaluation rozmowy` z Bielikiem, `PLAN.md`, `README.md`, przebudowa kontenerów | Bramki z 7.4 |

Zasady dla wykonawcy:

- Bez commitów bez zgody użytkownika; sekrety tylko w `.env`; `data/historia.sqlite*` nie jest czytana ani commitowana.
- Nigdy dwa procesy modeli naraz: przed ewaluacją zatrzymać `prz-asystent-dev-app-1`.
- Pobieranie z KRK tylko klientem `KrkClient` (nagłówek przeglądarki, przerwa 1,5–4 s, wznawialne).
- Główne polecenie systemowe drogi prawnej, `checks.py` (poza kontrolą z 5.1) i wyszukiwanie zostają bez zmian.
- Scenariusze audytu, które dziś przekazują kontekst tekstem w nawiasie, przechodzą na `state` i `action`;
  oczekiwane wyniki się nie zmieniają.

## 9. Ryzyka

| Ryzyko | Ograniczenie |
|---|---|
| Leksykon zbyt wąski: więcej tur idzie do modelu i trwa 1–3 s | Z3: to tylko wolniej, nie błędnie. Raport `evaluation rozmowy` podaje udział tur bez modelu; cel 70% tur o danych |
| Leksykon zbyt pewny: błędna odpowiedź bez modelu | Z2 (pełne pokrycie); w audycie z Bielikiem porównanie wyniku leksykonu z deltą modelu dla tych samych wiadomości, wymagana zgodność |
| Bielik myli pola delty | Schemat płaski z wyliczeniami, `guard`, droga awaryjna na zachowanym stanie |
| Regresja 252 scenariuszy przy przebudowie `ask` | Etap C zostawia stary łańcuch jako drogę zapasową; usunięcie dopiero w etapie F |
| Stan od klienta zmanipulowany | `rehydrate`: tylko klucze sprawdzone w magazynie; nazwy odtwarzane po stronie serwera |
| Reguła S5 (słabe „ja”) przełączy na siebie wbrew intencji | Zmiana nazwana w tekście, przycisk powrotu do poprzedniej ramy |
| KRK niedostępny przy pobieraniu w locie | Limit 4 s, odpowiedź z zastrzeżeniem |

## 10. Decyzje (zatwierdzone 10.11.2026 — wdrożenie w części 11)

1. **Semestr domyślny dla cudzych studiów:** przyjęto 1. semestr z przełącznikiem (zgodnie z opisem w zadaniu).
   Alternatywa: najniższy semestr trwający w bieżącym semestrze kalendarzowym.
2. **Reguła S5:** słabe „ja” (np. „a jakie egzaminy zdaję?”) przełącza na własne studia. Alternatywa: tylko mocne
   sygnały i przyciski.
3. **Zakres dociągnięcia kart:** WMiFS i WEiI (ok. 1 h 20 min dla trzech roczników). Pozostałe wydziały, w tym
   WBMiL, wymagają osobnej zgody (ok. 7 h pobierania).
4. **Pauza 900 ms przed odpowiedzią z danych** (`INSTANT_PAUSE_MS`, dodana po wcześniejszym zgłoszeniu): zostaje bez
   zmian. Czas poniżej 0,3 s dotyczy serwera. Jeśli kontynuacje mają pojawiać się szybciej, pauzę można skrócić
   tylko dla tur z przełącznika.

## 11. Wdrożenie (10.11.2026)

Specyfikacja wdrożona w całości, z decyzjami zatwierdzonymi przez użytkownika i obsługą pytań łączonych.

### 11.1. Zatwierdzone decyzje — jak wdrożone

1. **Semestr domyślny dla cudzych studiów i obcego kierunku:** 1. semestr od razu (bez modelu i bez ogólnika
   o programie), pochodzenie slotu `domyslny`, zdanie „Nie wiem, na którym semestrze jest Twój współlokator, więc
   pokazuję 1. semestr. Inny wybierzesz przełącznikiem nad tabelą.” i przełącznik wszystkich semestrów planu.
2. **Powrót do profilu — wariant ostrożny:** reguły S5 (słabe „ja”) nie ma. Z rozmowy o innej osobie albo kierunku do
   profilu USOS wraca tylko wyraźny zwrot z `dialog/leksykon.yaml` (`ja_mocne`: „u mnie”, „wracając do mnie”, „na moim
   kierunku”, „moje studia” z odmianami) albo przycisk „Wróć do moich studiów” na pasku kontekstu. Słabe „ja” daje
   tylko regułę S6 (pytanie o przepisy w 1. osobie dostaje profil w tej jednej turze). Interpreter modelu nie może
   przełączyć na „ja” bez mocnego zwrotu (`interpret.guard`).
3. **Karty między rocznikami:** kolumna `karty.osoby_cykl`, `CardRow.borrowed` i `CardRow.link` (zawsze `C=` rocznika
   wiersza); migracja istniejącego magazynu (`store.ensure_schema`). Pytanie o jeden przedmiot (prowadzący,
   zaliczenie, literatura) i karta otwierana w aplikacji (`/api/przedmiot`) pobierają w locie stronę z `C=` rocznika,
   jeśli wiersz jest pożyczony (`Studia.card(..., people=True)`, limit 4 s), i zapisują ją jako kartę własną wraz
   z wierszami `prowadzacy`. Bez sieci — karta pożyczona z zastrzeżeniem w tekście, `pozyczona: true` w JSON
   i znaczek „dane z rocznika …” w aplikacji. Listy (semestr, karta osoby) mogą trafiać do kolejki w tle
   (`studia/dociaganie.py`, jeden wątek, przerwa 1,5–4 s, najwyżej 40 kart z pytania) — kolejka jest domyślnie
   wyłączona (`KRK_BACKFILL=true` ją włącza), bo pobierałaby hurtowo także wstrzymany dotąd WBMiL. W trakcie testu
   w przeglądarce i ewaluacji (z włączoną kolejką) pobranie w locie i kolejka dociągnęły 479 kart roczników, w tym
   79 kart WBMiL. Pobrane hurtowo: **WMiFS, 431 kart**
   (`karty-rocznikow`, klient `KrkClient` z przerwą 1,5–4 s); w 106 z nich osoby różnią się od karty pożyczonej.
   Informatyka kwantowa: 2025/2026 — dr Ryszard Stagraczyński, odnośnik `C=2025`; 2026/2027 — dr inż. Marcin
   Kowalik, `C=2026`. Polecenie dla pozostałych wydziałów (do uruchomienia w tle po commicie):
   `python -I -m prz_asystent.studia karty-rocznikow --wydzialy WEiI WMT WCh WBIŚiA WBMiL WZ --cykle 2025 2024 2023 2026`
   (ok. 11 tys. kart; liczby per wydział w `reports/studia.md`). Polecenie obejmuje WBMiL, którego pobieranie było
   dotąd wstrzymane.
4. **Pauza:** pytanie wpisane z klawiatury — jak dotąd 900 ms przed odpowiedzią z danych; kliknięcie przycisku
   z akcją (przełącznik semestru, rocznika, formy, specjalność, wariant, egzaminy, podpowiedź, powrót) — 0 ms
   i bez wpisywania tekstu (`ACTION_PAUSE_MS`). W przeglądarce bez okna kliknięcie przełącznika daje odpowiedź
   w ok. 0,11 s.
5. **Liczba semestrów w metryczce:** w całym magazynie niezgodne były 2 programy — Mechanika i budowa maszyn,
   WBMiL, II st., stacjonarne, cykle 2025/2026 i 2026/2027 (4 w metryczce, 3 w planie i 90 ECTS; semestr 4 pochodził
   z pominiętego bloku „Nowa grupa raportowa”). Poprawione w magazynie i w budowie (`budowa.fix_semesters`):
   metryczka z KRK dostaje liczbę semestrów siatki planu; liczba z uchwały Senatu (BIP) zostaje (urzędowa).
6. **Pytania łączone:** `lexicon.split_clauses` dzieli wiadomość na zdania z osobnymi pytaniami (spójnik przed słowem
   pytającym albo kolejne zdanie pytające; każda część musi być osobnym pytaniem — „Statystyka … i Analizy …”,
   „Inżynieria i analiza danych”, „Kto prowadzi i jak zaliczyć X?” nie są dzielone). Resolver rozumie każdą część
   osobno (kolejne zdania jako kontynuacja ramy), `Assistant._composite` składa odpowiedź: dwie części z danych —
   obie karty i oba akapity bez modelu (poniżej 0,3 s); część z danych i część o przepisy — karta i akapit z danych
   oraz odpowiedź drogi prawnej z podstawą prawną. Pole `czesci` w API.

### 11.2. Co powstało

- Pakiet `src/prz_asystent/dialog/`: `state.py` (stan, serializacja, `rehydrate`), `leksykon.yaml` i `lexicon.py`
  (jedyne miejsce czytania tekstu obok interpretera), `intents.py` (rejestr), `resolver.py`
  (`resolve_turn_intent_and_state`: podmiot, delta ramy, wiązanie odwołań, dopytania, przyciski), `interpret.py`
  (`TurnDelta`, polecenie, `guard`, `apply_delta`), `memory.py` (`remember`), `bridge.py` (nawiązania),
  `suggest.py` (przełączniki i podpowiedzi z akcjami), `render.py` (opisy ramy, pełne brzmienie pytania, blok
  kontekstu dla modelu, wiersz kontekstu dla drogi prawnej, pasek).
- `Assistant.ask(..., state=None, action=None)`: rozumienie tury przed wyborem drogi; `_answer` czyta decyzje
  z odczytu tury (`Reading`), a nie z tekstu; `_composite` (pytania łączone); `conversation` i `_replay` (stan
  z historii dla rozmów bez stanu). Usunięte funkcje z listy 4.9 i parametry `route`, `probe`.
- Karty dostają encje: `subject_cards(courses=…, intents=…)`, `teachers_card(people=…, term=…, programme=…)`,
  `fee_case(courses=…)`, `tools.answer(tool=…, semester=…, chosen=…)`. Dopasowanie po słowach zostaje w kartach dla
  nazwy podanej wprost.
- API: `stan` i `akcja` w pytaniu (limit 16 kB), w odpowiedzi `stan`, `przelaczniki`, `kontekst`, `zrozumienie`,
  `czesci`, akcje w `wybory` i `sugestie`, `pozycja` w tabeli programu, `pozyczona` i `osoby_cykl` na karcie
  przedmiotu. Aplikacja: pasek „Rozmawiamy o: …” z „Wróć do moich studiów”, przełączniki nad tabelą, kolumna „Lp.”,
  znaczek karty pożyczonej, stan przywracany przy otwarciu rozmowy z historii.
- Audyt 252 scenariuszy przekazuje stan i akcje (kliknięcie to akcja, także przełącznika); oczekiwania zgodne
  z decyzją 1 (zamiast dopytania o semestr innej osoby — 1. semestr i przełącznik).
- `evaluation rozmowy` (`reports/audyt-rozmow.md`), sekcja „Karty przedmiotów per rocznik” w `reports/studia.md`
  (generuje ją `karty-rocznikow` i `buduj`).

### 11.3. Odstępstwa i uwagi

- Wzorce kart (`answering/studies.py`, `people.py`, `subjects.py`, `faculty.py`, `fees.py`, `tools.py`) zostały — to
  rozpoznawanie encji ze słownika danych; potok odpowiedzi, szablony, dopytania i `dialog/` poza leksykonem
  i interpreterem nie mają ani jednego wywołania `re` (strażnik). Łączna liczba wywołań `re.*` w warstwie rozumienia:
  225 przed zmianą, 224 po niej (zapis w `tests/data/straznik.json`); część wzorców przeszła do leksykonu, a decyzje
  o przebiegu rozmowy przestały z nich korzystać.
- Kontynuacja pytania o przepisy bez modelu (testy, błąd modelu) dostaje pytanie z nawiązaniem do poprzedniego;
  z modelem — `pytanie_samodzielne`. Pytanie samodzielne od modelu, które zmienia tylko porównywane okresy nazwane
  przez osobę, jest odrzucane (`question.adds_topic`).
- Pierwsza tura: lematy kontynuacji z leksykonu („egzamin”, „płacę”) działają dopiero w trwającej rozmowie; pierwsze
  pytanie rozpoznają wzorce kart jak dotąd (bez regresji scenariuszy i parafraz).
- Odpowiedź na dopytanie o rocznik (droga prawna, opłata) zostaje pytaniem z dopiskiem w nawiasie jak dotąd; dopisek
  powstaje ze stanu (dopytanie w `pending`), a nie z reguły na tekście poprzedniego pytania.

### 11.4. Testy i bramki

| Pomiar | Wymagane | Wynik |
|---|---|---|
| `pytest` | wszystkie | **857 passed** (dawne testy dawnych reguł przepisane na zachowanie rozmowy; nowe: `test_rozmowa.py` — dialogi D1–D14, 3 pytania łączone, własności; `test_stan.py`, `test_karty_rocznikow.py`, `test_straznik.py`) |
| `evaluation rozmowy` (Bielik) | 100% | **13/13** dialogów; tury o dane bez modelu: 37 z 38 (97%), średnio 0,38 s |
| `evaluation audyt` | 252/252 | **252/252** (stan i akcje zamiast tekstu z przycisku) |
| `evaluation parafrazy` i `--kontrola` | 66/66 i 25/25 | **66/66** i **25/25** |
| `evaluation run --system odpowiedzi --split wszystkie` | nie niżej niż 72% / 90% / 93% / 99% | trafne cytaty **72%**, wymagane **90%**, kluczowe **93%**, zachowanie **99%** (top 10 94%, MRR 0,85, właściwa wersja 100%) |
| Pytania o przedmioty | 28/28 | zachowanie, karta i fragmenty kluczowe **100%**, zasady bez podstawy 0 |
| Przeglądarka bez okna | D1, komputer i telefon, jasny i ciemny | pasek kontekstu, przełącznik semestrów (1. zaznaczony), kliknięcie przełącznika i powrotu ok. 0,11 s, podpowiedzi, znaczek karty pożyczonej; bez przewijania w poziomie |

Przebieg doprowadzający do tych wyników ujawnił i poprawił: zdania z kontekstem („Zaczynam studia w tym roku.”)
dzielone jak pytania łączone; podmianę brzmienia pierwszego pytania o przepisy przez model; rocznik akademicki
z treści pytania o przepisy brany za cykl; intencję danych tylko od modelu bez potwierdzenia w danych (teraz: brak
karty z odpowiedzią — droga prawna w brzmieniu osoby, jak dawne sprawdzenie postaci kanonicznej); pomyłki modelu
(„prowadzący” zamiast „przedmioty osoby”, temat „SAP” jako nazwa przedmiotu — poprawiane w `interpret.apply_delta`).
