# Plan: model rozumie, kod wykonuje, redaktor mówi

Data: 10.11.2026. Stan kodu: commit `75b24bf` (plus niezacommitowana poprawka `pyproject.toml` i `tests/test_pakiet.py`).
Dokument jest specyfikacją dla modelu wykonawczego. Diagnoza powstała bez zmian w kodzie i bez wywołań Bielika:
odtworzenie rozmowy atrapą, dziennik `data/logs/zapytania-2026-11.jsonl`, zapisane odpowiedzi modelu z `data/cache/llm`
i zapytania do `data/studia.sqlite`.

## 0. Streszczenie

Bielik zrozumiał każdą z pięciu wiadomości zgłoszonej rozmowy. Odpowiedzi były złe, bo kod nie umiał tego zrozumienia
przyjąć: model ma do wypełnienia płaski formularz z jedną intencją i bez miejsca na „rok wcześniej” albo drugą prośbę,
a to, co się w formularzu nie mieści, kod zgaduje gałęziami `if`.

Docelowy układ:

1. **Rozumienie** — jedno wywołanie Bielika zwraca pełne przeformułowanie wiadomości i listę zadań (do trzech), każde
   z własnym zakresem i wzmiankami zapisanymi tak, jak napisała je osoba.
2. **Ugruntowanie** — kod łączy wzmianki z encjami magazynu (odpornie na literówki), rozwiązuje zakres i czas. Nie
   znalazł — mówi to i podaje najbliższe trafienia. Nigdy nie podstawia encji z poprzedniej tury.
3. **Wykonanie** — typowane operacje na `studia.sqlite` i dotychczasowa droga prawna, bez czytania tekstu.
4. **Redakcja** — kompozytor składa odpowiedź z faktów wszystkich zadań; narrator (Bielik) nadaje jej naturalne
   brzmienie tam, gdzie szablon nie wystarcza, pod kontrolą wierności faktom.
5. **Szybki pas** — przyciski i wiadomości o kształcie już zrozumianym przez model (pamięć szkieletów) nie wywołują
   modelu. Dzisiejszy leksykon i resolver z heurystykami znikają.

## 1. Diagnoza

### 1.1. Zgłoszona rozmowa: co zwrócił model, co zrobił kod

Profil: Inżynieria i analiza danych, II st., stacjonarne, WMiFS, 2025/2026. Kolumna „Model” to dosłowne odpowiedzi
Bielika z pamięci podręcznej z 10.11, godz. 23:27–23:29.

| Tura | Wiadomość | Model | Kod | Skutek |
|---|---|---|---|---|
| 1 | cześć | `intencja: rozmowa` | Jeden stały tekst dla każdej „rozmowy”, napisany pod „dzięki” | „Proszę bardzo. Pytaj dalej” na powitanie |
| 2 | potrzebuje wniosku o IOS | nie pytany | Karta dobra; tytuł w bazie pochodzi z nazwy pliku, szablon dokleja format | „Podanie o indywidualna organizacje studiow pdf (pdf)” |
| 3 | a kto prowadzi pracownię problemową 2? | nie pytany | Poprawnie, 54 ms | — |
| 4 | a w tamtym roku | `intencja: przedmiot`, `przedmiot_nazwa: "Pracownia problemowa II"`, `temat: "tamtym roku"` | Schemat nie ma pola na rok, więc model wcisnął go w `temat`, a kod `temat` pominął. Leksykon odczytał „tamtym” jako „semestr −1”. Bez danych kod przeszedł na drogę prawną | Odmowa z opisem zakresu regulaminów, 9,5 s na serwerze |
| 5 | a kto prowadzi sztuczną inteligęcję na moim wydziale ale na studiach inżynierskich, dodatkowo daj mi wniosek o IOS | 1. próba: `intencja: przepisy` i bezbłędne `pytanie_samodzielne` („Kto prowadzi przedmiot Sztuczna inteligencja na studiach inżynierskich na moim wydziale i jaki wniosek złożyć o indywidualną organizację studiów?”). 2. próba: `intencja: prowadzacy`, `osoba_nazwisko: "sztuczna inteligencja"`, `temat: "wniosek o IOS"` | Jedna intencja na dwie prośby. Łatka „prowadzący z osobą bez przedmiotu to przedmioty osoby” i „brak osoby — osoba z poprzedniej tury” | 18 przedmiotów dr. Paszkiewicza; wniosek pominięty |

W turze 5 kontrola pokrycia uznała za niezrozumiany tylko wyraz „dodatkowo”. „Sztuczną inteligęcję” zaliczyła jako
wyjaśnioną po pięcioliterowych przedrostkach, a „na moim wydziale” i „inżynierskich” jako wyjaśnione przez wzorzec, który
nic z nimi nie robi. Podział na zdania nie zadziałał, bo po „dodatkowo” wymaga słowa pytającego, a stoi tam „daj”.

Dane do poprawnych odpowiedzi są w magazynie:

