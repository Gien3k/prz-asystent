# Asystent regulaminów PRz na modelu Bielik

Zakres, decyzje i postęp prac: [PLAN.md](PLAN.md). Pełna dokumentacja powstanie w Etapie 11.

## Środowisko deweloperskie (Windows, PowerShell)

```powershell
python -m venv .venv
# PyTorch z obsługą karty NVIDIA (CUDA 12.8 obsługuje i RTX 50xx, i Turinga na serwerze); bez tego kroku pip
# zainstaluje wersję tylko na procesor
.\.venv\Scripts\python.exe -m pip install torch --index-url https://download.pytorch.org/whl/cu128
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
Copy-Item .env.example .env   # potem wpisz klucz API w LLM_API_KEY
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe scripts\check_llm.py
```

## Korpus dokumentów

Źródła są opisane w `corpus/sources.yaml`, ręczne poprawki w `corpus/overrides.yaml`.

```powershell
# pobiera dokumenty z BIP PRz i API ELI Sejmu do data/raw oraz zapisuje spis corpus/inventory.yaml
.\.venv\Scripts\python.exe -I -m prz_asystent.corpus.sync
# raport kontrolny: oś czasu każdego dokumentu i rozbieżności do przejrzenia
.\.venv\Scripts\python.exe -I -m prz_asystent.corpus.report
```

Raport: [reports/korpus.md](reports/korpus.md).

Opcje źródeł w `corpus/sources.yaml` (poza regułami plików stron BIP):

- `content: true` z `unit_info: <jednostka>` — treść strony WWW jednostki uczelni (np. zasady egzaminu lektoratowego
  CJO) jako „informacja jednostki”, a nie akt prawny; sync zapisuje dzień pobrania, a karta podstawy prawnej i opis
  przepisu dla modelu to pokazują;
- `current_only: true` przy akcie z ELI — sam tekst ujednolicony, bez historii (wyciąg z ustawy spoza szkolnictwa
  wyższego), a `units: [...]` przy dziele — tylko wybrane przepisy, także pojedyncze punkty („art66/ust1/pkt20”);
- `corpus/grupy.yaml` — grupa osób każdego dzieła (studenci, doktoranci, studia podyplomowe, pracownicy, wspólne)
  i słowa pytania, które ją wskazują; przepisy innej grupy schodzą w wyszukiwaniu niżej.

```powershell
# tylko wskazane strony i akty ELI (reszta spisu bez zmian)
.\.venv\Scripts\python.exe -I -m prz_asystent.corpus.sync --strony cjo.prz.edu.pl --eli DU/2004/2135
```

### Aktualizacja korpusu

```powershell
# wykrywa nowe pliki na stronach BIP i nowe teksty/zmiany ustaw w ELI (niczego nie pobiera);
# nowe pozycje trafiają do corpus/do_weryfikacji.yaml ze statusem „do weryfikacji”
.\.venv\Scripts\python.exe -I -m prz_asystent.corpus.watch
# to samo z kodem wyjścia 2, gdy są nowe akty (do harmonogramu zadań, np. raz w tygodniu)
.\.venv\Scripts\python.exe -I -m prz_asystent.corpus.watch --kod-wyjscia
```

Po przejrzeniu nowych pozycji (w razie potrzeby reguły w `corpus/sources.yaml` albo `corpus/overrides.yaml`):
`corpus.sync` → `structure parse` → `versions build` → ewaluacja wyszukiwania i odpowiedzi (sekcje niżej);
na końcu status pozycji w `corpus/do_weryfikacji.yaml` zmienia się na „dodany” albo „pominięty”.

## Struktura przepisów

```powershell
# drzewo rozdział → § → ust. → pkt każdego dokumentu z pełnym tekstem (wynik: data/parsed, raport: reports/struktura.md)
.\.venv\Scripts\python.exe -I -m prz_asystent.structure parse
# podgląd przepisu
.\.venv\Scripts\python.exe -I -m prz_asystent.structure show zal_do_uch_28_2026 "§ 54 ust. 3"
```

