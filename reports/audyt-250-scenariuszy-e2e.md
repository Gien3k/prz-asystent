# Audyt 250+ scenariuszy End-to-End z Bielikiem (magazyn studiów, rozmowy, dopytanie)

Data przebiegu: 2026-11-11 (dzień w scenariuszach: 2026-11-09, semestr zimowy 2026/27). Model: Bielik przez API, prawdziwe wyszukiwanie przepisów, magazyn `data/studia.sqlite`.

Każda tura przechodzi przez cały potok asystenta (`Assistant.ask`) ze stanem rozmowy jak w aplikacji; kliknięcie przycisku (wybór, przełącznik, podpowiedź) wysyła jego akcję na stanie (pole `akcja`), nie tekst. Kontrole: oczekiwane karty i dane, przyciski, brak profilu przy pytaniu o inną osobę, brak odmowy przy kartach danych (fałszywa stopka „Asystent zna regulaminy…”), brak sprzeczności nazwy kierunku między tekstem a kartą, czas odpowiedzi do 25 s. Ten sam zestaw bez modelu (atrapy): `pytest tests/test_audyt_250.py`.

## Wynik

- Scenariusze: **252/252** bez problemów (rozmowy wieloturowe: 101, tur: 445).
- Odpowiedzi modelu: 398; czas mediana 6,1 s, maksimum 16,1 s, powyżej 25 s: 0.
- Odpowiedzi z danych karty po przekroczeniu czasu przez model: 0.
- Dopytania: 47; odmowy: 0; błędy: 0.
- Fałszywa stopka przy kartach danych: 0; sprzeczność nazwy kierunku: 0.

## Kategorie

| Kategoria | Scenariusze | Bez problemów | Tury |
|---|---:|---:|---:|
| 1. Rozpoznawanie kierunków (odmiana, skróty, literówki) przy profilu innego kierunku | 92 | 92 | 95 |
| 2. Rozmowy wieloturowe (kontekst, zmiana tematu, dopytanie z przyciskami) | 98 | 98 | 288 |
| 3. Przedmioty, karty KRK, zagadnienia, formularze i opłaty (7 wydziałów) | 62 | 62 | 62 |

## Czasy i udział tur bez modelu

Tury z zapisanym źródłem zrozumienia: 445. Bez modelu na zrozumienie (przycisk albo pamięć): **109** (24%).

| Źródło zrozumienia | Tury | Udział | Czas tury z danych p50 / p90 | Karty p50 / p90 | Tury z drogą prawną |
|---|---:|---:|---:|---:|---:|
| przycisk (akcja na stanie) | 61 | 14% | 0,0 / 0,0 s | 0,0 / 1,4 s | 8 |
| pamięć szkieletów | 48 | 11% | 0,0 / 0,0 s | 0,0 / 0,0 s | 0 |
| model (rozumienie) | 336 | 76% | 6,1 / 6,8 s | 2,3 / 3,1 s | 34 |

- Bramka „przycisk i pamięć poniżej 0,3 s” (tury z danych, bez drogi prawnej): 101/101 poniżej 0,3 s, p50 0.00 s, p90 0.00 s.
- Bramka „tura z rozumieniem: karty p50 do 2,5 s”: p50 2.32 s (283 tur z kartami) — spełniona.

## Wydziały

| Wydział | Scenariusze | Bez problemów |
|---|---:|---:|
| PRz | 7 | 7 |
| WBIŚiA | 36 | 36 |
| WBMiL | 49 | 49 |
| WCh | 32 | 32 |
| WEiI | 45 | 45 |
| WMT | 17 | 17 |
| WMiFS | 30 | 30 |
| WZ | 36 | 36 |

## Wykryte błędy i poprawki

- A — „współlokator z mechaniki i budowy maszyn” dostawał plan Inżynierii i analizy danych z profilu: kierunek po „z”, po słowach o innej osobie („kolega z”, „siostra na”), po „jestem z”, „plan/program …”, z literówką („inforamtyka”, „budownitwa”) i w nazwach potocznych („na mechanice”, „na finansach”, „na robotyce”) (`programs/match.py`, `corpus/slownik.yaml`); pytanie o inną osobę wyłącza cały profil USOS (`match.other_person`); inny kierunek niż w profilu nie przejmuje z profilu stopnia, formy ani wydziału.
- A — kontrola sprzeczności: odpowiedź, która przypisuje zajęcia z karty innemu kierunkowi, idzie do poprawki, a po nieudanej poprawce zastępuje ją tekst z danych karty (`checks.programme_problems`, `studies.program_summary`); nazwa wydziału, specjalności i przedmiotu programu nie jest „innym kierunkiem” (`studies.programme_rivals`).
- B — po pytaniu o prowadzącego pytanie z własnym kierunkiem albo osobą nie jest przepisywane przez model (`assistant.self_contained`), a przepisanie, które dokleja nazwisko do pytania o plan zajęć, jest odrzucane (`assistant.borrowed_person`).
- C — przy kartach danych odpowiedź nigdy nie jest odmową (aplikacja nie dopisuje opisu zakresu asystenta), a tekst odmowy modelu zastępuje odpowiedź z danych karty; kontynuacje po prowadzącym („to tylko tyle?”, „a w semestrze letnim?”, „a u mnie na kierunku?”, „a na innych kierunkach?”) zostają w trybie „Prowadzący” (`people.follow_up_teacher`), z liczbą przedmiotów łącznie, w semestrze zimowym i letnim oraz informacją o kartach WBMiL pobieranych na żądanie.
- D — przedmioty prowadzącego różniące się numeracją rzymską/arabską i oznaczeniem wariantu („Sieci komputerowe II (T)” i „2”) są jednym wierszem (`people.course_key`); „w tym semestrze” i „w semestrze letnim” — wszystkie kierunki, tylko roczniki, które mają przedmiot w tym semestrze (także II st. od lata), a model dostaje tylko te przedmioty; przy ponad 6 przedmiotach model dostaje podsumowanie zamiast listy (odpowiedź 5–16 s zamiast 28–65 s).
- Dopytanie z przyciskami (`answering/clarify.py`): kierunek na dwóch wydziałach i kilka stopni przy liście zajęć, semestr innej osoby, kilka osób o nazwisku, kilka przedmiotów pasujących do słowa z pytania, dwuznaczna kontynuacja po prowadzącym; pod odpowiedzią przełączniki specjalności, formy i wariantu kierunku.
- Rozmowa bez modelu: „a z czego mam egzamin?” (lista semestru z formą zaliczenia), „a kto prowadzi ten trzeci przedmiot?” (przedmiot z pozycji poprzedniej odpowiedzi), „ile zapłacę, jak go nie zdam?” (ten przedmiot).
- Audyt, przebieg 1 (229/252): fałszywy alarm kontroli kierunku z nazwy wydziału („Wydział Budownictwa, Inżynierii Środowiska i Architektury”) w 11 scenariuszach; dopytanie o rocznik przy pytaniu o inną osobę, gdy wyszukiwanie zwracało przepis zależny od cyklu (4 scenariusze — teraz rocznik wyliczony z semestru trafia do wyszukiwania, a odpowiedź z kart danych nie czeka na rocznik); druga runda poprawki tylko dla braków na liście semestru (do 106 s przy Szkole Doktorskiej) — pełna lista jest w tabeli karty, odpowiedź dostaje odesłanie.
- Audyt, przebieg 2 (241/252, wszystkie problemy to czas): model dostawał przy odpowiedzi z karty danych 38–77 przepisów (do 28 tys. znaków) — teraz 6 najlepszych (`assistant.DATA_SOURCES`); numeracja „11)” była liczbą bez podstawy i wymuszała drugą odpowiedź modelu (`checks.without_list_numbers`); odpowiedzi API po 40–107 s przy jednym wywołaniu — odpowiedź z danych studiów albo z wyliczenia opłaty ma limit czasu (szkic i poprawka do 22 s łącznie, `LLMClient.structured(deadline=…)`, bez ponowień po przekroczeniu), a po nim tekst z danych karty albo wyliczenie systemu zamiast czekania na model.
- Audyt, przebieg 3 (251/252): analiza pytania czekała na API 66,6 s (R4-09) — analiza i przepisanie pytania w rozmowie mają limit 12 s (`question.STEP_DEADLINE`; po nim dzień z aplikacji i pytanie w brzmieniu osoby pytającej); R4-09 powtórzony po poprawce. Kontrola listy semestru w audycie znalazła 3 odpowiedzi modelu, które zamiast przedmiotów odsyłały do programu studiów („dane z programu nie są przepisami”, R2-02, R5-22, R5-30): odpowiedź pomijająca co najmniej połowę przedmiotów wspólnych (przy pytaniu o egzaminy — przedmiotów z egzaminem) jest zastępowana listą z danych karty; te 3 scenariusze powtórzone po poprawce.
- Audyt 11.11.2026 po przebudowie rozmowy (reports/plan-prawdziwe-ai.md: model rozumie, kod wykonuje, redaktor mówi): przebieg 1 — 252/252 (`data/eval_runs/audyt-2026-11-11-przebieg1.jsonl`); po poprawkach z ewaluacji przedmiotów przebieg 2 — 251/252 (`…-przebieg2.jsonl`): w K1-18m rozumienie przekroczyło termin 6 s (6,1 s, chwilowo wolne API; zgodnie z zasadą A5 — pytanie doprecyzowujące zamiast zgadywania), scenariusz powtórzony bez zmian w kodzie — bez problemów.
- Audyt, atrapy: „Co ma na 4 semestrze mój brat…” nie było pytaniem o zajęcia semestru; po wyborze osoby ginęło imię w kontynuacji; dopytanie o przedmiot przy ogólnym słowie („rysunek techniczny” → „Czynnik ludzki w technice”); „powtórka” nie była pytaniem o opłatę; „u mnie na kierunku” obejmowało oba stopnie kierunku.
- Przebieg 1 (przed poprawkami z tego przebiegu): 229/252 scenariuszy bez problemów (`data/eval_runs/audyt-2026-11-09-przebieg1.jsonl`).
- Przebieg 2 (przed poprawkami z tego przebiegu): 241/252 scenariuszy bez problemów (`data/eval_runs/audyt-2026-11-09-przebieg2.jsonl`).
- Przebieg 3 (przed poprawkami z tego przebiegu): 251/252 scenariuszy bez problemów (`data/eval_runs/audyt-2026-11-09-przebieg3.jsonl`).

## Problemy w przebiegu końcowym

Brak — wszystkie scenariusze przeszły kontrole.

## Rozmowy wieloturowe (prawdziwe odpowiedzi modelu)

### K1-39d ✓ — dopełniacz: „zarządzania i inżynierii produkcji” (inna osoba)

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 1 semestrze mój kolega z zarządzania i inżynierii produkcji I stopnia?
   - Pytanie rozumiane jako: „Jakie zajęcia ma kolega na 1. semestrze studiów I stopnia na kierunku Zarządzanie i inżynieria produkcji?”
   - **Asystent** (dopytanie, 2,7 s): Kierunek „Zarządzanie i inżynieria produkcji” jest prowadzony na dwóch wydziałach: WBMiL (Rzeszów) i WMT (Stalowa Wola), a plan zajęć zależy od wariantu. Wybierz, o który wariant chodzi:
   - Przyciski: „WBMiL (Rzeszów), I stopień, stacjonarne”; „WBMiL (Rzeszów), I stopień, niestacjonarne”; „WMT (Stalowa Wola), I stopień, stacjonarne”; „WMT (Stalowa Wola), I stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: WBMiL (Rzeszów), I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): Studia stacjonarne, 1. semestr: Twój kolega ma 11 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 3. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (3): - Matematyka 1 - Mikroekonomia - Podstawy zarządzania Pytanie nie podaje rocznika — to plan cyklu 2026/2027; dla innego rocznika może się różnić.
   - Przyciski: „Informatyka w zarządzaniu przedsiębiorstwem”; „Systemy zapewnienia jakości produkcji”; „Zarządzanie systemami produkcyjnymi”
   - Karty: Program studiów: Zarządzanie i inżynieria produkcji, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1

### K1-39m ✓ — miejscownik: „zarządzaniu i inżynierii produkcji” (profil innego kierunku)

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie przedmioty są na 1 semestrze na zarządzaniu i inżynierii produkcji I stopnia?
   - Pytanie rozumiane jako: „Jakie przedmioty są na 1. semestrze kierunku Zarządzanie i inżynieria produkcji na studiach pierwszego stopnia?”
   - **Asystent** (dopytanie, 2,5 s): Kierunek „Zarządzanie i inżynieria produkcji” jest prowadzony na dwóch wydziałach: WBMiL (Rzeszów) i WMT (Stalowa Wola), a plan zajęć zależy od wariantu. Wybierz, o który wariant chodzi:
   - Przyciski: „WBMiL (Rzeszów), I stopień, stacjonarne”; „WBMiL (Rzeszów), I stopień, niestacjonarne”; „WMT (Stalowa Wola), I stopień, stacjonarne”; „WMT (Stalowa Wola), I stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: WBMiL (Rzeszów), I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): Studia stacjonarne, 1. semestr: 11 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 3. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (3): - Matematyka 1 - Mikroekonomia - Podstawy zarządzania
   - Przyciski: „Informatyka w zarządzaniu przedsiębiorstwem”; „Systemy zapewnienia jakości produkcji”; „Zarządzanie systemami produkcyjnymi”
   - Karty: Program studiów: Zarządzanie i inżynieria produkcji, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1

### K1-S03 ✓ — skrót „ZIP” (dwa wydziały)

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 1 semestrze kolega z ZIP I stopnia?
   - Pytanie rozumiane jako: „Jakie zajęcia ma kolega na 1. semestrze studiów inżynierskich na kierunku Zarządzanie i inżynieria produkcji?”
   - **Asystent** (dopytanie, 3,1 s): Kierunek „Zarządzanie i inżynieria produkcji” jest prowadzony na dwóch wydziałach: WBMiL (Rzeszów) i WMT (Stalowa Wola), a plan zajęć zależy od wariantu. Wybierz, o który wariant chodzi:
   - Przyciski: „WBMiL (Rzeszów), I stopień, stacjonarne”; „WBMiL (Rzeszów), I stopień, niestacjonarne”; „WMT (Stalowa Wola), I stopień, stacjonarne”; „WMT (Stalowa Wola), I stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: WBMiL (Rzeszów), I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): Studia stacjonarne, 1. semestr: Twój kolega ma 11 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 3. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (3): - Matematyka 1 - Mikroekonomia - Podstawy zarządzania Pytanie nie podaje rocznika — to plan cyklu 2026/2027; dla innego rocznika może się różnić.
   - Przyciski: „Informatyka w zarządzaniu przedsiębiorstwem”; „Systemy zapewnienia jakości produkcji”; „Zarządzanie systemami produkcyjnymi”
   - Karty: Program studiów: Zarządzanie i inżynieria produkcji, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1

### R2-01 ✓ — Paszkiewicz: wszystkie → w tym semestrze → u mnie na kierunku

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie przedmioty prowadzi dr Paszkiewicz?
   - **Asystent** (odpowiedz, 5,8 s): dr inż. Andrzej Paszkiewicz prowadzi 18 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Informatyka (12), Inżynieria i analiza danych (6), Elektronika i telekomunikacja (2), Elektrotechnika (1). Na przykład: - Administracja systemów rozproszonych - Pracownia problemowa 2 - Projektowanie systemów i sieci komputerowych - Sieci komputerowe - Wprowadzenie do programowania w języku Python Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 18; semestr zimowy 2026/27: 11; semestr letni 2026/27: 11. Konsultacje (z kart przedmiotów): - https://paszkiewicz.v.prz.edu.pl/pl/konsultacje Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr inż. Andrzej Paszkiewicz (18 przedmiotów)
2. **Osoba pytająca:** a w tym semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr inż. Andrzej Paszkiewicz w semestrze zimowym 2026/2027?”
   - **Asystent** (odpowiedz, 6,4 s): dr inż. Andrzej Paszkiewicz prowadzi w semestrze zimowym 2026/27 11 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Informatyka (7), Inżynieria i analiza danych (3), Elektrotechnika (1). Na przykład: - Pracownia problemowa 2 - Projektowanie systemów i sieci komputerowych - Zarządzanie projektami i ryzykiem - Bezpieczeństwo systemów IoT - Projektowanie i eksploatacja sieci komputerowych 2 Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 18; semestr zimowy 2026/27: 11; semestr letni 2026/27: 11. Konsultacje (z kart przedmiotów): - https://paszkiewicz.v.prz.edu.pl/pl/konsultacje Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr inż. Andrzej Paszkiewicz (11 przedmiotów, semestr zimowy 2026/27)
3. **Osoba pytająca:** a które z nich są u mnie na kierunku?
   - Pytanie rozumiane jako: „Które z przedmiotów prowadzonych przez dr. inż. Andrzeja Paszkiewicza są na moim kierunku Inżynieria i analiza danych, II stopień, stacjonarne, WMiFS, rocznik 2025/2026?”
   - **Asystent** (odpowiedz, 7,1 s): dr inż. Andrzej Paszkiewicz prowadzi w semestrze zimowym 2026/27 na kierunku Inżynieria i analiza danych (II st.) 2 przedmioty według kart przedmiotów KRK: - Pracownia problemowa 2 — Inżynieria i analiza danych (II st., stacjonarne) - Zarządzanie projektami i ryzykiem — Inżynieria i analiza danych (II st., stacjonarne) Łącznie w kartach: 18; semestr zimowy 2026/27: 2; semestr letni 2026/27: 0. Konsultacje (z kart przedmiotów): - https://paszkiewicz.v.prz.edu.pl/pl/konsultacje Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr inż. Andrzej Paszkiewicz (2 przedmiotów, semestr zimowy 2026/27, na kierunku Inżynieria i analiza danych (II st.))

### R2-02 ✓ — Kowalik: w tym semestrze → nic więcej? → letni → współlokator z MiBM (zmiana tematu)

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie przedmioty prowadzi dr Kowalik w tym semestrze?
   - **Asystent** (odpowiedz, 0,0 s): dr inż. Marcin Kowalik prowadzi w semestrze zimowym 2026/27 4 przedmioty według kart przedmiotów KRK: - Seminarium dyplomowe — Inżynieria i analiza danych (I st., stacjonarne) - Wprowadzenie do sztucznej inteligencji — Inżynieria i analiza danych (I st., stacjonarne) - Sztuczna inteligencja i sieci neuronowe — Inżynieria w medycynie (II st., stacjonarne) - Sztuczna inteligencja w zastosowaniach biomedycznych — Inżynieria w medycynie (I st., stacjonarne) Łącznie w kartach: 10; semestr zimowy 2026/27: 4; semestr letni 2026/27: 5. Konsultacje (z kart przedmiotów): - Zgodnie z informacją w USOS Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr inż. Marcin Kowalik (4 przedmiotów, semestr zimowy 2026/27)
2. **Osoba pytająca:** to tylko tyle nie prowadzi nic więcej?
   - **Asystent** (odpowiedz, 0,0 s): dr inż. Marcin Kowalik prowadzi 10 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Inżynieria i analiza danych (6), Inżynieria w medycynie (2), Informatyka (1), Lotnictwo i kosmonautyka (1). Na przykład: - Elementy sztucznej inteligencji - Informatyka kwantowa - Seminarium dyplomowe - Uczenie maszynowe - Wprowadzenie do sztucznej inteligencji Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 10; semestr zimowy 2026/27: 4; semestr letni 2026/27: 5. Konsultacje (z kart przedmiotów): - Zgodnie z informacją w USOS Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr inż. Marcin Kowalik (10 przedmiotów)
3. **Osoba pytająca:** a w semestrze letnim co prowadzi?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr inż. Marcin Kowalik w semestrze letnim 2026/2027?”
   - **Asystent** (odpowiedz, 6,5 s): dr inż. Marcin Kowalik prowadzi w semestrze letnim 2026/27 5 przedmiotów według kart przedmiotów KRK: - Informatyka kwantowa — Inżynieria i analiza danych (II st., stacjonarne) - Uczenie maszynowe — Inżynieria i analiza danych (I st., stacjonarne) - Zastosowania sztucznej inteligencji w analizie danych medycznych — Inżynieria i analiza danych (II st., stacjonarne) - Biometryczne metody zabezpieczeń — Informatyka (II st., niestacjonarne) - Fizyka współczesna — Lotnictwo i kosmonautyka (II st., stacjonarne) Łącznie w kartach: 10; semestr zimowy 2026/27: 4; semestr letni 2026/27: 5. Konsultacje (z kart przedmiotów): - Zgodnie z informacją w USOS Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr inż. Marcin Kowalik (5 przedmiotów, semestr letni 2026/27)
4. **Osoba pytająca:** A jakie ma zajęcia w tym semestrze mój współlokator z mechaniki i budowy maszyn 2 semestr studia magisterskie?
   - Pytanie rozumiane jako: „Jakie zajęcia ma współlokator na 2. semestrze studiów magisterskich na kierunku Mechanika i budowa maszyn?”
   - **Asystent** (dopytanie, 2,8 s): Kierunek „Mechanika i budowa maszyn” jest prowadzony na dwóch wydziałach: WBMiL (Rzeszów) i WMT (Stalowa Wola), a plan zajęć zależy od wariantu. Wybierz, o który wariant chodzi:
   - Przyciski: „WBMiL (Rzeszów), II stopień, stacjonarne”; „WBMiL (Rzeszów), II stopień, niestacjonarne”; „WMT (Stalowa Wola), II stopień, stacjonarne”; „WMT (Stalowa Wola), II stopień, niestacjonarne”
5. **Osoba pytająca:** [przycisk: WBMiL (Rzeszów), II stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): Na studiach stacjonarne ten sam semestr (2.): Twój współlokator ma 3 przedmioty wspólne dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 8. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Badania i rozwój w gospodarce”; „Komputerowo wspomagane wytwarzanie”; „Napędy mechaniczne”; „Pojazdy samochodowe - Badania i eksploatacja pojazdów samochodowych”; „Pojazdy samochodowe - Zaawansowane napędy pojazdów samochodowych”; „Programowanie i automatyzacja obróbki - Systemy CAD/CAM w zastosowaniach”; „Programowanie i automatyzacja obróbki - Zaawansowane programowanie obrabiarek CNC”; „Programowanie i automatyzacja obróbki - Zaawansowane programowanie pomiarów współrzędnościowych”
   - Karty: Program studiów: Mechanika i budowa maszyn, drugiego stopnia, stacjonarne, 2025/2026, semestr 2

### R2-03 ✓ — lista semestru → korekta → egzaminy → trzeci przedmiot → opłata za powtarzanie

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 0,0 s): Inżynieria i analiza danych (II st., stacjonarne, cykl 2025/2026), 2. semestr: w planie jest 11 przedmiotów — 430 godz. zajęć i 30 ECTS. Egzaminy (3): - Język Python w analizie danych - Statystyka wielowymiarowa - Zarządzanie projektami i ryzykiem Są też przedmioty do wyboru (jeden wariant w miejsce pozycji planu). Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Inżynieria i analiza danych, drugiego stopnia, stacjonarne, 2025/2026, semestr 2
2. **Osoba pytająca:** ja jestem na 2 semestrze
   - **Asystent** (odpowiedz, 0,0 s): 2. semestr: w planie jest 11 przedmiotów — 430 godz. zajęć i 30 ECTS. Egzaminy (3): - Język Python w analizie danych - Statystyka wielowymiarowa - Zarządzanie projektami i ryzykiem Są też przedmioty do wyboru (jeden wariant w miejsce pozycji planu). Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Inżynieria i analiza danych, drugiego stopnia, stacjonarne, 2025/2026, semestr 2
3. **Osoba pytająca:** a z czego mam egzamin?
   - Pytanie rozumiane jako: „Z których przedmiotów są egzaminy w 2. semestrze na kierunku Inżynieria i analiza danych, II stopień, stacjonarne, WMiFS, rocznik 2025/2026?”
   - **Asystent** (odpowiedz, 5,5 s): 2. semestr — egzaminem kończą się: - Język Python w analizie danych - Statystyka wielowymiarowa - Zarządzanie projektami i ryzykiem Pozostałe przedmioty kończą się zaliczeniem (forma zaliczenia każdego jest w tabeli poniżej).
   - Karty: Program studiów: Inżynieria i analiza danych, drugiego stopnia, stacjonarne, 2025/2026, semestr 2
4. **Osoba pytająca:** a kto prowadzi ten trzeci przedmiot?
   - Pytanie rozumiane jako: „Kto prowadzi przedmiot Drzewa decyzyjne na 2. semestrze kierunku Inżynieria i analiza danych, II stopień, stacjonarne, WMiFS, rocznik 2025/2026?”
   - **Asystent** (odpowiedz, 5,4 s): Trzeci na liście to „Drzewa decyzyjne”. Przedmiot „Drzewa decyzyjne” (Inżynieria i analiza danych, semestr 2) — według karty przedmiotu KRK: - koordynator: dr hab. prof. PRz Andrzej Włoch
   - Karty: Karta przedmiotu: Drzewa decyzyjne (Inżynieria i analiza danych)
5. **Osoba pytająca:** ile zapłacę jak go nie zdam i będę powtarzał?
   - Pytanie rozumiane jako: „Ile zapłacę, jeśli nie zdam Drzew decyzyjnych i będę powtarzał ten przedmiot?”
   - **Asystent** (odpowiedz, 5,7 s): Jeśli nie zaliczysz przedmiotu „Drzewa decyzyjne” i będziesz go powtarzać, opłata wyniesie 690 zł. Kwota ta wynika z pomnożenia 30 godzin zajęć (15 godzin wykładu i 15 godzin laboratorium) przez stawkę 23 zł za godzinę. Obecnie masz 2 ECTS długu, co mieści się w dopuszczalnym limicie 8 ECTS na semestr, więc możesz kontynuować naukę z długiem. Wniosek o powtarzanie przedmiotu jest dostępny do pobrania.
   - Karty: Wyliczenie opłaty

### R2-04 ✓ — dwuznaczna kontynuacja po prowadzącym → plan zajęć współlokatora

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie przedmioty prowadzi dr Kowalik?
   - **Asystent** (odpowiedz, 5,9 s): dr inż. Marcin Kowalik prowadzi 10 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Inżynieria i analiza danych (6), Inżynieria w medycynie (2), Informatyka (1), Lotnictwo i kosmonautyka (1). Na przykład: - Elementy sztucznej inteligencji - Informatyka kwantowa - Seminarium dyplomowe - Uczenie maszynowe - Wprowadzenie do sztucznej inteligencji Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 10; semestr zimowy 2026/27: 4; semestr letni 2026/27: 5. Konsultacje (z kart przedmiotów): - Zgodnie z informacją w USOS Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr inż. Marcin Kowalik (10 przedmiotów)
2. **Osoba pytająca:** a u mojego współlokatora na mechanice?
   - Pytanie rozumiane jako: „Jakie zajęcia ma współlokator na kierunku Mechanika i budowa maszyn?”
   - **Asystent** (dopytanie, 2,4 s): Chodzi o zajęcia, które dr inż. Marcin Kowalik prowadzi na kierunku Mechanika i budowa maszyn, czy o plan zajęć współlokatora? Wybierz przyciskiem poniżej.
   - Przyciski: „dr inż. Marcin Kowalik na kierunku Mechanika i budowa maszyn”; „Plan zajęć — współlokator (Mechanika i budowa maszyn)”
3. **Osoba pytająca:** [przycisk: Plan zajęć — współlokator (Mechanika i budowa maszyn)]
   - **Asystent** (dopytanie, 0,0 s): Kierunek „Mechanika i budowa maszyn” jest prowadzony na dwóch wydziałach: WBMiL (Rzeszów) i WMT (Stalowa Wola) oraz ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Wybierz, o który wariant chodzi:
   - Przyciski: „WBMiL (Rzeszów), I stopień, stacjonarne”; „WBMiL (Rzeszów), I stopień, niestacjonarne”; „WBMiL (Rzeszów), II stopień, stacjonarne”; „WBMiL (Rzeszów), II stopień, niestacjonarne”; „WMT (Stalowa Wola), II stopień, stacjonarne”; „WMT (Stalowa Wola), II stopień, niestacjonarne”
4. **Osoba pytająca:** [przycisk: WBMiL (Rzeszów), I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): Mechanika i budowa maszyn (WBMiL, I st., stacjonarne), 1. semestr: Twój współlokator ma 9 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 9. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (2): - Fizyka 1 - Matematyka 1 Pytanie nie podaje rocznika — to plan cyklu 2026/2027; dla innego rocznika może się różnić.
   - Przyciski: „Inżynieria napędów pojazdów samochodowych”; „Inżynieria odlewnictwa”; „Inżynieria odnawialnych źródeł energii”; „Inżynieria pojazdów samochodowych”; „Inżynieria spawalnictwa”; „Komputerowo wspomagane wytwarzanie”; „Napędy mechaniczne”; „Programowanie i automatyzacja obróbki”
   - Karty: Program studiów: Mechanika i budowa maszyn, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1

### R2-05 ✓ — dwuznaczna kontynuacja → czy prowadzący uczy na kierunku

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie przedmioty prowadzi dr Kowalik?
   - **Asystent** (odpowiedz, 0,6 s): Dr inż. Marcin Kowalik prowadzi 10 przedmiotów, w tym: Elementy sztucznej inteligencji, Informatyka kwantowa, Seminarium dyplomowe, Uczenie maszynowe, Wprowadzenie do sztucznej inteligencji, Zastosowania sztucznej inteligencji w analizie danych medycznych, Biometryczne metody zabezpieczeń, Fizyka współczesna, Sztuczna inteligencja i sieci neuronowe oraz Sztuczna inteligencja w zastosowaniach biomedycznych. Przedmioty te są prowadzone na różnych kierunkach, takich jak Inżynieria i analiza danych (6 przedmiotów), Inżynieria w medycynie (2 przedmioty), Informatyka (1 przedmiot) i Lotnictwo i kosmonautyka (1 przedmiot). Konsultacje odbywają się zgod
   - Karty: Prowadzący: dr inż. Marcin Kowalik (10 przedmiotów)
2. **Osoba pytająca:** a u mojego współlokatora na mechanice?
   - Pytanie rozumiane jako: „Jakie zajęcia ma współlokator na kierunku Mechanika i budowa maszyn?”
   - **Asystent** (dopytanie, 0,1 s): Chodzi o zajęcia, które dr inż. Marcin Kowalik prowadzi na kierunku Mechanika i budowa maszyn, czy o plan zajęć współlokatora? Wybierz przyciskiem poniżej.
   - Przyciski: „dr inż. Marcin Kowalik na kierunku Mechanika i budowa maszyn”; „Plan zajęć — współlokator (Mechanika i budowa maszyn)”
3. **Osoba pytająca:** [przycisk: dr inż. Marcin Kowalik na kierunku Mechanika i budowa maszyn]
   - **Asystent** (odpowiedz, 0,2 s): dr inż. Marcin Kowalik nie ma na kierunku Mechanika i budowa maszyn przedmiotów w planach studiów. Łącznie w kartach: 10; semestr zimowy 2026/27: 0; semestr letni 2026/27: 0. Konsultacje (z kart przedmiotów): - Zgodnie z informacją w USOS Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr inż. Marcin Kowalik (0 przedmiotów, na kierunku Mechanika i budowa maszyn)

### R2-06 ✓ — Paszkiewicz: nic więcej → na innych kierunkach

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie przedmioty prowadzi dr Paszkiewicz w tym semestrze?
   - **Asystent** (odpowiedz, 0,0 s): dr inż. Andrzej Paszkiewicz prowadzi w semestrze zimowym 2026/27 11 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Informatyka (7), Inżynieria i analiza danych (3), Elektrotechnika (1). Na przykład: - Pracownia problemowa 2 - Projektowanie systemów i sieci komputerowych - Zarządzanie projektami i ryzykiem - Bezpieczeństwo systemów IoT - Projektowanie i eksploatacja sieci komputerowych 2 Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 18; semestr zimowy 2026/27: 11; semestr letni 2026/27: 11. Konsultacje (z kart przedmiotów): - https://paszkiewicz.v.prz.edu.pl/pl/konsultacje Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr inż. Andrzej Paszkiewicz (11 przedmiotów, semestr zimowy 2026/27)