- Tura 4: II stopień tego kierunku ma tylko cykle 2025/2026 i 2026/2027. Rocznik osoby jest pierwszy, więc rok
  wcześniej przedmiotu nie prowadzono. W 2026/2027 koordynatorem też jest dr inż. Andrzej Paszkiewicz.
- Tura 5: na WMiFS, I stopień, sztuczna inteligencja jest na dwóch kierunkach. Inżynieria i analiza danych:
  „Wprowadzenie do sztucznej inteligencji”, 5. semestr, koordynator dr inż. Marcin Kowalik (od rocznika 2026/2027
  „Elementy sztucznej inteligencji”). Inżynieria w medycynie: „Sztuczna inteligencja w zastosowaniach biomedycznych”,
  5. semestr (roczniki 2023/2024 i 2024/2025).
- Tura 2: 81 z 319 tytułów formularzy wygląda jak nazwa pliku (WZ 26, WMiFS 24, WMT 9, WEiI 7, WBMiL 6, WCh 5,
  WBIŚiA 4).

### 1.2. Przyczyny

- **P1. Styk modelu z kodem gubi zrozumienie.** `TurnDelta` to 17 płaskich pól z jedną intencją. Nie ma listy zadań,
  przesunięcia roku ani zakresu „mój wydział, inny stopień”. Model rozumie więcej, niż może zapisać.
- **P2. „Pełne pokrycie” przecieka.** 227 wypełniaczy (w tym „daj”, „pokaż”, „mogę”), dopasowanie przedmiotów po
  przedrostkach, wzorce, które „wyjaśniają” wyraz bez skutku w rozumieniu. Kod jest pewny tam, gdzie nie rozumie.
- **P3. Ciche podstawianie.** Brak argumentu po nieudanym dopasowaniu jest traktowany jak elipsa: kod bierze przedmiot
  albo osobę z poprzedniej tury.
- **P4. Las przeniósł się z wyrażeń regularnych do gałęzi.** `resolver._resolve`: 225 wierszy, złożoność
  cyklomatyczna 153, 39 warunków na nazwie intencji. `assistant._answer`: 462 wiersze, złożoność 242.
  `interpret.apply_delta`: 47. Każda poprawka z ostatniej sesji była kolejną gałęzią.
- **P5. Tekst odpowiedzi nie zna prośby.** Stałe napisy, tytuły prosto z bazy, jedna formułka na każdą rozmowę
  towarzyską, odmowa regulaminowa jako wyjście awaryjne także w rozmowie o planie.
- **P6. Pomiary mierzyły to, pod co strojono.** 252/252, 66/66 i 25/25 przy 2 dobrych turach z 5 w prawdziwej
  rozmowie. W zestawach nie ma literówek, czasu względnego, prośby łączonej w trybie rozkazującym ani powitania.

### 1.3. Liczby do projektu

| Pomiar | Wartość |
|---|---|
| Wywołanie rozumienia dziś (`TurnDelta`) | mediana 2374 tokeny wejścia, 65 wyjścia |
| Czas analizy z modelem (dziennik, 120 tur) | mediana 2,9 s, p90 4,8 s |
| Czas odpowiedzi pisanej przez model (133 tury) | mediana 8,2 s, p90 17,2 s |
| Prototyp łączenia wzmianki z nazwą (trigramy, 3635 nazw przedmiotów) | 1–3 ms; „sztuczną inteligęcję”, „analiza matmatyczna”, „statystyke wielowymiarowom”, „sieci komp”, „Paszkiewcz” trafiają |
| Zagnieżdżona lista w schemacie JSON | działa (`Draft.przepisy`); dostawca wymaga rozwiniętych `$ref`, co `llm.json_schema` już robi |

## 2. Zasady

Każda ma test w części 9.

- **A1. Model rozumie, kod wykonuje.** Znaczenie wiadomości ustala model albo pamięć jego wcześniejszych rozstrzygnięć.
  Kod nie zgaduje intencji z tekstu.
- **A2. Model pisze to, co powiedziała osoba, nie to, co jest w bazie.** Wzmianki („sztuczną inteligęcję”) łączy
  z encjami kod.
- **A3. Zero cichego podstawiania.** Wzmianka, której nie da się połączyć, daje wynik „nie znaleziono” z najbliższymi
  trafieniami. Encja z rozmowy wchodzi tylko wtedy, gdy model wskazał odwołanie (`to_samo`, `numery`).
- **A4. Każda prośba jest załatwiona albo nazwana.** Odpowiedź odnosi się do każdego zadania z listy.
- **A5. Odmowa regulaminowa tylko dla pytań o przepisy.** W rozmowie o danych brak zrozumienia kończy się pytaniem
  doprecyzowującym.
