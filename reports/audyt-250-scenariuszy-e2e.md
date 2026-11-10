# Audyt 250+ scenariuszy End-to-End z Bielikiem (magazyn studiów, rozmowy, dopytanie)

Data przebiegu: 2026-11-10 (dzień w scenariuszach: 2026-11-09, semestr zimowy 2026/27). Model: Bielik przez API, prawdziwe wyszukiwanie przepisów, magazyn `data/studia.sqlite`.

Każda tura przechodzi przez cały potok asystenta (`Assistant.ask`) z historią rozmowy jak w aplikacji; kliknięcie przycisku wysyła pełne pytanie z wyborem (pole `wybor`). Kontrole: oczekiwane karty i dane, przyciski, brak profilu przy pytaniu o inną osobę, brak odmowy przy kartach danych (fałszywa stopka „Asystent zna regulaminy…”), brak sprzeczności nazwy kierunku między tekstem a kartą, czas odpowiedzi do 25 s. Ten sam zestaw bez modelu (atrapy): `pytest tests/test_audyt_250.py`.

## Wynik

- Scenariusze: **246/252** bez problemów (rozmowy wieloturowe: 101, tur: 444).
- Odpowiedzi modelu: 386; czas mediana 0,3 s, maksimum 19,3 s, powyżej 25 s: 0.
- Odpowiedzi z danych karty po przekroczeniu czasu przez model: 0.
- Dopytania: 52; odmowy: 0; błędy: 6.
- Fałszywa stopka przy kartach danych: 0; sprzeczność nazwy kierunku: 0.

## Kategorie

| Kategoria | Scenariusze | Bez problemów | Tury |
|---|---:|---:|---:|
| 1. Rozpoznawanie kierunków (odmiana, skróty, literówki) przy profilu innego kierunku | 92 | 92 | 95 |
| 2. Rozmowy wieloturowe (kontekst, zmiana tematu, dopytanie z przyciskami) | 98 | 97 | 287 |
| 3. Przedmioty, karty KRK, zagadnienia, formularze i opłaty (7 wydziałów) | 62 | 57 | 62 |

## Wydziały

| Wydział | Scenariusze | Bez problemów |
|---|---:|---:|
| PRz | 7 | 2 |
| WBIŚiA | 36 | 36 |
| WBMiL | 49 | 48 |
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
- Audyt, atrapy: „Co ma na 4 semestrze mój brat…” nie było pytaniem o zajęcia semestru; po wyborze osoby ginęło imię w kontynuacji; dopytanie o przedmiot przy ogólnym słowie („rysunek techniczny” → „Czynnik ludzki w technice”); „powtórka” nie była pytaniem o opłatę; „u mnie na kierunku” obejmowało oba stopnie kierunku.
- Przebieg 1 (przed poprawkami z tego przebiegu): 229/252 scenariuszy bez problemów (`data/eval_runs/audyt-2026-11-09-przebieg1.jsonl`).
- Przebieg 2 (przed poprawkami z tego przebiegu): 241/252 scenariuszy bez problemów (`data/eval_runs/audyt-2026-11-09-przebieg2.jsonl`).
- Przebieg 3 (przed poprawkami z tego przebiegu): 251/252 scenariuszy bez problemów (`data/eval_runs/audyt-2026-11-09-przebieg3.jsonl`).

## Problemy w przebiegu końcowym

- R5-19 tura 1 („Jakie zajęcia ma w tym semestrze współlokator z inżynierii materiałowej?”): brak przycisku „I stopień” (są: ['1. semestr', '2. semestr', '3. semestr', '4. semestr', '5. semestr', '6. semestr', '7. semestr'])
- R5-19 tura 2 („[przycisk „I stopień”]”): brak przycisku „I stopień” (są: ['1. semestr', '2. semestr', '3. semestr', '4. semestr', '5. semestr', '6. semestr', '7. semestr'])
- P8-01 tura 1 („Jak dostać zwolnienie z WF?”): wyjątek: Error code: 402 - Insufficient wallet balance. Please add credits to your account.
- P8-02 tura 1 („Ile wynosi kara za przetrzymanie książki z biblioteki?”): wyjątek: Error code: 402 - Insufficient wallet balance. Please add credits to your account.
- P8-03 tura 1 („Gdzie załatwić obiegówkę po obronie?”): wyjątek: Error code: 402 - Insufficient wallet balance. Please add credits to your account.
- P8-04 tura 1 („Czy CJO prowadzi lektorat z angielskiego dla studentów II stopnia?”): wyjątek: Error code: 402 - Insufficient wallet balance. Please add credits to your account.
- P8-05 tura 1 („Ile semestrów trwa kształcenie w Szkole Doktorskiej?”): wyjątek: Error code: 402 - Insufficient wallet balance. Please add credits to your account.

## Rozmowy wieloturowe (prawdziwe odpowiedzi modelu)

### K1-39d ✓ — dopełniacz: „zarządzania i inżynierii produkcji” (inna osoba)

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 1 semestrze mój kolega z zarządzania i inżynierii produkcji I stopnia?
   - **Asystent** (dopytanie, 1,4 s): Kierunek „Zarządzanie i inżynieria produkcji” jest prowadzony na dwóch wydziałach: WBMiL (Rzeszów) i WMT (Stalowa Wola), a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „WBMiL (Rzeszów), I stopień, stacjonarne”; „WBMiL (Rzeszów), I stopień, niestacjonarne”; „WMT (Stalowa Wola), I stopień, stacjonarne”; „WMT (Stalowa Wola), I stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: WBMiL (Rzeszów), I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): 1. semestr: 11 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 3. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (3): - Matematyka 1 - Mikroekonomia - Podstawy zarządzania Pytanie nie podaje rocznika — to plan cyklu 2026/2027; dla innego rocznika może się różnić.
   - Przyciski: „Informatyka w zarządzaniu przedsiębiorstwem”; „Systemy zapewnienia jakości produkcji”; „Zarządzanie systemami produkcyjnymi”
   - Karty: Program studiów: Zarządzanie i inżynieria produkcji, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1

### K1-39m ✓ — miejscownik: „zarządzaniu i inżynierii produkcji” (profil innego kierunku)

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie przedmioty są na 1 semestrze na zarządzaniu i inżynierii produkcji I stopnia?
   - Pytanie rozumiane jako: „Jakie zajęcia są na 1 semestrze na zarządzaniu i inżynierii produkcji I stopnia?”
   - **Asystent** (dopytanie, 1,4 s): Kierunek „Zarządzanie i inżynieria produkcji” jest prowadzony na dwóch wydziałach: WBMiL (Rzeszów) i WMT (Stalowa Wola), a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „WBMiL (Rzeszów), I stopień, stacjonarne”; „WBMiL (Rzeszów), I stopień, niestacjonarne”; „WMT (Stalowa Wola), I stopień, stacjonarne”; „WMT (Stalowa Wola), I stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: WBMiL (Rzeszów), I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): 1. semestr: 11 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 3. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (3): - Matematyka 1 - Mikroekonomia - Podstawy zarządzania
   - Przyciski: „Informatyka w zarządzaniu przedsiębiorstwem”; „Systemy zapewnienia jakości produkcji”; „Zarządzanie systemami produkcyjnymi”
   - Karty: Program studiów: Zarządzanie i inżynieria produkcji, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1

### K1-S03 ✓ — skrót „ZIP” (dwa wydziały)

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 1 semestrze kolega z ZIP I stopnia?
   - **Asystent** (dopytanie, 1,2 s): Kierunek „Zarządzanie i inżynieria produkcji” jest prowadzony na dwóch wydziałach: WBMiL (Rzeszów) i WMT (Stalowa Wola), a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „WBMiL (Rzeszów), I stopień, stacjonarne”; „WBMiL (Rzeszów), I stopień, niestacjonarne”; „WMT (Stalowa Wola), I stopień, stacjonarne”; „WMT (Stalowa Wola), I stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: WBMiL (Rzeszów), I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): 1. semestr: 11 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 3. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (3): - Matematyka 1 - Mikroekonomia - Podstawy zarządzania Pytanie nie podaje rocznika — to plan cyklu 2026/2027; dla innego rocznika może się różnić.
   - Przyciski: „Informatyka w zarządzaniu przedsiębiorstwem”; „Systemy zapewnienia jakości produkcji”; „Zarządzanie systemami produkcyjnymi”
   - Karty: Program studiów: Zarządzanie i inżynieria produkcji, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1

### R2-01 ✓ — Paszkiewicz: wszystkie → w tym semestrze → u mnie na kierunku

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie przedmioty prowadzi dr Paszkiewicz?
   - **Asystent** (odpowiedz, 1,5 s): dr inż. Andrzej Paszkiewicz prowadzi 16 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Informatyka (11), Inżynieria i analiza danych (5), Elektronika i telekomunikacja (2), Elektrotechnika (1). Na przykład: - Administracja systemów rozproszonych - Pracownia problemowa 2 - Projektowanie systemów i sieci komputerowych - Sieci komputerowe - Zarządzanie projektami i ryzykiem Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 16; semestr zimowy 2026/27: 11; semestr letni 2026/27: 11. Konsultacje (z kart przedmiotów): - https://paszkiewicz.v.prz.edu.pl/pl/konsultacje Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr inż. Andrzej Paszkiewicz (16 przedmiotów)
2. **Osoba pytająca:** a w tym semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr Paszkiewicz w tym semestrze?”
   - **Asystent** (odpowiedz, 0,0 s): dr inż. Andrzej Paszkiewicz prowadzi w semestrze zimowym 2026/27 11 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Informatyka (7), Inżynieria i analiza danych (3), Elektrotechnika (1). Na przykład: - Pracownia problemowa 2 - Projektowanie systemów i sieci komputerowych - Zarządzanie projektami i ryzykiem - Bezpieczeństwo systemów IoT - Projektowanie i eksploatacja sieci komputerowych 2 Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 16; semestr zimowy 2026/27: 11; semestr letni 2026/27: 11. Konsultacje (z kart przedmiotów): - https://paszkiewicz.v.prz.edu.pl/pl/konsultacje Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr inż. Andrzej Paszkiewicz (11 przedmiotów, semestr zimowy 2026/27)
3. **Osoba pytająca:** a które z nich są u mnie na kierunku?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr Paszkiewicz w tym semestrze na moim kierunku?”
   - **Asystent** (odpowiedz, 0,0 s): dr inż. Andrzej Paszkiewicz prowadzi w semestrze zimowym 2026/27 na kierunku Inżynieria i analiza danych (II st.) 2 przedmioty według kart przedmiotów KRK: - Pracownia problemowa 2 — Inżynieria i analiza danych (II st., stacjonarne) - Zarządzanie projektami i ryzykiem — Inżynieria i analiza danych (II st., stacjonarne) Łącznie w kartach: 16; semestr zimowy 2026/27: 2; semestr letni 2026/27: 0. Konsultacje (z kart przedmiotów): - https://paszkiewicz.v.prz.edu.pl/pl/konsultacje Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr inż. Andrzej Paszkiewicz (2 przedmiotów, semestr zimowy 2026/27, na kierunku Inżynieria i analiza danych (II st.))

### R2-02 ✓ — Kowalik: w tym semestrze → nic więcej? → letni → współlokator z MiBM (zmiana tematu)

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie przedmioty prowadzi dr Kowalik w tym semestrze?
   - **Asystent** (odpowiedz, 1,8 s): dr inż. Marcin Kowalik prowadzi w semestrze zimowym 2026/27 3 przedmioty według kart przedmiotów KRK: - Wprowadzenie do sztucznej inteligencji — Inżynieria i analiza danych (I st., stacjonarne) - Sztuczna inteligencja i sieci neuronowe — Inżynieria w medycynie (II st., stacjonarne) - Sztuczna inteligencja w zastosowaniach biomedycznych — Inżynieria w medycynie (I st., stacjonarne) Łącznie w kartach: 9; semestr zimowy 2026/27: 3; semestr letni 2026/27: 5. Konsultacje (z kart przedmiotów): - Zgodnie z informacją w USOS Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr inż. Marcin Kowalik (3 przedmiotów, semestr zimowy 2026/27)
2. **Osoba pytająca:** to tylko tyle nie prowadzi nic więcej?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr Kowalik we wszystkich semestrach?”
   - **Asystent** (odpowiedz, 0,0 s): dr inż. Marcin Kowalik prowadzi 9 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Inżynieria i analiza danych (5), Inżynieria w medycynie (2), Informatyka (1), Lotnictwo i kosmonautyka (1). Na przykład: - Elementy sztucznej inteligencji - Informatyka kwantowa - Uczenie maszynowe - Wprowadzenie do sztucznej inteligencji - Zastosowania sztucznej inteligencji w analizie danych medycznych Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 9; semestr zimowy 2026/27: 3; semestr letni 2026/27: 5. Konsultacje (z kart przedmiotów): - Zgodnie z informacją w USOS Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr inż. Marcin Kowalik (9 przedmiotów)
3. **Osoba pytająca:** a w semestrze letnim co prowadzi?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr Kowalik w semestrze letnim?”
   - **Asystent** (odpowiedz, 0,0 s): dr inż. Marcin Kowalik prowadzi w semestrze letnim 2026/27 5 przedmiotów według kart przedmiotów KRK: - Informatyka kwantowa — Inżynieria i analiza danych (II st., stacjonarne) - Uczenie maszynowe — Inżynieria i analiza danych (I st., stacjonarne) - Zastosowania sztucznej inteligencji w analizie danych medycznych — Inżynieria i analiza danych (II st., stacjonarne) - Biometryczne metody zabezpieczeń — Informatyka (II st., niestacjonarne) - Fizyka współczesna — Lotnictwo i kosmonautyka (II st., stacjonarne) Łącznie w kartach: 9; semestr zimowy 2026/27: 3; semestr letni 2026/27: 5. Konsultacje (z kart przedmiotów): - Zgodnie z informacją w USOS Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr inż. Marcin Kowalik (5 przedmiotów, semestr letni 2026/27)
4. **Osoba pytająca:** A jakie ma zajęcia w tym semestrze mój współlokator z mechaniki i budowy maszyn 2 semestr studia magisterskie?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 2 semestrze mój współlokator z mechaniki i budowy maszyn studia magisterskie?”
   - **Asystent** (dopytanie, 1,4 s): Kierunek „Mechanika i budowa maszyn” jest prowadzony na dwóch wydziałach: WBMiL (Rzeszów) i WMT (Stalowa Wola), a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „WBMiL (Rzeszów), II stopień, stacjonarne”; „WBMiL (Rzeszów), II stopień, niestacjonarne”; „WMT (Stalowa Wola), II stopień, stacjonarne”; „WMT (Stalowa Wola), II stopień, niestacjonarne”
5. **Osoba pytająca:** [przycisk: WBMiL (Rzeszów), II stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): 2. semestr: 3 przedmioty wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 8. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Badania i rozwój w gospodarce”; „Komputerowo wspomagane wytwarzanie”; „Napędy mechaniczne”; „Pojazdy samochodowe - Badania i eksploatacja pojazdów samochodowych”; „Pojazdy samochodowe - Zaawansowane napędy pojazdów samochodowych”; „Programowanie i automatyzacja obróbki - Systemy CAD/CAM w zastosowaniach”; „Programowanie i automatyzacja obróbki - Zaawansowane programowanie obrabiarek CNC”; „Programowanie i automatyzacja obróbki - Zaawansowane programowanie pomiarów współrzędnościowych”
   - Karty: Program studiów: Mechanika i budowa maszyn, drugiego stopnia, stacjonarne, 2025/2026, semestr 2

### R2-03 ✓ — lista semestru → korekta → egzaminy → trzeci przedmiot → opłata za powtarzanie

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 1,1 s): Inżynieria i analiza danych (II st., stacjonarne, cykl 2025/2026), 2. semestr: w planie jest 11 przedmiotów — 430 godz. zajęć i 30 ECTS. Egzaminy (3): - Język Python w analizie danych - Statystyka wielowymiarowa - Zarządzanie projektami i ryzykiem Są też przedmioty do wyboru (jeden wariant w miejsce pozycji planu). Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Inżynieria i analiza danych, drugiego stopnia, stacjonarne, 2025/2026, semestr 2
2. **Osoba pytająca:** ja jestem na 2 semestrze
   - Pytanie rozumiane jako: „Jakie mam zajęcia na 2. semestrze?”
   - **Asystent** (odpowiedz, 0,0 s): 2. semestr: w planie jest 11 przedmiotów — 430 godz. zajęć i 30 ECTS. Egzaminy (3): - Język Python w analizie danych - Statystyka wielowymiarowa - Zarządzanie projektami i ryzykiem Są też przedmioty do wyboru (jeden wariant w miejsce pozycji planu). Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Inżynieria i analiza danych, drugiego stopnia, stacjonarne, 2025/2026, semestr 2
3. **Osoba pytająca:** a z czego mam egzamin?
   - Pytanie rozumiane jako: „Jakie mam zajęcia na 2. semestrze — z których przedmiotów jest egzamin?”
   - **Asystent** (odpowiedz, 0,0 s): Inżynieria i analiza danych (II st., stacjonarne, cykl 2025/2026), 2. semestr — egzaminem kończą się: - Język Python w analizie danych - Statystyka wielowymiarowa - Zarządzanie projektami i ryzykiem Pozostałe przedmioty kończą się zaliczeniem (forma zaliczenia każdego jest w tabeli poniżej).
   - Karty: Program studiów: Inżynieria i analiza danych, drugiego stopnia, stacjonarne, 2025/2026, semestr 2
4. **Osoba pytająca:** a kto prowadzi ten trzeci przedmiot?
   - Pytanie rozumiane jako: „Kto prowadzi przedmiot „Zarządzanie projektami i ryzykiem”?”
   - **Asystent** (odpowiedz, 0,1 s): Przedmiot „Zarządzanie projektami i ryzykiem” (Inżynieria i analiza danych, semestr 2) — według karty przedmiotu KRK: - koordynator: dr inż. Andrzej Paszkiewicz, dr inż. Marek Bolanowski - semestr 2: mgr inż. Krzysztof Demidowski
   - Karty: Karta przedmiotu: Zarządzanie projektami i ryzykiem (Inżynieria i analiza danych)
5. **Osoba pytająca:** ile zapłacę jak go nie zdam i będę powtarzał?
   - Pytanie rozumiane jako: „Ile zapłacę za powtarzanie przedmiotu „Zarządzanie projektami i ryzykiem”?”
   - **Asystent** (odpowiedz, 0,8 s): Opłata za powtarzanie zajęć: - „Zarządzanie projektami i ryzykiem” (semestr 2): 50 godz. (wykład 20, ćwiczenia 15, projekt/seminarium 15) × 23 zł = 1150 zł Zasada: liczba godzin powtarzanych zajęć × stawka godzinowa [5]. Stawka dla cyklu 2025/2026: 23 zł za godzinę [1]. Wysokość indywidualnej opłaty określa dziekan [20]; opłata nie zależy od punktów ECTS.
   - Karty: Program studiów: Inżynieria i analiza danych, drugiego stopnia, stacjonarne, 2025/2026; Wyliczenie opłaty

### R2-04 ✓ — dwuznaczna kontynuacja po prowadzącym → plan zajęć współlokatora

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie przedmioty prowadzi dr Kowalik?
   - **Asystent** (odpowiedz, 1,2 s): dr inż. Marcin Kowalik prowadzi 9 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Inżynieria i analiza danych (5), Inżynieria w medycynie (2), Informatyka (1), Lotnictwo i kosmonautyka (1). Na przykład: - Elementy sztucznej inteligencji - Informatyka kwantowa - Uczenie maszynowe - Wprowadzenie do sztucznej inteligencji - Zastosowania sztucznej inteligencji w analizie danych medycznych Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 9; semestr zimowy 2026/27: 3; semestr letni 2026/27: 5. Konsultacje (z kart przedmiotów): - Zgodnie z informacją w USOS Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr inż. Marcin Kowalik (9 przedmiotów)
2. **Osoba pytająca:** a u mojego współlokatora na mechanice?
   - **Asystent** (dopytanie, 0,0 s): Pytanie można zrozumieć na dwa sposoby — wybierz, o który chodzi:
   - Przyciski: „Czy dr Kowalik prowadzi zajęcia na kierunku Mechanika i budowa maszyn?”; „Plan zajęć: mój współlokator na kierunku Mechanika i budowa maszyn”
3. **Osoba pytająca:** [przycisk: Plan zajęć: mój współlokator na kierunku Mechanika i budowa maszyn]
   - **Asystent** (dopytanie, 0,0 s): Kierunek „Mechanika i budowa maszyn” jest prowadzony na dwóch wydziałach: WBMiL (Rzeszów) i WMT (Stalowa Wola) oraz ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „WBMiL (Rzeszów), I stopień, stacjonarne”; „WBMiL (Rzeszów), I stopień, niestacjonarne”; „WBMiL (Rzeszów), II stopień, stacjonarne”; „WBMiL (Rzeszów), II stopień, niestacjonarne”; „WMT (Stalowa Wola), II stopień, stacjonarne”; „WMT (Stalowa Wola), II stopień, niestacjonarne”
4. **Osoba pytająca:** [przycisk: WBMiL (Rzeszów), I stopień, stacjonarne]
   - **Asystent** (dopytanie, 0,0 s): Na którym semestrze jest ta osoba? Kierunek „Mechanika i budowa maszyn” (I stopień, stacjonarne) ma 7 semestrów, a każdy ma inny plan zajęć.
   - Przyciski: „1. semestr”; „2. semestr”; „3. semestr”; „4. semestr”; „5. semestr”; „6. semestr”; „7. semestr”
5. **Osoba pytająca:** [przycisk: 1. semestr]
   - **Asystent** (odpowiedz, 0,0 s): 1. semestr: 9 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 9. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (2): - Fizyka 1 - Matematyka 1 Pytanie nie podaje rocznika — to plan cyklu 2026/2027; dla innego rocznika może się różnić.
   - Przyciski: „Inżynieria napędów pojazdów samochodowych”; „Inżynieria odlewnictwa”; „Inżynieria odnawialnych źródeł energii”; „Inżynieria pojazdów samochodowych”; „Inżynieria spawalnictwa”; „Komputerowo wspomagane wytwarzanie”; „Napędy mechaniczne”; „Programowanie i automatyzacja obróbki”
   - Karty: Program studiów: Mechanika i budowa maszyn, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1

### R2-05 ✓ — dwuznaczna kontynuacja → czy prowadzący uczy na kierunku

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie przedmioty prowadzi dr Kowalik?
   - **Asystent** (odpowiedz, 0,2 s): dr inż. Marcin Kowalik prowadzi 9 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Inżynieria i analiza danych (5), Inżynieria w medycynie (2), Informatyka (1), Lotnictwo i kosmonautyka (1). Na przykład: - Elementy sztucznej inteligencji - Informatyka kwantowa - Uczenie maszynowe - Wprowadzenie do sztucznej inteligencji - Zastosowania sztucznej inteligencji w analizie danych medycznych Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 9; semestr zimowy 2026/27: 3; semestr letni 2026/27: 5. Konsultacje (z kart przedmiotów): - Zgodnie z informacją w USOS Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr inż. Marcin Kowalik (9 przedmiotów)
2. **Osoba pytająca:** a u mojego współlokatora na mechanice?
   - **Asystent** (dopytanie, 0,0 s): Pytanie można zrozumieć na dwa sposoby — wybierz, o który chodzi:
   - Przyciski: „Czy dr Kowalik prowadzi zajęcia na kierunku Mechanika i budowa maszyn?”; „Plan zajęć: mój współlokator na kierunku Mechanika i budowa maszyn”
3. **Osoba pytająca:** [przycisk: Czy dr Kowalik prowadzi zajęcia na kierunku Mechanika i budowa maszyn?]
   - **Asystent** (odpowiedz, 0,0 s): dr inż. Marcin Kowalik nie ma na kierunku Mechanika i budowa maszyn przedmiotów w planach studiów. Łącznie w kartach: 9; semestr zimowy 2026/27: 0; semestr letni 2026/27: 0. Konsultacje (z kart przedmiotów): - Zgodnie z informacją w USOS Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr inż. Marcin Kowalik (0 przedmiotów, na kierunku Mechanika i budowa maszyn)

### R2-06 ✓ — Paszkiewicz: nic więcej → na innych kierunkach

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie przedmioty prowadzi dr Paszkiewicz w tym semestrze?
   - **Asystent** (odpowiedz, 1,2 s): dr inż. Andrzej Paszkiewicz prowadzi w semestrze zimowym 2026/27 11 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Informatyka (7), Inżynieria i analiza danych (3), Elektrotechnika (1). Na przykład: - Pracownia problemowa 2 - Projektowanie systemów i sieci komputerowych - Zarządzanie projektami i ryzykiem - Bezpieczeństwo systemów IoT - Projektowanie i eksploatacja sieci komputerowych 2 Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 16; semestr zimowy 2026/27: 11; semestr letni 2026/27: 11. Konsultacje (z kart przedmiotów): - https://paszkiewicz.v.prz.edu.pl/pl/konsultacje Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr inż. Andrzej Paszkiewicz (11 przedmiotów, semestr zimowy 2026/27)
2. **Osoba pytająca:** nie prowadzi nic więcej?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr Paszkiewicz we wszystkich semestrach?”
   - **Asystent** (odpowiedz, 0,2 s): dr inż. Andrzej Paszkiewicz prowadzi 16 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Informatyka (11), Inżynieria i analiza danych (5), Elektronika i telekomunikacja (2), Elektrotechnika (1). Na przykład: - Administracja systemów rozproszonych - Pracownia problemowa 2 - Projektowanie systemów i sieci komputerowych - Sieci komputerowe - Zarządzanie projektami i ryzykiem Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 16; semestr zimowy 2026/27: 11; semestr letni 2026/27: 11. Konsultacje (z kart przedmiotów): - https://paszkiewicz.v.prz.edu.pl/pl/konsultacje Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr inż. Andrzej Paszkiewicz (16 przedmiotów)
3. **Osoba pytająca:** a na innych kierunkach?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr Paszkiewicz we wszystkich semestrach na innych kierunkach?”
   - **Asystent** (odpowiedz, 0,0 s): dr inż. Andrzej Paszkiewicz prowadzi poza kierunkiem Inżynieria i analiza danych 13 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Informatyka (11), Elektronika i telekomunikacja (2), Elektrotechnika (1). Na przykład: - Bezpieczeństwo sieci komputerowych 1 - Bezpieczeństwo systemów IoT - Metody i środki zarządzania złożonymi systemami sieciowymi - Projektowanie i eksploatacja sieci komputerowych 1 - Projektowanie i eksploatacja sieci komputerowych 2 Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 16; semestr zimowy 2026/27: 8; semestr letni 2026/27: 10. Konsultacje (z kart przedmiotów): - https://paszkiewicz.v.prz.edu.pl/pl/konsultacje Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr inż. Andrzej Paszkiewicz (13 przedmiotów, poza kierunkiem Inżynieria i analiza danych)

### R2-07 ✓ — kilka osób o nazwisku (Trybus) → wybór osoby → letni

1. **Osoba pytająca:** Jakie zajęcia ma dr Trybus?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr Trybus?”
   - **Asystent** (dopytanie, 1,1 s): W kartach przedmiotów KRK są 3 osoby o nazwisku Trybus: dr inż. Bartosz Trybus; prof. dr hab. inż. Leszek Trybus; dr inż. prof. PRz Mariusz Trybus. O którą osobę chodzi?
   - Przyciski: „dr inż. Bartosz Trybus”; „prof. dr hab. inż. Leszek Trybus”; „dr inż. prof. PRz Mariusz Trybus”
2. **Osoba pytająca:** [przycisk: dr inż. Bartosz Trybus]
   - **Asystent** (odpowiedz, 0,0 s): dr inż. Bartosz Trybus prowadzi 9 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Informatyka (5), Automatyka i robotyka (4). Na przykład: - Bazy danych - Bezpieczeństwo aplikacji webowych - Integrowanie aplikacji .NET z systemami baz danych - Nowoczesne architektury systemów informatycznych i technologie programistyczne - Nowoczesne technologie programistyczne Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 9; semestr zimowy 2026/27: 7; semestr letni 2026/27: 4. Konsultacje (z kart przedmiotów): - informacja na stronie KIiA: https://office.kia.prz.edu.pl Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr inż. Bartosz Trybus (9 przedmiotów)
3. **Osoba pytająca:** a w semestrze letnim?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr inż. Bartosz Trybus w semestrze letnim?”
   - **Asystent** (odpowiedz, 0,0 s): dr inż. Bartosz Trybus prowadzi w semestrze letnim 2026/27 4 przedmioty według kart przedmiotów KRK: - Bazy danych — Informatyka (I st., niestacjonarne i stacjonarne) - Bezpieczeństwo aplikacji webowych — Informatyka (II st., stacjonarne i niestacjonarne) - Systemy operacyjne — Informatyka (I st., niestacjonarne) - Systemy operacyjne LINUX/UNIX — Informatyka (I st., niestacjonarne) Łącznie w kartach: 9; semestr zimowy 2026/27: 7; semestr letni 2026/27: 4. Konsultacje (z kart przedmiotów): - informacja na stronie KIiA: https://office.kia.prz.edu.pl Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr inż. Bartosz Trybus (4 przedmiotów, semestr letni 2026/27)