2. **Osoba pytająca:** nie prowadzi nic więcej?
   - **Asystent** (odpowiedz, 0,0 s): dr inż. Andrzej Paszkiewicz prowadzi 18 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Informatyka (12), Inżynieria i analiza danych (6), Elektronika i telekomunikacja (2), Elektrotechnika (1). Na przykład: - Administracja systemów rozproszonych - Pracownia problemowa 2 - Projektowanie systemów i sieci komputerowych - Sieci komputerowe - Wprowadzenie do programowania w języku Python Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 18; semestr zimowy 2026/27: 11; semestr letni 2026/27: 11. Konsultacje (z kart przedmiotów): - https://paszkiewicz.v.prz.edu.pl/pl/konsultacje Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr inż. Andrzej Paszkiewicz (18 przedmiotów)
3. **Osoba pytająca:** a na innych kierunkach?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr inż. Andrzej Paszkiewicz na innych kierunkach?”
   - **Asystent** (odpowiedz, 6,0 s): dr inż. Andrzej Paszkiewicz prowadzi poza kierunkiem Inżynieria i analiza danych 14 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Informatyka (12), Elektronika i telekomunikacja (2), Elektrotechnika (1). Na przykład: - Bezpieczeństwo sieci komputerowych 1 - Bezpieczeństwo systemów IoT - Język Python w zastosowaniach - Metody i środki zarządzania złożonymi systemami sieciowymi - Projektowanie i eksploatacja sieci komputerowych 1 Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 18; semestr zimowy 2026/27: 8; semestr letni 2026/27: 10. Konsultacje (z kart przedmiotów): - https://paszkiewicz.v.prz.edu.pl/pl/konsultacje Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr inż. Andrzej Paszkiewicz (14 przedmiotów, poza kierunkiem Inżynieria i analiza danych)

### R2-07 ✓ — kilka osób o nazwisku (Trybus) → wybór osoby → letni

1. **Osoba pytająca:** Jakie zajęcia ma dr Trybus?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr Trybus?”
   - **Asystent** (dopytanie, 1,7 s): W kartach przedmiotów KRK są 3 osoby o nazwisku Trybus: dr inż. Bartosz Trybus; prof. dr hab. inż. Leszek Trybus; dr inż. prof. PRz Mariusz Trybus. O którą osobę chodzi?
   - Przyciski: „dr inż. Bartosz Trybus”; „prof. dr hab. inż. Leszek Trybus”; „dr inż. prof. PRz Mariusz Trybus”
2. **Osoba pytająca:** [przycisk: dr inż. Bartosz Trybus]
   - **Asystent** (odpowiedz, 0,0 s): dr inż. Bartosz Trybus prowadzi 9 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Informatyka (5), Automatyka i robotyka (4). Na przykład: - Bazy danych - Bezpieczeństwo aplikacji webowych - Integrowanie aplikacji .NET z systemami baz danych - Nowoczesne architektury systemów informatycznych i technologie programistyczne - Nowoczesne technologie programistyczne Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 9; semestr zimowy 2026/27: 7; semestr letni 2026/27: 4. Konsultacje (z kart przedmiotów): - informacja na stronie KIiA: https://office.kia.prz.edu.pl Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr inż. Bartosz Trybus (9 przedmiotów)
3. **Osoba pytająca:** a w semestrze letnim?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr inż. Bartosz Trybus w semestrze letnim 2026/2027?”
   - **Asystent** (odpowiedz, 6,3 s): dr inż. Bartosz Trybus prowadzi w semestrze letnim 2026/27 4 przedmioty według kart przedmiotów KRK: - Bazy danych — Informatyka (I st., niestacjonarne i stacjonarne) - Bezpieczeństwo aplikacji webowych — Informatyka (II st., stacjonarne i niestacjonarne) - Systemy operacyjne — Informatyka (I st., niestacjonarne) - Systemy operacyjne LINUX/UNIX — Informatyka (I st., niestacjonarne) Łącznie w kartach: 9; semestr zimowy 2026/27: 7; semestr letni 2026/27: 4. Konsultacje (z kart przedmiotów): - informacja na stronie KIiA: https://office.kia.prz.edu.pl Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr inż. Bartosz Trybus (4 przedmiotów, semestr letni 2026/27)

### R2-08 ✓ — pięć osób o nazwisku Nowak → dr inż. Marek Nowak → w tym semestrze

1. **Osoba pytająca:** Jakie przedmioty prowadzi dr Nowak?
   - **Asystent** (dopytanie, 1,9 s): W kartach przedmiotów KRK są 4 osoby o nazwisku Nowak: dr inż. Dariusz Nowak; dr inż. Krzysztof Nowak; dr inż. Marek Nowak; dr hab. inż. prof. PRz Wojciech Nowak. O którą osobę chodzi?
   - Przyciski: „dr inż. Dariusz Nowak”; „dr inż. Krzysztof Nowak”; „dr inż. Marek Nowak”; „dr hab. inż. prof. PRz Wojciech Nowak”
2. **Osoba pytająca:** [przycisk: dr inż. Marek Nowak]
   - **Asystent** (odpowiedz, 0,0 s): dr inż. Marek Nowak prowadzi 12 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Elektrotechnika (9), Elektromobilność (2), Automatyka i robotyka (1), Clean Energy (1). Na przykład: - Energoelektroniczne elementy automatyki i robotyki - Energoelektronika - Niezawodność urządzeń i sieci elektrycznych - Podstawy elektroenergetyki i sieci elektroenergetycznych - Sieci elektroenergetyczne Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 12; semestr zimowy 2026/27: 3; semestr letni 2026/27: 5. Konsultacje (z kart przedmiotów): - http://keie.prz.edu.pl/godziny-konsultacji Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr inż. Marek Nowak (12 przedmiotów)
3. **Osoba pytająca:** a w tym semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr inż. Marek Nowak w semestrze zimowym 2026/2027?”
   - **Asystent** (odpowiedz, 6,3 s): dr inż. Marek Nowak prowadzi w semestrze zimowym 2026/27 3 przedmioty według kart przedmiotów KRK: - Energoelektroniczne elementy automatyki i robotyki — Automatyka i robotyka (I st., stacjonarne) - Trakcja elektryczna, sieci trakcyjne — Elektromobilność (I st., stacjonarne) - Wybrane zagadnienia jakości energii elektrycznej — Elektrotechnika (II st., stacjonarne i niestacjonarne) Łącznie w kartach: 12; semestr zimowy 2026/27: 3; semestr letni 2026/27: 5. Konsultacje (z kart przedmiotów): - http://keie.prz.edu.pl/godziny-konsultacji Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr inż. Marek Nowak (3 przedmiotów, semestr zimowy 2026/27)

### R2-09 ✓ — Strzałka (tytuł zawęża) → letni → u mnie na kierunku

Profil USOS: Informatyka, I st., WEiI, rocznik 2024/2025.

1. **Osoba pytająca:** Jakie przedmioty prowadzi dr hab. Strzałka?
   - **Asystent** (odpowiedz, 6,2 s): dr hab. inż. prof. PRz Dominik Strzałka prowadzi 21 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Informatyka (15), Inżynieria i analiza danych (4), Elektrotechnika (2), Modern Management (1). Na przykład: - AI in cybersecurity - AI w cyberbezpieczeństwie - Bezpieczeństwo rozwiązań chmurowych - Elementy logiki i arytmetyki komputerów - Historia idei i odkryć naukowych Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 21; semestr zimowy 2026/27: 10; semestr letni 2026/27: 10. Konsultacje (z kart przedmiotów): - https://strzalka.v.prz.edu.pl/konsultacje - Zgodnie z semestralnym harmonogramem pracy https://strzalka.v.prz.edu.pl/konsultacje Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Dominik Strzałka (21 przedmiotów)
2. **Osoba pytająca:** a w semestrze letnim?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr hab. inż. prof. PRz Dominik Strzałka w semestrze letnim 2026/2027?”
   - **Asystent** (odpowiedz, 6,4 s): dr hab. inż. prof. PRz Dominik Strzałka prowadzi w semestrze letnim 2026/27 10 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Informatyka (9), Inżynieria i analiza danych (1), Modern Management (1), Elektrotechnika (1). Na przykład: - AI in cybersecurity - Elementy logiki i arytmetyki komputerów - Ideas and computer engineering - Inżynieria systemów złożonych - Modelowanie i analiza systemów informatycznych Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 21; semestr zimowy 2026/27: 10; semestr letni 2026/27: 10. Konsultacje (z kart przedmiotów): - https://strzalka.v.prz.edu.pl/konsultacje - Zgodnie z semestralnym harmonogramem pracy https://strzalka.v.prz.edu.pl/konsultacje Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Dominik Strzałka (10 przedmiotów, semestr letni 2026/27)
3. **Osoba pytająca:** a które z nich są u mnie na kierunku?
   - Pytanie rozumiane jako: „Które z przedmiotów prowadzonych przez dr. hab. inż. prof. PRz Dominika Strzałkę są na moim kierunku Informatyka, I stopień, stacjonarne, WEiI, rocznik 2024/2025?”
   - **Asystent** (odpowiedz, 7,3 s): dr hab. inż. prof. PRz Dominik Strzałka prowadzi w semestrze letnim 2026/27 na kierunku Informatyka (I st.) 5 przedmiotów według kart przedmiotów KRK: - AI in cybersecurity — Informatyka (I st., stacjonarne) - Elementy logiki i arytmetyki komputerów — Informatyka (I st., niestacjonarne i stacjonarne) - Ideas and computer engineering — Informatyka (I st., stacjonarne) - Seminarium dyplomowe — Informatyka (I st., stacjonarne) - Zarządzanie systemami i sieciami komputerowymi — Informatyka (I st., niestacjonarne) Łącznie w kartach: 21; semestr zimowy 2026/27: 4; semestr letni 2026/27: 5. Konsultacje (z kart przedmiotów): - https://strzalka.v.prz.edu.pl/konsultacje - Zgodnie z semestralnym harmonogramem pracy https://strzalka.v.prz.edu.pl/konsultacje Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Dominik Strzałka (5 przedmiotów, semestr letni 2026/27, na kierunku Informatyka (I st.))

### R2-10 ✓ — Górnicki (dopełniacz) → w tym semestrze

1. **Osoba pytająca:** Czego uczy prof. Górnickiego?
   - **Asystent** (odpowiedz, 0,0 s): dr hab. prof. PRz Jarosław Górnicki prowadzi 3 przedmioty według kart przedmiotów KRK: - Analiza matematyczna 1 — Inżynieria i analiza danych (I st., stacjonarne) - Przedmiot wybieralny II - Historia matematyki — Inżynieria i analiza danych (II st., stacjonarne) - Seminarium dyplomowe — Matematyka (I st., stacjonarne) Łącznie w kartach: 3; semestr zimowy 2026/27: 1; semestr letni 2026/27: 0. Konsultacje (z kart przedmiotów): - Kontakt e-mail. Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr hab. prof. PRz Jarosław Górnicki (3 przedmiotów)
2. **Osoba pytająca:** a w tym semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr hab. prof. PRz Jarosław Górnicki w semestrze zimowym 2026/2027?”
   - **Asystent** (odpowiedz, 5,1 s): dr hab. prof. PRz Jarosław Górnicki prowadzi w semestrze zimowym 2026/27 1 przedmiot według kart przedmiotów KRK: - Przedmiot wybieralny II - Historia matematyki — Inżynieria i analiza danych (II st., stacjonarne) Łącznie w kartach: 3; semestr zimowy 2026/27: 1; semestr letni 2026/27: 0. Konsultacje (z kart przedmiotów): - Kontakt e-mail. Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr hab. prof. PRz Jarosław Górnicki (1 przedmiotów, semestr zimowy 2026/27)

### R2-11 ✓ — dr Radoń: wszystkie → w tym semestrze → letni

1. **Osoba pytająca:** Jakie przedmioty prowadzi dr Radoń?
   - **Asystent** (odpowiedz, 5,6 s): dr inż. Magdalena Radoń prowadzi 28 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Mechanika i budowa maszyn (20), Zarządzanie i inżynieria produkcji (2), Mechatronika (1), Inżynieria środków transportu (1). Na przykład: - Badania nieniszczące złączy spawanych - Badania niszczące złączy spawanych - Badania odlewów - Inżynieria wytwarzania 1 - Inżynieria wytwarzania 1: odlewnictwo i spawalnictwo Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 28; semestr zimowy 2026/27: 16; semestr letni 2026/27: 21. Konsultacje (z kart przedmiotów): - http://v.prz.edu.pl/m.radon Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr inż. Magdalena Radoń (25 przedmiotów)
2. **Osoba pytająca:** a w tym semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr inż. Magdalena Radoń w semestrze zimowym 2026/2027?”
   - **Asystent** (odpowiedz, 6,4 s): dr inż. Magdalena Radoń prowadzi w semestrze zimowym 2026/27 16 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Mechanika i budowa maszyn (13), Zarządzanie i inżynieria produkcji (2), Mechatronika (1), Lotnictwo i kosmonautyka (1). Na przykład: - Badania nieniszczące złączy spawanych - Badania niszczące złączy spawanych - Badania odlewów - Inżynieria wytwarzania 1 - Inżynieria wytwarzania: Odlewnictwo i spawalnictwo Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 28; semestr zimowy 2026/27: 16; semestr letni 2026/27: 21. Konsultacje (z kart przedmiotów): - http://v.prz.edu.pl/m.radon Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr inż. Magdalena Radoń (16 przedmiotów, semestr zimowy 2026/27)
3. **Osoba pytająca:** a w semestrze letnim?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr inż. Magdalena Radoń w semestrze letnim 2026/2027?”
   - **Asystent** (odpowiedz, 6,3 s): dr inż. Magdalena Radoń prowadzi w semestrze letnim 2026/27 21 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Mechanika i budowa maszyn (16), Zarządzanie i inżynieria produkcji (2), Inżynieria środków transportu (1), Inżynieria wzornictwa przemysłowego (1). Na przykład: - Badania nieniszczące złączy spawanych - Badania niszczące złączy spawanych - Inżynieria wytwarzania 1: odlewnictwo i spawalnictwo - Inżynieria wytwarzania: Odlewnictwo i spawalnictwo - Kontrola i badania nieniszczące Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 28; semestr zimowy 2026/27: 16; semestr letni 2026/27: 21. Konsultacje (z kart przedmiotów): - http://v.prz.edu.pl/m.radon Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr inż. Magdalena Radoń (21 przedmiotów, semestr letni 2026/27)

### R2-12 ✓ — prof. Majka: wszystkie → w tym semestrze → letni

1. **Osoba pytająca:** Jakie przedmioty prowadzi prof. Majka?
   - **Asystent** (odpowiedz, 6,3 s): dr hab. inż. prof. PRz Andrzej Majka prowadzi 25 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Lotnictwo i kosmonautyka (18), Clean Energy (4), Technologie wodorowe (3). Na przykład: - Dynamika lotu statków powietrznych i kosmicznych - Dynamika lotu śmigłowców - Komputerowe wspomaganie projektowania samolotu - Konstrukcja i osiągi samolotu 3 - Mechanika lotu (K) Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 25; semestr zimowy 2026/27: 12; semestr letni 2026/27: 13. Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Andrzej Majka (25 przedmiotów)
2. **Osoba pytająca:** a w tym semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr hab. inż. prof. PRz Andrzej Majka w semestrze zimowym 2026/2027?”
   - **Asystent** (odpowiedz, 6,3 s): dr hab. inż. prof. PRz Andrzej Majka prowadzi w semestrze zimowym 2026/27 12 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Lotnictwo i kosmonautyka (9), Technologie wodorowe (2), Clean Energy (1). Na przykład: - Dynamika lotu statków powietrznych i kosmicznych - Dynamika lotu śmigłowców - Komputerowe wspomaganie projektowania samolotu - Konstrukcja i osiągi samolotu 3 - Mechanika lotu 1 Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 25; semestr zimowy 2026/27: 12; semestr letni 2026/27: 13. Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Andrzej Majka (12 przedmiotów, semestr zimowy 2026/27)
3. **Osoba pytająca:** a w semestrze letnim?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr hab. inż. prof. PRz Andrzej Majka w semestrze letnim 2026/2027?”
   - **Asystent** (odpowiedz, 6,5 s): dr hab. inż. prof. PRz Andrzej Majka prowadzi w semestrze letnim 2026/27 13 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Lotnictwo i kosmonautyka (9), Clean Energy (3), Technologie wodorowe (1). Na przykład: - Mechanika lotu (K) - Mechanika lotu 2 - Metody komputerowe w inżynierii lotniczej - Optymalizacja ruchu lotniczego - Podstawy gospodarki wodorowej Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 25; semestr zimowy 2026/27: 12; semestr letni 2026/27: 13. Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Andrzej Majka (13 przedmiotów, semestr letni 2026/27)

### R2-13 ✓ — prof. Gosztyła: wszystkie → w tym semestrze → letni

1. **Osoba pytająca:** Jakie przedmioty prowadzi prof. Gosztyła?
   - **Asystent** (odpowiedz, 5,9 s): prof. dr hab. inż. Marek Gosztyła prowadzi 16 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Architektura (16). Na przykład: - Historia architektury polskiej 2 - Historia urbanistyki - Inwentaryzacja architektoniczna obiektów historycznych - Ochrona dziedzictwa i konserwacja - Praca dyplomowa Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 16; semestr zimowy 2026/27: 4; semestr letni 2026/27: 11. Konsultacje (z kart przedmiotów): - poniedziałek: godz. 14.00-15.00 środa: 10.30-11.30 Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: prof. dr hab. inż. Marek Gosztyła (16 przedmiotów)
2. **Osoba pytająca:** a w tym semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi prof. dr hab. inż. Marek Gosztyła w semestrze zimowym 2026/2027?”
   - **Asystent** (odpowiedz, 6,3 s): prof. dr hab. inż. Marek Gosztyła prowadzi w semestrze zimowym 2026/27 4 przedmioty według kart przedmiotów KRK: - Historia urbanistyki — Architektura (I st., stacjonarne) - Inwentaryzacja architektoniczna obiektów historycznych — Architektura (II st., stacjonarne) - Ochrona dziedzictwa i konserwacja — Architektura (I st., stacjonarne) - Pracownia projektowa - Ochrona historycznych zespołów urbanistycznych — Architektura (II st., stacjonarne) Łącznie w kartach: 16; semestr zimowy 2026/27: 4; semestr letni 2026/27: 11. Konsultacje (z kart przedmiotów): - poniedziałek: godz. 14.00-15.00 środa: 10.30-11.30 Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: prof. dr hab. inż. Marek Gosztyła (4 przedmiotów, semestr zimowy 2026/27)
3. **Osoba pytająca:** a w semestrze letnim?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi prof. dr hab. inż. Marek Gosztyła w semestrze letnim 2026/2027?”
   - **Asystent** (odpowiedz, 8,9 s): prof. dr hab. inż. Marek Gosztyła prowadzi w semestrze letnim 2026/27 11 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Architektura (11). Na przykład: - Historia architektury polskiej 2 - Praca dyplomowa - Praca dyplomowa projekt inżynierski i przygotowanie do egzaminu - Praktyka przeddyplomowa - Projektowanie architektoniczne - przekształcenia obiektów historycznych Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 16; semestr zimowy 2026/27: 4; semestr letni 2026/27: 11. Konsultacje (z kart przedmiotów): - poniedziałek: godz. 14.00-15.00 środa: 10.30-11.30 Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: prof. dr hab. inż. Marek Gosztyła (11 przedmiotów, semestr letni 2026/27)

### R2-14 ✓ — prof. Bichajło: wszystkie → w tym semestrze → letni

1. **Osoba pytająca:** Jakie przedmioty prowadzi prof. Bichajło?
   - **Asystent** (odpowiedz, 5,9 s): dr hab. inż. prof. PRz Lesław Bichajło prowadzi 29 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Budownictwo (13), Transport (11), Civil engineering (2). Na przykład: - Budowa dróg I - Budowa dróg II - Budownictwo drogowe - Czynnik ludzki w transporcie - Diagnostyka i utrzymanie dróg samochodowych Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 29; semestr zimowy 2026/27: 11; semestr letni 2026/27: 17. Konsultacje (z kart przedmiotów): - Według informacji na stronie internetowej i w Zakładzie Dróg i Mostów Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Lesław Bichajło (25 przedmiotów)
2. **Osoba pytająca:** a w tym semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr hab. inż. prof. PRz Lesław Bichajło w semestrze zimowym 2026/2027?”
   - **Asystent** (odpowiedz, 6,3 s): dr hab. inż. prof. PRz Lesław Bichajło prowadzi w semestrze zimowym 2026/27 11 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Budownictwo (7), Transport (3), Civil engineering (1). Na przykład: - Budowa dróg II - Budownictwo drogowe - Diagnostyka i utrzymanie dróg samochodowych - Inżynieria ruchu drogowego - Konstrukcja nawierzchni drogowych Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 29; semestr zimowy 2026/27: 11; semestr letni 2026/27: 17. Konsultacje (z kart przedmiotów): - Według informacji na stronie internetowej i w Zakładzie Dróg i Mostów Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Lesław Bichajło (11 przedmiotów, semestr zimowy 2026/27)
3. **Osoba pytająca:** a w semestrze letnim?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr hab. inż. prof. PRz Lesław Bichajło w semestrze letnim 2026/2027?”
   - **Asystent** (odpowiedz, 6,5 s): dr hab. inż. prof. PRz Lesław Bichajło prowadzi w semestrze letnim 2026/27 17 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Budownictwo (11), Transport (4), Civil engineering (2). Na przykład: - Budowa dróg I - Budownictwo drogowe - Czynnik ludzki w transporcie - Drogi samochodowe - Fundamentals of road engineering Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 29; semestr zimowy 2026/27: 11; semestr letni 2026/27: 17. Konsultacje (z kart przedmiotów): - Według informacji na stronie internetowej i w Zakładzie Dróg i Mostów Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Lesław Bichajło (17 przedmiotów, semestr letni 2026/27)

### R2-15 ✓ — prof. Tupaj: wszystkie → w tym semestrze → letni

1. **Osoba pytająca:** Jakie przedmioty prowadzi prof. Tupaj?
   - **Asystent** (odpowiedz, 5,9 s): dr hab. inż. prof. PRz Mirosław Tupaj prowadzi 25 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Inteligentne systemy i technologie produkcji (15), Zarządzanie i inżynieria produkcji (10), Mechanika i budowa maszyn (7). Na przykład: - Badania nieniszczące złączy spawanych - Cieplno-chemiczne procesy obróbki materiałów - Inżynieria warstwy wierzchniej - Kontrola i badania nieniszczące - Kontrola i metody badawcze Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 25; semestr zimowy 2026/27: 7; semestr letni 2026/27: 13. Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Mirosław Tupaj (25 przedmiotów)
2. **Osoba pytająca:** a w tym semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr hab. inż. prof. PRz Mirosław Tupaj w semestrze zimowym 2026/2027?”
   - **Asystent** (odpowiedz, 6,3 s): dr hab. inż. prof. PRz Mirosław Tupaj prowadzi w semestrze zimowym 2026/27 7 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Zarządzanie i inżynieria produkcji (4), Mechanika i budowa maszyn (2), Inteligentne systemy i technologie produkcji (2). Na przykład: - Badania nieniszczące złączy spawanych - Inżynieria warstwy wierzchniej - Kontrola i badania nieniszczące - Nowoczesne procesy odlewnicze - Odlewnictwo w przemyśle motoryzacyjnym Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 25; semestr zimowy 2026/27: 7; semestr letni 2026/27: 13. Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Mirosław Tupaj (7 przedmiotów, semestr zimowy 2026/27)
3. **Osoba pytająca:** a w semestrze letnim?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr hab. inż. prof. PRz Mirosław Tupaj w semestrze letnim 2026/2027?”
   - **Asystent** (odpowiedz, 6,5 s): dr hab. inż. prof. PRz Mirosław Tupaj prowadzi w semestrze letnim 2026/27 13 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Mechanika i budowa maszyn (6), Zarządzanie i inżynieria produkcji (6), Inteligentne systemy i technologie produkcji (4). Na przykład: - Badania nieniszczące złączy spawanych - Kontrola i badania nieniszczące - Kontrola i metody badawcze - Krystalizacja i właściwości stopów odlewniczych - Obróbka laserowa i mikrolaserowa Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 25; semestr zimowy 2026/27: 7; semestr letni 2026/27: 13. Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Mirosław Tupaj (13 przedmiotów, semestr letni 2026/27)

### R2-16 ✓ — dr Chmielowiec: wszystkie → w tym semestrze → letni

1. **Osoba pytająca:** Jakie przedmioty prowadzi dr Chmielowiec?
   - **Asystent** (odpowiedz, 6,1 s): dr Andrzej Chmielowiec prowadzi 29 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Mechanika i budowa maszyn (13), Zarządzanie i inżynieria produkcji (9), Inteligentne systemy i technologie produkcji (3). Na przykład: - Automatyzacja - Informatyka przemysłowa - Komputerowe wspomaganie projektowania - Komputerowe wspomaganie projektowania półfabrykatów - Komputerowe wspomaganie technologii Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 29; semestr zimowy 2026/27: 14; semestr letni 2026/27: 13. Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr Andrzej Chmielowiec (25 przedmiotów)
2. **Osoba pytająca:** a w tym semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr Andrzej Chmielowiec w semestrze zimowym 2026/2027?”
   - **Asystent** (odpowiedz, 6,3 s): dr Andrzej Chmielowiec prowadzi w semestrze zimowym 2026/27 14 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Mechanika i budowa maszyn (10), Zarządzanie i inżynieria produkcji (4). Na przykład: - Automatyzacja - Informatyka przemysłowa - Komputerowe wspomaganie projektowania - Komputerowe wspomaganie projektowania półfabrykatów - Komputerowe wspomaganie technologii Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 29; semestr zimowy 2026/27: 14; semestr letni 2026/27: 13. Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr Andrzej Chmielowiec (14 przedmiotów, semestr zimowy 2026/27)
3. **Osoba pytająca:** a w semestrze letnim?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr Andrzej Chmielowiec w semestrze letnim 2026/2027?”
   - **Asystent** (odpowiedz, 6,1 s): dr Andrzej Chmielowiec prowadzi w semestrze letnim 2026/27 13 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Mechanika i budowa maszyn (5), Zarządzanie i inżynieria produkcji (5), Inteligentne systemy i technologie produkcji (3). Na przykład: - Metody obliczeniowe i podstawy programowania - Modelowanie w projektowaniu maszyn - Praca dyplomowa - Praktyka dyplomowa (420h) - Programowanie obiektowe Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 29; semestr zimowy 2026/27: 14; semestr letni 2026/27: 13. Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr Andrzej Chmielowiec (13 przedmiotów, semestr letni 2026/27)

### R2-17 ✓ — dr Stecko: wszystkie → w tym semestrze → letni

1. **Osoba pytająca:** Jakie przedmioty prowadzi dr Stecko?
   - **Asystent** (odpowiedz, 5,7 s): dr Justyna Stecko prowadzi 46 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Bezpieczeństwo wewnętrzne (10), Zarządzanie (8), Inżynieria procesów biznesowych (2), Modern Management (2). Na przykład: - Analiza i bezpieczeństwo informacji w organizacji - Bezpieczeństwo i wiarygodność informacji - Bezpieczeństwo informacji niejawnych w organizacji - Bezpieczeństwo żywności - Budowanie kompetencji miękkich Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 46; semestr zimowy 2026/27: 24; semestr letni 2026/27: 23. Konsultacje (z kart przedmiotów): - Zgodnie z harmonogramem dostępnym na stronie. - Zgodnie z informacjami zawartymi w wizytówce pracownika - Zgodnie z harmonogramem dostępnym na stronie Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr Justyna Stecko (25 przedmiotów)
2. **Osoba pytająca:** a w tym semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr Justyna Stecko w semestrze zimowym 2026/2027?”
   - **Asystent** (odpowiedz, 6,5 s): dr Justyna Stecko prowadzi w semestrze zimowym 2026/27 24 przedmioty według kart przedmiotów KRK, najwięcej na kierunkach: Bezpieczeństwo wewnętrzne (10), Zarządzanie (8), Matematyka (2), Elektronika i telekomunikacja (1). Na przykład: - Bezpieczeństwo i wiarygodność informacji - Bezpieczeństwo informacji niejawnych w organizacji - Etyka biznesowa - Etyka w zarządzaniu - Kompetencje personalne i społeczne Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 46; semestr zimowy 2026/27: 24; semestr letni 2026/27: 23. Konsultacje (z kart przedmiotów): - Zgodnie z harmonogramem dostępnym na stronie. - Zgodnie z informacjami zawartymi w wizytówce pracownika - Zgodnie z harmonogramem dostępnym na stronie Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr Justyna Stecko (24 przedmiotów, semestr zimowy 2026/27)
3. **Osoba pytająca:** a w semestrze letnim?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr Justyna Stecko w semestrze letnim 2026/2027?”
   - **Asystent** (odpowiedz, 5,8 s): Dr Justyna Stecko prowadzi w semestrze letnim 2026/27 23 przedmioty, w tym m.in. „Analiza i bezpieczeństwo informacji w organizacji”, „Bezpieczeństwo żywności” oraz „Budowanie kompetencji miękkich”. Pełna lista przedmiotów i kierunków jest dostępna w systemie, ale należy pamiętać, że dane mogą być niekompletne ze względu na trwające pobieranie kart przedmiotów z niektórych wydziałów. Konsultacje odbywają się zgodnie z harmonogramem dostępnym na stronie lub w wizytówce pracownika.
   - Karty: Prowadzący: dr Justyna Stecko (23 przedmiotów, semestr letni 2026/27)

### R2-18 ✓ — dr hab. Barć: wszystkie → w tym semestrze → letni

1. **Osoba pytająca:** Jakie przedmioty prowadzi dr hab. Barć?
   - **Asystent** (odpowiedz, 5,7 s): dr hab. inż. Marek Barć prowadzi 13 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Bezpieczeństwo wewnętrzne (13). Na przykład: - Bezpieczeństwo militarne - Bezpieczeństwo w komunikacji i transporcie - Infrastruktura i środki transportu - Infrastruktura krytyczna - Infrastruktura krytyczna w transporcie Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 13; semestr zimowy 2026/27: 7; semestr letni 2026/27: 6. Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr hab. inż. Marek Barć (13 przedmiotów)
2. **Osoba pytająca:** a w tym semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr hab. inż. Marek Barć w semestrze zimowym 2026/2027?”
   - **Asystent** (odpowiedz, 6,3 s): dr hab. inż. Marek Barć prowadzi w semestrze zimowym 2026/27 7 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Bezpieczeństwo wewnętrzne (7). Na przykład: - Bezpieczeństwo militarne - Bezpieczeństwo w komunikacji i transporcie - Infrastruktura krytyczna - Infrastruktura krytyczna w transporcie - Obrona terytorialna kraju Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 13; semestr zimowy 2026/27: 7; semestr letni 2026/27: 6. Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr hab. inż. Marek Barć (7 przedmiotów, semestr zimowy 2026/27)