## Wersje przepisów

```powershell
# baza data/korpus.sqlite: brzmienie każdego przepisu z okresem obowiązywania (raport: reports/wersje.md)
.\.venv\Scripts\python.exe -I -m prz_asystent.versions build
# stan prawny na dzień (z ostrzeżeniem, gdy brzmienie jest przybliżone) i historia przepisu
.\.venv\Scripts\python.exe -I -m prz_asystent.versions stan regulamin-studiow 2024-05-01 "§ 54 ust. 3"
.\.venv\Scripts\python.exe -I -m prz_asystent.versions historia regulamin-studiow "§ 54 ust. 3"
```

## Programy studiów, plany i karty przedmiotów

Magazyn studiów `data/studia.sqlite` leży poza indeksem wyszukiwania przepisów. Zawiera:
- kierunki;
- programy (kierunek, stopień, forma, cykl);
- bloki z KRK z rodzajem ustalanym przy wczytaniu (`studia/bloki.py`): plan wspólny, specjalność (pełny plan albo
  dodatek do planu wspólnego), grupa przedmiotów do wyboru („Podgrupa modułów wybieralnych”, „Zajęcia wybieralne 5.1”,
  „Język obcy”) albo blok pominięty (część pełnego planu, blok roboczy, pusty);
- plany studiów i karty przedmiotów z publicznego KRK (`krk.prz.edu.pl/plany.pl` i `karta.pl`) dla roczników, które
  teraz studiują (cykle w `corpus/plan-dokumentow.yaml`);
- część 1 programów z uchwał Senatu dla 2026/2027 (semestry, ECTS, tytuł, praktyka, link do uchwały);
- słownik programów USOS (id programu → kierunek KRK);
- efekty kierunkowe bloków (KRK, strona „Efekty uczenia się”);
- wykaz formularzy ze stron „do pobrania” wydziałów i stron świadczeń (tytuł, wydział, sprawa, link do pliku; bez treści
  formularzy) i zagadnienia na egzamin dyplomowy (pliki i strony wydziałów, moduł zagadnień dyplomowych KRK) —
  źródła w `corpus/wydzialy.yaml`;
- semestry z kalendarza USOS (`services/terms`): bieżący semestr osoby z rocznika — studia II stopnia o nieparzystej
  liczbie semestrów zaczynają się w semestrze letnim (cykl 2025/2026 → luty 2026), a etap i data przyjęcia z USOS
  mają pierwszeństwo;
- koordynatorów i prowadzących z kart (tabela `prowadzacy`: rola, osoba z tytułem, imię, nazwisko, semestr);
- program kształcenia Szkoły Doktorskiej z uchwały Senatu (kod `SD`; KRK nie ma Szkoły Doktorskiej).

Nazwy potoczne kierunków i przedmiotów („na infie”, „AiR”, „ZIP”, „analiza 1”, „bazki”) są w `corpus/slownik.yaml`
(sekcje `kierunki`, `kierunki_wprost`, `przedmioty`).

Programy i plany odczytuje się po kluczu. Karty przeszukuje się pełnotekstowo (SQLite FTS5), tylko w obrębie programu
osoby. Kartę, której nie ma w magazynie, aplikacja pobiera w trakcie odpowiedzi i zapisuje na stałe (`KRK_ON_DEMAND`).

Pobieranie jest jednorazowe, bez harmonogramu odświeżania:
- jedno zapytanie naraz, z losową przerwą 1,5–4 s;
- z nagłówkiem User-Agent przeglądarki (`KRK_USER_AGENT` go zmienia);
- wznawialne: pliki już pobrane do `data/raw/krk` są pomijane, więc można je uruchamiać po jednym wydziale (kody KRK:
  B, C, E, F, K, M, Z).

Karty mają deduplikację między cyklami. Przedmiot o tym samym kodzie, który w starszym cyklu ma w planie te same
parametry (nazwa, godziny, ECTS, egzamin), korzysta z karty pobranej dla nowszego cyklu.