### R2-08 ✓ — pięć osób o nazwisku Nowak → dr inż. Marek Nowak → w tym semestrze

1. **Osoba pytająca:** Jakie przedmioty prowadzi dr Nowak?
   - **Asystent** (dopytanie, 1,1 s): W kartach przedmiotów KRK są 4 osoby o nazwisku Nowak: dr inż. Dariusz Nowak; dr inż. Krzysztof Nowak; dr inż. Marek Nowak; dr hab. inż. prof. PRz Wojciech Nowak. O którą osobę chodzi?
   - Przyciski: „dr inż. Dariusz Nowak”; „dr inż. Krzysztof Nowak”; „dr inż. Marek Nowak”; „dr hab. inż. prof. PRz Wojciech Nowak”
2. **Osoba pytająca:** [przycisk: dr inż. Marek Nowak]
   - **Asystent** (odpowiedz, 0,0 s): dr inż. Marek Nowak prowadzi 12 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Elektrotechnika (9), Elektromobilność (2), Automatyka i robotyka (1), Clean Energy (1). Na przykład: - Energoelektroniczne elementy automatyki i robotyki - Energoelektronika - Niezawodność urządzeń i sieci elektrycznych - Podstawy elektroenergetyki i sieci elektroenergetycznych - Sieci elektroenergetyczne Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 12; semestr zimowy 2026/27: 3; semestr letni 2026/27: 5. Konsultacje (z kart przedmiotów): - http://keie.prz.edu.pl/godziny-konsultacji Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr inż. Marek Nowak (12 przedmiotów)
3. **Osoba pytająca:** a w tym semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr inż. Marek Nowak w tym semestrze?”
   - **Asystent** (odpowiedz, 0,0 s): dr inż. Marek Nowak prowadzi w semestrze zimowym 2026/27 3 przedmioty według kart przedmiotów KRK: - Energoelektroniczne elementy automatyki i robotyki — Automatyka i robotyka (I st., stacjonarne) - Trakcja elektryczna, sieci trakcyjne — Elektromobilność (I st., stacjonarne) - Wybrane zagadnienia jakości energii elektrycznej — Elektrotechnika (II st., stacjonarne i niestacjonarne) Łącznie w kartach: 12; semestr zimowy 2026/27: 3; semestr letni 2026/27: 5. Konsultacje (z kart przedmiotów): - http://keie.prz.edu.pl/godziny-konsultacji Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr inż. Marek Nowak (3 przedmiotów, semestr zimowy 2026/27)

### R2-09 ✓ — Strzałka (tytuł zawęża) → letni → u mnie na kierunku

Profil USOS: Informatyka, I st., WEiI, rocznik 2024/2025.

1. **Osoba pytająca:** Jakie przedmioty prowadzi dr hab. Strzałka?
   - **Asystent** (odpowiedz, 1,2 s): dr hab. inż. prof. PRz Dominik Strzałka prowadzi 21 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Informatyka (15), Inżynieria i analiza danych (4), Elektrotechnika (2), Modern Management (1). Na przykład: - AI in cybersecurity - AI w cyberbezpieczeństwie - Bezpieczeństwo rozwiązań chmurowych - Elementy logiki i arytmetyki komputerów - Historia idei i odkryć naukowych Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 21; semestr zimowy 2026/27: 10; semestr letni 2026/27: 10. Konsultacje (z kart przedmiotów): - https://strzalka.v.prz.edu.pl/konsultacje - Zgodnie z semestralnym harmonogramem pracy https://strzalka.v.prz.edu.pl/konsultacje Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Dominik Strzałka (21 przedmiotów)
2. **Osoba pytająca:** a w semestrze letnim?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr hab. Strzałka w semestrze letnim?”
   - **Asystent** (odpowiedz, 0,2 s): dr hab. inż. prof. PRz Dominik Strzałka prowadzi w semestrze letnim 2026/27 10 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Informatyka (9), Inżynieria i analiza danych (1), Modern Management (1), Elektrotechnika (1). Na przykład: - AI in cybersecurity - Elementy logiki i arytmetyki komputerów - Ideas and computer engineering - Inżynieria systemów złożonych - Modelowanie i analiza systemów informatycznych Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 21; semestr zimowy 2026/27: 10; semestr letni 2026/27: 10. Konsultacje (z kart przedmiotów): - https://strzalka.v.prz.edu.pl/konsultacje - Zgodnie z semestralnym harmonogramem pracy https://strzalka.v.prz.edu.pl/konsultacje Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Dominik Strzałka (10 przedmiotów, semestr letni 2026/27)
3. **Osoba pytająca:** a które z nich są u mnie na kierunku?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr hab. Strzałka w semestrze letnim na moim kierunku?”
   - **Asystent** (odpowiedz, 0,0 s): dr hab. inż. prof. PRz Dominik Strzałka prowadzi w semestrze letnim 2026/27 na kierunku Informatyka (I st.) 5 przedmiotów według kart przedmiotów KRK: - AI in cybersecurity — Informatyka (I st., stacjonarne) - Elementy logiki i arytmetyki komputerów — Informatyka (I st., niestacjonarne i stacjonarne) - Ideas and computer engineering — Informatyka (I st., stacjonarne) - Seminarium dyplomowe — Informatyka (I st., stacjonarne) - Zarządzanie systemami i sieciami komputerowymi — Informatyka (I st., niestacjonarne) Łącznie w kartach: 21; semestr zimowy 2026/27: 4; semestr letni 2026/27: 5. Konsultacje (z kart przedmiotów): - https://strzalka.v.prz.edu.pl/konsultacje - Zgodnie z semestralnym harmonogramem pracy https://strzalka.v.prz.edu.pl/konsultacje Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Dominik Strzałka (5 przedmiotów, semestr letni 2026/27, na kierunku Informatyka (I st.))

### R2-10 ✓ — Górnicki (dopełniacz) → w tym semestrze

1. **Osoba pytająca:** Czego uczy prof. Górnickiego?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi prof. Górnicki?”
   - **Asystent** (odpowiedz, 1,2 s): dr hab. prof. PRz Jarosław Górnicki prowadzi 2 przedmioty według kart przedmiotów KRK: - Przedmiot wybieralny II - Historia matematyki — Inżynieria i analiza danych (II st., stacjonarne) - Seminarium dyplomowe — Matematyka (I st., stacjonarne) Łącznie w kartach: 2; semestr zimowy 2026/27: 2; semestr letni 2026/27: 1. Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr hab. prof. PRz Jarosław Górnicki (2 przedmiotów)
2. **Osoba pytająca:** a w tym semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi prof. Górnicki w tym semestrze?”
   - **Asystent** (odpowiedz, 0,1 s): dr hab. prof. PRz Jarosław Górnicki prowadzi w semestrze zimowym 2026/27 2 przedmioty według kart przedmiotów KRK: - Przedmiot wybieralny II - Historia matematyki — Inżynieria i analiza danych (II st., stacjonarne) - Seminarium dyplomowe — Matematyka (I st., stacjonarne) Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr hab. prof. PRz Jarosław Górnicki (2 przedmiotów, semestr zimowy 2026/27)

### R2-11 ✓ — dr Radoń: wszystkie → w tym semestrze → letni

1. **Osoba pytająca:** Jakie przedmioty prowadzi dr Radoń?
   - **Asystent** (odpowiedz, 1,1 s): dr inż. Magdalena Radoń prowadzi 28 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Mechanika i budowa maszyn (20), Zarządzanie i inżynieria produkcji (2), Mechatronika (1), Inżynieria środków transportu (1). Na przykład: - Badania nieniszczące złączy spawanych - Badania niszczące złączy spawanych - Badania odlewów - Inżynieria wytwarzania 1 - Inżynieria wytwarzania 1: odlewnictwo i spawalnictwo Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 28; semestr zimowy 2026/27: 16; semestr letni 2026/27: 21. Konsultacje (z kart przedmiotów): - http://v.prz.edu.pl/m.radon Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr inż. Magdalena Radoń (25 przedmiotów)
2. **Osoba pytająca:** a w tym semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr Radoń w tym semestrze?”
   - **Asystent** (odpowiedz, 0,1 s): dr inż. Magdalena Radoń prowadzi w semestrze zimowym 2026/27 16 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Mechanika i budowa maszyn (13), Zarządzanie i inżynieria produkcji (2), Mechatronika (1), Lotnictwo i kosmonautyka (1). Na przykład: - Badania nieniszczące złączy spawanych - Badania niszczące złączy spawanych - Badania odlewów - Inżynieria wytwarzania 1 - Inżynieria wytwarzania: Odlewnictwo i spawalnictwo Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 28; semestr zimowy 2026/27: 16; semestr letni 2026/27: 21. Konsultacje (z kart przedmiotów): - http://v.prz.edu.pl/m.radon Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr inż. Magdalena Radoń (16 przedmiotów, semestr zimowy 2026/27)
3. **Osoba pytająca:** a w semestrze letnim?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr Radoń w semestrze letnim?”
   - **Asystent** (odpowiedz, 0,1 s): dr inż. Magdalena Radoń prowadzi w semestrze letnim 2026/27 21 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Mechanika i budowa maszyn (16), Zarządzanie i inżynieria produkcji (2), Inżynieria środków transportu (1), Inżynieria wzornictwa przemysłowego (1). Na przykład: - Badania nieniszczące złączy spawanych - Badania niszczące złączy spawanych - Inżynieria wytwarzania 1: odlewnictwo i spawalnictwo - Inżynieria wytwarzania: Odlewnictwo i spawalnictwo - Kontrola i badania nieniszczące Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 28; semestr zimowy 2026/27: 16; semestr letni 2026/27: 21. Konsultacje (z kart przedmiotów): - http://v.prz.edu.pl/m.radon Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr inż. Magdalena Radoń (21 przedmiotów, semestr letni 2026/27)

### R2-12 ✓ — prof. Majka: wszystkie → w tym semestrze → letni

1. **Osoba pytająca:** Jakie przedmioty prowadzi prof. Majka?
   - **Asystent** (odpowiedz, 1,1 s): dr hab. inż. prof. PRz Andrzej Majka prowadzi 25 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Lotnictwo i kosmonautyka (18), Clean Energy (4), Technologie wodorowe (3). Na przykład: - Dynamika lotu statków powietrznych i kosmicznych - Dynamika lotu śmigłowców - Komputerowe wspomaganie projektowania samolotu - Konstrukcja i osiągi samolotu 3 - Mechanika lotu (K) Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 25; semestr zimowy 2026/27: 12; semestr letni 2026/27: 13. Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Andrzej Majka (25 przedmiotów)
2. **Osoba pytająca:** a w tym semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi prof. Majka w tym semestrze?”
   - **Asystent** (odpowiedz, 0,1 s): dr hab. inż. prof. PRz Andrzej Majka prowadzi w semestrze zimowym 2026/27 12 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Lotnictwo i kosmonautyka (9), Technologie wodorowe (2), Clean Energy (1). Na przykład: - Dynamika lotu statków powietrznych i kosmicznych - Dynamika lotu śmigłowców - Komputerowe wspomaganie projektowania samolotu - Konstrukcja i osiągi samolotu 3 - Mechanika lotu 1 Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 25; semestr zimowy 2026/27: 12; semestr letni 2026/27: 13. Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Andrzej Majka (12 przedmiotów, semestr zimowy 2026/27)
3. **Osoba pytająca:** a w semestrze letnim?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi prof. Majka w semestrze letnim?”
   - **Asystent** (odpowiedz, 0,0 s): dr hab. inż. prof. PRz Andrzej Majka prowadzi w semestrze letnim 2026/27 13 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Lotnictwo i kosmonautyka (9), Clean Energy (3), Technologie wodorowe (1). Na przykład: - Mechanika lotu (K) - Mechanika lotu 2 - Metody komputerowe w inżynierii lotniczej - Optymalizacja ruchu lotniczego - Podstawy gospodarki wodorowej Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 25; semestr zimowy 2026/27: 12; semestr letni 2026/27: 13. Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Andrzej Majka (13 przedmiotów, semestr letni 2026/27)

### R2-13 ✓ — prof. Gosztyła: wszystkie → w tym semestrze → letni

1. **Osoba pytająca:** Jakie przedmioty prowadzi prof. Gosztyła?
   - **Asystent** (odpowiedz, 1,3 s): prof. dr hab. inż. Marek Gosztyła prowadzi 16 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Architektura (16). Na przykład: - Historia architektury polskiej 2 - Historia urbanistyki - Inwentaryzacja architektoniczna obiektów historycznych - Ochrona dziedzictwa i konserwacja - Praca dyplomowa Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 16; semestr zimowy 2026/27: 4; semestr letni 2026/27: 11. Konsultacje (z kart przedmiotów): - poniedziałek: godz. 14.00-15.00 środa: 10.30-11.30 Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: prof. dr hab. inż. Marek Gosztyła (16 przedmiotów)
2. **Osoba pytająca:** a w tym semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi prof. Gosztyła w tym semestrze?”
   - **Asystent** (odpowiedz, 0,0 s): prof. dr hab. inż. Marek Gosztyła prowadzi w semestrze zimowym 2026/27 4 przedmioty według kart przedmiotów KRK: - Historia urbanistyki — Architektura (I st., stacjonarne) - Inwentaryzacja architektoniczna obiektów historycznych — Architektura (II st., stacjonarne) - Ochrona dziedzictwa i konserwacja — Architektura (I st., stacjonarne) - Pracownia projektowa - Ochrona historycznych zespołów urbanistycznych — Architektura (II st., stacjonarne) Łącznie w kartach: 16; semestr zimowy 2026/27: 4; semestr letni 2026/27: 11. Konsultacje (z kart przedmiotów): - poniedziałek: godz. 14.00-15.00 środa: 10.30-11.30 Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: prof. dr hab. inż. Marek Gosztyła (4 przedmiotów, semestr zimowy 2026/27)
3. **Osoba pytająca:** a w semestrze letnim?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi prof. Gosztyła w semestrze letnim?”
   - **Asystent** (odpowiedz, 0,0 s): prof. dr hab. inż. Marek Gosztyła prowadzi w semestrze letnim 2026/27 11 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Architektura (11). Na przykład: - Historia architektury polskiej 2 - Praca dyplomowa - Praca dyplomowa projekt inżynierski i przygotowanie do egzaminu - Praktyka przeddyplomowa - Projektowanie architektoniczne - przekształcenia obiektów historycznych Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 16; semestr zimowy 2026/27: 4; semestr letni 2026/27: 11. Konsultacje (z kart przedmiotów): - poniedziałek: godz. 14.00-15.00 środa: 10.30-11.30 Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: prof. dr hab. inż. Marek Gosztyła (11 przedmiotów, semestr letni 2026/27)

### R2-14 ✓ — prof. Bichajło: wszystkie → w tym semestrze → letni

1. **Osoba pytająca:** Jakie przedmioty prowadzi prof. Bichajło?
   - **Asystent** (odpowiedz, 1,1 s): dr hab. inż. prof. PRz Lesław Bichajło prowadzi 29 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Budownictwo (13), Transport (11), Civil engineering (2). Na przykład: - Budowa dróg I - Budowa dróg II - Budownictwo drogowe - Czynnik ludzki w transporcie - Diagnostyka i utrzymanie dróg samochodowych Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 29; semestr zimowy 2026/27: 11; semestr letni 2026/27: 17. Konsultacje (z kart przedmiotów): - Według informacji na stronie internetowej i w Zakładzie Dróg i Mostów Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Lesław Bichajło (25 przedmiotów)
2. **Osoba pytająca:** a w tym semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi prof. Bichajło w tym semestrze?”
   - **Asystent** (odpowiedz, 0,0 s): dr hab. inż. prof. PRz Lesław Bichajło prowadzi w semestrze zimowym 2026/27 11 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Budownictwo (7), Transport (3), Civil engineering (1). Na przykład: - Budowa dróg II - Budownictwo drogowe - Diagnostyka i utrzymanie dróg samochodowych - Inżynieria ruchu drogowego - Konstrukcja nawierzchni drogowych Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 29; semestr zimowy 2026/27: 11; semestr letni 2026/27: 17. Konsultacje (z kart przedmiotów): - Według informacji na stronie internetowej i w Zakładzie Dróg i Mostów Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Lesław Bichajło (11 przedmiotów, semestr zimowy 2026/27)
3. **Osoba pytająca:** a w semestrze letnim?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi prof. Bichajło w semestrze letnim?”
   - **Asystent** (odpowiedz, 0,0 s): dr hab. inż. prof. PRz Lesław Bichajło prowadzi w semestrze letnim 2026/27 17 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Budownictwo (11), Transport (4), Civil engineering (2). Na przykład: - Budowa dróg I - Budownictwo drogowe - Czynnik ludzki w transporcie - Drogi samochodowe - Fundamentals of road engineering Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 29; semestr zimowy 2026/27: 11; semestr letni 2026/27: 17. Konsultacje (z kart przedmiotów): - Według informacji na stronie internetowej i w Zakładzie Dróg i Mostów Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Lesław Bichajło (17 przedmiotów, semestr letni 2026/27)

### R2-15 ✓ — prof. Tupaj: wszystkie → w tym semestrze → letni

1. **Osoba pytająca:** Jakie przedmioty prowadzi prof. Tupaj?
   - **Asystent** (odpowiedz, 1,1 s): dr hab. inż. prof. PRz Mirosław Tupaj prowadzi 25 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Inteligentne systemy i technologie produkcji (15), Zarządzanie i inżynieria produkcji (10), Mechanika i budowa maszyn (7). Na przykład: - Badania nieniszczące złączy spawanych - Cieplno-chemiczne procesy obróbki materiałów - Inżynieria warstwy wierzchniej - Kontrola i badania nieniszczące - Kontrola i metody badawcze Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 25; semestr zimowy 2026/27: 7; semestr letni 2026/27: 13. Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Mirosław Tupaj (25 przedmiotów)
2. **Osoba pytająca:** a w tym semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi prof. Tupaj w tym semestrze?”
   - **Asystent** (odpowiedz, 0,0 s): dr hab. inż. prof. PRz Mirosław Tupaj prowadzi w semestrze zimowym 2026/27 7 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Zarządzanie i inżynieria produkcji (4), Mechanika i budowa maszyn (2), Inteligentne systemy i technologie produkcji (2). Na przykład: - Badania nieniszczące złączy spawanych - Inżynieria warstwy wierzchniej - Kontrola i badania nieniszczące - Nowoczesne procesy odlewnicze - Odlewnictwo w przemyśle motoryzacyjnym Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 25; semestr zimowy 2026/27: 7; semestr letni 2026/27: 13. Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Mirosław Tupaj (7 przedmiotów, semestr zimowy 2026/27)
3. **Osoba pytająca:** a w semestrze letnim?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi prof. Tupaj w semestrze letnim?”
   - **Asystent** (odpowiedz, 0,0 s): dr hab. inż. prof. PRz Mirosław Tupaj prowadzi w semestrze letnim 2026/27 13 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Mechanika i budowa maszyn (6), Zarządzanie i inżynieria produkcji (6), Inteligentne systemy i technologie produkcji (4). Na przykład: - Badania nieniszczące złączy spawanych - Kontrola i badania nieniszczące - Kontrola i metody badawcze - Krystalizacja i właściwości stopów odlewniczych - Obróbka laserowa i mikrolaserowa Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 25; semestr zimowy 2026/27: 7; semestr letni 2026/27: 13. Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Mirosław Tupaj (13 przedmiotów, semestr letni 2026/27)

### R2-16 ✓ — dr Chmielowiec: wszystkie → w tym semestrze → letni

1. **Osoba pytająca:** Jakie przedmioty prowadzi dr Chmielowiec?
   - **Asystent** (odpowiedz, 1,3 s): dr Andrzej Chmielowiec prowadzi 29 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Mechanika i budowa maszyn (13), Zarządzanie i inżynieria produkcji (9), Inteligentne systemy i technologie produkcji (3). Na przykład: - Automatyzacja - Informatyka przemysłowa - Komputerowe wspomaganie projektowania - Komputerowe wspomaganie projektowania półfabrykatów - Komputerowe wspomaganie technologii Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 29; semestr zimowy 2026/27: 14; semestr letni 2026/27: 13. Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr Andrzej Chmielowiec (25 przedmiotów)
2. **Osoba pytająca:** a w tym semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr Chmielowiec w tym semestrze?”
   - **Asystent** (odpowiedz, 0,1 s): dr Andrzej Chmielowiec prowadzi w semestrze zimowym 2026/27 14 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Mechanika i budowa maszyn (10), Zarządzanie i inżynieria produkcji (4). Na przykład: - Automatyzacja - Informatyka przemysłowa - Komputerowe wspomaganie projektowania - Komputerowe wspomaganie projektowania półfabrykatów - Komputerowe wspomaganie technologii Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 29; semestr zimowy 2026/27: 14; semestr letni 2026/27: 13. Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr Andrzej Chmielowiec (14 przedmiotów, semestr zimowy 2026/27)
3. **Osoba pytająca:** a w semestrze letnim?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr Chmielowiec w semestrze letnim?”
   - **Asystent** (odpowiedz, 0,1 s): dr Andrzej Chmielowiec prowadzi w semestrze letnim 2026/27 13 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Mechanika i budowa maszyn (5), Zarządzanie i inżynieria produkcji (5), Inteligentne systemy i technologie produkcji (3). Na przykład: - Metody obliczeniowe i podstawy programowania - Modelowanie w projektowaniu maszyn - Praca dyplomowa - Praktyka dyplomowa (420h) - Programowanie obiektowe Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 29; semestr zimowy 2026/27: 14; semestr letni 2026/27: 13. Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr Andrzej Chmielowiec (13 przedmiotów, semestr letni 2026/27)

### R2-17 ✓ — dr Stecko: wszystkie → w tym semestrze → letni

1. **Osoba pytająca:** Jakie przedmioty prowadzi dr Stecko?
   - **Asystent** (odpowiedz, 1,1 s): dr Justyna Stecko prowadzi 46 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Bezpieczeństwo wewnętrzne (10), Zarządzanie (8), Inżynieria procesów biznesowych (2), Modern Management (2). Na przykład: - Analiza i bezpieczeństwo informacji w organizacji - Bezpieczeństwo i wiarygodność informacji - Bezpieczeństwo informacji niejawnych w organizacji - Bezpieczeństwo żywności - Budowanie kompetencji miękkich Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 46; semestr zimowy 2026/27: 24; semestr letni 2026/27: 23. Konsultacje (z kart przedmiotów): - Zgodnie z harmonogramem dostępnym na stronie. - Zgodnie z informacjami zawartymi w wizytówce pracownika - Zgodnie z harmonogramem dostępnym na stronie Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr Justyna Stecko (25 przedmiotów)
2. **Osoba pytająca:** a w tym semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr Stecko w tym semestrze?”
   - **Asystent** (odpowiedz, 0,1 s): dr Justyna Stecko prowadzi w semestrze zimowym 2026/27 24 przedmioty według kart przedmiotów KRK, najwięcej na kierunkach: Bezpieczeństwo wewnętrzne (10), Zarządzanie (8), Matematyka (2), Elektronika i telekomunikacja (1). Na przykład: - Bezpieczeństwo i wiarygodność informacji - Bezpieczeństwo informacji niejawnych w organizacji - Etyka biznesowa - Etyka w zarządzaniu - Kompetencje personalne i społeczne Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 46; semestr zimowy 2026/27: 24; semestr letni 2026/27: 23. Konsultacje (z kart przedmiotów): - Zgodnie z harmonogramem dostępnym na stronie. - Zgodnie z informacjami zawartymi w wizytówce pracownika - Zgodnie z harmonogramem dostępnym na stronie Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr Justyna Stecko (24 przedmiotów, semestr zimowy 2026/27)
3. **Osoba pytająca:** a w semestrze letnim?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr Stecko w semestrze letnim?”
   - **Asystent** (odpowiedz, 0,1 s): dr Justyna Stecko prowadzi w semestrze letnim 2026/27 23 przedmioty według kart przedmiotów KRK, najwięcej na kierunkach: Bezpieczeństwo wewnętrzne (12), Zarządzanie (9), Inżynieria procesów biznesowych (2), Modern Management (2). Na przykład: - Analiza i bezpieczeństwo informacji w organizacji - Bezpieczeństwo żywności - Budowanie kompetencji miękkich - Diploma Thesis - Emocje i motywacja Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 46; semestr zimowy 2026/27: 24; semestr letni 2026/27: 23. Konsultacje (z kart przedmiotów): - Zgodnie z harmonogramem dostępnym na stronie. - Zgodnie z informacjami zawartymi w wizytówce pracownika - Zgodnie z harmonogramem dostępnym na stronie Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr Justyna Stecko (23 przedmiotów, semestr letni 2026/27)

### R2-18 ✓ — dr hab. Barć: wszystkie → w tym semestrze → letni

1. **Osoba pytająca:** Jakie przedmioty prowadzi dr hab. Barć?
   - **Asystent** (odpowiedz, 1,2 s): dr hab. inż. Marek Barć prowadzi 13 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Bezpieczeństwo wewnętrzne (13). Na przykład: - Bezpieczeństwo militarne - Bezpieczeństwo w komunikacji i transporcie - Infrastruktura i środki transportu - Infrastruktura krytyczna - Infrastruktura krytyczna w transporcie Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 13; semestr zimowy 2026/27: 7; semestr letni 2026/27: 6. Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr hab. inż. Marek Barć (13 przedmiotów)
2. **Osoba pytająca:** a w tym semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr hab. Barć w tym semestrze?”
   - **Asystent** (odpowiedz, 0,0 s): dr hab. inż. Marek Barć prowadzi w semestrze zimowym 2026/27 7 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Bezpieczeństwo wewnętrzne (7). Na przykład: - Bezpieczeństwo militarne - Bezpieczeństwo w komunikacji i transporcie - Infrastruktura krytyczna - Infrastruktura krytyczna w transporcie - Obrona terytorialna kraju Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 13; semestr zimowy 2026/27: 7; semestr letni 2026/27: 6. Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr hab. inż. Marek Barć (7 przedmiotów, semestr zimowy 2026/27)
3. **Osoba pytająca:** a w semestrze letnim?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr hab. Barć w semestrze letnim?”
   - **Asystent** (odpowiedz, 0,0 s): dr hab. inż. Marek Barć prowadzi w semestrze letnim 2026/27 6 przedmiotów według kart przedmiotów KRK: - Infrastruktura i środki transportu — Bezpieczeństwo wewnętrzne (I st., stacjonarne i niestacjonarne) - Logistyka w zarządzaniu kryzysowym — Bezpieczeństwo wewnętrzne (I st., stacjonarne i niestacjonarne) - Procesy decyzyjne w sytuacjach kryzysowych — Bezpieczeństwo wewnętrzne (I st., stacjonarne i niestacjonarne) - Siły zbrojne RP — Bezpieczeństwo wewnętrzne (I st., stacjonarne i niestacjonarne) - Systemy bezpieczeństwa w transporcie — Bezpieczeństwo wewnętrzne (I st., stacjonarne i niestacjonarne) - Wybrane zagadnienia ochrony ludności i obrony cywilnej — Bezpieczeństwo wewnętrzne (I st., stacjonarne i niestacjonarne) Łącznie w kartach: 13; semestr zimowy 2026/27: 7; semestr letni 2026/27: 6. Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc list…
   - Karty: Prowadzący: dr hab. inż. Marek Barć (6 przedmiotów, semestr letni 2026/27)

### R2-19 ✓ — prof. Tyrka: wszystkie → w tym semestrze → letni

1. **Osoba pytająca:** Jakie przedmioty prowadzi prof. Tyrka?
   - **Asystent** (odpowiedz, 1,4 s): prof. dr hab. inż. Mirosław Tyrka prowadzi 18 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Biotechnologia (17), Inżynieria farmaceutyczna (2). Na przykład: - Biochemia i fizjologia roślin - Biochemia roślin - Bioinformatyka w analizie genomu - Biologia molekularna - Bioreaktory Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 18; semestr zimowy 2026/27: 14; semestr letni 2026/27: 5. Konsultacje (z kart przedmiotów): - środa 10-12 Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: prof. dr hab. inż. Mirosław Tyrka (18 przedmiotów)
2. **Osoba pytająca:** a w tym semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi prof. Tyrka w tym semestrze?”
   - **Asystent** (odpowiedz, 0,0 s): prof. dr hab. inż. Mirosław Tyrka prowadzi w semestrze zimowym 2026/27 14 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Biotechnologia (13), Inżynieria farmaceutyczna (1). Na przykład: - Biochemia i fizjologia roślin - Bioinformatyka w analizie genomu - Biologia molekularna - Biotechnologia roślin - Diagnostyka molekularna Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 18; semestr zimowy 2026/27: 14; semestr letni 2026/27: 5. Konsultacje (z kart przedmiotów): - środa 10-12 Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: prof. dr hab. inż. Mirosław Tyrka (14 przedmiotów, semestr zimowy 2026/27)
