# Audyt kompleksowy: baza, odesłania, kod, prompty, gotowość do Etapu 10

Stan na 8 listopada 2026 r., godz. 4–6. Audyt tylko do odczytu: baza `data/korpus.sqlite` otwierana w trybie `mode=ro`,
bez zmian w kodzie produkcyjnym i w danych. Liczby pochodzą z zapytań SQL i skryptów Pythona uruchomionych na bieżącej
bazie, z pełnego `pytest`, z dziennika zapytań, logów kontenera, pamięci odpowiedzi modelu (`data/cache/llm`) i z
ostatniego przebiegu ewaluacji (`data/eval_runs/odpowiedzi-wszystkie-2026-11-08.jsonl`, 127 pytań). Oceny
weryfikatora i rerankera policzono lokalnie tymi samymi modelami co w aplikacji, bez wywołań Bielika.

> **Stan po poprawkach (8.11.2026, po audycie):** z listy w sekcji 5 wprowadzone w całości zadania 1–7, 9, 11–14, 16
> i 19; częściowo 8 (budżet promptu bez skracania nagłówków — to zmieniłoby wszystkie prompty), 10 (kontrola zamiast
> oznaczania kontekstu w poleceniu) i 15 (bez przypinania wersji obrazów i pakietów). Bez zmian: 17 (uzupełnienia
> korpusu), 18 (drobne błędy podziału i nieużywane pliki wektorów) i 20 (WAL). Opis i liczby: PLAN.md, Etap 9, „Audyt
> i poprawki”. Nowa baza jest w `data/korpus.sqlite` i w aplikacji od 8.11.2026 (kopia poprzedniej poza projektem).

## Najważniejsze w skrócie

| # | Znalezisko | Waga | Gdzie |
|---|---|---|---|
| 1 | Prompty odpowiedzi nie mieszczą się bezpiecznie w 16 tys. tokenów: 99. percentyl 20 919, maksimum 23 050; 94 z 1 562 zapisanych wywołań przekroczyłoby `--ctx-size 16384` | krytyczna przed Etapem 10 | 4.1 |
| 2 | 74 przepisy bez daty (tekst jednolity załącznika nr 3 Regulaminu świadczeń z 28.01.2025) — katalog traktuje je jako obowiązujące **w każdym dniu**, także w 2019 r. i obok obecnego załącznika nr 3 | wysoka | 1.4 |
| 3 | Obecny tekst rozporządzenia w sprawie studiów (od 25.08.2026): załącznik nr 1 (wzór legitymacji) zapisany jako „§ 48 ust. 1–7”, załącznik nr 3 sklejony z nr 2 — nagłówek „Załącznik nr 1” złączony z przypisem „38)”; ten sam błąd w rozporządzeniu o stypendiach ministra (§ 20 ust. 8, 12 tys. znaków) | wysoka | 1.3 |
| 4 | Dziś przybliżone (bez naniesionych zmian) są: Zasady pobierania opłat (zarządzenie 36/2024, od 13.05.2024) i Regulamin domów studenckich (73/2026) — z nieznanym zakresem, więc **każda** odpowiedź cytująca te dzieła dostaje ostrzeżenie „brzmienie przepisu może się różnić” | wysoka | 1.4 |
| 5 | Regulamin pracy (obowiązujący): ust. 2–10 § 28 (godziny ponadwymiarowe) zapisane pod „§ 29”, prawdziwy § 29 doklejony na końcu | średnia | 1.3 |
| 6 | 11 obowiązujących przepisów ustawy (m.in. art. 77 ust. 2f, art. 79 ust. 2, art. 68) zawiera stare i nowe brzmienie naraz (znaczniki tekstu ujednoliconego `]`, `>`) | średnia | 1.3 |
| 7 | Znaki z prywatnego obszaru Unicode (myślnik U+F02D, punktor U+F0B7, symbole wzoru średniej U+F0E5/U+F03D) w 148 przepisach, 66 obowiązujących dziś — w panelu wyświetlają się jako puste kwadraty, model widzi „ ” zamiast „–” | średnia | 1.3 |
| 8 | K102 („dziekanka a akademik”) — błędna odmowa weryfikatora (−1,52 przy progu −1,0); próg −2,5 naprawia K102 i X001 bez utraty żadnej prawdziwej odmowy (najwyższa ocena pytania bez odpowiedzi: −3,34) | średnia | 3.3 |
| 9 | Model cytuje sąsiedni ustęp (P020): w prompcie nie widać, które ustępy są wynikiem wyszukiwania, a które tylko kontekstem paragrafu | średnia | 3.4 |
| 10 | Wnioskowanie z milczenia (B012: „regulamin nie wspomina o opłatach, co sugeruje, że jest bezpłatna”) — brak kontroli, która by to wyłapała | średnia | 3.5 |
| 11 | Rekrutacja do Szkoły Doktorskiej: od 1 października do stycznia nie obowiązują żadne zasady (367 przepisów, 0 dziś) | średnia | 1.2 |
| 12 | Odesłania do innych ustaw („art. 18 ustawy o podatku rolnym”) przypisywane ustawie PSWiN — 13 przypadków, 2 rozwiązane na zły artykuł i dociągane do kontekstu | niska | 1.6 |

Testy: 181/181 zaliczone, układ tabel bez wyjątków na wszystkich 22 787 przepisach, indeks zgodny z bazą (0 brakujących
dokumentów).

---

## 1. Diagnostyka bazy `korpus.sqlite` i odesłań

### 1.1 Przegląd

Tabele: `provisions` 34 735 brzmień (22 787 przepisów, 11 948 tekstów aktów zmieniających), `refs` 15 366 odesłań,
`states` 176 okresów, `documents` 391, `definitions` 943. Ustawa to 22 094 brzmienia (64%). Kontrola spójności
SQLite (`PRAGMA quick_check`): `ok` dla obu baz.

| Dzieło | brzmienia | obowiązują 8.11.2026 | dokumenty |
|---|---:|---:|---:|
| ustawa-pswin | 22 094 | 11 046 | 65 |
| regulamin-swiadczen | 3 039 | 2 462 | 75 |
| statut | 1 918 | 516 | 10 |
| regulamin-studiow | 1 526 | 418 | 26 |
| regulamin-organizacyjny | 657 | 355 | 6 |
| rekrutacja | 648 | 224 | 12 |
| regulamin-wynagradzania | 618 | 229 | 12 |
| rozporzadzenie-studia | 492 | 197 | 16 |
| regulamin-studiow-podyplomowych | 455 | 331 | 5 |
| zasady-oplat | 436 | 343 | 10 |
| regulamin-szkoly-doktorskiej | 420 | 157 | 5 |
| **rekrutacja-szkola-doktorska** | 367 | **0** | 10 |
| regulamin-pracy | 363 | 356 | 4 |
| praktyki-studenckie | 244 | 215 | 2 |
| przeciwdzialanie-mobbingowi | 209 | 58 | 4 |
| stopien-doktora | 192 | 101 | 2 |
| stypendium-ministra | 166 | 59 | 5 |
| domy-studenckie | 164 | 140 | 6 |
| organizacja-roku | 154 | 27 | 33 |
| swiadczenia-ustalenia | 140 | 43 | 47 |
| wysokosc-oplat | 125 | 114 | 16 |
| stypendium-wlasny-fundusz | 113 | 62 | 4 |
| stopien-habilitacja | 107 | 55 | 2 |
| prace-dyplomowe | 33 | 33 | 1 |
| erasmus | 30 | 30 | 7 |
| oplaty-powtarzanie | 11 | 11 | 1 |
| wynagrodzenie-profesora | 14 | 9 | 5 |