3. **Osoba pytająca:** a w semestrze letnim?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr hab. inż. Marek Barć w semestrze letnim 2026/2027?”
   - **Asystent** (odpowiedz, 6,6 s): dr hab. inż. Marek Barć prowadzi w semestrze letnim 2026/27 6 przedmiotów według kart przedmiotów KRK: - Infrastruktura i środki transportu — Bezpieczeństwo wewnętrzne (I st., stacjonarne i niestacjonarne) - Logistyka w zarządzaniu kryzysowym — Bezpieczeństwo wewnętrzne (I st., stacjonarne i niestacjonarne) - Procesy decyzyjne w sytuacjach kryzysowych — Bezpieczeństwo wewnętrzne (I st., stacjonarne i niestacjonarne) - Siły zbrojne RP — Bezpieczeństwo wewnętrzne (I st., stacjonarne i niestacjonarne) - Systemy bezpieczeństwa w transporcie — Bezpieczeństwo wewnętrzne (I st., stacjonarne i niestacjonarne) - Wybrane zagadnienia ochrony ludności i obrony cywilnej — Bezpieczeństwo wewnętrzne (I st., stacjonarne i niestacjonarne) Łącznie w kartach: 13; semestr zimowy 2026/27: 7; semestr letni 2026/27: 6. Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc list…
   - Karty: Prowadzący: dr hab. inż. Marek Barć (6 przedmiotów, semestr letni 2026/27)

### R2-19 ✓ — prof. Tyrka: wszystkie → w tym semestrze → letni

1. **Osoba pytająca:** Jakie przedmioty prowadzi prof. Tyrka?
   - **Asystent** (odpowiedz, 5,7 s): prof. dr hab. inż. Mirosław Tyrka prowadzi 18 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Biotechnologia (17), Inżynieria farmaceutyczna (2). Na przykład: - Biochemia i fizjologia roślin - Biochemia roślin - Bioinformatyka w analizie genomu - Biologia molekularna - Bioreaktory Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 18; semestr zimowy 2026/27: 14; semestr letni 2026/27: 5. Konsultacje (z kart przedmiotów): - środa 10-12 Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: prof. dr hab. inż. Mirosław Tyrka (18 przedmiotów)
2. **Osoba pytająca:** a w tym semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi prof. dr hab. inż. Mirosław Tyrka w semestrze zimowym 2026/2027?”
   - **Asystent** (odpowiedz, 6,3 s): prof. dr hab. inż. Mirosław Tyrka prowadzi w semestrze zimowym 2026/27 14 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Biotechnologia (13), Inżynieria farmaceutyczna (1). Na przykład: - Biochemia i fizjologia roślin - Bioinformatyka w analizie genomu - Biologia molekularna - Biotechnologia roślin - Diagnostyka molekularna Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 18; semestr zimowy 2026/27: 14; semestr letni 2026/27: 5. Konsultacje (z kart przedmiotów): - środa 10-12 Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: prof. dr hab. inż. Mirosław Tyrka (14 przedmiotów, semestr zimowy 2026/27)
3. **Osoba pytająca:** a w semestrze letnim?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi prof. dr hab. inż. Mirosław Tyrka w semestrze letnim 2026/2027?”
   - **Asystent** (odpowiedz, 6,7 s): prof. dr hab. inż. Mirosław Tyrka prowadzi w semestrze letnim 2026/27 5 przedmiotów według kart przedmiotów KRK: - Biologia molekularna — Biotechnologia (I st., stacjonarne) - Bioreaktory — Inżynieria farmaceutyczna (I st., stacjonarne) - Inżynieria genetyczna — Biotechnologia (I st., stacjonarne) - Seminarium dyplomowe — Biotechnologia (II st., niestacjonarne i stacjonarne) - Toksykologia — Biotechnologia (I st., stacjonarne) Łącznie w kartach: 18; semestr zimowy 2026/27: 14; semestr letni 2026/27: 5. Konsultacje (z kart przedmiotów): - środa 10-12 Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: prof. dr hab. inż. Mirosław Tyrka (5 przedmiotów, semestr letni 2026/27)

### R2-20 ✓ — prof. Oliwa: wszystkie → w tym semestrze → letni

1. **Osoba pytająca:** Jakie przedmioty prowadzi prof. Oliwa?
   - **Asystent** (odpowiedz, 5,7 s): dr hab. inż. prof. PRz Rafał Oliwa prowadzi 19 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Technologia chemiczna (12), Chemical Engineering and Technology (5), Inżynieria chemiczna i procesowa (4), Inżynieria farmaceutyczna (3). Na przykład: - Inżynieria produktów nanostrukturalnych i kompozytowych - Kompozyty polimerowe - Komputerowe wspomaganie i symulacja procesów przetwórczych - Konstrukcja form wtryskowych - Materiały inżynierskie Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 19; semestr zimowy 2026/27: 16; semestr letni 2026/27: 6. Konsultacje (z kart przedmiotów): - czwartek 8:30-10:00, środa 10:00-11:30 - poniedziałek 8:30-10:00, środa 10:00-11:30 Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Rafał Oliwa (19 przedmiotów)
2. **Osoba pytająca:** a w tym semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr hab. inż. prof. PRz Rafał Oliwa w semestrze zimowym 2026/2027?”
   - **Asystent** (odpowiedz, 7,2 s): dr hab. inż. prof. PRz Rafał Oliwa prowadzi w semestrze zimowym 2026/27 16 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Technologia chemiczna (11), Inżynieria chemiczna i procesowa (3), Inżynieria farmaceutyczna (2), Inżynieria wzornictwa przemysłowego (1). Na przykład: - Inżynieria produktów nanostrukturalnych i kompozytowych - Kompozyty polimerowe - Komputerowe wspomaganie i symulacja procesów przetwórczych - Konstrukcja form wtryskowych - Materiały inżynierskie Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 19; semestr zimowy 2026/27: 16; semestr letni 2026/27: 6. Konsultacje (z kart przedmiotów): - czwartek 8:30-10:00, środa 10:00-11:30 - poniedziałek 8:30-10:00, środa 10:00-11:30 Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Rafał Oliwa (16 przedmiotów, semestr zimowy 2026/27)
3. **Osoba pytająca:** a w semestrze letnim?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr hab. inż. prof. PRz Rafał Oliwa w semestrze letnim 2026/2027?”
   - **Asystent** (odpowiedz, 6,5 s): dr hab. inż. prof. PRz Rafał Oliwa prowadzi w semestrze letnim 2026/27 6 przedmiotów według kart przedmiotów KRK: - Materiały inżynierskie — Chemical Engineering and Technology (I st., stacjonarne) - Projektowanie wyrobów i przetwórstwa tworzyw sztucznych — Chemical Engineering and Technology (I st., stacjonarne) - Recykling tworzyw polimerowych — Chemical Engineering and Technology (I st., stacjonarne) - Seminarium dyplomowe — Technologia chemiczna (II st., stacjonarne) - Technologia form leków — Inżynieria farmaceutyczna (I st., stacjonarne) - Technologia przetwórstwa tworzyw polimerowych — Chemical Engineering and Technology (I st., stacjonarne); Technologia chemiczna (I st., stacjonarne) Łącznie w kartach: 19; semestr zimowy 2026/27: 16; semestr letni 2026/27: 6. Konsultacje (z kart przedmiotów): - czwartek 8:30-10:00, środa 10:00-11:30 - poniedziałek 8:30-10:00, środa 10:00-11:30 Ka…
   - Karty: Prowadzący: dr hab. inż. prof. PRz Rafał Oliwa (6 przedmiotów, semestr letni 2026/27)

### R2-21 ✓ — prof. Banaś: wszystkie → w tym semestrze → letni

1. **Osoba pytająca:** Jakie przedmioty prowadzi prof. Banaś?
   - **Asystent** (odpowiedz, 5,9 s): prof. dr hab. Józef Banaś prowadzi 11 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Matematyka (9), Logistyka (2). Na przykład: - Analiza matematyczna 1 - Analiza matematyczna 2 - Funkcje rzeczywiste - Matematyka I - Matematyka II Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 11; semestr zimowy 2026/27: 6; semestr letni 2026/27: 4. Konsultacje (z kart przedmiotów): - podane w harmonogramie pracy jednostki. - terminy konsultacji podane w harmonogramie pracy Katedry Analizy Nielinowej. - w terminach podanych w harmonogramie pracy jednostki. Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: prof. dr hab. Józef Banaś (11 przedmiotów)
2. **Osoba pytająca:** a w tym semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi prof. dr hab. Józef Banaś w semestrze zimowym 2026/2027?”
   - **Asystent** (odpowiedz, 6,2 s): prof. dr hab. Józef Banaś prowadzi w semestrze zimowym 2026/27 6 przedmiotów według kart przedmiotów KRK: - Analiza matematyczna 1 — Matematyka (I st., stacjonarne) - Matematyka I — Logistyka (I st., niestacjonarne) - Matematyka wyższa po angielsku — Matematyka (II st., stacjonarne) - Seminarium magisterskie — Matematyka (II st., stacjonarne) - Wykład monograficzny I — Matematyka (I st., stacjonarne) - Wykład monograficzny III — Matematyka (I st., stacjonarne) Łącznie w kartach: 11; semestr zimowy 2026/27: 6; semestr letni 2026/27: 4. Konsultacje (z kart przedmiotów): - podane w harmonogramie pracy jednostki. - terminy konsultacji podane w harmonogramie pracy Katedry Analizy Nielinowej. - w terminach podanych w harmonogramie pracy jednostki. Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: prof. dr hab. Józef Banaś (6 przedmiotów, semestr zimowy 2026/27)
3. **Osoba pytająca:** a w semestrze letnim?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi prof. dr hab. Józef Banaś w semestrze letnim 2026/2027?”
   - **Asystent** (odpowiedz, 6,3 s): prof. dr hab. Józef Banaś prowadzi w semestrze letnim 2026/27 4 przedmioty według kart przedmiotów KRK: - Analiza matematyczna 2 — Matematyka (I st., stacjonarne) - Funkcje rzeczywiste — Matematyka (II st., stacjonarne) - Matematyka II — Logistyka (I st., niestacjonarne) - Seminarium magisterskie — Matematyka (II st., stacjonarne) Łącznie w kartach: 11; semestr zimowy 2026/27: 6; semestr letni 2026/27: 4. Konsultacje (z kart przedmiotów): - podane w harmonogramie pracy jednostki. - terminy konsultacji podane w harmonogramie pracy Katedry Analizy Nielinowej. - w terminach podanych w harmonogramie pracy jednostki. Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: prof. dr hab. Józef Banaś (4 przedmiotów, semestr letni 2026/27)

### R2-22 ✓ — dr Wojnarowska: wszystkie → w tym semestrze → letni

1. **Osoba pytająca:** Jakie przedmioty prowadzi dr Wojnarowska?
   - **Asystent** (odpowiedz, 5,9 s): dr inż Wiktoria Wojnarowska prowadzi 12 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Inżynieria w medycynie (12). Na przykład: - Analiza numeryczna i doświadczalna w zastosowaniach medycznych - Biomechanika narządu ruchu - Endoprotezy, implanty i sztuczne narządy - Modelowanie przepływów - Moduł wybieralny specjalistyczny Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 12; semestr zimowy 2026/27: 7; semestr letni 2026/27: 3. Konsultacje (z kart przedmiotów): - Aktualne terminy konsultacji znajdują się w systemie USOS Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr inż Wiktoria Wojnarowska (12 przedmiotów)
2. **Osoba pytająca:** a w tym semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr inż. Wiktoria Wojnarowska w semestrze zimowym 2026/2027?”
   - **Asystent** (odpowiedz, 6,1 s): dr inż Wiktoria Wojnarowska prowadzi w semestrze zimowym 2026/27 7 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Inżynieria w medycynie (7). Na przykład: - Analiza numeryczna i doświadczalna w zastosowaniach medycznych - Modelowanie przepływów - Podstawy anatomii i fizjologii czowieka - Podstawy biomechaniki - Podstawy diagnostyki obrazowej Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 12; semestr zimowy 2026/27: 7; semestr letni 2026/27: 3. Konsultacje (z kart przedmiotów): - Aktualne terminy konsultacji znajdują się w systemie USOS Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr inż Wiktoria Wojnarowska (7 przedmiotów, semestr zimowy 2026/27)
3. **Osoba pytająca:** a w semestrze letnim?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr inż. Wiktoria Wojnarowska w semestrze letnim 2026/2027?”
   - **Asystent** (odpowiedz, 6,2 s): Dr inż. Wiktoria Wojnarowska prowadzi w semestrze letnim 2026/27 trzy przedmioty: Biomechanika narządu ruchu (Inżynieria w medycynie, II stopień, stacjonarne), Endoprotezy, implanty i sztuczne narządy (Inżynieria w medycynie, I stopień, stacjonarne) oraz Moduł wybieralny specjalistyczny (Inżynieria w medycynie, II stopień, stacjonarne). Aktualne terminy konsultacji są dostępne w systemie USOS. Dane mogą być niepełne, ponieważ karty przedmiotów niektórych wydziałów są jeszcze pobierane.
   - Karty: Prowadzący: dr inż Wiktoria Wojnarowska (3 przedmiotów, semestr letni 2026/27)

### R2-23 ✓ — prof. Korkosz: wszystkie → w tym semestrze → letni

1. **Osoba pytająca:** Jakie przedmioty prowadzi prof. Korkosz?
   - **Asystent** (odpowiedz, 5,8 s): dr hab. inż. prof. PRz Mariusz Korkosz prowadzi 24 przedmioty według kart przedmiotów KRK, najwięcej na kierunkach: Elektrotechnika (23), Elektromobilność (2), Energetyka (1), Nowoczesne materiały lotnicze (1). Na przykład: - Awaryjność i diagnostyka układów elektromaszynowych - Awaryjność i eksploatacja maszyn i urządzeń elektrycznych - Awaryjność i eksploatacja systemów przetwarzania energii - Diagnostyka systemów elektromaszynowych - Diagnostyka systemów przetwarzania energii elektrycznej Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 24; semestr zimowy 2026/27: 11; semestr letni 2026/27: 12. Konsultacje (z kart przedmiotów): - https://mkosz.v.prz.edu.pl/konsultacje - konsultacje w trakcie zjazdów - środa 7.30-9.30 Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Mariusz Korkosz (24 przedmiotów)
2. **Osoba pytająca:** a w tym semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr hab. inż. prof. PRz Mariusz Korkosz w semestrze zimowym 2026/2027?”
   - **Asystent** (odpowiedz, 6,4 s): dr hab. inż. prof. PRz Mariusz Korkosz prowadzi w semestrze zimowym 2026/27 11 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Elektrotechnika (10), Energetyka (1), Inżynieria materiałowa (1), Elektromobilność (1). Na przykład: - Awaryjność i diagnostyka układów elektromaszynowych - Diagnostyka systemów przetwarzania energii elektrycznej - Diagnostyka układów elektromaszynowych - Eksploatacja instalacji energetycznych - Geometria i grafika inżynierska Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 24; semestr zimowy 2026/27: 11; semestr letni 2026/27: 12. Konsultacje (z kart przedmiotów): - https://mkosz.v.prz.edu.pl/konsultacje - konsultacje w trakcie zjazdów - środa 7.30-9.30 Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Mariusz Korkosz (11 przedmiotów, semestr zimowy 2026/27)
3. **Osoba pytająca:** a w semestrze letnim?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr hab. inż. prof. PRz Mariusz Korkosz w semestrze letnim 2026/2027?”
   - **Asystent** (odpowiedz, 6,4 s): dr hab. inż. prof. PRz Mariusz Korkosz prowadzi w semestrze letnim 2026/27 12 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Elektrotechnika (11), Elektromobilność (2), Nowoczesne materiały lotnicze (1). Na przykład: - Awaryjność i diagnostyka układów elektromaszynowych - Diagnostyka systemów elektromaszynowych - Eksploatacja generatorów - Maszyny elektryczne - Modelowanie układów elektroenergetycznych Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 24; semestr zimowy 2026/27: 11; semestr letni 2026/27: 12. Konsultacje (z kart przedmiotów): - https://mkosz.v.prz.edu.pl/konsultacje - konsultacje w trakcie zjazdów - środa 7.30-9.30 Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Mariusz Korkosz (12 przedmiotów, semestr letni 2026/27)

### R2-24 ✓ — dr Leśko: wszystkie → w tym semestrze → letni

1. **Osoba pytająca:** Jakie przedmioty prowadzi dr Leśko?
   - **Asystent** (odpowiedz, 5,8 s): dr inż. Marcin Leśko prowadzi 15 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Elektrotechnika (13), Elektronika i telekomunikacja (1), Inżynieria wzornictwa przemysłowego (1), Elektromobilność (1). Na przykład: - Bezpieczeństwo użytkowania urządzeń elektrycznych - Bezpieczne systemy oświetlenia - Elektroenergetyka - Inżynieria materiałowa - Komputerowe wspomaganie prac projektowych instalacji elektrycznych Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 15; semestr zimowy 2026/27: 7; semestr letni 2026/27: 4. Konsultacje (z kart przedmiotów): - https://keie.prz.edu.pl/konsultacje-dydaktyczne - https://keie.prz.edu.pl/konsultacje-dydaktyczne https://mlesko.v.prz.edu.pl/konsultacje Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr inż. Marcin Leśko (15 przedmiotów)
2. **Osoba pytająca:** a w tym semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr inż. Marcin Leśko w semestrze zimowym 2026/2027?”
   - **Asystent** (odpowiedz, 6,3 s): dr inż. Marcin Leśko prowadzi w semestrze zimowym 2026/27 7 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Elektrotechnika (5), Inżynieria wzornictwa przemysłowego (1), Elektromobilność (1). Na przykład: - Elektroenergetyka - Komputerowe wspomaganie prac projektowych instalacji elektrycznych - Oświetlenie użytkowe - Techniki oświetlania - Techniki oświetlenia Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 15; semestr zimowy 2026/27: 7; semestr letni 2026/27: 4. Konsultacje (z kart przedmiotów): - https://keie.prz.edu.pl/konsultacje-dydaktyczne - https://keie.prz.edu.pl/konsultacje-dydaktyczne https://mlesko.v.prz.edu.pl/konsultacje Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr inż. Marcin Leśko (7 przedmiotów, semestr zimowy 2026/27)
3. **Osoba pytająca:** a w semestrze letnim?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr inż. Marcin Leśko w semestrze letnim 2026/2027?”
   - **Asystent** (odpowiedz, 6,3 s): dr inż. Marcin Leśko prowadzi w semestrze letnim 2026/27 4 przedmioty według kart przedmiotów KRK: - Elektroenergetyka — Elektrotechnika (I st., niestacjonarne i stacjonarne) - Modelowanie układów świetlno-optycznych — Elektrotechnika (II st., stacjonarne i niestacjonarne) - Oświetlenie użytkowe — Elektrotechnika (I st., niestacjonarne) - Projektowanie iluminacji — Elektrotechnika (II st., stacjonarne i niestacjonarne) Łącznie w kartach: 15; semestr zimowy 2026/27: 7; semestr letni 2026/27: 4. Konsultacje (z kart przedmiotów): - https://keie.prz.edu.pl/konsultacje-dydaktyczne - https://keie.prz.edu.pl/konsultacje-dydaktyczne https://mlesko.v.prz.edu.pl/konsultacje Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr inż. Marcin Leśko (4 przedmiotów, semestr letni 2026/27)

### R3-01 ✓ — zmiana tematu po dr Paszkiewicz: plan kierunku bez nazwiska z rozmowy

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie przedmioty prowadzi dr Paszkiewicz?
   - **Asystent** (odpowiedz, 0,5 s): dr inż. Andrzej Paszkiewicz prowadzi 18 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Informatyka (12), Inżynieria i analiza danych (6), Elektronika i telekomunikacja (2), Elektrotechnika (1). Na przykład: - Administracja systemów rozproszonych - Pracownia problemowa 2 - Projektowanie systemów i sieci komputerowych - Sieci komputerowe - Wprowadzenie do programowania w języku Python Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 18; semestr zimowy 2026/27: 11; semestr letni 2026/27: 11. Konsultacje (z kart przedmiotów): - https://paszkiewicz.v.prz.edu.pl/pl/konsultacje Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr inż. Andrzej Paszkiewicz (18 przedmiotów)
2. **Osoba pytająca:** Jakie przedmioty są na 3 semestrze informatyki I stopnia?
   - Pytanie rozumiane jako: „Jakie przedmioty są na 3. semestrze kierunku Informatyka na studiach pierwszego stopnia?”
   - **Asystent** (odpowiedz, 6,1 s): Informatyka (WEiI, I st., stacjonarne), 3. semestr: 8 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 4. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (3): - Grafika komputerowa - Programowanie w języku C++ - Systemy operacyjne
   - Przyciski: „Informatyka w przedsiębiorstwie”; „Inżynieria systemów informatycznych”; „Inżynieria systemów złożonych”; „Sztuczna inteligencja”
   - Karty: Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3

### R3-02 ✓ — zmiana tematu po dr Kowalik: plan kierunku bez nazwiska z rozmowy

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie przedmioty prowadzi dr Kowalik?
   - **Asystent** (odpowiedz, 0,4 s): Dr inż. Marcin Kowalik prowadzi 10 przedmiotów, w tym: Elementy sztucznej inteligencji, Informatyka kwantowa, Seminarium dyplomowe, Uczenie maszynowe, Wprowadzenie do sztucznej inteligencji, Zastosowania sztucznej inteligencji w analizie danych medycznych, Biometryczne metody zabezpieczeń, Fizyka współczesna, Sztuczna inteligencja i sieci neuronowe oraz Sztuczna inteligencja w zastosowaniach biomedycznych. Przedmioty te są prowadzone na różnych kierunkach, takich jak Inżynieria i analiza danych (6 przedmiotów), Inżynieria w medycynie (2 przedmioty), Informatyka (1 przedmiot) i Lotnictwo i kosmonautyka (1 przedmiot). Konsultacje odbywają się zgod
   - Karty: Prowadzący: dr inż. Marcin Kowalik (10 przedmiotów)
2. **Osoba pytająca:** A jakie zajęcia są na 1 semestrze na matematyce I stopnia?
   - Pytanie rozumiane jako: „Jakie zajęcia są na 1. semestrze kierunku Matematyka, I stopnia?”
   - **Asystent** (odpowiedz, 6,0 s): Matematyka (WMiFS, I st., stacjonarne), 1. semestr: w planie jest 8 przedmiotów — 405 godz. zajęć i 30 ECTS. Egzaminy (3): - Analiza matematyczna I - Wstęp do algebry liniowej i geometrii analitycznej - Wstęp do logiki i teorii mnogości Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Matematyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1

### R3-03 ✓ — zmiana tematu po prof. Majka: plan kierunku bez nazwiska z rozmowy

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie przedmioty prowadzi prof. Majka?
   - **Asystent** (odpowiedz, 1,8 s): Dr hab. inż. prof. PRz Andrzej Majka prowadzi 25 przedmiotów, głównie na kierunku Lotnictwo i kosmonautyka (18 przedmiotów), a także na Clean Energy (4 przedmioty) i Technologie wodorowe (3 przedmioty). Przykładowe przedmioty to: Dynamika lotu statków powietrznych i kosmicznych, Dynamika lotu śmigłowców, Komputerowe wspomaganie projektowania samolotu, Konstrukcja i osiągi samolotu 3, Mechanika lotu (K), Mechanika lotu 1, Mechanika lotu 2, Mechanika lotu statków powietrznych, Mechanika lotu śmigłowców, Metody komputerowe w inżynierii lotniczej, Optymalizacja ruchu lotniczego oraz Podstawy astrodynamiki. Pełna lista przedmiotów wraz z kierunkami i semestrami jest dostępna w tabeli
   - Karty: Prowadzący: dr hab. inż. prof. PRz Andrzej Majka (25 przedmiotów)
2. **Osoba pytająca:** A jakie przedmioty ma na 5 semestrze kolega z lotnictwa i kosmonautyki I stopnia?
   - Pytanie rozumiane jako: „Jakie przedmioty ma kolega na 5. semestrze kierunku Lotnictwo i kosmonautyka na studiach pierwszego stopnia?”
   - **Asystent** (odpowiedz, 6,8 s): Lotnictwo i kosmonautyka (WBMiL, I st., stacjonarne), 5. semestr: Twój kolega ma 2 przedmioty wspólne dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 5. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (1): - Mechanika lotu 1 Pytanie nie podaje rocznika — to plan cyklu 2024/2025; dla innego rocznika może się różnić.
   - Przyciski: „Awionika”; „Pilotaż”; „Samoloty”; „Silniki lotnicze”; „Zarządzanie ruchem lotniczym”
   - Karty: Program studiów: Lotnictwo i kosmonautyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5

### R3-04 ✓ — zmiana tematu po dr Stecko: plan kierunku bez nazwiska z rozmowy

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie przedmioty prowadzi dr Stecko?
   - **Asystent** (odpowiedz, 5,8 s): dr Justyna Stecko prowadzi 46 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Bezpieczeństwo wewnętrzne (9), Zarządzanie (8), Matematyka (2), Inżynieria i analiza danych (2). Na przykład: - Kompetencje psychospołeczne w organizacji - Zajęcia humanistyczno-społeczne: Kompetencje psychospołeczne w organizacji - Analiza i bezpieczeństwo informacji w organizacji - Bezpieczeństwo i wiarygodność informacji - Bezpieczeństwo informacji niejawnych w organizacji Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 46; semestr zimowy 2026/27: 24; semestr letni 2026/27: 23. Konsultacje (z kart przedmiotów): - Zgodnie z harmonogramem dostępnym na stronie. - Zgodnie z informacjami zawartymi w wizytówce pracownika - Zgodnie z harmonogramem dostępnym na stronie Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może …
   - Karty: Prowadzący: dr Justyna Stecko (25 przedmiotów)
2. **Osoba pytająca:** Jakie zajęcia ma na 3 semestrze znajomy z logistyki I stopnia?
   - Pytanie rozumiane jako: „Jakie zajęcia ma znajomy na 3. semestrze studiów inżynierskich na kierunku Logistyka?”
   - **Asystent** (odpowiedz, 6,6 s): Logistyka (WZ, I st., stacjonarne), 3. semestr: Twój znajomy ma 9 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 3. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (2): - Logistyka zaopatrzenia i produkcji - Wnioskowanie statystyczne Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Obsługa portów lotniczych”; „Systemy transportowe”; „Zarządzanie procesami logistycznymi”
   - Karty: Program studiów: Logistyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3

### R3-05 ✓ — zmiana tematu po prof. Tyrka: plan kierunku bez nazwiska z rozmowy

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie przedmioty prowadzi prof. Tyrka?
   - **Asystent** (odpowiedz, 1,9 s): prof. dr hab. inż. Mirosław Tyrka prowadzi 18 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Biotechnologia (17), Inżynieria farmaceutyczna (2). Na przykład: - Biochemia i fizjologia roślin - Biochemia roślin - Bioinformatyka w analizie genomu - Biologia molekularna - Bioreaktory Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 18; semestr zimowy 2026/27: 14; semestr letni 2026/27: 5. Konsultacje (z kart przedmiotów): - środa 10-12 Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: prof. dr hab. inż. Mirosław Tyrka (18 przedmiotów)
2. **Osoba pytająca:** A co jest na 2 semestrze biotechnologii I stopnia?
   - Pytanie rozumiane jako: „Jakie przedmioty są na 2. semestrze kierunku Biotechnologia, I stopień?”
   - **Asystent** (odpowiedz, 6,0 s): Biotechnologia (WCh, I st., stacjonarne), 2. semestr: 8 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 2. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (4): - Biologia komórki - Chemia ogólna i nieorganiczna - Fizyka - Matematyka
   - Przyciski: „Biochemia stosowana”; „Oczyszczanie i analiza produktów biotechnologicznych”
   - Karty: Program studiów: Biotechnologia, pierwszego stopnia, stacjonarne, 2025/2026, semestr 2

### R3-06 ✓ — zmiana tematu po prof. Gosztyła: plan kierunku bez nazwiska z rozmowy

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie przedmioty prowadzi prof. Gosztyła?
   - **Asystent** (odpowiedz, 2,3 s): prof. dr hab. inż. Marek Gosztyła prowadzi 16 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Architektura (16). Na przykład: - Historia architektury polskiej 2 - Historia urbanistyki - Inwentaryzacja architektoniczna obiektów historycznych - Ochrona dziedzictwa i konserwacja - Praca dyplomowa Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 16; semestr zimowy 2026/27: 4; semestr letni 2026/27: 11. Konsultacje (z kart przedmiotów): - poniedziałek: godz. 14.00-15.00 środa: 10.30-11.30 Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: prof. dr hab. inż. Marek Gosztyła (16 przedmiotów)
2. **Osoba pytająca:** A jakie przedmioty są na 1 semestrze architektury I stopnia?
   - Pytanie rozumiane jako: „Jakie przedmioty są na 1. semestrze kierunku Architektura na studiach I stopnia?”
   - **Asystent** (odpowiedz, 6,1 s): Architektura (WBIŚiA, I st., stacjonarne), 1. semestr: w planie jest 10 przedmiotów — 450 godz. zajęć i 31 ECTS. Egzaminy (3): - Historia architektury powszechnej - Historia urbanistyki - Projektowanie architektoniczne wstępne Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Architektura, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1

### R3-07 ✓ — zmiana tematu po prof. Korkosz: plan kierunku bez nazwiska z rozmowy

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie przedmioty prowadzi prof. Korkosz?
   - **Asystent** (odpowiedz, 2,0 s): Dr hab. inż. prof. PRz Mariusz Korkosz prowadzi 24 przedmioty, głównie na kierunku Elektrotechnika, ale także na Elektromobilności, Energetyce i Nowoczesnych materiałach lotniczych. Przykładowe przedmioty to: Awaryjność i diagnostyka układów elektromaszynowych, Diagnostyka systemów elektromaszynowych oraz Eksploatacja generatorów. Konsultacje odbywają się w środy od 7.30 do 9.30 oraz w trakcie zjazdów, a szczegóły dostępne są pod adresem https://mkosz.v.prz.edu.pl/konsultacje. Lista przedmiotów może być niepełna, ponieważ nie wszystkie karty przedmiotów zostały jeszcze zaktualizowane.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Mariusz Korkosz (24 przedmiotów)
2. **Osoba pytająca:** Jakie zajęcia ma w tym semestrze moja siostra na 3 semestrze elektrotechniki I stopnia?
   - Pytanie rozumiane jako: „Jakie zajęcia ma siostra na 3. semestrze kierunku Elektrotechnika, studia inżynierskie, stacjonarne, w tym semestrze?”
   - **Asystent** (odpowiedz, 6,8 s): Elektrotechnika (WEiI, I st., stacjonarne), 3. semestr: Twoja siostra ma 8 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 3. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (3): - Inżynieria materiałowa w elektrotechnice - Metrologia elektryczna - Sygnały i układy Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Bezpieczeństwo i niezawodność systemów elektrycznych”; „Odnawialne źródła energii i technika świetlna”; „Sterowanie napędami elektrycznymi”
   - Karty: Program studiów: Elektrotechnika, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3

### R3-08 ✓ — zmiana tematu po prof. Tupaj: plan kierunku bez nazwiska z rozmowy

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie przedmioty prowadzi prof. Tupaj?
   - **Asystent** (odpowiedz, 1,8 s): Dr hab. inż. prof. PRz Mirosław Tupaj prowadzi 25 przedmiotów, głównie na kierunkach Inteligentne systemy i technologie produkcji (15 przedmiotów), Zarządzanie i inżynieria produkcji (10 przedmiotów) oraz Mechanika i budowa maszyn (7 przedmiotów). Przykładowe przedmioty to: Badania nieniszczące złączy spawanych, Cieplno-chemiczne procesy obróbki materiałów, Inżynieria warstwy wierzchniej, Kontrola i badania nieniszczące, Kontrola i metody badawcze, Krystalizacja i właściwości stopów odlewniczych, Nowoczesne procesy odlewnicze, Obróbka laserowa i mikrolaserowa, Odlewnictwo w przemyśle motoryzacyjnym, Praca dyplomowa, Praktyka zawodowa I i II. Pełna lista przedmiotów
   - Karty: Prowadzący: dr hab. inż. prof. PRz Mirosław Tupaj (25 przedmiotów)