3. **Osoba pytająca:** a w semestrze letnim?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi prof. Tyrka w semestrze letnim?”
   - **Asystent** (odpowiedz, 0,0 s): prof. dr hab. inż. Mirosław Tyrka prowadzi w semestrze letnim 2026/27 5 przedmiotów według kart przedmiotów KRK: - Biologia molekularna — Biotechnologia (I st., stacjonarne) - Bioreaktory — Inżynieria farmaceutyczna (I st., stacjonarne) - Inżynieria genetyczna — Biotechnologia (I st., stacjonarne) - Seminarium dyplomowe — Biotechnologia (II st., niestacjonarne i stacjonarne) - Toksykologia — Biotechnologia (I st., stacjonarne) Łącznie w kartach: 18; semestr zimowy 2026/27: 14; semestr letni 2026/27: 5. Konsultacje (z kart przedmiotów): - środa 10-12 Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: prof. dr hab. inż. Mirosław Tyrka (5 przedmiotów, semestr letni 2026/27)

### R2-20 ✓ — prof. Oliwa: wszystkie → w tym semestrze → letni

1. **Osoba pytająca:** Jakie przedmioty prowadzi prof. Oliwa?
   - **Asystent** (odpowiedz, 8,1 s): dr hab. inż. prof. PRz Rafał Oliwa prowadzi 19 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Technologia chemiczna (12), Chemical Engineering and Technology (5), Inżynieria chemiczna i procesowa (4), Inżynieria farmaceutyczna (3). Na przykład: - Inżynieria produktów nanostrukturalnych i kompozytowych - Kompozyty polimerowe - Komputerowe wspomaganie i symulacja procesów przetwórczych - Konstrukcja form wtryskowych - Materiały inżynierskie Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 19; semestr zimowy 2026/27: 16; semestr letni 2026/27: 6. Konsultacje (z kart przedmiotów): - czwartek 8:30-10:00, środa 10:00-11:30 - poniedziałek 8:30-10:00, środa 10:00-11:30 Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Rafał Oliwa (19 przedmiotów)
2. **Osoba pytająca:** a w tym semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi prof. Oliwa w tym semestrze?”
   - **Asystent** (odpowiedz, 0,0 s): dr hab. inż. prof. PRz Rafał Oliwa prowadzi w semestrze zimowym 2026/27 16 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Technologia chemiczna (11), Inżynieria chemiczna i procesowa (3), Inżynieria farmaceutyczna (2), Inżynieria wzornictwa przemysłowego (1). Na przykład: - Inżynieria produktów nanostrukturalnych i kompozytowych - Kompozyty polimerowe - Komputerowe wspomaganie i symulacja procesów przetwórczych - Konstrukcja form wtryskowych - Materiały inżynierskie Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 19; semestr zimowy 2026/27: 16; semestr letni 2026/27: 6. Konsultacje (z kart przedmiotów): - czwartek 8:30-10:00, środa 10:00-11:30 - poniedziałek 8:30-10:00, środa 10:00-11:30 Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Rafał Oliwa (16 przedmiotów, semestr zimowy 2026/27)
3. **Osoba pytająca:** a w semestrze letnim?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi prof. Oliwa w semestrze letnim?”
   - **Asystent** (odpowiedz, 0,0 s): dr hab. inż. prof. PRz Rafał Oliwa prowadzi w semestrze letnim 2026/27 6 przedmiotów według kart przedmiotów KRK: - Materiały inżynierskie — Chemical Engineering and Technology (I st., stacjonarne) - Projektowanie wyrobów i przetwórstwa tworzyw sztucznych — Chemical Engineering and Technology (I st., stacjonarne) - Recykling tworzyw polimerowych — Chemical Engineering and Technology (I st., stacjonarne) - Seminarium dyplomowe — Technologia chemiczna (II st., stacjonarne) - Technologia form leków — Inżynieria farmaceutyczna (I st., stacjonarne) - Technologia przetwórstwa tworzyw polimerowych — Chemical Engineering and Technology (I st., stacjonarne); Technologia chemiczna (I st., stacjonarne) Łącznie w kartach: 19; semestr zimowy 2026/27: 16; semestr letni 2026/27: 6. Konsultacje (z kart przedmiotów): - czwartek 8:30-10:00, środa 10:00-11:30 - poniedziałek 8:30-10:00, środa 10:00-11:30 Ka…
   - Karty: Prowadzący: dr hab. inż. prof. PRz Rafał Oliwa (6 przedmiotów, semestr letni 2026/27)

### R2-21 ✓ — prof. Banaś: wszystkie → w tym semestrze → letni

1. **Osoba pytająca:** Jakie przedmioty prowadzi prof. Banaś?
   - **Asystent** (odpowiedz, 1,8 s): prof. dr hab. Józef Banaś prowadzi 11 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Matematyka (9), Logistyka (2). Na przykład: - Analiza matematyczna 1 - Analiza matematyczna 2 - Funkcje rzeczywiste - Matematyka I - Matematyka II Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 11; semestr zimowy 2026/27: 7; semestr letni 2026/27: 5. Konsultacje (z kart przedmiotów): - podane w harmonogramie pracy jednostki. - terminy konsultacji podane w harmonogramie pracy Katedry Analizy Nielinowej. - w terminach podanych w harmonogramie pracy jednostki. Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: prof. dr hab. Józef Banaś (11 przedmiotów)
2. **Osoba pytająca:** a w tym semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi prof. Banaś w tym semestrze?”
   - **Asystent** (odpowiedz, 0,0 s): prof. dr hab. Józef Banaś prowadzi w semestrze zimowym 2026/27 7 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Matematyka (6), Logistyka (1). Na przykład: - Analiza matematyczna 1 - Matematyka I - Matematyka wyższa po angielsku - Seminarium dyplomowe - Seminarium magisterskie Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 11; semestr zimowy 2026/27: 7; semestr letni 2026/27: 5. Konsultacje (z kart przedmiotów): - podane w harmonogramie pracy jednostki. - terminy konsultacji podane w harmonogramie pracy Katedry Analizy Nielinowej. - w terminach podanych w harmonogramie pracy jednostki. Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: prof. dr hab. Józef Banaś (7 przedmiotów, semestr zimowy 2026/27)
3. **Osoba pytająca:** a w semestrze letnim?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi prof. Banaś w semestrze letnim?”
   - **Asystent** (odpowiedz, 0,0 s): prof. dr hab. Józef Banaś prowadzi w semestrze letnim 2026/27 5 przedmiotów według kart przedmiotów KRK: - Analiza matematyczna 2 — Matematyka (I st., stacjonarne) - Funkcje rzeczywiste — Matematyka (II st., stacjonarne) - Matematyka II — Logistyka (I st., niestacjonarne) - Seminarium dyplomowe — Matematyka (I st., stacjonarne) - Seminarium magisterskie — Matematyka (II st., stacjonarne) Łącznie w kartach: 11; semestr zimowy 2026/27: 7; semestr letni 2026/27: 5. Konsultacje (z kart przedmiotów): - podane w harmonogramie pracy jednostki. - terminy konsultacji podane w harmonogramie pracy Katedry Analizy Nielinowej. - w terminach podanych w harmonogramie pracy jednostki. Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: prof. dr hab. Józef Banaś (5 przedmiotów, semestr letni 2026/27)

### R2-22 ✓ — dr Wojnarowska: wszystkie → w tym semestrze → letni

1. **Osoba pytająca:** Jakie przedmioty prowadzi dr Wojnarowska?
   - **Asystent** (odpowiedz, 4,0 s): dr inż Wiktoria Wojnarowska prowadzi 11 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Inżynieria w medycynie (11). Na przykład: - Analiza numeryczna i doświadczalna w zastosowaniach medycznych - Biomechanika narządu ruchu - Endoprotezy, implanty i sztuczne narządy - Modelowanie przepływów - Moduł wybieralny specjalistyczny Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 11; semestr zimowy 2026/27: 6; semestr letni 2026/27: 3. Konsultacje (z kart przedmiotów): - Aktualne terminy konsultacji znajdują się w systemie USOS Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr inż Wiktoria Wojnarowska (11 przedmiotów)
2. **Osoba pytająca:** a w tym semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr Wojnarowska w tym semestrze?”
   - **Asystent** (odpowiedz, 0,2 s): dr inż Wiktoria Wojnarowska prowadzi w semestrze zimowym 2026/27 6 przedmiotów według kart przedmiotów KRK: - Analiza numeryczna i doświadczalna w zastosowaniach medycznych — Inżynieria w medycynie (II st., stacjonarne) - Modelowanie przepływów — Inżynieria w medycynie (II st., stacjonarne) - Podstawy anatomii i fizjologii czowieka — Inżynieria w medycynie (I st., stacjonarne) - Podstawy biomechaniki — Inżynieria w medycynie (I st., stacjonarne) - Podstawy diagnostyki obrazowej — Inżynieria w medycynie (I st., stacjonarne) - Wprowadzenie do inżynierii medycznej — Inżynieria w medycynie (I st., stacjonarne) Łącznie w kartach: 11; semestr zimowy 2026/27: 6; semestr letni 2026/27: 3. Konsultacje (z kart przedmiotów): - Aktualne terminy konsultacji znajdują się w systemie USOS Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr inż Wiktoria Wojnarowska (6 przedmiotów, semestr zimowy 2026/27)
3. **Osoba pytająca:** a w semestrze letnim?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr Wojnarowska w semestrze letnim?”
   - **Asystent** (odpowiedz, 0,0 s): dr inż Wiktoria Wojnarowska prowadzi w semestrze letnim 2026/27 3 przedmioty według kart przedmiotów KRK: - Biomechanika narządu ruchu — Inżynieria w medycynie (II st., stacjonarne) - Endoprotezy, implanty i sztuczne narządy — Inżynieria w medycynie (I st., stacjonarne) - Moduł wybieralny specjalistyczny — Inżynieria w medycynie (II st., stacjonarne) Łącznie w kartach: 11; semestr zimowy 2026/27: 6; semestr letni 2026/27: 3. Konsultacje (z kart przedmiotów): - Aktualne terminy konsultacji znajdują się w systemie USOS Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr inż Wiktoria Wojnarowska (3 przedmiotów, semestr letni 2026/27)

### R2-23 ✓ — prof. Korkosz: wszystkie → w tym semestrze → letni

1. **Osoba pytająca:** Jakie przedmioty prowadzi prof. Korkosz?
   - **Asystent** (odpowiedz, 1,1 s): dr hab. inż. prof. PRz Mariusz Korkosz prowadzi 24 przedmioty według kart przedmiotów KRK, najwięcej na kierunkach: Elektrotechnika (23), Elektromobilność (2), Energetyka (1), Nowoczesne materiały lotnicze (1). Na przykład: - Awaryjność i diagnostyka układów elektromaszynowych - Awaryjność i eksploatacja maszyn i urządzeń elektrycznych - Awaryjność i eksploatacja systemów przetwarzania energii - Diagnostyka systemów elektromaszynowych - Diagnostyka systemów przetwarzania energii elektrycznej Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 24; semestr zimowy 2026/27: 11; semestr letni 2026/27: 12. Konsultacje (z kart przedmiotów): - https://mkosz.v.prz.edu.pl/konsultacje - konsultacje w trakcie zjazdów - środa 7.30-9.30 Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Mariusz Korkosz (24 przedmiotów)
2. **Osoba pytająca:** a w tym semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi prof. Korkosz w tym semestrze?”
   - **Asystent** (odpowiedz, 0,0 s): dr hab. inż. prof. PRz Mariusz Korkosz prowadzi w semestrze zimowym 2026/27 11 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Elektrotechnika (10), Energetyka (1), Inżynieria materiałowa (1), Elektromobilność (1). Na przykład: - Awaryjność i diagnostyka układów elektromaszynowych - Diagnostyka systemów przetwarzania energii elektrycznej - Diagnostyka układów elektromaszynowych - Eksploatacja instalacji energetycznych - Geometria i grafika inżynierska Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 24; semestr zimowy 2026/27: 11; semestr letni 2026/27: 12. Konsultacje (z kart przedmiotów): - https://mkosz.v.prz.edu.pl/konsultacje - konsultacje w trakcie zjazdów - środa 7.30-9.30 Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Mariusz Korkosz (11 przedmiotów, semestr zimowy 2026/27)
3. **Osoba pytająca:** a w semestrze letnim?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi prof. Korkosz w semestrze letnim?”
   - **Asystent** (odpowiedz, 0,0 s): dr hab. inż. prof. PRz Mariusz Korkosz prowadzi w semestrze letnim 2026/27 12 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Elektrotechnika (11), Elektromobilność (2), Nowoczesne materiały lotnicze (1). Na przykład: - Awaryjność i diagnostyka układów elektromaszynowych - Diagnostyka systemów elektromaszynowych - Eksploatacja generatorów - Maszyny elektryczne - Modelowanie układów elektroenergetycznych Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 24; semestr zimowy 2026/27: 11; semestr letni 2026/27: 12. Konsultacje (z kart przedmiotów): - https://mkosz.v.prz.edu.pl/konsultacje - konsultacje w trakcie zjazdów - środa 7.30-9.30 Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Mariusz Korkosz (12 przedmiotów, semestr letni 2026/27)

### R2-24 ✓ — dr Leśko: wszystkie → w tym semestrze → letni

1. **Osoba pytająca:** Jakie przedmioty prowadzi dr Leśko?
   - **Asystent** (odpowiedz, 1,2 s): dr inż. Marcin Leśko prowadzi 15 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Elektrotechnika (13), Elektronika i telekomunikacja (1), Inżynieria wzornictwa przemysłowego (1), Elektromobilność (1). Na przykład: - Bezpieczeństwo użytkowania urządzeń elektrycznych - Bezpieczne systemy oświetlenia - Elektroenergetyka - Inżynieria materiałowa - Komputerowe wspomaganie prac projektowych instalacji elektrycznych Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 15; semestr zimowy 2026/27: 7; semestr letni 2026/27: 4. Konsultacje (z kart przedmiotów): - https://keie.prz.edu.pl/konsultacje-dydaktyczne - https://keie.prz.edu.pl/konsultacje-dydaktyczne https://mlesko.v.prz.edu.pl/konsultacje Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr inż. Marcin Leśko (15 przedmiotów)
2. **Osoba pytająca:** a w tym semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr Leśko w tym semestrze?”
   - **Asystent** (odpowiedz, 0,0 s): dr inż. Marcin Leśko prowadzi w semestrze zimowym 2026/27 7 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Elektrotechnika (5), Inżynieria wzornictwa przemysłowego (1), Elektromobilność (1). Na przykład: - Elektroenergetyka - Komputerowe wspomaganie prac projektowych instalacji elektrycznych - Oświetlenie użytkowe - Techniki oświetlania - Techniki oświetlenia Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 15; semestr zimowy 2026/27: 7; semestr letni 2026/27: 4. Konsultacje (z kart przedmiotów): - https://keie.prz.edu.pl/konsultacje-dydaktyczne - https://keie.prz.edu.pl/konsultacje-dydaktyczne https://mlesko.v.prz.edu.pl/konsultacje Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr inż. Marcin Leśko (7 przedmiotów, semestr zimowy 2026/27)
3. **Osoba pytająca:** a w semestrze letnim?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr Leśko w semestrze letnim?”
   - **Asystent** (odpowiedz, 0,0 s): dr inż. Marcin Leśko prowadzi w semestrze letnim 2026/27 4 przedmioty według kart przedmiotów KRK: - Elektroenergetyka — Elektrotechnika (I st., niestacjonarne i stacjonarne) - Modelowanie układów świetlno-optycznych — Elektrotechnika (II st., stacjonarne i niestacjonarne) - Oświetlenie użytkowe — Elektrotechnika (I st., niestacjonarne) - Projektowanie iluminacji — Elektrotechnika (II st., stacjonarne i niestacjonarne) Łącznie w kartach: 15; semestr zimowy 2026/27: 7; semestr letni 2026/27: 4. Konsultacje (z kart przedmiotów): - https://keie.prz.edu.pl/konsultacje-dydaktyczne - https://keie.prz.edu.pl/konsultacje-dydaktyczne https://mlesko.v.prz.edu.pl/konsultacje Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr inż. Marcin Leśko (4 przedmiotów, semestr letni 2026/27)

### R3-01 ✓ — zmiana tematu po dr Paszkiewicz: plan kierunku bez nazwiska z rozmowy

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie przedmioty prowadzi dr Paszkiewicz?
   - **Asystent** (odpowiedz, 0,3 s): dr inż. Andrzej Paszkiewicz prowadzi 16 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Informatyka (11), Inżynieria i analiza danych (5), Elektronika i telekomunikacja (2), Elektrotechnika (1). Na przykład: - Administracja systemów rozproszonych - Pracownia problemowa 2 - Projektowanie systemów i sieci komputerowych - Sieci komputerowe - Zarządzanie projektami i ryzykiem Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 16; semestr zimowy 2026/27: 11; semestr letni 2026/27: 11. Konsultacje (z kart przedmiotów): - https://paszkiewicz.v.prz.edu.pl/pl/konsultacje Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr inż. Andrzej Paszkiewicz (16 przedmiotów)
2. **Osoba pytająca:** Jakie przedmioty są na 3 semestrze informatyki I stopnia?
   - **Asystent** (odpowiedz, 1,2 s): 3. semestr: 8 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 4. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (3): - Grafika komputerowa - Programowanie w języku C++ - Systemy operacyjne
   - Przyciski: „Informatyka w przedsiębiorstwie”; „Inżynieria systemów informatycznych”; „Inżynieria systemów złożonych”; „Sztuczna inteligencja”; „Studia niestacjonarne”
   - Karty: Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3

### R3-02 ✓ — zmiana tematu po dr Kowalik: plan kierunku bez nazwiska z rozmowy

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie przedmioty prowadzi dr Kowalik?
   - **Asystent** (odpowiedz, 0,5 s): dr inż. Marcin Kowalik prowadzi 9 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Inżynieria i analiza danych (5), Inżynieria w medycynie (2), Informatyka (1), Lotnictwo i kosmonautyka (1). Na przykład: - Elementy sztucznej inteligencji - Informatyka kwantowa - Uczenie maszynowe - Wprowadzenie do sztucznej inteligencji - Zastosowania sztucznej inteligencji w analizie danych medycznych Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 9; semestr zimowy 2026/27: 3; semestr letni 2026/27: 5. Konsultacje (z kart przedmiotów): - Zgodnie z informacją w USOS Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr inż. Marcin Kowalik (9 przedmiotów)
2. **Osoba pytająca:** A jakie zajęcia są na 1 semestrze na matematyce I stopnia?
   - Pytanie rozumiane jako: „Jakie zajęcia są na 1 semestrze na matematyce I stopnia?”
   - **Asystent** (odpowiedz, 1,2 s): Matematyka (I st., stacjonarne, cykl 2025/2026), 1. semestr: w planie jest 8 przedmiotów — 405 godz. zajęć i 30 ECTS. Egzaminy (3): - Analiza matematyczna I - Wstęp do algebry liniowej i geometrii analitycznej - Wstęp do logiki i teorii mnogości Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Matematyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1

### R3-03 ✓ — zmiana tematu po prof. Majka: plan kierunku bez nazwiska z rozmowy

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie przedmioty prowadzi prof. Majka?
   - **Asystent** (odpowiedz, 0,2 s): dr hab. inż. prof. PRz Andrzej Majka prowadzi 25 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Lotnictwo i kosmonautyka (18), Clean Energy (4), Technologie wodorowe (3). Na przykład: - Dynamika lotu statków powietrznych i kosmicznych - Dynamika lotu śmigłowców - Komputerowe wspomaganie projektowania samolotu - Konstrukcja i osiągi samolotu 3 - Mechanika lotu (K) Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 25; semestr zimowy 2026/27: 12; semestr letni 2026/27: 13. Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Andrzej Majka (25 przedmiotów)
2. **Osoba pytająca:** A jakie przedmioty ma na 5 semestrze kolega z lotnictwa i kosmonautyki I stopnia?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 5 semestrze mój współlokator z lotnictwa i kosmonautyki I stopnia?”
   - **Asystent** (odpowiedz, 1,5 s): 5. semestr: 2 przedmioty wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 5. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (1): - Mechanika lotu 1 Pytanie nie podaje rocznika — to plan cyklu 2024/2025; dla innego rocznika może się różnić.
   - Przyciski: „Awionika”; „Pilotaż”; „Samoloty”; „Silniki lotnicze”; „Zarządzanie ruchem lotniczym”
   - Karty: Program studiów: Lotnictwo i kosmonautyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5

### R3-04 ✓ — zmiana tematu po dr Stecko: plan kierunku bez nazwiska z rozmowy

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie przedmioty prowadzi dr Stecko?
   - **Asystent** (odpowiedz, 0,2 s): dr Justyna Stecko prowadzi 46 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Bezpieczeństwo wewnętrzne (9), Zarządzanie (8), Matematyka (2), Inżynieria i analiza danych (2). Na przykład: - Kompetencje psychospołeczne w organizacji - Zajęcia humanistyczno-społeczne: Kompetencje psychospołeczne w organizacji - Analiza i bezpieczeństwo informacji w organizacji - Bezpieczeństwo i wiarygodność informacji - Bezpieczeństwo informacji niejawnych w organizacji Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 46; semestr zimowy 2026/27: 24; semestr letni 2026/27: 23. Konsultacje (z kart przedmiotów): - Zgodnie z harmonogramem dostępnym na stronie. - Zgodnie z informacjami zawartymi w wizytówce pracownika - Zgodnie z harmonogramem dostępnym na stronie Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może …
   - Karty: Prowadzący: dr Justyna Stecko (25 przedmiotów)
2. **Osoba pytająca:** Jakie zajęcia ma na 3 semestrze znajomy z logistyki I stopnia?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 3 semestrze mój współlokator z logistyki I stopnia?”
   - **Asystent** (odpowiedz, 1,3 s): Logistyka (I st., stacjonarne, cykl 2025/2026), 3. semestr: 9 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 3. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (2): - Logistyka zaopatrzenia i produkcji - Wnioskowanie statystyczne Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Obsługa portów lotniczych”; „Systemy transportowe”; „Zarządzanie procesami logistycznymi”; „Studia niestacjonarne”
   - Karty: Program studiów: Logistyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3

### R3-05 ✓ — zmiana tematu po prof. Tyrka: plan kierunku bez nazwiska z rozmowy

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie przedmioty prowadzi prof. Tyrka?
   - **Asystent** (odpowiedz, 0,2 s): prof. dr hab. inż. Mirosław Tyrka prowadzi 18 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Biotechnologia (17), Inżynieria farmaceutyczna (2). Na przykład: - Biochemia i fizjologia roślin - Biochemia roślin - Bioinformatyka w analizie genomu - Biologia molekularna - Bioreaktory Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 18; semestr zimowy 2026/27: 14; semestr letni 2026/27: 5. Konsultacje (z kart przedmiotów): - środa 10-12 Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: prof. dr hab. inż. Mirosław Tyrka (18 przedmiotów)
2. **Osoba pytająca:** A co jest na 2 semestrze biotechnologii I stopnia?
   - Pytanie rozumiane jako: „Jakie zajęcia są na 2 semestrze biotechnologii I stopnia?”
   - **Asystent** (odpowiedz, 1,2 s): 2. semestr: 8 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 2. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (4): - Biologia komórki - Chemia ogólna i nieorganiczna - Fizyka - Matematyka
   - Przyciski: „Biochemia stosowana”; „Oczyszczanie i analiza produktów biotechnologicznych”
   - Karty: Program studiów: Biotechnologia, pierwszego stopnia, stacjonarne, 2025/2026, semestr 2

### R3-06 ✓ — zmiana tematu po prof. Gosztyła: plan kierunku bez nazwiska z rozmowy

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie przedmioty prowadzi prof. Gosztyła?
   - **Asystent** (odpowiedz, 0,2 s): prof. dr hab. inż. Marek Gosztyła prowadzi 16 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Architektura (16). Na przykład: - Historia architektury polskiej 2 - Historia urbanistyki - Inwentaryzacja architektoniczna obiektów historycznych - Ochrona dziedzictwa i konserwacja - Praca dyplomowa Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 16; semestr zimowy 2026/27: 4; semestr letni 2026/27: 11. Konsultacje (z kart przedmiotów): - poniedziałek: godz. 14.00-15.00 środa: 10.30-11.30 Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: prof. dr hab. inż. Marek Gosztyła (16 przedmiotów)
2. **Osoba pytająca:** A jakie przedmioty są na 1 semestrze architektury I stopnia?
   - Pytanie rozumiane jako: „Jakie zajęcia są na 1 semestrze architektury I stopnia?”
   - **Asystent** (odpowiedz, 1,2 s): 1. semestr: w planie jest 10 przedmiotów — 450 godz. zajęć i 31 ECTS. Egzaminy (3): - Historia architektury powszechnej - Historia urbanistyki - Projektowanie architektoniczne wstępne Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Architektura, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1

### R3-07 ✓ — zmiana tematu po prof. Korkosz: plan kierunku bez nazwiska z rozmowy

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie przedmioty prowadzi prof. Korkosz?
   - **Asystent** (odpowiedz, 0,2 s): dr hab. inż. prof. PRz Mariusz Korkosz prowadzi 24 przedmioty według kart przedmiotów KRK, najwięcej na kierunkach: Elektrotechnika (23), Elektromobilność (2), Energetyka (1), Nowoczesne materiały lotnicze (1). Na przykład: - Awaryjność i diagnostyka układów elektromaszynowych - Awaryjność i eksploatacja maszyn i urządzeń elektrycznych - Awaryjność i eksploatacja systemów przetwarzania energii - Diagnostyka systemów elektromaszynowych - Diagnostyka systemów przetwarzania energii elektrycznej Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 24; semestr zimowy 2026/27: 11; semestr letni 2026/27: 12. Konsultacje (z kart przedmiotów): - https://mkosz.v.prz.edu.pl/konsultacje - konsultacje w trakcie zjazdów - środa 7.30-9.30 Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Mariusz Korkosz (24 przedmiotów)
2. **Osoba pytająca:** Jakie zajęcia ma w tym semestrze moja siostra na 3 semestrze elektrotechniki I stopnia?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 3 semestrze moja siostra na elektrotechnice I stopnia?”
   - **Asystent** (odpowiedz, 1,3 s): 3. semestr: 8 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 3. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (3): - Inżynieria materiałowa w elektrotechnice - Metrologia elektryczna - Sygnały i układy Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Bezpieczeństwo i niezawodność systemów elektrycznych”; „Odnawialne źródła energii i technika świetlna”; „Sterowanie napędami elektrycznymi”; „Studia niestacjonarne”
   - Karty: Program studiów: Elektrotechnika, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3

### R3-08 ✓ — zmiana tematu po prof. Tupaj: plan kierunku bez nazwiska z rozmowy

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie przedmioty prowadzi prof. Tupaj?
   - **Asystent** (odpowiedz, 0,3 s): dr hab. inż. prof. PRz Mirosław Tupaj prowadzi 25 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Inteligentne systemy i technologie produkcji (15), Zarządzanie i inżynieria produkcji (10), Mechanika i budowa maszyn (7). Na przykład: - Badania nieniszczące złączy spawanych - Cieplno-chemiczne procesy obróbki materiałów - Inżynieria warstwy wierzchniej - Kontrola i badania nieniszczące - Kontrola i metody badawcze Pełna lista z kierunkami i semestrami jest w tabeli poniżej. Łącznie w kartach: 25; semestr zimowy 2026/27: 7; semestr letni 2026/27: 13. Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Mirosław Tupaj (25 przedmiotów)
2. **Osoba pytająca:** A jakie zajęcia ma na 3 semestrze kolega z ZIP na WMT I stopnia?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 3 semestrze kolega z ZIP na WMT I stopnia?”
   - **Asystent** (odpowiedz, 1,2 s): 3. semestr: w planie jest 9 przedmiotów — 360 godz. zajęć i 30 ECTS. Egzaminy (2): - Informatyka przemysłowa - Zarządzanie produkcją i usługami Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Przyciski: „Studia niestacjonarne”
   - Karty: Program studiów: Zarządzanie i inżynieria produkcji, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3

### R4-01 ✓ — Inżynieria i analiza danych: semestr 2 → korekta 1 → egzaminy → trzeci przedmiot → opłata

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 0,2 s): Inżynieria i analiza danych (II st., stacjonarne, cykl 2025/2026), 2. semestr: w planie jest 11 przedmiotów — 430 godz. zajęć i 30 ECTS. Egzaminy (3): - Język Python w analizie danych - Statystyka wielowymiarowa - Zarządzanie projektami i ryzykiem Są też przedmioty do wyboru (jeden wariant w miejsce pozycji planu). Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Inżynieria i analiza danych, drugiego stopnia, stacjonarne, 2025/2026, semestr 2
2. **Osoba pytająca:** ja jestem na 1 semestrze
   - Pytanie rozumiane jako: „Jakie mam zajęcia na 1. semestrze?”
   - **Asystent** (odpowiedz, 0,0 s): 1. semestr: w planie jest 10 przedmiotów — 420 godz. zajęć i 30 ECTS. Egzaminy (3): - Elementy algebry abstrakcyjnej i teorii liczb - Metody probabilistyczne w analizie ryzyka - Zaawansowane metody eksploracji danych Są też przedmioty do wyboru (jeden wariant w miejsce pozycji planu). Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Inżynieria i analiza danych, drugiego stopnia, stacjonarne, 2025/2026, semestr 1