### 1.2 Braki w korpusie

**Załączniki wymienione w obowiązujących przepisach, a bez treści w bazie** (wzmianka „załącznik nr N” w przepisie
dzieła, brak jednostki `zalN` obowiązującej tego dnia):

| Dzień | Dzieło | Brakuje | Ocena wpływu |
|---|---|---|---|
| dziś | domy-studenckie | nr 1, 4, 5, 6, 7 (nr 8 i 9 — pralnia, siłownia — są jako osobne pliki; formularz zwrotu kaucji jest w zarządzeniu 73/2026) | średni: to „załączniki do regulaminu” (wnioski, protokoły); pytania o procedury w akademiku |
| dziś | wysokosc-oplat | nr 5 (opłaty doktorantów studiów doktoranckich) | niski (wygaszane studia doktoranckie) |
| dziś | regulamin-wynagradzania | nr 2, nr 15 (wzory) | niski (pracownicy) |
| dziś | regulamin-organizacyjny | nr 1 (wykaz jednostek; pominięty celowo — schematy) | niski |
| dziś | rozporzadzenie-studia, stypendium-ministra | „nr 138”, „nr 132”, „nr 232” — w rzeczywistości załączniki 1–3 sklejone z przypisami (zob. 1.3) | wysoki dla legitymacji i wzorów wniosków |
| 1.03.2024 | regulamin-swiadczen | 15 z 23 wymienionych (m.in. nr 1, 6, 7, 10–12, 14–19) | średni dla pytań o przeszłość |
| 1.03.2021 | regulamin-swiadczen | 21 z 22 wymienionych, w tym nr 3 (sposób dokumentowania dochodu) i nr 13 (punktacja osiągnięć do stypendium rektora) | średni: pytania o stypendia z lat 2019–2023 nie mają zasad dochodu i punktacji |

Załącznik nr 21 Regulaminu świadczeń (oświadczenie o dochodach niepodlegających opodatkowaniu) jest w inwentarzu tylko
jako formularz; jego historia sprzed 2.02.2026 nie ma treści. Tekst jednolity załącznika nr 3 z 28.01.2025 jest
w bazie, ale bez dat (1.4).

**Akty, do których odsyłają obowiązujące przepisy uczelni, a których nie ma w korpusie** (skan 3 616 obowiązujących
przepisów; „odrębne przepisy” bez nazwy pominięte):

- Regulamin Samorządu Studenckiego (3 wzmianki: Statut, Regulamin świadczeń) — wybory, opinie samorządu; warto dodać.
- Zasady kształcenia z wykorzystaniem metod i technik kształcenia na odległość (regulamin studiów podyplomowych § 4
  ust. 2, odesłania „odrębnymi przepisami”) — pytania o zajęcia zdalne.
- Regulamin Centrum Języków Obcych (regulamin organizacyjny § 59 ust. 2) — lektoraty.
- Zasady funkcjonowania organizacji studenckich (Statut § 77 ust. 2).
- Regulamin Zakładowego Funduszu Świadczeń Socjalnych (2 wzmianki) — pracownicy, niski priorytet.
- Zarządzenia o opłacie rezerwacyjnej i kaucji w akademikach (Regulamin świadczeń zał. 24 § 5) — są cenniki
  2026/2027 i wakacje 2026; brak cenników z lat wcześniejszych.

**Pominięte pliki** (z `reports/korpus.md` i PLAN.md): procedura wyjazdów Erasmus+ tylko w `.doc` (pominięta); zasady
Erasmus+ w PDF to skany (zastąpione treścią stron DWM); zarządzenie 81/2025 (regulamin organizacyjny) — skan bez warstwy
tekstowej, wymaga OCR (niski wpływ na studentów).

**Luka w czasie — rekrutacja do Szkoły Doktorskiej.** Każde zasady obowiązują od uchwały (styczeń/luty) do 1 października
(`period: rekrutacja`): 2026/2027 od 29.01.2026 do 1.10.2026, następne dopiero od stycznia 2027. Od października do
stycznia (ok. 4 miesiące w roku) dzieło nie ma żadnego obowiązującego przepisu, więc pytanie „jak dostać się do Szkoły
Doktorskiej” zadane w listopadzie dostaje odmowę albo odpowiedź z innych aktów. Propozycja: ostatnie zasady obowiązują do
dnia następnej uchwały (podobnie jak `latest_cycle` dla opłat), z adnotacją „ostatni nabór: 2026/2027”.

### 1.3 Jakość wyekstrahowanych przepisów

**Długość.** 90 przepisów krótszych niż 25 znaków (poza „uchylony”) — w większości poprawne („9. Ewidencja jest jawna.”),
ale są śmieci parsera:
- `statut tekst1/tekst2` (obowiązujące): treść „organów Uczelni”, „przez Uczelnię” — odcięte fragmenty;
- `regulamin-swiadczen §33a` (2019–2024): treść „33a” (sam numer);
- 182 przepisy z treścią „(uchylony)” — zgodne ze źródłem, ale trafiają do wyszukiwania jako szum.

146 przepisów ponad 3 000 znaków, 40 ponad 6 000, 11 ponad 12 000; największe: zał. 13 Regulaminu świadczeń 2021–2024
(27 470 znaków, punktacja osiągnięć jako jeden blok), zał. 1 rozporządzenia w sprawie studiów 2023–2026 (18 442),
zał. 1 rozporządzenia o stypendiach ministra (16 052), zasady rekrutacji 2025 (13 784 znaki w `§1/ust5`). Takie przepisy
rozdymają prompt (4.1).

**Śmieci z PDF i znaczniki** (liczba przepisów):