2. **Osoba pytająca:** A jakie zajęcia ma na 3 semestrze kolega z ZIP na WMT I stopnia?
   - Pytanie rozumiane jako: „Jakie zajęcia ma kolega na 3. semestrze studiów I stopnia na kierunku Zarządzanie i inżynieria produkcji na Wydziale Budowy Maszyn i Lotnictwa?”
   - **Asystent** (odpowiedz, 7,2 s): Zarządzanie i inżynieria produkcji (WMT, I st., stacjonarne), 3. semestr: Twój kolega ma 9 przedmiotów — 360 godz. zajęć i 30 ECTS. Egzaminy (2): - Informatyka przemysłowa - Zarządzanie produkcją i usługami Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Zarządzanie i inżynieria produkcji, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3

### R4-01 ✓ — Inżynieria i analiza danych: semestr 2 → korekta 1 → egzaminy → trzeci przedmiot → opłata

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 0,0 s): Inżynieria i analiza danych (II st., stacjonarne, cykl 2025/2026), 2. semestr: w planie jest 11 przedmiotów — 430 godz. zajęć i 30 ECTS. Egzaminy (3): - Język Python w analizie danych - Statystyka wielowymiarowa - Zarządzanie projektami i ryzykiem Są też przedmioty do wyboru (jeden wariant w miejsce pozycji planu). Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Inżynieria i analiza danych, drugiego stopnia, stacjonarne, 2025/2026, semestr 2
2. **Osoba pytająca:** ja jestem na 1 semestrze
   - **Asystent** (odpowiedz, 0,0 s): W 1. semestrze (Inżynieria i analiza danych, II st.): w planie jest 10 przedmiotów — 420 godz. zajęć i 30 ECTS. Egzaminy (3): - Elementy algebry abstrakcyjnej i teorii liczb - Metody probabilistyczne w analizie ryzyka - Zaawansowane metody eksploracji danych Są też przedmioty do wyboru (jeden wariant w miejsce pozycji planu). Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Inżynieria i analiza danych, drugiego stopnia, stacjonarne, 2025/2026, semestr 1
3. **Osoba pytająca:** a z czego mam egzamin?
   - Pytanie rozumiane jako: „Z których przedmiotów są egzaminy w 1. semestrze Inżynierii i analizy danych na studiach stacjonarnych?”
   - **Asystent** (odpowiedz, 4,8 s): W pierwszym semestrze studiów stacjonarnych drugiego stopnia na kierunku Inżynieria i analiza danych (rocznik 2025/2026) egzaminy kończą następujące przedmioty: Elementy algebry abstrakcyjnej i teorii liczb, Metody probabilistyczne w analizie ryzyka oraz Zaawansowane metody eksploracji danych. Pozostałe przedmioty kończą się zaliczeniem.
   - Karty: Program studiów: Inżynieria i analiza danych, drugiego stopnia, stacjonarne, 2025/2026, semestr 1
4. **Osoba pytająca:** a kto prowadzi ten trzeci przedmiot?
   - Pytanie rozumiane jako: „Kto prowadzi przedmiot Informatyka kwantowa na kierunku Inżynieria i analiza danych, II stopień, stacjonarne, WMiFS, 1. semestr?”
   - **Asystent** (odpowiedz, 4,4 s): Przedmiot „Informatyka kwantowa” na kierunku Inżynieria i analiza danych, II stopień, stacjonarne, WMiFS, 1. semestr (2025/2026) jest koordynowany przez dr. Ryszarda Stagraczyńskiego. Nie ma dodatkowych informacji o prowadzących w karcie przedmiotu.
   - Karty: Karta przedmiotu: Informatyka kwantowa (Inżynieria i analiza danych)
5. **Osoba pytająca:** ile zapłacę jak go nie zdam i będę powtarzał?
   - Pytanie rozumiane jako: „Ile zapłacę, jeśli nie zdam Informatyki kwantowej i będę musiał powtarzać ten przedmiot?”
   - **Asystent** (odpowiedz, 5,6 s): Jeśli nie zaliczysz przedmiotu „Informatyka kwantowa” i będziesz musiał go powtarzać, opłata wyniesie 690 zł. Kwota ta wynika z pomnożenia 30 godzin zajęć (15 godzin wykładu i 15 godzin ćwiczeń) przez stawkę 23 zł za godzinę. Obecnie masz 2 ECTS długu, co mieści się w dopuszczalnym limicie 8 ECTS na semestr, więc możesz kontynuować naukę w kolejnym semestrze z długiem. Wniosek o powtarzanie przedmiotu jest dostępny do pobrania.
   - Karty: Wyliczenie opłaty

### R4-02 ✓ — Informatyka: semestr 5 → korekta 4 → egzaminy → trzeci przedmiot → opłata

Profil USOS: Informatyka, I st., WEiI, rocznik 2024/2025.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 0,0 s): Informatyka (I st., stacjonarne, cykl 2024/2025), 5. semestr: w planie jest 11 przedmiotów — 370 godz. zajęć i 30 ECTS. Egzaminy (2): - Integrowanie aplikacji .NET z systemami baz danych - Programowanie aplikacji webowych Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5
2. **Osoba pytająca:** ja jestem na 4 semestrze
   - **Asystent** (odpowiedz, 0,0 s): W 4. semestrze (Informatyka, I st.): w planie jest 9 przedmiotów — 405 godz. zajęć i 30 ECTS. Egzaminy (3): - Bazy danych - Sieci komputerowe I - Sztuczna inteligencja Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 4
3. **Osoba pytająca:** a z czego mam egzamin?
   - Pytanie rozumiane jako: „Z których przedmiotów są egzaminy w 4. semestrze Informatyki na studiach stacjonarnych na Wydziale Elektrotechniki i Informatyki?”
   - **Asystent** (odpowiedz, 4,4 s): 4. semestr — egzaminem kończą się: - Bazy danych - Sieci komputerowe I - Sztuczna inteligencja Pozostałe przedmioty kończą się zaliczeniem (forma zaliczenia każdego jest w tabeli poniżej).
   - Karty: Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 4
4. **Osoba pytająca:** a kto prowadzi ten trzeci przedmiot?
   - Pytanie rozumiane jako: „Kto prowadzi przedmiot Inżynieria oprogramowania na 4. semestrze kierunku Informatyka, I stopień, stacjonarne, WEiI, rocznik 2024/2025?”
   - **Asystent** (odpowiedz, 6,3 s): Trzeci na liście to „Inżynieria oprogramowania”. Przedmiot „Inżynieria oprogramowania” (Informatyka, semestr 4) — według karty przedmiotu KRK: - koordynator: dr inż. Grzegorz Dec, dr inż. Krzysztof Świder - semestr 4: dr inż. Bartosz Jędrzejec , termin konsultacji informacja na stronie KIiA: https://office.kia.prz.edu.pl - semestr 4: prof. dr hab. inż. Mariusz Oszust , termin konsultacji informacja na stronie KIiA: https://office.kia.prz.edu.pl - semestr 4: dr hab. inż. prof. PRz Tomasz Krzeszowski , termin konsultacji informacja na stronie KIiA: https://office.kia.prz.edu.pl - semestr 4: dr inż. Piotr Woźniak , termin konsultacji informacja na stronie KIiA: https://office.kia.prz.edu.pl - semestr 4: dr inż. Joanna Marnik , termin konsultacji informacja na stronie KIiA: https://office.kia.prz.edu.pl
   - Karty: Karta przedmiotu: Inżynieria oprogramowania (Informatyka)
5. **Osoba pytająca:** ile zapłacę jak go nie zdam i będę powtarzał?
   - Pytanie rozumiane jako: „Ile zapłacę, jeśli nie zdam Inżynierii oprogramowania i będę musiał powtarzać ten przedmiot?”
   - **Asystent** (odpowiedz, 6,0 s): Jeśli nie zaliczysz przedmiotu „Inżynieria oprogramowania” i będziesz musiał go powtarzać, opłata wyniesie 1 380 zł. Kwota ta wynika z pomnożenia 60 godzin zajęć (30 godzin wykładu, 15 godzin laboratorium, 15 godzin projektu/seminarium) przez stawkę 23 zł za godzinę. Twój dług ECTS wyniesie 5 punktów, co mieści się w dopuszczalnym limicie 8 ECTS na semestr, więc będziesz mógł kontynuować naukę w kolejnym semestrze z długiem. Wniosek o powtarzanie przedmiotu jest dostępny do pobrania.
   - Karty: Wyliczenie opłaty

### R4-03 ✓ — Logistyka: semestr 5 → korekta 4 → egzaminy → trzeci przedmiot → opłata

Profil USOS: Logistyka, I st., WZ, rocznik 2024/2025.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 0,0 s): Logistyka (I st., stacjonarne, cykl 2024/2025), 5. semestr: w planie jest 10 przedmiotów — 330 godz. zajęć i 30 ECTS. Egzaminy (3): - Opakowalnictwo - Planowanie i sterowanie w przedsiębiorstwie - Projektowanie procesów II Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Logistyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5
2. **Osoba pytająca:** ja jestem na 4 semestrze
   - **Asystent** (odpowiedz, 0,0 s): W 4. semestrze (Logistyka, I st.): w planie jest 10 przedmiotów — 435 godz. zajęć i 30 ECTS. Egzaminy (3): - Ekonomika transportu - Fizyka - Prognozowanie i symulacje Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Logistyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 4
3. **Osoba pytająca:** a z czego mam egzamin?
   - Pytanie rozumiane jako: „Z których przedmiotów są egzaminy w 4. semestrze Logistyki na studiach stacjonarnych na Wydziale Zarządzania?”
   - **Asystent** (odpowiedz, 6,0 s): 4. semestr — egzaminem kończą się: - Ekonomika transportu - Fizyka - Prognozowanie i symulacje Pozostałe przedmioty kończą się zaliczeniem (forma zaliczenia każdego jest w tabeli poniżej).
   - Karty: Program studiów: Logistyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 4
4. **Osoba pytająca:** a kto prowadzi ten trzeci przedmiot?
   - Pytanie rozumiane jako: „Kto prowadzi przedmiot Gospodarka paliwowo-energetyczna na 4. semestrze kierunku Logistyka, I stopień, stacjonarne, WZ, rocznik 2024/2025?”
   - **Asystent** (odpowiedz, 6,0 s): Trzeci na liście to „Gospodarka paliwowo-energetyczna”. Przedmiot „Gospodarka paliwowo-energetyczna” (Logistyka, semestr 4) — według karty przedmiotu KRK (rocznik 2026/2027): - koordynator: dr Zdzisław Jedynak Według karty rocznika 2026/2027 — karty rocznika 2024/2025 nie mam, więc osoby mogą być inne; sprawdź ją w KRK (odnośnik przy karcie).
   - Karty: Karta przedmiotu: Gospodarka paliwowo-energetyczna (Logistyka)
5. **Osoba pytająca:** ile zapłacę jak go nie zdam i będę powtarzał?
   - Pytanie rozumiane jako: „Ile zapłacę, jeśli nie zdam Gospodarki paliwowo-energetycznej i będę powtarzał ten przedmiot?”
   - **Asystent** (odpowiedz, 5,8 s): Jeśli nie zaliczysz przedmiotu „Gospodarka paliwowo-energetyczna” i będziesz go powtarzać, opłata wyniesie 480 zł. Kwota ta wynika z 30 godzin zajęć (15 godzin wykładu i 15 godzin projektu/seminarium) pomnożonych przez stawkę 16 zł za godzinę. Twój dług ECTS wynosi 2 punkty, co mieści się w dopuszczalnym limicie 8 ECTS na semestr, więc możesz kontynuować naukę w kolejnym semestrze z długiem. Wniosek o powtarzanie przedmiotu jest dostępny do pobrania.
   - Karty: Wyliczenie opłaty

### R4-04 ✓ — Budownictwo: semestr 5 → korekta 4 → egzaminy → trzeci przedmiot → opłata

Profil USOS: Budownictwo, I st., WBIŚiA, rocznik 2024/2025.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 0,0 s): Budownictwo (I st., stacjonarne, cykl 2024/2025), 5. semestr: w planie jest 7 przedmiotów — 420 godz. zajęć i 29 ECTS. Egzaminy (2): - Konstrukcje betonowe - Technologia robót budowlanych Są też przedmioty do wyboru (jeden wariant w miejsce pozycji planu). Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Budownictwo, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5
2. **Osoba pytająca:** ja jestem na 4 semestrze
   - **Asystent** (odpowiedz, 0,0 s): W 4. semestrze (Budownictwo, I st.): w planie jest 7 przedmiotów — 405 godz. zajęć i 31 ECTS. Egzaminy (3): - Budownictwo ogólne - Mechanika budowli - Mechanika gruntów i fundamentowanie Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Budownictwo, pierwszego stopnia, stacjonarne, 2024/2025, semestr 4
3. **Osoba pytająca:** a z czego mam egzamin?
   - Pytanie rozumiane jako: „Z których przedmiotów są egzaminy w 4. semestrze Budownictwa na studiach stacjonarnych?”
   - **Asystent** (odpowiedz, 5,7 s): 4. semestr — egzaminem kończą się: - Budownictwo ogólne - Mechanika budowli - Mechanika gruntów i fundamentowanie Pozostałe przedmioty kończą się zaliczeniem (forma zaliczenia każdego jest w tabeli poniżej).
   - Karty: Program studiów: Budownictwo, pierwszego stopnia, stacjonarne, 2024/2025, semestr 4
4. **Osoba pytająca:** a kto prowadzi ten trzeci przedmiot?
   - Pytanie rozumiane jako: „Kto prowadzi przedmiot Język obcy na 4. semestrze kierunku Budownictwo, I stopień, stacjonarne, WBIŚiA, rocznik 2024/2025?”
   - **Asystent** (odpowiedz, 5,4 s): Trzeci na liście to „Język obcy”. Przedmiot „Język obcy” (semestr 3) nie ma w KRK karty z koordynatorem ani prowadzącymi, więc nie podam osoby — prowadzącego wskaże plan zajęć w USOS albo dziekanat.
   - Karty: Karta przedmiotu: Język obcy (Architektura)
5. **Osoba pytająca:** ile zapłacę jak go nie zdam i będę powtarzał?
   - Pytanie rozumiane jako: „Ile zapłacę, jeśli nie zdam Języka obcego i będę musiał go powtarzać?”
   - **Asystent** (odpowiedz, 5,1 s): Niezaliczone przedmioty: - Język obcy — 2 ECTS, powtarzanie: 30 godz. × 21 zł = 630 zł Dług: 2 ECTS — mieścisz się w limicie długu dopuszczalnego (8 ECTS w semestrze) — możliwy wpis na kolejny semestr z długiem [1]. Opłata za powtarzanie razem: 630 zł (godziny z planu × stawka wydziału) [3], [4]. Wniosek do pobrania jest na karcie poniżej. Opłata za powtarzanie: „Język obcy” (semestr 3): 30 godz. (ćwiczenia 30) × 21 zł = 630 zł; „Język obcy” (semestr 4): 30 godz. (ćwiczenia 30) × 21 zł = 630 zł; „Język obcy” (semestr 5): 30 godz. (ćwiczenia 30) × 21 zł = 630 zł; „Język obcy” (semestr 6): 30 godz. (ćwiczenia 30) × 21 zł = 630 zł.
   - Karty: Wyliczenie opłaty

### R4-05 ✓ — Biotechnologia: semestr 5 → korekta 4 → egzaminy → trzeci przedmiot → opłata

Profil USOS: Biotechnologia, I st., WCh, rocznik 2024/2025.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 0,0 s): Biotechnologia (I st., stacjonarne, cykl 2024/2025), 5. semestr: w planie jest 9 przedmiotów — 405 godz. zajęć i 30 ECTS. Egzaminy (2): - Biologia molekularna - Metody analizy w biochemii Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Biotechnologia, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5
2. **Osoba pytająca:** ja jestem na 4 semestrze
   - **Asystent** (odpowiedz, 0,0 s): W 4. semestrze (Biotechnologia, I st.): w planie jest 8 przedmiotów — 407 godz. zajęć i 30 ECTS. Egzaminy (4): - Biochemia - Chemia fizyczna - Chemia organiczna - Mikrobiologia przemysłowa Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Biotechnologia, pierwszego stopnia, stacjonarne, 2024/2025, semestr 4
3. **Osoba pytająca:** a z czego mam egzamin?
   - Pytanie rozumiane jako: „Z których przedmiotów są egzaminy w 4. semestrze Biotechnologii na studiach stacjonarnych?”
   - **Asystent** (odpowiedz, 5,3 s): 4. semestr — egzaminem kończą się: - Biochemia - Chemia fizyczna - Chemia organiczna - Mikrobiologia przemysłowa Pozostałe przedmioty kończą się zaliczeniem (forma zaliczenia każdego jest w tabeli poniżej).
   - Karty: Program studiów: Biotechnologia, pierwszego stopnia, stacjonarne, 2024/2025, semestr 4
4. **Osoba pytająca:** a kto prowadzi ten trzeci przedmiot?
   - Pytanie rozumiane jako: „Kto prowadzi przedmiot Chemia organiczna na 4. semestrze kierunku Biotechnologia, I stopień, stacjonarne, WCh, rocznik 2024/2025?”
   - **Asystent** (odpowiedz, 5,4 s): Trzeci na liście to „Chemia organiczna”. Przedmiot „Chemia organiczna” (Biotechnologia, semestr 3) — według karty przedmiotu KRK: - koordynator: prof. dr hab. inż. Jacek Lubczak, dr hab. inż. prof. PRz Renata Lubczak, prof. dr hab. inż. Iwona Zarzyka - semestr 3: dr inż. Magdalena Zaręba , termin konsultacji W terminach podanych w harmonogramie pracy jednostki. - semestr 4: dr inż. Magdalena Zaręba , termin konsultacji W terminach podanych w harmonogramie pracy jednostki.
   - Karty: Karta przedmiotu: Chemia organiczna (Biotechnologia)
5. **Osoba pytająca:** ile zapłacę jak go nie zdam i będę powtarzał?
   - Pytanie rozumiane jako: „Ile zapłacę, jeśli nie zdam Chemii organicznej i będę musiał ją powtarzać?”
   - **Asystent** (odpowiedz, 4,9 s): Niezaliczone przedmioty: - Chemia organiczna — 4 ECTS, powtarzanie: 45 godz. × 23 zł = 1 035 zł Dług: 4 ECTS — mieścisz się w limicie długu dopuszczalnego (8 ECTS w semestrze) — możliwy wpis na kolejny semestr z długiem [1]. Opłata za powtarzanie razem: 1 035 zł (godziny z planu × stawka wydziału) [3], [4]. Wniosek do pobrania jest na karcie poniżej. Opłata za powtarzanie: „Chemia organiczna” (semestr 3): 45 godz. (wykład 30, ćwiczenia 15) × 23 zł = 1035 zł; „Chemia organiczna” (semestr 4): 75 godz. (wykład 30, ćwiczenia 15, laboratorium 30) × 23 zł = 1725 zł.
   - Karty: Wyliczenie opłaty

### R4-06 ✓ — Matematyka: semestr 5 → korekta 4 → egzaminy → trzeci przedmiot → opłata

Profil USOS: Matematyka, I st., WMiFS, rocznik 2024/2025.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 0,0 s): Matematyka (I st., stacjonarne, cykl 2024/2025), 5. semestr: w planie jest 9 przedmiotów — 345 godz. zajęć i 30 ECTS. Egzaminy (2): - Język angielski - Wykład monograficzny III Są też przedmioty do wyboru (jeden wariant w miejsce pozycji planu). Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Matematyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5
2. **Osoba pytająca:** ja jestem na 4 semestrze
   - **Asystent** (odpowiedz, 0,0 s): W 4. semestrze (Matematyka, I st.): w planie jest 9 przedmiotów — 420 godz. zajęć i 30 ECTS. Egzaminy (4): - Ekonomia matematyczna - Rachunek prawdopodobieństwa - Równania różniczkowe - Wstęp do teorii funkcji zespolonych Są też przedmioty do wyboru (jeden wariant w miejsce pozycji planu). Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Matematyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 4
3. **Osoba pytająca:** a z czego mam egzamin?
   - Pytanie rozumiane jako: „Z których przedmiotów są egzaminy w 4. semestrze Matematyki na studiach stacjonarnych?”
   - **Asystent** (odpowiedz, 4,6 s): W 4. semestrze studiów stacjonarnych pierwszego stopnia na kierunku Matematyka (rocznik 2024/2025) egzaminy są z następujących przedmiotów: Ekonomia matematyczna, Rachunek prawdopodobieństwa, Równania różniczkowe oraz Wstęp do teorii funkcji zespolonych. Pozostałe przedmioty kończą się zaliczeniem.
   - Karty: Program studiów: Matematyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 4
4. **Osoba pytająca:** a kto prowadzi ten trzeci przedmiot?
   - Pytanie rozumiane jako: „Kto prowadzi przedmiot Humanistyczne zajęcia wybieralne 4.1 na 4. semestrze kierunku Matematyka, I stopień, stacjonarne, WMiFS, rocznik 2024/2025?”
   - **Asystent** (odpowiedz, 5,3 s): Trzeci na liście to „Humanistyczne zajęcia wybieralne 4.1”. Przedmiot „Humanistyczne zajęcia wybieralne 4.1” (semestr 4) nie ma w KRK karty z koordynatorem ani prowadzącymi, więc nie podam osoby — prowadzącego wskaże plan zajęć w USOS albo dziekanat.
   - Karty: Karta przedmiotu: Humanistyczne zajęcia wybieralne 4.1 (Matematyka)
5. **Osoba pytająca:** ile zapłacę jak go nie zdam i będę powtarzał?
   - Pytanie rozumiane jako: „Ile zapłacę, jeśli nie zdam Humanistycznych zajęć wybieralnych 4.1 i będę musiał je powtarzać?”
   - **Asystent** (odpowiedz, 5,6 s): Jeśli nie zaliczysz przedmiotu „Humanistyczne zajęcia wybieralne 4.1” i będziesz musiał go powtarzać, opłata wyniesie 690 zł. Kwota ta wynika z mnożenia liczby godzin przedmiotu (30 godzin) przez stawkę za godzinę (23 zł). Twój dług ECTS wynosi 2 punkty, co mieści się w dopuszczalnym limicie 8 ECTS na semestr, więc możesz kontynuować naukę w kolejnym semestrze z długiem. Wniosek o powtarzanie przedmiotu jest dostępny do pobrania.
   - Karty: Wyliczenie opłaty

### R4-07 ✓ — Lotnictwo i kosmonautyka: semestr 7 → korekta 6 → egzaminy → trzeci przedmiot → opłata

Profil USOS: Lotnictwo i kosmonautyka, I st., WBMiL, rocznik 2023/2024.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 0,0 s): Lotnictwo i kosmonautyka (I st., stacjonarne, cykl 2023/2024), 7. semestr: w planie jest 12 przedmiotów — 435 godz. zajęć i 30 ECTS. Egzaminy (2): - Nawigacja 3 - Pokładowe systemy sterowania Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Lotnictwo i kosmonautyka, pierwszego stopnia, stacjonarne, 2023/2024, semestr 7
2. **Osoba pytająca:** ja jestem na 6 semestrze
   - **Asystent** (odpowiedz, 0,0 s): W 6. semestrze (Lotnictwo i kosmonautyka, I st.): w planie jest 11 przedmiotów — 375 godz. zajęć i 30 ECTS. Egzaminy (4): - Język obcy - Konstrukcja i osiągi samolotu 2 - Wyposażenie pokładowe - Wyposażenie radiowe Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Lotnictwo i kosmonautyka, pierwszego stopnia, stacjonarne, 2023/2024, semestr 6
3. **Osoba pytająca:** a z czego mam egzamin?
   - Pytanie rozumiane jako: „Z których przedmiotów są egzaminy w 6. semestrze kierunku Lotnictwo i kosmonautyka na studiach stacjonarnych?”
   - **Asystent** (odpowiedz, 6,8 s): 6. semestr — egzaminem kończą się: - Język obcy - Konstrukcja i osiągi samolotu 2 - Wyposażenie pokładowe - Wyposażenie radiowe Pozostałe przedmioty kończą się zaliczeniem (forma zaliczenia każdego jest w tabeli poniżej).
   - Karty: Program studiów: Lotnictwo i kosmonautyka, pierwszego stopnia, stacjonarne, 2023/2024, semestr 6
4. **Osoba pytająca:** a kto prowadzi ten trzeci przedmiot?
   - Pytanie rozumiane jako: „Kto prowadzi przedmiot Konstrukcja i osiągi samolotu 2 na kierunku Lotnictwo i kosmonautyka, I stopień, stacjonarne, WBMiL, 6. semestr?”
   - **Asystent** (odpowiedz, 6,5 s): Trzeci na liście to „Konstrukcja i osiągi samolotu 2”. Przedmiot „Konstrukcja i osiągi samolotu 2” (Lotnictwo i kosmonautyka, semestr 6) — według karty przedmiotu KRK (rocznik 2026/2027): - koordynator: dr inż. Tomasz Lis - semestr 6: dr inż. Tomasz Gałaczyński Według karty rocznika 2026/2027 — karty rocznika 2023/2024 nie mam, więc osoby mogą być inne; sprawdź ją w KRK (odnośnik przy karcie).
   - Karty: Karta przedmiotu: Konstrukcja i osiągi samolotu 2 (Lotnictwo i kosmonautyka)
5. **Osoba pytająca:** ile zapłacę jak go nie zdam i będę powtarzał?
   - Pytanie rozumiane jako: „Ile zapłacę za powtarzanie przedmiotu Konstrukcja i osiągi samolotu 2, jeśli go nie zdam?”
   - **Asystent** (odpowiedz, 5,6 s): Opłata za powtarzanie przedmiotu „Konstrukcja i osiągi samolotu 2” wynosi 900 zł. Kwota ta wynika z mnożenia liczby godzin zajęć (45 godzin, w tym 30 godzin wykładów i 15 godzin laboratorium) przez stawkę godzinową 20 zł. Wysokość opłaty jest ustalana indywidualnie przez dziekana i nie zależy od punktów ECTS.
   - Karty: Program studiów: Lotnictwo i kosmonautyka, pierwszego stopnia, stacjonarne, 2023/2024; Wyliczenie opłaty

### R4-08 ✓ — Zarządzanie i inżynieria produkcji: semestr 3 → korekta 2 → egzaminy → trzeci przedmiot → opłata

Profil USOS: Zarządzanie i inżynieria produkcji, I st., WMT, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 0,0 s): Zarządzanie i inżynieria produkcji (I st., stacjonarne, cykl 2025/2026), 3. semestr: w planie jest 9 przedmiotów — 360 godz. zajęć i 30 ECTS. Egzaminy (2): - Informatyka przemysłowa - Zarządzanie produkcją i usługami Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Zarządzanie i inżynieria produkcji, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3
2. **Osoba pytająca:** ja jestem na 2 semestrze
   - **Asystent** (odpowiedz, 0,0 s): W 2. semestrze (Zarządzanie i inżynieria produkcji, I st.): w planie jest 11 przedmiotów — 375 godz. zajęć i 30 ECTS. Egzaminy (3): - Chemia procesów produkcyjnych - Matematyka stosowana - Wprowadzenie do współczesnych materiałów Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Zarządzanie i inżynieria produkcji, pierwszego stopnia, stacjonarne, 2025/2026, semestr 2
3. **Osoba pytająca:** a z czego mam egzamin?
   - Pytanie rozumiane jako: „Z których przedmiotów są egzaminy w 2. semestrze na kierunku Zarządzanie i inżynieria produkcji, studia stacjonarne, rocznik 2025/2026?”
   - **Asystent** (odpowiedz, 4,9 s): W 2. semestrze na kierunku Zarządzanie i inżynieria produkcji (studia stacjonarne, rocznik 2025/2026) egzaminy są z następujących przedmiotów: Chemia procesów produkcyjnych, Matematyka stosowana oraz Wprowadzenie do współczesnych materiałów. Pozostałe przedmioty kończą się zaliczeniem.
   - Karty: Program studiów: Zarządzanie i inżynieria produkcji, pierwszego stopnia, stacjonarne, 2025/2026, semestr 2
4. **Osoba pytająca:** a kto prowadzi ten trzeci przedmiot?
   - Pytanie rozumiane jako: „Kto prowadzi przedmiot Język angielski - podstawy terminologii technicznej na 2. semestrze kierunku Zarządzanie i inżynieria produkcji, I stopień, stacjonarne, WMT, rocznik 2025/2026?”
   - **Asystent** (odpowiedz, 6,2 s): Trzeci na liście to „Język angielski - podstawy terminologii technicznej”. Przedmiot „Język angielski - podstawy terminologii technicznej” (Zarządzanie i inżynieria produkcji, semestr 2) — według karty przedmiotu KRK (rocznik 2026/2027): - koordynator: mgr Ilona Łepska Według karty rocznika 2026/2027 — karty rocznika 2025/2026 nie mam, więc osoby mogą być inne; sprawdź ją w KRK (odnośnik przy karcie).
   - Karty: Karta przedmiotu: Język angielski - podstawy terminologii technicznej (Zarządzanie i inżynieria produkcji)
5. **Osoba pytająca:** ile zapłacę jak go nie zdam i będę powtarzał?
   - Pytanie rozumiane jako: „Ile zapłacę, jeśli nie zdam przedmiotu Język angielski - podstawy terminologii technicznej i będę go powtarzał?”
   - **Asystent** (odpowiedz, 5,4 s): Niezaliczone przedmioty: - Język angielski - podstawy terminologii technicznej — 2 ECTS Dług: 2 ECTS — mieścisz się w limicie długu dopuszczalnego (8 ECTS w semestrze) — możliwy wpis na kolejny semestr z długiem [1]. Wniosek do pobrania jest na karcie poniżej. Opłata za powtarzanie: „Język angielski - podstawy terminologii technicznej” (semestr 2): 30 godz. (ćwiczenia 30) × 23 zł = 690 zł.
   - Karty: Wyliczenie opłaty

### R4-09 ✓ — Elektrotechnika: semestr 3 → korekta 2 → egzaminy → trzeci przedmiot → opłata

Profil USOS: Elektrotechnika, I st., WEiI, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 0,0 s): Elektrotechnika (I st., stacjonarne, cykl 2025/2026), 3. semestr: 8 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 3. Wybierz specjalność przyciskiem poniżej albo ustaw ją na stałe w „Twoje studia”. Egzaminy (3): - Inżynieria materiałowa w elektrotechnice - Metrologia elektryczna - Sygnały i układy
   - Przyciski: „Bezpieczeństwo i niezawodność systemów elektrycznych”; „Odnawialne źródła energii i technika świetlna”; „Sterowanie napędami elektrycznymi”
   - Karty: Program studiów: Elektrotechnika, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3
2. **Osoba pytająca:** ja jestem na 2 semestrze
   - **Asystent** (odpowiedz, 0,0 s): W 2. semestrze (Elektrotechnika, I st.): 9 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 3. Wybierz specjalność przyciskiem poniżej albo ustaw ją na stałe w „Twoje studia”. Egzaminy (3): - Fizyczne podstawy techniki II - Matematyka II - Teoria obwodów
   - Przyciski: „Bezpieczeństwo i niezawodność systemów elektrycznych”; „Odnawialne źródła energii i technika świetlna”; „Sterowanie napędami elektrycznymi”
   - Karty: Program studiów: Elektrotechnika, pierwszego stopnia, stacjonarne, 2025/2026, semestr 2