3. **Osoba pytająca:** a z czego mam egzamin?
   - Pytanie rozumiane jako: „Jakie mam zajęcia na 1. semestrze — z których przedmiotów jest egzamin?”
   - **Asystent** (odpowiedz, 0,0 s): Inżynieria i analiza danych (II st., stacjonarne, cykl 2025/2026), 1. semestr — egzaminem kończą się: - Elementy algebry abstrakcyjnej i teorii liczb - Metody probabilistyczne w analizie ryzyka - Zaawansowane metody eksploracji danych Pozostałe przedmioty kończą się zaliczeniem (forma zaliczenia każdego jest w tabeli poniżej).
   - Karty: Program studiów: Inżynieria i analiza danych, drugiego stopnia, stacjonarne, 2025/2026, semestr 1
4. **Osoba pytająca:** a kto prowadzi ten trzeci przedmiot?
   - Pytanie rozumiane jako: „Kto prowadzi przedmiot „Zaawansowane metody eksploracji danych”?”
   - **Asystent** (odpowiedz, 0,0 s): Przedmiot „Zaawansowane metody eksploracji danych” (Inżynieria i analiza danych, semestr 1) — według karty przedmiotu KRK: - koordynator: dr Michał Piętal - semestr 1: mgr inż. Bartosz Kowal , termin konsultacji Terminy konsultacji dostępne na stronie: https://bkowal.v.prz.edu.pl/konsultacje
   - Karty: Karta przedmiotu: Zaawansowane metody eksploracji danych (Inżynieria i analiza danych)
5. **Osoba pytająca:** ile zapłacę jak go nie zdam i będę powtarzał?
   - Pytanie rozumiane jako: „Ile zapłacę za powtarzanie przedmiotu „Zaawansowane metody eksploracji danych”?”
   - **Asystent** (odpowiedz, 0,3 s): Opłata za powtarzanie zajęć: - „Zaawansowane metody eksploracji danych” (semestr 1): 60 godz. (wykład 20, laboratorium 25, projekt/seminarium 15) × 23 zł = 1380 zł Zasada: liczba godzin powtarzanych zajęć × stawka godzinowa [20]. Stawka dla cyklu 2025/2026: 23 zł za godzinę [4]. Wysokość indywidualnej opłaty określa dziekan [21]; opłata nie zależy od punktów ECTS.
   - Karty: Program studiów: Inżynieria i analiza danych, drugiego stopnia, stacjonarne, 2025/2026; Wyliczenie opłaty

### R4-02 ✓ — Informatyka: semestr 5 → korekta 4 → egzaminy → trzeci przedmiot → opłata

Profil USOS: Informatyka, I st., WEiI, rocznik 2024/2025.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 0,2 s): Informatyka (I st., stacjonarne, cykl 2024/2025), 5. semestr: w planie jest 11 przedmiotów — 370 godz. zajęć i 30 ECTS. Egzaminy (2): - Integrowanie aplikacji .NET z systemami baz danych - Programowanie aplikacji webowych Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5
2. **Osoba pytająca:** ja jestem na 4 semestrze
   - Pytanie rozumiane jako: „Jakie mam zajęcia na 4. semestrze?”
   - **Asystent** (odpowiedz, 0,0 s): 4. semestr: w planie jest 9 przedmiotów — 405 godz. zajęć i 30 ECTS. Egzaminy (3): - Bazy danych - Sieci komputerowe I - Sztuczna inteligencja Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 4
3. **Osoba pytająca:** a z czego mam egzamin?
   - Pytanie rozumiane jako: „Jakie mam zajęcia na 4. semestrze — z których przedmiotów jest egzamin?”
   - **Asystent** (odpowiedz, 0,0 s): Informatyka (I st., stacjonarne, cykl 2024/2025), 4. semestr — egzaminem kończą się: - Bazy danych - Sieci komputerowe I - Sztuczna inteligencja Pozostałe przedmioty kończą się zaliczeniem (forma zaliczenia każdego jest w tabeli poniżej).
   - Karty: Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 4
4. **Osoba pytająca:** a kto prowadzi ten trzeci przedmiot?
   - Pytanie rozumiane jako: „Kto prowadzi przedmiot „Sztuczna inteligencja”?”
   - **Asystent** (odpowiedz, 0,0 s): Przedmiot „Sztuczna inteligencja” (Informatyka, semestr 4) — według karty przedmiotu KRK: - koordynator: prof. dr hab. inż. Jacek Kluska - semestr 4: dr hab. inż. prof. PRz Roman Zajdel , termin konsultacji informacja na stronie KIiA: https://office.kia.prz.edu.pl - semestr 4: dr inż. Dawid Kalandyk
   - Karty: Karta przedmiotu: Sztuczna inteligencja (Informatyka)
5. **Osoba pytająca:** ile zapłacę jak go nie zdam i będę powtarzał?
   - Pytanie rozumiane jako: „Ile zapłacę za powtarzanie przedmiotu „Sztuczna inteligencja”?”
   - **Asystent** (odpowiedz, 0,3 s): Opłata za powtarzanie zajęć: - „Sztuczna inteligencja” (semestr 4): 60 godz. (wykład 30, laboratorium 15, projekt/seminarium 15) × 23 zł = 1380 zł Zasada: liczba godzin powtarzanych zajęć × stawka godzinowa [5]. Stawka dla cyklu 2024/2025: 23 zł za godzinę [4]. Wysokość indywidualnej opłaty określa dziekan [25]; opłata nie zależy od punktów ECTS.
   - Karty: Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2024/2025; Wyliczenie opłaty

### R4-03 ✓ — Logistyka: semestr 5 → korekta 4 → egzaminy → trzeci przedmiot → opłata

Profil USOS: Logistyka, I st., WZ, rocznik 2024/2025.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 0,2 s): Logistyka (I st., stacjonarne, cykl 2024/2025), 5. semestr: w planie jest 10 przedmiotów — 330 godz. zajęć i 30 ECTS. Egzaminy (3): - Opakowalnictwo - Planowanie i sterowanie w przedsiębiorstwie - Projektowanie procesów II Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Logistyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5
2. **Osoba pytająca:** ja jestem na 4 semestrze
   - Pytanie rozumiane jako: „Jakie mam zajęcia na 4. semestrze?”
   - **Asystent** (odpowiedz, 0,0 s): 4. semestr: w planie jest 10 przedmiotów — 435 godz. zajęć i 30 ECTS. Egzaminy (3): - Ekonomika transportu - Fizyka - Prognozowanie i symulacje Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Logistyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 4
3. **Osoba pytająca:** a z czego mam egzamin?
   - Pytanie rozumiane jako: „Jakie mam zajęcia na 4. semestrze — z których przedmiotów jest egzamin?”
   - **Asystent** (odpowiedz, 0,0 s): Logistyka (I st., stacjonarne, cykl 2024/2025), 4. semestr — egzaminem kończą się: - Ekonomika transportu - Fizyka - Prognozowanie i symulacje Pozostałe przedmioty kończą się zaliczeniem (forma zaliczenia każdego jest w tabeli poniżej).
   - Karty: Program studiów: Logistyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 4
4. **Osoba pytająca:** a kto prowadzi ten trzeci przedmiot?
   - Pytanie rozumiane jako: „Kto prowadzi przedmiot „Prognozowanie i symulacje”?”
   - **Asystent** (odpowiedz, 0,0 s): Przedmiot „Prognozowanie i symulacje” (Logistyka, semestr 4) — według karty przedmiotu KRK: - koordynator: dr Marek Sobolewski - semestr 4: dr Paweł Hydzik - semestr 4: dr Agata Surówka
   - Karty: Karta przedmiotu: Prognozowanie i symulacje (Logistyka)
5. **Osoba pytająca:** ile zapłacę jak go nie zdam i będę powtarzał?
   - Pytanie rozumiane jako: „Ile zapłacę za powtarzanie przedmiotu „Prognozowanie i symulacje”?”
   - **Asystent** (odpowiedz, 0,3 s): Opłata za powtarzanie zajęć: - „Prognozowanie i symulacje” (semestr 4): 60 godz. (wykład 30, laboratorium 30) × 16 zł = 960 zł Zasada: liczba godzin powtarzanych zajęć × stawka godzinowa [5]. Stawka dla cyklu 2024/2025: 16 zł za godzinę [4]. Wysokość indywidualnej opłaty określa dziekan [21]; opłata nie zależy od punktów ECTS.
   - Karty: Program studiów: Logistyka, pierwszego stopnia, stacjonarne, 2024/2025; Wyliczenie opłaty

### R4-04 ✓ — Budownictwo: semestr 5 → korekta 4 → egzaminy → trzeci przedmiot → opłata

Profil USOS: Budownictwo, I st., WBIŚiA, rocznik 2024/2025.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 0,2 s): Budownictwo (I st., stacjonarne, cykl 2024/2025), 5. semestr: w planie jest 7 przedmiotów — 420 godz. zajęć i 29 ECTS. Egzaminy (2): - Konstrukcje betonowe - Technologia robót budowlanych Są też przedmioty do wyboru (jeden wariant w miejsce pozycji planu). Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Budownictwo, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5
2. **Osoba pytająca:** ja jestem na 4 semestrze
   - Pytanie rozumiane jako: „Jakie mam zajęcia na 4. semestrze?”
   - **Asystent** (odpowiedz, 0,0 s): 4. semestr: w planie jest 7 przedmiotów — 405 godz. zajęć i 31 ECTS. Egzaminy (3): - Budownictwo ogólne - Mechanika budowli - Mechanika gruntów i fundamentowanie Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Budownictwo, pierwszego stopnia, stacjonarne, 2024/2025, semestr 4
3. **Osoba pytająca:** a z czego mam egzamin?
   - Pytanie rozumiane jako: „Jakie mam zajęcia na 4. semestrze — z których przedmiotów jest egzamin?”
   - **Asystent** (odpowiedz, 0,0 s): 4. semestr — egzaminem kończą się: - Budownictwo ogólne - Mechanika budowli - Mechanika gruntów i fundamentowanie Pozostałe przedmioty kończą się zaliczeniem (forma zaliczenia każdego jest w tabeli poniżej).
   - Karty: Program studiów: Budownictwo, pierwszego stopnia, stacjonarne, 2024/2025, semestr 4
4. **Osoba pytająca:** a kto prowadzi ten trzeci przedmiot?
   - Pytanie rozumiane jako: „Kto prowadzi przedmiot „Mechanika gruntów i fundamentowanie”?”
   - **Asystent** (odpowiedz, 0,0 s): Przedmiot „Mechanika gruntów i fundamentowanie” (Budownictwo, semestr 3) — według karty przedmiotu KRK: - koordynator: dr inż. Krzysztof Wilk - semestr 3: mgr inż. Stanisław Siwiec - semestr 4: dr inż. Grzegorz Straż
   - Karty: Karta przedmiotu: Mechanika gruntów i fundamentowanie (Budownictwo)
5. **Osoba pytająca:** ile zapłacę jak go nie zdam i będę powtarzał?
   - Pytanie rozumiane jako: „Ile zapłacę za powtarzanie przedmiotu „Mechanika gruntów i fundamentowanie”?”
   - **Asystent** (odpowiedz, 0,3 s): Opłata za powtarzanie zajęć: - „Mechanika gruntów i fundamentowanie” (semestr 3): 45 godz. (wykład 15, laboratorium 30) × 21 zł = 945 zł - „Mechanika gruntów i fundamentowanie” (semestr 4): 60 godz. (wykład 30, projekt/seminarium 30) × 21 zł = 1260 zł Zasada: liczba godzin powtarzanych zajęć × stawka godzinowa [5]. Stawka dla cyklu 2024/2025: 21 zł za godzinę [1]. Wysokość indywidualnej opłaty określa dziekan [15]; opłata nie zależy od punktów ECTS.
   - Karty: Program studiów: Budownictwo, pierwszego stopnia, stacjonarne, 2024/2025; Wyliczenie opłaty

### R4-05 ✓ — Biotechnologia: semestr 5 → korekta 4 → egzaminy → trzeci przedmiot → opłata

Profil USOS: Biotechnologia, I st., WCh, rocznik 2024/2025.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 0,2 s): Biotechnologia (I st., stacjonarne, cykl 2024/2025), 5. semestr: w planie jest 9 przedmiotów — 405 godz. zajęć i 30 ECTS. Egzaminy (2): - Biologia molekularna - Metody analizy w biochemii Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Biotechnologia, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5
2. **Osoba pytająca:** ja jestem na 4 semestrze
   - Pytanie rozumiane jako: „Jakie mam zajęcia na 4. semestrze?”
   - **Asystent** (odpowiedz, 0,0 s): 4. semestr: w planie jest 8 przedmiotów — 407 godz. zajęć i 30 ECTS. Egzaminy (4): - Biochemia - Chemia fizyczna - Chemia organiczna - Mikrobiologia przemysłowa Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Biotechnologia, pierwszego stopnia, stacjonarne, 2024/2025, semestr 4
3. **Osoba pytająca:** a z czego mam egzamin?
   - Pytanie rozumiane jako: „Jakie mam zajęcia na 4. semestrze — z których przedmiotów jest egzamin?”
   - **Asystent** (odpowiedz, 0,0 s): Biotechnologia (I st., stacjonarne, cykl 2024/2025), 4. semestr — egzaminem kończą się: - Biochemia - Chemia fizyczna - Chemia organiczna - Mikrobiologia przemysłowa Pozostałe przedmioty kończą się zaliczeniem (forma zaliczenia każdego jest w tabeli poniżej).
   - Karty: Program studiów: Biotechnologia, pierwszego stopnia, stacjonarne, 2024/2025, semestr 4
4. **Osoba pytająca:** a kto prowadzi ten trzeci przedmiot?
   - Pytanie rozumiane jako: „Kto prowadzi przedmiot „Chemia organiczna”?”
   - **Asystent** (odpowiedz, 0,0 s): Przedmiot „Chemia organiczna” (Biotechnologia, semestr 3) — według karty przedmiotu KRK: - koordynator: prof. dr hab. inż. Jacek Lubczak, prof. dr hab. inż. Iwona Zarzyka - semestr 3: dr inż. Magdalena Zaręba , termin konsultacji W terminach podanych w harmonogramie pracy jednostki. - semestr 4: dr inż. Magdalena Zaręba , termin konsultacji W terminach podanych w harmonogramie pracy jednostki.
   - Karty: Karta przedmiotu: Chemia organiczna (Biotechnologia)
5. **Osoba pytająca:** ile zapłacę jak go nie zdam i będę powtarzał?
   - Pytanie rozumiane jako: „Ile zapłacę za powtarzanie przedmiotu „Chemia organiczna”?”
   - **Asystent** (odpowiedz, 0,3 s): Opłata za powtarzanie zajęć: - „Chemia organiczna” (semestr 3): 45 godz. (wykład 30, ćwiczenia 15) × 23 zł = 1035 zł - „Chemia organiczna” (semestr 4): 75 godz. (wykład 30, ćwiczenia 15, laboratorium 30) × 23 zł = 1725 zł Zasada: liczba godzin powtarzanych zajęć × stawka godzinowa [5]. Stawka dla cyklu 2024/2025: 23 zł za godzinę [1]. Wysokość indywidualnej opłaty określa dziekan [20]; opłata nie zależy od punktów ECTS.
   - Karty: Program studiów: Biotechnologia, pierwszego stopnia, stacjonarne, 2024/2025; Wyliczenie opłaty

### R4-06 ✓ — Matematyka: semestr 5 → korekta 4 → egzaminy → trzeci przedmiot → opłata

Profil USOS: Matematyka, I st., WMiFS, rocznik 2024/2025.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 0,2 s): Matematyka (I st., stacjonarne, cykl 2024/2025), 5. semestr: w planie jest 9 przedmiotów — 345 godz. zajęć i 30 ECTS. Egzaminy (2): - Język angielski - Wykład monograficzny III Są też przedmioty do wyboru (jeden wariant w miejsce pozycji planu). Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Matematyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5
2. **Osoba pytająca:** ja jestem na 4 semestrze
   - Pytanie rozumiane jako: „Jakie mam zajęcia na 4. semestrze?”
   - **Asystent** (odpowiedz, 0,0 s): 4. semestr: w planie jest 9 przedmiotów — 420 godz. zajęć i 30 ECTS. Egzaminy (4): - Ekonomia matematyczna - Rachunek prawdopodobieństwa - Równania różniczkowe - Wstęp do teorii funkcji zespolonych Są też przedmioty do wyboru (jeden wariant w miejsce pozycji planu). Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Matematyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 4
3. **Osoba pytająca:** a z czego mam egzamin?
   - Pytanie rozumiane jako: „Jakie mam zajęcia na 4. semestrze — z których przedmiotów jest egzamin?”
   - **Asystent** (odpowiedz, 0,0 s): Matematyka (I st., stacjonarne, cykl 2024/2025), 4. semestr — egzaminem kończą się: - Ekonomia matematyczna - Rachunek prawdopodobieństwa - Równania różniczkowe - Wstęp do teorii funkcji zespolonych Pozostałe przedmioty kończą się zaliczeniem (forma zaliczenia każdego jest w tabeli poniżej).
   - Karty: Program studiów: Matematyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 4
4. **Osoba pytająca:** a kto prowadzi ten trzeci przedmiot?
   - Pytanie rozumiane jako: „Kto prowadzi przedmiot „Równania różniczkowe”?”
   - **Asystent** (odpowiedz, 4,0 s): Przedmiot 'Równania różniczkowe' na kierunku Matematyka, studia pierwszego stopnia, stacjonarne, cykl kształcenia 2024/2025, prowadzi dr Paweł Bednarz w semestrze 4. Koordynatorem przedmiotu jest dr Urszula Bednarz.
   - Karty: Karta przedmiotu: Równania różniczkowe (Matematyka)
5. **Osoba pytająca:** ile zapłacę jak go nie zdam i będę powtarzał?
   - Pytanie rozumiane jako: „Ile zapłacę za powtarzanie przedmiotu „Równania różniczkowe”?”
   - **Asystent** (odpowiedz, 7,9 s): Opłata za powtarzanie przedmiotu 'Równania różniczkowe' wynosi 1380 zł. Kwota ta jest obliczona jako iloczyn 60 godzin powtarzanych zajęć i stawki godzinowej 23 zł, ustalonej dla Wydziału Matematyki i Fizyki Stosowanej w cyklu kształcenia 2024/2025 [5]. Ostateczną decyzję o wysokości opłaty podejmuje dziekan.
   - Karty: Program studiów: Matematyka, pierwszego stopnia, stacjonarne, 2024/2025; Wyliczenie opłaty

### R4-07 ✓ — Lotnictwo i kosmonautyka: semestr 7 → korekta 6 → egzaminy → trzeci przedmiot → opłata

Profil USOS: Lotnictwo i kosmonautyka, I st., WBMiL, rocznik 2023/2024.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 0,2 s): Lotnictwo i kosmonautyka (I st., stacjonarne, cykl 2023/2024), 7. semestr: w planie jest 12 przedmiotów — 435 godz. zajęć i 30 ECTS. Egzaminy (2): - Nawigacja 3 - Pokładowe systemy sterowania Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Lotnictwo i kosmonautyka, pierwszego stopnia, stacjonarne, 2023/2024, semestr 7
2. **Osoba pytająca:** ja jestem na 6 semestrze
   - Pytanie rozumiane jako: „Jakie mam zajęcia na 6. semestrze?”
   - **Asystent** (odpowiedz, 0,0 s): 6. semestr: w planie jest 11 przedmiotów — 375 godz. zajęć i 30 ECTS. Egzaminy (4): - Język obcy - Konstrukcja i osiągi samolotu 2 - Wyposażenie pokładowe - Wyposażenie radiowe Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Lotnictwo i kosmonautyka, pierwszego stopnia, stacjonarne, 2023/2024, semestr 6
3. **Osoba pytająca:** a z czego mam egzamin?
   - Pytanie rozumiane jako: „Jakie mam zajęcia na 6. semestrze — z których przedmiotów jest egzamin?”
   - **Asystent** (odpowiedz, 0,0 s): Lotnictwo i kosmonautyka (I st., stacjonarne, cykl 2023/2024), 6. semestr — egzaminem kończą się: - Język obcy - Konstrukcja i osiągi samolotu 2 - Wyposażenie pokładowe - Wyposażenie radiowe Pozostałe przedmioty kończą się zaliczeniem (forma zaliczenia każdego jest w tabeli poniżej).
   - Karty: Program studiów: Lotnictwo i kosmonautyka, pierwszego stopnia, stacjonarne, 2023/2024, semestr 6
4. **Osoba pytająca:** a kto prowadzi ten trzeci przedmiot?
   - Pytanie rozumiane jako: „Kto prowadzi przedmiot „Wyposażenie pokładowe”?”
   - **Asystent** (odpowiedz, 0,1 s): Przedmiot „Wyposażenie pokładowe” (Lotnictwo i kosmonautyka, semestr 6) — według karty przedmiotu KRK: - koordynator: dr hab. inż. prof. PRz Grzegorz Kopecki - semestr 6: mgr inż. Łukasz Wałek
   - Karty: Karta przedmiotu: Wyposażenie pokładowe (Lotnictwo i kosmonautyka)
5. **Osoba pytająca:** ile zapłacę jak go nie zdam i będę powtarzał?
   - Pytanie rozumiane jako: „Ile zapłacę za powtarzanie przedmiotu „Wyposażenie pokładowe”?”
   - **Asystent** (odpowiedz, 0,2 s): Opłata za powtarzanie zajęć: - „Wyposażenie pokładowe [C]” (semestr 4): 45 godz. (wykład 30, laboratorium 15) × 20 zł = 900 zł - „Wyposażenie pokładowe” (semestr 6): 45 godz. (wykład 30, laboratorium 15) × 20 zł = 900 zł Zasada: liczba godzin powtarzanych zajęć × stawka godzinowa [4]. Stawka dla cyklu 2023/2024: 20 zł za godzinę [5]. Wysokość indywidualnej opłaty określa dziekan [25]; opłata nie zależy od punktów ECTS.
   - Karty: Program studiów: Lotnictwo i kosmonautyka, pierwszego stopnia, stacjonarne, 2023/2024; Wyliczenie opłaty

### R4-08 ✓ — Zarządzanie i inżynieria produkcji: semestr 3 → korekta 2 → egzaminy → trzeci przedmiot → opłata

Profil USOS: Zarządzanie i inżynieria produkcji, I st., WMT, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 0,2 s): Zarządzanie i inżynieria produkcji (I st., stacjonarne, cykl 2025/2026), 3. semestr: w planie jest 9 przedmiotów — 360 godz. zajęć i 30 ECTS. Egzaminy (2): - Informatyka przemysłowa - Zarządzanie produkcją i usługami Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Zarządzanie i inżynieria produkcji, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3
2. **Osoba pytająca:** ja jestem na 2 semestrze
   - Pytanie rozumiane jako: „Jakie mam zajęcia na 2. semestrze?”
   - **Asystent** (odpowiedz, 0,0 s): 2. semestr: w planie jest 11 przedmiotów — 375 godz. zajęć i 30 ECTS. Egzaminy (3): - Chemia procesów produkcyjnych - Matematyka stosowana - Wprowadzenie do współczesnych materiałów Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Zarządzanie i inżynieria produkcji, pierwszego stopnia, stacjonarne, 2025/2026, semestr 2
3. **Osoba pytająca:** a z czego mam egzamin?
   - Pytanie rozumiane jako: „Jakie mam zajęcia na 2. semestrze — z których przedmiotów jest egzamin?”
   - **Asystent** (odpowiedz, 0,0 s): Zarządzanie i inżynieria produkcji (I st., stacjonarne, cykl 2025/2026), 2. semestr — egzaminem kończą się: - Chemia procesów produkcyjnych - Matematyka stosowana - Wprowadzenie do współczesnych materiałów Pozostałe przedmioty kończą się zaliczeniem (forma zaliczenia każdego jest w tabeli poniżej).
   - Karty: Program studiów: Zarządzanie i inżynieria produkcji, pierwszego stopnia, stacjonarne, 2025/2026, semestr 2
4. **Osoba pytająca:** a kto prowadzi ten trzeci przedmiot?
   - Pytanie rozumiane jako: „Kto prowadzi przedmiot „Wprowadzenie do współczesnych materiałów”?”
   - **Asystent** (odpowiedz, 0,0 s): Przedmiot „Wprowadzenie do współczesnych materiałów” (Zarządzanie i inżynieria produkcji, semestr 2) — według karty przedmiotu KRK: - koordynator: dr inż. Wiesław Żelasko
   - Karty: Karta przedmiotu: Wprowadzenie do współczesnych materiałów (Zarządzanie i inżynieria produkcji)
5. **Osoba pytająca:** ile zapłacę jak go nie zdam i będę powtarzał?
   - Pytanie rozumiane jako: „Ile zapłacę za powtarzanie przedmiotu „Wprowadzenie do współczesnych materiałów”?”
   - **Asystent** (odpowiedz, 0,3 s): Opłata za powtarzanie zajęć: - „Wprowadzenie do współczesnych materiałów” (semestr 2): 30 godz. (wykład 15, laboratorium 15) × 23 zł = 690 zł Zasada: liczba godzin powtarzanych zajęć × stawka godzinowa [5]. Stawka dla cyklu 2025/2026: 23 zł za godzinę [4]. Wysokość indywidualnej opłaty określa dziekan [16]; opłata nie zależy od punktów ECTS.
   - Karty: Program studiów: Zarządzanie i inżynieria produkcji, pierwszego stopnia, stacjonarne, 2025/2026; Wyliczenie opłaty

### R4-09 ✓ — Elektrotechnika: semestr 3 → korekta 2 → egzaminy → trzeci przedmiot → opłata

Profil USOS: Elektrotechnika, I st., WEiI, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 0,2 s): Elektrotechnika (I st., stacjonarne, cykl 2025/2026), 3. semestr: 8 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 3. Wybierz specjalność przyciskiem poniżej albo ustaw ją na stałe w „Twoje studia”. Egzaminy (3): - Inżynieria materiałowa w elektrotechnice - Metrologia elektryczna - Sygnały i układy
   - Przyciski: „Bezpieczeństwo i niezawodność systemów elektrycznych”; „Odnawialne źródła energii i technika świetlna”; „Sterowanie napędami elektrycznymi”
   - Karty: Program studiów: Elektrotechnika, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3
2. **Osoba pytająca:** ja jestem na 2 semestrze
   - Pytanie rozumiane jako: „Jakie mam zajęcia na 2. semestrze?”
   - **Asystent** (odpowiedz, 0,0 s): 2. semestr: 9 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 3. Wybierz specjalność przyciskiem poniżej albo ustaw ją na stałe w „Twoje studia”. Egzaminy (3): - Fizyczne podstawy techniki II - Matematyka II - Teoria obwodów
   - Przyciski: „Bezpieczeństwo i niezawodność systemów elektrycznych”; „Odnawialne źródła energii i technika świetlna”; „Sterowanie napędami elektrycznymi”
   - Karty: Program studiów: Elektrotechnika, pierwszego stopnia, stacjonarne, 2025/2026, semestr 2
3. **Osoba pytająca:** a z czego mam egzamin?
   - Pytanie rozumiane jako: „Jakie mam zajęcia na 2. semestrze — z których przedmiotów jest egzamin?”
   - **Asystent** (odpowiedz, 0,0 s): Elektrotechnika (I st., stacjonarne, cykl 2025/2026), 2. semestr — egzaminem kończą się: - Fizyczne podstawy techniki II - Matematyka II - Teoria obwodów Pozostałe przedmioty kończą się zaliczeniem (forma zaliczenia każdego jest w tabeli poniżej).
   - Przyciski: „Bezpieczeństwo i niezawodność systemów elektrycznych”; „Odnawialne źródła energii i technika świetlna”; „Sterowanie napędami elektrycznymi”
   - Karty: Program studiów: Elektrotechnika, pierwszego stopnia, stacjonarne, 2025/2026, semestr 2
4. **Osoba pytająca:** a kto prowadzi ten trzeci przedmiot?
   - Pytanie rozumiane jako: „Kto prowadzi przedmiot „Teoria obwodów”?”
   - **Asystent** (odpowiedz, 0,0 s): Przedmiot „Teoria obwodów” (Elektrotechnika, semestr 2) — według karty przedmiotu KRK: - koordynator: dr hab. inż. prof. PRz Marek Gołębiowski, dr inż. Mariusz Trojnar - semestr 2: dr hab. inż. prof. PRz Grzegorz Karnas , termin konsultacji podany na stronie: http://pei.prz.edu.pl/plan_zajec_semestr.php - semestr 2: dr inż. Kamil Filik , termin konsultacji https://keipi.prz.edu.pl/terminy-kosultacji
   - Karty: Karta przedmiotu: Teoria obwodów (Elektrotechnika)