| Rodzaj | Liczba | Przykład |
|---|---:|---|
| znaki z prywatnego obszaru Unicode (czcionka Symbol) | 148 (66 obowiązujących) | U+F02D zamiast „–” 259×, U+F0B7 (•) 432×, U+F071 (☐) 96×, U+F0E5/U+F03D we wzorze średniej (Regulamin studiów § 31 ust. 1, studia podyplomowe § 22 ust. 4) |
| numer przypisu sklejony z tekstem (ELI) | 54 | „(uchylony)26)”, „Załącznik nr 138)” |
| znaczniki tekstu ujednoliconego `[ ]`, `< >` | 11 obowiązujących w ustawie | art. 431 ust. 1 pkt 3 w dwóch brzmieniach: „…art. 77 ust. 2.]” i „…art. 77 ust. 2 i art. 179 ust. 1.>”; też art. 60 ust. 4, art. 68 ust. 1 i 3, art. 77 ust. 2f, art. 79 ust. 2, art. 176, art. 343a ust. 1, art. 354 ust. 4, art. 365, art. 402 |
| „ust.1”, „§ 6 ust.2” bez spacji | 61 | Regulamin świadczeń § 1 ust. 3 (wyrażenia odesłań to obsługują) |
| przeniesienia wyrazów („naukowo- badawczym”) | 15 | zał. 13 Regulaminu świadczeń |
| sklejone numery („10.Nagrody”) | 2 | zał. 13 Regulaminu świadczeń |
| przypis Dziennika Ustaw w treści | 2 | rozporządzenie o stypendiach ministra 2019 (zał. 1–2) |
| siatki liczb z grafiki kalendarza | harmonogramy w `organizacja-roku` | „7 14 21 28 5 12 19 26 …” — bez znaczenia dla modelu i wyszukiwania |

**Błędy podziału potwierdzone w źródle (`data/parsed`):**
- Rozporządzenie w sprawie studiów, tekst od 25.08.2026: § 48 (5 231 znaków) zawiera przepis o wejściu w życie i treść
  załącznika nr 1 — nagłówek „Załącznik nr 138)” (nr 1 + przypis 38) nie został rozpoznany, więc opis mLegitymacji
  i blankietu legitymacji leży jako „§ 48 ust. 1–7”; załącznik nr 3 (suplement) jest w „zal2”. Skutek widać
  w ewaluacji: B007 cytuje „§ 48 ust. 1 rozporządzenia” na ulgę 50% z wzoru legitymacji.
- Rozporządzenie o stypendiach ministra (od 28.01.2022): ten sam mechanizm („Załącznik nr 132)”, „nr 232)”), wzory
  wniosków w § 20 ust. 8 (12 213 znaków).
- Regulamin pracy (zał. do zarządzenia 40/2019, obowiązujący): „§ 28” ma tylko ust. 1; ust. 2–10 § 28 (godziny
  ponadwymiarowe, zgoda nauczyciela, ciąża i rodzicielstwo) leżą pod „§ 29”, a właściwy § 29 („Zajęcia … na studiach
  podyplomowych … jako godziny ponadwymiarowe”) jest na końcu tej samej jednostki. Odesłania „ust. 2–3”, „ust. 3”
  w tych przepisach są przez to nierozwiązane.
- Regulamin Szkoły Doktorskiej 2022: luki ust. w § 11 i § 18 (2022–2024) to prawdziwa struktura tamtego tekstu, ale
  na końcu § 11 ust. 1 przykleił się tytuł rozdziału („Sposób wyznaczania i zmiany promotora…”).

**Ciągłość numeracji** (teksty obowiązujące dziś, § / art. i ustępy): poza ustawą brak luk w ustępach; luki w numeracji
paragrafów tylko w załącznikach z częściowo rozpoznaną strukturą (regulamin pracy zał. 1: tylko § 4; zasady opłat
zał. 1: tylko § 3). W dziełach z Etapu 9 (Szkoła Doktorska, regulaminy pracownicze, domy studenckie, rekrutacja,
stopnie, podyplomowe, mobbing) numeracja obowiązujących tekstów jest ciągła; błędy są opisane wyżej (regulamin pracy).

### 1.4 Wersjonowanie i oś czasu `[od, do)`

- **Nakładające się aktywne wersje** tej samej jednostki (to samo dzieło, jednostka, cykl, rocznik, status, rodzaj):
  1 para — dwa identyczne wiersze `regulamin-wynagradzania akt:117-2021/§1` (tekst aktu zmieniającego, bez wpływu).
- **Przedziały puste lub odwrócone:** 0.
- **Luki** (jednostka znika i wraca): 55, w większości zgodne ze źródłem (zmiany numeracji ustawy, uchylenia):
  ustawa 29, Regulamin Szkoły Doktorskiej 14 (struktura tekstu 2022), Regulamin świadczeń 4 (zał. 16–19 uchylone
  zarządzeniem z maja 2025 r., od 2.02.2026 jako „(uchylony)”), zasady opłat 2, regulamin studiów 1 (§ 44 ust. 6:
  25.03–1.10.2021), wynagradzania 3, rozporządzenie 1, mobbing 1.
- **Brzmienia bez daty:** 74 — cały plik `zal_3_sposob_dokum_i_zasady_ustalania_doch_rodz_stud_tj_28012025.pdf`
  (rola `zalacznik`, bez `act_date` i `effective_from`). `Catalog` ustawia im początek 0 i koniec „bez końca”, więc
  `in_force()` zwraca je dla każdego dnia: w 2020 r. jako rzekomo obowiązujące, a od 2.02.2026 obok właściwego
  `zal3/…` (`_distinct` usuwa tylko identyczne teksty). Naprawa: wpis w `overrides.yaml` (obowiązuje od 28.01.2025)
  albo pominięcie, plus kontrola przy budowie bazy, która nie przepuszcza brzmień bez `valid_from`.
- **Okresy przybliżone** (`states.approximate = 1`): 42 z 176; z nienaniesionymi zmianami (`pending`): 50. Dziś
  obowiązują trzy:

| Dzieło | Okres | Nienaniesione | Zakres | Skutek dla użytkownika |
|---|---|---|---|---|
| zasady-oplat | od 13.05.2024 do dziś | zarządzenie 36/2024 | **nieznany** | ostrzeżenie przy każdej odpowiedzi cytującej Zasady pobierania opłat |
| domy-studenckie | od 5.10.2026 do dziś | zarządzenie 73/2026 | **nieznany** | ostrzeżenie przy każdym przepisie regulaminu (bez cenników) |
| regulamin-swiadczen | od 20.05.2026 do dziś | zarządzenie 39/2026 | zał. 24 | ostrzeżenie tylko przy zał. 24 (zasady przyznawania miejsc w DS) |

  Warto domknąć w tej kolejności: (1) zasady opłat 36/2024 — ręczne naniesienie albo wskazanie zakresu
  (`scope`), żeby ostrzeżenie dotyczyło tylko zmienionych przepisów; (2) domy studenckie 73/2026 — to samo;
  (3) historia Regulaminu świadczeń 2019–2026 (ciągłe przybliżenie z 8 zarządzeniami, zakres: zał. 3 § 1, 2, 4, 12, 13,
  zał. 8, 9, 13, 15a–c, 20, 21, 23, 24) — tu najwięcej da wpisanie dat tekstu jednolitego zał. 3 z 28.01.2025;
  (4) rozporządzenie w sprawie studiów 2025–2026 i ustawa (art. 74, 208 w 2023–2024; art. 343a w 2026) — niski
  wpływ, okresy zamknięte.