```powershell
# spis KRK (wydziały, kierunki, bloki, kody kart) → data/raw/krk/spis-<rok>.json
.\.venv\Scripts\python.exe -I -m prz_asystent.studia spis
# strony planów aktywnych roczników (wszystkie wydziały albo wybrane)
.\.venv\Scripts\python.exe -I -m prz_asystent.studia plany --wydzialy E F
# karty przedmiotów z planów wybranych wydziałów (kody KRK albo skróty; najpierw przedmioty z bieżących semestrów)
.\.venv\Scripts\python.exe -I -m prz_asystent.studia karty --wydzialy WCh WMT B
# karty rocznika w miejsce kart pożyczonych z innego cyklu (osoby z właściwej strony KRK, magazyn od razu)
.\.venv\Scripts\python.exe -I -m prz_asystent.studia karty-rocznikow --wydzialy WEiI WMT WCh WBIŚiA WBMiL WZ --cykle 2025 2024 2023 2026
# efekty kierunkowe bloków (jedna strona na blok i cykl)
.\.venv\Scripts\python.exe -I -m prz_asystent.studia efekty
# formularze, zagadnienia na egzamin dyplomowy i program Szkoły Doktorskiej (strony wydziałów, BIP, KRK D=T)
.\.venv\Scripts\python.exe -I -m prz_asystent.studia wydzialy
# słownik programów USOS → kierunki KRK i semestry z kalendarza USOS (metody publiczne USOS API)
.\.venv\Scripts\python.exe -I -m prz_asystent.studia usos
.\.venv\Scripts\python.exe -I -m prz_asystent.studia terminy
# część 1 programów z uchwał Senatu (corpus/programy.yaml) → data/raw/programy/programy.json, raport reports/programy.md
.\.venv\Scripts\python.exe -I -m prz_asystent.programs pobierz
.\.venv\Scripts\python.exe -I -m prz_asystent.programs buduj
# magazyn data/studia.sqlite z pobranych plików (raport: reports/studia.md) i podgląd kierunku
.\.venv\Scripts\python.exe -I -m prz_asystent.studia buduj
.\.venv\Scripts\python.exe -I -m prz_asystent.studia pokaz informatyka
```

W odpowiedziach magazyn daje:
- kartę „Program studiów” (pytania o semestry, ECTS, godziny, praktykę);
- godziny do opłaty za powtarzanie zajęć;
- kartę „Karta przedmiotu” (zaliczenie, egzamin, literatura, koordynator i prowadzący, wymagania, treści) z sekcjami
  w panelu bocznym i linkiem do KRK;
- kartę „Formularze” (pytania „jaki wniosek złożyć”, „skąd pobrać podanie”) z formularzem wydziału osoby;
- kartę „Zagadnienia na egzamin dyplomowy” dla kierunku i stopnia;
- pełną listę przedmiotów semestru („jakie mam zajęcia w tym semestrze?”, „jakie przedmioty są na 2 semestrze?”,
  korekta w rozmowie: „jestem na 2 semestrze”, „a na pierwszym?”): przedmioty obowiązkowe planu wspólnego
  i specjalności z sumą godzin i ECTS, a warianty z grup do wyboru osobno, z pozycją planu, którą zastępują;
- kartę „Prowadzący”: przedmioty osoby („jakie przedmioty prowadzi dr Strzałka?”, nazwisko w odmianie) i osoby
  prowadzące przedmiot, gdy pytanie i profil nie wskazują kierunku („kto prowadzi historię matematyki?”).

Dokumenty wydziałowe (praktyki, dyplomowanie, egzamin dyplomowy, wybory specjalności, harmonogramy obron, dziekanaty)
są w korpusie przepisów jako dzieła z polem `wydzial` w `corpus/sources.yaml`. Dokumenty innego wydziału niż wydział
z pytania albo profilu — i wszystkie, gdy wydział nie jest znany — mają osobną, małą pulę kandydatów i tracą punkty
w rankingu (`retrieval/search.py`).