5. **Osoba pytająca:** ile zapłacę jak go nie zdam i będę powtarzał?
   - Pytanie rozumiane jako: „Ile zapłacę za powtarzanie przedmiotu „Teoria obwodów”?”
   - **Asystent** (odpowiedz, 0,3 s): Opłata za powtarzanie zajęć: - „Teoria obwodów” (semestr 2): 60 godz. (wykład 30, ćwiczenia 15, laboratorium 15) × 23 zł = 1380 zł Zasada: liczba godzin powtarzanych zajęć × stawka godzinowa [5]. Stawka dla cyklu 2025/2026: 23 zł za godzinę [1]. Wysokość indywidualnej opłaty określa dziekan [16]; opłata nie zależy od punktów ECTS.
   - Karty: Program studiów: Elektrotechnika, pierwszego stopnia, stacjonarne, 2025/2026; Wyliczenie opłaty

### R4-10 ✓ — Zarządzanie: semestr 3 → korekta 2 → egzaminy → trzeci przedmiot → opłata

Profil USOS: Zarządzanie, I st., WZ, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 0,2 s): Zarządzanie (I st., stacjonarne, cykl 2025/2026), 3. semestr: 10 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 5. Wybierz specjalność przyciskiem poniżej albo ustaw ją na stałe w „Twoje studia”. Egzaminy (3): - Badania marketingowe - Rachunkowość finansowa - Zarządzanie zasobami ludzkimi
   - Przyciski: „E-commerce i handel międzynarodowy”; „Kierownik projektu”; „Nowoczesny marketing”; „Zarządzanie finansami”; „Zrównoważone zarządzanie organizacją”
   - Karty: Program studiów: Zarządzanie, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3
2. **Osoba pytająca:** ja jestem na 2 semestrze
   - Pytanie rozumiane jako: „Jakie mam zajęcia na 2. semestrze?”
   - **Asystent** (odpowiedz, 0,0 s): 2. semestr: 10 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 5. Wybierz specjalność przyciskiem poniżej albo ustaw ją na stałe w „Twoje studia”. Egzaminy (4): - Finanse - Marketing - Podstawy prawa prywatnego - Statystyka opisowa
   - Przyciski: „E-commerce i handel międzynarodowy”; „Kierownik projektu”; „Nowoczesny marketing”; „Zarządzanie finansami”; „Zrównoważone zarządzanie organizacją”
   - Karty: Program studiów: Zarządzanie, pierwszego stopnia, stacjonarne, 2025/2026, semestr 2
3. **Osoba pytająca:** a z czego mam egzamin?
   - Pytanie rozumiane jako: „Jakie mam zajęcia na 2. semestrze — z których przedmiotów jest egzamin?”
   - **Asystent** (odpowiedz, 0,0 s): Zarządzanie (I st., stacjonarne, cykl 2025/2026), 2. semestr — egzaminem kończą się: - Finanse - Marketing - Podstawy prawa prywatnego - Statystyka opisowa Pozostałe przedmioty kończą się zaliczeniem (forma zaliczenia każdego jest w tabeli poniżej).
   - Przyciski: „E-commerce i handel międzynarodowy”; „Kierownik projektu”; „Nowoczesny marketing”; „Zarządzanie finansami”; „Zrównoważone zarządzanie organizacją”
   - Karty: Program studiów: Zarządzanie, pierwszego stopnia, stacjonarne, 2025/2026, semestr 2
4. **Osoba pytająca:** a kto prowadzi ten trzeci przedmiot?
   - Pytanie rozumiane jako: „Kto prowadzi przedmiot „Podstawy prawa prywatnego”?”
   - **Asystent** (odpowiedz, 0,0 s): Przedmiot „Podstawy prawa prywatnego” (Zarządzanie, semestr 2) — według karty przedmiotu KRK: - koordynator: dr Małgorzata Polinceusz
   - Karty: Karta przedmiotu: Podstawy prawa prywatnego (Zarządzanie)
5. **Osoba pytająca:** ile zapłacę jak go nie zdam i będę powtarzał?
   - Pytanie rozumiane jako: „Ile zapłacę za powtarzanie przedmiotu „Podstawy prawa prywatnego”?”
   - **Asystent** (odpowiedz, 0,3 s): Opłata za powtarzanie zajęć: - „Podstawy prawa prywatnego” (semestr 2): 30 godz. (wykład 15, ćwiczenia 15) × 16 zł = 480 zł Zasada: liczba godzin powtarzanych zajęć × stawka godzinowa [5]. Stawka dla cyklu 2025/2026: 16 zł za godzinę [4]. Wysokość indywidualnej opłaty określa dziekan [15]; opłata nie zależy od punktów ECTS.
   - Karty: Program studiów: Zarządzanie, pierwszego stopnia, stacjonarne, 2025/2026; Wyliczenie opłaty

### R5-01 ✓ — inna osoba / inny kierunek: Mechanika i budowa maszyn — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma w tym semestrze mój współlokator z mechaniki i budowy maszyn 2 semestr studia magisterskie?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 2 semestrze mój współlokator z mechaniki i budowy maszyn studia magisterskie?”
   - **Asystent** (dopytanie, 1,4 s): Kierunek „Mechanika i budowa maszyn” jest prowadzony na dwóch wydziałach: WBMiL (Rzeszów) i WMT (Stalowa Wola), a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „WBMiL (Rzeszów), II stopień, stacjonarne”; „WBMiL (Rzeszów), II stopień, niestacjonarne”; „WMT (Stalowa Wola), II stopień, stacjonarne”; „WMT (Stalowa Wola), II stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: WBMiL (Rzeszów), II stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): 2. semestr: 3 przedmioty wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 8. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Badania i rozwój w gospodarce”; „Komputerowo wspomagane wytwarzanie”; „Napędy mechaniczne”; „Pojazdy samochodowe - Badania i eksploatacja pojazdów samochodowych”; „Pojazdy samochodowe - Zaawansowane napędy pojazdów samochodowych”; „Programowanie i automatyzacja obróbki - Systemy CAD/CAM w zastosowaniach”; „Programowanie i automatyzacja obróbki - Zaawansowane programowanie obrabiarek CNC”; „Programowanie i automatyzacja obróbki - Zaawansowane programowanie pomiarów współrzędnościowych”
   - Karty: Program studiów: Mechanika i budowa maszyn, drugiego stopnia, stacjonarne, 2025/2026, semestr 2
3. **Osoba pytająca:** a na 3 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 3. semestrze mój współlokator z mechaniki i budowy maszyn studia magisterskie (kierunek Mechanika i budowa maszyn, WBMiL, studia drugiego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 0,0 s): Mechanika i budowa maszyn (II st., stacjonarne, cykl 2025/2026), 3. semestr: 2 przedmioty wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 8. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Badania i rozwój w gospodarce”; „Komputerowo wspomagane wytwarzanie”; „Napędy mechaniczne”; „Pojazdy samochodowe - Badania i eksploatacja pojazdów samochodowych”; „Pojazdy samochodowe - Zaawansowane napędy pojazdów samochodowych”; „Programowanie i automatyzacja obróbki - Systemy CAD/CAM w zastosowaniach”; „Programowanie i automatyzacja obróbki - Zaawansowane programowanie obrabiarek CNC”; „Programowanie i automatyzacja obróbki - Zaawansowane programowanie pomiarów współrzędnościowych”
   - Karty: Program studiów: Mechanika i budowa maszyn, drugiego stopnia, stacjonarne, 2025/2026, semestr 3

### R5-02 ✓ — inna osoba / inny kierunek: Mechanika i budowa maszyn — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** jakie zajęcia ma współlokator z mechaniki i budowy maszyn 2 semestr studia magisterskie
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 2 semestrze mój współlokator z mechaniki i budowy maszyn II stopnia?”
   - **Asystent** (dopytanie, 1,4 s): Kierunek „Mechanika i budowa maszyn” jest prowadzony na dwóch wydziałach: WBMiL (Rzeszów) i WMT (Stalowa Wola), a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „WBMiL (Rzeszów), II stopień, stacjonarne”; „WBMiL (Rzeszów), II stopień, niestacjonarne”; „WMT (Stalowa Wola), II stopień, stacjonarne”; „WMT (Stalowa Wola), II stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: WMT (Stalowa Wola), II stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): 2. semestr: 4 przedmioty wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 2. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Informatyczne wspomaganie procesów wytwarzania”; „Robotyzacja i organizacja procesów wytwarzania”
   - Karty: Program studiów: Mechanika i budowa maszyn, drugiego stopnia, stacjonarne, 2025/2026, semestr 2
3. **Osoba pytająca:** a na 3 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 3. semestrze mój współlokator z mechaniki i budowy maszyn II stopnia (kierunek Mechanika i budowa maszyn, WMT, studia drugiego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 0,0 s): Mechanika i budowa maszyn (II st., stacjonarne, cykl 2025/2026), 3. semestr: 4 przedmioty wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 2. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Informatyczne wspomaganie procesów wytwarzania”; „Robotyzacja i organizacja procesów wytwarzania”
   - Karty: Program studiów: Mechanika i budowa maszyn, drugiego stopnia, stacjonarne, 2025/2026, semestr 3

### R5-03 ✓ — inna osoba / inny kierunek: Budownictwo — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** jakie zajęcia są na budownictwie na 2 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia są na 2 semestrze budownictwa?”
   - **Asystent** (dopytanie, 1,1 s): Kierunek „Budownictwo” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „I stopień, niestacjonarne”; „II stopień, stacjonarne”; „II stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): 2. semestr: w planie jest 8 przedmiotów — 410 godz. zajęć i 30 ECTS. Egzaminy (4): - Fizyka - Geodezja - Matematyka - Mechanika teoretyczna Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Budownictwo, pierwszego stopnia, stacjonarne, 2025/2026, semestr 2
3. **Osoba pytająca:** a na 3 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia są na 3. semestrze budownictwa (kierunek Budownictwo, studia pierwszego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 0,0 s): Budownictwo (I st., stacjonarne, cykl 2025/2026), 3. semestr: w planie jest 6 przedmiotów — 390 godz. zajęć i 30 ECTS. Egzaminy (1): - Wytrzymałość materiałów Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Budownictwo, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3

### R5-04 ✓ — inna osoba / inny kierunek: Informatyka — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma w tym semestrze moja siostra na informatyce?
   - **Asystent** (dopytanie, 1,2 s): Kierunek „Informatyka” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „I stopień, niestacjonarne”; „II stopień, stacjonarne”; „II stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: II stopień, stacjonarne]
   - **Asystent** (dopytanie, 0,0 s): Na którym semestrze jest ta osoba? Kierunek „Informatyka” (II stopień, stacjonarne) ma 3 semestrów, a każdy ma inny plan zajęć.
   - Przyciski: „1. semestr”; „2. semestr”; „3. semestr”
3. **Osoba pytająca:** [przycisk: 1. semestr]
   - **Asystent** (odpowiedz, 0,0 s): 1. semestr: 1 przedmiot wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 3. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Cyberbezpieczeństwo i technologie chmurowe”; „Inżynieria inteligentnych systemów informatycznych”; „Systemy i sieci komputerowe”
   - Karty: Program studiów: Informatyka, drugiego stopnia, stacjonarne, 2025/2026, semestr 1
4. **Osoba pytająca:** a na 2 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 2. semestrze moja siostra na informatyce (kierunek Informatyka, studia drugiego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 0,0 s): Informatyka (II st., stacjonarne, cykl 2025/2026), 2. semestr: 3 przedmioty wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 3. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Cyberbezpieczeństwo i technologie chmurowe”; „Inżynieria inteligentnych systemów informatycznych”; „Systemy i sieci komputerowe”
   - Karty: Program studiów: Informatyka, drugiego stopnia, stacjonarne, 2025/2026, semestr 2

### R5-05 ✓ — inna osoba / inny kierunek: Zarządzanie i inżynieria produkcji — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 3 semestrze kolega z ZIP I stopnia?
   - **Asystent** (dopytanie, 1,2 s): Kierunek „Zarządzanie i inżynieria produkcji” jest prowadzony na dwóch wydziałach: WBMiL (Rzeszów) i WMT (Stalowa Wola), a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „WBMiL (Rzeszów), I stopień, stacjonarne”; „WBMiL (Rzeszów), I stopień, niestacjonarne”; „WMT (Stalowa Wola), I stopień, stacjonarne”; „WMT (Stalowa Wola), I stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: WMT (Stalowa Wola), I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): 3. semestr: w planie jest 9 przedmiotów — 360 godz. zajęć i 30 ECTS. Egzaminy (2): - Informatyka przemysłowa - Zarządzanie produkcją i usługami Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Zarządzanie i inżynieria produkcji, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3
3. **Osoba pytająca:** a na 4 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 4. semestrze kolega z ZIP I stopnia (kierunek Zarządzanie i inżynieria produkcji, WMT, studia pierwszego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 0,0 s): Zarządzanie i inżynieria produkcji (I st., stacjonarne, cykl 2025/2026), 4. semestr: w planie jest 7 przedmiotów — 360 godz. zajęć i 30 ECTS. Egzaminy (3): - Badania operacyjne - Rachunek prawdopodobieństwa, statystyka i analiza danych - Technologie automatyzacji i robotyzacji Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Zarządzanie i inżynieria produkcji, pierwszego stopnia, stacjonarne, 2025/2026, semestr 4

### R5-06 ✓ — inna osoba / inny kierunek: Zarządzanie i inżynieria produkcji — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 3 semestrze kolega z ZIP I stopnia?
   - **Asystent** (dopytanie, 0,2 s): Kierunek „Zarządzanie i inżynieria produkcji” jest prowadzony na dwóch wydziałach: WBMiL (Rzeszów) i WMT (Stalowa Wola), a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „WBMiL (Rzeszów), I stopień, stacjonarne”; „WBMiL (Rzeszów), I stopień, niestacjonarne”; „WMT (Stalowa Wola), I stopień, stacjonarne”; „WMT (Stalowa Wola), I stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: WBMiL (Rzeszów), I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): 3. semestr: 10 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 3. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (3): - Informatyka - Statystyka matematyczna i rachunek prawdopodobieństwa - Wytrzymałość materiałów Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Informatyka w zarządzaniu przedsiębiorstwem”; „Systemy zapewnienia jakości produkcji”; „Zarządzanie systemami produkcyjnymi”
   - Karty: Program studiów: Zarządzanie i inżynieria produkcji, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3
3. **Osoba pytająca:** a na 4 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 4. semestrze kolega z ZIP I stopnia (kierunek Zarządzanie i inżynieria produkcji, WBMiL, studia pierwszego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 0,0 s): Zarządzanie i inżynieria produkcji (I st., stacjonarne, cykl 2025/2026), 4. semestr: 11 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 3. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (3): - Badania operacyjne - Inżynieria wytwarzania: Technologia maszyn - Projektowanie inżynierskie Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Informatyka w zarządzaniu przedsiębiorstwem”; „Systemy zapewnienia jakości produkcji”; „Zarządzanie systemami produkcyjnymi”
   - Karty: Program studiów: Zarządzanie i inżynieria produkcji, pierwszego stopnia, stacjonarne, 2025/2026, semestr 4

### R5-07 ✓ — inna osoba / inny kierunek: Logistyka — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie przedmioty ma na 2 semestrze moja koleżanka z logistyki?
   - **Asystent** (dopytanie, 1,2 s): Kierunek „Logistyka” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „I stopień, niestacjonarne”; „II stopień, stacjonarne”; „II stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): 2. semestr: 10 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 3. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (3): - Inżynieria systemów i analiza systemowa - Matematyka II - Towaroznawstwo Pytanie nie podaje rocznika — to plan cyklu 2026/2027; dla innego rocznika może się różnić.
   - Przyciski: „Obsługa portów lotniczych”; „Systemy transportowe”; „Zarządzanie procesami logistycznymi”
   - Karty: Program studiów: Logistyka, pierwszego stopnia, stacjonarne, 2026/2027, semestr 2
3. **Osoba pytająca:** a na 3 semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty ma na 3. semestrze moja koleżanka z logistyki (kierunek Logistyka, studia pierwszego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 0,0 s): Logistyka (I st., stacjonarne, cykl 2025/2026), 3. semestr: 9 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 3. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (2): - Logistyka zaopatrzenia i produkcji - Wnioskowanie statystyczne Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Obsługa portów lotniczych”; „Systemy transportowe”; „Zarządzanie procesami logistycznymi”
   - Karty: Program studiów: Logistyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3

### R5-08 ✓ — inna osoba / inny kierunek: Zarządzanie — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Co ma na 4 semestrze mój brat na zarządzaniu?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 4 semestrze mój brat na zarządzaniu?”
   - **Asystent** (dopytanie, 1,2 s): Kierunek „Zarządzanie” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „I stopień, niestacjonarne”; „II stopień, stacjonarne”; „II stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): 4. semestr: 6 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 5. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (1): - Ekonometria Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „E-commerce i handel międzynarodowy”; „Kierownik projektu”; „Nowoczesny marketing”; „Zarządzanie finansami”; „Zrównoważone zarządzanie organizacją”
   - Karty: Program studiów: Zarządzanie, pierwszego stopnia, stacjonarne, 2025/2026, semestr 4
3. **Osoba pytająca:** a na 5 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 5. semestrze mój brat na zarządzaniu (kierunek Zarządzanie, studia pierwszego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 0,0 s): Zarządzanie (I st., stacjonarne, cykl 2024/2025), 5. semestr: 7 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 5. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (2): - Analiza ekonomiczno-finansowa - Język obcy Pytanie nie podaje rocznika — to plan cyklu 2024/2025; dla innego rocznika może się różnić.
   - Przyciski: „E-commerce i handel międzynarodowy”; „Kierownik projektu”; „Nowoczesny marketing”; „Zarządzanie finansami”; „Zrównoważone zarządzanie organizacją”
   - Karty: Program studiów: Zarządzanie, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5

### R5-09 ✓ — inna osoba / inny kierunek: Biotechnologia — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 3 semestrze znajoma z biotechnologii?
   - **Asystent** (dopytanie, 1,2 s): Kierunek „Biotechnologia” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „II stopień, stacjonarne”; „II stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): 3. semestr: 10 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 2. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (4): - Biochemia - Chemia fizyczna - Chemia organiczna - Mikrobiologia ogólna Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Biochemia stosowana”; „Oczyszczanie i analiza produktów biotechnologicznych”
   - Karty: Program studiów: Biotechnologia, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3
3. **Osoba pytająca:** a na 4 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 4. semestrze znajoma z biotechnologii (kierunek Biotechnologia, studia pierwszego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 0,0 s): Biotechnologia (I st., stacjonarne, cykl 2025/2026), 4. semestr: 8 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 2. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (4): - Biochemia - Chemia fizyczna - Chemia organiczna - Mikrobiologia przemysłowa Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Biochemia stosowana”; „Oczyszczanie i analiza produktów biotechnologicznych”
   - Karty: Program studiów: Biotechnologia, pierwszego stopnia, stacjonarne, 2025/2026, semestr 4

### R5-10 ✓ — inna osoba / inny kierunek: Technologia chemiczna — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma w tym semestrze mój chłopak na technologii chemicznej?
   - **Asystent** (dopytanie, 1,3 s): Kierunek „Technologia chemiczna” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „II stopień, stacjonarne”; „II stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: II stopień, stacjonarne]
   - **Asystent** (dopytanie, 0,0 s): Na którym semestrze jest ta osoba? Kierunek „Technologia chemiczna” (II stopień, stacjonarne) ma 3 semestrów, a każdy ma inny plan zajęć.
   - Przyciski: „1. semestr”; „2. semestr”; „3. semestr”
3. **Osoba pytająca:** [przycisk: 2. semestr]
   - **Asystent** (odpowiedz, 0,0 s): 2. semestr: na tym semestrze wszystkie przedmioty zależą od specjalności. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Analiza chemiczna w przemyśle i środowisku”; „Inżynieria materiałów polimerowych”; „Inżynieria produktu i procesów proekologicznych”; „Technologia organiczna i tworzywa sztuczne”; „Technologia produktów leczniczych”
   - Karty: Program studiów: Technologia chemiczna, drugiego stopnia, stacjonarne, 2025/2026, semestr 2
4. **Osoba pytająca:** a na 3 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 3. semestrze mój chłopak na technologii chemicznej (kierunek Technologia chemiczna, studia drugiego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 0,0 s): Technologia chemiczna (II st., stacjonarne, cykl 2025/2026), 3. semestr: 3 przedmioty wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 5. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Analiza chemiczna w przemyśle i środowisku”; „Inżynieria materiałów polimerowych”; „Inżynieria produktu i procesów proekologicznych”; „Technologia organiczna i tworzywa sztuczne”; „Technologia produktów leczniczych”
   - Karty: Program studiów: Technologia chemiczna, drugiego stopnia, stacjonarne, 2025/2026, semestr 3

### R5-11 ✓ — inna osoba / inny kierunek: Automatyka i robotyka — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 1 semestrze mój znajomy z automatyki i robotyki?
   - **Asystent** (dopytanie, 1,3 s): Kierunek „Automatyka i robotyka” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „II stopień, stacjonarne”
2. **Osoba pytająca:** [przycisk: II stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): 1. semestr: w planie jest 8 przedmiotów — 255 godz. zajęć i 30 ECTS. Egzaminy (3): - Metody matematyczne automatyki i robotyki - Systemy wbudowane i wieloagentowe - Wyzwania technologiczne i etyczne Przemysłu 4.0 Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Automatyka i robotyka, drugiego stopnia, stacjonarne, 2025/2026, semestr 1
3. **Osoba pytająca:** a na 2 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 2. semestrze mój znajomy z automatyki i robotyki (kierunek Automatyka i robotyka, studia drugiego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 0,0 s): Automatyka i robotyka (II st., stacjonarne, cykl 2025/2026), 2. semestr: w planie jest 10 przedmiotów — 355 godz. zajęć i 30 ECTS. Egzaminy (4): - Moduł wybierany 1 - Moduł wybierany 2 - Systemy informatyki przemysłowej - Teoria sterowania Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Automatyka i robotyka, drugiego stopnia, stacjonarne, 2025/2026, semestr 2

### R5-12 ✓ — inna osoba / inny kierunek: Elektronika i telekomunikacja — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 5 semestrze kolega z elektroniki i telekomunikacji?
   - **Asystent** (dopytanie, 1,3 s): Kierunek „Elektronika i telekomunikacja” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „II stopień, stacjonarne”
2. **Osoba pytająca:** [przycisk: I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): 5. semestr: 9 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 3. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (2): - Podstawy techniki mikroprocesorowej - Systemy i sieci telekomunikacyjne Pytanie nie podaje rocznika — to plan cyklu 2024/2025; dla innego rocznika może się różnić.
   - Przyciski: „Elektroniczne systemy pomiarowe i diagnostyczne”; „Telekomunikacja”; „Urządzenia elektroniczne”
   - Karty: Program studiów: Elektronika i telekomunikacja, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5
3. **Osoba pytająca:** a na 6 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 6. semestrze kolega z elektroniki i telekomunikacji (kierunek Elektronika i telekomunikacja, studia pierwszego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 0,0 s): Elektronika i telekomunikacja (I st., stacjonarne, cykl 2024/2025), 6. semestr: 4 przedmioty wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 3. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (1): - Konstrukcja i technologia urządzeń elektronicznych Pytanie nie podaje rocznika — to plan cyklu 2024/2025; dla innego rocznika może się różnić.
   - Przyciski: „Elektroniczne systemy pomiarowe i diagnostyczne”; „Telekomunikacja”; „Urządzenia elektroniczne”
   - Karty: Program studiów: Elektronika i telekomunikacja, pierwszego stopnia, stacjonarne, 2024/2025, semestr 6

### R5-13 ✓ — inna osoba / inny kierunek: Elektrotechnika — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Co ma na 2 semestrze koleżanka na elektrotechnice?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 2 semestrze moja koleżanka na elektrotechnice?”
   - **Asystent** (dopytanie, 1,2 s): Kierunek „Elektrotechnika” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „I stopień, niestacjonarne”; „II stopień, stacjonarne”; „II stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: II stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): 2. semestr: 2 przedmioty wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 3. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Bezpieczeństwo i niezawodność systemów elektrycznych”; „Odnawialne źródła energii i technika świetlna”; „Sterowanie napędami elektrycznymi”
   - Karty: Program studiów: Elektrotechnika, drugiego stopnia, stacjonarne, 2025/2026, semestr 2
3. **Osoba pytająca:** a na 3 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 3. semestrze moja koleżanka na elektrotechnice (kierunek Elektrotechnika, studia drugiego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 0,0 s): Elektrotechnika (II st., stacjonarne, cykl 2025/2026), 3. semestr: 4 przedmioty wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 3. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Bezpieczeństwo i niezawodność systemów elektrycznych”; „Odnawialne źródła energii i technika świetlna”; „Sterowanie napędami elektrycznymi”
   - Karty: Program studiów: Elektrotechnika, drugiego stopnia, stacjonarne, 2025/2026, semestr 3

### R5-14 ✓ — inna osoba / inny kierunek: Architektura — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma moja dziewczyna na architekturze na 3 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma moja dziewczyna na 3 semestrze architektury?”
   - **Asystent** (dopytanie, 1,2 s): Kierunek „Architektura” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „II stopień, stacjonarne”
2. **Osoba pytająca:** [przycisk: I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): 3. semestr: w planie jest 10 przedmiotów — 450 godz. zajęć i 29 ECTS. Egzaminy (3): - Historia architektury polskiej 1 - Projektowanie architektoniczne - zabudowa mieszkaniowa 1 - Projektowanie urbanistyczne 1 Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Architektura, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3
3. **Osoba pytająca:** a na 4 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma moja dziewczyna na 4. semestrze architektury (kierunek Architektura, studia pierwszego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 0,0 s): Architektura (I st., stacjonarne, cykl 2025/2026), 4. semestr: w planie jest 12 przedmiotów — 420 godz. zajęć i 31 ECTS. Egzaminy (2): - Historia architektury polskiej 2 - Projektowanie osadnictwa wiejskiego Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Architektura, pierwszego stopnia, stacjonarne, 2025/2026, semestr 4

### R5-15 ✓ — inna osoba / inny kierunek: Inżynieria środowiska — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma w tym semestrze kuzyn na inżynierii środowiska?
   - **Asystent** (dopytanie, 1,3 s): Kierunek „Inżynieria środowiska” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „I stopień, niestacjonarne”; „II stopień, stacjonarne”; „II stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: I stopień, stacjonarne]
   - **Asystent** (dopytanie, 0,0 s): Na którym semestrze jest ta osoba? Kierunek „Inżynieria środowiska” (I stopień, stacjonarne) ma 7 semestrów, a każdy ma inny plan zajęć.
   - Przyciski: „1. semestr”; „2. semestr”; „3. semestr”; „4. semestr”; „5. semestr”; „6. semestr”; „7. semestr”
3. **Osoba pytająca:** [przycisk: 3. semestr]
   - **Asystent** (odpowiedz, 0,0 s): 3. semestr: w planie jest 8 przedmiotów — 390 godz. zajęć i 30 ECTS. Egzaminy (3): - Mechanika i wytrzymałość materiałów - Mechanika płynów - Podstawy termodynamiki technicznej Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Inżynieria środowiska, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3
4. **Osoba pytająca:** a na 4 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 4. semestrze kuzyn na inżynierii środowiska (kierunek Inżynieria środowiska, studia pierwszego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 0,0 s): Inżynieria środowiska (I st., stacjonarne, cykl 2025/2026), 4. semestr: w planie jest 8 przedmiotów — 405 godz. zajęć i 30 ECTS. Egzaminy (2): - Gospodarka odpadami - Technologia i urządzenia do uzdatniania wody II Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Inżynieria środowiska, pierwszego stopnia, stacjonarne, 2025/2026, semestr 4

### R5-16 ✓ — inna osoba / inny kierunek: Geodezja i planowanie przestrzenne — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 1 semestrze ktoś z geodezji?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 1 semestrze mój współlokator z geodezji?”
   - **Asystent** (dopytanie, 1,3 s): Kierunek „Geodezja i planowanie przestrzenne” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „I stopień, niestacjonarne”; „II stopień, stacjonarne”; „II stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: II stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): 1. semestr: w planie jest 9 przedmiotów — 425 godz. zajęć i 31 ECTS. Egzaminy (2): - Współczesne problemy planowania przestrzennego, regionalnego i urbanistyki - Zaawansowane analizy statystyczne, ocena ryzyka i niezawodności Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Geodezja i planowanie przestrzenne, drugiego stopnia, stacjonarne, 2025/2026, semestr 1
3. **Osoba pytająca:** a na 2 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 2. semestrze mój współlokator z geodezji (kierunek Geodezja i planowanie przestrzenne, studia drugiego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 0,0 s): Geodezja i planowanie przestrzenne (II st., stacjonarne, cykl 2025/2026), 2. semestr: w planie jest 8 przedmiotów — 415 godz. zajęć i 29 ECTS. Egzaminy (2): - Zaawansowane metody opracowywania obserwacji geodezyjnych - Zaawansowane planowanie przestrzenne i projektowanie urbanistyczne Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Geodezja i planowanie przestrzenne, drugiego stopnia, stacjonarne, 2025/2026, semestr 2