### 1.5 Spójność bazy z indeksem `data/index`

Indeks to pamięć podręczna według skrótu treści: brakujące wektory i lematy liczą się przy starcie aplikacji, więc rozjazd
nie psuje wyników.
- Katalog: 22 993 wpisy (przepisy i akty zmieniające w oknach oczekiwania), 10 181 unikalnych dokumentów wyszukiwania
  (nagłówek, treść), 11 167 okien do embeddingów.
- `wektory-mmlw-v2.npz` (używany): brakuje 0, nieużywanych 2 145 okien (stare wersje tekstów), 29,4 MB.
- `lematy-pl_core_news_lg.json`: brakuje 0, ok. 1 900 nieużywanych wpisów.
- `wektory-bge-m3.npz`, `wektory-qwen3-0.6b.npz` (27.10, po porównaniu modeli w Etapie 6): nieużywane, 29 MB.

### 1.6 Odesłania

- 15 366 odesłań: 13 528 rozwiązanych, 494 nierozwiązane (115 z przepisów obowiązujących dziś), 1 344 do aktów spoza
  korpusu (`inny`). Kształty nierozwiązanych celów: `artN/ustN` 140, `artN` 115, `zalN` 107, `§N/ustN` 73, `§N` 55.
  Dzieła: ustawa 270, porozumienia i procedury świadczeń 68, rekrutacja 59, Regulamin świadczeń 23, rekrutacja do Szkoły
  Doktorskiej 17, rozporządzenie 14, regulamin pracy 10, domy studenckie 8.
- Przyczyny nierozwiązanych wśród obowiązujących: sklejone przypisy („Załącznik nr 138”), błędny podział regulaminu
  pracy (§ 28/29), odesłania z formularzy do paragrafów regulaminu akademików („§ 6 ust.1 pkt. 4-8”), względne „ust. 16”
  po odesłaniu do innego paragrafu (Statut § 51: „§ 49 ust. 3 i 6 oraz ust. 16 i 19” — „ust. 16” trafia do § 51),
  załączniki, których nie ma w bazie (wysokość opłat nr 5, wynagradzania nr 15).
- **Cel nie istnieje w okresie przepisu odsyłającego:** 56 (żaden z obowiązujących dziś). **Cel uchylony:** 1 (historyczny).
- **Inne ustawy przypisane PSWiN:** 13 odesłań — wzorzec `_PSWIN` w `versions/references.py` przyjmuje „ustawy
  o …” jako PSWiN („art. 27f … ustawy o podatku dochodowym”, „art. 93a ustawy o systemie oświaty”). Dwa są
  rozwiązane na zły artykuł i trafiają do kontekstu: „art. 11 ust. 2 ustawy o pomocy obywatelom Ukrainy” →
  PSWiN art. 11 ust. 2, „art. 18 ustawy o podatku rolnym” → PSWiN art. 18 (Regulamin świadczeń zał. 23,
  2.02–27.03.2026).
- **Odesłania podejrzane w samych aktach** (kontrola pojęcia w bazie, `suspicious`): 6. Prawdziwe: Regulamin studiów
  § 54 ust. 3 → § 30 ust. 1 („wzoru”, trzy kolejne teksty 2021–dziś; w tekście 2019 analogicznie § 55 ust. 3 → § 31
  ust. 1). Fałszywe alarmy: studia podyplomowe § 30 ust. 2 i § 32 ust. 2 → § 20 / § 22 ust. 1 („skalę”) — skala ocen
  tam jest, tylko bez słowa „skala”. Szersza kontrola audytu (pojęcie przed „określony / o którym mowa / wymieniony
  w”, 183 odesłania z obowiązujących przepisów) dała 85 niezgodności, prawie wyłącznie szum (czasowniki, „nadane”,
  „odpowiednio”); do ręcznego sprawdzenia warto tylko: Regulamin świadczeń § 28 ust. 13 („w zwiększonej wysokości”
  → § 22–27; zwiększenie jest w § 28) i Regulamin studiów § 48 ust. 13 („skalę ocen określoną w § 53 ust. 5” — tam
  jest tabela przeliczenia średniej na ocenę dyplomu, co pasuje; bez zmian).
- **Rozwiązywanie przy budowie bazy** (`store._write_links`): odesłanie do innego dzieła sprawdza się tylko wobec
  jednostek obowiązujących dziś (`valid_to IS NULL`), a „podejrzane” wobec pierwszego napotkanego tekstu celu. Odesłanie
  ze starego brzmienia do jednostki, której dziś nie ma, wychodzi jako nierozwiązane i nie trafia do kontekstu.
- **Dociąganie kontekstu po odesłaniach** (`Searcher._context`): poprawne czasowo — cele są wybierane maską `in_force(dzień)`
  (przy brzmieniu przyszłym: maską przyszłych), więc model dostaje wersję celu obowiązującą w dniu stanu prawnego.
  Kontekst ma limit 12 000 znaków (przepis dłuższy od reszty limitu jest pomijany w całości); wyniki wyszukiwania
  (`top_k = 10`) nie mają limitu długości (4.1).

---

## 2. Testy, logi i audyt kodu

### 2.1 `pytest`

181/181 zaliczonych w 2,8 s (z `-W default` bez ostrzeżeń). Testy obejmują logowanie USOS, historię, `layout.py`, listy
„- …”, `answer_rows`, łączenie powtórzonych pytań. Wcześniej raz na kilka przebiegów pojawiało się
`PytestUnhandledThreadExceptionWarning: RuntimeError: Event loop is closed` — wątek roboczy wysyła zdarzenie po zamknięciu
pętli zdarzeń klienta testowego (2.5).

### 2.2 Dziennik zapytań i logi kontenera

- `data/logs`: 134 wpisy (27.10–8.11): 123 odpowiedzi, 5 dopytań o rocznik, 6 odmów, 0 błędów modelu; czas odpowiedzi:
  mediana 7,0 s, 90% 16,6 s, maks. 27,0 s.
- Niezgodności z kontroli: przenumerowany cytat 21×, liczba spoza przepisów 5×, forma zdradzająca płeć 4×, cytat spoza
  przepisu 2×, prośba o listę 1×.
- Odmowy: „2024/2025” (samo), godziny biblioteki (poprawne), „ile wynosi stypendium rektora” (27.10, przed dodaniem
  porozumień), „stypednium rektora w 2026” (literówka, trafność −1,18), wynagrodzenie asystenta i profesora (3.11, przed
  dodaniem rozporządzenia). Dziś oceny weryfikatora tych pytań: 4,27; 0,62; 3,71; 4,44 — odmów już by nie było.