- **A6. Fakty tylko z kodu.** Narrator dostaje fakty i nie może dodać liczby, nazwiska, nazwy ani zasady.
- **A7. Orkiestrator bez gałęzi na nazwach operacji.** Różnice między operacjami są w rejestrze.
- **A8. Nowe sformułowanie to dane, nie kod.** Przykład do polecenia albo wpis w pamięci szkieletów, nigdy `if`.
- **A9. Droga prawna bez zmian.** Główne polecenie, wyszukiwanie i kontrole zostają bajt w bajt.

## 3. Przebieg tury

```
akcja przycisku ──────────────────────────────┐
tekst ─► szybki pas (pamięć szkieletów) ──────┤
   └─► rozumienie (Bielik, 1 wywołanie) ──────┴─► Zrozumienie
Zrozumienie ─► ugruntowanie (linker, zakres, czas) ─► Plan (zadania z identyfikatorami)
Plan ─► wykonanie (operacje; „przepisy” → dotychczasowa droga prawna) ─► Wyniki
Wyniki ─► kompozytor (tekst bazowy) ─► [narrator + kontrola wierności] ─► odpowiedź, karty, przyciski
Wyniki ─► pamięć rozmowy (ConversationState)
```

Plik `dialog/tura.py`:

```python
def obsluz(stan, wiadomosc, akcja, profil, dzien, zasoby) -> Odpowiedz:
    if akcja:
        plan = plan_z_akcji(stan, akcja)                         # jak dziś, bez modelu
    else:
        zroz = pamiec.znajdz(wiadomosc, stan, zasoby.linker)     # szybki pas
        if zroz is None:
            zroz = rozumienie.zrozum(zasoby.llm, stan, wiadomosc, profil, dzien)   # None po błędzie
        if zroz is None:
            return redakcja.nie_zrozumialem(stan)                # A5: pytanie i przyciski, stan bez zmian
        plan = ugruntuj(zroz, stan, profil, dzien, zasoby)
    wyniki = [REJESTR[z.co].wykonaj(z, zasoby) for z in plan.zadania]   # A7
    tekst = redakcja.odpowiedz(plan, wyniki, stan, zasoby)       # kompozytor, potem narrator
    return Odpowiedz(tekst, wyniki, pamiec_rozmowy.zapisz(stan, plan, wyniki))
```

Zostaje z obecnego kodu: `ConversationState` z transportem i `rehydrate`, akcje przycisków, przełączniki, pasek
kontekstu, budowanie kart (`program_card`, `subject_cards`, `teachers_card`, `forms_card`, narzędzia), karty per
rocznik, cała droga prawna.

## 4. Rozumienie

### 4.1. Schemat

Plik `dialog/rozumienie.py`. Jeden poziom zagnieżdżenia. `rozumiem` jest pierwszym polem: model najpierw pisze pełne
zdanie (to robi najlepiej, patrz tura 5), potem je strukturyzuje.

```python
Operacja = Literal["plan", "egzaminy", "program", "przedmiot", "kto_prowadzi", "zajecia_osoby", "konsultacje",
                   "formularz", "oplata", "kalkulator", "zagadnienia", "gdzie_temat", "specjalnosci", "przepisy"]

class Zadanie(BaseModel):
    co: Operacja
    przedmiot: str | None = None      # dosłownie z wiadomości, z literówką
    osoba: str | None = None          # nazwisko albo „dr Kowalik”
    numery: list[int] = []            # pozycje z listy „Pokazane”
    to_samo: bool = False             # „go”, „ten”, „a w tamtym roku” — ta sama encja co ostatnio
    aspekt: Literal["zaliczenie", "literatura", "tresci", "wymagania", "ects"] | None = None
    temat: str | None = None          # sprawa formularza, temat treści kształcenia
    # zakres: tylko to, co mówi wiadomość; null = jak dotąd w rozmowie
    czyje: Literal["bez_zmian", "moje", "inna_osoba", "kierunek"] = "bez_zmian"
    kto: str | None = None            # „współlokator”
    kierunek: str | None = None
    wydzial: str | None = None        # skrót albo „mój”
    stopien: Literal["I", "II", "jednolite"] | None = None
    forma: Literal["stacjonarne", "niestacjonarne"] | None = None
    rocznik: str | None = None        # „2024/2025”
    rok: int | None = None            # przesunięcie roku akademickiego: „w tamtym roku” −1, „dwa lata temu” −2
    semestr: int | None = None
    semestr_zmiana: int | None = None # „w kolejnym semestrze” +1
    okres: Literal["teraz", "zimowy", "letni", "caly"] | None = None
    pytanie: str | None = None        # tylko „przepisy”: pełne pytanie zrozumiałe bez rozmowy

class Zrozumienie(BaseModel):
    rozumiem: str                     # pełne przeformułowanie z rozwiązanymi odniesieniami
    akt: Literal["prosba", "powitanie", "podziekowanie", "korekta", "o_asystencie", "niejasne"]
    zadania: list[Zadanie] = Field(default_factory=list, max_length=3)
```

Oczekiwane wyniki dla zgłoszonej rozmowy (wchodzą do przykładów i testów):