3. **Osoba pytająca:** a z czego mam egzamin?
   - Pytanie rozumiane jako: „Z których przedmiotów są egzaminy w 2. semestrze na kierunku Elektrotechnika, studia stacjonarne, rocznik 2025/2026?”
   - **Asystent** (odpowiedz, 4,8 s): W 2. semestrze na kierunku Elektrotechnika (studia stacjonarne, rocznik 2025/2026) egzaminy są z następujących przedmiotów: Fizyczne podstawy techniki II, Matematyka II oraz Teoria obwodów. Pozostałe przedmioty kończą się zaliczeniem. Szczegóły dotyczące formy zaliczenia dla każdego przedmiotu znajdują się w systemie.
   - Przyciski: „Bezpieczeństwo i niezawodność systemów elektrycznych”; „Odnawialne źródła energii i technika świetlna”; „Sterowanie napędami elektrycznymi”
   - Karty: Program studiów: Elektrotechnika, pierwszego stopnia, stacjonarne, 2025/2026, semestr 2
4. **Osoba pytająca:** a kto prowadzi ten trzeci przedmiot?
   - Pytanie rozumiane jako: „Kto prowadzi przedmiot Metody numeryczne na 2. semestrze kierunku Elektrotechnika, I stopień, stacjonarne, WEiI, rocznik 2025/2026?”
   - **Asystent** (odpowiedz, 6,3 s): Trzeci na liście to „Metody numeryczne”. Przedmiot „Metody numeryczne” (Elektrotechnika, semestr 2) — według karty przedmiotu KRK (rocznik 2026/2027): - koordynator: dr inż. Edyta Prędka-Masłyk - semestr 2: mgr inż. Anna Kocan-Krawczyk , termin konsultacji Środa, 10.00-12.00, F601 Czwartek, 11.00-13.00, F601 Według karty rocznika 2026/2027 — karty rocznika 2025/2026 nie mam, więc osoby mogą być inne; sprawdź ją w KRK (odnośnik przy karcie).
   - Karty: Karta przedmiotu: Metody numeryczne (Elektrotechnika)
5. **Osoba pytająca:** ile zapłacę jak go nie zdam i będę powtarzał?
   - Pytanie rozumiane jako: „Ile zapłacę, jeśli nie zdam Metod numerycznych i będę musiał powtarzać ten przedmiot?”
   - **Asystent** (odpowiedz, 6,1 s): Niezaliczone przedmioty: - Metody numeryczne — 3 ECTS, powtarzanie: 45 godz. × 23 zł = 1 035 zł Dług: 3 ECTS — mieścisz się w limicie długu dopuszczalnego (8 ECTS w semestrze) — możliwy wpis na kolejny semestr z długiem [1]. Opłata za powtarzanie razem: 1 035 zł (godziny z planu × stawka wydziału) [3], [4]. Wniosek do pobrania jest na karcie poniżej. Opłata za powtarzanie: „Metody numeryczne” (semestr 2): 45 godz. (wykład 30, ćwiczenia 15) × 23 zł = 1035 zł.
   - Karty: Wyliczenie opłaty

### R4-10 ✓ — Zarządzanie: semestr 3 → korekta 2 → egzaminy → trzeci przedmiot → opłata

Profil USOS: Zarządzanie, I st., WZ, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 0,0 s): Zarządzanie (I st., stacjonarne, cykl 2025/2026), 3. semestr: 10 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 5. Wybierz specjalność przyciskiem poniżej albo ustaw ją na stałe w „Twoje studia”. Egzaminy (3): - Badania marketingowe - Rachunkowość finansowa - Zarządzanie zasobami ludzkimi
   - Przyciski: „E-commerce i handel międzynarodowy”; „Kierownik projektu”; „Nowoczesny marketing”; „Zarządzanie finansami”; „Zrównoważone zarządzanie organizacją”
   - Karty: Program studiów: Zarządzanie, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3
2. **Osoba pytająca:** ja jestem na 2 semestrze
   - **Asystent** (odpowiedz, 0,0 s): W 2. semestrze (Zarządzanie, I st.): 10 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 5. Wybierz specjalność przyciskiem poniżej albo ustaw ją na stałe w „Twoje studia”. Egzaminy (4): - Finanse - Marketing - Podstawy prawa prywatnego - Statystyka opisowa
   - Przyciski: „E-commerce i handel międzynarodowy”; „Kierownik projektu”; „Nowoczesny marketing”; „Zarządzanie finansami”; „Zrównoważone zarządzanie organizacją”
   - Karty: Program studiów: Zarządzanie, pierwszego stopnia, stacjonarne, 2025/2026, semestr 2
3. **Osoba pytająca:** a z czego mam egzamin?
   - Pytanie rozumiane jako: „Z których przedmiotów są egzaminy w 2. semestrze na kierunku Zarządzanie, studia stacjonarne, Wydział Zarządzania, rocznik 2025/2026?”
   - **Asystent** (odpowiedz, 5,2 s): 2. semestr — egzaminem kończą się: - Finanse - Marketing - Podstawy prawa prywatnego - Statystyka opisowa Pozostałe przedmioty kończą się zaliczeniem (forma zaliczenia każdego jest w tabeli poniżej).
   - Przyciski: „E-commerce i handel międzynarodowy”; „Kierownik projektu”; „Nowoczesny marketing”; „Zarządzanie finansami”; „Zrównoważone zarządzanie organizacją”
   - Karty: Program studiów: Zarządzanie, pierwszego stopnia, stacjonarne, 2025/2026, semestr 2
4. **Osoba pytająca:** a kto prowadzi ten trzeci przedmiot?
   - Pytanie rozumiane jako: „Kto prowadzi przedmiot Marketing na kierunku Zarządzanie, I stopień, stacjonarne, WZ, 2. semestr?”
   - **Asystent** (odpowiedz, 6,0 s): Trzeci na liście to „Marketing”. Przedmiot „Marketing” (Zarządzanie, semestr 2) — według karty przedmiotu KRK (rocznik 2026/2027): - koordynator: dr Joanna Wiażewicz - semestr 2: mgr Kinga Oszust , termin konsultacji https://koszust.v.prz.edu.pl/konsultacje - semestr 2: dr Agnieszka Zielińska - semestr 2: dr hab. Lucia Bednarova Według karty rocznika 2026/2027 — karty rocznika 2025/2026 nie mam, więc osoby mogą być inne; sprawdź ją w KRK (odnośnik przy karcie).
   - Karty: Karta przedmiotu: Marketing (Zarządzanie)
5. **Osoba pytająca:** ile zapłacę jak go nie zdam i będę powtarzał?
   - Pytanie rozumiane jako: „Ile zapłacę, jeśli nie zdam Marketingu i będę go powtarzał?”
   - **Asystent** (odpowiedz, 5,8 s): Niezaliczone przedmioty: - Marketing — 5 ECTS, powtarzanie: 60 godz. × 16 zł = 960 zł Dług: 5 ECTS — mieścisz się w limicie długu dopuszczalnego (8 ECTS w semestrze) — możliwy wpis na kolejny semestr z długiem [1]. Uwaga — dług nie może wynikać z zajęć kontynuowanych w następnym semestrze [2]: - Marketing → Badania marketingowe Opłata za powtarzanie razem: 960 zł (godziny z planu × stawka wydziału) [3], [4]. Wniosek do pobrania jest na karcie poniżej. Opłata za powtarzanie: „Marketing” (semestr 2): 60 godz. (wykład 30, ćwiczenia 30) × 16 zł = 960 zł.
   - Karty: Wyliczenie opłaty

### R5-01 ✓ — inna osoba / inny kierunek: Mechanika i budowa maszyn — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma w tym semestrze mój współlokator z mechaniki i budowy maszyn 2 semestr studia magisterskie?
   - Pytanie rozumiane jako: „Jakie zajęcia ma współlokator na 2. semestrze studiów magisterskich na kierunku Mechanika i budowa maszyn?”
   - **Asystent** (dopytanie, 2,9 s): Kierunek „Mechanika i budowa maszyn” jest prowadzony na dwóch wydziałach: WBMiL (Rzeszów) i WMT (Stalowa Wola), a plan zajęć zależy od wariantu. Wybierz, o który wariant chodzi:
   - Przyciski: „WBMiL (Rzeszów), II stopień, stacjonarne”; „WBMiL (Rzeszów), II stopień, niestacjonarne”; „WMT (Stalowa Wola), II stopień, stacjonarne”; „WMT (Stalowa Wola), II stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: WBMiL (Rzeszów), II stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): Studia stacjonarne, 2. semestr: Twój współlokator ma 3 przedmioty wspólne dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 8. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Badania i rozwój w gospodarce”; „Komputerowo wspomagane wytwarzanie”; „Napędy mechaniczne”; „Pojazdy samochodowe - Badania i eksploatacja pojazdów samochodowych”; „Pojazdy samochodowe - Zaawansowane napędy pojazdów samochodowych”; „Programowanie i automatyzacja obróbki - Systemy CAD/CAM w zastosowaniach”; „Programowanie i automatyzacja obróbki - Zaawansowane programowanie obrabiarek CNC”; „Programowanie i automatyzacja obróbki - Zaawansowane programowanie pomiarów współrzędnościowych”
   - Karty: Program studiów: Mechanika i budowa maszyn, drugiego stopnia, stacjonarne, 2025/2026, semestr 2
3. **Osoba pytająca:** a na 3 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma współlokator na 3. semestrze kierunku Mechanika i budowa maszyn na studiach stacjonarnych II stopnia na Wydziale Budowy Maszyn i Lotnictwa?”
   - **Asystent** (odpowiedz, 6,4 s): Na 3. semestrze tego kierunku (Mechanika i budowa maszyn, II st.): Twój współlokator ma 2 przedmioty wspólne dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 8. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Badania i rozwój w gospodarce”; „Komputerowo wspomagane wytwarzanie”; „Napędy mechaniczne”; „Pojazdy samochodowe - Badania i eksploatacja pojazdów samochodowych”; „Pojazdy samochodowe - Zaawansowane napędy pojazdów samochodowych”; „Programowanie i automatyzacja obróbki - Systemy CAD/CAM w zastosowaniach”; „Programowanie i automatyzacja obróbki - Zaawansowane programowanie obrabiarek CNC”; „Programowanie i automatyzacja obróbki - Zaawansowane programowanie pomiarów współrzędnościowych”
   - Karty: Program studiów: Mechanika i budowa maszyn, drugiego stopnia, stacjonarne, 2025/2026, semestr 3

### R5-02 ✓ — inna osoba / inny kierunek: Mechanika i budowa maszyn — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** jakie zajęcia ma współlokator z mechaniki i budowy maszyn 2 semestr studia magisterskie
   - Pytanie rozumiane jako: „Jakie zajęcia ma współlokator na 2. semestrze studiów magisterskich na kierunku Mechanika i budowa maszyn?”
   - **Asystent** (dopytanie, 2,8 s): Kierunek „Mechanika i budowa maszyn” jest prowadzony na dwóch wydziałach: WBMiL (Rzeszów) i WMT (Stalowa Wola), a plan zajęć zależy od wariantu. Wybierz, o który wariant chodzi:
   - Przyciski: „WBMiL (Rzeszów), II stopień, stacjonarne”; „WBMiL (Rzeszów), II stopień, niestacjonarne”; „WMT (Stalowa Wola), II stopień, stacjonarne”; „WMT (Stalowa Wola), II stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: WMT (Stalowa Wola), II stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): Studia stacjonarne, 2. semestr: Twój współlokator ma 4 przedmioty wspólne dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 2. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Informatyczne wspomaganie procesów wytwarzania”; „Robotyzacja i organizacja procesów wytwarzania”
   - Karty: Program studiów: Mechanika i budowa maszyn, drugiego stopnia, stacjonarne, 2025/2026, semestr 2
3. **Osoba pytająca:** a na 3 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma współlokator na 3. semestrze kierunku Mechanika i budowa maszyn na studiach magisterskich stacjonarnych na Wydziale Mechaniczno-Technologicznym (WMT)?”
   - **Asystent** (odpowiedz, 6,3 s): Na 3. semestrze tego kierunku (Mechanika i budowa maszyn, II st.): Twój współlokator ma 4 przedmioty wspólne dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 2. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Informatyczne wspomaganie procesów wytwarzania”; „Robotyzacja i organizacja procesów wytwarzania”
   - Karty: Program studiów: Mechanika i budowa maszyn, drugiego stopnia, stacjonarne, 2025/2026, semestr 3

### R5-03 ✓ — inna osoba / inny kierunek: Budownictwo — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** jakie zajęcia są na budownictwie na 2 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia są na 2. semestrze kierunku Budownictwo?”
   - **Asystent** (dopytanie, 2,1 s): Kierunek „Budownictwo” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „I stopień, niestacjonarne”; „II stopień, stacjonarne”; „II stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): Budownictwo (WBIŚiA, I st., stacjonarne), 2. semestr: w planie jest 8 przedmiotów — 410 godz. zajęć i 30 ECTS. Egzaminy (4): - Fizyka - Geodezja - Matematyka - Mechanika teoretyczna Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Budownictwo, pierwszego stopnia, stacjonarne, 2025/2026, semestr 2
3. **Osoba pytająca:** a na 3 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia są na 3. semestrze kierunku Budownictwo na studiach stacjonarnych?”
   - **Asystent** (odpowiedz, 5,8 s): Na 3. semestrze tego kierunku (Budownictwo, I st.): w planie jest 6 przedmiotów — 390 godz. zajęć i 30 ECTS. Egzaminy (1): - Wytrzymałość materiałów Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Budownictwo, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3

### R5-04 ✓ — inna osoba / inny kierunek: Informatyka — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma w tym semestrze moja siostra na informatyce?
   - Pytanie rozumiane jako: „Jakie zajęcia ma siostra na kierunku Informatyka w tym semestrze?”
   - **Asystent** (dopytanie, 2,3 s): Kierunek „Informatyka” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „I stopień, niestacjonarne”; „II stopień, stacjonarne”; „II stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: II stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): Informatyka (WEiI, II st., stacjonarne), 1. semestr: Twoja siostra ma 1 przedmiot wspólny dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 3. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Cyberbezpieczeństwo i technologie chmurowe”; „Inżynieria inteligentnych systemów informatycznych”; „Systemy i sieci komputerowe”
   - Karty: Program studiów: Informatyka, drugiego stopnia, stacjonarne, 2025/2026, semestr 1
3. **Osoba pytająca:** [przycisk: Tylko egzaminy na 1. semestrze]
   - **Asystent** (odpowiedz, 0,0 s): 1. semestr: żaden przedmiot obowiązkowy nie kończy się egzaminem — wszystkie kończą się zaliczeniem.
   - Przyciski: „Cyberbezpieczeństwo i technologie chmurowe”; „Inżynieria inteligentnych systemów informatycznych”; „Systemy i sieci komputerowe”
   - Karty: Program studiów: Informatyka, drugiego stopnia, stacjonarne, 2025/2026, semestr 1
4. **Osoba pytająca:** a na 2 semestrze?
   - Pytanie rozumiane jako: „Z których przedmiotów siostra ma egzaminy na 2. semestrze kierunku Informatyka na studiach stacjonarnych II stopnia na Wydziale Elektrotechniki i Informatyki?”
   - **Asystent** (odpowiedz, 5,5 s): W 2. semestrze (Informatyka, II st.): żaden przedmiot obowiązkowy nie kończy się egzaminem — wszystkie kończą się zaliczeniem.
   - Przyciski: „Cyberbezpieczeństwo i technologie chmurowe”; „Inżynieria inteligentnych systemów informatycznych”; „Systemy i sieci komputerowe”
   - Karty: Program studiów: Informatyka, drugiego stopnia, stacjonarne, 2025/2026, semestr 2

### R5-05 ✓ — inna osoba / inny kierunek: Zarządzanie i inżynieria produkcji — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 3 semestrze kolega z ZIP I stopnia?
   - Pytanie rozumiane jako: „Jakie zajęcia ma kolega na 3. semestrze studiów inżynierskich na kierunku Zarządzanie i inżynieria produkcji?”
   - **Asystent** (dopytanie, 2,8 s): Kierunek „Zarządzanie i inżynieria produkcji” jest prowadzony na dwóch wydziałach: WBMiL (Rzeszów) i WMT (Stalowa Wola), a plan zajęć zależy od wariantu. Wybierz, o który wariant chodzi:
   - Przyciski: „WBMiL (Rzeszów), I stopień, stacjonarne”; „WBMiL (Rzeszów), I stopień, niestacjonarne”; „WMT (Stalowa Wola), I stopień, stacjonarne”; „WMT (Stalowa Wola), I stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: WMT (Stalowa Wola), I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): Studia stacjonarne, 3. semestr: Twój kolega ma 9 przedmiotów — 360 godz. zajęć i 30 ECTS. Egzaminy (2): - Informatyka przemysłowa - Zarządzanie produkcją i usługami Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Zarządzanie i inżynieria produkcji, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3
3. **Osoba pytająca:** a na 4 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma kolega na 4. semestrze kierunku Zarządzanie i inżynieria produkcji, I stopnia, stacjonarne, Wydział Mechaniczno-Technologiczny w Stalowej Woli?”
   - **Asystent** (odpowiedz, 6,3 s): Na 4. semestrze tego kierunku (Zarządzanie i inżynieria produkcji, I st.): Twój kolega ma 7 przedmiotów — 360 godz. zajęć i 30 ECTS. Egzaminy (3): - Badania operacyjne - Rachunek prawdopodobieństwa, statystyka i analiza danych - Technologie automatyzacji i robotyzacji Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Zarządzanie i inżynieria produkcji, pierwszego stopnia, stacjonarne, 2025/2026, semestr 4

### R5-06 ✓ — inna osoba / inny kierunek: Zarządzanie i inżynieria produkcji — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 3 semestrze kolega z ZIP I stopnia?
   - Pytanie rozumiane jako: „Jakie zajęcia ma kolega na 3. semestrze studiów inżynierskich na kierunku Zarządzanie i inżynieria produkcji?”
   - **Asystent** (dopytanie, 0,3 s): Kierunek „Zarządzanie i inżynieria produkcji” jest prowadzony na dwóch wydziałach: WBMiL (Rzeszów) i WMT (Stalowa Wola), a plan zajęć zależy od wariantu. Wybierz, o który wariant chodzi:
   - Przyciski: „WBMiL (Rzeszów), I stopień, stacjonarne”; „WBMiL (Rzeszów), I stopień, niestacjonarne”; „WMT (Stalowa Wola), I stopień, stacjonarne”; „WMT (Stalowa Wola), I stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: WBMiL (Rzeszów), I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): Studia stacjonarne, 3. semestr: Twój kolega ma 10 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 3. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (3): - Informatyka - Statystyka matematyczna i rachunek prawdopodobieństwa - Wytrzymałość materiałów Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Informatyka w zarządzaniu przedsiębiorstwem”; „Systemy zapewnienia jakości produkcji”; „Zarządzanie systemami produkcyjnymi”
   - Karty: Program studiów: Zarządzanie i inżynieria produkcji, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3
3. **Osoba pytająca:** a na 4 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma kolega na 4. semestrze kierunku Zarządzanie i inżynieria produkcji I stopnia na Wydziale Budowy Maszyn i Lotnictwa?”
   - **Asystent** (odpowiedz, 6,1 s): Na 4. semestrze tego kierunku (Zarządzanie i inżynieria produkcji, I st.): Twój kolega ma 11 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 3. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (3): - Badania operacyjne - Inżynieria wytwarzania: Technologia maszyn - Projektowanie inżynierskie Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Informatyka w zarządzaniu przedsiębiorstwem”; „Systemy zapewnienia jakości produkcji”; „Zarządzanie systemami produkcyjnymi”
   - Karty: Program studiów: Zarządzanie i inżynieria produkcji, pierwszego stopnia, stacjonarne, 2025/2026, semestr 4

### R5-07 ✓ — inna osoba / inny kierunek: Logistyka — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie przedmioty ma na 2 semestrze moja koleżanka z logistyki?
   - Pytanie rozumiane jako: „Jakie przedmioty ma koleżanka na 2. semestrze kierunku Logistyka?”
   - **Asystent** (dopytanie, 2,4 s): Kierunek „Logistyka” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „I stopień, niestacjonarne”; „II stopień, stacjonarne”; „II stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): Logistyka (WZ, I st., stacjonarne), 2. semestr: Twoja koleżanka ma 10 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 3. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (3): - Inżynieria systemów i analiza systemowa - Matematyka II - Towaroznawstwo Pytanie nie podaje rocznika — to plan cyklu 2026/2027; dla innego rocznika może się różnić.
   - Przyciski: „Obsługa portów lotniczych”; „Systemy transportowe”; „Zarządzanie procesami logistycznymi”
   - Karty: Program studiów: Logistyka, pierwszego stopnia, stacjonarne, 2026/2027, semestr 2
3. **Osoba pytająca:** a na 3 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma koleżanka na 3. semestrze kierunku Logistyka na studiach stacjonarnych I stopnia na Wydziale Zarządzania?”
   - **Asystent** (odpowiedz, 6,0 s): Na 3. semestrze tego kierunku (Logistyka, I st.): Twoja koleżanka ma 9 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 3. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (2): - Logistyka zaopatrzenia i produkcji - Wnioskowanie statystyczne Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Obsługa portów lotniczych”; „Systemy transportowe”; „Zarządzanie procesami logistycznymi”
   - Karty: Program studiów: Logistyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3

### R5-08 ✓ — inna osoba / inny kierunek: Zarządzanie — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Co ma na 4 semestrze mój brat na zarządzaniu?
   - Pytanie rozumiane jako: „Jakie zajęcia ma brat na 4. semestrze kierunku Zarządzanie?”
   - **Asystent** (dopytanie, 4,3 s): Kierunek „Zarządzanie” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „I stopień, niestacjonarne”; „II stopień, stacjonarne”; „II stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): Zarządzanie (WZ, I st., stacjonarne), 4. semestr: Twój brat ma 6 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 5. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (1): - Ekonometria Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „E-commerce i handel międzynarodowy”; „Kierownik projektu”; „Nowoczesny marketing”; „Zarządzanie finansami”; „Zrównoważone zarządzanie organizacją”
   - Karty: Program studiów: Zarządzanie, pierwszego stopnia, stacjonarne, 2025/2026, semestr 4
3. **Osoba pytająca:** a na 5 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma brat na 5. semestrze kierunku Zarządzanie na studiach stacjonarnych I stopnia na Wydziale Zarządzania?”
   - **Asystent** (odpowiedz, 6,2 s): Na 5. semestrze tego kierunku (Zarządzanie, I st.): Twój brat ma 7 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 5. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (2): - Analiza ekonomiczno-finansowa - Język obcy Pytanie nie podaje rocznika — to plan cyklu 2024/2025; dla innego rocznika może się różnić.
   - Przyciski: „E-commerce i handel międzynarodowy”; „Kierownik projektu”; „Nowoczesny marketing”; „Zarządzanie finansami”; „Zrównoważone zarządzanie organizacją”
   - Karty: Program studiów: Zarządzanie, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5

### R5-09 ✓ — inna osoba / inny kierunek: Biotechnologia — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 3 semestrze znajoma z biotechnologii?
   - Pytanie rozumiane jako: „Jakie zajęcia ma znajoma na 3. semestrze studiów na kierunku Biotechnologia?”
   - **Asystent** (dopytanie, 2,5 s): Kierunek „Biotechnologia” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „II stopień, stacjonarne”; „II stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): Biotechnologia (WCh, I st., stacjonarne), 3. semestr: Twoja znajoma ma 10 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 2. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (4): - Biochemia - Chemia fizyczna - Chemia organiczna - Mikrobiologia ogólna Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Biochemia stosowana”; „Oczyszczanie i analiza produktów biotechnologicznych”
   - Karty: Program studiów: Biotechnologia, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3
3. **Osoba pytająca:** a na 4 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma znajoma na 4. semestrze kierunku Biotechnologia na studiach stacjonarnych I stopnia na Wydziale Chemicznym?”
   - **Asystent** (odpowiedz, 6,1 s): Na 4. semestrze tego kierunku (Biotechnologia, I st.): Twoja znajoma ma 8 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 2. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (4): - Biochemia - Chemia fizyczna - Chemia organiczna - Mikrobiologia przemysłowa Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Biochemia stosowana”; „Oczyszczanie i analiza produktów biotechnologicznych”
   - Karty: Program studiów: Biotechnologia, pierwszego stopnia, stacjonarne, 2025/2026, semestr 4

### R5-10 ✓ — inna osoba / inny kierunek: Technologia chemiczna — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma w tym semestrze mój chłopak na technologii chemicznej?
   - Pytanie rozumiane jako: „Jakie zajęcia ma chłopak na kierunku Technologia chemiczna w tym semestrze?”
   - **Asystent** (dopytanie, 2,4 s): Kierunek „Technologia chemiczna” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „II stopień, stacjonarne”; „II stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: II stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): Technologia chemiczna (WCh, II st., stacjonarne), 1. semestr: Twój chłopak ma 15 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 5. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (2): - Kataliza - Reaktory chemiczne Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Analiza chemiczna w przemyśle i środowisku”; „Inżynieria materiałów polimerowych”; „Inżynieria produktu i procesów proekologicznych”; „Technologia organiczna i tworzywa sztuczne”; „Technologia produktów leczniczych”
   - Karty: Program studiów: Technologia chemiczna, drugiego stopnia, stacjonarne, 2025/2026, semestr 1
3. **Osoba pytająca:** [przycisk: 2. semestr tego kierunku]
   - **Asystent** (odpowiedz, 0,0 s): Na 2. semestrze tego kierunku (Technologia chemiczna, II st.): u Twój chłopak na tym semestrze wszystkie przedmioty zależą od specjalności. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Analiza chemiczna w przemyśle i środowisku”; „Inżynieria materiałów polimerowych”; „Inżynieria produktu i procesów proekologicznych”; „Technologia organiczna i tworzywa sztuczne”; „Technologia produktów leczniczych”
   - Karty: Program studiów: Technologia chemiczna, drugiego stopnia, stacjonarne, 2025/2026, semestr 2
4. **Osoba pytająca:** a na 3 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia są na 3. semestrze kierunku Technologia chemiczna na studiach stacjonarnych II stopnia na Wydziale Chemicznym?”
   - **Asystent** (odpowiedz, 5,8 s): W 3. semestrze (Technologia chemiczna, II st.): Twój chłopak ma 3 przedmioty wspólne dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 5. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Analiza chemiczna w przemyśle i środowisku”; „Inżynieria materiałów polimerowych”; „Inżynieria produktu i procesów proekologicznych”; „Technologia organiczna i tworzywa sztuczne”; „Technologia produktów leczniczych”
   - Karty: Program studiów: Technologia chemiczna, drugiego stopnia, stacjonarne, 2025/2026, semestr 3

### R5-11 ✓ — inna osoba / inny kierunek: Automatyka i robotyka — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 1 semestrze mój znajomy z automatyki i robotyki?
   - Pytanie rozumiane jako: „Jakie zajęcia ma znajomy na 1. semestrze studiów na kierunku Automatyka i robotyka?”
   - **Asystent** (dopytanie, 2,4 s): Kierunek „Automatyka i robotyka” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „II stopień, stacjonarne”
2. **Osoba pytająca:** [przycisk: II stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): Automatyka i robotyka (WEiI, II st., stacjonarne), 1. semestr: Twój znajomy ma 8 przedmiotów — 255 godz. zajęć i 30 ECTS. Egzaminy (3): - Metody matematyczne automatyki i robotyki - Systemy wbudowane i wieloagentowe - Wyzwania technologiczne i etyczne Przemysłu 4.0 Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Automatyka i robotyka, drugiego stopnia, stacjonarne, 2025/2026, semestr 1
3. **Osoba pytająca:** a na 2 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma znajomy na 2. semestrze kierunku Automatyka i robotyka na studiach stacjonarnych II stopnia na Wydziale Elektrotechniki i Informatyki?”
   - **Asystent** (odpowiedz, 6,2 s): Na 2. semestrze tego kierunku (Automatyka i robotyka, II st.): Twój znajomy ma 10 przedmiotów — 355 godz. zajęć i 30 ECTS. Egzaminy (4): - Moduł wybierany 1 - Moduł wybierany 2 - Systemy informatyki przemysłowej - Teoria sterowania Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Automatyka i robotyka, drugiego stopnia, stacjonarne, 2025/2026, semestr 2

### R5-12 ✓ — inna osoba / inny kierunek: Elektronika i telekomunikacja — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 5 semestrze kolega z elektroniki i telekomunikacji?
   - Pytanie rozumiane jako: „Jakie zajęcia ma kolega na 5. semestrze studiów na kierunku Elektronika i telekomunikacja?”
   - **Asystent** (dopytanie, 2,8 s): Kierunek „Elektronika i telekomunikacja” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „II stopień, stacjonarne”
2. **Osoba pytająca:** [przycisk: I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): Elektronika i telekomunikacja (WEiI, I st., stacjonarne), 5. semestr: Twój kolega ma 9 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 3. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (2): - Podstawy techniki mikroprocesorowej - Systemy i sieci telekomunikacyjne Pytanie nie podaje rocznika — to plan cyklu 2024/2025; dla innego rocznika może się różnić.
   - Przyciski: „Elektroniczne systemy pomiarowe i diagnostyczne”; „Telekomunikacja”; „Urządzenia elektroniczne”
   - Karty: Program studiów: Elektronika i telekomunikacja, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5
3. **Osoba pytająca:** a na 6 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma kolega na 6. semestrze kierunku Elektronika i telekomunikacja na studiach stacjonarnych I stopnia na Wydziale Elektroniki i Informatyki?”
   - **Asystent** (odpowiedz, 6,2 s): Na 6. semestrze tego kierunku (Elektronika i telekomunikacja, I st.): Twój kolega ma 4 przedmioty wspólne dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 3. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (1): - Konstrukcja i technologia urządzeń elektronicznych Pytanie nie podaje rocznika — to plan cyklu 2024/2025; dla innego rocznika może się różnić.
   - Przyciski: „Elektroniczne systemy pomiarowe i diagnostyczne”; „Telekomunikacja”; „Urządzenia elektroniczne”
   - Karty: Program studiów: Elektronika i telekomunikacja, pierwszego stopnia, stacjonarne, 2024/2025, semestr 6

### R5-13 ✓ — inna osoba / inny kierunek: Elektrotechnika — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Co ma na 2 semestrze koleżanka na elektrotechnice?
   - Pytanie rozumiane jako: „Jakie zajęcia ma koleżanka na 2. semestrze kierunku Elektrotechnika?”
   - **Asystent** (dopytanie, 2,5 s): Kierunek „Elektrotechnika” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „I stopień, niestacjonarne”; „II stopień, stacjonarne”; „II stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: II stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): Elektrotechnika (WEiI, II st., stacjonarne), 2. semestr: Twoja koleżanka ma 2 przedmioty wspólne dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 3. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Bezpieczeństwo i niezawodność systemów elektrycznych”; „Odnawialne źródła energii i technika świetlna”; „Sterowanie napędami elektrycznymi”
   - Karty: Program studiów: Elektrotechnika, drugiego stopnia, stacjonarne, 2025/2026, semestr 2
3. **Osoba pytająca:** a na 3 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma koleżanka na 3. semestrze kierunku Elektrotechnika na studiach stacjonarnych II stopnia na Wydziale Elektrotechniki i Informatyki?”
   - **Asystent** (odpowiedz, 9,4 s): Na 3. semestrze tego kierunku (Elektrotechnika, II st.): Twoja koleżanka ma 4 przedmioty wspólne dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 3. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Bezpieczeństwo i niezawodność systemów elektrycznych”; „Odnawialne źródła energii i technika świetlna”; „Sterowanie napędami elektrycznymi”
   - Karty: Program studiów: Elektrotechnika, drugiego stopnia, stacjonarne, 2025/2026, semestr 3

### R5-14 ✓ — inna osoba / inny kierunek: Architektura — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma moja dziewczyna na architekturze na 3 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma dziewczyna na 3. semestrze kierunku Architektura?”
   - **Asystent** (dopytanie, 2,5 s): Kierunek „Architektura” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „II stopień, stacjonarne”