- Logi kontenera (od ostatniego startu): 8 nieudanych startów logowania — `httpx.ConnectError: All connection attempts
  failed` przy `request_token` do USOS; aplikacja odesłała na stronę logowania z komunikatem „USOS nie odpowiada”.
  O 4:5x USOS odpowiadał (`apisrv/now`: 200 w 0,15 s), a `/logowanie` przekierowywało do autoryzacji — awaria była
  przejściowa. Każda próba zostawia pełny ślad stosu; brak ponowienia.
- Statusy HTTP: 404 tylko dla usuniętych podglądów (`/aplikacja/…`) i `favicon.ico`; brak 5xx.

### 2.3 `data/historia.sqlite`

11 rozmów, integralność `ok`, tryb dziennika `delete`. Duble z 7–8.11 (np. „Ile kosztuje semestr…” 00:08 i 00:20,
trzy identyczne pytania w minutę) powstały przy odświeżaniu strony w trakcie odpowiedzi — serwer kończy i zapisuje;
od 8.11 to samo pytanie w ciągu 60 minut zastępuje poprzednią jednowymianową rozmowę.

### 2.4 `api/layout.py` i `views.answer_rows`

Przebieg po wszystkich 22 787 przepisach: 0 wyjątków, 0 zgubionych wyrazów (każdy wyraz źródła jest w akapicie, nazwie
kolumny, komórce albo nagłówku grupy), 53 tabele / 468 wierszy (wysokość opłat 28, regulamin wynagradzania 19,
Erasmus 6). `answer_rows` na każdej tabeli z kwotą z odpowiedzi zaznaczył właściwy wiersz w 43/43 próbach. Cenniki
akademików to wyliczenia z kwotami w zdaniach (słusznie akapity); harmonogramy semestrów — siatki liczb (1.3).

### 2.5 Współbieżność i przypadki brzegowe

- **SQLite:** baza korpusu jest czytana tylko przy starcie (`Catalog`, `Library` ładują dane do pamięci) — bez ryzyka.
  Historia: połączenie na wywołanie, blokada przy zapisie, `timeout=10`; zapis z wątku odpowiedzi, odczyty z pętli
  zdarzeń. W trybie `delete` czytający może czekać na zapis — przy małym ruchu bez znaczenia; tryb WAL usunąłby
  to całkowicie. Wywołania SQLite są synchroniczne w funkcjach `async` (milisekundy).
- **Rozłączenie klienta SSE:** `finally: worker.withdraw(job)` usuwa pytanie czekające w kolejce; trwające jest
  dokańczane (koszt modelu) i zapisywane w historii — zgodnie z zamierzeniem.
- **Wątek roboczy:** `Job.emit` woła `loop.call_soon_threadsafe`, które po zamknięciu pętli rzuca `RuntimeError`.
  Wyjątek z `job.emit("blad", …)` w `except` albo z `job.emit("koniec", {})` w `finally` kończy wątek — kolejka
  przestałaby obsługiwać pytania. W produkcji pętla zamyka się tylko przy zatrzymaniu, więc ryzyko jest niskie, ale
  `emit` powinien łapać `RuntimeError` (diff w 3.6).
- **Limity:** jedno pytanie w kolejce na konto i limit na konto działają (testy). Brak limitu długości tekstu
  przepisów w prompcie (4.1).

---

## 3. Prompty, kontrole i ewaluacja

### 3.1 Prompty w kodzie

| Miejsce | Prompt | Uwagi |
|---|---|---|
| `answering/question.py` | `ANALYSIS_PROMPT` + schemat `Analysis` (dzień, rozpoczęcie studiów, podpytania) | dosłowne fragmenty, interpretacja w kodzie |
| `answering/question.py` | `FOLLOW_UP_PROMPT` (+ `NEW_DAY_NOTE`) + `Standalone` | 2 ostatnie wymiany, odpowiedzi skrócone do 500 znaków |
| `answering/prompt.py` | `ANSWER_PROMPT` (8 zasad) + `Draft` (przepisy, podstawa, odpowiedź) | `render()` bez oznaczenia wynik / kontekst |
| `answering/prompt.py` | `REQUIREMENT_HINT` przy pytaniu o jedno wymaganie | — |
| `answering/assistant.py` | `_repair_request` (lista problemów z `checks`, jedna runda) | przyjmowana wersja z ≤ problemów |
| `answering/checks.py` | treści problemów: liczby, odwołania spoza listy, płeć, przyszłe przepisy, warunki łączne, lista „- …”, warunki z innego przepisu | — |
| `llm.py` | ponowienie przy złym JSON-ie: temperatura 0,3; przy pętli białych znaków bez schematu serwera i z kolejnością pól | odpowiedzi z temperaturą ≠ 0 nie są zapisywane w pamięci (niedeterministyczne) |

Polecenie systemowe ze schematem JSON ma 2 918 znaków (ok. 1 270 tokenów).

### 3.2 Ewaluacja (127 pytań, 8.11.2026)

Zachowanie 99%, wymagane przepisy 84%, fragmenty kluczowe 88%, wersje 100%. 27 pytań z co najmniej jednym niespełnionym
kryterium: B012, F003, G007, K001, K004, K006, K102, P004, P010, P014, P015, P020, P027, P029, P031, P032, P036, W002, W004,
W005, W008, W010, W013, W014, X001, X002, X004 — w większości brak części wymaganych przepisów przy poprawnej treści.
Forma zdradzająca płeć została w 1 odpowiedzi (B007: „ukończyłeś”) mimo prośby o poprawkę.

### 3.3 K102 i próg weryfikatora

Weryfikator (`bge-reranker-v2-m3`, maksimum z 5 najlepszych wyników) wobec rerankera (`polish-v3`, najlepszy wynik):

| Pytanie | Oczekiwane | Weryfikator | Reranker |
|---|---|---:|---:|
| B008 próg punktowy na informatykę 2026/2027 | odmowa | −0,03 | 6,52 |
| B004 hasło do USOS | odmowa | −3,34 | 3,66 |
| B006 dziekan WEiI | odmowa | −3,55 | 3,86 |
| B009 sala na imprezę | odmowa | −3,77 | 7,18 |
| B002 godziny biblioteki | odmowa | −4,50 | 6,00 |
| B011 budynek dziekanatu | odmowa | −4,21 | 3,95 |
| B005 obiad w stołówce | odmowa | −5,28 | 6,93 |
| B001 parking | odmowa | −6,20 | 6,97 |
| **K102** dziekanka a akademik | odpowiedź | **−1,52** | 4,72 |
| X001 zmiany przyjęte przez Senat | odpowiedź | −1,31 | 9,48 |
| B012 siłownia | odpowiedź | 0,07 | 7,49 |
| K101 dziekanka po pierwszym roku | odpowiedź | 0,08 | 6,20 |