### R5-17 ✓ — inna osoba / inny kierunek: Lotnictwo i kosmonautyka — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 3 semestrze kolega z lotnictwa i kosmonautyki?
   - **Asystent** (dopytanie, 2,2 s): Kierunek „Lotnictwo i kosmonautyka” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „II stopień, stacjonarne”
2. **Osoba pytająca:** [przycisk: I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): 3. semestr: 9 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 5. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (3): - Mechanika ogólna 2 - Termodynamika - Wytrzymałość materiałów i konstrukcji 1 Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Awionika”; „Pilotaż”; „Samoloty”; „Silniki lotnicze”; „Zarządzanie ruchem lotniczym”
   - Karty: Program studiów: Lotnictwo i kosmonautyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3
3. **Osoba pytająca:** a na 4 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 4. semestrze kolega z lotnictwa i kosmonautyki (kierunek Lotnictwo i kosmonautyka, studia pierwszego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 0,0 s): Lotnictwo i kosmonautyka (I st., stacjonarne, cykl 2025/2026), 4. semestr: 4 przedmioty wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 5. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (2): - Aerodynamika 1 - Wytrzymałość materiałów i konstrukcji 2 Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Awionika”; „Pilotaż”; „Samoloty”; „Silniki lotnicze”; „Zarządzanie ruchem lotniczym”
   - Karty: Program studiów: Lotnictwo i kosmonautyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 4

### R5-18 ✓ — inna osoba / inny kierunek: Mechatronika — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 2 semestrze znajomy z mechatroniki?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 2 semestrze mój współlokator z mechatroniki?”
   - **Asystent** (dopytanie, 1,2 s): Kierunek „Mechatronika” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „II stopień, stacjonarne”
2. **Osoba pytająca:** [przycisk: I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): 2. semestr: 6 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 2. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (3): - Elektrotechnika i elektronika - Matematyka 2 - Mechanika ogólna 1 Pytanie nie podaje rocznika — to plan cyklu 2026/2027; dla innego rocznika może się różnić.
   - Przyciski: „Informatyka i robotyka”; „Komputerowo wspomagane projektowanie”
   - Karty: Program studiów: Mechatronika, pierwszego stopnia, stacjonarne, 2026/2027, semestr 2
3. **Osoba pytająca:** a na 3 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 3. semestrze mój współlokator z mechatroniki (kierunek Mechatronika, studia pierwszego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 0,0 s): Mechatronika (I st., stacjonarne, cykl 2025/2026), 3. semestr: 9 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 2. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (2): - Mechanika ogólna 2 - Wytrzymałość materiałów Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Informatyka i robotyka”; „Komputerowo wspomagane projektowanie”
   - Karty: Program studiów: Mechatronika, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3

### R5-19 ✗ — inna osoba / inny kierunek: Inżynieria materiałowa — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma w tym semestrze współlokator z inżynierii materiałowej?
   - Pytanie rozumiane jako: „Jakie zajęcia ma w tym semestrze mój współlokator z inżynierii materiałowej I stopnia?”
   - **Asystent** (dopytanie, 1,4 s): Na którym semestrze jest ta osoba? Kierunek „Inżynieria materiałowa” (I stopień, stacjonarne) ma 7 semestrów, a każdy ma inny plan zajęć.
   - Przyciski: „1. semestr”; „2. semestr”; „3. semestr”; „4. semestr”; „5. semestr”; „6. semestr”; „7. semestr”
   - ✗ brak przycisku „I stopień” (są: ['1. semestr', '2. semestr', '3. semestr', '4. semestr', '5. semestr', '6. semestr', '7. semestr'])
2. **Osoba pytająca:** [przycisk „I stopień”]
   - **Asystent** (brak, 0,0 s): 
   - Przyciski: „1. semestr”; „2. semestr”; „3. semestr”; „4. semestr”; „5. semestr”; „6. semestr”; „7. semestr”
   - ✗ brak przycisku „I stopień” (są: ['1. semestr', '2. semestr', '3. semestr', '4. semestr', '5. semestr', '6. semestr', '7. semestr'])

### R5-20 ✓ — inna osoba / inny kierunek: Matematyka — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 3 semestrze koleżanka z matematyki?
   - **Asystent** (dopytanie, 1,2 s): Kierunek „Matematyka” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „II stopień, stacjonarne”
2. **Osoba pytająca:** [przycisk: I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): 3. semestr: w planie jest 9 przedmiotów — 420 godz. zajęć i 30 ECTS. Egzaminy (3): - Analiza matematyczna III - Ekonomia II - Topologia przestrzeni metrycznych Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Matematyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3
3. **Osoba pytająca:** a na 4 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 4. semestrze koleżanka z matematyki (kierunek Matematyka, studia pierwszego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 0,0 s): Matematyka (I st., stacjonarne, cykl 2025/2026), 4. semestr: w planie jest 9 przedmiotów — 420 godz. zajęć i 30 ECTS. Egzaminy (4): - Ekonomia matematyczna - Rachunek prawdopodobieństwa - Równania różniczkowe - Wstęp do teorii funkcji zespolonych Są też przedmioty do wyboru (jeden wariant w miejsce pozycji planu). Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Matematyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 4

### R5-21 ✓ — inna osoba / inny kierunek: Inżynieria w medycynie — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 1 semestrze kolega z inżynierii w medycynie?
   - **Asystent** (dopytanie, 1,3 s): Kierunek „Inżynieria w medycynie” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „II stopień, stacjonarne”
2. **Osoba pytająca:** [przycisk: II stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): 1. semestr: w planie jest 12 przedmiotów — 435 godz. zajęć i 30 ECTS. Egzaminy (2): - Biomechanika narządu ruchu - Mechanika płynów biologicznych Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Inżynieria w medycynie, drugiego stopnia, stacjonarne, 2025/2026, semestr 1
3. **Osoba pytająca:** a na 2 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 2. semestrze kolega z inżynierii w medycynie (kierunek Inżynieria w medycynie, studia drugiego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 0,0 s): Inżynieria w medycynie (II st., stacjonarne, cykl 2025/2026), 2. semestr: w planie jest 12 przedmiotów — 435 godz. zajęć i 30 ECTS. Egzaminy (2): - Eksploracja i analiza danych medycznych - Sztuczna inteligencja i sieci neuronowe Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Inżynieria w medycynie, drugiego stopnia, stacjonarne, 2025/2026, semestr 2

### R5-22 ✓ — inna osoba / inny kierunek: Finanse i rachunkowość — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 3 semestrze mój znajomy z finansów i rachunkowości?
   - **Asystent** (dopytanie, 1,3 s): Kierunek „Finanse i rachunkowość” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „I stopień, niestacjonarne”; „II stopień, stacjonarne”; „II stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): 3. semestr: 9 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 2. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (4): - Ekonometria - Finanse publiczne - Rynki finansowe - Ubezpieczenia Są też przedmioty do wyboru (jeden wariant w miejsce pozycji planu). Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Bankowość i rynki kapitałowe”; „Rachunkowość i podatki”
   - Karty: Program studiów: Finanse i rachunkowość, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3
3. **Osoba pytająca:** a na 4 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 4. semestrze mój znajomy z finansów i rachunkowości (kierunek Finanse i rachunkowość, studia pierwszego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 0,0 s): Finanse i rachunkowość (I st., stacjonarne, cykl 2025/2026), 4. semestr: 6 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 2. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (2): - Matematyka finansowa - Rachunkowość finansowa II Są też przedmioty do wyboru (jeden wariant w miejsce pozycji planu). Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Bankowość i rynki kapitałowe”; „Rachunkowość i podatki”
   - Karty: Program studiów: Finanse i rachunkowość, pierwszego stopnia, stacjonarne, 2025/2026, semestr 4

### R5-23 ✓ — inna osoba / inny kierunek: Bezpieczeństwo wewnętrzne — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 2 semestrze siostra z bezpieczeństwa wewnętrznego?
   - **Asystent** (dopytanie, 1,3 s): Kierunek „Bezpieczeństwo wewnętrzne” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „I stopień, niestacjonarne”; „II stopień, stacjonarne”; „II stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: II stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): 2. semestr: 7 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 3. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (2): - Polityka bezpieczeństwa UE - Zarządzanie systemami bezpieczeństwa wewnętrznego Pytanie nie podaje rocznika — to plan cyklu 2026/2027; dla innego rocznika może się różnić.
   - Przyciski: „Bezpieczeństwo informacyjne”; „Bezpieczeństwo lotnicze”; „Kryminologia i kryminalistyka”
   - Karty: Program studiów: Bezpieczeństwo wewnętrzne, drugiego stopnia, stacjonarne, 2026/2027, semestr 2
3. **Osoba pytająca:** a na 3 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 3. semestrze siostra z bezpieczeństwa wewnętrznego (kierunek Bezpieczeństwo wewnętrzne, studia drugiego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 0,0 s): Bezpieczeństwo wewnętrzne (II st., stacjonarne, cykl 2025/2026), 3. semestr: 6 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 3. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (1): - Kierowanie i dowodzenie w organizacji zhierarchizowanej Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Bezpieczeństwo informacyjne”; „Bezpieczeństwo lotnicze”; „Kryminologia i kryminalistyka”
   - Karty: Program studiów: Bezpieczeństwo wewnętrzne, drugiego stopnia, stacjonarne, 2025/2026, semestr 3

### R5-24 ✓ — inna osoba / inny kierunek: Inteligentne systemy i technologie produkcji — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 1 semestrze kolega z inteligentnych systemów i technologii produkcji?
   - **Asystent** (dopytanie, 1,3 s): Kierunek „Inteligentne systemy i technologie produkcji” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „I stopień, niestacjonarne”; „II stopień, stacjonarne”; „II stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): 1. semestr: w planie jest 10 przedmiotów — 405 godz. zajęć i 30 ECTS. Egzaminy (2): - Fizyka i podstawy modelowania - Matematyka i programowanie w MATLAB Pytanie nie podaje rocznika — to plan cyklu 2026/2027; dla innego rocznika może się różnić. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Inteligentne systemy i technologie produkcji, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1
3. **Osoba pytająca:** a na 2 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 2. semestrze kolega z inteligentnych systemów i technologii produkcji (kierunek Inteligentne systemy i technologie produkcji, studia pierwszego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 0,0 s): Inteligentne systemy i technologie produkcji (I st., stacjonarne, cykl 2026/2027), 2. semestr: w planie jest 10 przedmiotów — 420 godz. zajęć i 30 ECTS. Egzaminy (2): - Matematyka dyskretna i programowanie w Python - Systemy CAD i druk 3D Pytanie nie podaje rocznika — to plan cyklu 2026/2027; dla innego rocznika może się różnić. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Inteligentne systemy i technologie produkcji, pierwszego stopnia, stacjonarne, 2026/2027, semestr 2

### R5-25 ✓ — inna osoba / inny kierunek: Inżynieria farmaceutyczna — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 3 semestrze koleżanka z inżynierii farmaceutycznej?
   - **Asystent** (dopytanie, 1,4 s): Kierunek „Inżynieria farmaceutyczna” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „II stopień, stacjonarne”
2. **Osoba pytająca:** [przycisk: I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): 3. semestr: w planie jest 7 przedmiotów — 375 godz. zajęć i 30 ECTS. Egzaminy (3): - Biochemia ogólna i stosowana - Chemia fizyczna - Chemia organiczna Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Inżynieria farmaceutyczna, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3
3. **Osoba pytająca:** a na 4 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 4. semestrze koleżanka z inżynierii farmaceutycznej (kierunek Inżynieria farmaceutyczna, studia pierwszego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 0,0 s): Inżynieria farmaceutyczna (I st., stacjonarne, cykl 2025/2026), 4. semestr: w planie jest 12 przedmiotów — 387 godz. zajęć i 30 ECTS. Egzaminy (3): - Język obcy - Procesy mechaniczne w przemyśle farmaceutycznym - Termodynamika procesowa Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Inżynieria farmaceutyczna, pierwszego stopnia, stacjonarne, 2025/2026, semestr 4

### R5-26 ✓ — inna osoba / inny kierunek: Inżynieria środków transportu — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 1 semestrze współlokator z inżynierii środków transportu?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 1 semestrze mój współlokator z inżynierii środków transportu?”
   - **Asystent** (dopytanie, 1,4 s): Kierunek „Inżynieria środków transportu” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „II stopień, stacjonarne”
2. **Osoba pytająca:** [przycisk: II stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): 1. semestr: 11 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 3. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (2): - Modelowanie procesów transportowych - Sterowanie i zarządzanie w systemach transportowych Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Diagnostyka i rzeczoznawstwo samochodowe”; „Ekoinżynieria środków transportu samochodowego”; „Środki techniczne w logistyce i spedycji”
   - Karty: Program studiów: Inżynieria środków transportu, drugiego stopnia, stacjonarne, 2025/2026, semestr 1
3. **Osoba pytająca:** a na 2 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 2. semestrze mój współlokator z inżynierii środków transportu (kierunek Inżynieria środków transportu, studia drugiego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 0,0 s): Inżynieria środków transportu (II st., stacjonarne, cykl 2025/2026), 2. semestr: 2 przedmioty wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 3. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
   - Przyciski: „Diagnostyka i rzeczoznawstwo samochodowe”; „Ekoinżynieria środków transportu samochodowego”; „Środki techniczne w logistyce i spedycji”
   - Karty: Program studiów: Inżynieria środków transportu, drugiego stopnia, stacjonarne, 2025/2026, semestr 2

### R5-27 ✓ — inna osoba / inny kierunek: Energetyka — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 4 semestrze brat z energetyki?
   - **Asystent** (dopytanie, 1,1 s): Kierunek „Energetyka” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „II stopień, stacjonarne”
2. **Osoba pytająca:** [przycisk: I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): 4. semestr: w planie jest 8 przedmiotów — 435 godz. zajęć i 30 ECTS. Egzaminy (3): - Elektroenergetyka - Ogrzewnictwo - Podstawy automatyki Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Energetyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 4
3. **Osoba pytająca:** a na 5 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 5. semestrze brat z energetyki (kierunek Energetyka, studia pierwszego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 0,0 s): Energetyka (I st., stacjonarne, cykl 2024/2025), 5. semestr: w planie jest 9 przedmiotów — 425 godz. zajęć i 32 ECTS. Egzaminy (2): - Ciepłownictwo - Pompy ciepła i energia geotermalna Pytanie nie podaje rocznika — to plan cyklu 2024/2025; dla innego rocznika może się różnić. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Energetyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5

### R5-28 ✓ — inna osoba / inny kierunek: Nowoczesne materiały lotnicze — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 2 semestrze znajoma z nowoczesnych materiałów lotniczych?
   - **Asystent** (dopytanie, 1,3 s): Kierunek „Nowoczesne materiały lotnicze” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „II stopień, stacjonarne”
2. **Osoba pytająca:** [przycisk: I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): 2. semestr: w planie jest 10 przedmiotów — 420 godz. zajęć i 30 ECTS. Egzaminy (3): - Chemia fizyczna - Fizyka ciała stałego - Matematyka 2 Pytanie nie podaje rocznika — to plan cyklu 2026/2027; dla innego rocznika może się różnić. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Nowoczesne materiały lotnicze, pierwszego stopnia, stacjonarne, 2026/2027, semestr 2
3. **Osoba pytająca:** a na 3 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 3. semestrze znajoma z nowoczesnych materiałów lotniczych (kierunek Nowoczesne materiały lotnicze, studia pierwszego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 0,0 s): Nowoczesne materiały lotnicze (I st., stacjonarne, cykl 2026/2027), 3. semestr: w planie jest 10 przedmiotów — 420 godz. zajęć i 30 ECTS. Egzaminy (2): - Badania mikroskopowe - Nauka o materiałach 2 Pytanie nie podaje rocznika — to plan cyklu 2026/2027; dla innego rocznika może się różnić. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Nowoczesne materiały lotnicze, pierwszego stopnia, stacjonarne, 2026/2027, semestr 3

### R5-29 ✓ — inna osoba / inny kierunek: Inżynieria wzornictwa przemysłowego — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 1 semestrze kolega z inżynierii wzornictwa przemysłowego?
   - **Asystent** (dopytanie, 1,4 s): Kierunek „Inżynieria wzornictwa przemysłowego” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „II stopień, stacjonarne”
2. **Osoba pytająca:** [przycisk: II stopień, stacjonarne]
   - **Asystent** (odpowiedz, 0,0 s): 1. semestr: w planie jest 9 przedmiotów — 420 godz. zajęć i 30 ECTS. Egzaminy (3): - Modelowanie geometrii powierzchni przedmiotów użytkowych - Zarządzanie w gospodarce obiegu zamkniętego - Zintegrowane systemy modelowania i projektowania Pytanie nie podaje rocznika — to plan cyklu 2026/2027; dla innego rocznika może się różnić. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Inżynieria wzornictwa przemysłowego, drugiego stopnia, stacjonarne, 2026/2027, semestr 1
3. **Osoba pytająca:** a na 2 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 2. semestrze kolega z inżynierii wzornictwa przemysłowego (kierunek Inżynieria wzornictwa przemysłowego, studia drugiego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 0,0 s): Inżynieria wzornictwa przemysłowego (II st., stacjonarne, cykl 2026/2027), 2. semestr: w planie jest 9 przedmiotów — 405 godz. zajęć i 30 ECTS. Egzaminy (2): - Przedmiot wybieralny 2: Metody prototypowania wyrobów w sztuce i architekturze / Modelowanie w architekturze i sztuce - Przedmiot wybieralny 3: Cyfrowe narzędzia personalizacji produktu / Systemy CAE Pytanie nie podaje rocznika — to plan cyklu 2026/2027; dla innego rocznika może się różnić. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Inżynieria wzornictwa przemysłowego, drugiego stopnia, stacjonarne, 2026/2027, semestr 2

### R5-30 ✓ — inna osoba / inny kierunek: Informatyka — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma w tym semestrze kolega z informatyki I stopnia?
   - **Asystent** (dopytanie, 1,2 s): Na którym semestrze jest ta osoba? Kierunek „Informatyka” (I stopień, stacjonarne) ma 7 semestrów, a każdy ma inny plan zajęć.
   - Przyciski: „1. semestr”; „2. semestr”; „3. semestr”; „4. semestr”; „5. semestr”; „6. semestr”; „7. semestr”
2. **Osoba pytająca:** [przycisk: 5. semestr]
   - **Asystent** (odpowiedz, 0,0 s): 5. semestr: 3 przedmioty wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 4. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Pytanie nie podaje rocznika — to plan cyklu 2024/2025; dla innego rocznika może się różnić.
   - Przyciski: „Informatyka w przedsiębiorstwie”; „Inżynieria systemów informatycznych”; „Inżynieria systemów złożonych”; „Sztuczna inteligencja”; „Studia niestacjonarne”
   - Karty: Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5
3. **Osoba pytająca:** a na 6 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 6. semestrze kolega z informatyki I stopnia?”
   - **Asystent** (odpowiedz, 0,0 s): Informatyka (I st., stacjonarne, cykl 2024/2025), 6. semestr: 2 przedmioty wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 4. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan. Egzaminy (1): - Język obcy Pytanie nie podaje rocznika — to plan cyklu 2024/2025; dla innego rocznika może się różnić.
   - Przyciski: „Informatyka w przedsiębiorstwie”; „Inżynieria systemów informatycznych”; „Inżynieria systemów złożonych”; „Sztuczna inteligencja”; „Studia niestacjonarne”
   - Karty: Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 6

### R6-01 ✓ — Informatyka: lista semestru bez specjalności → wybór specjalności

Profil USOS: Informatyka, I st., WEiI, rocznik 2024/2025.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 0,2 s): Informatyka (I st., stacjonarne, cykl 2024/2025), 5. semestr: 3 przedmioty wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 4. Wybierz specjalność przyciskiem poniżej albo ustaw ją na stałe w „Twoje studia”.
   - Przyciski: „Informatyka w przedsiębiorstwie”; „Inżynieria systemów informatycznych”; „Inżynieria systemów złożonych”; „Sztuczna inteligencja”
   - Karty: Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5
2. **Osoba pytająca:** [przycisk: Informatyka w przedsiębiorstwie]
   - **Asystent** (odpowiedz, 0,0 s): 5. semestr: w planie jest 9 przedmiotów — 340 godz. zajęć i 30 ECTS. Egzaminy (2): - Cyberbezpieczeństwo - Systemy mobilne i satelitarne Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5

### R6-02 ✓ — Lotnictwo i kosmonautyka: lista semestru bez specjalności → wybór specjalności

Profil USOS: Lotnictwo i kosmonautyka, I st., WBMiL, rocznik 2023/2024.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 0,2 s): Lotnictwo i kosmonautyka (I st., stacjonarne, cykl 2023/2024), 7. semestr: na tym semestrze wszystkie przedmioty zależą od specjalności. Wybierz specjalność przyciskiem poniżej albo ustaw ją na stałe w „Twoje studia”.
   - Przyciski: „Awionika”; „Pilotaż”; „Samoloty”; „Silniki lotnicze”; „Zarządzanie ruchem lotniczym”
   - Karty: Program studiów: Lotnictwo i kosmonautyka, pierwszego stopnia, stacjonarne, 2023/2024, semestr 7
2. **Osoba pytająca:** [przycisk: Awionika]
   - **Asystent** (odpowiedz, 0,0 s): 7. semestr: w planie jest 8 przedmiotów — 345 godz. zajęć i 30 ECTS. Egzaminy (1): - Instalacje pokładowe 2 Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Lotnictwo i kosmonautyka, pierwszego stopnia, stacjonarne, 2023/2024, semestr 7

### R6-03 ✓ — Mechanika i budowa maszyn: lista semestru bez specjalności → wybór specjalności

Profil USOS: Mechanika i budowa maszyn, I st., WBMiL, rocznik 2024/2025.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 0,2 s): Mechanika i budowa maszyn (I st., stacjonarne, cykl 2024/2025), 5. semestr: 9 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 9. Wybierz specjalność przyciskiem poniżej albo ustaw ją na stałe w „Twoje studia”. Egzaminy (2): - Obróbka skrawaniem i narzędzia - Podstawy konstrukcji maszyn 2
   - Przyciski: „Inżynieria napędów pojazdów samochodowych”; „Inżynieria odlewnictwa”; „Inżynieria odnawialnych źródeł energii”; „Inżynieria pojazdów samochodowych”; „Inżynieria spawalnictwa”; „Komputerowo wspomagane wytwarzanie”; „Napędy mechaniczne”; „Programowanie i automatyzacja obróbki”
   - Karty: Program studiów: Mechanika i budowa maszyn, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5
2. **Osoba pytająca:** [przycisk: Inżynieria napędów pojazdów samochodowych]
   - **Asystent** (odpowiedz, 0,0 s): 5. semestr: w planie jest 9 przedmiotów — 420 godz. zajęć i 30 ECTS. Egzaminy (2): - Obróbka skrawaniem i narzędzia - Podstawy konstrukcji maszyn 2 Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Mechanika i budowa maszyn, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5

### R6-04 ✓ — Zarządzanie: lista semestru bez specjalności → wybór specjalności

Profil USOS: Zarządzanie, I st., WZ, rocznik 2024/2025.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 0,2 s): Zarządzanie (I st., stacjonarne, cykl 2024/2025), 5. semestr: 7 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 5. Wybierz specjalność przyciskiem poniżej albo ustaw ją na stałe w „Twoje studia”. Egzaminy (2): - Analiza ekonomiczno-finansowa - Język obcy
   - Przyciski: „E-commerce i handel międzynarodowy”; „Kierownik projektu”; „Nowoczesny marketing”; „Zarządzanie finansami”; „Zrównoważone zarządzanie organizacją”
   - Karty: Program studiów: Zarządzanie, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5
2. **Osoba pytająca:** [przycisk: E-commerce i handel międzynarodowy]
   - **Asystent** (odpowiedz, 0,0 s): 5. semestr: w planie jest 12 przedmiotów — 405 godz. zajęć i 30 ECTS. Egzaminy (3): - Analiza danych w e-commerce i handlu międzynarodowym - Analiza ekonomiczno-finansowa - Język obcy Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Zarządzanie, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5

### R6-05 ✓ — Technologia chemiczna: lista semestru bez specjalności → wybór specjalności

Profil USOS: Technologia chemiczna, I st., WCh, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 0,2 s): Technologia chemiczna (I st., stacjonarne, cykl 2025/2026), 3. semestr: 7 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 3. Wybierz specjalność przyciskiem poniżej albo ustaw ją na stałe w „Twoje studia”. Egzaminy (3): - Chemia analityczna - Chemia fizyczna - Chemia organiczna
   - Przyciski: „Analiza chemiczna w przemyśle i środowisku”; „Inżynieria chemiczna i bioprocesowa”; „Technologia organiczna i tworzywa sztuczne”
   - Karty: Program studiów: Technologia chemiczna, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3
2. **Osoba pytająca:** [przycisk: Analiza chemiczna w przemyśle i środowisku]
   - **Asystent** (odpowiedz, 0,0 s): 3. semestr: w planie jest 7 przedmiotów — 390 godz. zajęć i 30 ECTS. Egzaminy (3): - Chemia analityczna - Chemia fizyczna - Chemia organiczna Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Technologia chemiczna, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3

### R6-06 ✓ — Biotechnologia: lista semestru bez specjalności → wybór specjalności

Profil USOS: Biotechnologia, I st., WCh, rocznik 2024/2025.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 0,2 s): Biotechnologia (I st., stacjonarne, cykl 2024/2025), 5. semestr: 5 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 2. Wybierz specjalność przyciskiem poniżej albo ustaw ją na stałe w „Twoje studia”. Egzaminy (1): - Biologia molekularna
   - Przyciski: „Biochemia stosowana”; „Oczyszczanie i analiza produktów biotechnologicznych”
   - Karty: Program studiów: Biotechnologia, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5
2. **Osoba pytająca:** [przycisk: Biochemia stosowana]
   - **Asystent** (odpowiedz, 0,0 s): 5. semestr: w planie jest 9 przedmiotów — 405 godz. zajęć i 30 ECTS. Egzaminy (2): - Biologia molekularna - Metody analizy w biochemii Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Biotechnologia, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5

### R6-07 ✓ — Elektrotechnika: lista semestru bez specjalności → wybór specjalności

Profil USOS: Elektrotechnika, I st., WEiI, rocznik 2023/2024.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 0,2 s): Elektrotechnika (I st., stacjonarne, cykl 2023/2024), 7. semestr: 4 przedmioty wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 3. Wybierz specjalność przyciskiem poniżej albo ustaw ją na stałe w „Twoje studia”.
   - Przyciski: „Elektroenergetyka”; „Napędy elektryczne w energetyce, motoryzacji i lotnictwie”; „Przetwarzanie i użytkowanie energii elektrycznej”
   - Karty: Program studiów: Elektrotechnika, pierwszego stopnia, stacjonarne, 2023/2024, semestr 7
2. **Osoba pytająca:** [przycisk: Elektroenergetyka]
   - **Asystent** (odpowiedz, 0,0 s): 7. semestr: w planie jest 8 przedmiotów — 290 godz. zajęć i 30 ECTS. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Elektrotechnika, pierwszego stopnia, stacjonarne, 2023/2024, semestr 7

### R6-08 ✓ — Logistyka: lista semestru bez specjalności → wybór specjalności

Profil USOS: Logistyka, I st., WZ, rocznik 2024/2025.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 0,2 s): Logistyka (I st., stacjonarne, cykl 2024/2025), 5. semestr: 4 przedmioty wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 3. Wybierz specjalność przyciskiem poniżej albo ustaw ją na stałe w „Twoje studia”. Egzaminy (1): - Projektowanie procesów II
   - Przyciski: „Obsługa portów lotniczych”; „Systemy transportowe”; „Zarządzanie procesami logistycznymi”
   - Karty: Program studiów: Logistyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5
2. **Osoba pytająca:** [przycisk: Obsługa portów lotniczych]
   - **Asystent** (odpowiedz, 0,0 s): 5. semestr: w planie jest 10 przedmiotów — 360 godz. zajęć i 30 ECTS. Egzaminy (3): - Organizacja obsługi w portach i terminalach - Podróżni w portach i terminalach - Projektowanie procesów II Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Logistyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5

### R6-09 ✓ — Bezpieczeństwo wewnętrzne: lista semestru bez specjalności → wybór specjalności

Profil USOS: Bezpieczeństwo wewnętrzne, II st., WZ, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 0,2 s): Bezpieczeństwo wewnętrzne (II st., stacjonarne, cykl 2025/2026), 3. semestr: 6 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 3. Wybierz specjalność przyciskiem poniżej albo ustaw ją na stałe w „Twoje studia”. Egzaminy (1): - Kierowanie i dowodzenie w organizacji zhierarchizowanej
   - Przyciski: „Bezpieczeństwo informacyjne”; „Bezpieczeństwo lotnicze”; „Kryminologia i kryminalistyka”
   - Karty: Program studiów: Bezpieczeństwo wewnętrzne, drugiego stopnia, stacjonarne, 2025/2026, semestr 3