Profil z USOS wskazuje kierunek po id programu, a etap (`stages`) i data przyjęcia — semestr. W panelu „Twoje studia”
osoba wybiera specjalność (tylko prawdziwe specjalności; kierunek bez specjalności ma informację o planie wspólnym)
i jednym kliknięciem semestr (domyślnie wyliczony).

## Stan danych

Osobna strona pokazuje, co asystent ma już pobrane, a czego brakuje do planu rozbudowy
(`corpus/plan-dokumentow.yaml`, opis w `reports/plan-rozbudowy-dokumentow.md`). Stan liczy się na żywo przy każdym
odświeżeniu z tych źródeł:
- korpusu prawnego;
- spisu KRK;
- magazynu studiów `data/studia.sqlite` (plany, karty, programy z uchwał).

Strona nie ładuje modeli, nie wymaga logowania i tylko czyta pliki. Historii rozmów nie czyta.

```powershell
# lokalnie: http://127.0.0.1:8003
.\.venv\Scripts\python.exe -I -m prz_asystent.status
```

W kontenerach deweloperskich działa jako usługa `stan` (`deploy/docker-compose.dev.yml`) pod adresem
http://127.0.0.1:8003. Port zmienia zmienna `STAN_PORT`.

## Pytania testowe i ewaluacja

```powershell
# kandydaci z prawdziwych przepisów (Bielik przez API; odpowiedzi zapisywane w data/cache/llm)
.\.venv\Scripts\python.exe -I -m prz_asystent.evaluation.generate
# zamrożenie zbioru: kandydaci + eval/reczne.yaml + przegląd z eval/przeglad.yaml → eval/pytania.yaml
.\.venv\Scripts\python.exe -I -m prz_asystent.evaluation freeze
# ocena systemu (raport: reports/ewaluacja-<system>.md)
.\.venv\Scripts\python.exe -I -m prz_asystent.evaluation run --system bm25-naiwny
.\.venv\Scripts\python.exe -I -m prz_asystent.evaluation run --system wyszukiwanie --split kontrola
# pytania o przedmioty (eval/przedmioty.yaml; raport reports/ewaluacja-przedmioty.md); --sprawdz: tylko dane wzorcowe
.\.venv\Scripts\python.exe -I -m prz_asystent.evaluation przedmioty
# audyt planów studiów: 212 scenariuszy na magazynie studiów i katalogu przepisów (bez modelu; raport
# reports/test-180-scenariuszy-studia.md); w pytest jako tests/test_scenariuszy_studia.py
.\.venv\Scripts\python.exe -I tests/test_scenariuszy_studia.py
# audyt rozmów End-to-End z Bielikiem: 252 scenariusze (101 rozmów wieloturowych, dopytanie z przyciskami);
# przebieg data/eval_runs/audyt-RRRR-MM-DD.jsonl (wznawialny), raport reports/audyt-250-scenariuszy-e2e.md;
# --tylko "R2-0[1-4]$" — wybrane scenariusze, --raport — sam raport z zapisanego przebiegu; bez modelu (atrapy):
# pytest tests/test_audyt_250.py
.\.venv\Scripts\python.exe -I -m prz_asystent.evaluation audyt
```

Scenariusze audytu przechodzą przez cały potok asystenta (rozmowa, profil USOS, karty danych, kontrole) z atrapą
modelu i wyszukiwania; wzorce liczy SQL na tabelach magazynu. Bez `data/studia.sqlite` i `data/korpus.sqlite` są
pominięte. Audyt z Bielikiem ładuje modele wyszukiwania, więc na czas przebiegu zatrzymaj kontener aplikacji
(`docker stop prz-asystent-dev-app-1`); czasy tur są mierzone bez pamięci podręcznej odpowiedzi modelu.