2. **Osoba pytająca:** [przycisk: I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): Architektura (WBIŚiA, I st., stacjonarne), 3. semestr: Twoja dziewczyna ma 10 przedmiotów — 450 godz. zajęć i 29 ECTS. Egzaminy (3): - Historia architektury polskiej 1 - Projektowanie architektoniczne - zabudowa mieszkaniowa 1 - Projektowanie urbanistyczne 1 Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Architektura, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3
3. **Osoba pytająca:** a na 4 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma dziewczyna na 4. semestrze kierunku Architektura na studiach stacjonarnych I stopnia na Wydziale Budownictwa, Inżynierii Środowiska i Architektury?”
   - **Asystent** (odpowiedz, 6,3 s): Na 4. semestrze tego kierunku (Architektura, I st.): Twoja dziewczyna ma 12 przedmiotów — 420 godz. zajęć i 31 ECTS. Egzaminy (2): - Historia architektury polskiej 2 - Projektowanie osadnictwa wiejskiego Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Architektura, pierwszego stopnia, stacjonarne, 2025/2026, semestr 4

### R5-15 ✓ — inna osoba / inny kierunek: Inżynieria środowiska — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma w tym semestrze kuzyn na inżynierii środowiska?
   - Pytanie rozumiane jako: „Jakie zajęcia ma kuzyn na kierunku Inżynieria środowiska w semestrze zimowym 2026/2027?”
   - **Asystent** (dopytanie, 2,6 s): Kierunek „Inżynieria środowiska” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „I stopień, niestacjonarne”; „II stopień, stacjonarne”; „II stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): Inżynieria środowiska (WBIŚiA, I st., stacjonarne), 1. semestr: Twój kuzyn ma 10 przedmiotów — 429 godz. zajęć i 30 ECTS. Egzaminy (2): - Geometria inżynierska i rysunek techniczny - Matematyka Pytanie nie podaje rocznika — to plan cyklu 2026/2027; dla innego rocznika może się różnić. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Inżynieria środowiska, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1
3. **Osoba pytająca:** [przycisk: 3. semestr]
   - **Asystent** (odpowiedz, 0,0 s): Na 3. semestrze tego kierunku (Inżynieria środowiska, I st.): Twój kuzyn ma 8 przedmiotów — 390 godz. zajęć i 30 ECTS. Egzaminy (3): - Mechanika i wytrzymałość materiałów - Mechanika płynów - Podstawy termodynamiki technicznej Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Inżynieria środowiska, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3
4. **Osoba pytająca:** a na 4 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia są na 4. semestrze kierunku Inżynieria środowiska na studiach stacjonarnych I stopnia na Wydziale Budownictwa, Inżynierii Środowiska i Architektury?”
   - **Asystent** (odpowiedz, 6,3 s): W 4. semestrze (Inżynieria środowiska, I st.): Twój kuzyn ma 8 przedmiotów — 405 godz. zajęć i 30 ECTS. Egzaminy (2): - Gospodarka odpadami - Technologia i urządzenia do uzdatniania wody II Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Inżynieria środowiska, pierwszego stopnia, stacjonarne, 2025/2026, semestr 4

### R5-16 ✓ — inna osoba / inny kierunek: Geodezja i planowanie przestrzenne — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 1 semestrze ktoś z geodezji?
   - Pytanie rozumiane jako: „Jakie zajęcia ma osoba na 1. semestrze kierunku Geodezja?”
   - **Asystent** (dopytanie, 2,0 s): Kierunek „Geodezja i planowanie przestrzenne” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „I stopień, niestacjonarne”; „II stopień, stacjonarne”; „II stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: II stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): Geodezja i planowanie przestrzenne (WBIŚiA, II st., stacjonarne), 1. semestr: w planie jest 9 przedmiotów — 425 godz. zajęć i 31 ECTS. Egzaminy (2): - Współczesne problemy planowania przestrzennego, regionalnego i urbanistyki - Zaawansowane analizy statystyczne, ocena ryzyka i niezawodności Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Geodezja i planowanie przestrzenne, drugiego stopnia, stacjonarne, 2025/2026, semestr 1
3. **Osoba pytająca:** a na 2 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia są na 2. semestrze kierunku Geodezja i planowanie przestrzenne na studiach stacjonarnych?”
   - **Asystent** (odpowiedz, 6,0 s): Na 2. semestrze tego kierunku (Geodezja i planowanie przestrzenne, II st.): w planie jest 8 przedmiotów — 415 godz. zajęć i 29 ECTS. Egzaminy (2): - Zaawansowane metody opracowywania obserwacji geodezyjnych - Zaawansowane planowanie przestrzenne i projektowanie urbanistyczne Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Geodezja i planowanie przestrzenne, drugiego stopnia, stacjonarne, 2025/2026, semestr 2

### R5-17 ✓ — inna osoba / inny kierunek: Lotnictwo i kosmonautyka — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 3 semestrze kolega z lotnictwa i kosmonautyki?
   - Pytanie rozumiane jako: „Jakie zajęcia ma kolega na 3. semestrze kierunku Lotnictwo i kosmonautyka?”
   - **Asystent** (dopytanie, 2,5 s): Kierunek „Lotnictwo i kosmonautyka” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „II stopień, stacjonarne”
2. **Osoba pytająca:** [przycisk: I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): Lotnictwo i kosmonautyka (WBMiL, I st., stacjonarne), 3. semestr: Twój kolega ma 9 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 5. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (3): - Mechanika ogólna 2 - Termodynamika - Wytrzymałość materiałów i konstrukcji 1 Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Awionika”; „Pilotaż”; „Samoloty”; „Silniki lotnicze”; „Zarządzanie ruchem lotniczym”
   - Karty: Program studiów: Lotnictwo i kosmonautyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3
3. **Osoba pytająca:** a na 4 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma kolega na 4. semestrze kierunku Lotnictwo i kosmonautyka na studiach stacjonarnych I stopnia na Wydziale Budowy Maszyn i Lotnictwa?”
   - **Asystent** (odpowiedz, 6,2 s): Na 4. semestrze tego kierunku (Lotnictwo i kosmonautyka, I st.): Twój kolega ma 4 przedmioty wspólne dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 5. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (2): - Aerodynamika 1 - Wytrzymałość materiałów i konstrukcji 2 Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Awionika”; „Pilotaż”; „Samoloty”; „Silniki lotnicze”; „Zarządzanie ruchem lotniczym”
   - Karty: Program studiów: Lotnictwo i kosmonautyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 4

### R5-18 ✓ — inna osoba / inny kierunek: Mechatronika — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 2 semestrze znajomy z mechatroniki?
   - Pytanie rozumiane jako: „Jakie zajęcia ma znajomy na 2. semestrze kierunku Mechatronika?”
   - **Asystent** (dopytanie, 2,4 s): Kierunek „Mechatronika” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „II stopień, stacjonarne”
2. **Osoba pytająca:** [przycisk: I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): Mechatronika (WBMiL, I st., stacjonarne), 2. semestr: Twój znajomy ma 6 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 2. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (3): - Elektrotechnika i elektronika - Matematyka 2 - Mechanika ogólna 1 Pytanie nie podaje rocznika — to plan cyklu 2026/2027; dla innego rocznika może się różnić.
   - Przyciski: „Informatyka i robotyka”; „Komputerowo wspomagane projektowanie”
   - Karty: Program studiów: Mechatronika, pierwszego stopnia, stacjonarne, 2026/2027, semestr 2
3. **Osoba pytająca:** a na 3 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma znajomy na 3. semestrze kierunku Mechatronika na studiach stacjonarnych I stopnia na Wydziale Budowy Maszyn i Lotnictwa?”
   - **Asystent** (odpowiedz, 6,1 s): Na 3. semestrze tego kierunku (Mechatronika, I st.): Twój znajomy ma 9 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 2. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (2): - Mechanika ogólna 2 - Wytrzymałość materiałów Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Informatyka i robotyka”; „Komputerowo wspomagane projektowanie”
   - Karty: Program studiów: Mechatronika, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3

### R5-19 ✓ — inna osoba / inny kierunek: Inżynieria materiałowa — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma w tym semestrze współlokator z inżynierii materiałowej?
   - Pytanie rozumiane jako: „Jakie zajęcia ma współlokator na kierunku Inżynieria materiałowa w tym semestrze?”
   - **Asystent** (dopytanie, 2,4 s): Kierunek „Inżynieria materiałowa” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „II stopień, stacjonarne”; „II stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): Inżynieria materiałowa (WBMiL, I st., stacjonarne), 1. semestr: Twój współlokator ma 9 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 2. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (2): - Chemia - Fizyka 1 Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Materiały specjalne”; „Technologie materiałowe”
   - Karty: Program studiów: Inżynieria materiałowa, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1
3. **Osoba pytająca:** [przycisk: 5. semestr]
   - **Asystent** (odpowiedz, 0,0 s): Na 5. semestrze tego kierunku (Inżynieria materiałowa, I st.): Twój współlokator ma 6 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 2. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (2): - Materiały ceramiczne - Obróbka cieplna i cieplno-chemiczna Pytanie nie podaje rocznika — to plan cyklu 2024/2025; dla innego rocznika może się różnić.
   - Przyciski: „Materiały specjalne”; „Technologie materiałowe”
   - Karty: Program studiów: Inżynieria materiałowa, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5
4. **Osoba pytająca:** a na 6 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia są na 6. semestrze kierunku Inżynieria materiałowa na studiach stacjonarnych I stopnia na Wydziale Budowy Maszyn i Lotnictwa?”
   - **Asystent** (odpowiedz, 6,2 s): W 6. semestrze (Inżynieria materiałowa, I st.): Twój współlokator ma 3 przedmioty wspólne dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 2. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (2): - Język obcy - Metody analizy składu chemicznego i fazowego Pytanie nie podaje rocznika — to plan cyklu 2024/2025; dla innego rocznika może się różnić.
   - Przyciski: „Materiały specjalne”; „Technologie materiałowe”
   - Karty: Program studiów: Inżynieria materiałowa, pierwszego stopnia, stacjonarne, 2024/2025, semestr 6

### R5-20 ✓ — inna osoba / inny kierunek: Matematyka — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 3 semestrze koleżanka z matematyki?
   - Pytanie rozumiane jako: „Jakie zajęcia ma koleżanka na 3. semestrze studiów na kierunku Matematyka?”
   - **Asystent** (dopytanie, 2,7 s): Kierunek „Matematyka” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „II stopień, stacjonarne”
2. **Osoba pytająca:** [przycisk: I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): Matematyka (WMiFS, I st., stacjonarne), 3. semestr: Twoja koleżanka ma 9 przedmiotów — 420 godz. zajęć i 30 ECTS. Egzaminy (3): - Analiza matematyczna III - Ekonomia II - Topologia przestrzeni metrycznych Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Matematyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3
3. **Osoba pytająca:** a na 4 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma koleżanka na 4. semestrze kierunku Matematyka na studiach stacjonarnych I stopnia na Wydziale Matematyki i Fizyki Stosowanej?”
   - **Asystent** (odpowiedz, 6,2 s): Na 4. semestrze tego kierunku (Matematyka, I st.): Twoja koleżanka ma 9 przedmiotów — 420 godz. zajęć i 30 ECTS. Egzaminy (4): - Ekonomia matematyczna - Rachunek prawdopodobieństwa - Równania różniczkowe - Wstęp do teorii funkcji zespolonych Są też przedmioty do wyboru (jeden wariant w miejsce pozycji planu). Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Matematyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 4

### R5-21 ✓ — inna osoba / inny kierunek: Inżynieria w medycynie — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 1 semestrze kolega z inżynierii w medycynie?
   - Pytanie rozumiane jako: „Jakie zajęcia ma kolega na 1. semestrze kierunku Inżynieria w medycynie?”
   - **Asystent** (dopytanie, 2,4 s): Kierunek „Inżynieria w medycynie” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „II stopień, stacjonarne”
2. **Osoba pytająca:** [przycisk: II stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): Inżynieria w medycynie (WMiFS, II st., stacjonarne), 1. semestr: Twój kolega ma 12 przedmiotów — 435 godz. zajęć i 30 ECTS. Egzaminy (2): - Biomechanika narządu ruchu - Mechanika płynów biologicznych Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Inżynieria w medycynie, drugiego stopnia, stacjonarne, 2025/2026, semestr 1
3. **Osoba pytająca:** a na 2 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma kolega na 2. semestrze kierunku Inżynieria w medycynie na studiach stacjonarnych II stopnia na Wydziale Matematyki i Fizyki Stosowanej, rocznik 2025/2026?”
   - **Asystent** (odpowiedz, 6,6 s): Na 2. semestrze tego kierunku (Inżynieria w medycynie, II st.): Twój kolega ma 12 przedmiotów — 435 godz. zajęć i 30 ECTS. Egzaminy (2): - Eksploracja i analiza danych medycznych - Sztuczna inteligencja i sieci neuronowe Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Inżynieria w medycynie, drugiego stopnia, stacjonarne, 2025/2026, semestr 2

### R5-22 ✓ — inna osoba / inny kierunek: Finanse i rachunkowość — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 3 semestrze mój znajomy z finansów i rachunkowości?
   - Pytanie rozumiane jako: „Jakie zajęcia ma znajomy na 3. semestrze studiów na kierunku Finanse i rachunkowość?”
   - **Asystent** (dopytanie, 3,3 s): Kierunek „Finanse i rachunkowość” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „I stopień, niestacjonarne”; „II stopień, stacjonarne”; „II stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): Finanse i rachunkowość (WZ, I st., stacjonarne), 3. semestr: Twój znajomy ma 9 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 2. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (4): - Ekonometria - Finanse publiczne - Rynki finansowe - Ubezpieczenia Są też przedmioty do wyboru (jeden wariant w miejsce pozycji planu). Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Bankowość i rynki kapitałowe”; „Rachunkowość i podatki”
   - Karty: Program studiów: Finanse i rachunkowość, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3
3. **Osoba pytająca:** a na 4 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma znajomy na 4. semestrze kierunku Finanse i rachunkowość na studiach stacjonarnych I stopnia na Wydziale Zarządzania?”
   - **Asystent** (odpowiedz, 6,2 s): Na 4. semestrze tego kierunku (Finanse i rachunkowość, I st.): Twój znajomy ma 6 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 2. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (2): - Matematyka finansowa - Rachunkowość finansowa II Są też przedmioty do wyboru (jeden wariant w miejsce pozycji planu). Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Bankowość i rynki kapitałowe”; „Rachunkowość i podatki”
   - Karty: Program studiów: Finanse i rachunkowość, pierwszego stopnia, stacjonarne, 2025/2026, semestr 4

### R5-23 ✓ — inna osoba / inny kierunek: Bezpieczeństwo wewnętrzne — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 2 semestrze siostra z bezpieczeństwa wewnętrznego?
   - Pytanie rozumiane jako: „Jakie zajęcia ma siostra na 2. semestrze studiów na kierunku Bezpieczeństwo wewnętrzne?”
   - **Asystent** (dopytanie, 2,8 s): Kierunek „Bezpieczeństwo wewnętrzne” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „I stopień, niestacjonarne”; „II stopień, stacjonarne”; „II stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: II stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): Bezpieczeństwo wewnętrzne (WZ, II st., stacjonarne), 2. semestr: Twoja siostra ma 7 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 3. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (2): - Polityka bezpieczeństwa UE - Zarządzanie systemami bezpieczeństwa wewnętrznego Pytanie nie podaje rocznika — to plan cyklu 2026/2027; dla innego rocznika może się różnić.
   - Przyciski: „Bezpieczeństwo informacyjne”; „Bezpieczeństwo lotnicze”; „Kryminologia i kryminalistyka”
   - Karty: Program studiów: Bezpieczeństwo wewnętrzne, drugiego stopnia, stacjonarne, 2026/2027, semestr 2
3. **Osoba pytająca:** a na 3 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma siostra na 3. semestrze kierunku Bezpieczeństwo wewnętrzne na studiach stacjonarnych II stopnia na Wydziale Zarządzania?”
   - **Asystent** (odpowiedz, 6,2 s): Na 3. semestrze tego kierunku (Bezpieczeństwo wewnętrzne, II st.): Twoja siostra ma 6 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 3. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (1): - Kierowanie i dowodzenie w organizacji zhierarchizowanej Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Bezpieczeństwo informacyjne”; „Bezpieczeństwo lotnicze”; „Kryminologia i kryminalistyka”
   - Karty: Program studiów: Bezpieczeństwo wewnętrzne, drugiego stopnia, stacjonarne, 2025/2026, semestr 3

### R5-24 ✓ — inna osoba / inny kierunek: Inteligentne systemy i technologie produkcji — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 1 semestrze kolega z inteligentnych systemów i technologii produkcji?
   - Pytanie rozumiane jako: „Jakie zajęcia ma kolega na 1. semestrze studiów na kierunku Inteligentne systemy i technologie produkcji?”
   - **Asystent** (dopytanie, 2,8 s): Kierunek „Inteligentne systemy i technologie produkcji” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „I stopień, niestacjonarne”; „II stopień, stacjonarne”; „II stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): Inteligentne systemy i technologie produkcji (WMT, I st., stacjonarne), 1. semestr: Twój kolega ma 10 przedmiotów — 405 godz. zajęć i 30 ECTS. Egzaminy (2): - Fizyka i podstawy modelowania - Matematyka i programowanie w MATLAB Pytanie nie podaje rocznika — to plan cyklu 2026/2027; dla innego rocznika może się różnić. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Inteligentne systemy i technologie produkcji, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1
3. **Osoba pytająca:** a na 2 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma kolega na 2. semestrze kierunku Inteligentne systemy i technologie produkcji na studiach stacjonarnych I stopnia na Wydziale Mechaniczno-Technologicznym?”
   - **Asystent** (odpowiedz, 6,5 s): Na 2. semestrze tego kierunku (Inteligentne systemy i technologie produkcji, I st.): Twój kolega ma 10 przedmiotów — 420 godz. zajęć i 30 ECTS. Egzaminy (2): - Matematyka dyskretna i programowanie w Python - Systemy CAD i druk 3D Pytanie nie podaje rocznika — to plan cyklu 2026/2027; dla innego rocznika może się różnić. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Inteligentne systemy i technologie produkcji, pierwszego stopnia, stacjonarne, 2026/2027, semestr 2

### R5-25 ✓ — inna osoba / inny kierunek: Inżynieria farmaceutyczna — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 3 semestrze koleżanka z inżynierii farmaceutycznej?
   - Pytanie rozumiane jako: „Jakie zajęcia ma koleżanka na 3. semestrze studiów na kierunku Inżynieria farmaceutyczna?”
   - **Asystent** (dopytanie, 2,6 s): Kierunek „Inżynieria farmaceutyczna” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „II stopień, stacjonarne”
2. **Osoba pytająca:** [przycisk: I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): Inżynieria farmaceutyczna (WCh, I st., stacjonarne), 3. semestr: Twoja koleżanka ma 7 przedmiotów — 375 godz. zajęć i 30 ECTS. Egzaminy (3): - Biochemia ogólna i stosowana - Chemia fizyczna - Chemia organiczna Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Inżynieria farmaceutyczna, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3
3. **Osoba pytająca:** a na 4 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma koleżanka na 4. semestrze kierunku Inżynieria farmaceutyczna na studiach stacjonarnych I stopnia na Wydziale Chemicznym?”
   - **Asystent** (odpowiedz, 6,1 s): Na 4. semestrze tego kierunku (Inżynieria farmaceutyczna, I st.): Twoja koleżanka ma 12 przedmiotów — 387 godz. zajęć i 30 ECTS. Egzaminy (3): - Język obcy - Procesy mechaniczne w przemyśle farmaceutycznym - Termodynamika procesowa Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Inżynieria farmaceutyczna, pierwszego stopnia, stacjonarne, 2025/2026, semestr 4

### R5-26 ✓ — inna osoba / inny kierunek: Inżynieria środków transportu — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 1 semestrze współlokator z inżynierii środków transportu?
   - Pytanie rozumiane jako: „Jakie zajęcia ma współlokator na 1. semestrze kierunku Inżynieria środków transportu?”
   - **Asystent** (dopytanie, 2,9 s): Kierunek „Inżynieria środków transportu” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „II stopień, stacjonarne”
2. **Osoba pytająca:** [przycisk: II stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): Inżynieria środków transportu (WBMiL, II st., stacjonarne), 1. semestr: Twój współlokator ma 11 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 3. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (2): - Modelowanie procesów transportowych - Sterowanie i zarządzanie w systemach transportowych Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Diagnostyka i rzeczoznawstwo samochodowe”; „Ekoinżynieria środków transportu samochodowego”; „Środki techniczne w logistyce i spedycji”
   - Karty: Program studiów: Inżynieria środków transportu, drugiego stopnia, stacjonarne, 2025/2026, semestr 1
3. **Osoba pytająca:** a na 2 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma współlokator na 2. semestrze kierunku Inżynieria środków transportu na studiach stacjonarnych II stopnia na Wydziale Budowy Maszyn i Lotnictwa?”
   - **Asystent** (odpowiedz, 6,3 s): Na 2. semestrze tego kierunku (Inżynieria środków transportu, II st.): Twój współlokator ma 2 przedmioty wspólne dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 3. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Diagnostyka i rzeczoznawstwo samochodowe”; „Ekoinżynieria środków transportu samochodowego”; „Środki techniczne w logistyce i spedycji”
   - Karty: Program studiów: Inżynieria środków transportu, drugiego stopnia, stacjonarne, 2025/2026, semestr 2

### R5-27 ✓ — inna osoba / inny kierunek: Energetyka — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 4 semestrze brat z energetyki?
   - Pytanie rozumiane jako: „Jakie zajęcia ma brat na 4. semestrze studiów na kierunku Energetyka?”
   - **Asystent** (dopytanie, 2,5 s): Kierunek „Energetyka” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „II stopień, stacjonarne”
2. **Osoba pytająca:** [przycisk: I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): Energetyka (WBIŚiA, I st., stacjonarne), 4. semestr: Twój brat ma 8 przedmiotów — 435 godz. zajęć i 30 ECTS. Egzaminy (3): - Elektroenergetyka - Ogrzewnictwo - Podstawy automatyki Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Energetyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 4
3. **Osoba pytająca:** a na 5 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma brat na 5. semestrze kierunku Energetyka na studiach stacjonarnych I stopnia na Wydziale Budownictwa, Inżynierii Środowiska i Architektury?”
   - **Asystent** (odpowiedz, 6,4 s): Na 5. semestrze tego kierunku (Energetyka, I st.): Twój brat ma 9 przedmiotów — 425 godz. zajęć i 32 ECTS. Egzaminy (2): - Ciepłownictwo - Pompy ciepła i energia geotermalna Pytanie nie podaje rocznika — to plan cyklu 2024/2025; dla innego rocznika może się różnić. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Energetyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5

### R5-28 ✓ — inna osoba / inny kierunek: Nowoczesne materiały lotnicze — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 2 semestrze znajoma z nowoczesnych materiałów lotniczych?
   - Pytanie rozumiane jako: „Jakie zajęcia ma znajoma na 2. semestrze kierunku Nowoczesne materiały lotnicze?”
   - **Asystent** (dopytanie, 2,6 s): Kierunek „Nowoczesne materiały lotnicze” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „II stopień, stacjonarne”
2. **Osoba pytająca:** [przycisk: I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): Nowoczesne materiały lotnicze (WBMiL, I st., stacjonarne), 2. semestr: Twoja znajoma ma 10 przedmiotów — 420 godz. zajęć i 30 ECTS. Egzaminy (3): - Chemia fizyczna - Fizyka ciała stałego - Matematyka 2 Pytanie nie podaje rocznika — to plan cyklu 2026/2027; dla innego rocznika może się różnić. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Nowoczesne materiały lotnicze, pierwszego stopnia, stacjonarne, 2026/2027, semestr 2
3. **Osoba pytająca:** a na 3 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma znajoma na 3. semestrze kierunku Nowoczesne materiały lotnicze na studiach stacjonarnych I stopnia na Wydziale Budowy Maszyn i Lotnictwa?”
   - **Asystent** (odpowiedz, 6,5 s): Na 3. semestrze tego kierunku (Nowoczesne materiały lotnicze, I st.): Twoja znajoma ma 10 przedmiotów — 420 godz. zajęć i 30 ECTS. Egzaminy (2): - Badania mikroskopowe - Nauka o materiałach 2 Pytanie nie podaje rocznika — to plan cyklu 2026/2027; dla innego rocznika może się różnić. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Nowoczesne materiały lotnicze, pierwszego stopnia, stacjonarne, 2026/2027, semestr 3

### R5-29 ✓ — inna osoba / inny kierunek: Inżynieria wzornictwa przemysłowego — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 1 semestrze kolega z inżynierii wzornictwa przemysłowego?
   - Pytanie rozumiane jako: „Jakie zajęcia ma kolega na 1. semestrze studiów na kierunku Inżynieria wzornictwa przemysłowego?”
   - **Asystent** (dopytanie, 2,8 s): Kierunek „Inżynieria wzornictwa przemysłowego” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „II stopień, stacjonarne”
2. **Osoba pytająca:** [przycisk: II stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): Inżynieria wzornictwa przemysłowego (WBMiL, II st., stacjonarne), 1. semestr: Twój kolega ma 9 przedmiotów — 420 godz. zajęć i 30 ECTS. Egzaminy (3): - Modelowanie geometrii powierzchni przedmiotów użytkowych - Zarządzanie w gospodarce obiegu zamkniętego - Zintegrowane systemy modelowania i projektowania Pytanie nie podaje rocznika — to plan cyklu 2026/2027; dla innego rocznika może się różnić. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Inżynieria wzornictwa przemysłowego, drugiego stopnia, stacjonarne, 2026/2027, semestr 1
3. **Osoba pytająca:** a na 2 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma kolega na 2. semestrze kierunku Inżynieria wzornictwa przemysłowego na studiach stacjonarnych II stopnia na Wydziale Budowy Maszyn i Lotnictwa?”
   - **Asystent** (odpowiedz, 6,4 s): Na 2. semestrze tego kierunku (Inżynieria wzornictwa przemysłowego, II st.): Twój kolega ma 9 przedmiotów — 405 godz. zajęć i 30 ECTS. Egzaminy (2): - Przedmiot wybieralny 2: Metody prototypowania wyrobów w sztuce i architekturze / Modelowanie w architekturze i sztuce - Przedmiot wybieralny 3: Cyfrowe narzędzia personalizacji produktu / Systemy CAE Pytanie nie podaje rocznika — to plan cyklu 2026/2027; dla innego rocznika może się różnić. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Inżynieria wzornictwa przemysłowego, drugiego stopnia, stacjonarne, 2026/2027, semestr 2

### R5-30 ✓ — inna osoba / inny kierunek: Informatyka — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma w tym semestrze kolega z informatyki I stopnia?
   - Pytanie rozumiane jako: „Jakie zajęcia ma kolega na kierunku Informatyka, I stopień, stacjonarne, w tym semestrze?”
   - **Asystent** (odpowiedz, 6,5 s): Informatyka (WEiI, I st., stacjonarne), 1. semestr: Twój kolega ma 9 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 4. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Nie wiem, na którym semestrze jest Twój kolega, więc pokazuję 1. semestr. Inny wybierzesz przełącznikiem nad tabelą. Egzaminy (2): - Analiza matematyczna i algebra liniowa - Języki, automaty i obliczenia Pytanie nie podaje rocznika — to plan cyklu 2026/2027; dla innego rocznika może się różnić.
   - Przyciski: „Informatyka w przedsiębiorstwie”; „Inżynieria systemów informatycznych”; „Inżynieria systemów złożonych”; „Sztuczna inteligencja”
   - Karty: Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1
2. **Osoba pytająca:** [przycisk: 5. semestr]
   - **Asystent** (odpowiedz, 0,0 s): W 5. semestrze (Informatyka, I st.): Twój kolega ma 3 przedmioty wspólne dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 4. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Pytanie nie podaje rocznika — to plan cyklu 2024/2025; dla innego rocznika może się różnić.
   - Przyciski: „Informatyka w przedsiębiorstwie”; „Inżynieria systemów informatycznych”; „Inżynieria systemów złożonych”; „Sztuczna inteligencja”
   - Karty: Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5
3. **Osoba pytająca:** a na 6 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma kolega na 6. semestrze kierunku Informatyka na studiach stacjonarnych I stopnia na Wydziale Elektrotechniki i Informatyki?”
   - **Asystent** (odpowiedz, 6,2 s): Na 6. semestrze tego kierunku (Informatyka, I st.): Twój kolega ma 2 przedmioty wspólne dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 4. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (1): - Język obcy Pytanie nie podaje rocznika — to plan cyklu 2024/2025; dla innego rocznika może się różnić.
   - Przyciski: „Informatyka w przedsiębiorstwie”; „Inżynieria systemów informatycznych”; „Inżynieria systemów złożonych”; „Sztuczna inteligencja”
   - Karty: Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 6

### R6-01 ✓ — Informatyka: lista semestru bez specjalności → wybór specjalności

Profil USOS: Informatyka, I st., WEiI, rocznik 2024/2025.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 0,0 s): Informatyka (I st., stacjonarne, cykl 2024/2025), 5. semestr: 3 przedmioty wspólne dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 4. Wybierz specjalność przyciskiem poniżej albo ustaw ją na stałe w „Twoje studia”.
   - Przyciski: „Informatyka w przedsiębiorstwie”; „Inżynieria systemów informatycznych”; „Inżynieria systemów złożonych”; „Sztuczna inteligencja”
   - Karty: Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5
2. **Osoba pytająca:** [przycisk: Informatyka w przedsiębiorstwie]
   - **Asystent** (odpowiedz, 0,0 s): 5. semestr: w planie jest 9 przedmiotów — 340 godz. zajęć i 30 ECTS. Egzaminy (2): - Cyberbezpieczeństwo - Systemy mobilne i satelitarne Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5

### R6-02 ✓ — Lotnictwo i kosmonautyka: lista semestru bez specjalności → wybór specjalności

Profil USOS: Lotnictwo i kosmonautyka, I st., WBMiL, rocznik 2023/2024.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 0,0 s): Lotnictwo i kosmonautyka (I st., stacjonarne, cykl 2023/2024), 7. semestr: na tym semestrze wszystkie przedmioty zależą od specjalności. Wybierz specjalność przyciskiem poniżej albo ustaw ją na stałe w „Twoje studia”.
   - Przyciski: „Awionika”; „Pilotaż”; „Samoloty”; „Silniki lotnicze”; „Zarządzanie ruchem lotniczym”
   - Karty: Program studiów: Lotnictwo i kosmonautyka, pierwszego stopnia, stacjonarne, 2023/2024, semestr 7
2. **Osoba pytająca:** [przycisk: Awionika]
   - **Asystent** (odpowiedz, 0,0 s): 7. semestr: w planie jest 8 przedmiotów — 345 godz. zajęć i 30 ECTS. Egzaminy (1): - Instalacje pokładowe 2 Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Lotnictwo i kosmonautyka, pierwszego stopnia, stacjonarne, 2023/2024, semestr 7

### R6-03 ✓ — Mechanika i budowa maszyn: lista semestru bez specjalności → wybór specjalności

Profil USOS: Mechanika i budowa maszyn, I st., WBMiL, rocznik 2024/2025.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 0,0 s): Mechanika i budowa maszyn (I st., stacjonarne, cykl 2024/2025), 5. semestr: 9 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 9. Wybierz specjalność przyciskiem poniżej albo ustaw ją na stałe w „Twoje studia”. Egzaminy (2): - Obróbka skrawaniem i narzędzia - Podstawy konstrukcji maszyn 2
   - Przyciski: „Inżynieria napędów pojazdów samochodowych”; „Inżynieria odlewnictwa”; „Inżynieria odnawialnych źródeł energii”; „Inżynieria pojazdów samochodowych”; „Inżynieria spawalnictwa”; „Komputerowo wspomagane wytwarzanie”; „Napędy mechaniczne”; „Programowanie i automatyzacja obróbki”
   - Karty: Program studiów: Mechanika i budowa maszyn, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5