2. **Osoba pytająca:** [przycisk: Bezpieczeństwo informacyjne]
   - **Asystent** (odpowiedz, 0,0 s): 3. semestr: w planie jest 13 przedmiotów — 330 godz. zajęć i 30 ECTS. Egzaminy (2): - Bezpieczeństwo i wiarygodność informacji - Kierowanie i dowodzenie w organizacji zhierarchizowanej Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Bezpieczeństwo wewnętrzne, drugiego stopnia, stacjonarne, 2025/2026, semestr 3

### R6-10 ✓ — Budownictwo: lista semestru bez specjalności → wybór specjalności

Profil USOS: Budownictwo, II st., WBIŚiA, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 0,2 s): Budownictwo (II st., stacjonarne, cykl 2025/2026), 2. semestr: 2 przedmioty wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 4. Wybierz specjalność przyciskiem poniżej albo ustaw ją na stałe w „Twoje studia”.
   - Przyciski: „Budowa i Utrzymanie Dróg”; „Budowa i Utrzymanie Mostów”; „Budownictwo Zrównoważone”; „Konstrukcje Budowlane i Inżynierskie”
   - Karty: Program studiów: Budownictwo, drugiego stopnia, stacjonarne, 2025/2026, semestr 2
2. **Osoba pytająca:** [przycisk: Budowa i Utrzymanie Dróg]
   - **Asystent** (odpowiedz, 0,0 s): 2. semestr: w planie jest 9 przedmiotów — 375 godz. zajęć i 30 ECTS. Egzaminy (3): - Geoinżynieria drogowa II - Projektowanie geometryczne dróg II - Technologia materiałów drogowych Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
   - Karty: Program studiów: Budownictwo, drugiego stopnia, stacjonarne, 2025/2026, semestr 2

### R7-01 ✓ — Informatyka: „Jak zaliczyć matematykę?” — kilka przedmiotów

Profil USOS: Informatyka, I st., WEiI, rocznik 2024/2025.

1. **Osoba pytająca:** Jak zaliczyć matematykę?
   - Pytanie rozumiane jako: „Jak zaliczyć przedmiot „Matematyka”?”
   - **Asystent** (dopytanie, 4,5 s): Na kierunku „Informatyka” do pytania pasuje kilka przedmiotów: „Analiza matematyczna i algebra liniowa”, „Matematyka dyskretna 1”. O który chodzi?
   - Przyciski: „Analiza matematyczna i algebra liniowa (sem. 1)”; „Matematyka dyskretna 1 (sem. 2)”
2. **Osoba pytająca:** [przycisk: Analiza matematyczna i algebra liniowa (sem. 1)]
   - **Asystent** (odpowiedz, 10,7 s): Aby zaliczyć przedmiot 'Analiza matematyczna i algebra liniowa' na kierunku Informatyka, studia pierwszego stopnia, stacjonarne, cykl 2024/2025, należy spełnić następujące warunki: 1) Uzyskać zaliczenie z ćwiczeń, co wymaga zdobycia co najmniej połowy punktów z dwóch kolokwiów. Aktywność na zajęciach może podnieść ocenę z ćwiczeń o pół stopnia, jeśli student uzyskał ocenę 3,0 z kolokwiów. 2) Przystąpić do obowiązkowego egzaminu pisemnego na ocenę 3.0 oraz dobrowolnego egzaminu na ocenę wyższą niż 3,0. 3) Ocena końcowa to średnia arytmetyczna ocen z ćwiczeń i egzaminu, zaokrąglona do oceny ze skali. Warunkiem przystąpienia do egzaminu jest zaliczenie ćwiczeń.
   - Karty: Karta przedmiotu: Analiza matematyczna i algebra liniowa (Informatyka)

### R7-02 ✓ — Informatyka: „Jak zaliczyć programowanie?” — kilka przedmiotów

Profil USOS: Informatyka, I st., WEiI, rocznik 2024/2025.

1. **Osoba pytająca:** Jak zaliczyć programowanie?
   - Pytanie rozumiane jako: „Jak zaliczyć przedmiot „Programowanie”?”
   - **Asystent** (dopytanie, 4,4 s): Na kierunku „Informatyka” do pytania pasuje kilka przedmiotów: „Narzędzia dla programistów”, „Programowanie w języku C”, „Wstęp do programowania”, „Programowanie w języku Java”, „Programowanie w języku C++”, „Zaawansowane programowanie w języku C++”, „Języki do programowania sztucznej inteligencji”, „Programowanie aplikacji webowych”. O który chodzi?
   - Przyciski: „Narzędzia dla programistów (sem. 1)”; „Programowanie w języku C (sem. 1)”; „Wstęp do programowania (sem. 1)”; „Programowanie w języku Java (sem. 2)”; „Programowanie w języku C++ (sem. 3)”; „Zaawansowane programowanie w języku C++ (sem. 4)”; „Języki do programowania sztucznej inteligencji (sem. 5)”; „Programowanie aplikacji webowych (sem. 5)”
2. **Osoba pytająca:** [przycisk: Narzędzia dla programistów (sem. 1)]
   - **Asystent** (odpowiedz, 7,1 s): Aby zaliczyć przedmiot 'Narzędzia dla programistów' na kierunku Informatyka, studia pierwszego stopnia, stacjonarne, semestr 1, należy uzyskać pozytywną ocenę zarówno z wykładu, jak i laboratorium. Wykład zalicza się poprzez kolokwium zaliczeniowe, w którym liczba uzyskanych punktów musi być większa niż 50% maksymalnej liczby punktów. Laboratorium zalicza się na podstawie sumy punktów z wejściówek (0-5), z możliwością modyfikacji oceny w zależności od aktywności studenta. Ocena końcowa jest średnią ważoną zaliczenia wykładu (20%) i laboratorium (80%), pod warunkiem że obie formy zajęć mają ocenę pozytywną.
   - Karty: Karta przedmiotu: Narzędzia dla programistów (Informatyka)

### R7-03 ✓ — Technologia chemiczna: „Jak zaliczyć chemię?” — kilka przedmiotów

Profil USOS: Technologia chemiczna, I st., WCh, rocznik 2025/2026.

1. **Osoba pytająca:** Jak zaliczyć chemię?
   - Pytanie rozumiane jako: „Jak zaliczyć przedmiot „chemię”?”
   - **Asystent** (dopytanie, 4,3 s): Na kierunku „Technologia chemiczna” do pytania pasuje kilka przedmiotów: „Bezpieczna praca w laboratorium chemicznym - ocena i zarządzanie ryzykiem”, „Chemia ogólna i nieorganiczna”, „Chemia analityczna”, „Chemia fizyczna”, „Chemia organiczna”, „Materiałoznawstwo chemiczne i korozja”, „Podstawowe procesy przemysłu chemicznego i aparatura”, „Podstawy technologii chemicznej”. O który chodzi?
   - Przyciski: „Bezpieczna praca w laboratorium chemicznym - ocena i zarządzanie ryzykiem (sem. 1)”; „Chemia ogólna i nieorganiczna (sem. 1)”; „Chemia analityczna (sem. 3)”; „Chemia fizyczna (sem. 3)”; „Chemia organiczna (sem. 3)”; „Materiałoznawstwo chemiczne i korozja (sem. 3)”; „Podstawowe procesy przemysłu chemicznego i aparatura (sem. 4)”; „Podstawy technologii chemicznej (sem. 4)”
2. **Osoba pytająca:** [przycisk: Bezpieczna praca w laboratorium chemicznym - ocena i zarządzanie ryzykiem (sem. 1)]
   - **Asystent** (odpowiedz, 11,0 s): Aby zaliczyć przedmiot 'Bezpieczna praca w laboratorium chemicznym - ocena i zarządzanie ryzykiem' na kierunku Technologia chemiczna, studia pierwszego stopnia, stacjonarne, cykl 2025/2026, należy uzyskać pozytywną ocenę z zaliczenia pisemnego. Ocena negatywna to 2,0 (ndst) za 0,0-49,9% punktów, a oceny pozytywne to: 3,0 (dst) za 50,0-66,1%, 3,5 (+dst) za 66,2-75,1%, 4,0 (db) za 75,2-85,1%, 4,5 (+db) za 85,2-94,1%, 5,0 (bdb) za 94,2-100% punktów. Ocena końcowa (OK) obliczana jest jako OK = w·OZ, gdzie 'w' to współczynnik: 1,0 za pierwszy termin, 0,9 za drugi, 0,8 za trzeci, a następnie zaokrąglana zgodnie z zasadami Wydziału Chemicznego PRz. Podczas zaliczenia nie można korzystać z materiałów pomocniczych.
   - Karty: Karta przedmiotu: Bezpieczna praca w laboratorium chemicznym - ocena i zarządzanie ryzykiem (Technologia chemiczna)

### R7-04 ✓ — Inżynieria i analiza danych: „Jak zaliczyć statystykę?” — kilka przedmiotów

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jak zaliczyć statystykę?
   - Pytanie rozumiane jako: „Jak zaliczyć przedmiot „statystyka”?”
   - **Asystent** (dopytanie, 9,2 s): Na kierunku „Inżynieria i analiza danych” do pytania pasuje kilka przedmiotów: „Analizy statystyczne”, „Statystyka wielowymiarowa”. O który chodzi?
   - Przyciski: „Analizy statystyczne (sem. 2)”; „Statystyka wielowymiarowa (sem. 2)”
2. **Osoba pytająca:** [przycisk: Analizy statystyczne (sem. 2)]
   - **Asystent** (odpowiedz, 11,5 s): Aby zaliczyć przedmiot 'Analizy statystyczne' na kierunku Inżynieria i analiza danych, studia drugiego stopnia, stacjonarne, cykl 2025/2026, należy zaliczyć laboratorium. Ocena końcowa jest ustalana na podstawie oceny z laboratorium, która obejmuje zaliczenie praktyczne przy komputerze. Wykład jest zaliczany poprzez materiał realizowany podczas laboratorium. Nie ma możliwości korzystania z materiałów pomocniczych podczas zaliczenia.
   - Karty: Karta przedmiotu: Analizy statystyczne (Inżynieria i analiza danych)

### R7-05 ✓ — Zarządzanie: „Jak zaliczyć zarządzanie?” — kilka przedmiotów

Profil USOS: Zarządzanie, I st., WZ, rocznik 2024/2025.

1. **Osoba pytająca:** Jak zaliczyć zarządzanie?
   - Pytanie rozumiane jako: „Jak zaliczyć przedmiot „Zarządzanie”?”
   - **Asystent** (dopytanie, 4,9 s): Na kierunku „Zarządzanie” do pytania pasuje kilka przedmiotów: „Podstawy zarządzania”, „Informatyka w zarządzaniu”, „Zarządzanie projektami”, „Zarządzanie zasobami ludzkimi”, „Standardy zarządzania projektami”, „Systemy zarządzania w normach międzynarodowych”, „Zarządzanie gospodarką odpadami”, „Zarządzanie informacją i wiedzą”. O który chodzi?
   - Przyciski: „Podstawy zarządzania (sem. 1)”; „Informatyka w zarządzaniu (sem. 3)”; „Zarządzanie projektami (sem. 3)”; „Zarządzanie zasobami ludzkimi (sem. 3)”; „Standardy zarządzania projektami (sem. 4)”; „Systemy zarządzania w normach międzynarodowych (sem. 4)”; „Zarządzanie gospodarką odpadami (sem. 4)”; „Zarządzanie informacją i wiedzą (sem. 4)”
2. **Osoba pytająca:** [przycisk: Podstawy zarządzania (sem. 1)]
   - **Asystent** (odpowiedz, 8,0 s): Aby zaliczyć przedmiot 'Podstawy zarządzania' na studiach pierwszego stopnia, stacjonarnych na Wydziale Zarządzania w cyklu kształcenia 2024/2025, należy uzyskać zaliczenie z ćwiczeń (w formie testu pisemnego) oraz zdać egzamin pisemny z wykładu. Ocena końcowa jest średnią arytmetyczną ocen z obu form zajęć, z uwzględnieniem aktywności podczas zajęć. Podczas egzaminu nie można korzystać z materiałów pomocniczych. Przedmiot jest realizowany w semestrze 1, obejmuje 60 godzin (30 wykładów i 30 ćwiczeń) i jest wart 6 ECTS.
   - Karty: Karta przedmiotu: Podstawy zarządzania (Zarządzanie)

### R7-06 ✓ — Budownictwo: „Jak zaliczyć konstrukcje?” — kilka przedmiotów

Profil USOS: Budownictwo, I st., WBIŚiA, rocznik 2024/2025.

1. **Osoba pytająca:** Jak zaliczyć konstrukcje?
   - Pytanie rozumiane jako: „Jak zaliczyć przedmiot „Konstrukcje”?”
   - **Asystent** (dopytanie, 4,9 s): Na kierunku „Budownictwo” do pytania pasuje kilka przedmiotów: „Konstrukcje betonowe”, „Konstrukcje metalowe”, „Konstrukcje drewniane”, „Konstrukcje murowe”. O który chodzi?
   - Przyciski: „Konstrukcje betonowe (sem. 4)”; „Konstrukcje metalowe (sem. 5)”; „Konstrukcje drewniane (sem. 6)”; „Konstrukcje murowe (sem. 6)”
2. **Osoba pytająca:** [przycisk: Konstrukcje betonowe (sem. 4)]
   - **Asystent** (odpowiedz, 11,6 s): Aby zaliczyć przedmiot 'Konstrukcje betonowe' na Politechnice Rzeszowskiej, musisz spełnić wymagania określone w karcie przedmiotu. Obejmują one aktywny udział w wykładach (10% oceny), pisemne zaliczenie (90% oceny, łącznie co najmniej 51%), aktywny udział w ćwiczeniach (10%), zaliczenie 2 kolokwiów (90%, łącznie co najmniej 51%), aktywny udział w laboratorium (20%) oraz opracowanie i zaliczenie raportów z ćwiczeń (80%, łącznie co najmniej 51%). Ocena końcowa jest średnią ważoną ocen z wykładów (0,5W) i projektu/seminarium (0,5P) lub średnią ważoną ocen z wykładów (0,6W) i projektu/seminarium (0,4P), w zależności od formy zajęć.
   - Karty: Karta przedmiotu: Konstrukcje betonowe (Budownictwo)

### R7-07 ✓ — Mechanika i budowa maszyn: „Jak zaliczyć mechanikę?” — kilka przedmiotów

Profil USOS: Mechanika i budowa maszyn, I st., WBMiL, rocznik 2024/2025.

1. **Osoba pytająca:** Jak zaliczyć mechanikę?
   - Pytanie rozumiane jako: „Jak zaliczyć przedmiot „mechanika”?”
   - **Asystent** (dopytanie, 3,8 s): Na kierunku „Mechanika i budowa maszyn” do pytania pasuje kilka przedmiotów: „Mechanika ogólna 1”, „Mechanika ogólna 2”, „Mechanika płynów”, „Podstawy mechatroniki”, „Projektowanie napędów mechanicznych”. O który chodzi?
   - Przyciski: „Mechanika ogólna 1 (sem. 2)”; „Mechanika ogólna 2 (sem. 3)”; „Mechanika płynów (sem. 5)”; „Podstawy mechatroniki (sem. 6)”; „Projektowanie napędów mechanicznych (sem. 7)”
2. **Osoba pytająca:** [przycisk: Mechanika ogólna 1 (sem. 2)]
   - **Asystent** (odpowiedz, 8,4 s): Aby zaliczyć przedmiot 'Mechanika ogólna 1' (semestr 2, 60 godz., 6 ECTS), musisz najpierw zaliczyć ćwiczenia, a następnie przystąpić do egzaminu z wykładu. Egzamin sprawdza wiedzę z kinematyki punktu, bryły i układu brył. Ocena zależy od spełnienia warunków: 3,0 (kinematyka punktu), 4,0 (dodatkowo kinematyka bryły), 5,0 (dodatkowo kinematyka układu brył). Ostateczną oceną z wykładu jest ocena z ostatniego egzaminu. Pamiętaj, że do egzaminu możesz przystąpić tylko z zaliczonymi ćwiczeniami.
   - Karty: Karta przedmiotu: Mechanika ogólna 1 (Mechanika i budowa maszyn)

### R7-08 ✓ — Matematyka: „Jak zaliczyć analizę?” — kilka przedmiotów

Profil USOS: Matematyka, I st., WMiFS, rocznik 2024/2025.

1. **Osoba pytająca:** Jak zaliczyć analizę?
   - Pytanie rozumiane jako: „Jak zaliczyć przedmiot „Analiza”?”
   - **Asystent** (dopytanie, 4,3 s): Na kierunku „Matematyka” do pytania pasuje kilka przedmiotów: „Analiza matematyczna I”, „Wstęp do algebry liniowej i geometrii analitycznej”, „Analiza matematyczna II”, „Analiza matematyczna III”, „Analiza matematyczna IV”. O który chodzi?
   - Przyciski: „Analiza matematyczna I (sem. 1)”; „Wstęp do algebry liniowej i geometrii analitycznej (sem. 1)”; „Analiza matematyczna II (sem. 2)”; „Analiza matematyczna III (sem. 3)”; „Analiza matematyczna IV (sem. 4)”
2. **Osoba pytająca:** [przycisk: Analiza matematyczna I (sem. 1)]
   - **Asystent** (odpowiedz, 9,0 s): Aby zaliczyć przedmiot 'Analiza matematyczna I' na studiach pierwszego stopnia stacjonarnych na Wydziale Matematyki i Fizyki Stosowanej, należy spełnić następujące warunki: 1) Uczęszczać na zajęcia i zaliczyć obydwa sprawdziany pisemne na ćwiczeniach. Aktywność na ćwiczeniach może podnieść ocenę maksymalnie o jeden stopień. 2) Zdać egzamin pisemny lub ustny z całego materiału wykładu. Ocena końcowa jest ustalana na podstawie ocen z egzaminu i zaliczenia ćwiczeń. Terminy i szczegóły są ustalane przez prowadzących i podane w karcie zajęć.
   - Karty: Karta przedmiotu: Analiza matematyczna I (Matematyka)

### R8-01 ✓ — formularz: urlop → IOS

Profil USOS: Informatyka, I st., WEiI, rocznik 2024/2025.

1. **Osoba pytająca:** Skąd pobrać podanie o urlop dziekański?
   - **Asystent** (odpowiedz, 1,2 s): Formularz do pobrania ze strony WEiI: - Wniosek o urlop dziekański (docx) Linki do plików są na karcie „Formularze” poniżej.
   - Karty: Formularze: 1
2. **Osoba pytająca:** a o indywidualną organizację studiów?
   - Pytanie rozumiane jako: „Skąd pobrać wniosek o indywidualną organizację studiów?”
   - **Asystent** (odpowiedz, 2,5 s): Formularz do pobrania ze strony WEiI: - Wniosek o udzielenie zgody na indywidualną organizację studiów (IOS) (pdf) Linki do plików są na karcie „Formularze” poniżej.
   - Karty: Formularze: 1

### R8-02 ✓ — zagadnienia dyplomowe → studia I stopnia

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie są zagadnienia na egzamin dyplomowy?
   - **Asystent** (odpowiedz, 1,2 s): Na egzamin dyplomowy na kierunku Inżynieria i analiza danych, studia drugiego stopnia są 22 zagadnienia. Pełna lista z podziałem na bloki i linkami do źródeł wydziału jest na karcie poniżej.
   - Karty: Zagadnienia: FDP (22)
2. **Osoba pytająca:** a na studiach I stopnia?
   - Pytanie rozumiane jako: „Jakie są zagadnienia na egzamin dyplomowy na studiach pierwszego stopnia na kierunku Inżynieria i analiza danych?”
   - **Asystent** (odpowiedz, 3,1 s): Na egzamin dyplomowy na kierunku Inżynieria i analiza danych, studia pierwszego stopnia są 54 zagadnienia. Pełna lista z podziałem na bloki i linkami do źródeł wydziału jest na karcie poniżej.
   - Karty: Zagadnienia: FDP (54)

### R8-03 ✓ — opłata: bazy danych → algorytmy

Profil USOS: Informatyka, I st., WEiI, rocznik 2024/2025.

1. **Osoba pytająca:** Ile zapłacę za powtarzanie baz danych?
   - **Asystent** (odpowiedz, 1,7 s): Opłata za powtarzanie zajęć: - „Bazy danych” (semestr 4): 60 godz. (wykład 30, laboratorium 15, projekt/seminarium 15) × 23 zł = 1380 zł Zasada: liczba godzin powtarzanych zajęć × stawka godzinowa [4]. Stawka dla cyklu 2024/2025: 23 zł za godzinę [5]. Wysokość indywidualnej opłaty określa dziekan [21]; opłata nie zależy od punktów ECTS.
   - Karty: Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2024/2025; Wyliczenie opłaty
2. **Osoba pytająca:** a za algorytmy i struktury danych?
   - Pytanie rozumiane jako: „Ile zapłacę za powtarzanie zajęć z algorytmów i struktur danych?”
   - **Asystent** (odpowiedz, 2,7 s): Opłata za powtarzanie zajęć: - „Algorytmy i struktury danych” (semestr 2): 60 godz. (wykład 30, ćwiczenia 15, laboratorium 15) × 23 zł = 1380 zł Zasada: liczba godzin powtarzanych zajęć × stawka godzinowa [5]. Stawka dla cyklu 2024/2025: 23 zł za godzinę [1]. Wysokość indywidualnej opłaty określa dziekan [15]; opłata nie zależy od punktów ECTS.
   - Karty: Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2024/2025; Wyliczenie opłaty

### R8-04 ✓ — warunek → formularz

Profil USOS: Logistyka, I st., WZ, rocznik 2024/2025.

1. **Osoba pytająca:** Jak dostać wpis warunkowy?
   - **Asystent** (odpowiedz, 12,0 s): Aby dostać wpis warunkowy, musisz złożyć wniosek do dziekana o powtórzenie niezaliczonych zajęć. Dług dopuszczalny nie może przekroczyć 8 punktów ECTS w semestrze, chyba że dziekan wyrazi zgodę na większy dług w uzasadnionych przypadkach. Musisz też uiścić opłatę za powtarzanie zajęć, chyba że dotyczy to pracy dyplomowej lub praktyki zawodowej.
2. **Osoba pytająca:** a skąd pobrać wniosek o wpis warunkowy?
   - Pytanie rozumiane jako: „Skąd pobrać wniosek o wpis warunkowy?”
   - **Asystent** (odpowiedz, 2,5 s): Formularz do pobrania ze strony WZ: - Wniosek o rejestrację z długiem dopuszczalnym (docx) Linki do plików są na karcie „Formularze” poniżej.
   - Karty: Formularze: 1

### R8-05 ✓ — karta przedmiotu → literatura

Profil USOS: Technologia chemiczna, I st., WCh, rocznik 2025/2026.

1. **Osoba pytająca:** Jak zaliczyć chemię fizyczną?
   - Pytanie rozumiane jako: „Jak zaliczyć przedmiot „chemię fizyczną”?”
   - **Asystent** (odpowiedz, 11,6 s): Aby zaliczyć przedmiot 'chemia fizyczna' na studiach pierwszego stopnia, stacjonarnych na Wydziale Chemicznym w cyklu kształcenia 2025/2026, należy zdać egzamin pisemny obejmujący zakres materiału wykładu i ćwiczeń rachunkowych. Egzamin składa się z części teoretycznej oraz zadań rachunkowych. Ocena zależy od ilości zdobytych punktów: 3,0 (50,0%-66,1%), 3,5 (66,2%-75,1%), 4,0 (75,2%-85,1%), 4,5 (85,2%-94,1%), 5,0 (94,2%-100%). Podczas egzaminu nie można korzystać z materiałów pomocniczych.
   - Karty: Karta przedmiotu: Chemia fizyczna (Technologia chemiczna)
2. **Osoba pytająca:** a jaka jest literatura?
   - Pytanie rozumiane jako: „Jaka jest literatura do przedmiotu 'chemia fizyczna' (studia pierwszego stopnia, stacjonarne, rocznik 2025/2026)?”
   - **Asystent** (odpowiedz, 16,7 s): Literatura do przedmiotu 'chemia fizyczna' na studiach pierwszego stopnia, stacjonarnych, rocznik 2025/2026 na Wydziale Chemicznym Politechniki Rzeszowskiej obejmuje następujące pozycje: 1. Peter Atkins, Julio de Paula, James Keeler - 'Chemia Fizyczna', PWN Warszawa, 2022. 2. P.W. Atkins - 'Podstawy chemii fizycznej', PWN, Warszawa, 2009. 3. P.W. Atkins, C.A. Trapp - 'Chemia fizyczna. Zbiór zadań z rozwiązaniami', PWN, Warszawa, 2009. 4. R. Chang - 'Physical Chemistry for the Chemical and Biological Sciences', University Science Books, Sausalito, CA, 2000. Literatura wykorzystywana podczas zajęć ćwiczeniowych/laboratoryjnych: 1. P.W. Atkins, C.A. Trapp - 'Chemia Fizyczna, Zbiór zadań z rozwiązaniami', PWN Warszawa, 2009. 2. H.E. Avery, D.J. Shaw - 'Ćwiczenia rachunkowe z chemii fizycznej', PWN Warszawa, 1974. 3. A.W. Adamson - 'Zadania z chemii fizycznej', PWN Warszawa, 1978. 4. J. Demic…
   - Etapy: analiza 1,9 s, wyszukiwanie 0,6 s, weryfikacja 0,1 s, odpowiedz 10,1 s
   - Karty: Karta przedmiotu: Chemia fizyczna (Technologia chemiczna)

### R8-06 ✓ — karta przedmiotu → prowadzący

Profil USOS: Lotnictwo i kosmonautyka, I st., WBMiL, rocznik 2024/2025.

1. **Osoba pytająca:** Jak zaliczyć mechanikę płynów?
   - Pytanie rozumiane jako: „Jak zaliczyć przedmiot „mechanika płynów”?”
   - **Asystent** (odpowiedz, 18,1 s): Aby zaliczyć przedmiot 'mechanika płynów' na kierunku Lotnictwo i kosmonautyka, studia pierwszego stopnia, stacjonarne, cykl kształcenia 2024/2025, należy uzyskać pozytywne oceny z wykładu, ćwiczeń i laboratorium. Ocena końcowa jest średnią ważoną: 0,4 z wykładu, 0,3 z ćwiczeń i 0,3 z laboratorium. Warunkiem zaliczenia jest zdobycie odpowiedniej liczby punktów z każdej formy zajęć, zgodnie z podanymi progami punktowymi.
   - Etapy: analiza 2,0 s, wyszukiwanie 1,0 s, weryfikacja 0,1 s, odpowiedz 12,5 s
   - Karty: Karta przedmiotu: Mechanika płynów (Lotnictwo i kosmonautyka)
2. **Osoba pytająca:** a kto prowadzi ten przedmiot?
   - Pytanie rozumiane jako: „Kto prowadzi przedmiot „mechanika płynów”?”
   - **Asystent** (odpowiedz, 0,0 s): Przedmiot „Mechanika płynów” (Lotnictwo i kosmonautyka, semestr 3) — według karty przedmiotu KRK: - koordynator: dr inż. Małgorzata Kmiotek, dr Adrian Kordos
   - Karty: Karta przedmiotu: Mechanika płynów (Lotnictwo i kosmonautyka)

### R8-07 ✓ — obiegówka → po obronie

Profil USOS: Zarządzanie i inżynieria produkcji, I st., WMT, rocznik 2025/2026.

1. **Osoba pytająca:** Gdzie znajdę obiegówkę?
   - **Asystent** (odpowiedz, 8,5 s): Elektroniczna karta obiegowa jest dostępna w systemie USOSweb. Instrukcje dotyczące jej wypełnienia i potwierdzenia znajdziesz na stronach: https://usos.prz.edu.pl/instrukcja_udzielania_odpowiedzi_na_pytania_obiegowki.pdf oraz https://usos.prz.edu.pl/instrukcja_wydawania_obiegowki_przez_pracownikow_dziekanatow.pdf [3].
2. **Osoba pytająca:** a kiedy trzeba ją złożyć?
   - Pytanie rozumiane jako: „Do kiedy należy złożyć elektroniczną kartę obiegową na Politechnice Rzeszowskiej?”
   - **Asystent** (odpowiedz, 10,2 s): Elektroniczną kartę obiegową należy złożyć najpóźniej na trzy dni robocze przed wyznaczonym terminem egzaminu dyplomowego [3]. Karta potwierdza uregulowanie zobowiązań wobec Biblioteki Politechniki Rzeszowskiej [5].

### R8-08 ✓ — praktyki → godziny w programie

Profil USOS: Budownictwo, I st., WBIŚiA, rocznik 2024/2025.

1. **Osoba pytająca:** Ile godzin praktyki zawodowej jest na moim kierunku?
   - **Asystent** (odpowiedz, 6,8 s): Na kierunku Budownictwo, studia pierwszego stopnia, stacjonarne, Wydział Budownictwa, Inżynierii Środowiska i Architektury, praktyka zawodowa jest zaplanowana na 7 semestr i obejmuje 5 ECTS. Zgodnie z programem studiów, praktyka budowlana nie ma przypisanej liczby godzin (0 godz.), ale jest wymagana do zaliczenia. Szczegóły dotyczące wymiaru godzinowego praktyki zawodowej na tym kierunku nie są określone w podanych przepisach, ale z danych programu studiów wynika, że praktyka jest integralną częścią kształcenia i musi być zaliczona.
   - Karty: Program studiów: Budownictwo, pierwszego stopnia, stacjonarne, 2024/2025
