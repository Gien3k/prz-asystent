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

## Pytania testowe i ewaluacja

```powershell
# kandydaci z prawdziwych przepisów (Bielik przez API; odpowiedzi zapisywane w data/cache/llm)
.\.venv\Scripts\python.exe -I -m prz_asystent.evaluation.generate
# zamrożenie zbioru: kandydaci + eval/reczne.yaml + przegląd z eval/przeglad.yaml → eval/pytania.yaml
.\.venv\Scripts\python.exe -I -m prz_asystent.evaluation freeze
# ocena systemu (raport: reports/ewaluacja-<system>.md)
.\.venv\Scripts\python.exe -I -m prz_asystent.evaluation run --system bm25-naiwny
.\.venv\Scripts\python.exe -I -m prz_asystent.evaluation run --system wyszukiwanie --split kontrola
```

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
`GET /api/os-czasu`. Treść żądania: `{"pytanie": "…", "dzien": "2026-10-27", "historia": [{"pytanie": "…",
"rodzaj": "dopytanie"}]}`. Dziennik zapytań (bez danych identyfikujących) trafia do `data/logs`.

Na serwerze całość (Bielik i aplikacja) startuje i zatrzymuje się jednym poleceniem z katalogu `deploy/`:
`docker compose up -d --build` i `docker compose down` (szczegóły wdrożenia: Etap 10).