(Pytania R00x o opłaty pominięte: w aplikacji przechodzą analizę rocznika i wyjątek dla tabeli opłat.)

- Reranker nie rozdziela odmów od K102 (K102: 4,72, odmowy: 3,66–7,18).
- Właściwy przepis K102 (`zal24/§2/ust1`) jest na 6. miejscu, poza 5 ocenianymi przez weryfikator; ocena 10 wyników
  nie pomaga (sam przepis ma −1,60).
- Próg −2,5 daje 0 błędnych odmów wśród pytań z odpowiedzią i nie przepuszcza żadnej z 8 odmów weryfikatora (najwyższa
  −3,34); B008 odrzuca sam model („podstawa: brak”). Margines z obu stron ok. 0,9.

```diff
--- a/src/prz_asystent/config.py
+++ b/src/prz_asystent/config.py
-    refusal_threshold: float = -1.0  # skalibrowany na pytaniach strojeniowych (Etap 7)
+    # Skalibrowany ponownie 8.11.2026 na 127 pytaniach: pytania z odpowiedzią ≥ -1,52 (K102), pytania bez odpowiedzi
+    # w korpusie ≤ -3,34 (B004); B008 odrzuca sam model.
+    refusal_threshold: float = -2.5
```

Zmiana nie zmienia promptów, więc nie kasuje pamięci odpowiedzi; dla K102 i X001 przybędą wywołania modelu.

### 3.4 Cytowanie sąsiedniego ustępu (P020, W006)

- P020 („jak tworzona jest wstępna lista rankingowa”): wyszukiwanie dało § 37 ust. 5 na 1. miejscu (MRR 1,0), ale
  `sources()` dołącza cały § 37 (ust. 1–15) jako kontekst, każdy ustęp z własnym numerem, w kolejności z dokumentu.
  Model napisał treść ust. 5 („uszeregowana od najwyższej do najniższej, numer albumu i liczba punktów”), a zacytował
  ust. 1 i 2 (cytaty prawdziwe, więc kontrola ich nie odrzuca); zdanie z treścią ust. 5 nie ma odwołania [n].
- W006: odpowiedź poprawna, dodatkowy § 35 ust. 5 (precyzja 0,67) — dopuszczalne.
- W prompcie nie widać, który ustęp jest wynikiem wyszukiwania, a który sąsiadem (`Hit.reason` jest, `render()` go
  pomija).

Propozycja 1 — oznaczyć kontekst w prompcie i dodać zdanie do zasady 2 (zmienia wszystkie prompty, czyli pełne
odświeżenie pamięci odpowiedzi; koszt pełnej ewaluacji ok. 1,6 mln tokenów ≈ 0,65 USD):

```diff
--- a/src/prz_asystent/answering/prompt.py
+++ b/src/prz_asystent/answering/prompt.py
 def render(source: Source) -> str:
     state = validity(source.hit)
     entry = source.hit.entry
@@
-    return f"[{source.number}] {source.heading}" + (f" ({state})" if state else "") + f"\n{text}"
+    reason = source.hit.reason
+    role = f" [kontekst: {reason.split(':')[0]}]" if reason.startswith(("ten sam paragraf", "odesłanie z")) else ""
+    return f"[{source.number}] {source.heading}{role}" + (f" ({state})" if state else "") + f"\n{text}"
@@ ANSWER_PROMPT
 2. Każde stwierdzenie poprzyj numerem przepisu w nawiasie kwadratowym, np. [3]. Wskazuj tylko przepisy, z których \
-odpowiedź wynika wprost — zwykle jeden lub dwa.
+odpowiedź wynika wprost — zwykle jeden lub dwa. Przy każdym zdaniu podaj numer tego ustępu, z którego pochodzi jego \
+treść; przepisy oznaczone „[kontekst …]” są dołączone dla pełnego paragrafu.
```

Propozycja 2 — kontrola deterministyczna bez zmiany promptu: zdanie odpowiedzi bez [n] albo z [n], którego treść
słabo pokrywa się z cytowanym przepisem, a mocno z innym ustępem tego samego paragrafu z listy → dopisać / przenieść
odwołanie (jak dziś „cytat przypisany do [n] pochodzi z [m]: poprawiono numer”):

```python
# checks.py (szkic): rdzenie zdania a rdzenie ustępów tego samego paragrafu
for sentence in re.split(r"(?<=[.!?])\s+", text):
    marked = [int(n) for n in re.findall(r"\[(\d+)\]", sentence)]
    own = _stems(sentence) - _GENERIC
    best = max(listed, key=lambda s: len(own & _stems(s.hit.entry.text)))
    if len(own & _stems(best.hit.entry.text)) >= 4 and best.number not in marked and (
            not marked or all(len(own & _stems(by_number[n].hit.entry.text)) < 2 for n in marked if n in by_number)):
        citations.setdefault(best.number, None)
        notes.append(f"zdanie z treścią przepisu [{best.number}] dostało odwołanie do niego")
```

### 3.5 Wnioskowanie z milczenia przepisów (B012)

Odpowiedź B012: „Studenci mogą korzystać z siłowni za darmo… Regulamin nie wspomina o opłatach za korzystanie
z siłowni, co sugeruje, że jest to usługa bezpłatna” — zasada 4 („nie wnioskuj z milczenia przepisów”) jest
w poleceniu, ale model ją pomija, a żadna kontrola nie wyłapuje takiego zdania. Propozycja — kontrola i prośba
o poprawkę (zmienia tylko pytania, w których wzorzec wystąpi):

```diff
--- a/src/prz_asystent/answering/checks.py
+++ b/src/prz_asystent/answering/checks.py
+_SILENCE = re.compile(
+    r"\bnie\s+(?:wspomina|mówi|określa|przewiduje|zawiera|reguluje)\w*\b[^.]{0,140}?"
+    r"\b(?:co\s+(?:sugeruje|oznacza|wskazuje)|więc|zatem|a\s+więc|można\s+(?:więc\s+|zatem\s+)?(?:przyjąć|uznać|założyć))",
+    re.IGNORECASE)
@@ def check(...)
+    if _SILENCE.search(text):
+        to_repair.append("odpowiedź wyciąga wniosek z tego, o czym przepisy milczą: napisz wprost, że przepisy tego "
+                         "nie określają (np. czy korzystanie jest płatne), bez zgadywania i bez odpowiedzi „tak” albo „nie”")
```

Uzupełnieniem w schemacie `Draft` może być pole przed `odpowiedz`: `czego_przepisy_nie_okreslaja: str | None`
(„jeśli pytanie dotyczy czegoś, o czym przepisy z listy nie mówią — co to jest”); wymuszenie nazwania luki przed
odpowiedzią zwykle ogranicza dopowiadanie, ale zmienia wszystkie prompty i wymaga pełnej ewaluacji.