```
„a w tamtym roku”  →  rozumiem: „Kto prowadził Pracownię problemową II rok wcześniej?”
                      zadania: [{co: kto_prowadzi, to_samo: true, rok: -1}]
„a kto prowadzi sztuczną inteligęcję na moim wydziale ale na studiach inżynierskich, dodatkowo daj mi wniosek o IOS”
                   →  zadania: [{co: kto_prowadzi, przedmiot: "sztuczną inteligęcję", wydzial: "mój", stopien: "I"},
                                {co: formularz, temat: "IOS"}]
```

### 4.2. Wiadomość dla modelu

Polecenie systemowe jest stałe (pamięć kontekstu llama.cpp obejmie je w całości): rola, spis danych, 14 operacji po
jednym zdaniu, zasady, 16 przykładów. Zasady:

1. Najpierw `rozumiem`: jedno pełne zdanie z rozwiązanymi „go”, „tam”, „w tamtym roku”.
2. Każda prośba to osobne zadanie, także w trybie rozkazującym („daj”, „pokaż”, „dodatkowo”).
3. Wzmianki przepisuj dosłownie. Nie poprawiaj i nie zamieniaj na nazwy z kontekstu.
4. Zakres wypełniaj tylko tym, co mówi nowa wiadomość. Nie przepisuj konta ani rozmowy.
5. Odwołanie do pokazanej listy to `numery`; do ostatniej encji — `to_samo`.
6. Czas względny to liczby (`rok`, `semestr_zmiana`), nie tekst.
7. Zasady, prawa, terminy, stypendia, opłaty inne niż za powtarzanie to „przepisy” z polem `pytanie`.
8. Powitanie, podziękowanie, „nie o to mi chodziło”, pytanie o asystenta: `akt` bez zadań.

Przykłady obowiązkowe: pięć tur ze zgłoszenia, współlokator z MiBM, „a na 3?”, „nie, jednak zaoczne”, „te dwa
pierwsze”, plan z przepisem w jednym zdaniu, trzy prośby naraz, „dwa lata temu”, pytanie prawne z rocznikiem,
„kim jesteś?”, wiadomość niejasna, temat spoza programu („coś o SAP”).

Blok kontekstu (wiadomość użytkownika do modelu), zwięzły i z danych, nie z tekstu odpowiedzi:

```
Dziś: 10.11.2026, semestr zimowy 2026/2027.
Konto: Inżynieria i analiza danych, II st., stacjonarne, WMiFS, rocznik 2025/2026, 2. semestr.
Rozmowa dotyczy: własnych studiów.
Ostatnio: przedmiot „Pracownia problemowa II” (koordynator dr inż. Andrzej Paszkiewicz).
Pokazane: (brak listy)
Poprzednio: U: potrzebuje wniosku o IOS → formularz (IOS)
            U: a kto prowadzi pracownię problemową 2? → kto_prowadzi (Pracownia problemowa II)
Wiadomość: a w tamtym roku
```

Limity: `max_tokens` 300, termin 6 s, temperatura 0. Błąd albo przekroczenie czasu: `None` (zasada A5).

## 5. Ugruntowanie

### 5.1. Linker encji

Plik `dialog/linker.py`. Indeks w pamięci budowany przy starcie z magazynu (pomiar: 45 ms dla przedmiotów i osób).

```python
@dataclass(frozen=True)
class Trafienie:
    rodzaj: str        # przedmiot | osoba | kierunek | wydzial | sprawa | specjalnosc
    klucz: str         # jak w ConversationState
    nazwa: str
    pokrycie: float    # jaka część wzmianki jest w nazwie
    scislosc: float    # jaka część nazwy jest we wzmiance

class Linker:
    def przedmioty(self, wzmianka: str, zakres: ZakresSzukania) -> Dopasowanie: ...
    def osoby(self, wzmianka: str) -> Dopasowanie: ...
    def kierunki(self, wzmianka: str) -> Dopasowanie: ...
    def sprawy(self, wzmianka: str) -> Dopasowanie: ...
    def wzmianki_dokladne(self, tekst: str) -> list[tuple[str, Trafienie]]: ...   # dla pamięci szkieletów (6.2)

Dopasowanie = Pewne(trafienia) | Kilka(kandydaci) | Brak(najblizsze)
```

- Normalizacja: małe litery, bez znaków diakrytycznych, wyrazy bez końcówek, liczby rzymskie jako arabskie. Miara:
  trigramy znaków. Synonimy potoczne („bazki”, „AiSD”) z istniejącego słownika jako dane.
- Numer części rozstrzyga: „pracownia problemowa 2” nie trafia w „Pracownia problemowa I”.
- Osoby: najpierw dzisiejsze `osoby.same_surname` z zawężaniem imieniem i tytułem, potem trigramy dla literówek.
- Kolejność szukania przedmiotu: pokazane listy, program z ramy, zakres z wiadomości (wydział, stopień), cały magazyn
  z oznaczeniem „poza zakresem”.