2. **Osoba pytająca:** a w którym semestrze?
   - Pytanie rozumiane jako: „W którym semestrze odbywa się praktyka zawodowa na kierunku Budownictwo, studia pierwszego stopnia, stacjonarne, Wydział Budownictwa, Inżynierii Środowiska i Architektury?”
   - **Asystent** (odpowiedz, 11,6 s): Praktyka zawodowa na kierunku Budownictwo, studia pierwszego stopnia, stacjonarne, Wydział Budownictwa, Inżynierii Środowiska i Architektury, odbywa się w 7 semestrze. Zgodnie z programem studiów, praktyka budowlana jest zaplanowana na 7 semestr i ma wymiar 5 ECTS.
   - Karty: Program studiów: Budownictwo, pierwszego stopnia, stacjonarne, 2024/2025

## Pytania jednoturowe

| Id | Pytanie | Rodzaj | Czas | Karty | Wynik |
|---|---|---|---:|---|---|
| K1-01d | Jakie zajęcia ma na 1 semestrze mój kolega z architektury I stopnia? | odpowiedz | 1,8 | Program studiów: Architektura, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-01m | Jakie przedmioty są na 1 semestrze na architekturze I stopnia? | odpowiedz | 1,3 | Program studiów: Architektura, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-02d | Jakie zajęcia ma na 1 semestrze mój kolega z automatyki i robotyki I stopnia? | odpowiedz | 1,4 | Program studiów: Automatyka i robotyka, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-02m | Jakie przedmioty są na 1 semestrze na automatyce i robotyce I stopnia? | odpowiedz | 1,3 | Program studiów: Automatyka i robotyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-03d | Jakie zajęcia ma na 1 semestrze mój kolega z bezpieczeństwa wewnętrznego I stopnia? | odpowiedz | 1,4 | Program studiów: Bezpieczeństwo wewnętrzne, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-03m | Jakie przedmioty są na 1 semestrze na bezpieczeństwie wewnętrznym I stopnia? | odpowiedz | 1,5 | Program studiów: Bezpieczeństwo wewnętrzne, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-04d | Jakie zajęcia ma na 1 semestrze mój kolega z biotechnologii I stopnia? | odpowiedz | 1,6 | Program studiów: Biotechnologia, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-04m | Jakie przedmioty są na 1 semestrze na biotechnologii I stopnia? | odpowiedz | 1,2 | Program studiów: Biotechnologia, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-05d | Jakie zajęcia ma na 1 semestrze mój kolega z budownictwa I stopnia? | odpowiedz | 1,3 | Program studiów: Budownictwo, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-05m | Jakie przedmioty są na 1 semestrze na budownictwie I stopnia? | odpowiedz | 1,3 | Program studiów: Budownictwo, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-06d | Jakie zajęcia ma na 1 semestrze mój kolega z Chemical Engineering and Technology I stopnia | odpowiedz | 1,4 | Program studiów: Chemical Engineering and Technology, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-06m | Jakie przedmioty są na 1 semestrze na Chemical Engineering and Technology I stopnia? | odpowiedz | 1,3 | Program studiów: Chemical Engineering and Technology, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-07d | Jakie zajęcia ma na 1 semestrze mój kolega z Civil engineering I stopnia? | odpowiedz | 1,3 | Program studiów: Civil engineering, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-07m | Jakie przedmioty są na 1 semestrze na Civil engineering I stopnia? | odpowiedz | 1,2 | Program studiów: Civil engineering, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-08d | Jakie zajęcia ma na 1 semestrze mój kolega z Clean Energy II stopnia? | odpowiedz | 1,3 | Program studiów: Clean Energy, drugiego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-08m | Jakie przedmioty są na 1 semestrze na Clean Energy II stopnia? | odpowiedz | 1,2 | Program studiów: Clean Energy, drugiego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-09d | Jakie zajęcia ma na 1 semestrze mój kolega z elektromobilności I stopnia? | odpowiedz | 1,4 | Program studiów: Elektromobilność, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-09m | Jakie przedmioty są na 1 semestrze na elektromobilności I stopnia? | odpowiedz | 1,3 | Program studiów: Elektromobilność, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-10d | Jakie zajęcia ma na 1 semestrze mój kolega z elektroniki i telekomunikacji I stopnia? | odpowiedz | 1,4 | Program studiów: Elektronika i telekomunikacja, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-10m | Jakie przedmioty są na 1 semestrze na elektronice i telekomunikacji I stopnia? | odpowiedz | 6,1 | Program studiów: Elektronika i telekomunikacja, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-11d | Jakie zajęcia ma na 1 semestrze mój kolega z elektrotechniki I stopnia? | odpowiedz | 1,3 | Program studiów: Elektrotechnika, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-11m | Jakie przedmioty są na 1 semestrze na elektrotechnice I stopnia? | odpowiedz | 1,2 | Program studiów: Elektrotechnika, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-12d | Jakie zajęcia ma na 1 semestrze mój kolega z energetyki I stopnia? | odpowiedz | 1,3 | Program studiów: Energetyka, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-12m | Jakie przedmioty są na 1 semestrze na energetyce I stopnia? | odpowiedz | 1,2 | Program studiów: Energetyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-13d | Jakie zajęcia ma na 1 semestrze mój kolega z finansów i rachunkowości I stopnia? | odpowiedz | 1,4 | Program studiów: Finanse i rachunkowość, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-13m | Jakie przedmioty są na 1 semestrze na finansach i rachunkowości I stopnia? | odpowiedz | 1,3 | Program studiów: Finanse i rachunkowość, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-14d | Jakie zajęcia ma na 1 semestrze mój kolega z geodezji i planowania przestrzennego I stopni | odpowiedz | 1,4 | Program studiów: Geodezja i planowanie przestrzenne, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-14m | Jakie przedmioty są na 1 semestrze na geodezji i planowaniu przestrzennym I stopnia? | odpowiedz | 1,4 | Program studiów: Geodezja i planowanie przestrzenne, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-15d | Jakie zajęcia ma na 1 semestrze mój kolega z informatyki I stopnia? | odpowiedz | 1,3 | Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-15m | Jakie przedmioty są na 1 semestrze na informatyce I stopnia? | odpowiedz | 1,5 | Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-16d | Jakie zajęcia ma na 1 semestrze mój kolega z inteligentnych systemów i technologii produkc | odpowiedz | 1,4 | Program studiów: Inteligentne systemy i technologie produkcji, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-16m | Jakie przedmioty są na 1 semestrze na inteligentnych systemach i technologiach produkcji I | odpowiedz | 1,4 | Program studiów: Inteligentne systemy i technologie produkcji, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-17d | Jakie zajęcia ma na 1 semestrze mój kolega z inżynierii chemicznej i procesowej I stopnia? | odpowiedz | 1,4 | Program studiów: Inżynieria chemiczna i procesowa, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-17m | Jakie przedmioty są na 1 semestrze na inżynierii chemicznej i procesowej I stopnia? | odpowiedz | 1,4 | Program studiów: Inżynieria chemiczna i procesowa, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-18d | Jakie zajęcia ma na 1 semestrze mój kolega z inżynierii farmaceutycznej I stopnia? | odpowiedz | 1,4 | Program studiów: Inżynieria farmaceutyczna, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-18m | Jakie przedmioty są na 1 semestrze na inżynierii farmaceutycznej I stopnia? | odpowiedz | 1,3 | Program studiów: Inżynieria farmaceutyczna, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-19d | Jakie zajęcia ma na 1 semestrze mój kolega z inżynierii i analizy danych I stopnia? | odpowiedz | 1,4 | Program studiów: Inżynieria i analiza danych, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-19m | Jakie przedmioty są na 1 semestrze na inżynierii i analizie danych I stopnia? | odpowiedz | 1,4 | Program studiów: Inżynieria i analiza danych, pierwszego stopnia, stacjonarne, 2024/2025, semestr 1 | ✓ |
| K1-20d | Jakie zajęcia ma na 1 semestrze mój kolega z inżynierii materiałowej I stopnia? | odpowiedz | 1,3 | Program studiów: Inżynieria materiałowa, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-20m | Jakie przedmioty są na 1 semestrze na inżynierii materiałowej I stopnia? | odpowiedz | 1,3 | Program studiów: Inżynieria materiałowa, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-21d | Jakie zajęcia ma na 1 semestrze mój kolega z inżynierii mechanicznej I stopnia? | odpowiedz | 1,3 | Program studiów: Inżynieria mechaniczna, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-21m | Jakie przedmioty są na 1 semestrze na inżynierii mechanicznej I stopnia? | odpowiedz | 2,0 | Program studiów: Inżynieria mechaniczna, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-22d | Jakie zajęcia ma na 1 semestrze mój kolega z inżynierii procesów biznesowych I stopnia? | odpowiedz | 1,3 | Program studiów: Inżynieria procesów biznesowych, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-22m | Jakie przedmioty są na 1 semestrze na inżynierii procesów biznesowych I stopnia? | odpowiedz | 1,4 | Program studiów: Inżynieria procesów biznesowych, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-23d | Jakie zajęcia ma na 1 semestrze mój kolega z inżynierii w medycynie I stopnia? | odpowiedz | 1,4 | Program studiów: Inżynieria w medycynie, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-23m | Jakie przedmioty są na 1 semestrze na inżynierii w medycynie I stopnia? | odpowiedz | 1,3 | Program studiów: Inżynieria w medycynie, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-24d | Jakie zajęcia ma na 1 semestrze mój kolega z inżynierii wzornictwa przemysłowego I stopnia | odpowiedz | 1,6 | Program studiów: Inżynieria wzornictwa przemysłowego, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-24m | Jakie przedmioty są na 1 semestrze na inżynierii wzornictwa przemysłowego I stopnia? | odpowiedz | 1,5 | Program studiów: Inżynieria wzornictwa przemysłowego, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-25d | Jakie zajęcia ma na 1 semestrze mój kolega z inżynierii środków transportu I stopnia? | odpowiedz | 1,4 | Program studiów: Inżynieria środków transportu, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-25m | Jakie przedmioty są na 1 semestrze na inżynierii środków transportu I stopnia? | odpowiedz | 1,4 | Program studiów: Inżynieria środków transportu, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-26d | Jakie zajęcia ma na 1 semestrze mój kolega z inżynierii środowiska I stopnia? | odpowiedz | 1,4 | Program studiów: Inżynieria środowiska, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-26m | Jakie przedmioty są na 1 semestrze na inżynierii środowiska I stopnia? | odpowiedz | 1,3 | Program studiów: Inżynieria środowiska, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-27d | Jakie zajęcia ma na 1 semestrze mój kolega z logistyki I stopnia? | odpowiedz | 1,3 | Program studiów: Logistyka, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-27m | Jakie przedmioty są na 1 semestrze na logistyce I stopnia? | odpowiedz | 1,2 | Program studiów: Logistyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-28d | Jakie zajęcia ma na 1 semestrze mój kolega z lotnictwa i kosmonautyki I stopnia? | odpowiedz | 1,4 | Program studiów: Lotnictwo i kosmonautyka, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-28m | Jakie przedmioty są na 1 semestrze na lotnictwie i kosmonautyce I stopnia? | odpowiedz | 1,3 | Program studiów: Lotnictwo i kosmonautyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-29d | Jakie zajęcia ma na 1 semestrze mój kolega z matematyki I stopnia? | odpowiedz | 1,3 | Program studiów: Matematyka, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-29m | Jakie przedmioty są na 1 semestrze na matematyce I stopnia? | odpowiedz | 1,2 | Program studiów: Matematyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-30d | Jakie zajęcia ma na 1 semestrze mój kolega z mechaniki i budowy maszyn I stopnia? | odpowiedz | 1,3 | Program studiów: Mechanika i budowa maszyn, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-30m | Jakie przedmioty są na 1 semestrze na mechanice i budowie maszyn I stopnia? | odpowiedz | 1,2 | Program studiów: Mechanika i budowa maszyn, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-31d | Jakie zajęcia ma na 1 semestrze mój kolega z mechatroniki I stopnia? | odpowiedz | 1,2 | Program studiów: Mechatronika, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-31m | Jakie przedmioty są na 1 semestrze na mechatronice I stopnia? | odpowiedz | 1,3 | Program studiów: Mechatronika, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-32d | Jakie zajęcia ma na 1 semestrze mój kolega z Modern Management I stopnia? | odpowiedz | 1,3 | Program studiów: Modern Management, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-32m | Jakie przedmioty są na 1 semestrze na Modern Management I stopnia? | odpowiedz | 1,2 | Program studiów: Modern Management, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-33d | Jakie zajęcia ma na 1 semestrze mój kolega z nowoczesnych materiałów lotniczych I stopnia? | odpowiedz | 1,6 | Program studiów: Nowoczesne materiały lotnicze, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-33m | Jakie przedmioty są na 1 semestrze na nowoczesnych materiałach lotniczych I stopnia? | odpowiedz | 1,4 | Program studiów: Nowoczesne materiały lotnicze, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-34d | Jakie zajęcia ma na 1 semestrze mój znajomy ze Szkoły Doktorskiej? | odpowiedz | 1,3 | Program studiów: Szkoła Doktorska, szkoła doktorska, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-34m | Jakie przedmioty są na 1 semestrze w Szkole Doktorskiej? | odpowiedz | 1,3 | Program studiów: Szkoła Doktorska, szkoła doktorska, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-35d | Jakie zajęcia ma na 1 semestrze mój kolega z technologii chemicznej I stopnia? | odpowiedz | 1,3 | Program studiów: Technologia chemiczna, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-35m | Jakie przedmioty są na 1 semestrze na technologii chemicznej I stopnia? | odpowiedz | 1,2 | Program studiów: Technologia chemiczna, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-36d | Jakie zajęcia ma na 1 semestrze mój kolega z technologii wodorowych II stopnia? | odpowiedz | 1,3 | Program studiów: Technologie wodorowe, drugiego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-36m | Jakie przedmioty są na 1 semestrze na technologiach wodorowych II stopnia? | odpowiedz | 1,3 | Program studiów: Technologie wodorowe, drugiego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-37d | Jakie zajęcia ma na 1 semestrze mój kolega z transportu I stopnia? | odpowiedz | 1,2 | Program studiów: Transport, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-37m | Jakie przedmioty są na 1 semestrze na transporcie I stopnia? | odpowiedz | 1,2 | Program studiów: Transport, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-38d | Jakie zajęcia ma na 1 semestrze mój kolega z zarządzania I stopnia? | odpowiedz | 1,3 | Program studiów: Zarządzanie, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-38m | Jakie przedmioty są na 1 semestrze na zarządzaniu I stopnia? | odpowiedz | 1,3 | Program studiów: Zarządzanie, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-S01 | Jakie przedmioty są na 1 semestrze na infie I stopnia? | odpowiedz | 1,2 | Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-S02 | Jakie zajęcia są na 1 semestrze na AiR I stopnia? | odpowiedz | 1,2 | Program studiów: Automatyka i robotyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-S04 | Jakie przedmioty są na 1 semestrze na MiBM I stopnia? | odpowiedz | 1,2 | Program studiów: Mechanika i budowa maszyn, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-S05 | Jakie zajęcia ma na 1 semestrze koleżanka z LiK I stopnia? | odpowiedz | 1,2 | Program studiów: Lotnictwo i kosmonautyka, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-S06 | Jakie zajęcia ma na 1 semestrze mój wspólokator z budownictwa I stopnia? | odpowiedz | 1,3 | Program studiów: Budownictwo, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-S07 | Jakie przedmioty są na 1 semestrze na architektóry I stopnia? | odpowiedz | 1,2 | Program studiów: Architektura, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-S08 | Jakie przedmioty są na 1 semestrze na logistyce I stopnia? | odpowiedz | 0,2 | Program studiów: Logistyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-S09 | Jakie zajęcia ma na 1 semestrze kolega z budowlanki I stopnia? | odpowiedz | 1,2 | Program studiów: Budownictwo, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-S10 | Jakie przedmioty są na 1 semestrze na matmie I stopnia? | odpowiedz | 1,7 | Program studiów: Matematyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-S11 | Jakie zajęcia ma na 1 semestrze brat z elektryka I stopnia? | odpowiedz | 1,2 | Program studiów: Elektrotechnika, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-S12 | Jakie zajęcia ma na 1 semestrze siostra z biotechu I stopnia? | odpowiedz | 1,2 | Program studiów: Biotechnologia, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-S13 | Jakie zajęcia ma na 1 semestrze chłopak, który studiuje na kierunku inforamtyka I stopnia? | odpowiedz | 1,3 | Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-S14 | Jakie zajęcia ma na 1 semestrze dziewczyna z finansów I stopnia? | odpowiedz | 1,3 | Program studiów: Finanse i rachunkowość, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| P3-01 | Jak zaliczyć bazy danych? | odpowiedz | 10,4 | Karta przedmiotu: Bazy danych (Informatyka) | ✓ |
| P3-02 | Jak zaliczyć teorię obwodów? | odpowiedz | 10,4 | Karta przedmiotu: Teoria obwodów (Elektrotechnika) | ✓ |
| P3-03 | Jak zaliczyć podstawy robotyki? | odpowiedz | 11,1 | Karta przedmiotu: Podstawy robotyki (Automatyka i robotyka) | ✓ |
| P3-04 | Jak zaliczyć logistykę produkcji? | odpowiedz | 10,7 | Karta przedmiotu: Logistyka zaopatrzenia i produkcji (Logistyka) | ✓ |
| P3-05 | Jak zaliczyć rachunkowość finansową? | odpowiedz | 15,6 | Karta przedmiotu: Rachunkowość finansowa I (Finanse i rachunkowość); Karta przedmiotu: Rachunkowość finansowa II (Finans | ✓ |
| P3-06 | Jak zaliczyć mikroekonomię? | odpowiedz | 12,8 | Karta przedmiotu: Mikroekonomia (Zarządzanie) | ✓ |
| P3-07 | Jak zaliczyć chemię fizyczną? | odpowiedz | 1,8 | Karta przedmiotu: Chemia fizyczna (Technologia chemiczna) | ✓ |
| P3-08 | Jak zaliczyć mikrobiologię ogólną? | odpowiedz | 19,3 | Karta przedmiotu: Mikrobiologia ogólna (Biotechnologia) | ✓ |
| P3-09 | Jak zaliczyć chemię organiczną? | odpowiedz | 12,5 | Karta przedmiotu: Chemia organiczna (Inżynieria farmaceutyczna) | ✓ |
| P3-10 | Jak zaliczyć wytrzymałość materiałów? | odpowiedz | 11,6 | Karta przedmiotu: Wytrzymałość materiałów (Budownictwo) | ✓ |
| P3-11 | Jak zaliczyć historię architektury? | dopytanie | 4,2 |  | ✓ |
| P3-12 | Jak zaliczyć mechanikę płynów? | odpowiedz | 7,5 | Karta przedmiotu: Mechanika płynów (Inżynieria środowiska) | ✓ |
| P3-13 | Jak zaliczyć analizę matematyczną 1? | odpowiedz | 12,8 | Karta przedmiotu: Analiza matematyczna 1 (Matematyka) | ✓ |
| P3-14 | Jak zaliczyć statystykę wielowymiarową? | odpowiedz | 10,7 | Karta przedmiotu: Statystyka wielowymiarowa (Inżynieria i analiza danych) | ✓ |
| P3-15 | Jak zaliczyć fizykę 1? | odpowiedz | 12,1 | Karta przedmiotu: Fizyka I (Inżynieria w medycynie) | ✓ |
| P3-16 | Jak zaliczyć podstawy zarządzania? | odpowiedz | 14,3 | Karta przedmiotu: Podstawy zarządzania (Zarządzanie i inżynieria produkcji) | ✓ |
| P3-17 | Jak zaliczyć grafikę inżynierską 1? | odpowiedz | 11,2 | Karta przedmiotu: Grafika inżynierska 1 (Mechanika i budowa maszyn) | ✓ |
| P3-18 | Jak zaliczyć obróbkę ubytkową? | odpowiedz | 11,9 | Karta przedmiotu: Obróbka ubytkowa (Inteligentne systemy i technologie produkcji) | ✓ |
| P3-19 | Jak zaliczyć fizykę 1? | odpowiedz | 7,1 | Karta przedmiotu: Fizyka 1 (Lotnictwo i kosmonautyka) | ✓ |
| P3-20 | Jak zaliczyć termodynamikę? | odpowiedz | 9,4 | Karta przedmiotu: Termodynamika (Mechatronika) | ✓ |
| P3-21 | Jak zaliczyć wytrzymałość materiałów? | odpowiedz | 7,4 | Karta przedmiotu: Wytrzymałość materiałów 1 (Mechanika i budowa maszyn); Karta przedmiotu: Wytrzymałość materiałów 2 (Me | ✓ |
| P4-01 | Jaka jest literatura do algorytmów i struktur danych? | odpowiedz | 10,0 | Karta przedmiotu: Algorytmy i struktury danych (Informatyka) | ✓ |
| P4-02 | Jaka jest literatura do podstaw gospodarki magazynowej? | odpowiedz | 12,4 | Karta przedmiotu: Podstawy gospodarki magazynowej (Logistyka) | ✓ |
| P4-03 | Jaka jest literatura do mikrobiologii ogólnej? | odpowiedz | 8,3 | Karta przedmiotu: Mikrobiologia ogólna (Biotechnologia) | ✓ |
| P4-04 | Jaka jest literatura do mechaniki budowli? | odpowiedz | 13,2 | Karta przedmiotu: Mechanika budowli (Budownictwo) | ✓ |
| P4-05 | Jaka jest literatura do analizy matematycznej 1? | odpowiedz | 16,8 | Karta przedmiotu: Analiza matematyczna 1 (Matematyka) | ✓ |
| P4-06 | Jaka jest literatura do podstaw zarządzania? | odpowiedz | 10,3 | Karta przedmiotu: Podstawy zarządzania (Zarządzanie i inżynieria produkcji) | ✓ |
| P4-07 | Jaka jest literatura do mechaniki lotu? | odpowiedz | 12,9 | Karta przedmiotu: Mechanika lotu 1 (Lotnictwo i kosmonautyka); Karta przedmiotu: Mechanika lotu 2 (Lotnictwo i kosmonaut | ✓ |
| P5-01 | Kto prowadzi bazy danych na informatyce I stopnia? | odpowiedz | 1,3 | Karta przedmiotu: Bazy danych (Informatyka) | ✓ |
| P5-02 | Kto prowadzi mikrobiologię ogólną na biotechnologii I stopnia? | odpowiedz | 1,4 | Karta przedmiotu: Mikrobiologia ogólna (Biotechnologia) | ✓ |
| P5-03 | Kto prowadzi historię matematyki? | odpowiedz | 1,2 | Prowadzący przedmiotu: Przedmiot wybieralny II - Historia matematyki (Inżynieria i analiza danych (II st., stacjonarne)) | ✓ |
| P5-04 | Kto jest koordynatorem statystyki wielowymiarowej? | odpowiedz | 1,2 | Prowadzący przedmiotu: Statystyka wielowymiarowa (Inżynieria i analiza danych (II st., stacjonarne)) | ✓ |
| P5-05 | Jakie przedmioty prowadzi dr Stecko? | odpowiedz | 1,1 | Prowadzący: dr Justyna Stecko (25 przedmiotów) | ✓ |
| P5-06 | Jakie przedmioty prowadzi prof. Rogalski w tym semestrze? | odpowiedz | 1,3 | Prowadzący: prof. dr hab. inż. Tomasz Rogalski (25 przedmiotów, semestr zimowy 2026/27) | ✓ |
| P5-07 | Czego uczy dr Chmielowiec? | odpowiedz | 1,2 | Prowadzący: dr Andrzej Chmielowiec (25 przedmiotów) | ✓ |
| P6-01 | Jakie są zagadnienia na egzamin dyplomowy? | odpowiedz | 0,3 | Zagadnienia: FDP (22) | ✓ |
| P6-02 | Jakie są zagadnienia na egzamin dyplomowy? | odpowiedz | 0,2 | Zagadnienia: EF (22) | ✓ |
| P6-03 | Jakie są zagadnienia na egzamin dyplomowy? | odpowiedz | 0,2 | Zagadnienia: ZL (100) | ✓ |
| P6-04 | Jakie są zagadnienia na egzamin dyplomowy? | odpowiedz | 0,2 | Zagadnienia: BB (161) | ✓ |
| P6-05 | Jakie są zagadnienia na egzamin dyplomowy? | odpowiedz | 0,2 | Zagadnienia: CC (117) | ✓ |
| P6-06 | Jakie są zagadnienia na egzamin dyplomowy? | odpowiedz | 0,2 | Zagadnienia: ML (229) | ✓ |
| P6-07 | Jakie są zagadnienia na egzamin dyplomowy? | odpowiedz | 0,2 | Zagadnienia: KP (77) | ✓ |
| P7-01 | Skąd pobrać wniosek o indywidualną organizację studiów? | odpowiedz | 1,6 | Formularze: 1 | ✓ |
| P7-02 | Gdzie znajdę podanie o urlop od zajęć? | odpowiedz | 1,1 | Formularze: 1 | ✓ |
| P7-03 | Jaki wniosek złożyć o wpis warunkowy? | odpowiedz | 13,3 | Formularze: 1 | ✓ |
| P7-04 | Skąd wziąć formularz zgody na powtarzanie przedmiotu? | odpowiedz | 1,2 | Formularze: 1 | ✓ |
| P7-05 | Gdzie jest wniosek o przedłużenie terminu złożenia pracy dyplomowej? | odpowiedz | 1,3 | Formularze: 1 | ✓ |
| P7-06 | Skąd pobrać podanie o urlop zdrowotny? | odpowiedz | 1,0 | Formularze: 1 | ✓ |
| P7-07 | Gdzie znajdę wniosek o zmianę tematu pracy dyplomowej? | odpowiedz | 11,6 | Formularze: 1 | ✓ |
| P8-01 | Jak dostać zwolnienie z WF? | wyjątek | 3,8 |  | ✗ wyjątek: Error code: 402 - Insufficient wallet balance. Please add credits to your account. |
| P8-02 | Ile wynosi kara za przetrzymanie książki z biblioteki? | wyjątek | 0,1 |  | ✗ wyjątek: Error code: 402 - Insufficient wallet balance. Please add credits to your account. |
| P8-03 | Gdzie załatwić obiegówkę po obronie? | wyjątek | 0,3 |  | ✗ wyjątek: Error code: 402 - Insufficient wallet balance. Please add credits to your account. |
| P8-04 | Czy CJO prowadzi lektorat z angielskiego dla studentów II stopnia? | wyjątek | 0,3 |  | ✗ wyjątek: Error code: 402 - Insufficient wallet balance. Please add credits to your account. |
| P8-05 | Ile semestrów trwa kształcenie w Szkole Doktorskiej? | wyjątek | 0,1 |  | ✗ wyjątek: Error code: 402 - Insufficient wallet balance. Please add credits to your account. |
| P9-01 | Ile zapłacę za powtarzanie baz danych? | odpowiedz | 0,5 | Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2024/2025; Wyliczenie opłaty | ✓ |
| P9-02 | Ile kosztuje powtarzanie statystyki wielowymiarowej? | odpowiedz | 0,5 | Program studiów: Inżynieria i analiza danych, drugiego stopnia, stacjonarne, 2025/2026; Wyliczenie opłaty | ✓ |
| P9-03 | Ile zapłacę za powtarzanie logistyki produkcji? | odpowiedz | 0,6 | Program studiów: Logistyka, pierwszego stopnia, stacjonarne, 2024/2025; Wyliczenie opłaty | ✓ |
| P9-04 | Ile wynosi opłata za powtarzanie chemii fizycznej? | odpowiedz | 0,5 | Program studiów: Technologia chemiczna, pierwszego stopnia, stacjonarne, 2025/2026; Wyliczenie opłaty | ✓ |
| P9-05 | Ile zapłacę, jeśli będę powtarzać wytrzymałość materiałów? | odpowiedz | 0,4 | Program studiów: Budownictwo, pierwszego stopnia, stacjonarne, 2025/2026; Wyliczenie opłaty | ✓ |
| P9-06 | Ile kosztuje powtórka podstaw zarządzania? | odpowiedz | 0,4 | Program studiów: Zarządzanie i inżynieria produkcji, pierwszego stopnia, stacjonarne, 2025/2026; Wyliczenie opłaty | ✓ |
| P9-07 | Ile zapłacę za powtarzanie fizyki 1? | odpowiedz | 0,5 | Program studiów: Lotnictwo i kosmonautyka, pierwszego stopnia, stacjonarne, 2025/2026; Wyliczenie opłaty | ✓ |
| P9-08 | Ile zapłacę za powtarzanie 30 godzin wykładu? | odpowiedz | 0,3 | Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2024/2025; Wyliczenie opłaty | ✓ |