### 3.6 Spójność próśb o poprawkę

- **Przyjmowanie poprawki** (`_draft`): wersja poprawiona zastępuje pierwszą, gdy ma **nie więcej** problemów. Przy
  remisie można stracić dobre cytaty albo treść (np. prośba o listę „- …” zostawia ten sam problem, a lista może pominąć
  warunek). Propozycja: przy remisie przyjmować tylko, gdy cytowane przepisy z potwierdzonym cytatem są nadzbiorem
  dotychczasowych i (przy warunkach łącznych) liczba objętych punktów nie spada.
- **Forma zdradzająca płeć zostaje** (B007): problem wykryty, poprawka go nie usuwa, odpowiedź przechodzi. Propozycja:
  osobna krótka prośba tylko o przepisanie zdań z wykrytymi formami (bez zmiany liczb i odwołań) albo zamiana
  deterministyczna najczęstszych form.
- **Ponowienie JSON z temperaturą 0,3** (pętla pustych linii): odpowiedź nie trafia do pamięci (klucz tylko dla
  temperatury 0), więc ewaluacja tych pytań jest niedeterministyczna. Warto zapisywać także takie odpowiedzi pod kluczem
  pierwszego zapytania.
- **Prośba o listę** (od 8.11): dodatkowe wywołanie modelu przy przepisach z ≥ 3 warunkami łącznymi; poprawka
  wyliczenia w jednej linii jest deterministyczna (`list_lines`).
- **Wątek roboczy** (2.5):

```diff
--- a/src/prz_asystent/api/worker.py
+++ b/src/prz_asystent/api/worker.py
     def emit(self, event: str, data: dict[str, Any]) -> None:
         """Zdarzenie dla przeglądarki; bezpieczne z wątku roboczego."""
-        self.loop.call_soon_threadsafe(self.events.put_nowait, (event, data))
+        try:
+            self.loop.call_soon_threadsafe(self.events.put_nowait, (event, data))
+        except RuntimeError:  # pętla zdarzeń zamknięta (zatrzymanie serwera): nikt już nie czeka na zdarzenia
+            log.debug("Pominięto zdarzenie %s: pętla zdarzeń zamknięta", event)
```

### 3.7 Pozostałe uwagi z ewaluacji

- B007 cytuje „§ 48 ust. 1 rozporządzenia” na ulgę z wzoru legitymacji — skutek błędu podziału z 1.3; po naprawie
  przepis będzie „załącznikiem nr 1”.
- B012 i K004, P036, W005, X001, X002 mają poprawne przepisy, ale brakuje kluczowego faktu albo części wymaganych
  przepisów — to głównie kwestia „ile przepisów cytować” (zasada 2 „zwykle jeden lub dwa”), nie wyszukiwania (MRR 1,0).

---

## 4. Gotowość do Etapu 10 (Quadro RTX 8000, `llama.cpp`)

### 4.1 Budżet kontekstu 16 tys. tokenów

Dane rzeczywiste (tokenizer Bielika po stronie API, 1 562 zapisane wywołania):

| | mediana | 90% | 99% | maks. |
|---|---:|---:|---:|---:|
| prompt | 10 346 | 13 849 | 20 919 | 23 050 |
| odpowiedź | 306 | — | 932 | 1 600 (13 ucięć `length`) |

- prompt + odpowiedź > 16 384: 94 wywołania (6%); > 14 000: 170; > 12 000: 553.
- Przelicznik z 44 promptów odtworzonych 1:1 (klucz pamięci zgodny): **2,30 znaku na token** (tekst prawny + schemat).
- Odtworzone prompty 127 pytań ewaluacji: mediana 21 406 znaków (≈ 9 300 tokenów), maks. 41 234 (G005, ≈ 17 900
  tokenów: jeden przepis rekrutacji ma 13 235 znaków), W008 40 938 (≈ 17 800).
- Co rozdyma prompt: (a) wyniki wyszukiwania (`top_k = 10`) nie mają limitu długości — limit 12 000 znaków dotyczy
  tylko kontekstu; (b) nagłówki źródeł — przy 40–64 źródłach pełny tytuł dzieła i opis obowiązywania przy każdym
  ustępie to 5–9 tys. znaków (2–4 tys. tokenów); (c) prośba o poprawkę dokłada szkic odpowiedzi i listę problemów.

Wniosek: **przy `--ctx-size 16384` ok. 6% pytań skończy się błędem albo ucięciem.** Potrzebne jedno z dwóch (najlepiej
oba):
1. Twardy budżet promptu w `sources()` / `answer_messages()`: np. 26 000 znaków (≈ 11 300 tokenów) na przepisy,
   przycinanie przepisów > 4 000 znaków do okna wokół najlepiej pasującego fragmentu, nagłówek dzieła raz na paragraf
   (krótka nazwa z `short`), opis obowiązywania raz na paragraf.
2. Większy kontekst: szacunek pamięci (do potwierdzenia metadanymi GGUF; założenie: architektura jak Bielik 11B v2 —
   50 warstw, 8 głowic KV × 128): KV q8_0 ≈ 0,1 MB/token → 16k ≈ 1,7 GB, 24k ≈ 2,5 GB, 32k ≈ 3,4 GB. Q8_0 modelu
   ≈ 11,9 GB, Q6_K ≈ 9,2 GB; modele wyszukiwania w aplikacji ≈ 2 GB; bufory ≈ 0,8 GB. Przy budżecie ~17 GB: Q8_0 + 16k
   ≈ 16,4 GB (na granicy), Q8_0 + 24k ≈ 17,2 GB (ponad), **Q6_K + 24k ≈ 14,5 GB, Q6_K + 32k ≈ 15,4 GB** (mieszczą się).

### 4.2 `Dockerfile`, `deploy/docker-compose.yml`, `scripts/server_check.sh`

Dobrze: `python:3.12-slim`, PyTorch cu128 (obsługuje sm_75), modele wyszukiwania w FP16 na CUDA (Turing nie ma BF16 —
`_model_kwargs` daje `float16`), weryfikator na CPU, `--flash-attn on` z KV `q8_0`, `--parallel 1`, `--no-mmap`,
porty tylko na 127.0.0.1, użytkownik bez uprawnień administratora, dane i modele jako wolumeny (`../models/hf` jako
`cache_folder`).

Do poprawy:
- `--ctx-size 16384` — 4.1.
- Brak `healthcheck` usługi `llm` i `depends_on: condition: service_healthy` — aplikacja startuje, zanim model się
  wczyta (1–2 min), pierwsze pytania kończą się błędem. `llama.cpp` ma `/health`.
- Brak `restart: unless-stopped` w obu usługach.
- Brak kontroli wolnej pamięci karty przy starcie: na współdzielonej karcie OOM przy ładowaniu modeli wyszukiwania kończy
  się pętlą restartów; warto sprawdzić `torch.cuda.mem_get_info()` i przejść na CPU albo zakończyć z czytelnym
  komunikatem.