- Progi startowe: `Pewne` przy pokryciu ≥ 0,80 i jednej nazwie bazowej; `Brak` poniżej 0,55; reszta `Kilka`. Progi
  stroi się na zbiorze strojenia, nie na kontrolnym.
- Kilka trafień w różnych programach zakresu: do 4 — odpowiedź o wszystkich, pogrupowana (tura 5); więcej — dopytanie
  z przyciskami.

### 5.2. Zakres

Rama rozmowy zostaje jak dziś. Dochodzi **zakres szukania** zadania: wydział i stopień bez wskazanego programu.

| Wiadomość mówi | Operacje o programie (plan, egzaminy, program) | Operacje o encji (kto_prowadzi, przedmiot, konsultacje) |
|---|---|---|
| nic | rama rozmowy | rama rozmowy |
| inny stopień albo forma | ten sam kierunek w tym wariancie; brak wariantu — dopytanie | zakres szukania: wydział z ramy i podany stopień |
| „mój wydział” | — | zakres szukania: wydział z profilu |
| inny kierunek | nowa rama (reguły delty bez zmian) | program tego kierunku |
| `czyje: moje` | rama z profilu | rama z profilu |
| `czyje: inna_osoba` | nowa rama, profil wyłączony | jak obok |

- Powrót do profilu z rozmowy o kimś innym: tylko `czyje: moje` potwierdzone zwrotem z listy mocnych zwrotów (decyzja
  z poprzedniego planu) albo przycisk.
- Wartość slotu od modelu sprzeczna z ramą i nieobecna w wiadomości ani w `rozumiem` jest odrzucana.
- Rama po turze: zakres pierwszego zadania o danych. Encje wszystkich zadań trafiają do pamięci.

### 5.3. Czas

Plik `dialog/czas.py`: rok akademicki dnia, semestr rocznika w roku, **edycja przedmiotu** (przedmiot i rocznik dają
rok akademicki i porę zajęć).

| `rok: -1` przy operacji | Znaczenie |
|---|---|
| plan, egzaminy własnych studiów | ten sam rocznik, semestr o 2 niższy; poniżej 1 — „rok temu nie było Cię jeszcze na tych studiach” |
| kto_prowadzi, przedmiot, konsultacje | poprzednia edycja: ten sam przedmiot w roczniku o 1 starszym |
| zajecia_osoby | semestry roku akademickiego o 1 wcześniejszego |
| przepisy | zostaje w `pytanie`; dzień stanu prawnego ustala analiza pytania jak dziś |

- Brak edycji: wynik `brak` z powodem („pierwszy rocznik tych studiów to 2025/2026”) i dostępnymi rocznikami.
- Edycja poza własnym programem: rocznik, który w bieżącym roku akademickim jest na semestrze przedmiotu
  (`cohort_on_semester`).
- Przyjęte znaczenie jest nazwane w tekście i ma przycisk drugiej interpretacji.

### 5.4. Wynik ugruntowania

```python
@dataclass
class ZadanieU:
    co: str
    rama: Frame; zakres_szukania: ZakresSzukania | None
    przedmioty: Dopasowanie | None; osoby: Dopasowanie | None; sprawy: Dopasowanie | None
    aspekt: str | None; temat: str | None; okres: str | None
    zalozenia: list[Zalozenie]        # slot, wartość, powód, akcja zmiany
    pytanie: str | None
```

Brak wymaganego argumentu bez odwołania to dopytanie o ten argument, nie zgadywanie. Zadanie o danych w pierwszej
turze bez żadnej wzmianki i bez wyniku przechodzi na drogę prawną z pytaniem w brzmieniu osoby (dzisiejsza reguła).

## 6. Wykonanie i szybki pas

### 6.1. Operacje

Plik `dialog/operacje.py`. Rejestr zamiast gałęzi:

```python
@dataclass
class Wynik:
    status: Literal["ok", "brak", "dopytanie"]
    karty: Karty                      # program | subjects | teachers | forms | topics | tool | fee
    fakty: list[Fakt]                 # (rodzaj, etykieta, wartość) — jedyne źródło treści dla redakcji
    zalozenia: list[Zalozenie]
    brak: BrakInfo | None             # czego nie znaleziono, najbliższe trafienia
    przyciski: list[Choice]
    tekst_modelu: bool = False        # „przepisy” i opis sekcji karty: tekst z dotychczasowej drogi z kontrolami

REJESTR: dict[str, Operacja]          # nazwa → wymaga, wykonaj(ZadanieU, zasoby) -> Wynik
```

- Operacje wołają istniejące funkcje kart z argumentami typowanymi. Dopasowanie po tekście w kartach przestaje być
  wołane z rozmowy.