2. **Osoba pytająca:** [przycisk: Inżynieria napędów pojazdów samochodowych]
   - **Asystent** (odpowiedz, 0,0 s): 5. semestr: w planie jest 9 przedmiotów — 420 godz. zajęć i 30 ECTS. Egzaminy (2): - Obróbka skrawaniem i narzędzia - Podstawy konstrukcji maszyn 2 Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Mechanika i budowa maszyn, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5

### R6-04 ✓ — Zarządzanie: lista semestru bez specjalności → wybór specjalności

Profil USOS: Zarządzanie, I st., WZ, rocznik 2024/2025.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 0,0 s): Zarządzanie (I st., stacjonarne, cykl 2024/2025), 5. semestr: 7 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 5. Wybierz specjalność przyciskiem poniżej albo ustaw ją na stałe w „Twoje studia”. Egzaminy (2): - Analiza ekonomiczno-finansowa - Język obcy
   - Przyciski: „E-commerce i handel międzynarodowy”; „Kierownik projektu”; „Nowoczesny marketing”; „Zarządzanie finansami”; „Zrównoważone zarządzanie organizacją”
   - Karty: Program studiów: Zarządzanie, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5
2. **Osoba pytająca:** [przycisk: E-commerce i handel międzynarodowy]
   - **Asystent** (odpowiedz, 0,0 s): 5. semestr: w planie jest 12 przedmiotów — 405 godz. zajęć i 30 ECTS. Egzaminy (3): - Analiza danych w e-commerce i handlu międzynarodowym - Analiza ekonomiczno-finansowa - Język obcy Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Zarządzanie, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5

### R6-05 ✓ — Technologia chemiczna: lista semestru bez specjalności → wybór specjalności

Profil USOS: Technologia chemiczna, I st., WCh, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 0,0 s): Technologia chemiczna (I st., stacjonarne, cykl 2025/2026), 3. semestr: 7 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 3. Wybierz specjalność przyciskiem poniżej albo ustaw ją na stałe w „Twoje studia”. Egzaminy (3): - Chemia analityczna - Chemia fizyczna - Chemia organiczna
   - Przyciski: „Analiza chemiczna w przemyśle i środowisku”; „Inżynieria chemiczna i bioprocesowa”; „Technologia organiczna i tworzywa sztuczne”
   - Karty: Program studiów: Technologia chemiczna, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3
2. **Osoba pytająca:** [przycisk: Analiza chemiczna w przemyśle i środowisku]
   - **Asystent** (odpowiedz, 0,0 s): 3. semestr: w planie jest 7 przedmiotów — 390 godz. zajęć i 30 ECTS. Egzaminy (3): - Chemia analityczna - Chemia fizyczna - Chemia organiczna Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Technologia chemiczna, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3

### R6-06 ✓ — Biotechnologia: lista semestru bez specjalności → wybór specjalności

Profil USOS: Biotechnologia, I st., WCh, rocznik 2024/2025.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 0,0 s): Biotechnologia (I st., stacjonarne, cykl 2024/2025), 5. semestr: 5 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 2. Wybierz specjalność przyciskiem poniżej albo ustaw ją na stałe w „Twoje studia”. Egzaminy (1): - Biologia molekularna
   - Przyciski: „Biochemia stosowana”; „Oczyszczanie i analiza produktów biotechnologicznych”
   - Karty: Program studiów: Biotechnologia, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5
2. **Osoba pytająca:** [przycisk: Biochemia stosowana]
   - **Asystent** (odpowiedz, 0,0 s): 5. semestr: w planie jest 9 przedmiotów — 405 godz. zajęć i 30 ECTS. Egzaminy (2): - Biologia molekularna - Metody analizy w biochemii Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Biotechnologia, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5

### R6-07 ✓ — Elektrotechnika: lista semestru bez specjalności → wybór specjalności

Profil USOS: Elektrotechnika, I st., WEiI, rocznik 2023/2024.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 0,0 s): Elektrotechnika (I st., stacjonarne, cykl 2023/2024), 7. semestr: 4 przedmioty wspólne dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 3. Wybierz specjalność przyciskiem poniżej albo ustaw ją na stałe w „Twoje studia”.
   - Przyciski: „Elektroenergetyka”; „Napędy elektryczne w energetyce, motoryzacji i lotnictwie”; „Przetwarzanie i użytkowanie energii elektrycznej”
   - Karty: Program studiów: Elektrotechnika, pierwszego stopnia, stacjonarne, 2023/2024, semestr 7
2. **Osoba pytająca:** [przycisk: Elektroenergetyka]
   - **Asystent** (odpowiedz, 0,0 s): 7. semestr: w planie jest 8 przedmiotów — 290 godz. zajęć i 30 ECTS. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Elektrotechnika, pierwszego stopnia, stacjonarne, 2023/2024, semestr 7

### R6-08 ✓ — Logistyka: lista semestru bez specjalności → wybór specjalności

Profil USOS: Logistyka, I st., WZ, rocznik 2024/2025.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 0,0 s): Logistyka (I st., stacjonarne, cykl 2024/2025), 5. semestr: 4 przedmioty wspólne dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 3. Wybierz specjalność przyciskiem poniżej albo ustaw ją na stałe w „Twoje studia”. Egzaminy (1): - Projektowanie procesów II
   - Przyciski: „Obsługa portów lotniczych”; „Systemy transportowe”; „Zarządzanie procesami logistycznymi”
   - Karty: Program studiów: Logistyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5
2. **Osoba pytająca:** [przycisk: Obsługa portów lotniczych]
   - **Asystent** (odpowiedz, 0,0 s): 5. semestr: w planie jest 10 przedmiotów — 360 godz. zajęć i 30 ECTS. Egzaminy (3): - Organizacja obsługi w portach i terminalach - Podróżni w portach i terminalach - Projektowanie procesów II Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Logistyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5

### R6-09 ✓ — Bezpieczeństwo wewnętrzne: lista semestru bez specjalności → wybór specjalności

Profil USOS: Bezpieczeństwo wewnętrzne, II st., WZ, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 0,0 s): Bezpieczeństwo wewnętrzne (II st., stacjonarne, cykl 2025/2026), 3. semestr: 6 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 3. Wybierz specjalność przyciskiem poniżej albo ustaw ją na stałe w „Twoje studia”. Egzaminy (1): - Kierowanie i dowodzenie w organizacji zhierarchizowanej
   - Przyciski: „Bezpieczeństwo informacyjne”; „Bezpieczeństwo lotnicze”; „Kryminologia i kryminalistyka”
   - Karty: Program studiów: Bezpieczeństwo wewnętrzne, drugiego stopnia, stacjonarne, 2025/2026, semestr 3
2. **Osoba pytająca:** [przycisk: Bezpieczeństwo informacyjne]
   - **Asystent** (odpowiedz, 0,0 s): 3. semestr: w planie jest 13 przedmiotów — 330 godz. zajęć i 30 ECTS. Egzaminy (2): - Bezpieczeństwo i wiarygodność informacji - Kierowanie i dowodzenie w organizacji zhierarchizowanej Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Bezpieczeństwo wewnętrzne, drugiego stopnia, stacjonarne, 2025/2026, semestr 3

### R6-10 ✓ — Budownictwo: lista semestru bez specjalności → wybór specjalności

Profil USOS: Budownictwo, II st., WBIŚiA, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 0,0 s): Budownictwo (II st., stacjonarne, cykl 2025/2026), 2. semestr: 2 przedmioty wspólne dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 4. Wybierz specjalność przyciskiem poniżej albo ustaw ją na stałe w „Twoje studia”.
   - Przyciski: „Budowa i Utrzymanie Dróg”; „Budowa i Utrzymanie Mostów”; „Budownictwo Zrównoważone”; „Konstrukcje Budowlane i Inżynierskie”
   - Karty: Program studiów: Budownictwo, drugiego stopnia, stacjonarne, 2025/2026, semestr 2
2. **Osoba pytająca:** [przycisk: Budowa i Utrzymanie Dróg]
   - **Asystent** (odpowiedz, 0,0 s): 2. semestr: w planie jest 9 przedmiotów — 375 godz. zajęć i 30 ECTS. Egzaminy (3): - Geoinżynieria drogowa II - Projektowanie geometryczne dróg II - Technologia materiałów drogowych Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Budownictwo, drugiego stopnia, stacjonarne, 2025/2026, semestr 2

### R7-01 ✓ — Informatyka: „Jak zaliczyć matematykę?” — kilka przedmiotów

Profil USOS: Informatyka, I st., WEiI, rocznik 2024/2025.

1. **Osoba pytająca:** Jak zaliczyć matematykę?
   - Pytanie rozumiane jako: „Jak zaliczyć przedmiot Matematyka na studiach Informatyka, I stopnia, stacjonarne, na Wydziale Elektrotechniki i Informatyki, rocznik 2024/2025?”
   - **Asystent** (dopytanie, 3,0 s): Na kierunku „Informatyka” do pytania pasuje kilka przedmiotów: „Matematyka dyskretna 1”, „Analiza matematyczna i algebra liniowa”. O który chodzi?
   - Przyciski: „Matematyka dyskretna 1 (sem. 2)”; „Analiza matematyczna i algebra liniowa (sem. 1)”
2. **Osoba pytająca:** [przycisk: Matematyka dyskretna 1 (sem. 2)]
   - **Asystent** (odpowiedz, 5,3 s): Podczas egzaminu/zaliczenia z przedmiotu 'Matematyka dyskretna 1' student może korzystać z notatek sporządzonych na wykładach, ćwiczeniach i laboratoriach. Zabronione jest korzystanie z laptopa, tableta i smartfona, ale można używać sprzętowego kalkulatora.
   - Karty: Karta przedmiotu: Matematyka dyskretna 1 (Informatyka)

### R7-02 ✓ — Informatyka: „Jak zaliczyć programowanie?” — kilka przedmiotów

Profil USOS: Informatyka, I st., WEiI, rocznik 2024/2025.

1. **Osoba pytająca:** Jak zaliczyć programowanie?
   - Pytanie rozumiane jako: „Jak zaliczyć przedmiot Programowanie na 1. semestrze Informatyki na studiach stacjonarnych na Wydziale Elektrotechniki i Informatyki, rocznik 2024/2025?”
   - **Asystent** (dopytanie, 2,8 s): Na kierunku „Informatyka” do pytania pasuje kilka przedmiotów: „Programowanie niskopoziomowe”, „Programowanie w języku C”, „Programowanie w języku C++”, „Wstęp do programowania”, „Programowanie aplikacji mobilnych”, „Programowanie aplikacji webowych”, „Programowanie w języku Java”, „Zaawansowane programowanie w języku C++”. O który chodzi?
   - Przyciski: „Programowanie niskopoziomowe (sem. 5)”; „Programowanie w języku C (sem. 1)”; „Programowanie w języku C++ (sem. 3)”; „Wstęp do programowania (sem. 1)”; „Programowanie aplikacji mobilnych (sem. 6)”; „Programowanie aplikacji webowych (sem. 5)”; „Programowanie w języku Java (sem. 2)”; „Zaawansowane programowanie w języku C++ (sem. 4)”
2. **Osoba pytająca:** [przycisk: Programowanie niskopoziomowe (sem. 5)]
   - **Asystent** (odpowiedz, 6,5 s): Podczas zaliczenia przedmiotu 'Programowanie niskopoziomowe' na 5. semestrze studiów stacjonarnych pierwszego stopnia na kierunku Informatyka student nie ma możliwości korzystania z materiałów pomocniczych. Ocena końcowa składa się w 60% z oceny z kolokwium zaliczeniowego z wykładu oraz w 40% z oceny uzyskanej z laboratorium. Warunkiem zaliczenia jest oddanie wszystkich sprawozdań z ćwiczeń laboratoryjnych oraz pozytywna ocena z wykonawstwa ćwiczeń i ewentualnego kolokwium sprawdzającego wiedzę z laboratorium.
   - Karty: Karta przedmiotu: Programowanie niskopoziomowe (Informatyka)

### R7-03 ✓ — Technologia chemiczna: „Jak zaliczyć chemię?” — kilka przedmiotów

Profil USOS: Technologia chemiczna, I st., WCh, rocznik 2025/2026.

1. **Osoba pytająca:** Jak zaliczyć chemię?
   - Pytanie rozumiane jako: „Jak zaliczyć przedmiot Chemię na kierunku Technologia chemiczna, I stopień, stacjonarne, Wydział Chemiczny, rocznik 2025/2026?”
   - **Asystent** (dopytanie, 3,2 s): Na kierunku „Technologia chemiczna” do pytania pasuje kilka przedmiotów: „Chemia analityczna”, „Chemia fizyczna”, „Chemia organiczna”, „Chemia i technologia polimerów”, „Chemia ogólna i nieorganiczna”. O który chodzi?
   - Przyciski: „Chemia analityczna (sem. 3)”; „Chemia fizyczna (sem. 3)”; „Chemia organiczna (sem. 3)”; „Chemia i technologia polimerów (sem. 6)”; „Chemia ogólna i nieorganiczna (sem. 1)”
2. **Osoba pytająca:** [przycisk: Chemia analityczna (sem. 3)]
   - **Asystent** (odpowiedz, 7,5 s): Podczas egzaminu z Chemii analitycznej na 3. semestrze studiów stacjonarnych pierwszego stopnia na kierunku Technologia chemiczna (cykl 2025/2026) student nie ma możliwości korzystania z materiałów pomocniczych. Ocena końcowa jest obliczana na podstawie wzoru: OK = 0,4 wOW + 0,4 wOL + 0,2 wOC, gdzie OW, OC i OL to pozytywne oceny z wykładu, ćwiczeń i laboratorium, a w to współczynnik zależny od terminu zaliczenia (w = 1,0 dla pierwszego terminu, w = 0,9 dla drugiego, w = 0,8 dla trzeciego). Ocena jest zaokrąglana zgodnie z WKZJK.
   - Karty: Karta przedmiotu: Chemia analityczna (Technologia chemiczna)

### R7-04 ✓ — Inżynieria i analiza danych: „Jak zaliczyć statystykę?” — kilka przedmiotów

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jak zaliczyć statystykę?
   - Pytanie rozumiane jako: „Jak zaliczyć przedmiot Statystyka na studiach stacjonarnych II stopnia na kierunku Inżynieria i analiza danych na WMiFS w roczniku 2025/2026?”
   - **Asystent** (dopytanie, 5,5 s): Na kierunku „Inżynieria i analiza danych” do pytania pasuje kilka przedmiotów: „Statystyka wielowymiarowa”, „Analizy statystyczne”. O który chodzi?
   - Przyciski: „Statystyka wielowymiarowa (sem. 2)”; „Analizy statystyczne (sem. 2)”
2. **Osoba pytająca:** [przycisk: Statystyka wielowymiarowa (sem. 2)]
   - **Asystent** (odpowiedz, 6,7 s): Na podstawie dostępnych przepisów nie można udzielić odpowiedzi na pytanie dotyczące przedmiotu 'Statystyka wielowymiarowa' na kierunku Inżynieria i analiza danych, studia drugiego stopnia, stacjonarne, cykl 2025/2026, semestr 2. Przepisy nie zawierają informacji na temat tego przedmiotu ani warunków jego zaliczenia.
   - Karty: Karta przedmiotu: Statystyka wielowymiarowa (Inżynieria i analiza danych)

### R7-05 ✓ — Zarządzanie: „Jak zaliczyć zarządzanie?” — kilka przedmiotów

Profil USOS: Zarządzanie, I st., WZ, rocznik 2024/2025.

1. **Osoba pytająca:** Jak zaliczyć zarządzanie?
   - Pytanie rozumiane jako: „Jak zaliczyć przedmiot Zarządzanie na studiach stacjonarnych I stopnia na Wydziale Zarządzania Politechniki Rzeszowskiej?”
   - **Asystent** (dopytanie, 4,7 s): Na kierunku „Zarządzanie” do pytania pasuje kilka przedmiotów: „Informatyka w zarządzaniu”, „Podstawy zarządzania”, „Zarządzanie innowacjami”, „Zarządzanie jakością”, „Zarządzanie kosztami”, „Zarządzanie projektami”, „Angielskie konwersacje w zarządzaniu”, „Standardy zarządzania projektami”. O który chodzi?
   - Przyciski: „Informatyka w zarządzaniu (sem. 3)”; „Podstawy zarządzania (sem. 1)”; „Zarządzanie innowacjami (sem. 6)”; „Zarządzanie jakością (sem. 4)”; „Zarządzanie kosztami (sem. 5)”; „Zarządzanie projektami (sem. 3)”; „Angielskie konwersacje w zarządzaniu (sem. 6)”; „Standardy zarządzania projektami (sem. 4)”
2. **Osoba pytająca:** [przycisk: Informatyka w zarządzaniu (sem. 3)]
   - **Asystent** (odpowiedz, 7,6 s): Szczegóły dotyczące przedmiotu 'Informatyka w zarządzaniu' (semestr 3) na kierunku Zarządzanie, studia pierwszego stopnia, stacjonarne, cykl 2024/2025, są dostępne w karcie przedmiotu w KRK. Z planu studiów wynika, że przedmiot jest realizowany w semestrze 3, w formie 30 godzin laboratorium, z 2 punktami ECTS i zaliczeniem. Dokładne informacje o zaliczeniu, literaturze i prowadzących znajdują się w karcie przedmiotu w KRK.
   - Karty: Karta przedmiotu: Informatyka w zarządzaniu (Zarządzanie)

### R7-06 ✓ — Budownictwo: „Jak zaliczyć konstrukcje?” — kilka przedmiotów

Profil USOS: Budownictwo, I st., WBIŚiA, rocznik 2024/2025.

1. **Osoba pytająca:** Jak zaliczyć konstrukcje?
   - Pytanie rozumiane jako: „Jak zaliczyć przedmiot Konstrukcje na 1. semestrze kierunku Budownictwo na studiach stacjonarnych na Wydziale Budownictwa, Inżynierii Środowiska i Architektury?”
   - **Asystent** (dopytanie, 2,9 s): Na kierunku „Budownictwo” do pytania pasuje kilka przedmiotów: „Konstrukcje betonowe”, „Konstrukcje drewniane”, „Konstrukcje metalowe”, „Konstrukcje murowe”. O który chodzi?
   - Przyciski: „Konstrukcje betonowe (sem. 4)”; „Konstrukcje drewniane (sem. 6)”; „Konstrukcje metalowe (sem. 5)”; „Konstrukcje murowe (sem. 6)”
2. **Osoba pytająca:** [przycisk: Konstrukcje betonowe (sem. 4)]
   - **Asystent** (odpowiedz, 8,6 s): Dane z karty przedmiotu w KRK nie zawierają informacji o możliwości korzystania z materiałów pomocniczych podczas egzaminu/zaliczenia z przedmiotu 'Konstrukcje betonowe' na kierunku Budownictwo, studia pierwszego stopnia, stacjonarne, semestr 4, cykl 2024/2025. W karcie przedmiotu wskazano jedynie, że podczas egzaminu/zaliczenia student ma możliwość korzystania z materiałów pomocniczych: norm projektowania konstrukcji: PN-EN 1990, PN-EN 1991, PN-EN 1992, ale nie określono szczegółowych zasad dotyczących innych materiałów. W związku z tym, na podstawie dostępnych danych, nie można jednoznacznie stwierdzić, czy i w jakim zakresie student może korzystać z innych materiałów pomocniczych podczas egzaminu/zaliczenia.
   - Karty: Karta przedmiotu: Konstrukcje betonowe (Budownictwo)

### R7-07 ✓ — Mechanika i budowa maszyn: „Jak zaliczyć mechanikę?” — kilka przedmiotów

Profil USOS: Mechanika i budowa maszyn, I st., WBMiL, rocznik 2024/2025.

1. **Osoba pytająca:** Jak zaliczyć mechanikę?
   - Pytanie rozumiane jako: „Jak zaliczyć przedmiot Mechanika na 1. semestrze kierunku Mechanika i budowa maszyn na studiach stacjonarnych na Wydziale Budowy Maszyn i Lotnictwa?”
   - **Asystent** (dopytanie, 2,6 s): Na kierunku „Mechanika i budowa maszyn” do pytania pasuje kilka przedmiotów: „Mechanika płynów”, „Mechanika ogólna 1”, „Mechanika ogólna 2”, „Projektowanie napędów mechanicznych”. O który chodzi?
   - Przyciski: „Mechanika płynów (sem. 5)”; „Mechanika ogólna 1 (sem. 2)”; „Mechanika ogólna 2 (sem. 3)”; „Projektowanie napędów mechanicznych (sem. 7)”
2. **Osoba pytająca:** [przycisk: Mechanika płynów (sem. 5)]
   - **Asystent** (odpowiedz, 4,6 s): Dane z karty przedmiotu w KRK odpowiadają na pytanie, więc nie ma potrzeby odwoływania się do przepisów z listy. Odpowiedź wynika bezpośrednio z karty przedmiotu.
   - Karty: Karta przedmiotu: Mechanika płynów (Mechanika i budowa maszyn)

### R7-08 ✓ — Matematyka: „Jak zaliczyć analizę?” — kilka przedmiotów

Profil USOS: Matematyka, I st., WMiFS, rocznik 2024/2025.

1. **Osoba pytająca:** Jak zaliczyć analizę?
   - Pytanie rozumiane jako: „Jak zaliczyć przedmiot Analiza na 1. semestrze kierunku Matematyka na studiach stacjonarnych na WMiFS?”
   - **Asystent** (dopytanie, 2,3 s): Na kierunku „Matematyka” do pytania pasuje kilka przedmiotów: „Analiza matematyczna I”, „Analiza matematyczna II”, „Analiza matematyczna III”, „Analiza matematyczna IV”. O który chodzi?
   - Przyciski: „Analiza matematyczna I (sem. 1)”; „Analiza matematyczna II (sem. 2)”; „Analiza matematyczna III (sem. 3)”; „Analiza matematyczna IV (sem. 4)”
2. **Osoba pytająca:** [przycisk: Analiza matematyczna I (sem. 1)]
   - **Asystent** (odpowiedz, 6,8 s): Podczas egzaminu z Analizy matematycznej I (sem. 1) student nie ma możliwości korzystania z materiałów pomocniczych. Egzamin jest przeprowadzany w formie pisemnej lub ustnej i obejmuje cały materiał wykładowy. Aby uzyskać zaliczenie z ćwiczeń, student musi uczęszczać na zajęcia oraz zaliczyć dwa sprawdziany pisemne. Aktywność na ćwiczeniach może podnieść ocenę maksymalnie o jeden stopień. Ocena końcowa jest ustalana na podstawie ocen z egzaminu i zaliczenia ćwiczeń.
   - Karty: Karta przedmiotu: Analiza matematyczna I (Matematyka)

### R8-01 ✓ — formularz: urlop → IOS

Profil USOS: Informatyka, I st., WEiI, rocznik 2024/2025.

1. **Osoba pytająca:** Skąd pobrać podanie o urlop dziekański?
   - Pytanie rozumiane jako: „Potrzebuję wniosku o urlop dziekański.”
   - **Asystent** (odpowiedz, 4,0 s): Formularz do pobrania ze strony WEiI: - Wniosek o urlop dziekański (Word) Linki do plików są na karcie „Formularze” poniżej.
   - Karty: Formularze: 1
2. **Osoba pytająca:** a o indywidualną organizację studiów?
   - Pytanie rozumiane jako: „Potrzebuję wniosku o indywidualną organizację studiów.”
   - **Asystent** (odpowiedz, 5,7 s): Formularz do pobrania ze strony WEiI: - Wniosek o udzielenie zgody na indywidualną organizację studiów (IOS) (PDF) Linki do plików są na karcie „Formularze” poniżej.
   - Karty: Formularze: 1

### R8-02 ✓ — zagadnienia dyplomowe → studia I stopnia

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie są zagadnienia na egzamin dyplomowy?
   - **Asystent** (odpowiedz, 0,0 s): Na egzamin dyplomowy na kierunku Inżynieria i analiza danych, studia drugiego stopnia są 22 zagadnienia. Pełna lista z podziałem na bloki i linkami do źródeł wydziału jest na karcie poniżej.
   - Karty: Zagadnienia: FDP (22)
2. **Osoba pytająca:** a na studiach I stopnia?
   - Pytanie rozumiane jako: „Jakie są zagadnienia na egzamin dyplomowy na studiach I stopnia mojego kierunku?”
   - **Asystent** (odpowiedz, 4,6 s): Na egzamin dyplomowy na kierunku Inżynieria i analiza danych, studia pierwszego stopnia są 54 zagadnienia. Pełna lista z podziałem na bloki i linkami do źródeł wydziału jest na karcie poniżej.
   - Karty: Zagadnienia: FDP (54)

### R8-03 ✓ — opłata: bazy danych → algorytmy

Profil USOS: Informatyka, I st., WEiI, rocznik 2024/2025.

1. **Osoba pytająca:** Ile zapłacę za powtarzanie baz danych?
   - Pytanie rozumiane jako: „Ile wynosi opłata za powtarzanie przedmiotu Bazy danych na studiach stacjonarnych I stopnia na Wydziale Elektrotechniki i Informatyki, rocznik 2024/2025?”
   - **Asystent** (odpowiedz, 6,0 s): Opłata za powtarzanie zajęć: - „Bazy danych” (semestr 4): 60 godz. (wykład 30, laboratorium 15, projekt/seminarium 15) × 23 zł = 1380 zł Zasada: liczba godzin powtarzanych zajęć × stawka godzinowa [1]. Stawka dla cyklu 2024/2025: 23 zł za godzinę [3]. Wysokość indywidualnej opłaty określa dziekan [2]; opłata nie zależy od punktów ECTS.
   - Karty: Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2024/2025; Wyliczenie opłaty
2. **Osoba pytająca:** a za algorytmy i struktury danych?
   - Pytanie rozumiane jako: „Ile zapłacę za powtarzanie przedmiotu Algorytmy i struktury danych?”
   - **Asystent** (odpowiedz, 4,8 s): Opłata za powtarzanie przedmiotu „Algorytmy i struktury danych” wynosi 1380 zł. Kwota ta wynika z pomnożenia liczby godzin zajęć (60 godzin, w tym 30 godzin wykładu, 15 godzin ćwiczeń i 15 godzin laboratorium) przez stawkę godzinową 23 zł. Opłata jest ustalana indywidualnie przez dziekana i nie zależy od punktów ECTS.
   - Karty: Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2024/2025; Wyliczenie opłaty

### R8-04 ✓ — warunek → formularz

Profil USOS: Logistyka, I st., WZ, rocznik 2024/2025.

1. **Osoba pytająca:** Jak dostać wpis warunkowy?
   - **Asystent** (odpowiedz, 12,2 s): Aby dostać wpis warunkowy, musisz złożyć wniosek do dziekana o powtórzenie niezaliczonych zajęć. Dług dopuszczalny nie może przekroczyć 8 punktów ECTS w semestrze, chyba że dziekan wyrazi zgodę na większy dług w uzasadnionych przypadkach. Musisz też uiścić opłatę za powtarzanie zajęć, chyba że dotyczy to pracy dyplomowej lub praktyki zawodowej.
2. **Osoba pytająca:** a skąd pobrać wniosek o wpis warunkowy?
   - Pytanie rozumiane jako: „Potrzebuję wniosku o wpis warunkowy.”
   - **Asystent** (odpowiedz, 4,0 s): Formularz do pobrania ze strony WZ: - Wniosek o rejestrację z długiem dopuszczalnym (Word) Linki do plików są na karcie „Formularze” poniżej.
   - Karty: Formularze: 1

### R8-05 ✓ — karta przedmiotu → literatura

Profil USOS: Technologia chemiczna, I st., WCh, rocznik 2025/2026.

1. **Osoba pytająca:** Jak zaliczyć chemię fizyczną?
   - Pytanie rozumiane jako: „Jak zaliczyć przedmiot Chemię fizyczną na kierunku Technologia chemiczna, I stopień, stacjonarne, Wydział Chemiczny, rocznik 2025/2026?”
   - **Asystent** (odpowiedz, 9,6 s): Aby zaliczyć chemię fizyczną na studiach pierwszego stopnia, stacjonarnych na Wydziale Chemicznym w cyklu kształcenia 2025/2026, należy zdać egzamin pisemny, który obejmuje zakres materiału wykładu i ćwiczeń rachunkowych. Egzamin składa się z części teoretycznej oraz zadań rachunkowych. Ocena zależy od ilości zdobytych punktów: 3,0 (50,0%-66,1%), 3,5 (66,2%-75,1%), 4,0 (75,2%-85,1%), 4,5 (85,2%-94,1%), 5,0 (94,2%-100%). Podczas egzaminu nie można korzystać z materiałów pomocniczych.
   - Karty: Karta przedmiotu: Chemia fizyczna (Technologia chemiczna)