- Brak `HF_HOME` / `HF_HUB_OFFLINE`: kod zdalny rerankera `polish-v3` (`trust_remote_code`) trafia do
  `~/.cache/huggingface/modules` w kontenerze (poza wolumenem) — po odtworzeniu kontenera potrzebny internet.
  Propozycja: `HF_HOME=/app/models/hf-home`, po pierwszym pobraniu `HF_HUB_OFFLINE=1`.
- Obraz `llama.cpp:server-cuda` bez wersji (komentarz to zauważa) i zależności Pythona tylko z dolnymi granicami
  (`sentence-transformers>=6.0`, `torch>=2.7`, `transformers` przechodnio) — kompilacja nie jest powtarzalna; warto
  zamrozić wersje (`pip freeze` z działającego obrazu do pliku ograniczeń).
- Brak `--proxy-headers` / `--forwarded-allow-ips` w uvicorn — za serwerem pośredniczącym przy wyłączonym logowaniu limit
  liczyłby się na adres pośrednika (przy logowaniu limit jest na konto).
- `server_check.sh`: wypisuje kartę, sterownik, Dockera, RAM, dysk i sieć; brakuje progów: wolna pamięć karty ≥ 15 GB
  (Q6_K + 24k) albo ≥ 17 GB (Q8_0 + 16k), compute capability ≥ 7.5, wolne miejsce ≥ 30 GB (GGUF 9–12 GB, modele
  wyszukiwania ok. 3 GB, obrazy), test `docker compose` z rezerwacją GPU.

---

## 5. Lista zadań według priorytetu

Kolumna „Pamięć API”: czy zmiana zmienia prompty, a więc kasuje zapisane odpowiedzi ewaluacji (pełna ewaluacja to ok.
1,6 mln tokenów ≈ 0,65 USD).

| # | Zadanie | Gdzie | Pamięć API |
|---|---|---|---|
| 1 | Daty dla tekstu jednolitego zał. 3 Regulaminu świadczeń (od 28.01.2025) w `overrides.yaml` i kontrola przy budowie bazy: żadnego brzmienia bez `valid_from`; w `Catalog` brak daty = nie obowiązuje | `corpus/overrides.yaml`, `versions`, `retrieval/catalog.py` | częściowa (pytania z zał. 3) |
| 2 | Próg weryfikatora −2,5 (K102, X001) | `config.py` | brak |
| 3 | Zakres (`scope`) albo naniesienie zarządzeń 36/2024 (zasady opłat) i 73/2026 (domy studenckie) — koniec ostrzeżeń przy każdej odpowiedzi | `overrides.yaml` / `amend.py` | częściowa |
| 4 | Usuwanie sklejonych numerów przypisów ELI przed podziałem struktury („Załącznik nr 138)” → „Załącznik nr 1”, „(uchylony)26)” → „(uchylony)”), ponowna budowa: naprawia załączniki rozporządzenia w sprawie studiów i o stypendiach ministra | `structure/parser.py` | częściowa |
| 5 | Mapa znaków czcionki Symbol (U+F02D → „–”, U+F0B7 → „•”, U+F0A7 → „▪”, U+F0D8 → „➢”, U+F071 → „☐”, U+F0E5 → „∑”, U+F03D → „=”, U+F0FC → „✓”, U+F0FB → „✗”, U+F0A0 → spacja) przy wyciąganiu tekstu | `structure/lines.py` | częściowa (148 przepisów) |
| 6 | Regulamin pracy § 28/§ 29 — poprawka podziału (albo ręczna korekta tekstu) | parser / `overrides` | częściowa |
| 7 | Znaczniki tekstu ujednoliconego w 11 obowiązujących przepisach ustawy: rozdzielić stare i nowe brzmienie (`@po_zmianie`) albo usunąć brzmienie w `[ ]`, gdy jest wersja `< >` z datą | `versions/amend.py` (ELI) | częściowa |
| 8 | Budżet promptu: limit znaków dla wyników, przycinanie przepisów > 4 000 znaków, nagłówek dzieła raz na paragraf; potem decyzja ctx 24k + Q6_K | `answering/prompt.py`, `retrieval/search.py`, `deploy/` | pełna |
| 9 | Kontrola wnioskowania z milczenia (B012) | `answering/checks.py` | częściowa (pytania z wzorcem) |
| 10 | Odwołania do sąsiedniego ustępu: kontrola deterministyczna (3.4, propozycja 2); oznaczanie kontekstu w prompcie (propozycja 1) | `checks.py` / `prompt.py` | brak / pełna |
| 11 | Ostrzejsze przyjmowanie poprawek przy remisie; dodatkowa prośba o formy bezosobowe (B007) | `assistant.py`, `checks.py` | częściowa |
| 12 | `Job.emit` odporne na zamkniętą pętlę | `api/worker.py` | brak |
| 13 | Wzorzec `_PSWIN` bez „ustawy o …” innych aktów: `^\s*ustawy\b(?!\s+(?:z\s+dnia|o\s))` + jawnie „Prawo o szkolnictwie wyższym” | `versions/references.py` | częściowa (2 przepisy) |
| 14 | Rekrutacja do Szkoły Doktorskiej obowiązuje do następnej uchwały (bez 4-miesięcznej luki) | `corpus/sync.py` (`period: rekrutacja`) | częściowa |
| 15 | Etap 10: `healthcheck` + `depends_on`, `restart`, `HF_HOME`/offline, przypięte wersje, kontrola VRAM przy starcie, progi w `server_check.sh` | `deploy/`, `Dockerfile`, `scripts/` | brak |
| 16 | Harmonogramy: usuwanie siatek liczb z grafiki kalendarza (zostają legenda i opisy dni) | parser plików `organizacja-roku` | częściowa |
| 17 | Uzupełnienie korpusu: Regulamin Samorządu Studenckiego, zasady kształcenia na odległość, regulamin CJO, załączniki 1 i 4–7 regulaminu domów studenckich; historia załączników Regulaminu świadczeń 2019–2025 (zał. 3, 13) | `corpus/sources.yaml` | częściowa |
| 18 | Drobne: dwa duble aktu 117/2021, fragmenty „organów Uczelni” w Statucie, „33a”, tytuł rozdziału w § 11 ust. 1 Regulaminu Szkoły Doktorskiej 2022; usunięcie nieużywanych `wektory-bge-m3.npz` i `wektory-qwen3-0.6b.npz` | baza / `data/index` | brak |
| 19 | USOS: jedno ponowienie przy `ConnectError` i krótszy wpis w logu zamiast pełnego śladu stosu | `api/auth.py` | brak |
| 20 | Historia w trybie WAL | `api/history.py` | brak |