- Nowe: `kto_prowadzi` i `przedmiot` dla kilku trafień w zakresie szukania (tabela per kierunek), edycje z 5.3.
- `przepisy`: dotychczasowy potok z `Zadanie.pytanie`. W pierwszej turze pytanie zostaje w brzmieniu osoby, a analiza
  startuje równolegle z rozumieniem — zapytania ewaluacji 142 pytań się nie zmieniają.
- Opis sekcji karty przedmiotu („jak zaliczyć…”) zostaje na dzisiejszej drodze z modelem i kontrolami.
- `assistant._answer` rozpada się na `answering/prawo.py` (potok prawny przeniesiony bez zmian treści) i operacje.

### 6.2. Szybki pas: pamięć szkieletów

Plik `dialog/pamiec.py`, dane `dialog/szkielety.jsonl`.

- Szkielet: wiadomość po normalizacji, w której wzmianki połączone przez linker **dokładnie** zastąpiono typami
  (`kto prowadzi {przedmiot}`, `a na {n}`), plus klasa kontekstu (podmiot, rodzaj ostatniej operacji, czy trwa
  dopytanie).
- Trafienie wymaga równości całego szkieletu. Nie ma dopasowań częściowych, więc pamięć nie może być „pewna” tam,
  gdzie model nie widział takiego zdania.
- Wpisy powstają tylko poza produkcją: `evaluation rozumienie --szkielety` zapisuje szkielety przypadków, w których
  Bielik dał oczekiwany wynik. Plik jest w repozytorium i podlega przeglądowi.
- Produkcja zapisuje nietrafione wiadomości z wynikiem modelu do `data/logs/rozumienie-*.jsonl`. Polecenie
  `evaluation szkielety --z-dziennika` proponuje nowe wpisy do ręcznego przyjęcia.
- Powitania i podziękowania są zwykłymi wpisami pamięci.

## 7. Redakcja

Pliki `dialog/redakcja.py` i `dialog/jezyk.py` (liczebniki, odmiana „przedmiot”, skróty stopni, nazwy formatów).

### 7.1. Kompozytor

- Jedna część tekstu na każdy wynik, w kolejności zadań, ze spójnikiem („A wniosek o IOS…”). Pierwsze zdanie
  odpowiada wprost.
- Szablony per operacja i status (`ok`, `brak`, `dopytanie`), po 2–3 warianty wybierane numerem tury.
- `brak` mówi, czego szukano i co jest najbliżej: „Nie znalazłem przedmiotu „…” na …. Najbliższe: …”.
- Założenie jest nazwane raz i ma przycisk zmiany.
- Akty rozmowy: powitanie z danymi konta („Cześć! Jesteś na 2. semestrze Inżynierii i analizy danych…”) i trzema
  przyciskami; podziękowanie; „o asystencie” — co umie; `korekta` — cofnięcie stanu do migawki sprzed ostatniej tury
  (`ConversationState.poprzedni`, wersja stanu 2) i pytanie, o co chodziło; `niejasne` — pytanie doprecyzowujące
  z przyciskami z kontekstu.
- Zakaz w tekście: nazwy plików, podkreślniki, format powtórzony po tytule, nazwy pól.

### 7.2. Tytuły formularzy

Jednorazowo, poza produkcją: Bielik odtwarza polskie brzmienie 81 tytułów wyglądających jak nazwy plików; wynik trafia
do `corpus/formularze-tytuly.yaml` po przeglądzie różnic i jest nakładany przy `buduj` (kolumna
`formularze.tytul_wyswietlany`). Bez wpisu: nazwa sprawy z `wydzialy.yaml` z rodzajem pisma.

### 7.3. Narrator

- Wejście: wiadomość, `rozumiem`, fakty, założenia, braki, propozycje. Wyjście: zwykły tekst, do 5 zdań.
- Polecenie: pisz jak doradca akademicki, na „Ty”, w formach neutralnych płciowo; wyłącznie z faktów; list nie
  przepisuj (są na kartach); o braku mów wprost.
- Kontrola wierności: liczby, nazwiska, nazwy własne i tytuły w cudzysłowie muszą pochodzić z faktów; każda część
  prośby ma w tekście swój fakt kluczowy; długość do 700 znaków. Niezgodność albo 4 s bez wyniku: tekst kompozytora.
- Karty wychodzą do aplikacji przed narracją (zdarzenie `karty`), tekst pojawia się po kontroli.
- Narrator nie dotyka tekstu drogi prawnej: przy prośbie łączonej część z danych jest akapitem obok odpowiedzi
  z cytatami.
- Tryb `NARRATOR=auto` (zalecany): bez narratora tylko wtedy, gdy tura przeszła szybkim pasem, ma jedno zadanie
  i status `ok`.

## 8. Budżet

| Tura | Wywołania modelu | Tokeny (wejście / wyjście) | Czas przy API |
|---|---|---|---|
| Przycisk, trafienie pamięci | 0 | 0 | poniżej 0,3 s |
| Dane przez rozumienie | 1 + narrator | ok. 1500 / 80 i ok. 700 / 100 | karty ok. 1,5–2,5 s, tekst ok. 3–5 s |
| Przepisy, pierwsza tura | jak dziś + rozumienie równolegle | + ok. 1500 / 80 | jak dziś |