Pytania proste o dane studiów (lista zajęć semestru, przedmioty i konsultacje prowadzącego, zagadnienia, formularz,
opłata za powtarzanie) dostają odpowiedź natychmiastową złożoną w kodzie (`answering/instant.py`, pole `natychmiastowa`),
bez modelu. Karty przedmiotów i profile prowadzących otwiera też API: `/api/przedmiot?mk=…&cykl=…` i
`/api/prowadzacy?osoba=…`. Przepisy poboczne odpowiedzi są w polu `zobacz_tez`, podpowiedzi kolejnych pytań w `sugestie`.

Narzędzia z danych (`answering/tools.py`, pole `narzedzie` odpowiedzi): kalkulator „co, jeśli nie zdam?”, wyszukiwarka
treści kształcenia, porównanie specjalności; pulpit startowy według roli — `/api/pulpit`; trener obrony na karcie
zagadnień. Powiązania zagadnień z przedmiotami buduje `python -I -m prz_asystent.studia powiazania` (także `buduj`).

Rozmowa ma stan (`src/prz_asystent/dialog/`, specyfikacja: `reports/plan-naprawy-konwersacji.md`): podmiot (osoba
pytająca, inna osoba, inny kierunek), rama studiów ze slotami i ich pochodzeniem, pokazane encje w kolejności z tabeli
i ostatnia intencja. Turę rozumie `resolve_turn_intent_and_state` przed wyborem drogi odpowiedzi: przycisk to akcja
na stanie (pole `akcja`), a wiadomość czyta leksykon (`dialog/leksykon.yaml`, `dialog/lexicon.py` — jedyne miejsce
czytania tekstu obok interpretera). Model (`dialog/interpret.py`) jest pytany tylko wtedy, gdy kod nie rozumie całej
wiadomości, i zwraca deltę slotów pilnowaną przez kod. Rozmowa o innej osobie nie wraca do profilu USOS bez wyraźnego
„u mnie” albo przycisku „Wróć do moich studiów”. Stan wędruje w polu `stan` (API sprawdza każdy klucz w magazynie);
pytanie z kilkoma intencjami („jakie mam zajęcia i skąd pobrać wniosek o IOS?”) dostaje odpowiedź z każdej części.
Odporność na sformułowania mierzy `python -I -m prz_asystent.evaluation parafrazy` (`--kontrola` — zbiór kontrolny),
rozmowy wieloturowe — `python -I -m prz_asystent.evaluation rozmowy` (raport `reports/audyt-rozmow.md`).

Gdy pytanie jest niejednoznaczne albo brakuje parametru, od którego zależy odpowiedź (kierunek na dwóch wydziałach,
stopień, specjalność, kilka osób o tym samym nazwisku, kilka przedmiotów pasujących do słowa z pytania, odwołanie
poza pokazaną listą, dwuznaczna kontynuacja rozmowy), asystent dopytuje z przyciskami (`answering/clarify.py`, pole
`wybory`, każdy z akcją) zamiast zgadywać albo brać dane z profilu USOS. Semestru innej osoby nie zgaduje: pokazuje
1. semestr i przełącznik semestrów nad tabelą (`przelaczniki`).

## Wyszukiwanie

BM25 na formach podstawowych słów i embeddingi (`sdadas/mmlw-retrieval-roberta-large-v2`), łączone metodą RRF
i porządkowane rerankerem (`sdadas/polish-reranker-roberta-v3`), z filtrem stanu prawnego na dzień przed rankingiem.
Modele pobierają się przy pierwszym uruchomieniu do `models/hf` (ok. 6 GB razem z weryfikatorem odmów
`BAAI/bge-reranker-v2-m3`), a lematy i wektory przepisów zapisują się w `data/index` (pierwsze uruchomienie trwa
kilka minut, kolejne kilkanaście sekund).

```powershell
# wyniki wyszukiwania dla pytania: przepisy, oceny, kontekst, dopytanie o rocznik
.\.venv\Scripts\python.exe -I -m prz_asystent.retrieval szukaj "Czy po pierwszym roku mogę iść na dziekankę?" --dzien 2026-10-27
.\.venv\Scripts\python.exe -I -m prz_asystent.retrieval szukaj "Ile płacę za semestr zaocznej informatyki?" --rocznik 2024/2025
# porównanie modeli i wariantów na pytaniach strojeniowych (raport: reports/wyszukiwanie.md)
.\.venv\Scripts\python.exe -I -m prz_asystent.retrieval porownaj
```