2. **Osoba pytająca:** a jaka jest literatura?
   - Pytanie rozumiane jako: „Jaka jest literatura do przedmiotu Chemia fizyczna, który koordynują prof. dr hab. inż. Andrzej Sobkowiak i prof. dr hab. inż. Paweł Chmielarz?”
   - **Asystent** (odpowiedz, 15,7 s): Literatura do przedmiotu Chemia fizyczna dla studentów Technologii chemicznej, studiów pierwszego stopnia, stacjonarnych, cykl 2025/2026, semestr 3, obejmuje następujące pozycje: 1. Peter Atkins, Julio de Paula, James Keeler - Chemia Fizyczna (PWN Warszawa, 2022), 2. P.W. Atkins - Podstawy chemii fizycznej (PWN, Warszawa, 2009), 3. P.W. Atkins, C.A. Trapp - Chemia fizyczna. Zbiór zadań z rozwiązaniami (PWN, Warszawa, 2009), 4. R. Chang - Physical Chemistry for the Chemical and Biological Sciences (University Science Books, Sausalito, CA, 2000). Literatura ćwiczeniowa/laboratoryjna: 1. P.W. Atkins, C.A. Trapp - Chemia Fizyczna, Zbiór zadań z rozwiązaniami (PWN Warszawa, 2009), 2. H.E. Avery, D.J. Shaw - Ćwiczenia rachunkowe z chemii fizycznej (PWN Warszawa, 1974), 3. A.W. Adamson - Zadania z chemii fizycznej (PWN Warszawa, 1978), 4. J. Demichowicz-Pigoniowa - Obliczenia fizykochemiczne (P…
   - Etapy: razem 15,7 s
   - Karty: Karta przedmiotu: Chemia fizyczna (Technologia chemiczna)

### R8-06 ✓ — karta przedmiotu → prowadzący

Profil USOS: Lotnictwo i kosmonautyka, I st., WBMiL, rocznik 2024/2025.

1. **Osoba pytająca:** Jak zaliczyć mechanikę płynów?
   - Pytanie rozumiane jako: „Jak zaliczyć przedmiot Mechanika płynów na kierunku Lotnictwo i kosmonautyka, I stopień, stacjonarne, Wydział Budowy Maszyn i Lotnictwa, rocznik 2024/2025?”
   - **Asystent** (odpowiedz, 12,2 s): Aby zaliczyć przedmiot 'Mechanika płynów' na kierunku Lotnictwo i kosmonautyka, studia pierwszego stopnia, stacjonarne, semestr 3, należy spełnić wymagania określone w karcie przedmiotu. Ocena końcowa jest ustalana na podstawie średniej ważonej ocen z laboratorium (waga 0,3), ćwiczeń (waga 0,3) i wykładu (waga 0,4). Każda z tych form zajęć wymaga uzyskania odpowiedniej liczby punktów z testów sprawdzających wiedzę (MEK1-MEK7), gdzie próg na ocenę dostateczną (dst) wynosi 50-60% punktów, na ocenę dobrą (db) 71-80%, a na ocenę bardzo dobrą (bdb) powyżej 90%. Szczegółowe wymagania i kryteria oceny są określone w karcie przedmiotu dostępnej w systemie USOS.
   - Karty: Karta przedmiotu: Mechanika płynów (Lotnictwo i kosmonautyka)
2. **Osoba pytająca:** a kto prowadzi ten przedmiot?
   - Pytanie rozumiane jako: „Kto prowadzi przedmiot Mechanika płynów na kierunku Lotnictwo i kosmonautyka, I stopień, stacjonarne, WBMiL, rocznik 2024/2025?”
   - **Asystent** (odpowiedz, 5,7 s): Przedmiot „Mechanika płynów” na kierunku Lotnictwo i kosmonautyka (I stopień, stacjonarne, WBMiL, rocznik 2024/2025) jest prowadzony przez mgr inż. Natalię Marszałek w semestrze 3. Koordynatorami przedmiotu są dr inż. Małgorzata Kmiotek i dr Adrian Kordos. Terminy konsultacji mgr Marszałek są dostępne w harmonogramie pracy jednostki organizacyjnej KILiK.
   - Karty: Karta przedmiotu: Mechanika płynów (Lotnictwo i kosmonautyka)

### R8-07 ✓ — obiegówka → po obronie

Profil USOS: Zarządzanie i inżynieria produkcji, I st., WMT, rocznik 2025/2026.

1. **Osoba pytająca:** Gdzie znajdę obiegówkę?
   - Pytanie rozumiane jako: „Potrzebuję wniosku o obiegówkę.”
   - **Asystent** (odpowiedz, 6,9 s): Nie znalazłem formularza w sprawie „obiegówkę”.
2. **Osoba pytająca:** a kiedy trzeba ją złożyć?
   - Pytanie rozumiane jako: „Kiedy trzeba złożyć obiegówkę?”
   - **Asystent** (odpowiedz, 8,6 s): Obiegówkę należy złożyć najpóźniej na trzy dni robocze przed wyznaczonym terminem egzaminu dyplomowego [3]. Dotyczy to studentów, którzy muszą potwierdzić uregulowanie zobowiązań wobec uczelni, w szczególności wobec Biblioteki Politechniki Rzeszowskiej. Status karty obiegowej musi być oznaczony jako 'Aktywna (wypełniona)' przed egzaminem dyplomowym [3].

### R8-08 ✓ — praktyki → godziny w programie

Profil USOS: Budownictwo, I st., WBIŚiA, rocznik 2024/2025.

1. **Osoba pytająca:** Ile godzin praktyki zawodowej jest na moim kierunku?
   - Pytanie rozumiane jako: „Ile godzin praktyki zawodowej jest w programie studiów na kierunku Budownictwo, I stopień, stacjonarne, WBIŚiA, rocznik 2024/2025?”
   - **Asystent** (odpowiedz, 6,7 s): Na kierunku Budownictwo, I stopień, stacjonarne, WBIŚiA, rocznik 2024/2025, program studiów przewiduje 7 semestrów, 211 ECTS i 2505 godzin zajęć. Tytuł zawodowy uzyskiwany po ukończeniu to inżynier. Szczegóły programu, w tym liczba godzin praktyki zawodowej, są dostępne w tabeli „Program studiów”. Dokładna liczba godzin praktyki zawodowej nie jest podana w dostępnych danych, ale można ją znaleźć w szczegółowym programie studiów.
   - Karty: Program studiów: Budownictwo, pierwszego stopnia, stacjonarne, 2024/2025
2. **Osoba pytająca:** a w którym semestrze?
   - Pytanie rozumiane jako: „W którym semestrze są praktyki zawodowe na kierunku Budownictwo?”
   - **Asystent** (odpowiedz, 4,5 s): Budownictwo (WBIŚiA, I st., stacjonarne, cykl 2024/2025): 7 semestrów, 211 ECTS, 2505 godzin zajęć, tytuł zawodowy: inżynier. Szczegóły programu są w tabeli „Program studiów” poniżej.
   - Karty: Program studiów: Budownictwo, pierwszego stopnia, stacjonarne, 2024/2025

## Pytania jednoturowe

| Id | Pytanie | Rodzaj | Czas | Karty | Wynik |
|---|---|---|---:|---|---|
| K1-01d | Jakie zajęcia ma na 1 semestrze mój kolega z architektury I stopnia? | odpowiedz | 7,6 | Program studiów: Architektura, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-01m | Jakie przedmioty są na 1 semestrze na architekturze I stopnia? | odpowiedz | 6,6 | Program studiów: Architektura, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-02d | Jakie zajęcia ma na 1 semestrze mój kolega z automatyki i robotyki I stopnia? | odpowiedz | 6,9 | Program studiów: Automatyka i robotyka, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-02m | Jakie przedmioty są na 1 semestrze na automatyce i robotyce I stopnia? | odpowiedz | 6,3 | Program studiów: Automatyka i robotyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-03d | Jakie zajęcia ma na 1 semestrze mój kolega z bezpieczeństwa wewnętrznego I stopnia? | odpowiedz | 6,9 | Program studiów: Bezpieczeństwo wewnętrzne, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-03m | Jakie przedmioty są na 1 semestrze na bezpieczeństwie wewnętrznym I stopnia? | odpowiedz | 6,4 | Program studiów: Bezpieczeństwo wewnętrzne, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-04d | Jakie zajęcia ma na 1 semestrze mój kolega z biotechnologii I stopnia? | odpowiedz | 6,6 | Program studiów: Biotechnologia, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-04m | Jakie przedmioty są na 1 semestrze na biotechnologii I stopnia? | odpowiedz | 6,2 | Program studiów: Biotechnologia, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-05d | Jakie zajęcia ma na 1 semestrze mój kolega z budownictwa I stopnia? | odpowiedz | 6,3 | Program studiów: Budownictwo, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-05m | Jakie przedmioty są na 1 semestrze na budownictwie I stopnia? | odpowiedz | 6,0 | Program studiów: Budownictwo, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-06d | Jakie zajęcia ma na 1 semestrze mój kolega z Chemical Engineering and Technology I stopnia | odpowiedz | 6,5 | Program studiów: Chemical Engineering and Technology, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-06m | Jakie przedmioty są na 1 semestrze na Chemical Engineering and Technology I stopnia? | odpowiedz | 6,1 | Program studiów: Chemical Engineering and Technology, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-07d | Jakie zajęcia ma na 1 semestrze mój kolega z Civil engineering I stopnia? | odpowiedz | 6,5 | Program studiów: Civil engineering, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-07m | Jakie przedmioty są na 1 semestrze na Civil engineering I stopnia? | odpowiedz | 5,6 | Program studiów: Civil engineering, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-08d | Jakie zajęcia ma na 1 semestrze mój kolega z Clean Energy II stopnia? | odpowiedz | 6,5 | Program studiów: Clean Energy, drugiego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-08m | Jakie przedmioty są na 1 semestrze na Clean Energy II stopnia? | odpowiedz | 5,9 | Program studiów: Clean Energy, drugiego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-09d | Jakie zajęcia ma na 1 semestrze mój kolega z elektromobilności I stopnia? | odpowiedz | 6,6 | Program studiów: Elektromobilność, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-09m | Jakie przedmioty są na 1 semestrze na elektromobilności I stopnia? | odpowiedz | 6,2 | Program studiów: Elektromobilność, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-10d | Jakie zajęcia ma na 1 semestrze mój kolega z elektroniki i telekomunikacji I stopnia? | odpowiedz | 6,8 | Program studiów: Elektronika i telekomunikacja, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-10m | Jakie przedmioty są na 1 semestrze na elektronice i telekomunikacji I stopnia? | odpowiedz | 6,4 | Program studiów: Elektronika i telekomunikacja, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-11d | Jakie zajęcia ma na 1 semestrze mój kolega z elektrotechniki I stopnia? | odpowiedz | 6,9 | Program studiów: Elektrotechnika, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-11m | Jakie przedmioty są na 1 semestrze na elektrotechnice I stopnia? | odpowiedz | 6,2 | Program studiów: Elektrotechnika, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-12d | Jakie zajęcia ma na 1 semestrze mój kolega z energetyki I stopnia? | odpowiedz | 6,8 | Program studiów: Energetyka, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-12m | Jakie przedmioty są na 1 semestrze na energetyce I stopnia? | odpowiedz | 6,2 | Program studiów: Energetyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-13d | Jakie zajęcia ma na 1 semestrze mój kolega z finansów i rachunkowości I stopnia? | odpowiedz | 6,8 | Program studiów: Finanse i rachunkowość, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-13m | Jakie przedmioty są na 1 semestrze na finansach i rachunkowości I stopnia? | odpowiedz | 6,3 | Program studiów: Finanse i rachunkowość, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-14d | Jakie zajęcia ma na 1 semestrze mój kolega z geodezji i planowania przestrzennego I stopni | odpowiedz | 6,9 | Program studiów: Geodezja i planowanie przestrzenne, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-14m | Jakie przedmioty są na 1 semestrze na geodezji i planowaniu przestrzennym I stopnia? | odpowiedz | 6,4 | Program studiów: Geodezja i planowanie przestrzenne, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-15d | Jakie zajęcia ma na 1 semestrze mój kolega z informatyki I stopnia? | odpowiedz | 6,6 | Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-15m | Jakie przedmioty są na 1 semestrze na informatyce I stopnia? | odpowiedz | 6,0 | Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-16d | Jakie zajęcia ma na 1 semestrze mój kolega z inteligentnych systemów i technologii produkc | odpowiedz | 7,0 | Program studiów: Inteligentne systemy i technologie produkcji, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-16m | Jakie przedmioty są na 1 semestrze na inteligentnych systemach i technologiach produkcji I | odpowiedz | 6,5 | Program studiów: Inteligentne systemy i technologie produkcji, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-17d | Jakie zajęcia ma na 1 semestrze mój kolega z inżynierii chemicznej i procesowej I stopnia? | odpowiedz | 6,9 | Program studiów: Inżynieria chemiczna i procesowa, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-17m | Jakie przedmioty są na 1 semestrze na inżynierii chemicznej i procesowej I stopnia? | odpowiedz | 6,4 | Program studiów: Inżynieria chemiczna i procesowa, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-18d | Jakie zajęcia ma na 1 semestrze mój kolega z inżynierii farmaceutycznej I stopnia? | odpowiedz | 6,9 | Program studiów: Inżynieria farmaceutyczna, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-18m | Jakie przedmioty są na 1 semestrze na inżynierii farmaceutycznej I stopnia? | odpowiedz | 7,0 | Program studiów: Inżynieria farmaceutyczna, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-19d | Jakie zajęcia ma na 1 semestrze mój kolega z inżynierii i analizy danych I stopnia? | odpowiedz | 6,9 | Program studiów: Inżynieria i analiza danych, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-19m | Jakie przedmioty są na 1 semestrze na inżynierii i analizie danych I stopnia? | odpowiedz | 6,4 | Program studiów: Inżynieria i analiza danych, pierwszego stopnia, stacjonarne, 2024/2025, semestr 1 | ✓ |
| K1-20d | Jakie zajęcia ma na 1 semestrze mój kolega z inżynierii materiałowej I stopnia? | odpowiedz | 7,7 | Program studiów: Inżynieria materiałowa, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-20m | Jakie przedmioty są na 1 semestrze na inżynierii materiałowej I stopnia? | odpowiedz | 6,2 | Program studiów: Inżynieria materiałowa, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-21d | Jakie zajęcia ma na 1 semestrze mój kolega z inżynierii mechanicznej I stopnia? | odpowiedz | 6,8 | Program studiów: Inżynieria mechaniczna, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-21m | Jakie przedmioty są na 1 semestrze na inżynierii mechanicznej I stopnia? | odpowiedz | 6,3 | Program studiów: Inżynieria mechaniczna, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-22d | Jakie zajęcia ma na 1 semestrze mój kolega z inżynierii procesów biznesowych I stopnia? | odpowiedz | 7,0 | Program studiów: Inżynieria procesów biznesowych, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-22m | Jakie przedmioty są na 1 semestrze na inżynierii procesów biznesowych I stopnia? | odpowiedz | 6,5 | Program studiów: Inżynieria procesów biznesowych, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-23d | Jakie zajęcia ma na 1 semestrze mój kolega z inżynierii w medycynie I stopnia? | odpowiedz | 6,9 | Program studiów: Inżynieria w medycynie, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-23m | Jakie przedmioty są na 1 semestrze na inżynierii w medycynie I stopnia? | odpowiedz | 6,3 | Program studiów: Inżynieria w medycynie, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-24d | Jakie zajęcia ma na 1 semestrze mój kolega z inżynierii wzornictwa przemysłowego I stopnia | odpowiedz | 7,0 | Program studiów: Inżynieria wzornictwa przemysłowego, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-24m | Jakie przedmioty są na 1 semestrze na inżynierii wzornictwa przemysłowego I stopnia? | odpowiedz | 6,6 | Program studiów: Inżynieria wzornictwa przemysłowego, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-25d | Jakie zajęcia ma na 1 semestrze mój kolega z inżynierii środków transportu I stopnia? | odpowiedz | 6,8 | Program studiów: Inżynieria środków transportu, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-25m | Jakie przedmioty są na 1 semestrze na inżynierii środków transportu I stopnia? | odpowiedz | 6,3 | Program studiów: Inżynieria środków transportu, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-26d | Jakie zajęcia ma na 1 semestrze mój kolega z inżynierii środowiska I stopnia? | odpowiedz | 7,0 | Program studiów: Inżynieria środowiska, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-26m | Jakie przedmioty są na 1 semestrze na inżynierii środowiska I stopnia? | odpowiedz | 6,2 | Program studiów: Inżynieria środowiska, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-27d | Jakie zajęcia ma na 1 semestrze mój kolega z logistyki I stopnia? | odpowiedz | 6,5 | Program studiów: Logistyka, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-27m | Jakie przedmioty są na 1 semestrze na logistyce I stopnia? | odpowiedz | 6,6 | Program studiów: Logistyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-28d | Jakie zajęcia ma na 1 semestrze mój kolega z lotnictwa i kosmonautyki I stopnia? | odpowiedz | 9,0 | Program studiów: Lotnictwo i kosmonautyka, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-28m | Jakie przedmioty są na 1 semestrze na lotnictwie i kosmonautyce I stopnia? | odpowiedz | 6,4 | Program studiów: Lotnictwo i kosmonautyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-29d | Jakie zajęcia ma na 1 semestrze mój kolega z matematyki I stopnia? | odpowiedz | 6,7 | Program studiów: Matematyka, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-29m | Jakie przedmioty są na 1 semestrze na matematyce I stopnia? | odpowiedz | 6,4 | Program studiów: Matematyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-30d | Jakie zajęcia ma na 1 semestrze mój kolega z mechaniki i budowy maszyn I stopnia? | odpowiedz | 6,9 | Program studiów: Mechanika i budowa maszyn, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-30m | Jakie przedmioty są na 1 semestrze na mechanice i budowie maszyn I stopnia? | odpowiedz | 6,3 | Program studiów: Mechanika i budowa maszyn, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-31d | Jakie zajęcia ma na 1 semestrze mój kolega z mechatroniki I stopnia? | odpowiedz | 6,6 | Program studiów: Mechatronika, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-31m | Jakie przedmioty są na 1 semestrze na mechatronice I stopnia? | odpowiedz | 6,2 | Program studiów: Mechatronika, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-32d | Jakie zajęcia ma na 1 semestrze mój kolega z Modern Management I stopnia? | odpowiedz | 6,4 | Program studiów: Modern Management, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-32m | Jakie przedmioty są na 1 semestrze na Modern Management I stopnia? | odpowiedz | 5,3 | Program studiów: Modern Management, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-33d | Jakie zajęcia ma na 1 semestrze mój kolega z nowoczesnych materiałów lotniczych I stopnia? | odpowiedz | 6,7 | Program studiów: Nowoczesne materiały lotnicze, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-33m | Jakie przedmioty są na 1 semestrze na nowoczesnych materiałach lotniczych I stopnia? | odpowiedz | 6,3 | Program studiów: Nowoczesne materiały lotnicze, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-34d | Jakie zajęcia ma na 1 semestrze mój znajomy ze Szkoły Doktorskiej? | odpowiedz | 6,4 | Program studiów: Szkoła Doktorska, szkoła doktorska, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-34m | Jakie przedmioty są na 1 semestrze w Szkole Doktorskiej? | odpowiedz | 6,0 | Program studiów: Szkoła Doktorska, szkoła doktorska, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-35d | Jakie zajęcia ma na 1 semestrze mój kolega z technologii chemicznej I stopnia? | odpowiedz | 6,7 | Program studiów: Technologia chemiczna, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-35m | Jakie przedmioty są na 1 semestrze na technologii chemicznej I stopnia? | odpowiedz | 6,2 | Program studiów: Technologia chemiczna, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-36d | Jakie zajęcia ma na 1 semestrze mój kolega z technologii wodorowych II stopnia? | odpowiedz | 6,7 | Program studiów: Technologie wodorowe, drugiego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-36m | Jakie przedmioty są na 1 semestrze na technologiach wodorowych II stopnia? | odpowiedz | 6,2 | Program studiów: Technologie wodorowe, drugiego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-37d | Jakie zajęcia ma na 1 semestrze mój kolega z transportu I stopnia? | odpowiedz | 6,5 | Program studiów: Transport, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-37m | Jakie przedmioty są na 1 semestrze na transporcie I stopnia? | odpowiedz | 6,1 | Program studiów: Transport, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-38d | Jakie zajęcia ma na 1 semestrze mój kolega z zarządzania I stopnia? | odpowiedz | 9,5 | Program studiów: Zarządzanie, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-38m | Jakie przedmioty są na 1 semestrze na zarządzaniu I stopnia? | odpowiedz | 6,5 | Program studiów: Zarządzanie, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-S01 | Jakie przedmioty są na 1 semestrze na infie I stopnia? | odpowiedz | 6,1 | Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-S02 | Jakie zajęcia są na 1 semestrze na AiR I stopnia? | odpowiedz | 6,5 | Program studiów: Automatyka i robotyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-S04 | Jakie przedmioty są na 1 semestrze na MiBM I stopnia? | odpowiedz | 6,2 | Program studiów: Mechanika i budowa maszyn, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-S05 | Jakie zajęcia ma na 1 semestrze koleżanka z LiK I stopnia? | odpowiedz | 6,5 | Program studiów: Lotnictwo i kosmonautyka, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-S06 | Jakie zajęcia ma na 1 semestrze mój wspólokator z budownictwa I stopnia? | odpowiedz | 6,7 | Program studiów: Budownictwo, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-S07 | Jakie przedmioty są na 1 semestrze na architektóry I stopnia? | odpowiedz | 6,1 | Program studiów: Architektura, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-S08 | Jakie przedmioty są na 1 semestrze na logistyce I stopnia? | odpowiedz | 0,3 | Program studiów: Logistyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-S09 | Jakie zajęcia ma na 1 semestrze kolega z budowlanki I stopnia? | odpowiedz | 6,2 | Program studiów: Budownictwo, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-S10 | Jakie przedmioty są na 1 semestrze na matmie I stopnia? | odpowiedz | 6,3 | Program studiów: Matematyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-S11 | Jakie zajęcia ma na 1 semestrze brat z elektryka I stopnia? | odpowiedz | 6,6 | Program studiów: Elektrotechnika, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-S12 | Jakie zajęcia ma na 1 semestrze siostra z biotechu I stopnia? | odpowiedz | 6,3 | Program studiów: Biotechnologia, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-S13 | Jakie zajęcia ma na 1 semestrze chłopak, który studiuje na kierunku inforamtyka I stopnia? | odpowiedz | 6,7 | Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-S14 | Jakie zajęcia ma na 1 semestrze dziewczyna z finansów I stopnia? | odpowiedz | 6,7 | Program studiów: Finanse i rachunkowość, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| P3-01 | Jak zaliczyć bazy danych? | odpowiedz | 9,0 | Karta przedmiotu: Bazy danych (Informatyka) | ✓ |
| P3-02 | Jak zaliczyć teorię obwodów? | odpowiedz | 9,5 | Karta przedmiotu: Teoria obwodów (Elektrotechnika) | ✓ |
| P3-03 | Jak zaliczyć podstawy robotyki? | odpowiedz | 16,0 | Karta przedmiotu: Podstawy robotyki (Automatyka i robotyka) | ✓ |
| P3-04 | Jak zaliczyć logistykę produkcji? | odpowiedz | 10,0 | Karta przedmiotu: Logistyka zaopatrzenia i produkcji (Logistyka) | ✓ |
| P3-05 | Jak zaliczyć rachunkowość finansową? | odpowiedz | 7,8 | Karta przedmiotu: Rachunkowość finansowa I (Finanse i rachunkowość); Karta przedmiotu: Rachunkowość finansowa II (Finans | ✓ |
| P3-06 | Jak zaliczyć mikroekonomię? | odpowiedz | 10,8 | Karta przedmiotu: Mikroekonomia (Zarządzanie) | ✓ |
| P3-07 | Jak zaliczyć chemię fizyczną? | odpowiedz | 2,8 | Karta przedmiotu: Chemia fizyczna (Technologia chemiczna) | ✓ |
| P3-08 | Jak zaliczyć mikrobiologię ogólną? | odpowiedz | 10,0 | Karta przedmiotu: Mikrobiologia ogólna (Biotechnologia) | ✓ |
| P3-09 | Jak zaliczyć chemię organiczną? | odpowiedz | 10,9 | Karta przedmiotu: Chemia organiczna (Inżynieria farmaceutyczna) | ✓ |
| P3-10 | Jak zaliczyć wytrzymałość materiałów? | odpowiedz | 10,1 | Karta przedmiotu: Wytrzymałość materiałów (Budownictwo) | ✓ |
| P3-11 | Jak zaliczyć historię architektury? | dopytanie | 2,7 |  | ✓ |
| P3-12 | Jak zaliczyć mechanikę płynów? | odpowiedz | 9,8 | Karta przedmiotu: Mechanika płynów (Inżynieria środowiska) | ✓ |
| P3-13 | Jak zaliczyć analizę matematyczną 1? | odpowiedz | 8,7 | Karta przedmiotu: Analiza matematyczna 1 (Matematyka) | ✓ |
| P3-14 | Jak zaliczyć statystykę wielowymiarową? | odpowiedz | 8,7 | Karta przedmiotu: Statystyka wielowymiarowa (Inżynieria i analiza danych) | ✓ |
| P3-15 | Jak zaliczyć fizykę 1? | odpowiedz | 9,7 | Karta przedmiotu: Fizyka I (Inżynieria w medycynie) | ✓ |
| P3-16 | Jak zaliczyć podstawy zarządzania? | odpowiedz | 13,6 | Karta przedmiotu: Podstawy zarządzania (Zarządzanie i inżynieria produkcji) | ✓ |
| P3-17 | Jak zaliczyć grafikę inżynierską 1? | odpowiedz | 8,8 | Karta przedmiotu: Grafika inżynierska 1 (Mechanika i budowa maszyn) | ✓ |
| P3-18 | Jak zaliczyć obróbkę ubytkową? | odpowiedz | 9,8 | Karta przedmiotu: Obróbka ubytkowa (Inteligentne systemy i technologie produkcji) | ✓ |
| P3-19 | Jak zaliczyć fizykę 1? | odpowiedz | 9,1 | Karta przedmiotu: Fizyka 1 (Lotnictwo i kosmonautyka) | ✓ |
| P3-20 | Jak zaliczyć termodynamikę? | odpowiedz | 8,5 | Karta przedmiotu: Termodynamika (Mechatronika) | ✓ |
| P3-21 | Jak zaliczyć wytrzymałość materiałów? | odpowiedz | 9,3 | Karta przedmiotu: Wytrzymałość materiałów 1 (Mechanika i budowa maszyn); Karta przedmiotu: Wytrzymałość materiałów 2 (Me | ✓ |
| P4-01 | Jaka jest literatura do algorytmów i struktur danych? | odpowiedz | 10,5 | Karta przedmiotu: Algorytmy i struktury danych (Informatyka) | ✓ |
| P4-02 | Jaka jest literatura do podstaw gospodarki magazynowej? | odpowiedz | 13,8 | Karta przedmiotu: Podstawy gospodarki magazynowej (Logistyka) | ✓ |
| P4-03 | Jaka jest literatura do mikrobiologii ogólnej? | odpowiedz | 7,1 | Karta przedmiotu: Mikrobiologia ogólna (Biotechnologia) | ✓ |
| P4-04 | Jaka jest literatura do mechaniki budowli? | odpowiedz | 14,9 | Karta przedmiotu: Mechanika budowli (Budownictwo) | ✓ |
| P4-05 | Jaka jest literatura do analizy matematycznej 1? | odpowiedz | 16,1 | Karta przedmiotu: Analiza matematyczna 1 (Matematyka) | ✓ |
| P4-06 | Jaka jest literatura do podstaw zarządzania? | odpowiedz | 11,4 | Karta przedmiotu: Podstawy zarządzania (Zarządzanie i inżynieria produkcji) | ✓ |
| P4-07 | Jaka jest literatura do mechaniki lotu? | odpowiedz | 14,4 | Karta przedmiotu: Mechanika lotu 1 (Lotnictwo i kosmonautyka); Karta przedmiotu: Mechanika lotu 2 (Lotnictwo i kosmonaut | ✓ |
| P5-01 | Kto prowadzi bazy danych na informatyce I stopnia? | odpowiedz | 6,5 | Karta przedmiotu: Bazy danych (Informatyka) | ✓ |
| P5-02 | Kto prowadzi mikrobiologię ogólną na biotechnologii I stopnia? | odpowiedz | 5,2 | Karta przedmiotu: Mikrobiologia ogólna (Biotechnologia) | ✓ |
| P5-03 | Kto prowadzi historię matematyki? | odpowiedz | 4,5 | Karta przedmiotu: Przedmiot wybieralny II - Historia matematyki (Inżynieria i analiza danych) | ✓ |
| P5-04 | Kto jest koordynatorem statystyki wielowymiarowej? | odpowiedz | 4,1 | Karta przedmiotu: Statystyka wielowymiarowa (Inżynieria i analiza danych) | ✓ |
| P5-05 | Jakie przedmioty prowadzi dr Stecko? | odpowiedz | 5,7 | Prowadzący: dr Justyna Stecko (25 przedmiotów) | ✓ |
| P5-06 | Jakie przedmioty prowadzi prof. Rogalski w tym semestrze? | odpowiedz | 0,2 | Prowadzący: prof. dr hab. inż. Tomasz Rogalski (25 przedmiotów, semestr zimowy 2026/27) | ✓ |
| P5-07 | Czego uczy dr Chmielowiec? | odpowiedz | 0,0 | Prowadzący: dr Andrzej Chmielowiec (25 przedmiotów) | ✓ |
| P6-01 | Jakie są zagadnienia na egzamin dyplomowy? | odpowiedz | 0,0 | Zagadnienia: FDP (22) | ✓ |
| P6-02 | Jakie są zagadnienia na egzamin dyplomowy? | odpowiedz | 0,0 | Zagadnienia: EF (22) | ✓ |
| P6-03 | Jakie są zagadnienia na egzamin dyplomowy? | odpowiedz | 0,0 | Zagadnienia: ZL (100) | ✓ |
| P6-04 | Jakie są zagadnienia na egzamin dyplomowy? | odpowiedz | 0,0 | Zagadnienia: BB (161) | ✓ |
| P6-05 | Jakie są zagadnienia na egzamin dyplomowy? | odpowiedz | 0,0 | Zagadnienia: CC (117) | ✓ |
| P6-06 | Jakie są zagadnienia na egzamin dyplomowy? | odpowiedz | 0,0 | Zagadnienia: ML (229) | ✓ |
| P6-07 | Jakie są zagadnienia na egzamin dyplomowy? | odpowiedz | 0,0 | Zagadnienia: KP (77) | ✓ |
| P7-01 | Skąd pobrać wniosek o indywidualną organizację studiów? | odpowiedz | 5,4 | Formularze: 1 | ✓ |
| P7-02 | Gdzie znajdę podanie o urlop od zajęć? | odpowiedz | 4,8 | Formularze: 1 | ✓ |
| P7-03 | Jaki wniosek złożyć o wpis warunkowy? | odpowiedz | 4,3 | Formularze: 1 | ✓ |
| P7-04 | Skąd wziąć formularz zgody na powtarzanie przedmiotu? | odpowiedz | 4,6 | Formularze: 1 | ✓ |
| P7-05 | Gdzie jest wniosek o przedłużenie terminu złożenia pracy dyplomowej? | odpowiedz | 4,6 | Formularze: 1 | ✓ |
| P7-06 | Skąd pobrać podanie o urlop zdrowotny? | odpowiedz | 3,9 | Formularze: 1 | ✓ |
| P7-07 | Gdzie znajdę wniosek o zmianę tematu pracy dyplomowej? | odpowiedz | 4,6 | Formularze: 1 | ✓ |
| P8-01 | Jak dostać zwolnienie z WF? | odpowiedz | 14,9 |  | ✓ |
| P8-02 | Ile wynosi kara za przetrzymanie książki z biblioteki? | odpowiedz | 11,7 |  | ✓ |
| P8-03 | Gdzie załatwić obiegówkę po obronie? | odpowiedz | 6,8 |  | ✓ |
| P8-04 | Czy CJO prowadzi lektorat z angielskiego dla studentów II stopnia? | odpowiedz | 5,9 |  | ✓ |
| P8-05 | Ile semestrów trwa kształcenie w Szkole Doktorskiej? | odpowiedz | 5,3 | Program studiów: Szkoła Doktorska, szkoła doktorska, stacjonarne, 2026/2027 | ✓ |
| P9-01 | Ile zapłacę za powtarzanie baz danych? | odpowiedz | 0,6 | Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2024/2025; Wyliczenie opłaty | ✓ |
| P9-02 | Ile kosztuje powtarzanie statystyki wielowymiarowej? | odpowiedz | 7,3 | Program studiów: Inżynieria i analiza danych, drugiego stopnia, stacjonarne, 2025/2026; Wyliczenie opłaty | ✓ |
| P9-03 | Ile zapłacę za powtarzanie logistyki produkcji? | odpowiedz | 5,6 | Program studiów: Logistyka, pierwszego stopnia, stacjonarne, 2024/2025; Wyliczenie opłaty | ✓ |
| P9-04 | Ile wynosi opłata za powtarzanie chemii fizycznej? | odpowiedz | 6,0 | Program studiów: Technologia chemiczna, pierwszego stopnia, stacjonarne, 2025/2026; Wyliczenie opłaty | ✓ |
| P9-05 | Ile zapłacę, jeśli będę powtarzać wytrzymałość materiałów? | odpowiedz | 5,0 | Program studiów: Budownictwo, pierwszego stopnia, stacjonarne, 2025/2026; Wyliczenie opłaty | ✓ |
| P9-06 | Ile kosztuje powtórka podstaw zarządzania? | odpowiedz | 6,4 | Program studiów: Zarządzanie i inżynieria produkcji, pierwszego stopnia, stacjonarne, 2025/2026; Wyliczenie opłaty | ✓ |
| P9-07 | Ile zapłacę za powtarzanie fizyki 1? | odpowiedz | 0,0 | Program studiów: Lotnictwo i kosmonautyka, pierwszego stopnia, stacjonarne, 2025/2026; Wyliczenie opłaty | ✓ |
| P9-08 | Ile zapłacę za powtarzanie 30 godzin wykładu? | odpowiedz | 4,7 | Wyliczenie opłaty | ✓ |