Koszt tury z dwoma wywołaniami: ok. 0,001 USD. Czasy są szacunkiem z dziennika (analiza: mediana 2,9 s przy 2374
tokenach wejścia) i wymagają pomiaru. Na serwerze z lokalnym modelem krótkie wyjście (do 100 tokenów) jest
warunkiem; pomiar należy do Etapu 10.

## 9. Testy i bramki

### 9.1. Zbiór rozumienia

`eval/rozumienie.yaml`, co najmniej 300 przypadków (kontekst, wiadomość, oczekiwany plan po ugruntowaniu). Część
kontrolna (30%) powstaje przed strojeniem polecenia i nie służy do strojenia.

| Kategoria | Przykłady | Min. |
|---|---|---|
| Zgłoszona rozmowa i warianty | 5 tur z części 1.1 | 15 |
| Literówki i brak polskich znaków | generator zaburzeń na wzmiankach, stałe ziarno | 50 |
| Czas względny | „w tamtym roku”, „dwa lata temu”, „w kolejnym semestrze” | 30 |
| Zmiana parametru w locie | „ale na inżynierskich”, „a na zaocznych?”, „a na WMT?” | 30 |
| Prośby łączone | 2–3 zadania, tryb rozkazujący, dane z przepisem | 40 |
| Odwołania | zaimki, pozycje, „te dwa” | 30 |
| Akty rozmowy | powitanie, podziękowanie, korekta, pytanie o asystenta | 25 |
| Nieznane encje | przedmiot i osoba spoza magazynu | 25 |
| Dotychczasowe | parafrazy 66 + 25, tury audytu | reszta |

- `evaluation rozumienie` (z Bielikiem): zgodność planu, raport `reports/ewaluacja-rozumienia.md`.
- pytest nie woła modelu: oczekiwane `Zrozumienie` ze zbioru zastępuje model. Scenariusze audytu i dawne testy
  dostają taśmę `tests/data/tasmy/rozumienie.jsonl` nagraną z Bielikiem (`evaluation nagraj`); brak wpisu to błąd
  testu z instrukcją nagrania.

### 9.2. Testy zasad

- **A3:** po rozmowie z osobą i przedmiotem w pamięci 200 wiadomości z wymyśloną nazwą; w odpowiedzi nie ma karty ani
  nazwy encji z pamięci.
- **A4:** dla każdej prośby łączonej każdy wynik ma swój fragment tekstu albo kartę.
- **A5:** w rozmowie o danych żadna wiadomość z kategorii czasu, odwołań i aktów nie kończy się odmową regulaminową.
- **A6:** narrator z atrapą dopisującą liczbę albo nazwisko jest odrzucany.
- **A7 i A8 (strażnik AST):** w `dialog/tura.py` brak porównań z nazwami operacji; złożoność cyklomatyczna każdej
  funkcji w `dialog/` do 25; brak `re` poza `linker.py`, `jezyk.py` i kontrolą wierności; liczba wywołań `re.*`
  w warstwie rozumienia spada z 224 o co najmniej 40%.
- **Styl:** odpowiedzi bez nazw plików, z polskimi znakami w tytułach, pierwsze zdanie odpowiada na pierwsze zadanie.

### 9.3. Rozmowa zgłoszona jako test odbioru

| Tura | Wymagane |
|---|---|
| 1 | Powitanie z kierunkiem z konta; bez „Proszę bardzo”; 0 wywołań modelu |
| 2 | Karta formularza; „Podanie o indywidualną organizację studiów”; bez „pdf (pdf)” |
| 3 | Karta „Pracownia problemowa II”, dr inż. Andrzej Paszkiewicz |
| 4 | Bez drogi prawnej; tekst nazywa przedmiot, mówi, że rocznik 2025/2026 jest pierwszy, i podaje rocznik 2026/2027 |
| 5 | Dwie części: przedmioty ze sztuczną inteligencją na I stopniu WMiFS z dr. inż. Marcinem Kowalikiem; karta wniosku o IOS; nigdzie dr. Paszkiewicza |

### 9.4. Bramki

| Pomiar | Wymagane |
|---|---|
| `pytest` | wszystkie; nowe pliki `test_linker.py`, `test_czas.py`, `test_rozumienie.py`, `test_operacje.py`, `test_redakcja.py`, `test_zasady.py` |
| `evaluation rozumienie`, część kontrolna | plan zgodny w co najmniej 92%; testy zasad 100% |
| `evaluation rozmowy` | 13 dotychczasowych dialogów i rozmowa zgłoszona: 100% |
| `evaluation audyt`, `parafrazy`, `--kontrola` | 252/252, 66/66, 25/25 |
| 142 pytania prawne | nie niżej niż 72% / 90% / 93% / 99% |
| 28 pytań o przedmioty | 100% |
| Czas | przycisk i pamięć poniżej 0,3 s; tura z rozumieniem: karty p50 do 2,5 s |
| Przegląd ręczny | 30 rozmów w `reports/przeglad-rozmow.md` do przeczytania przez użytkownika |
| Przeglądarka i obraz Dockera | rozmowa zgłoszona w kontenerze, komputer i telefon |