## Odpowiedzi

Bielik (przez API z `.env`) analizuje pytanie (dzień stanu prawnego i rocznik z treści pytania), odpowiada na podstawie
wyszukanych przepisów z dosłownymi cytatami, a odpowiedź przechodzi automatyczne kontrole (cytaty, odwołania, liczby,
formy zdradzające płeć) i dostaje ostrzeżenia z bazy wersji. Gdy weryfikator uzna, że żaden z najlepszych przepisów
nie dotyczy pytania, system odmawia bez wywoływania modelu (próg i urządzenie: `.env.example`).

```powershell
.\.venv\Scripts\python.exe -I -m prz_asystent.answering "Czy po pierwszym roku mogę iść na dziekankę?"
.\.venv\Scripts\python.exe -I -m prz_asystent.answering "Jaką średnią trzeba mieć na dyplom z wyróżnieniem?" --dzien 2023-05-21
# ocena pełnych odpowiedzi (raport: reports/ewaluacja-odpowiedzi.md, szczegóły odpowiedzi: data/eval_runs/)
.\.venv\Scripts\python.exe -I -m prz_asystent.evaluation run --system odpowiedzi --split strojenie
```

## Aplikacja webowa i API

Strona z wyborem „stan prawny na dzień”, osią czasu zmian w aktach, odpowiedzią wyświetlaną na bieżąco, kartami
podstawy prawnej i panelem z pełnym brzmieniem przepisów (z wcześniejszymi brzmieniami). Jedna odpowiedź powstaje
naraz; kolejne pytania czekają z widoczną pozycją w kolejce. Limity chronią współdzielony serwer: domyślnie 20 pytań
na 10 minut z jednego adresu i najwyżej 20 pytań w kolejce (`RATE_LIMIT`, `RATE_LIMIT_WINDOW_S`, `QUEUE_LIMIT`;
za serwerem pośredniczącym `TRUST_FORWARDED_FOR=true`, opis w `.env.example`).

```powershell
# na komputerze deweloperskim (Bielik przez API z .env); start trwa kilkanaście sekund (modele wyszukiwania)
.\.venv\Scripts\python.exe -I -m uvicorn prz_asystent.api.app:create_app --factory --port 8000
# strona: http://127.0.0.1:8000, opis API: http://127.0.0.1:8000/docs
```

Najważniejsze endpointy: `POST /api/pytanie` (odpowiedź w JSON), `POST /api/pytanie/strumien` (zdarzenia SSE:
`kolejka`, `etap`, `szkic`, `odpowiedz`, `blad`, `koniec`), `GET /api/przepis`, `GET /api/przepis/historia`,
`GET /api/os-czasu`, `GET` i `POST /api/profil` (profil „Twoje studia”). Treść żądania: `{"pytanie": "…", "dzien": "2026-10-27", "historia": [{"pytanie": "…",
"rodzaj": "dopytanie"}]}`. Dziennik zapytań (bez danych identyfikujących) trafia do `data/logs`.

Przy logowaniu kontem USOS aplikacja prosi o zgodę na zakres `studies` (`USOS_SCOPES`). Po zgodzie profil studiów
(rola, kierunek, wydział, stopień, forma, cykl) trafia do podpisanego ciasteczka. Bez zgody albo pod
`/logowanie?studia=0` logowanie działa bez profilu. Z profilu korzystają rocznik w odpowiedzi, karta „Program studiów”
i wyliczenie opłaty za powtarzanie zajęć. Dane z pytania zawsze mają pierwszeństwo.

Na serwerze całość (Bielik i aplikacja) startuje i zatrzymuje się jednym poleceniem z katalogu `deploy/`:
`docker compose up -d --build` i `docker compose down` (szczegóły wdrożenia: Etap 10).