## 10. Etapy

Każdy etap kończy się zielonym `pytest`. Stary potok działa do etapu F.

| Etap | Zakres | Sprawdzenie |
|---|---|---|
| A | Zbiór `eval/rozumienie.yaml` (najpierw część kontrolna), generator zaburzeń | przegląd zbioru |
| B | `linker.py`, `czas.py` | `test_linker.py`, `test_czas.py` |
| C | `operacje.py` z rejestrem, `answering/prawo.py` wydzielone z `_answer` | `test_operacje.py`; ewaluacja 142 bez zmian |
| D | `rozumienie.py`: schemat, polecenie, przykłady; `evaluation rozumienie` i `nagraj` | bramka 92% |
| E | `tura.py`, ugruntowanie, pamięć rozmowy (stan w wersji 2), `Assistant.ask` deleguje | rozmowa zgłoszona, testy zasad |
| F | `redakcja.py`, `jezyk.py`, narrator, tytuły formularzy; usunięcie `lexicon.py`, `leksykon.yaml`, heurystyk `resolver.py`, `interpret.py`, `bridge.py`, szablonów `instant.py` | strażnik, styl |
| G | `pamiec.py` i `szkielety.jsonl` | czasy, udział tur bez modelu w raporcie |
| H | Wszystkie ewaluacje, przegląd ręczny, przeglądarka w kontenerze, `PLAN.md`, `README.md` | bramki 9.4 |

Zasady dla wykonawcy:

- Bez commitów bez zgody; sekrety tylko w `.env`; `data/historia.sqlite*` nie jest czytana.
- Jeden proces modeli naraz: przed ewaluacją zatrzymać `prz-asystent-dev-app-1`.
- Bez pobierania hurtowego z KRK. Na czas ewaluacji `KRK_ON_DEMAND=false`.
- Przypadek, który nie przechodzi, naprawia się przykładem w poleceniu, wpisem danych albo regułą ugruntowania opisaną
  w tym dokumencie. Nowa gałąź na brzmieniu wiadomości jest zakazana (A8).
- Nowe pliki danych pakietu dopisać do `package-data` (`tests/test_pakiet.py`).

## 11. Ryzyka

| Ryzyko | Ograniczenie |
|---|---|
| Bielik myli pola schematu | `rozumiem` jako pierwsze pole, 16 przykładów, odrzucanie wartości sprzecznych z wiadomością, bramka 92% na części kontrolnej. Poniżej bramki: dobór przykładów do wiadomości z banku (embedder jest już w procesie) |
| Wolniej niż dziś dla wiadomości pisanych | Pamięć szkieletów, przyciski, karty przed tekstem; raport podaje udział tur bez modelu |
| Regresja scenariuszy opartych na wzorcach | Stary potok do etapu F, taśmy nagrane z Bielikiem, bramki z modelem |
| Narrator zmienia sens | Kontrola wierności, tekst kompozytora jako wyjście, prawo poza narratorem |
| Linker łączy zbyt śmiało | Progi strojone na zbiorze, numer części rozstrzyga, kilka trafień to lista albo dopytanie |
| Lokalny model wolniejszy od API | Krótkie wyjścia, stałe polecenie w pamięci kontekstu; pomiar w Etapie 10 |
| Zbiór znów stroi się pod siebie | Część kontrolna przed strojeniem, zaburzenia generowane, przegląd ręczny rozmów |

## 12. Decyzje do potwierdzenia

1. **Szybki pas.** Zalecenie: pamięć szkieletów (6.2). Alternatywy: zawsze model (prościej, każda pisana wiadomość
   ok. 1,5–2,5 s) albo zostawić dzisiejszy leksykon (odradzam, to on dał tury 4 i 5).
2. **Narrator.** Zalecenie: `auto` (7.3). Alternatywy: zawsze (bardziej naturalnie, +1,5–2,5 s do każdego tekstu) albo
   nigdy (same szablony kompozytora).
3. **„W tamtym roku”.** Zalecenie: tabela z 5.3 z przyciskiem drugiej interpretacji.
4. **Tytuły formularzy.** Zalecenie: jednorazowa normalizacja Bielikiem z przeglądem (7.2). Alternatywa: tylko nazwa
   sprawy z konfiguracji.
5. **Zdanie „Rozumiem: …” nad odpowiedzią.** Zalecenie: w „Pokaż rozumowanie” zawsze, nad odpowiedzią tylko przy
   prośbie łączonej albo przyjętym założeniu.
