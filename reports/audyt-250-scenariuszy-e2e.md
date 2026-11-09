# Audyt 250+ scenariuszy End-to-End z Bielikiem (magazyn studiów, rozmowy, dopytanie)

Data przebiegu: 2026-11-09 (dzień w scenariuszach: 2026-11-09, semestr zimowy 2026/27). Model: Bielik przez API, prawdziwe wyszukiwanie przepisów, magazyn `data/studia.sqlite`.

Każda tura przechodzi przez cały potok asystenta (`Assistant.ask`) z historią rozmowy jak w aplikacji; kliknięcie przycisku wysyła pełne pytanie z wyborem (pole `wybor`). Kontrole: oczekiwane karty i dane, przyciski, brak profilu przy pytaniu o inną osobę, brak odmowy przy kartach danych (fałszywa stopka „Asystent zna regulaminy…”), brak sprzeczności nazwy kierunku między tekstem a kartą, czas odpowiedzi do 25 s. Ten sam zestaw bez modelu (atrapy): `pytest tests/test_audyt_250.py`.

## Wynik

- Scenariusze: **252/252** bez problemów (rozmowy wieloturowe: 101, tur: 446).
- Odpowiedzi modelu: 393; czas mediana 10,2 s, maksimum 22,1 s, powyżej 25 s: 0.
- Odpowiedzi z danych karty po przekroczeniu czasu przez model: 7.
- Dopytania: 53; odmowy: 0; błędy: 0.
- Fałszywa stopka przy kartach danych: 0; sprzeczność nazwy kierunku: 0.

## Kategorie

| Kategoria | Scenariusze | Bez problemów | Tury |
|---|---:|---:|---:|
| 1. Rozpoznawanie kierunków (odmiana, skróty, literówki) przy profilu innego kierunku | 92 | 92 | 95 |
| 2. Rozmowy wieloturowe (kontekst, zmiana tematu, dopytanie z przyciskami) | 98 | 98 | 289 |
| 3. Przedmioty, karty KRK, zagadnienia, formularze i opłaty (7 wydziałów) | 62 | 62 | 62 |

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
   - **Asystent** (dopytanie, 2,5 s): Kierunek „Zarządzanie i inżynieria produkcji” jest prowadzony na dwóch wydziałach: WBMiL (Rzeszów) i WMT (Stalowa Wola), a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „WBMiL (Rzeszów), I stopień, stacjonarne”; „WBMiL (Rzeszów), I stopień, niestacjonarne”; „WMT (Stalowa Wola), I stopień, stacjonarne”; „WMT (Stalowa Wola), I stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: WBMiL (Rzeszów), I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 19,8 s): Na pierwszym semestrze studiów stacjonarnych pierwszego stopnia na kierunku Zarządzanie i inżynieria produkcji (WBMiL) w cyklu kształcenia 2026/2027 obowiązują następujące przedmioty: Cyfrowe narzędzia inżyniera (3 ECTS, zaliczenie), Czynnik ludzki w technice (1 ECTS, zaliczenie), Ekologia (2 ECTS, zaliczenie), Fizyka (4 ECTS, zaliczenie), Matematyka 1 (4 ECTS, egzamin), Mikroekonomia (4 ECTS, egzamin), Podstawy inżynierii produkcji (1 ECTS, zaliczenie), Podstawy zarządzania (4 ECTS, egzamin), Prawo gospodarcze (3 ECTS, zaliczenie), Produktywność przedsiębiorstw (2 ECTS, zaliczenie) oraz Przedmiot humanistyczny 1 (2 ECTS, zaliczenie). Łączna liczba ECTS wynosi 25, co odpowiada wymaganiom dla pierwszego semestru. Pełna lista przedmiotów obowiązkowych semestru 1 (11 przedmiotów) jest w tabeli „Program studiów” poniżej.
   - Etapy: analiza 3,4 s, wyszukiwanie 0,9 s, weryfikacja 0,1 s, odpowiedz 15,5 s
   - Przyciski: „Informatyka w zarządzaniu przedsiębiorstwem”; „Systemy zapewnienia jakości produkcji”; „Zarządzanie systemami produkcyjnymi”
   - Karty: Program studiów: Zarządzanie i inżynieria produkcji, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1

### K1-39m ✓ — miejscownik: „zarządzaniu i inżynierii produkcji” (profil innego kierunku)

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie przedmioty są na 1 semestrze na zarządzaniu i inżynierii produkcji I stopnia?
   - **Asystent** (dopytanie, 2,7 s): Kierunek „Zarządzanie i inżynieria produkcji” jest prowadzony na dwóch wydziałach: WBMiL (Rzeszów) i WMT (Stalowa Wola), a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „WBMiL (Rzeszów), I stopień, stacjonarne”; „WBMiL (Rzeszów), I stopień, niestacjonarne”; „WMT (Stalowa Wola), I stopień, stacjonarne”; „WMT (Stalowa Wola), I stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: WBMiL (Rzeszów), I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 18,0 s): Na pierwszym semestrze studiów pierwszego stopnia na kierunku Zarządzanie i inżynieria produkcji (WBMiL, stacjonarne) w cyklu kształcenia 2025/2026 obowiązują następujące przedmioty: 'Czynnik ludzki w technice' (1 ECTS, zaliczenie), 'Ekologia' (2 ECTS, zaliczenie), 'Fizyka' (4 ECTS, zaliczenie), 'Matematyka 1' (4 ECTS, egzamin), 'Mikroekonomia' (4 ECTS, egzamin), 'Podstawy inżynierii produkcji' (1 ECTS, zaliczenie), 'Podstawy zarządzania' (4 ECTS, egzamin), 'Prawo gospodarcze' (3 ECTS, zaliczenie), 'Przedmiot humanistyczny 1' (2 ECTS, zaliczenie), 'Wprowadzenie do techniki' (2 ECTS, zaliczenie), 'Wprowadzenie do technologii informacyjnej' (3 ECTS, zaliczenie).
   - Etapy: analiza 3,0 s, wyszukiwanie 0,9 s, weryfikacja 0,1 s, odpowiedz 14,1 s
   - Przyciski: „Informatyka w zarządzaniu przedsiębiorstwem”; „Systemy zapewnienia jakości produkcji”; „Zarządzanie systemami produkcyjnymi”
   - Karty: Program studiów: Zarządzanie i inżynieria produkcji, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1

### K1-S03 ✓ — skrót „ZIP” (dwa wydziały)

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 1 semestrze kolega z ZIP I stopnia?
   - **Asystent** (dopytanie, 2,9 s): Kierunek „Zarządzanie i inżynieria produkcji” jest prowadzony na dwóch wydziałach: WBMiL (Rzeszów) i WMT (Stalowa Wola), a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „WBMiL (Rzeszów), I stopień, stacjonarne”; „WBMiL (Rzeszów), I stopień, niestacjonarne”; „WMT (Stalowa Wola), I stopień, stacjonarne”; „WMT (Stalowa Wola), I stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: WBMiL (Rzeszów), I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 11,9 s): Na pierwszym semestrze studiów stacjonarnych pierwszego stopnia na kierunku Zarządzanie i inżynieria produkcji (WBMiL) kolega ma następujące zajęcia: 'Cyfrowe narzędzia inżyniera' (30 godz., 3 ECTS, zaliczenie), 'Czynnik ludzki w technice' (15 godz., 1 ECTS, zaliczenie), 'Ekologia' (30 godz., 2 ECTS, zaliczenie), 'Fizyka' (60 godz., 4 ECTS, zaliczenie), 'Matematyka 1' (60 godz., 4 ECTS, egzamin), 'Mikroekonomia' (45 godz., 4 ECTS, egzamin), 'Podstawy inżynierii produkcji' (15 godz., 1 ECTS, zaliczenie), 'Podstawy zarządzania' (45 godz., 4 ECTS, egzamin), 'Prawo gospodarcze' (30 godz., 3 ECTS, zaliczenie), 'Produktywność przedsiębiorstw' (15 godz., 2 ECTS, zaliczenie) oraz 'Przedmiot humanistyczny 1' (30 godz., 2 ECTS, zaliczenie). Program może się różnić dla innych roczników. Pełna lista przedmiotów obowiązkowych semestru 1 (11 przedmiotów) jest w tabeli „Program studiów” poniżej.
   - Przyciski: „Informatyka w zarządzaniu przedsiębiorstwem”; „Systemy zapewnienia jakości produkcji”; „Zarządzanie systemami produkcyjnymi”
   - Karty: Program studiów: Zarządzanie i inżynieria produkcji, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1

### R2-01 ✓ — Paszkiewicz: wszystkie → w tym semestrze → u mnie na kierunku

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie przedmioty prowadzi dr Paszkiewicz?
   - **Asystent** (odpowiedz, 7,5 s): dr inż. Andrzej Paszkiewicz prowadzi 16 przedmiotów według kart przedmiotów KRK. Łącznie w kartach ma 16 przedmiotów we wszystkich semestrach i cyklach, w tym 11 na kierunku Informatyka, 5 na Inżynieria i analiza danych, 2 na Elektronika i telekomunikacja oraz 1 na Elektrotechnika. Przykładowe przedmioty to: 'Administracja systemów rozproszonych', 'Pracownia problemowa 2', 'Projektowanie systemów i sieci komputerowych', 'Sieci komputerowe', 'Zarządzanie projektami i ryzykiem'. Pełna lista z semestrami jest dostępna w tabeli 'Prowadzący' w kartach przedmiotów.
   - Karty: Prowadzący: dr inż. Andrzej Paszkiewicz (16 przedmiotów)
2. **Osoba pytająca:** a w tym semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr Paszkiewicz w tym semestrze?”
   - **Asystent** (odpowiedz, 9,7 s): dr inż. Andrzej Paszkiewicz prowadzi w semestrze zimowym 2026/27 11 przedmiotów według kart przedmiotów KRK. Łącznie w kartach przedmiotów ma 16 przedmiotów we wszystkich semestrach i cyklach. Przedmioty prowadzone przez niego w zakresie z pytania obejmują kierunki: Informatyka (7 przedmiotów), Inżynieria i analiza danych (3 przedmioty) oraz Elektrotechnika (1 przedmiot). Przykładowe przedmioty to: 'Pracownia problemowa 2', 'Projektowanie systemów i sieci komputerowych', 'Zarządzanie projektami i ryzykiem', 'Bezpieczeństwo systemów IoT', 'Projektowanie i eksploatacja sieci komputerowych 2'. Pełna lista z semestrami jest dostępna w tabeli 'Prowadzący' w kartach przedmiotów KRK.
   - Karty: Prowadzący: dr inż. Andrzej Paszkiewicz (11 przedmiotów, semestr zimowy 2026/27)
3. **Osoba pytająca:** a które z nich są u mnie na kierunku?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr Paszkiewicz w tym semestrze na moim kierunku?”
   - **Asystent** (odpowiedz, 6,5 s): Dr inż. Andrzej Paszkiewicz prowadzi w semestrze zimowym 2026/27 dwa przedmioty na kierunku Inżynieria i analiza danych (studia drugiego stopnia, stacjonarne): 'Pracownia problemowa 2' oraz 'Zarządzanie projektami i ryzykiem'. Oba przedmioty są przypisane do semestru 2 w cyklach kształcenia 2025/2026 i 2026/2027.
   - Karty: Prowadzący: dr inż. Andrzej Paszkiewicz (2 przedmiotów, semestr zimowy 2026/27, na kierunku Inżynieria i analiza danych (II st.))

### R2-02 ✓ — Kowalik: w tym semestrze → nic więcej? → letni → współlokator z MiBM (zmiana tematu)

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie przedmioty prowadzi dr Kowalik w tym semestrze?
   - **Asystent** (odpowiedz, 8,6 s): W semestrze zimowym 2026/27 dr inż. Marcin Kowalik prowadzi przedmiot 'Sztuczna inteligencja i sieci neuronowe' na kierunku Inżynieria w medycynie, studia drugiego stopnia, stacjonarne, semestr 2, cykl kształcenia 2025/2026 i kolejne. Nie prowadzi innych przedmiotów w tym semestrze dla osoby pytającej.
   - Karty: Prowadzący: dr inż. Marcin Kowalik (3 przedmiotów, semestr zimowy 2026/27)
2. **Osoba pytająca:** to tylko tyle nie prowadzi nic więcej?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr Kowalik we wszystkich semestrach?”
   - **Asystent** (odpowiedz, 8,9 s): dr inż. Marcin Kowalik prowadzi 9 przedmiotów według kart przedmiotów KRK. Łącznie we wszystkich semestrach i cyklach ma 9 przedmiotów, w tym 5 na kierunku Inżynieria i analiza danych, 2 na Inżynieria w medycynie, 1 na Informatyka i 1 na Lotnictwo i kosmonautyka. Przykładowe przedmioty to: 'Elementy sztucznej inteligencji', 'Informatyka kwantowa', 'Uczenie maszynowe', 'Wprowadzenie do sztucznej inteligencji', 'Zastosowania sztucznej inteligencji w analizie danych medycznych'. Pełna lista z semestrami jest dostępna w tabeli 'Prowadzący' w systemie USOS.
   - Karty: Prowadzący: dr inż. Marcin Kowalik (9 przedmiotów)
3. **Osoba pytająca:** a w semestrze letnim co prowadzi?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr Kowalik w semestrze letnim?”
   - **Asystent** (odpowiedz, 10,5 s): W semestrze letnim 2026/2027 dr inż. Marcin Kowalik prowadzi następujące przedmioty: 1) 'Informatyka kwantowa' (koordynator, Inżynieria i analiza danych, II st., stacjonarne, semestr 1), 2) 'Uczenie maszynowe' (koordynator, Inżynieria i analiza danych, I st., stacjonarne, semestr 6), 3) 'Zastosowania sztucznej inteligencji w analizie danych medycznych' (koordynator, Inżynieria i analiza danych, II st., stacjonarne, semestr 3), 4) 'Biometryczne metody zabezpieczeń' (koordynator, Informatyka, II st., niestacjonarne, semestr 1), 5) 'Fizyka współczesna' (koordynator, Lotnictwo i kosmonautyka, II st., stacjonarne, semestr 1). Dane pochodzą z kart przedmiotów w KRK i dotyczą cyklu kształcenia 2025/2026.
   - Karty: Prowadzący: dr inż. Marcin Kowalik (5 przedmiotów, semestr letni 2026/27)
4. **Osoba pytająca:** A jakie ma zajęcia w tym semestrze mój współlokator z mechaniki i budowy maszyn 2 semestr studia magisterskie?
   - **Asystent** (dopytanie, 2,5 s): Kierunek „Mechanika i budowa maszyn” jest prowadzony na dwóch wydziałach: WBMiL (Rzeszów) i WMT (Stalowa Wola), a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „WBMiL (Rzeszów), II stopień, stacjonarne”; „WBMiL (Rzeszów), II stopień, niestacjonarne”; „WMT (Stalowa Wola), II stopień, stacjonarne”; „WMT (Stalowa Wola), II stopień, niestacjonarne”
5. **Osoba pytająca:** [przycisk: WBMiL (Rzeszów), II stopień, stacjonarne]
   - **Asystent** (odpowiedz, 10,2 s): Kierunek Mechanika i budowa maszyn, studia drugiego stopnia, stacjonarne, cykl kształcenia 2025/2026 (Wydział Budowy Maszyn i Lotnictwa): na 2. semestrze w planie są „Dynamika maszyn”, „Język obcy 2”, „Przedmiot humanistyczny 2 - Etyka / Komunikacja społeczna”. Pozostałe przedmioty zależą od specjalności. Pełna lista z godzinami, punktami ECTS i formą zaliczenia jest w tabeli „Program studiów” poniżej.
   - Przyciski: „Badania i rozwój w gospodarce”; „Komputerowo wspomagane wytwarzanie”; „Napędy mechaniczne”; „Pojazdy samochodowe - Badania i eksploatacja pojazdów samochodowych”; „Pojazdy samochodowe - Zaawansowane napędy pojazdów samochodowych”; „Programowanie i automatyzacja obróbki - Systemy CAD/CAM w zastosowaniach”; „Programowanie i automatyzacja obróbki - Zaawansowane programowanie obrabiarek CNC”; „Programowanie i automatyzacja obróbki - Zaawansowane programowanie pomiarów współrzędnościowych”
   - Karty: Program studiów: Mechanika i budowa maszyn, drugiego stopnia, stacjonarne, 2025/2026, semestr 2

### R2-03 ✓ — lista semestru → korekta → egzaminy → trzeci przedmiot → opłata za powtarzanie

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 12,1 s): W semestrze 2 studiów drugiego stopnia na kierunku Inżynieria i analiza danych, profil praktyczny, masz następujące zajęcia: 1. Analiza danych przemysłowych (wykład i laboratorium, 2 ECTS), 2. Analizy statystyczne (wykład i laboratorium, 3 ECTS), 3. Drzewa decyzyjne (wykład i laboratorium, 2 ECTS), 4. Język Python w analizie danych (wykład, laboratorium, projekt/seminarium, 4 ECTS), 5. Pracownia problemowa II (projekt/seminarium, 2 ECTS), 6. Przedmiot wybieralny II (do wyboru: Historia idei i odkryć naukowych lub Historia matematyki, 3 ECTS), 7. Seminarium dyplomowe I (ćwiczenia, 2 ECTS), 8. Statystyka wielowymiarowa (wykład, ćwiczenia, laboratorium, 4 ECTS), 9. Wybrane zagadnienia informatyki po angielsku (ćwiczenia, projekt/seminarium, 2 ECTS), 10. Wyzwania technologiczne Przemysłu 4.0 (wykład, laboratorium, projekt/seminarium, 3 ECTS), 11. Zarządzanie projektami i ryzykiem (wykład, ćw…
   - Karty: Program studiów: Inżynieria i analiza danych, drugiego stopnia, stacjonarne, 2025/2026, semestr 2
2. **Osoba pytająca:** ja jestem na 2 semestrze
   - Pytanie rozumiane jako: „Jakie mam zajęcia na 2. semestrze?”
   - **Asystent** (odpowiedz, 11,7 s): Na 2. semestrze studiów na kierunku Inżynieria i analiza danych, studia drugiego stopnia, stacjonarne, masz następujące zajęcia: 1. Analiza danych przemysłowych (wykład i laboratorium, 2 ECTS), 2. Analizy statystyczne (wykład i laboratorium, 3 ECTS), 3. Drzewa decyzyjne (wykład i laboratorium, 2 ECTS), 4. Język Python w analizie danych (wykład, laboratorium, projekt/seminarium, 4 ECTS), 5. Pracownia problemowa II (projekt/seminarium, 2 ECTS), 6. Przedmiot wybieralny II (do wyboru: Historia idei i odkryć naukowych lub Historia matematyki, 3 ECTS), 7. Seminarium dyplomowe I (ćwiczenia, 2 ECTS), 8. Statystyka wielowymiarowa (wykład, ćwiczenia, laboratorium, 4 ECTS), 9. Wybrane zagadnienia informatyki po angielsku (ćwiczenia, projekt/seminarium, 2 ECTS), 10. Wyzwania technologiczne Przemysłu 4.0 (wykład, laboratorium, projekt/seminarium, 3 ECTS), 11. Zarządzanie projektami i ryzykiem (wykład…
   - Karty: Program studiów: Inżynieria i analiza danych, drugiego stopnia, stacjonarne, 2025/2026, semestr 2
3. **Osoba pytająca:** a z czego mam egzamin?
   - Pytanie rozumiane jako: „Jakie mam zajęcia na 2. semestrze — z których przedmiotów jest egzamin?”
   - **Asystent** (odpowiedz, 6,1 s): Na 2. semestrze studiów na kierunku Inżynieria i analiza danych, studia drugiego stopnia, stacjonarne, egzaminy są przewidziane z następujących przedmiotów: 'Język Python w analizie danych' oraz 'Statystyka wielowymiarowa'. Pozostałe przedmioty kończą się zaliczeniem. Szczegółowy plan zajęć i formy zaliczenia są dostępne w programie studiów. Pełna lista przedmiotów obowiązkowych semestru 2 (11 przedmiotów) jest w tabeli „Program studiów” poniżej.
   - Karty: Program studiów: Inżynieria i analiza danych, drugiego stopnia, stacjonarne, 2025/2026, semestr 2
4. **Osoba pytająca:** a kto prowadzi ten trzeci przedmiot?
   - Pytanie rozumiane jako: „Kto prowadzi przedmiot 'Drzewa decyzyjne' na 2. semestrze studiów na kierunku Inżynieria i analiza danych, studia drugiego stopnia, stacjonarne?”
   - **Asystent** (odpowiedz, 8,9 s): Przedmiot 'Drzewa decyzyjne' na 2. semestrze studiów na kierunku Inżynieria i analiza danych, studia drugiego stopnia, stacjonarne, prowadzi dr hab. prof. PRz Andrzej Włoch. Koordynatorem przedmiotu jest dr hab. prof. PRz Andrzej Włoch z Zakładu Modelowania Matematycznego na Wydziale Matematyki i Fizyki Stosowanej.
   - Karty: Karta przedmiotu: Drzewa decyzyjne (Inżynieria i analiza danych)
5. **Osoba pytająca:** ile zapłacę jak go nie zdam i będę powtarzał?
   - Pytanie rozumiane jako: „Ile zapłacę za powtarzanie przedmiotu 'Drzewa decyzyjne' na 2. semestrze studiów na kierunku Inżynieria i analiza danych, studia drugiego stopnia, stacjonarne, jeśli go nie zdam?”
   - **Asystent** (odpowiedz, 16,3 s): Za powtarzanie przedmiotu 'Drzewa decyzyjne' na 2. semestrze studiów na kierunku Inżynieria i analiza danych, studia drugiego stopnia, stacjonarne, zapłacisz 690 zł. Opłata wynika z mnożenia liczby godzin przedmiotu (30 godzin) przez stawkę godzinową dla Wydziału Matematyki i Fizyki Stosowanej (23 zł/h). Dziekan może indywidualnie określić opłatę, ale w tym przypadku standardowa kalkulacja daje 690 zł.
   - Etapy: analiza 5,7 s, wyszukiwanie 1,0 s, weryfikacja 0,1 s, odpowiedz 9,6 s
   - Karty: Program studiów: Inżynieria i analiza danych, drugiego stopnia, stacjonarne, 2025/2026; Wyliczenie opłaty

### R2-04 ✓ — dwuznaczna kontynuacja po prowadzącym → plan zajęć współlokatora

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie przedmioty prowadzi dr Kowalik?
   - **Asystent** (odpowiedz, 8,0 s): dr inż. Marcin Kowalik prowadzi 9 przedmiotów według kart przedmiotów KRK. Łącznie w kartach przedmiotów ma 9 przedmiotów we wszystkich semestrach i cyklach, w tym 5 na kierunku Inżynieria i analiza danych, 2 na Inżynieria w medycynie, 1 na Informatyka i 1 na Lotnictwo i kosmonautyka. Przykładowe przedmioty to: 'Elementy sztucznej inteligencji', 'Informatyka kwantowa', 'Uczenie maszynowe', 'Wprowadzenie do sztucznej inteligencji', 'Zastosowania sztucznej inteligencji w analizie danych medycznych'. Pełna lista z semestrami jest dostępna w tabeli 'Prowadzący' w kartach przedmiotów.
   - Karty: Prowadzący: dr inż. Marcin Kowalik (9 przedmiotów)
2. **Osoba pytająca:** a u mojego współlokatora na mechanice?
   - **Asystent** (dopytanie, 0,0 s): Pytanie można zrozumieć na dwa sposoby — wybierz, o który chodzi:
   - Przyciski: „Czy dr Kowalik prowadzi zajęcia na kierunku Mechanika i budowa maszyn?”; „Plan zajęć: mój współlokator na kierunku Mechanika i budowa maszyn”
3. **Osoba pytająca:** [przycisk: Plan zajęć: mój współlokator na kierunku Mechanika i budowa maszyn]
   - **Asystent** (dopytanie, 2,5 s): Kierunek „Mechanika i budowa maszyn” jest prowadzony na dwóch wydziałach: WBMiL (Rzeszów) i WMT (Stalowa Wola) oraz ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „WBMiL (Rzeszów), I stopień, stacjonarne”; „WBMiL (Rzeszów), I stopień, niestacjonarne”; „WBMiL (Rzeszów), II stopień, stacjonarne”; „WBMiL (Rzeszów), II stopień, niestacjonarne”; „WMT (Stalowa Wola), II stopień, stacjonarne”; „WMT (Stalowa Wola), II stopień, niestacjonarne”
4. **Osoba pytająca:** [przycisk: WBMiL (Rzeszów), I stopień, stacjonarne]
   - **Asystent** (dopytanie, 2,6 s): Na którym semestrze jest ta osoba? Kierunek „Mechanika i budowa maszyn” (I stopień, stacjonarne) ma 7 semestrów, a każdy ma inny plan zajęć.
   - Przyciski: „1. semestr”; „2. semestr”; „3. semestr”; „4. semestr”; „5. semestr”; „6. semestr”; „7. semestr”
5. **Osoba pytająca:** [przycisk: 1. semestr]
   - **Asystent** (odpowiedz, 13,5 s): Na pierwszym semestrze kierunku Mechanika i budowa maszyn (studia pierwszego stopnia, stacjonarne, WBMiL) w cyklu kształcenia 2026/2027 obowiązują następujące przedmioty: 'Czynnik ludzki w technice' (15 godz., 2 ECTS, zaliczenie), 'Fizyka 1' (60 godz., 6 ECTS, egzamin), 'Grafika inżynierska 1' (60 godz., 4 ECTS, zaliczenie), 'Matematyka 1' (90 godz., 8 ECTS, egzamin), 'Metodyka studiowania' (15 godz., 2 ECTS, zaliczenie), 'Moduł wybieralny 1' (30 godz., 3 ECTS, zaliczenie - do wyboru: 'Historia techniki' lub 'Wprowadzenie do procesów produkcyjnych'), 'Moduł wybieralny 2' (15 godz., 2 ECTS, zaliczenie - do wyboru: 'Budowanie marki osobistej' lub 'Komunikacja interpersonalna, negocjacje i kompetencje społeczne'), 'Wychowanie fizyczne 1' (30 godz., 0 ECTS, zaliczenie), 'Zarządzanie środowiskiem' (45 godz., 3 ECTS, zaliczenie). Program może różnić się dla innych roczników.
   - Przyciski: „Inżynieria napędów pojazdów samochodowych”; „Inżynieria odlewnictwa”; „Inżynieria odnawialnych źródeł energii”; „Inżynieria pojazdów samochodowych”; „Inżynieria spawalnictwa”; „Komputerowo wspomagane wytwarzanie”; „Napędy mechaniczne”; „Programowanie i automatyzacja obróbki”
   - Karty: Program studiów: Mechanika i budowa maszyn, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1

### R2-05 ✓ — dwuznaczna kontynuacja → czy prowadzący uczy na kierunku

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie przedmioty prowadzi dr Kowalik?
   - **Asystent** (odpowiedz, 1,6 s): dr inż. Marcin Kowalik prowadzi 9 przedmiotów według kart przedmiotów KRK. Łącznie w kartach przedmiotów ma 9 przedmiotów we wszystkich semestrach i cyklach, w tym 5 na kierunku Inżynieria i analiza danych, 2 na Inżynieria w medycynie, 1 na Informatyka i 1 na Lotnictwo i kosmonautyka. Przykładowe przedmioty to: 'Elementy sztucznej inteligencji', 'Informatyka kwantowa', 'Uczenie maszynowe', 'Wprowadzenie do sztucznej inteligencji', 'Zastosowania sztucznej inteligencji w analizie danych medycznych'. Pełna lista z semestrami jest dostępna w tabeli 'Prowadzący' w kartach przedmiotów.
   - Karty: Prowadzący: dr inż. Marcin Kowalik (9 przedmiotów)
2. **Osoba pytająca:** a u mojego współlokatora na mechanice?
   - **Asystent** (dopytanie, 0,0 s): Pytanie można zrozumieć na dwa sposoby — wybierz, o który chodzi:
   - Przyciski: „Czy dr Kowalik prowadzi zajęcia na kierunku Mechanika i budowa maszyn?”; „Plan zajęć: mój współlokator na kierunku Mechanika i budowa maszyn”
3. **Osoba pytająca:** [przycisk: Czy dr Kowalik prowadzi zajęcia na kierunku Mechanika i budowa maszyn?]
   - **Asystent** (odpowiedz, 9,6 s): Na podstawie dostępnych danych z kart przedmiotów w KRK, dr inż. Marcin Kowalik nie prowadzi żadnych przedmiotów na kierunku Mechanika i budowa maszyn w semestrze zimowym i letnim roku akademickiego 2026/2027. Lista przedmiotów może być niepełna, ponieważ nie wszystkie karty przedmiotów zostały jeszcze pobrane.
   - Karty: Prowadzący: dr inż. Marcin Kowalik (0 przedmiotów, na kierunku Mechanika i budowa maszyn)

### R2-06 ✓ — Paszkiewicz: nic więcej → na innych kierunkach

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie przedmioty prowadzi dr Paszkiewicz w tym semestrze?
   - **Asystent** (odpowiedz, 1,7 s): dr inż. Andrzej Paszkiewicz prowadzi w semestrze zimowym 2026/27 11 przedmiotów według kart przedmiotów KRK. Łącznie w kartach przedmiotów ma 16 przedmiotów we wszystkich semestrach i cyklach. Przedmioty prowadzone przez niego w zakresie z pytania obejmują kierunki: Informatyka (7 przedmiotów), Inżynieria i analiza danych (3 przedmioty) oraz Elektrotechnika (1 przedmiot). Przykładowe przedmioty to: 'Pracownia problemowa 2', 'Projektowanie systemów i sieci komputerowych', 'Zarządzanie projektami i ryzykiem', 'Bezpieczeństwo systemów IoT', 'Projektowanie i eksploatacja sieci komputerowych 2'. Pełna lista z semestrami jest dostępna w tabeli 'Prowadzący' w kartach przedmiotów KRK.
   - Karty: Prowadzący: dr inż. Andrzej Paszkiewicz (11 przedmiotów, semestr zimowy 2026/27)
2. **Osoba pytająca:** nie prowadzi nic więcej?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr Paszkiewicz we wszystkich semestrach?”
   - **Asystent** (odpowiedz, 7,9 s): dr inż. Andrzej Paszkiewicz prowadzi 16 przedmiotów według kart przedmiotów KRK. Łącznie we wszystkich semestrach i cyklach ma 16 przedmiotów, w tym na kierunku Inżynieria i analiza danych – 5 przedmiotów. Przykładowe przedmioty to: 'Administracja systemów rozproszonych', 'Pracownia problemowa 2', 'Projektowanie systemów i sieci komputerowych', 'Sieci komputerowe', 'Zarządzanie projektami i ryzykiem'. Pełna lista z semestrami jest dostępna w tabeli 'Prowadzący' w kartach przedmiotów KRK.
   - Karty: Prowadzący: dr inż. Andrzej Paszkiewicz (16 przedmiotów)
3. **Osoba pytająca:** a na innych kierunkach?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr Paszkiewicz we wszystkich semestrach na innych kierunkach?”
   - **Asystent** (odpowiedz, 14,5 s): dr inż. Andrzej Paszkiewicz prowadzi poza kierunkiem Inżynieria i analiza danych 13 przedmiotów według kart przedmiotów KRK. Łącznie w kartach przedmiotów ma 16 przedmiotów we wszystkich semestrach i cyklach. Przedmioty prowadzone są na kierunkach: Informatyka (11 przedmiotów), Elektronika i telekomunikacja (2 przedmioty), Elektrotechnika (1 przedmiot). Przykładowe przedmioty to: 'Bezpieczeństwo sieci komputerowych 1', 'Bezpieczeństwo systemów IoT', 'Metody i środki zarządzania złożonymi systemami sieciowymi', 'Projektowanie i eksploatacja sieci komputerowych 1', 'Projektowanie i eksploatacja sieci komputerowych 2'. Pełna lista z semestrami jest dostępna w tabeli 'Prowadzący' w kartach przedmiotów KRK.
   - Karty: Prowadzący: dr inż. Andrzej Paszkiewicz (13 przedmiotów, poza kierunkiem Inżynieria i analiza danych)

### R2-07 ✓ — kilka osób o nazwisku (Trybus) → wybór osoby → letni

1. **Osoba pytająca:** Jakie zajęcia ma dr Trybus?
   - **Asystent** (dopytanie, 2,4 s): W kartach przedmiotów KRK jest 3 osób o nazwisku Trybus: dr inż. Bartosz Trybus; prof. dr hab. inż. Leszek Trybus; dr inż. prof. PRz Mariusz Trybus. O którą osobę chodzi?
   - Przyciski: „dr inż. Bartosz Trybus”; „prof. dr hab. inż. Leszek Trybus”; „dr inż. prof. PRz Mariusz Trybus”
2. **Osoba pytająca:** [przycisk: dr inż. Bartosz Trybus]
   - **Asystent** (odpowiedz, 8,4 s): dr inż. Bartosz Trybus prowadzi 9 przedmiotów według kart przedmiotów KRK. Na kierunku Informatyka prowadzi 5 przedmiotów, a na kierunku Automatyka i robotyka - 4 przedmioty. Przykładowe przedmioty to: 'Bazy danych', 'Bezpieczeństwo aplikacji webowych', 'Integrowanie aplikacji .NET z systemami baz danych', 'Nowoczesne architektury systemów informatycznych i technologie programistyczne', 'Nowoczesne technologie programistyczne'. Pełna lista przedmiotów z semestrami jest dostępna w tabeli 'Prowadzący' w kartach przedmiotów KRK.
   - Karty: Prowadzący: dr inż. Bartosz Trybus (9 przedmiotów)
3. **Osoba pytająca:** a w semestrze letnim?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr inż. Bartosz Trybus w semestrze letnim?”
   - **Asystent** (odpowiedz, 9,1 s): W semestrze letnim 2026/2027 dr inż. Bartosz Trybus prowadzi następujące przedmioty: 1) 'Bazy danych' na kierunku Informatyka (I stopień, stacjonarne i niestacjonarne), semestr 4; 2) 'Bezpieczeństwo aplikacji webowych' na kierunku Informatyka (II stopień, stacjonarne i niestacjonarne), semestr 1; 3) 'Systemy operacyjne' na kierunku Informatyka (I stopień, niestacjonarne), semestr 4; 4) 'Systemy operacyjne LINUX/UNIX' na kierunku Informatyka (I stopień, niestacjonarne), semestr 6. Dane pochodzą z kart przedmiotów w KRK i dotyczą wyłącznie semestru letniego 2026/2027.
   - Karty: Prowadzący: dr inż. Bartosz Trybus (4 przedmiotów, semestr letni 2026/27)

### R2-08 ✓ — pięć osób o nazwisku Nowak → dr inż. Marek Nowak → w tym semestrze

1. **Osoba pytająca:** Jakie przedmioty prowadzi dr Nowak?
   - **Asystent** (dopytanie, 2,3 s): W kartach przedmiotów KRK jest 4 osób o nazwisku Nowak: dr inż. Dariusz Nowak; dr inż. Krzysztof Nowak; dr inż. Marek Nowak; dr hab. inż. prof. PRz Wojciech Nowak. O którą osobę chodzi?
   - Przyciski: „dr inż. Dariusz Nowak”; „dr inż. Krzysztof Nowak”; „dr inż. Marek Nowak”; „dr hab. inż. prof. PRz Wojciech Nowak”
2. **Osoba pytająca:** [przycisk: dr inż. Marek Nowak]
   - **Asystent** (odpowiedz, 7,1 s): dr inż. Marek Nowak prowadzi 12 przedmiotów według kart przedmiotów KRK. Przykładowe przedmioty to: 'Energoelektroniczne elementy automatyki i robotyki', 'Energoelektronika', 'Niezawodność urządzeń i sieci elektrycznych', 'Podstawy elektroenergetyki i sieci elektroenergetycznych', 'Sieci elektroenergetyczne'. Pełna lista przedmiotów z semestrami jest dostępna w tabeli 'Prowadzący' w kartach przedmiotów KRK. Dane mogą być niepełne, ponieważ karty niektórych wydziałów są jeszcze pobierane na żądanie.
   - Karty: Prowadzący: dr inż. Marek Nowak (12 przedmiotów)
3. **Osoba pytająca:** a w tym semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr inż. Marek Nowak w tym semestrze?”
   - **Asystent** (odpowiedz, 8,5 s): W semestrze zimowym 2026/27 dr inż. Marek Nowak prowadzi następujące przedmioty: 'Energoelektroniczne elementy automatyki i robotyki' na kierunku Automatyka i robotyka (I st., stacjonarne, semestr 3), 'Trakcja elektryczna, sieci trakcyjne' na kierunku Elektromobilność (I st., stacjonarne, semestr 5) oraz 'Wybrane zagadnienia jakości energii elektrycznej' na kierunku Elektrotechnika (II st., stacjonarne i niestacjonarne, semestr 2). Dane te pochodzą z kart przedmiotów w KRK, ale lista może być niepełna, ponieważ część kart jest jeszcze pobierana na żądanie.
   - Karty: Prowadzący: dr inż. Marek Nowak (3 przedmiotów, semestr zimowy 2026/27)

### R2-09 ✓ — Strzałka (tytuł zawęża) → letni → u mnie na kierunku

Profil USOS: Informatyka, I st., WEiI, rocznik 2024/2025.

1. **Osoba pytająca:** Jakie przedmioty prowadzi dr hab. Strzałka?
   - **Asystent** (odpowiedz, 13,3 s): dr hab. inż. prof. PRz Dominik Strzałka prowadzi 21 przedmiotów według kart przedmiotów KRK. Na kierunku Informatyka prowadzi przedmioty, na Inżynierii i analizie danych - przedmioty, na Elektrotechnice - przedmioty, na Modern Management - przedmiot, a na Automatyce i robotyce - przedmiot. Przykładowe przedmioty to: 'AI in cybersecurity', 'AI w cyberbezpieczeństwie', 'Bezpieczeństwo rozwiązań chmurowych', 'Elementy logiki i arytmetyki komputerów', 'Historia idei i odkryć naukowych'. Pełna lista przedmiotów z semestrami jest dostępna w tabeli 'Prowadzący' w kartach przedmiotów KRK.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Dominik Strzałka (21 przedmiotów)
2. **Osoba pytająca:** a w semestrze letnim?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr hab. Strzałka w semestrze letnim?”
   - **Asystent** (odpowiedz, 8,9 s): dr hab. inż. prof. PRz Dominik Strzałka prowadzi w semestrze letnim 2026/27 10 przedmiotów według kart przedmiotów KRK. Łącznie w kartach przedmiotów ma 21 przedmiotów we wszystkich semestrach i cyklach. W semestrze letnim 2026/27 prowadzi przedmioty na kierunkach: Informatyka (9 przedmiotów), Inżynieria i analiza danych (1 przedmiot), Modern Management (1 przedmiot), Elektrotechnika (1 przedmiot). Przykładowe przedmioty to: AI in cybersecurity, Elementy logiki i arytmetyki komputerów, Ideas and computer engineering, Inżynieria systemów złożonych, Modelowanie i analiza systemów informatycznych. Pełna lista przedmiotów z semestrami jest dostępna w tabeli 'Prowadzący' w kartach przedmiotów KRK.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Dominik Strzałka (10 przedmiotów, semestr letni 2026/27)
3. **Osoba pytająca:** a które z nich są u mnie na kierunku?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr hab. Strzałka w semestrze letnim na moim kierunku?”
   - **Asystent** (odpowiedz, 7,3 s): W semestrze letnim 2026/2027 dr hab. inż. prof. PRz Dominik Strzałka prowadzi następujące przedmioty na kierunku Informatyka (I st., stacjonarne): 'AI in cybersecurity' (semestr 6), 'Elementy logiki i arytmetyki komputerów' (semestr 2), 'Ideas and computer engineering' (semestr 4), 'Seminarium dyplomowe' (semestr 6, 7) oraz 'Zarządzanie systemami i sieciami komputerowymi' (semestr 8, niestacjonarne).
   - Karty: Prowadzący: dr hab. inż. prof. PRz Dominik Strzałka (5 przedmiotów, semestr letni 2026/27, na kierunku Informatyka (I st.))

### R2-10 ✓ — Górnicki (dopełniacz) → w tym semestrze

1. **Osoba pytająca:** Czego uczy prof. Górnickiego?
   - **Asystent** (odpowiedz, 14,7 s): Prof. dr hab. Jarosław Górnicki prowadzi zajęcia z przedmiotu 'Przedmiot wybieralny II - Historia matematyki' na kierunku Inżynieria i analiza danych (studia II stopnia, stacjonarne) w semestrze 2 cyklu 2025/2026 oraz seminaria dyplomowe na kierunku Matematyka (studia I stopnia, stacjonarne) w semestrach 5 i 6 cykli 2023/2024, 2024/2025 i 2025/2026. Dane pochodzą z kart przedmiotów w KRK i dotyczą semestru zimowego 2026/2027 (2 przedmioty) oraz letniego 2026/2027 (1 przedmiot). Należy pamiętać, że lista przedmiotów może być niepełna, ponieważ nie wszystkie karty zostały jeszcze pobrane.
   - Karty: Prowadzący: dr hab. prof. PRz Jarosław Górnicki (2 przedmiotów)
2. **Osoba pytająca:** a w tym semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi prof. Górnickiego w tym semestrze?”
   - **Asystent** (odpowiedz, 8,3 s): Prof. dr hab. Jarosław Górnicki prowadzi w semestrze zimowym 2026/27 dwa przedmioty: 'Przedmiot wybieralny II - Historia matematyki' (koordynator) na kierunku Inżynieria i analiza danych (II stopień, stacjonarne, semestr 2) oraz 'Seminarium dyplomowe' (prowadzący) na kierunku Matematyka (I stopień, stacjonarne, semestr 5 i 6). Dane pochodzą z kart przedmiotów w KRK i są aktualne na dzień 9 listopada 2026 r. Lista może być niepełna, ponieważ nie wszystkie karty przedmiotów zostały jeszcze pobrane.
   - Karty: Prowadzący: dr hab. prof. PRz Jarosław Górnicki (2 przedmiotów, semestr zimowy 2026/27)

### R2-11 ✓ — dr Radoń: wszystkie → w tym semestrze → letni

1. **Osoba pytająca:** Jakie przedmioty prowadzi dr Radoń?
   - **Asystent** (odpowiedz, 14,5 s): dr inż. Magdalena Radoń prowadzi 28 przedmiotów według kart przedmiotów KRK. Prowadzi zajęcia na kierunkach: Mechanika i budowa maszyn, Zarządzanie i inżynieria produkcji, Mechatronika, Inżynieria środków transportu oraz Inżynieria wzornictwa przemysłowego. Przykładowe przedmioty to: 'Badania nieniszczące złączy spawanych', 'Badania niszczące złączy spawanych', 'Badania odlewów', 'Inżynieria wytwarzania 1', 'Inżynieria wytwarzania 1: odlewnictwo i spawalnictwo'. Pełna lista przedmiotów z semestrami jest dostępna w tabeli 'Prowadzący' w kartach przedmiotów KRK.
   - Karty: Prowadzący: dr inż. Magdalena Radoń (25 przedmiotów)
2. **Osoba pytająca:** a w tym semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr Radoń w tym semestrze?”
   - **Asystent** (odpowiedz, 15,9 s): dr inż. Magdalena Radoń prowadzi w semestrze zimowym 2026/27 16 przedmiotów według kart przedmiotów KRK. Łącznie w kartach ma 28 przedmiotów we wszystkich semestrach i cyklach. Przedmioty prowadzone w semestrze zimowym 2026/27 obejmują kierunki: Mechanika i budowa maszyn (13 przedmiotów), Zarządzanie i inżynieria produkcji (2 przedmioty), Mechatronika (1 przedmiot) oraz Lotnictwo i kosmonautyka (1 przedmiot). Przykładowe przedmioty to: 'Badania nieniszczące złączy spawanych', 'Badania niszczące złączy spawanych', 'Badania odlewów', 'Inżynieria wytwarzania 1', 'Inżynieria wytwarzania: Odlewnictwo i spawalnictwo'. Pełna lista z semestrami jest dostępna w tabeli 'Prowadzący' w kartach przedmiotów KRK.
   - Etapy: analiza 2,0 s, wyszukiwanie 0,6 s, weryfikacja 0,1 s, odpowiedz 13,2 s
   - Karty: Prowadzący: dr inż. Magdalena Radoń (16 przedmiotów, semestr zimowy 2026/27)
3. **Osoba pytająca:** a w semestrze letnim?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr Radoń w semestrze letnim?”
   - **Asystent** (odpowiedz, 11,5 s): dr inż. Magdalena Radoń prowadzi w semestrze letnim 2026/27 21 przedmiotów według kart przedmiotów KRK. Przykładowe przedmioty to: 'Badania nieniszczące złączy spawanych', 'Badania niszczące złączy spawanych', 'Inżynieria wytwarzania 1: odlewnictwo i spawalnictwo'. Pełna lista przedmiotów z podziałem na kierunki i semestry jest dostępna w tabeli 'Prowadzący' w kartach przedmiotów KRK. Dane mogą być niepełne, ponieważ część kart przedmiotów jest jeszcze pobierana na żądanie.
   - Karty: Prowadzący: dr inż. Magdalena Radoń (21 przedmiotów, semestr letni 2026/27)

### R2-12 ✓ — prof. Majka: wszystkie → w tym semestrze → letni

1. **Osoba pytająca:** Jakie przedmioty prowadzi prof. Majka?
   - **Asystent** (odpowiedz, 6,5 s): dr hab. inż. prof. PRz Andrzej Majka prowadzi 25 przedmiotów według kart przedmiotów KRK. Przykładowe przedmioty to: 'Dynamika lotu statków powietrznych i kosmicznych', 'Dynamika lotu śmigłowców', 'Komputerowe wspomaganie projektowania samolotu', 'Konstrukcja i osiągi samolotu 3', 'Mechanika lotu (K)'. Pełna lista przedmiotów z semestrami jest dostępna w tabeli 'Prowadzący' w kartach przedmiotów KRK.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Andrzej Majka (25 przedmiotów)
2. **Osoba pytająca:** a w tym semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi prof. Majka w tym semestrze?”
   - **Asystent** (odpowiedz, 8,6 s): dr hab. inż. prof. PRz Andrzej Majka prowadzi w semestrze zimowym 2026/27 12 przedmiotów według kart przedmiotów KRK. Przedmioty te obejmują kierunki: Lotnictwo i kosmonautyka (9 przedmiotów), Technologie wodorowe (2 przedmioty) oraz Clean Energy (1 przedmiot). Przykładowe przedmioty to: 'Dynamika lotu statków powietrznych i kosmicznych', 'Dynamika lotu śmigłowców', 'Komputerowe wspomaganie projektowania samolotu', 'Konstrukcja i osiągi samolotu 3', 'Mechanika lotu 1'. Pełna lista przedmiotów z semestrami jest dostępna w tabeli 'Prowadzący' w kartach przedmiotów KRK.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Andrzej Majka (12 przedmiotów, semestr zimowy 2026/27)
3. **Osoba pytająca:** a w semestrze letnim?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi prof. Majka w semestrze letnim?”
   - **Asystent** (odpowiedz, 8,0 s): dr hab. inż. prof. PRz Andrzej Majka prowadzi w semestrze letnim 2026/27 13 przedmiotów według kart przedmiotów KRK. Łącznie w kartach ma 25 przedmiotów we wszystkich semestrach i cyklach. Przedmioty prowadzone w semestrze letnim 2026/27 obejmują kierunki: Lotnictwo i kosmonautyka (9 przedmiotów), Clean Energy (3 przedmioty) oraz Technologie wodorowe (1 przedmiot). Przykładowe przedmioty to: 'Mechanika lotu (K)', 'Mechanika lotu 2', 'Metody komputerowe w inżynierii lotniczej', 'Optymalizacja ruchu lotniczego', 'Podstawy gospodarki wodorowej'. Pełna lista przedmiotów z semestrami jest dostępna w tabeli 'Prowadzący' w kartach przedmiotów KRK.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Andrzej Majka (13 przedmiotów, semestr letni 2026/27)

### R2-13 ✓ — prof. Gosztyła: wszystkie → w tym semestrze → letni

1. **Osoba pytająca:** Jakie przedmioty prowadzi prof. Gosztyła?
   - **Asystent** (odpowiedz, 7,3 s): prof. dr hab. inż. Marek Gosztyła prowadzi 16 przedmiotów według kart przedmiotów KRK. Przykładowe przedmioty to: 'Historia architektury polskiej 2', 'Historia urbanistyki', 'Inwentaryzacja architektoniczna obiektów historycznych', 'Ochrona dziedzictwa i konserwacja', 'Praca dyplomowa'. Pełna lista przedmiotów z semestrami jest dostępna w tabeli 'Prowadzący' w kartach przedmiotów KRK.
   - Karty: Prowadzący: prof. dr hab. inż. Marek Gosztyła (16 przedmiotów)
2. **Osoba pytająca:** a w tym semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi prof. Gosztyła w tym semestrze?”
   - **Asystent** (odpowiedz, 7,5 s): Prof. dr hab. inż. Marek Gosztyła prowadzi w semestrze zimowym 2026/27 następujące przedmioty: 'Historia urbanistyki' na kierunku Architektura (I st., stacjonarne), 'Inwentaryzacja architektoniczna obiektów historycznych' na kierunku Architektura (II st., stacjonarne) oraz 'Pracownia projektowa - Ochrona historycznych zespołów urbanistycznych' na kierunku Architektura (II st., stacjonarne). Dane te pochodzą z kart przedmiotów w KRK i dotyczą semestru zimowego 2026/27.
   - Karty: Prowadzący: prof. dr hab. inż. Marek Gosztyła (4 przedmiotów, semestr zimowy 2026/27)
3. **Osoba pytająca:** a w semestrze letnim?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi prof. Gosztyła w semestrze letnim?”
   - **Asystent** (odpowiedz, 5,2 s): prof. dr hab. inż. Marek Gosztyła prowadzi w semestrze letnim 2026/27 11 przedmiotów według kart przedmiotów KRK: „Historia architektury polskiej 2”, „Praca dyplomowa”, „Praca dyplomowa projekt inżynierski i przygotowanie do egzaminu”, „Praktyka przeddyplomowa”, „Projektowanie architektoniczne - przekształcenia obiektów historycznych” i 6 innych (łącznie w kartach: 16). Pełna lista jest w tabeli „Prowadzący” poniżej.
   - Karty: Prowadzący: prof. dr hab. inż. Marek Gosztyła (11 przedmiotów, semestr letni 2026/27)

### R2-14 ✓ — prof. Bichajło: wszystkie → w tym semestrze → letni

1. **Osoba pytająca:** Jakie przedmioty prowadzi prof. Bichajło?
   - **Asystent** (odpowiedz, 10,7 s): dr hab. inż. prof. PRz Lesław Bichajło prowadzi 29 przedmiotów według kart przedmiotów KRK. Prowadzi zajęcia na kierunkach: Budownictwo, Transport oraz Civil engineering. Przykładowe przedmioty to: 'Budowa dróg I', 'Budowa dróg II', 'Budownictwo drogowe', 'Czynnik ludzki w transporcie', 'Diagnostyka i utrzymanie dróg samochodowych'. Pełna lista przedmiotów z semestrami jest dostępna w tabeli 'Prowadzący' w kartach przedmiotów KRK.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Lesław Bichajło (25 przedmiotów)
2. **Osoba pytająca:** a w tym semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi prof. Bichajło w tym semestrze?”
   - **Asystent** (odpowiedz, 8,6 s): dr hab. inż. prof. PRz Lesław Bichajło prowadzi w semestrze zimowym 2026/27 11 przedmiotów według kart przedmiotów KRK. Łącznie w kartach ma 29 przedmiotów we wszystkich semestrach i cyklach. Przedmioty prowadzone w semestrze zimowym 2026/27 są na kierunkach: Budownictwo (7 przedmiotów), Transport (3 przedmioty), Civil engineering (1 przedmiot). Przykładowe przedmioty to: 'Budowa dróg II', 'Budownictwo drogowe', 'Diagnostyka i utrzymanie dróg samochodowych', 'Inżynieria ruchu drogowego', 'Konstrukcja nawierzchni drogowych'. Pełna lista z semestrami jest w tabeli 'Prowadzący' poniżej.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Lesław Bichajło (11 przedmiotów, semestr zimowy 2026/27)
3. **Osoba pytająca:** a w semestrze letnim?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi prof. Bichajło w semestrze letnim?”
   - **Asystent** (odpowiedz, 7,3 s): dr hab. inż. prof. PRz Lesław Bichajło prowadzi w semestrze letnim 2026/27 17 przedmiotów według kart przedmiotów KRK. Przedmioty te obejmują kierunki: Budownictwo (11 przedmiotów), Transport (4 przedmioty) oraz Civil engineering (2 przedmioty). Przykładowe przedmioty to: 'Budowa dróg I', 'Budownictwo drogowe', 'Czynnik ludzki w transporcie', 'Drogi samochodowe', 'Fundamentals of road engineering'. Pełna lista przedmiotów z podziałem na semestry jest dostępna w tabeli 'Prowadzący' w kartach przedmiotów KRK.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Lesław Bichajło (17 przedmiotów, semestr letni 2026/27)

### R2-15 ✓ — prof. Tupaj: wszystkie → w tym semestrze → letni

1. **Osoba pytająca:** Jakie przedmioty prowadzi prof. Tupaj?
   - **Asystent** (odpowiedz, 7,3 s): dr hab. inż. prof. PRz Mirosław Tupaj prowadzi 25 przedmiotów według kart przedmiotów KRK. Przykładowe przedmioty to: 'Badania nieniszczące złączy spawanych', 'Cieplno-chemiczne procesy obróbki materiałów', 'Inżynieria warstwy wierzchniej', 'Kontrola i badania nieniszczące', 'Kontrola i metody badawcze'. Pełna lista przedmiotów z podziałem na semestry i kierunki jest dostępna w tabeli 'Prowadzący' w kartach przedmiotów KRK. Należy pamiętać, że dane mogą być niepełne, ponieważ karty przedmiotów niektórych wydziałów są jeszcze pobierane na żądanie.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Mirosław Tupaj (25 przedmiotów)
2. **Osoba pytająca:** a w tym semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi prof. Tupaj w tym semestrze?”
   - **Asystent** (odpowiedz, 9,0 s): dr hab. inż. prof. PRz Mirosław Tupaj prowadzi w semestrze zimowym 2026/27 7 przedmiotów według kart przedmiotów KRK. Łącznie w kartach ma 25 przedmiotów we wszystkich semestrach i cyklach. Przedmioty prowadzone w semestrze zimowym 2026/27 dotyczą kierunków: Zarządzanie i inżynieria produkcji (4 przedmioty), Mechanika i budowa maszyn (2 przedmioty), Inteligentne systemy i technologie produkcji (2 przedmioty). Przykładowe przedmioty to: 'Badania nieniszczące złączy spawanych', 'Inżynieria warstwy wierzchniej', 'Kontrola i badania nieniszczące', 'Nowoczesne procesy odlewnicze', 'Odlewnictwo w przemyśle motoryzacyjnym'. Pełna lista z semestrami jest w tabeli 'Prowadzący' poniżej.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Mirosław Tupaj (7 przedmiotów, semestr zimowy 2026/27)
3. **Osoba pytająca:** a w semestrze letnim?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi prof. Tupaj w semestrze letnim?”
   - **Asystent** (odpowiedz, 8,5 s): dr hab. inż. prof. PRz Mirosław Tupaj prowadzi w semestrze letnim 2026/27 13 przedmiotów według kart przedmiotów KRK. Łącznie w kartach ma 25 przedmiotów we wszystkich semestrach i cyklach. Przedmioty prowadzone w semestrze letnim 2026/27 obejmują kierunki: Mechanika i budowa maszyn (6 przedmiotów), Zarządzanie i inżynieria produkcji (6 przedmiotów), Inteligentne systemy i technologie produkcji (4 przedmioty). Przykładowe przedmioty to: 'Badania nieniszczące złączy spawanych', 'Kontrola i badania nieniszczące', 'Kontrola i metody badawcze', 'Krystalizacja i właściwości stopów odlewniczych', 'Obróbka laserowa i mikrolaserowa'. Pełna lista z semestrami jest w tabeli 'Prowadzący' poniżej.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Mirosław Tupaj (13 przedmiotów, semestr letni 2026/27)

### R2-16 ✓ — dr Chmielowiec: wszystkie → w tym semestrze → letni

1. **Osoba pytająca:** Jakie przedmioty prowadzi dr Chmielowiec?
   - **Asystent** (odpowiedz, 7,0 s): dr Andrzej Chmielowiec prowadzi 29 przedmiotów według kart przedmiotów KRK. Na kierunku Mechanika i budowa maszyn prowadzi 13 przedmiotów, na Zarządzaniu i inżynierii produkcji - 9, a na Inteligentnych systemach i technologiach produkcji - 3. Przykładowe przedmioty to: Automatyzacja, Informatyka przemysłowa, Komputerowe wspomaganie projektowania, Komputerowe wspomaganie projektowania półfabrykatów, Komputerowe wspomaganie technologii. Pełna lista przedmiotów z semestrami jest dostępna w tabeli 'Prowadzący' w kartach przedmiotów KRK.
   - Karty: Prowadzący: dr Andrzej Chmielowiec (25 przedmiotów)
2. **Osoba pytająca:** a w tym semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr Chmielowiec w tym semestrze?”
   - **Asystent** (odpowiedz, 9,6 s): 
   - Karty: Prowadzący: dr Andrzej Chmielowiec (14 przedmiotów, semestr zimowy 2026/27)
3. **Osoba pytająca:** a w semestrze letnim?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr Chmielowiec w semestrze letnim?”
   - **Asystent** (odpowiedz, 8,3 s): dr Andrzej Chmielowiec prowadzi w semestrze letnim 2026/27 13 przedmiotów według kart przedmiotów KRK. Łącznie w kartach ma 29 przedmiotów we wszystkich semestrach i cyklach. Na kierunku Mechanika i budowa maszyn prowadzi 5 przedmiotów, na Zarządzanie i inżynieria produkcji - 5, a na Inteligentne systemy i technologie produkcji - 3. Przykładowe przedmioty to: 'Metody obliczeniowe i podstawy programowania', 'Modelowanie w projektowaniu maszyn', 'Praca dyplomowa', 'Praktyka dyplomowa (420h)', 'Programowanie obiektowe'. Pełna lista z semestrami jest w tabeli 'Prowadzący' poniżej.
   - Karty: Prowadzący: dr Andrzej Chmielowiec (13 przedmiotów, semestr letni 2026/27)

### R2-17 ✓ — dr Stecko: wszystkie → w tym semestrze → letni

1. **Osoba pytająca:** Jakie przedmioty prowadzi dr Stecko?
   - **Asystent** (odpowiedz, 6,9 s): dr Justyna Stecko prowadzi 46 przedmiotów według kart przedmiotów KRK. Przykładowe przedmioty to: 'Analiza i bezpieczeństwo informacji w organizacji', 'Bezpieczeństwo i wiarygodność informacji', 'Bezpieczeństwo informacji niejawnych w organizacji', 'Bezpieczeństwo żywności', 'Budowanie kompetencji miękkich'. Pełna lista przedmiotów z semestrami jest dostępna w tabeli 'Prowadzący' w kartach przedmiotów KRK.
   - Karty: Prowadzący: dr Justyna Stecko (25 przedmiotów)
2. **Osoba pytająca:** a w tym semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr Stecko w tym semestrze?”
   - **Asystent** (odpowiedz, 14,9 s): dr Justyna Stecko prowadzi w semestrze zimowym 2026/27 24 przedmiotów według kart przedmiotów KRK. Łącznie w kartach ma 46 przedmiotów we wszystkich semestrach i cyklach. Przedmioty obejmują kierunki: Bezpieczeństwo wewnętrzne, Zarządzanie, Matematyka, Elektronika i telekomunikacja oraz Architektura. Przykładowe przedmioty to: 'Bezpieczeństwo i wiarygodność informacji', 'Bezpieczeństwo informacji niejawnych w organizacji', 'Etyka biznesowa', 'Etyka w zarządzaniu', 'Kompetencje personalne i społeczne'. Pełna lista przedmiotów z semestrami jest dostępna w tabeli 'Prowadzący' w kartach przedmiotów KRK.
   - Karty: Prowadzący: dr Justyna Stecko (24 przedmiotów, semestr zimowy 2026/27)
3. **Osoba pytająca:** a w semestrze letnim?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr Stecko w semestrze letnim?”
   - **Asystent** (odpowiedz, 13,3 s): dr Justyna Stecko prowadzi w semestrze letnim 2026/27 23 przedmiotów według kart przedmiotów KRK. Przykładowe przedmioty to: 'Analiza i bezpieczeństwo informacji w organizacji', 'Bezpieczeństwo żywności', 'Budowanie kompetencji miękkich', 'Diploma Thesis', 'Emocje i motywacja'. Przedmioty są prowadzone na kierunkach: Bezpieczeństwo wewnętrzne, Zarządzanie, Inżynieria procesów biznesowych, Modern Management, Finanse i rachunkowość. Pełna lista przedmiotów z podziałem na semestry i kierunki jest dostępna w tabeli 'Prowadzący' w kartach przedmiotów KRK.
   - Karty: Prowadzący: dr Justyna Stecko (23 przedmiotów, semestr letni 2026/27)

### R2-18 ✓ — dr hab. Barć: wszystkie → w tym semestrze → letni

1. **Osoba pytająca:** Jakie przedmioty prowadzi dr hab. Barć?
   - **Asystent** (odpowiedz, 7,1 s): dr hab. inż. Marek Barć prowadzi 13 przedmiotów według kart przedmiotów KRK. Przykładowe przedmioty to: 'Bezpieczeństwo militarne', 'Bezpieczeństwo w komunikacji i transporcie', 'Infrastruktura i środki transportu', 'Infrastruktura krytyczna', 'Infrastruktura krytyczna w transporcie'. Pełna lista przedmiotów z semestrami jest dostępna w tabeli 'Prowadzący' w kartach przedmiotów KRK.
   - Karty: Prowadzący: dr hab. inż. Marek Barć (13 przedmiotów)
2. **Osoba pytająca:** a w tym semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr hab. Barć w tym semestrze?”
   - **Asystent** (odpowiedz, 7,3 s): dr hab. inż. Marek Barć prowadzi w semestrze zimowym 2026/27 7 przedmiotów według kart przedmiotów KRK. Przykładowe przedmioty to: 'Bezpieczeństwo militarne', 'Bezpieczeństwo w komunikacji i transporcie', 'Infrastruktura krytyczna', 'Infrastruktura krytyczna w transporcie', 'Obrona terytorialna kraju'. Pełna lista przedmiotów wraz z semestrami jest dostępna w tabeli 'Prowadzący' w kartach przedmiotów KRK.
   - Karty: Prowadzący: dr hab. inż. Marek Barć (7 przedmiotów, semestr zimowy 2026/27)
3. **Osoba pytająca:** a w semestrze letnim?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr hab. Barć w semestrze letnim?”
   - **Asystent** (odpowiedz, 8,4 s): Dr hab. inż. Marek Barć prowadzi w semestrze letnim 2026/2027 następujące przedmioty na kierunku Bezpieczeństwo wewnętrzne (I stopień, stacjonarne i niestacjonarne): 1) Infrastruktura i środki transportu, 2) Logistyka w zarządzaniu kryzysowym, 3) Procesy decyzyjne w sytuacjach kryzysowych, 4) Siły zbrojne RP, 5) Systemy bezpieczeństwa w transporcie, 6) Wybrane zagadnienia ochrony ludności i obrony cywilnej. Wszystkie przedmioty są realizowane w semestrze 4, zgodnie z planami studiów dla cykli 2023/2024, 2024/2025, 2025/2026 i 2026/2027.
   - Karty: Prowadzący: dr hab. inż. Marek Barć (6 przedmiotów, semestr letni 2026/27)

### R2-19 ✓ — prof. Tyrka: wszystkie → w tym semestrze → letni

1. **Osoba pytająca:** Jakie przedmioty prowadzi prof. Tyrka?
   - **Asystent** (odpowiedz, 6,2 s): prof. dr hab. inż. Mirosław Tyrka prowadzi 18 przedmiotów według kart przedmiotów KRK. Przykładowe przedmioty to: 'Biochemia i fizjologia roślin', 'Biochemia roślin', 'Bioinformatyka w analizie genomu', 'Biologia molekularna', 'Bioreaktory'. Pełna lista przedmiotów z podziałem na semestry i kierunki jest dostępna w tabeli 'Prowadzący' w kartach przedmiotów KRK. Dane mogą być niepełne, ponieważ część kart przedmiotów jest jeszcze pobierana na żądanie.
   - Karty: Prowadzący: prof. dr hab. inż. Mirosław Tyrka (18 przedmiotów)
2. **Osoba pytająca:** a w tym semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi prof. Tyrka w tym semestrze?”
   - **Asystent** (odpowiedz, 5,9 s): prof. dr hab. inż. Mirosław Tyrka prowadzi w semestrze zimowym 2026/27 14 przedmiotów według kart przedmiotów KRK: „Biochemia i fizjologia roślin”, „Bioinformatyka w analizie genomu”, „Biologia molekularna”, „Biotechnologia roślin”, „Diagnostyka molekularna” i 9 innych (łącznie w kartach: 18). Pełna lista jest w tabeli „Prowadzący” poniżej.
   - Karty: Prowadzący: prof. dr hab. inż. Mirosław Tyrka (14 przedmiotów, semestr zimowy 2026/27)
3. **Osoba pytająca:** a w semestrze letnim?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi prof. Tyrka w semestrze letnim?”
   - **Asystent** (odpowiedz, 9,5 s): W semestrze letnim 2026/27 prof. dr hab. inż. Mirosław Tyrka prowadzi następujące przedmioty: 'Biologia molekularna' (Biotechnologia, I st., stacjonarne, semestr 6), 'Bioreaktory' (koordynator, Inżynieria farmaceutyczna, I st., stacjonarne, semestr 6), 'Inżynieria genetyczna' (koordynator, Biotechnologia, I st., stacjonarne, semestr 6), 'Seminarium dyplomowe' (koordynator, Biotechnologia, II st., niestacjonarne i stacjonarne, semestr 3), 'Toksykologia' (koordynator, Biotechnologia, I st., stacjonarne, semestr 6). Dane pochodzą z kart przedmiotów w KRK i dotyczą cykli 2023/2024, 2024/2025, 2025/2026, 2026/2027.
   - Karty: Prowadzący: prof. dr hab. inż. Mirosław Tyrka (5 przedmiotów, semestr letni 2026/27)

### R2-20 ✓ — prof. Oliwa: wszystkie → w tym semestrze → letni

1. **Osoba pytająca:** Jakie przedmioty prowadzi prof. Oliwa?
   - **Asystent** (odpowiedz, 14,5 s): dr hab. inż. prof. PRz Rafał Oliwa prowadzi 19 przedmiotów według kart przedmiotów KRK. Prowadzi zajęcia na kierunkach: Technologia chemiczna (12 przedmiotów), Chemical Engineering and Technology (5 przedmiotów), Inżynieria chemiczna i procesowa (4 przedmioty), Inżynieria farmaceutyczna (3 przedmioty) oraz Inżynieria wzornictwa przemysłowego (1 przedmiot). Przykładowe przedmioty to: 'Inżynieria produktów nanostrukturalnych i kompozytowych', 'Kompozyty polimerowe', 'Komputerowe wspomaganie i symulacja procesów przetwórczych', 'Konstrukcja form wtryskowych', 'Materiały inżynierskie'. Pełna lista przedmiotów z semestrami jest dostępna w tabeli 'Prowadzący' w kartach przedmiotów KRK.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Rafał Oliwa (19 przedmiotów)
2. **Osoba pytająca:** a w tym semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi prof. Oliwa w tym semestrze?”
   - **Asystent** (odpowiedz, 16,4 s): dr hab. inż. prof. PRz Rafał Oliwa prowadzi w semestrze zimowym 2026/27 16 przedmiotów według kart przedmiotów KRK. Łącznie w kartach ma 19 przedmiotów we wszystkich semestrach i cyklach. Przedmioty prowadzone są na kierunkach: Technologia chemiczna (11 przedmiotów), Inżynieria chemiczna i procesowa (3), Inżynieria farmaceutyczna (2), Inżynieria wzornictwa przemysłowego (1) oraz Chemical Engineering and Technology (1). Przykładowe przedmioty to: 'Inżynieria produktów nanostrukturalnych i kompozytowych', 'Kompozyty polimerowe', 'Komputerowe wspomaganie i symulacja procesów przetwórczych', 'Konstrukcja form wtryskowych', 'Materiały inżynierskie'. Pełna lista z semestrami jest dostępna w tabeli 'Prowadzący' w kartach przedmiotów KRK.
   - Etapy: analiza 2,4 s, wyszukiwanie 0,7 s, weryfikacja 0,1 s, odpowiedz 13,2 s
   - Karty: Prowadzący: dr hab. inż. prof. PRz Rafał Oliwa (16 przedmiotów, semestr zimowy 2026/27)
3. **Osoba pytająca:** a w semestrze letnim?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi prof. Oliwa w semestrze letnim?”
   - **Asystent** (odpowiedz, 11,0 s): W semestrze letnim 2026/2027 prof. dr hab. inż. Rafał Oliwa prowadzi następujące przedmioty: 1) 'Materiały inżynierskie' (koordynator) na kierunku Chemical Engineering and Technology (I st., stacjonarne, semestr 4), 2) 'Projektowanie wyrobów i przetwórstwa tworzyw sztucznych' (koordynator) na tym samym kierunku (semestr 6), 3) 'Recykling tworzyw polimerowych' (koordynator) na tym samym kierunku (semestr 6), 4) 'Seminarium dyplomowe' (prowadzący) na kierunku Technologia chemiczna (II st., stacjonarne, semestr 3), 5) 'Technologia form leków' (koordynator) na kierunku Inżynieria farmaceutyczna (I st., stacjonarne, semestr 6), 6) 'Technologia przetwórstwa tworzyw polimerowych' (koordynator) na kierunkach: Chemical Engineering and Technology (I st., stacjonarne), Technologia chemiczna (I st., stacjonarne), Inżynieria chemiczna i procesowa (I st., stacjonarne) (semestr 6 i 7). Dane pochodzą z …
   - Karty: Prowadzący: dr hab. inż. prof. PRz Rafał Oliwa (6 przedmiotów, semestr letni 2026/27)

### R2-21 ✓ — prof. Banaś: wszystkie → w tym semestrze → letni

1. **Osoba pytająca:** Jakie przedmioty prowadzi prof. Banaś?
   - **Asystent** (odpowiedz, 6,7 s): prof. dr hab. Józef Banaś prowadzi 11 przedmiotów według kart przedmiotów KRK. Na kierunku Matematyka prowadzi 9 przedmiotów, a na kierunku Logistyka - 2 przedmioty. Przykładowe przedmioty to: 'Analiza matematyczna 1', 'Analiza matematyczna 2', 'Funkcje rzeczywiste', 'Matematyka I', 'Matematyka II'. Pełna lista przedmiotów z semestrami jest dostępna w tabeli 'Prowadzący' w kartach przedmiotów KRK.
   - Karty: Prowadzący: prof. dr hab. Józef Banaś (11 przedmiotów)
2. **Osoba pytająca:** a w tym semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi prof. Banaś w tym semestrze?”
   - **Asystent** (odpowiedz, 7,5 s): prof. dr hab. Józef Banaś prowadzi w semestrze zimowym 2026/27 7 przedmiotów według kart przedmiotów KRK. Łącznie w kartach ma 11 przedmiotów we wszystkich semestrach i cyklach. Na kierunku Matematyka prowadzi 6 przedmiotów, a na kierunku Logistyka - 1. Przykładowe przedmioty to: Analiza matematyczna 1, Matematyka I, Matematyka wyższa po angielsku, Seminarium dyplomowe, Seminarium magisterskie. Pełna lista z semestrami jest w tabeli 'Prowadzący' poniżej.
   - Karty: Prowadzący: prof. dr hab. Józef Banaś (7 przedmiotów, semestr zimowy 2026/27)
3. **Osoba pytająca:** a w semestrze letnim?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi prof. Banaś w semestrze letnim?”
   - **Asystent** (odpowiedz, 9,0 s): W semestrze letnim 2026/2027 prof. dr hab. Józef Banaś prowadzi następujące przedmioty: 'Analiza matematyczna 2' na kierunku Matematyka (I st., stacjonarne), 'Funkcje rzeczywiste' na kierunku Matematyka (II st., stacjonarne), 'Matematyka II' na kierunku Logistyka (I st., niestacjonarne), 'Seminarium dyplomowe' na kierunku Matematyka (I st., stacjonarne) oraz 'Seminarium magisterskie' na kierunku Matematyka (II st., stacjonarne). Dane te pochodzą z kart przedmiotów w KRK i dotyczą cykli 2025/2026 oraz 2026/2027.
   - Karty: Prowadzący: prof. dr hab. Józef Banaś (5 przedmiotów, semestr letni 2026/27)

### R2-22 ✓ — dr Wojnarowska: wszystkie → w tym semestrze → letni

1. **Osoba pytająca:** Jakie przedmioty prowadzi dr Wojnarowska?
   - **Asystent** (odpowiedz, 7,2 s): dr inż Wiktoria Wojnarowska prowadzi 11 przedmiotów według kart przedmiotów KRK. Przedmioty te obejmują m.in. 'Analizę numeryczną i doświadczalną w zastosowaniach medycznych', 'Biomechanikę narządu ruchu', 'Endoprotezy, implanty i sztuczne narządy', 'Modelowanie przepływów' oraz 'Moduł wybieralny specjalistyczny'. Wszystkie przedmioty są prowadzone na kierunku Inżynieria w medycynie. Pełna lista przedmiotów z podziałem na semestry i cykle jest dostępna w tabeli 'Prowadzący' w kartach przedmiotów KRK.
   - Karty: Prowadzący: dr inż Wiktoria Wojnarowska (11 przedmiotów)
2. **Osoba pytająca:** a w tym semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr Wojnarowska w tym semestrze?”
   - **Asystent** (odpowiedz, 10,6 s): W semestrze zimowym 2026/27 dr inż. Wiktoria Wojnarowska prowadzi następujące przedmioty: 1) 'Analiza numeryczna i doświadczalna w zastosowaniach medycznych' (koordynator, Inżynieria w medycynie, II st., stacjonarne, semestr 2), 2) 'Modelowanie przepływów' (koordynator, Inżynieria w medycynie, II st., stacjonarne, semestr 2), 3) 'Podstawy anatomii i fizjologii człowieka' (koordynator, Inżynieria w medycynie, I st., stacjonarne, semestr 1), 4) 'Podstawy biomechaniki' (koordynator, Inżynieria w medycynie, I st., stacjonarne, semestr 3), 5) 'Podstawy diagnostyki obrazowej' (koordynator, Inżynieria w medycynie, I st., stacjonarne, semestr 5), 6) 'Wprowadzenie do inżynierii medycznej' (koordynator, Inżynieria w medycynie, I st., stacjonarne, semestr 1). Dane pochodzą z kart przedmiotów w KRK i dotyczą wyłącznie semestru zimowego 2026/27.
   - Karty: Prowadzący: dr inż Wiktoria Wojnarowska (6 przedmiotów, semestr zimowy 2026/27)
3. **Osoba pytająca:** a w semestrze letnim?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr Wojnarowska w semestrze letnim?”
   - **Asystent** (odpowiedz, 9,9 s): Dane z kart przedmiotów w KRK wskazują, że dr inż. Wiktoria Wojnarowska prowadzi następujące przedmioty w semestrze letnim 2026/27: 'Biomechanika narządu ruchu' (koordynator, Inżynieria w medycynie, II st., stacjonarne, semestr 1, cykl 2026/2027), 'Endoprotezy, implanty i sztuczne narządy' (koordynator, Inżynieria w medycynie, I st., stacjonarne, semestr 4, cykle 2025/2026, 2026/2027) oraz 'Moduł wybieralny specjalistyczny' (koordynator, Inżynieria w medycynie, II st., stacjonarne, semestr 3, cykl 2025/2026). Należy jednak zaznaczyć, że lista może być niepełna, ponieważ karty przedmiotów części wydziałów są jeszcze pobierane na żądanie.
   - Karty: Prowadzący: dr inż Wiktoria Wojnarowska (3 przedmiotów, semestr letni 2026/27)

### R2-23 ✓ — prof. Korkosz: wszystkie → w tym semestrze → letni

1. **Osoba pytająca:** Jakie przedmioty prowadzi prof. Korkosz?
   - **Asystent** (odpowiedz, 6,9 s): dr hab. inż. prof. PRz Mariusz Korkosz prowadzi 24 przedmiotów według kart przedmiotów KRK. Przykładowe przedmioty to: 'Awaryjność i diagnostyka układów elektromaszynowych', 'Awaryjność i eksploatacja maszyn i urządzeń elektrycznych', 'Diagnostyka systemów elektromaszynowych'. Pełna lista przedmiotów z podziałem na semestry i kierunki jest dostępna w tabeli 'Prowadzący' w kartach przedmiotów KRK. Należy pamiętać, że dane mogą być niepełne, ponieważ nie wszystkie karty przedmiotów zostały jeszcze pobrane.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Mariusz Korkosz (24 przedmiotów)
2. **Osoba pytająca:** a w tym semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi prof. Korkosz w tym semestrze?”
   - **Asystent** (odpowiedz, 16,4 s): dr hab. inż. prof. PRz Mariusz Korkosz prowadzi w semestrze zimowym 2026/27 11 przedmiotów według kart przedmiotów KRK. Łącznie w kartach ma 24 przedmioty we wszystkich semestrach i cyklach. Przedmioty prowadzone w semestrze zimowym 2026/27 obejmują kierunki: Elektrotechnika (10 przedmiotów), Energetyka (1 przedmiot), Inżynieria materiałowa (1 przedmiot), Elektromobilność (1 przedmiot). Przykładowe przedmioty to: 'Awaryjność i diagnostyka układów elektromaszynowych', 'Diagnostyka systemów przetwarzania energii elektrycznej', 'Diagnostyka układów elektromaszynowych', 'Eksploatacja instalacji energetycznych', 'Geometria i grafika inżynierska'. Pełna lista z semestrami jest dostępna w tabeli 'Prowadzący' w kartach przedmiotów KRK.
   - Etapy: analiza 2,1 s, wyszukiwanie 0,5 s, weryfikacja 0,1 s, odpowiedz 13,7 s
   - Karty: Prowadzący: dr hab. inż. prof. PRz Mariusz Korkosz (11 przedmiotów, semestr zimowy 2026/27)
3. **Osoba pytająca:** a w semestrze letnim?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi prof. Korkosz w semestrze letnim?”
   - **Asystent** (odpowiedz, 8,4 s): dr hab. inż. prof. PRz Mariusz Korkosz prowadzi w semestrze letnim 2026/27 12 przedmiotów według kart przedmiotów KRK. Łącznie w kartach ma 24 przedmioty we wszystkich semestrach i cyklach. Przedmioty prowadzone w semestrze letnim 2026/27 obejmują kierunki: Elektrotechnika (11 przedmiotów), Elektromobilność (2 przedmioty) i Nowoczesne materiały lotnicze (1 przedmiot). Przykładowe przedmioty to: 'Awaryjność i diagnostyka układów elektromaszynowych', 'Diagnostyka systemów elektromaszynowych', 'Eksploatacja generatorów', 'Maszyny elektryczne', 'Modelowanie układów elektroenergetycznych'. Pełna lista z semestrami jest dostępna w tabeli 'Prowadzący' w kartach przedmiotów KRK.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Mariusz Korkosz (12 przedmiotów, semestr letni 2026/27)

### R2-24 ✓ — dr Leśko: wszystkie → w tym semestrze → letni

1. **Osoba pytająca:** Jakie przedmioty prowadzi dr Leśko?
   - **Asystent** (odpowiedz, 6,6 s): dr inż. Marcin Leśko prowadzi 15 przedmiotów według kart przedmiotów KRK. Przykładowe przedmioty to: 'Bezpieczeństwo użytkowania urządzeń elektrycznych', 'Bezpieczne systemy oświetlenia', 'Elektroenergetyka', 'Inżynieria materiałowa', 'Komputerowe wspomaganie prac projektowych instalacji elektrycznych'. Pełna lista przedmiotów z semestrami jest dostępna w tabeli 'Prowadzący' w kartach przedmiotów KRK.
   - Karty: Prowadzący: dr inż. Marcin Leśko (15 przedmiotów)
2. **Osoba pytająca:** a w tym semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr Leśko w tym semestrze?”
   - **Asystent** (odpowiedz, 8,1 s): dr inż. Marcin Leśko prowadzi w semestrze zimowym 2026/27 7 przedmiotów według kart przedmiotów KRK. Łącznie w kartach ma 15 przedmiotów we wszystkich semestrach i cyklach. W semestrze zimowym 2026/27 prowadzi 5 przedmiotów na kierunku Elektrotechnika, 1 na Inżynierii wzornictwa przemysłowego i 1 na Elektromobilności. Przykładowe przedmioty to: Elektroenergetyka, Komputerowe wspomaganie prac projektowych instalacji elektrycznych, Oświetlenie użytkowe, Techniki oświetlania, Techniki oświetlenia. Pełna lista z semestrami jest w tabeli 'Prowadzący' poniżej.
   - Karty: Prowadzący: dr inż. Marcin Leśko (7 przedmiotów, semestr zimowy 2026/27)
3. **Osoba pytająca:** a w semestrze letnim?
   - Pytanie rozumiane jako: „Jakie przedmioty prowadzi dr Leśko w semestrze letnim?”
   - **Asystent** (odpowiedz, 8,0 s): W semestrze letnim 2026/2027 dr inż. Marcin Leśko prowadzi następujące przedmioty: 'Elektroenergetyka' na kierunku Elektrotechnika (I st., stacjonarne i niestacjonarne), 'Modelowanie układów świetlno-optycznych' na kierunku Elektrotechnika (II st., stacjonarne i niestacjonarne) oraz 'Projektowanie iluminacji' na kierunku Elektrotechnika (II st., stacjonarne i niestacjonarne). Dane pochodzą z kart przedmiotów w KRK i obejmują cykle 2025/2026 i 2026/2027.
   - Karty: Prowadzący: dr inż. Marcin Leśko (4 przedmiotów, semestr letni 2026/27)

### R3-01 ✓ — zmiana tematu po dr Paszkiewicz: plan kierunku bez nazwiska z rozmowy

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie przedmioty prowadzi dr Paszkiewicz?
   - **Asystent** (odpowiedz, 7,3 s): dr inż. Andrzej Paszkiewicz prowadzi 16 przedmiotów według kart przedmiotów KRK. Łącznie w kartach ma 16 przedmiotów we wszystkich semestrach i cyklach, w tym 11 na kierunku Informatyka, 5 na Inżynieria i analiza danych, 2 na Elektronika i telekomunikacja oraz 1 na Elektrotechnika. Przykładowe przedmioty to: 'Administracja systemów rozproszonych', 'Pracownia problemowa 2', 'Projektowanie systemów i sieci komputerowych', 'Sieci komputerowe', 'Zarządzanie projektami i ryzykiem'. Pełna lista z semestrami jest dostępna w tabeli 'Prowadzący' w kartach przedmiotów.
   - Karty: Prowadzący: dr inż. Andrzej Paszkiewicz (16 przedmiotów)
2. **Osoba pytająca:** Jakie przedmioty są na 3 semestrze informatyki I stopnia?
   - **Asystent** (odpowiedz, 6,2 s): Na 3 semestrze informatyki I stopnia na Politechnice Rzeszowskiej w cyklu kształcenia 2025/2026 obowiązują następujące przedmioty: Algorytmy kombinatoryczne, Grafika komputerowa, Język obcy, Metody probabilistyczne i statystyka, Organizacja i zarządzanie małą firmą informatyczną, Organizacja pracy i komunikacja w zespole, Programowanie w języku C++, Systemy operacyjne.
   - Przyciski: „Informatyka w przedsiębiorstwie”; „Inżynieria systemów informatycznych”; „Inżynieria systemów złożonych”; „Sztuczna inteligencja”; „Studia niestacjonarne”
   - Karty: Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3

### R3-02 ✓ — zmiana tematu po dr Kowalik: plan kierunku bez nazwiska z rozmowy

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie przedmioty prowadzi dr Kowalik?
   - **Asystent** (odpowiedz, 1,2 s): dr inż. Marcin Kowalik prowadzi 9 przedmiotów według kart przedmiotów KRK. Łącznie w kartach przedmiotów ma 9 przedmiotów we wszystkich semestrach i cyklach, w tym 5 na kierunku Inżynieria i analiza danych, 2 na Inżynieria w medycynie, 1 na Informatyka i 1 na Lotnictwo i kosmonautyka. Przykładowe przedmioty to: 'Elementy sztucznej inteligencji', 'Informatyka kwantowa', 'Uczenie maszynowe', 'Wprowadzenie do sztucznej inteligencji', 'Zastosowania sztucznej inteligencji w analizie danych medycznych'. Pełna lista z semestrami jest dostępna w tabeli 'Prowadzący' w kartach przedmiotów.
   - Karty: Prowadzący: dr inż. Marcin Kowalik (9 przedmiotów)
2. **Osoba pytająca:** A jakie zajęcia są na 1 semestrze na matematyce I stopnia?
   - **Asystent** (odpowiedz, 8,0 s): Na pierwszym semestrze studiów pierwszego stopnia na kierunku matematyka na Wydziale Matematyki i Fizyki Stosowanej Politechniki Rzeszowskiej w cyklu kształcenia 2025/2026 obowiązują następujące przedmioty: Analiza matematyczna I, Historia gospodarcza, Kompetencje psychospołeczne w organizacji, Ochrona własności intelektualnej, Repetytorium z matematyki, Technologie informacyjne, Wstęp do algebry liniowej i geometrii analitycznej oraz Wstęp do logiki i teorii mnogości. Łącznie jest to 30 punktów ECTS i 405 godzin zajęć.
   - Karty: Program studiów: Matematyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1

### R3-03 ✓ — zmiana tematu po prof. Majka: plan kierunku bez nazwiska z rozmowy

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie przedmioty prowadzi prof. Majka?
   - **Asystent** (odpowiedz, 5,4 s): dr hab. inż. prof. PRz Andrzej Majka prowadzi 25 przedmiotów według kart przedmiotów KRK. Przykładowe przedmioty to: 'Dynamika lotu statków powietrznych i kosmicznych', 'Dynamika lotu śmigłowców', 'Komputerowe wspomaganie projektowania samolotu', 'Konstrukcja i osiągi samolotu 3', 'Mechanika lotu (K)'. Pełna lista przedmiotów z semestrami jest dostępna w tabeli 'Prowadzący' w kartach przedmiotów KRK.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Andrzej Majka (25 przedmiotów)
2. **Osoba pytająca:** A jakie przedmioty ma na 5 semestrze kolega z lotnictwa i kosmonautyki I stopnia?
   - **Asystent** (odpowiedz, 10,7 s): Na 5 semestrze studiów I stopnia na kierunku Lotnictwo i kosmonautyka (profil ogólnoakademicki, cykl kształcenia 2024/2025) kolega ma następujące przedmioty wspólne dla wszystkich specjalności: 'Język obcy' (30 godz., 2 ECTS, zaliczenie) oraz 'Mechanika lotu 1' (75 godz., 5 ECTS, egzamin). Dodatkowo, w zależności od wybranej specjalności, ma przedmioty specjalnościowe, np. dla specjalności 'Pilotaż': 'Instalacje pokładowe', 'Konstrukcja i osiągi samolotu 1', 'Meteorologia 2', 'Metrologia [C]', 'Nawigacja 2', 'Podstawy automatyki (C)', 'Przygotowanie do lotów 2', 'Trening kondycyjny 1'; dla 'Samoloty': 'Aerodynamika 2 (K)', 'Konstrukcja samolotu 1'; dla 'Silniki lotnicze': 'Aerodynamika 2 (B)', 'Teoria silników lotniczych' itd. Dokładny program zależy od wybranej specjalności, którą można ustawić w 'Twoje studia' lub wybrać w trakcie studiów.
   - Przyciski: „Awionika”; „Pilotaż”; „Samoloty”; „Silniki lotnicze”; „Zarządzanie ruchem lotniczym”
   - Karty: Program studiów: Lotnictwo i kosmonautyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5

### R3-04 ✓ — zmiana tematu po dr Stecko: plan kierunku bez nazwiska z rozmowy

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie przedmioty prowadzi dr Stecko?
   - **Asystent** (odpowiedz, 5,1 s): dr Justyna Stecko prowadzi 46 przedmiotów według kart przedmiotów KRK. W zakresie kierunku Inżynieria i analiza danych prowadzi 2 przedmioty. Przykładowe przedmioty to: 'Kompetencje psychospołeczne w organizacji', 'Analiza i bezpieczeństwo informacji w organizacji', 'Bezpieczeństwo informacji niejawnych w organizacji'. Pełna lista przedmiotów z semestrami jest dostępna w tabeli 'Prowadzący' w kartach przedmiotów KRK.
   - Karty: Prowadzący: dr Justyna Stecko (25 przedmiotów)
2. **Osoba pytająca:** Jakie zajęcia ma na 3 semestrze znajomy z logistyki I stopnia?
   - **Asystent** (odpowiedz, 9,5 s): Na 3 semestrze studiów I stopnia na kierunku logistyka (profil ogólnoakademicki, cykl kształcenia 2025/2026, Wydział Zarządzania) obowiązują następujące zajęcia: Grafika inżynierska (45 godz., 3 ECTS), Infrastruktura logistyczna (45 godz., 3 ECTS), Język obcy (30 godz., 2 ECTS), Logistyka dystrybucji (30 godz., 2 ECTS), Logistyka zaopatrzenia i produkcji (60 godz., 5 ECTS), Normalizacja i system zarządzania jakością w logistyce (60 godz., 4 ECTS), Podstawy gospodarki odpadami (60 godz., 4 ECTS), Techniczne aspekty transportu (30 godz., 2 ECTS), Wnioskowanie statystyczne (60 godz., 5 ECTS). Program może się różnić dla innych roczników lub wydziałów.
   - Przyciski: „Obsługa portów lotniczych”; „Systemy transportowe”; „Zarządzanie procesami logistycznymi”; „Studia niestacjonarne”
   - Karty: Program studiów: Logistyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3

### R3-05 ✓ — zmiana tematu po prof. Tyrka: plan kierunku bez nazwiska z rozmowy

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie przedmioty prowadzi prof. Tyrka?
   - **Asystent** (odpowiedz, 9,7 s): prof. dr hab. inż. Mirosław Tyrka prowadzi 18 przedmiotów według kart przedmiotów KRK. Łącznie w kartach przedmiotów ma 18 przedmiotów, w tym 17 na kierunku Biotechnologia i 2 na kierunku Inżynieria farmaceutyczna. Przykładowe przedmioty to: 'Biochemia i fizjologia roślin', 'Biochemia roślin', 'Bioinformatyka w analizie genomu', 'Biologia molekularna', 'Bioreaktory'. Pełna lista przedmiotów z semestrami jest dostępna w tabeli 'Prowadzący' w kartach przedmiotów KRK.
   - Karty: Prowadzący: prof. dr hab. inż. Mirosław Tyrka (18 przedmiotów)
2. **Osoba pytająca:** A co jest na 2 semestrze biotechnologii I stopnia?
   - **Asystent** (odpowiedz, 12,3 s): Na 2 semestrze biotechnologii I stopnia na Politechnice Rzeszowskiej w cyklu kształcenia 2025/2026 obowiązują następujące przedmioty: Biologia komórki (4 ECTS, egzamin), Chemia ogólna i nieorganiczna (7 ECTS, egzamin), Fizyka (4 ECTS, egzamin), Komputerowa grafika inżynierska (CAD) (4 ECTS, zaliczenie), Matematyka (6 ECTS, egzamin), Przedmiot wybierany 2.1 (2 ECTS, zaliczenie), Technologie informacyjne (3 ECTS, zaliczenie) oraz Wychowanie fizyczne (0 ECTS, zaliczenie). Przedmioty te są częścią programu studiów dla kierunku biotechnologia, studia pierwszego stopnia, stacjonarne, profil ogólnoakademicki.
   - Przyciski: „Biochemia stosowana”; „Oczyszczanie i analiza produktów biotechnologicznych”
   - Karty: Program studiów: Biotechnologia, pierwszego stopnia, stacjonarne, 2025/2026, semestr 2

### R3-06 ✓ — zmiana tematu po prof. Gosztyła: plan kierunku bez nazwiska z rozmowy

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie przedmioty prowadzi prof. Gosztyła?
   - **Asystent** (odpowiedz, 4,5 s): prof. dr hab. inż. Marek Gosztyła prowadzi 16 przedmiotów według kart przedmiotów KRK. Przykładowe przedmioty to: 'Historia architektury polskiej 2', 'Historia urbanistyki', 'Inwentaryzacja architektoniczna obiektów historycznych', 'Ochrona dziedzictwa i konserwacja', 'Praca dyplomowa'. Pełna lista przedmiotów z semestrami jest dostępna w tabeli 'Prowadzący' w kartach przedmiotów KRK.
   - Karty: Prowadzący: prof. dr hab. inż. Marek Gosztyła (16 przedmiotów)
2. **Osoba pytająca:** A jakie przedmioty są na 1 semestrze architektury I stopnia?
   - **Asystent** (odpowiedz, 7,8 s): Na podstawie dostępnych danych z programu studiów dla kierunku Architektura, studia pierwszego stopnia, stacjonarne, cykl kształcenia 2025/2026, przedmioty obowiązkowe na 1 semestrze to: 'Budownictwo ogólne i materiałoznawstwo', 'Geometria wykreślna', 'Historia architektury powszechnej', 'Historia urbanistyki', 'Kompetencje personalne i społeczne', 'Komputerowe wspomaganie projektowania AutoCad', 'Matematyka', 'Projektowanie architektoniczne wstępne', 'Rysunek oraz malarstwo. Techniki warsztatowe', 'Technologie informacyjne'. Łącznie 31 ECTS i 450 godzin zajęć.
   - Karty: Program studiów: Architektura, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1

### R3-07 ✓ — zmiana tematu po prof. Korkosz: plan kierunku bez nazwiska z rozmowy

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie przedmioty prowadzi prof. Korkosz?
   - **Asystent** (odpowiedz, 7,4 s): dr hab. inż. prof. PRz Mariusz Korkosz prowadzi 24 przedmiotów według kart przedmiotów KRK. Łącznie w kartach przedmiotów ma 24 przedmioty we wszystkich semestrach i cyklach, w tym 11 w semestrze zimowym 2026/27 i 12 w semestrze letnim 2026/27. Przykładowe przedmioty to: 'Awaryjność i diagnostyka układów elektromaszynowych', 'Awaryjność i eksploatacja maszyn i urządzeń elektrycznych', 'Awaryjność i eksploatacja systemów przetwarzania energii', 'Diagnostyka systemów elektromaszynowych', 'Diagnostyka systemów przetwarzania energii elektrycznej'. Pełna lista z semestrami jest dostępna w tabeli 'Prowadzący' w kartach przedmiotów KRK.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Mariusz Korkosz (24 przedmiotów)
2. **Osoba pytająca:** Jakie zajęcia ma w tym semestrze moja siostra na 3 semestrze elektrotechniki I stopnia?
   - **Asystent** (odpowiedz, 9,7 s): Na 3 semestrze elektrotechniki I stopnia na Wydziale Elektrotechniki i Informatyki Politechniki Rzeszowskiej w cyklu kształcenia 2025/2026 siostra ma następujące zajęcia obowiązkowe: 'Automatyka i sterowanie' (60 godz., 4 ECTS, zaliczenie), 'Elektronika' (60 godz., 4 ECTS, zaliczenie), 'Inżynieria materiałowa w elektrotechnice' (45 godz., 4 ECTS, egzamin), 'Język obcy' (30 godz., 2 ECTS, zaliczenie), 'Metrologia elektryczna' (45 godz., 4 ECTS, egzamin), 'Podstawy mechaniki i mechatroniki' (35 godz., 3 ECTS, zaliczenie), 'Sygnały i układy' (55 godz., 5 ECTS, egzamin), 'Teoria pola elektromagnetycznego' (60 godz., 4 ECTS, zaliczenie). Program może się różnić dla innych roczników.
   - Przyciski: „Bezpieczeństwo i niezawodność systemów elektrycznych”; „Odnawialne źródła energii i technika świetlna”; „Sterowanie napędami elektrycznymi”; „Studia niestacjonarne”
   - Karty: Program studiów: Elektrotechnika, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3

### R3-08 ✓ — zmiana tematu po prof. Tupaj: plan kierunku bez nazwiska z rozmowy

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie przedmioty prowadzi prof. Tupaj?
   - **Asystent** (odpowiedz, 7,0 s): dr hab. inż. prof. PRz Mirosław Tupaj prowadzi 25 przedmiotów według kart przedmiotów KRK. Łącznie w kartach ma 25 przedmiotów we wszystkich semestrach i cyklach, w tym 7 w semestrze zimowym 2026/27 i 13 w semestrze letnim 2026/27. Przykładowe przedmioty to: 'Badania nieniszczące złączy spawanych', 'Cieplno-chemiczne procesy obróbki materiałów', 'Inżynieria warstwy wierzchniej', 'Kontrola i badania nieniszczące', 'Kontrola i metody badawcze'. Pełna lista z semestrami jest dostępna w tabeli 'Prowadzący' w kartach przedmiotów KRK. Należy pamiętać, że karty przedmiotów części wydziałów są jeszcze pobierane na żądanie, więc lista może być niepełna.
   - Karty: Prowadzący: dr hab. inż. prof. PRz Mirosław Tupaj (25 przedmiotów)
2. **Osoba pytająca:** A jakie zajęcia ma na 3 semestrze kolega z ZIP na WMT I stopnia?
   - **Asystent** (odpowiedz, 9,2 s): Odpowiedź na pytanie o zajęcia na 3 semestrze kierunku Zarządzanie i inżynieria produkcji (ZIP) na Wydziale Mechaniczno-Technologicznym (WMT) I stopnia wynika z danych programu studiów, a nie z przepisów wymienionych w liście. Program studiów dla cyklu 2025/2026 przewiduje następujące przedmioty obowiązkowe na semestrze 3: Informatyka przemysłowa, Język obcy, Kontrola i badania nieniszczące, Podstawy metrologii, Rachunek kosztów dla inżynierów, Technologie obróbki skrawaniem, Technologie spajania, Teoretyczne podstawy projektowania inżynierskiego, Zarządzanie produkcją i usługami. Łącznie 360 godzin i 30 ECTS. Dla innych roczników program może się różnić.
   - Przyciski: „Studia niestacjonarne”
   - Karty: Program studiów: Zarządzanie i inżynieria produkcji, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3

### R4-01 ✓ — Inżynieria i analiza danych: semestr 2 → korekta 1 → egzaminy → trzeci przedmiot → opłata

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 11,7 s): W semestrze 2 studiów drugiego stopnia na kierunku Inżynieria i analiza danych, profil praktyczny, masz następujące zajęcia: 1. Analiza danych przemysłowych (wykład i laboratorium, 2 ECTS), 2. Analizy statystyczne (wykład i laboratorium, 3 ECTS), 3. Drzewa decyzyjne (wykład i laboratorium, 2 ECTS), 4. Język Python w analizie danych (wykład, laboratorium, projekt/seminarium, 4 ECTS), 5. Pracownia problemowa II (projekt/seminarium, 2 ECTS), 6. Przedmiot wybieralny II (do wyboru: Historia idei i odkryć naukowych lub Historia matematyki, 3 ECTS), 7. Seminarium dyplomowe I (ćwiczenia, 2 ECTS), 8. Statystyka wielowymiarowa (wykład, ćwiczenia, laboratorium, 4 ECTS), 9. Wybrane zagadnienia informatyki po angielsku (ćwiczenia, projekt/seminarium, 2 ECTS), 10. Wyzwania technologiczne Przemysłu 4.0 (wykład, laboratorium, projekt/seminarium, 3 ECTS), 11. Zarządzanie projektami i ryzykiem (wykład, ćw…
   - Karty: Program studiów: Inżynieria i analiza danych, drugiego stopnia, stacjonarne, 2025/2026, semestr 2
2. **Osoba pytająca:** ja jestem na 1 semestrze
   - Pytanie rozumiane jako: „Jakie mam zajęcia na 1. semestrze?”
   - **Asystent** (odpowiedz, 16,7 s): Na 1. semestrze studiów na kierunku Inżynieria i analiza danych, studia drugiego stopnia, stacjonarne, masz następujące zajęcia obowiązkowe: 1. 'Aspekty społeczne gromadzenia i analizy danych' (wykład 15 godz., 2 ECTS, zaliczenie), 2. 'Elementy algebry abstrakcyjnej i teorii liczb' (wykład 30 godz., ćwiczenia 30 godz., 4 ECTS, egzamin), 3. 'Informatyka kwantowa' (wykład 15 godz., ćwiczenia 15 godz., 2 ECTS, zaliczenie), 4. 'Metody matematyki dyskretnej w analizie danych' (wykład 15 godz., ćwiczenia 15 godz., laboratorium 15 godz., 3 ECTS, zaliczenie), 5. 'Metody probabilistyczne w analizie ryzyka' (wykład 30 godz., ćwiczenia 30 godz., laboratorium 15 godz., 4 ECTS, egzamin), 6. 'Polityka cyberbezpieczeństwa danych' (wykład 15 godz., projekt/seminarium 30 godz., 3 ECTS, zaliczenie), 7. 'Pracownia problemowa I' (projekt/seminarium 15 godz., 3 ECTS, zaliczenie), 8. 'Przedmiot wybieralny I' …
   - Etapy: analiza 2,3 s, wyszukiwanie 1,4 s, weryfikacja 0,1 s, odpowiedz 13,0 s
   - Karty: Program studiów: Inżynieria i analiza danych, drugiego stopnia, stacjonarne, 2025/2026, semestr 1
3. **Osoba pytająca:** a z czego mam egzamin?
   - Pytanie rozumiane jako: „Jakie mam zajęcia na 1. semestrze — z których przedmiotów jest egzamin?”
   - **Asystent** (odpowiedz, 6,4 s): Na 1. semestrze studiów na kierunku Inżynieria i analiza danych, studia drugiego stopnia, stacjonarne, egzaminy są przewidziane z następujących przedmiotów: 'Elementy algebry abstrakcyjnej i teorii liczb' oraz 'Metody probabilistyczne w analizie ryzyka' i 'Zaawansowane metody eksploracji danych'. Pozostałe przedmioty kończą się zaliczeniem. Pełna lista przedmiotów obowiązkowych semestru 1 (10 przedmiotów) jest w tabeli „Program studiów” poniżej.
   - Karty: Program studiów: Inżynieria i analiza danych, drugiego stopnia, stacjonarne, 2025/2026, semestr 1
4. **Osoba pytająca:** a kto prowadzi ten trzeci przedmiot?
   - Pytanie rozumiane jako: „Kto prowadzi przedmiot „Zaawansowane metody eksploracji danych”?”
   - **Asystent** (odpowiedz, 5,3 s): Przedmiot 'Zaawansowane metody eksploracji danych' prowadzi mgr inż. Bartosz Kowal. Koordynatorem przedmiotu jest dr Michał Piętal. Informacje te pochodzą z karty przedmiotu w KRK, która jest dostępna dla studentów kierunku Inżynieria i analiza danych, studia drugiego stopnia, stacjonarne, cykl kształcenia 2025/2026.
   - Karty: Karta przedmiotu: Zaawansowane metody eksploracji danych (Inżynieria i analiza danych)
5. **Osoba pytająca:** ile zapłacę jak go nie zdam i będę powtarzał?
   - Pytanie rozumiane jako: „Ile zapłacę za powtarzanie przedmiotu „Zaawansowane metody eksploracji danych”?”
   - **Asystent** (odpowiedz, 7,3 s): Opłata za powtarzanie przedmiotu 'Zaawansowane metody eksploracji danych' wynosi 1380 zł. Kwota ta jest obliczana jako iloczyn liczby godzin powtarzanych zajęć (60 godzin) i stawki godzinowej ustalonej dla Wydziału Matematyki i Fizyki Stosowanej (23 zł za godzinę). Opłata nie zależy od liczby punktów ECTS i jest ustalana przez dziekana. [10], [4], [26]
   - Karty: Program studiów: Inżynieria i analiza danych, drugiego stopnia, stacjonarne, 2025/2026; Wyliczenie opłaty

### R4-02 ✓ — Informatyka: semestr 5 → korekta 4 → egzaminy → trzeci przedmiot → opłata

Profil USOS: Informatyka, I st., WEiI, rocznik 2024/2025.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 12,0 s): W semestrze 5 na kierunku Informatyka, studia pierwszego stopnia, stacjonarne, specjalność Inżynieria systemów informatycznych, masz następujące zajęcia: 1. Integrowanie aplikacji .NET z systemami baz danych (wykład 25h, projekt/seminarium 15h, 3 ECTS, egzamin), 2. Interakcja człowiek-komputer (wykład 25h, laboratorium 15h, 3 ECTS, zaliczenie), 3. Język obcy (ćwiczenia 30h, 2 ECTS, zaliczenie), 4. Moduł 1 wybierany (A) (wykład 25h, laboratorium 15h, 3 ECTS, zaliczenie), 5. Praktyka (0h, 5 ECTS, zaliczenie), 6. Programowanie aplikacji webowych (wykład 25h, laboratorium 15h, 3 ECTS, egzamin), 7. Programowanie niskopoziomowe (wykład 25h, laboratorium 15h, 2 ECTS, zaliczenie), 8. Przedmiot humanistyczny (wykład 30h, 2 ECTS, zaliczenie), 9. Sieci komputerowe II (wykład 25h, laboratorium 15h, 3 ECTS, zaliczenie), 10. Systemy operacyjne LINUX/UNIX (wykład 25h, laboratorium 15h, 2 ECTS, zaliczen…
   - Karty: Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5
2. **Osoba pytająca:** ja jestem na 4 semestrze
   - Pytanie rozumiane jako: „Jakie mam zajęcia na 4. semestrze?”
   - **Asystent** (odpowiedz, 11,1 s): Na 4. semestrze studiów na kierunku Informatyka, studia pierwszego stopnia, stacjonarne, Wydział Elektrotechniki i Informatyki, cykl kształcenia 2024/2025, masz następujące zajęcia obowiązkowe: 'Bazy danych' (60 godz., 5 ECTS, egzamin), 'Ideas and computer engineering' (30 godz., 2 ECTS, zaliczenie), 'Inżynieria oprogramowania' (60 godz., 5 ECTS, zaliczenie), 'Język obcy' (30 godz., 2 ECTS, zaliczenie), 'Podstawy telekomunikacji' (45 godz., 2 ECTS, zaliczenie), 'Przedmiot nauki społeczne' (30 godz., 2 ECTS, zaliczenie), 'Sieci komputerowe I' (50 godz., 5 ECTS, egzamin), 'Sztuczna inteligencja' (60 godz., 5 ECTS, egzamin), 'Zaawansowane programowanie w języku C++' (40 godz., 2 ECTS, zaliczenie). Łącznie 405 godzin i 30 ECTS.
   - Karty: Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 4
3. **Osoba pytająca:** a z czego mam egzamin?
   - Pytanie rozumiane jako: „Jakie mam zajęcia na 4. semestrze — z których przedmiotów jest egzamin?”
   - **Asystent** (odpowiedz, 6,8 s): Na 4. semestrze studiów na kierunku Informatyka, studia pierwszego stopnia, stacjonarne, Wydział Elektrotechniki i Informatyki, cykl kształcenia 2024/2025, egzaminy są przewidziane z następujących przedmiotów: 'Bazy danych', 'Sieci komputerowe I' oraz 'Sztuczna inteligencja'. Pozostałe przedmioty kończą się zaliczeniem. Szczegółowe informacje o formie zaliczenia i egzaminu są dostępne w kartach zajęć. Pełna lista przedmiotów obowiązkowych semestru 4 (9 przedmiotów) jest w tabeli „Program studiów” poniżej.
   - Karty: Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 4
4. **Osoba pytająca:** a kto prowadzi ten trzeci przedmiot?
   - Pytanie rozumiane jako: „Kto prowadzi przedmiot „Sztuczna inteligencja”?”
   - **Asystent** (odpowiedz, 4,7 s): Przedmiot 'Sztuczna inteligencja' na kierunku Informatyka, studia pierwszego stopnia, stacjonarne, cykl kształcenia 2024/2025, prowadzą w semestrze 4: dr hab. inż. prof. PRz Roman Zajdel oraz dr inż. Dawid Kalandyk. Koordynatorem przedmiotu jest prof. dr hab. inż. Jacek Kluska.
   - Karty: Karta przedmiotu: Sztuczna inteligencja (Informatyka)
5. **Osoba pytająca:** ile zapłacę jak go nie zdam i będę powtarzał?
   - Pytanie rozumiane jako: „Ile zapłacę za powtarzanie przedmiotu „Sztuczna inteligencja”?”
   - **Asystent** (odpowiedz, 8,2 s): Opłata za powtarzanie przedmiotu 'Sztuczna inteligencja' wynosi 1380 zł. Kwota ta została obliczona jako iloczyn liczby godzin powtarzanych zajęć (60 godzin) i stawki godzinowej ustalonej dla Wydziału Elektrotechniki i Informatyki (23 zł za godzinę) [5].
   - Karty: Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2024/2025; Wyliczenie opłaty

### R4-03 ✓ — Logistyka: semestr 5 → korekta 4 → egzaminy → trzeci przedmiot → opłata

Profil USOS: Logistyka, I st., WZ, rocznik 2024/2025.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 8,5 s): W semestrze 5 na kierunku Logistyka, studia pierwszego stopnia, stacjonarne, Wydział Zarządzania, masz następujące zajęcia: 'Język obcy' (30 godz., 2 ECTS, zaliczenie), 'Opakowalnictwo' (45 godz., 3 ECTS, egzamin), 'Optymalizacja procesów logistycznych' (30 godz., 3 ECTS, zaliczenie), 'Planowanie i sterowanie w przedsiębiorstwie' (30 godz., 4 ECTS, egzamin), 'Praktyka zawodowa' (0 godz., 4 ECTS, zaliczenie), 'Prawo handlowe i celne' (60 godz., 5 ECTS, zaliczenie), 'Projektowanie procesów II' (45 godz., 3 ECTS, egzamin), 'Proseminarium' (15 godz., 1 ECTS, zaliczenie), 'Przechowalnictwo' (30 godz., 2 ECTS, zaliczenie), 'Systemy transportu wewnętrznego' (45 godz., 3 ECTS, zaliczenie). Łącznie 330 godzin i 30 ECTS.
   - Karty: Program studiów: Logistyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5
2. **Osoba pytająca:** ja jestem na 4 semestrze
   - Pytanie rozumiane jako: „Jakie mam zajęcia na 4. semestrze?”
   - **Asystent** (odpowiedz, 11,3 s): Na 4. semestrze studiów na kierunku Logistyka, studia pierwszego stopnia, stacjonarne, Wydział Zarządzania, cykl kształcenia 2024/2025, masz następujące zajęcia obowiązkowe: 'Ekonomika transportu' (wykład i ćwiczenia, 60 godz., 4 ECTS, egzamin), 'Fizyka' (wykład, ćwiczenia i laboratorium, 45 godz., 4 ECTS, egzamin), 'Gospodarka paliwowo-energetyczna' (wykład i projekt/seminarium, 30 godz., 2 ECTS, zaliczenie), 'Język obcy' (ćwiczenia, 30 godz., 2 ECTS, zaliczenie), 'Logistyczna obsługa klienta' (wykład, ćwiczenia i laboratorium, 60 godz., 4 ECTS, zaliczenie), 'Podstawy gospodarki magazynowej' (wykład i laboratorium, 30 godz., 2 ECTS, zaliczenie), 'Podstawy zarządzania zapasami' (wykład i laboratorium, 30 godz., 2 ECTS, zaliczenie), 'Prognozowanie i symulacje' (wykład i laboratorium, 60 godz., 5 ECTS, egzamin), 'Projektowanie procesów I' (wykład i laboratorium, 45 godz., 3 ECTS, zaliczeni…
   - Karty: Program studiów: Logistyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 4
3. **Osoba pytająca:** a z czego mam egzamin?
   - Pytanie rozumiane jako: „Jakie mam zajęcia na 4. semestrze — z których przedmiotów jest egzamin?”
   - **Asystent** (odpowiedz, 5,0 s): Na 4. semestrze studiów na kierunku Logistyka, studia pierwszego stopnia, stacjonarne, Wydział Zarządzania, cykl kształcenia 2024/2025, egzaminy są przewidziane z następujących przedmiotów: 'Ekonomika transportu' oraz 'Prognozowanie i symulacje'. Pozostałe przedmioty kończą się zaliczeniem. Szczegółowe informacje o formie zaliczenia i egzaminu są dostępne w kartach zajęć. Pełna lista przedmiotów obowiązkowych semestru 4 (10 przedmiotów) jest w tabeli „Program studiów” poniżej.
   - Karty: Program studiów: Logistyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 4
4. **Osoba pytająca:** a kto prowadzi ten trzeci przedmiot?
   - Pytanie rozumiane jako: „Kto prowadzi przedmiot 'Gospodarka paliwowo-energetyczna' na 4. semestrze studiów na kierunku Logistyka, studia pierwszego stopnia, stacjonarne, Wydział Zarządzania, cykl kształcenia 2024/2025?”
   - **Asystent** (odpowiedz, 11,1 s): Informacja o osobie prowadzącej przedmiot 'Gospodarka paliwowo-energetyczna' na 4. semestrze studiów na kierunku Logistyka, studia pierwszego stopnia, stacjonarne, Wydział Zarządzania, cykl kształcenia 2024/2025 nie wynika z podanych przepisów. Dane te można znaleźć w karcie przedmiotu w KRK, gdzie wskazano, że koordynatorem przedmiotu jest dr Zdzisław Jedynak z Zakładu Inżynierii Systemów Technicznych.
   - Karty: Karta przedmiotu: Gospodarka paliwowo-energetyczna (Logistyka)
5. **Osoba pytająca:** ile zapłacę jak go nie zdam i będę powtarzał?
   - Pytanie rozumiane jako: „Ile zapłacę za powtarzanie przedmiotu 'Gospodarka paliwowo-energetyczna' na 4. semestrze studiów na kierunku Logistyka, studia pierwszego stopnia, stacjonarne, Wydział Zarządzania, cykl kształcenia 2024/2025, jeśli go nie zdam?”
   - **Asystent** (odpowiedz, 20,8 s): Opłata za powtarzanie przedmiotu 'Gospodarka paliwowo-energetyczna' na 4. semestrze studiów na kierunku Logistyka, studia pierwszego stopnia, stacjonarne, Wydział Zarządzania, cykl kształcenia 2024/2025, wynosi 480 zł. Opłata jest obliczana jako iloczyn liczby godzin powtarzanych zajęć (30 godzin) i stawki godzinowej ustalonej dla Wydziału Zarządzania (16 zł za godzinę).
   - Etapy: analiza 6,6 s, wyszukiwanie 0,8 s, weryfikacja 0,1 s, odpowiedz 13,3 s
   - Karty: Program studiów: Logistyka, pierwszego stopnia, stacjonarne, 2024/2025; Wyliczenie opłaty

### R4-04 ✓ — Budownictwo: semestr 5 → korekta 4 → egzaminy → trzeci przedmiot → opłata

Profil USOS: Budownictwo, I st., WBIŚiA, rocznik 2024/2025.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 8,4 s): W semestrze 5 studiów na kierunku Budownictwo, studia pierwszego stopnia, stacjonarne, masz następujące zajęcia obowiązkowe: 'Instalacje budowlane' (60 godz., 4 ECTS), 'Język obcy' (30 godz., 2 ECTS), 'Konstrukcje betonowe' (60 godz., 5 ECTS), 'Konstrukcje metalowe' (90 godz., 6 ECTS), 'Metody obliczeniowe' (60 godz., 4 ECTS), 'Moduł wybieralny-4' (45 godz., 3 ECTS), 'Technologia robót budowlanych' (75 godz., 5 ECTS). Możesz również wybrać jeden z przedmiotów do wyboru: 'Budownictwo drogowe' (45 godz., 3 ECTS) lub 'Budownictwo mostowe' (45 godz., 3 ECTS). Łącznie w semestrze jest 420 godzin zajęć i 29 punktów ECTS.
   - Karty: Program studiów: Budownictwo, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5
2. **Osoba pytająca:** ja jestem na 4 semestrze
   - Pytanie rozumiane jako: „Jakie mam zajęcia na 4. semestrze?”
   - **Asystent** (odpowiedz, 6,4 s): Na 4. semestrze studiów na kierunku Budownictwo, studia pierwszego stopnia, stacjonarne, masz następujące zajęcia obowiązkowe: 'Budownictwo ogólne' (4 ECTS, egzamin), 'Hydraulika i hydrologia' (2 ECTS, zaliczenie), 'Język obcy' (2 ECTS, zaliczenie), 'Konstrukcje betonowe' (6 ECTS, zaliczenie), 'Mechanika budowli' (11 ECTS, egzamin), 'Mechanika gruntów i fundamentowanie' (5 ECTS, egzamin), 'Ćwiczenia terenowe z geotechniki' (1 ECTS, zaliczenie). Łącznie 31 ECTS i 405 godzin zajęć.
   - Karty: Program studiów: Budownictwo, pierwszego stopnia, stacjonarne, 2024/2025, semestr 4
3. **Osoba pytająca:** a z czego mam egzamin?
   - Pytanie rozumiane jako: „Jakie mam zajęcia na 4. semestrze — z których przedmiotów jest egzamin?”
   - **Asystent** (odpowiedz, 3,7 s): Na 4. semestrze studiów na kierunku Budownictwo, studia pierwszego stopnia, stacjonarne, przedmioty kończące się egzaminem to: 'Budownictwo ogólne' oraz 'Mechanika budowli' i 'Mechanika gruntów i fundamentowanie'. Pozostałe przedmioty kończą się zaliczeniem bez egzaminu. Pełna lista przedmiotów obowiązkowych semestru 4 (7 przedmiotów) jest w tabeli „Program studiów” poniżej.
   - Karty: Program studiów: Budownictwo, pierwszego stopnia, stacjonarne, 2024/2025, semestr 4
4. **Osoba pytająca:** a kto prowadzi ten trzeci przedmiot?
   - Pytanie rozumiane jako: „Kto prowadzi przedmiot „Mechanika gruntów i fundamentowanie”?”
   - **Asystent** (odpowiedz, 5,5 s): Przedmiot 'Mechanika gruntów i fundamentowanie' na kierunku Budownictwo, studia pierwszego stopnia, stacjonarne, cykl kształcenia 2024/2025, jest prowadzony przez: w semestrze 3 przez mgr inż. Stanisława Siwca, a w semestrze 4 przez dr inż. Grzegorza Straża. Koordynatorem przedmiotu jest dr inż. Krzysztof Wilk.
   - Karty: Karta przedmiotu: Mechanika gruntów i fundamentowanie (Budownictwo)
5. **Osoba pytająca:** ile zapłacę jak go nie zdam i będę powtarzał?
   - Pytanie rozumiane jako: „Ile zapłacę za powtarzanie przedmiotu „Mechanika gruntów i fundamentowanie”?”
   - **Asystent** (odpowiedz, 22,0 s): Wyliczenie opłaty za powtarzanie: „Mechanika gruntów i fundamentowanie” (semestr 3): 45 godz. (wykład 15, laboratorium 30) × 21 zł = 945 zł; „Mechanika gruntów i fundamentowanie” (semestr 4): 60 godz. (wykład 30, projekt/seminarium 30) × 21 zł = 1260 zł. Opłatę ustala się jako liczbę godzin zajęć × stawkę godzinową z zał. 4 do zarządzenia o wysokości opłat (§ 16 zasad pobierania opłat); decyzję wydaje dziekan.
   - Etapy: analiza 2,7 s, wyszukiwanie 1,0 s, weryfikacja 0,1 s
   - Karty: Program studiów: Budownictwo, pierwszego stopnia, stacjonarne, 2024/2025; Wyliczenie opłaty

### R4-05 ✓ — Biotechnologia: semestr 5 → korekta 4 → egzaminy → trzeci przedmiot → opłata

Profil USOS: Biotechnologia, I st., WCh, rocznik 2024/2025.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 10,6 s): W semestrze 5 na kierunku Biotechnologia, studia pierwszego stopnia, stacjonarne, Wydział Chemiczny, masz następujące zajęcia: Analiza instrumentalna (wykład 30h, laboratorium 45h, 5 ECTS, zaliczenie), Biochemia i fizjologia roślin (wykład 15h, laboratorium 15h, 2 ECTS, zaliczenie), Biologia molekularna (wykład 30h, laboratorium 30h, 5 ECTS, egzamin), Chemia kosmetyków (wykład 15h, laboratorium 15h, 2 ECTS, zaliczenie), Inżynieria bioprocesowa (wykład 30h, ćwiczenia 15h, 3 ECTS, zaliczenie), Język obcy (ćwiczenia 30h, 2 ECTS, zaliczenie), Metody analizy w biochemii (wykład 15h, laboratorium 15h, 3 ECTS, egzamin), Modelowanie biomolekularne (wykład 15h, laboratorium 15h, projekt/seminarium 15h, 4 ECTS, zaliczenie), Techniki immunologiczne w biotechnologii (wykład 30h, laboratorium 30h, 4 ECTS, zaliczenie). Łącznie 405 godzin i 30 ECTS.
   - Karty: Program studiów: Biotechnologia, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5
2. **Osoba pytająca:** ja jestem na 4 semestrze
   - Pytanie rozumiane jako: „Jakie mam zajęcia na 4. semestrze?”
   - **Asystent** (odpowiedz, 8,0 s): Na 4. semestrze studiów na kierunku Biotechnologia, studia pierwszego stopnia, stacjonarne, Wydział Chemiczny, cykl kształcenia 2024/2025, masz następujące zajęcia obowiązkowe: Biochemia (60 godz., 5 ECTS, egzamin), Chemia fizyczna (75 godz., 6 ECTS, egzamin), Chemia organiczna (75 godz., 6 ECTS, egzamin), Enzymologia (45 godz., 2 ECTS, zaliczenie), Informacja naukowo-techniczna (2 godz., 0 ECTS, zaliczenie), Język obcy (30 godz., 2 ECTS, zaliczenie), Mikrobiologia przemysłowa (60 godz., 5 ECTS, egzamin), Technologia biomateriałów (60 godz., 4 ECTS, zaliczenie). Łącznie 407 godzin i 30 ECTS. Dane te wynikają bezpośrednio z programu studiów dla Twojego kierunku i semestru.
   - Karty: Program studiów: Biotechnologia, pierwszego stopnia, stacjonarne, 2024/2025, semestr 4
3. **Osoba pytająca:** a z czego mam egzamin?
   - Pytanie rozumiane jako: „Jakie mam zajęcia na 4. semestrze — z których przedmiotów jest egzamin?”
   - **Asystent** (odpowiedz, 4,8 s): Na 4. semestrze studiów na kierunku Biotechnologia (profil ogólnoakademicki, studia pierwszego stopnia, stacjonarne) masz następujące przedmioty kończące się egzaminem: Biochemia, Chemia fizyczna, Chemia organiczna oraz Mikrobiologia przemysłowa. Egzaminy te są obowiązkowe i stanowią część programu studiów dla tego semestru. Szczegółowe informacje o formie i terminach egzaminów znajdziesz w kartach zajęć na USOS. Pełna lista przedmiotów obowiązkowych semestru 4 (8 przedmiotów) jest w tabeli „Program studiów” poniżej.
   - Karty: Program studiów: Biotechnologia, pierwszego stopnia, stacjonarne, 2024/2025, semestr 4
4. **Osoba pytająca:** a kto prowadzi ten trzeci przedmiot?
   - Pytanie rozumiane jako: „Kto prowadzi przedmiot „Chemia organiczna”?”
   - **Asystent** (odpowiedz, 6,7 s): Przedmiot 'Chemia organiczna' na kierunku Biotechnologia, studia pierwszego stopnia, stacjonarne, cykl kształcenia 2024/2025, prowadzi dr inż. Magdalena Zaręba. Zajęcia odbywają się w semestrze 3 i 4, a koordynatorami przedmiotu są prof. dr hab. inż. Jacek Lubczak i prof. dr hab. inż. Iwona Zarzyka.
   - Karty: Karta przedmiotu: Chemia organiczna (Biotechnologia)
5. **Osoba pytająca:** ile zapłacę jak go nie zdam i będę powtarzał?
   - Pytanie rozumiane jako: „Ile zapłacę za powtarzanie przedmiotu „Chemia organiczna”?”
   - **Asystent** (odpowiedz, 22,0 s): Wyliczenie opłaty za powtarzanie: „Chemia organiczna” (semestr 3): 45 godz. (wykład 30, ćwiczenia 15) × 23 zł = 1035 zł; „Chemia organiczna” (semestr 4): 75 godz. (wykład 30, ćwiczenia 15, laboratorium 30) × 23 zł = 1725 zł. Opłatę ustala się jako liczbę godzin zajęć × stawkę godzinową z zał. 4 do zarządzenia o wysokości opłat (§ 16 zasad pobierania opłat); decyzję wydaje dziekan.
   - Etapy: analiza 2,1 s, wyszukiwanie 1,0 s, weryfikacja 0,1 s
   - Karty: Program studiów: Biotechnologia, pierwszego stopnia, stacjonarne, 2024/2025; Wyliczenie opłaty

### R4-06 ✓ — Matematyka: semestr 5 → korekta 4 → egzaminy → trzeci przedmiot → opłata

Profil USOS: Matematyka, I st., WMiFS, rocznik 2024/2025.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 8,5 s): W semestrze 5 na kierunku Matematyka, studia pierwszego stopnia, stacjonarne, masz następujące zajęcia: Fizyka (30 godz., 2 ECTS, zaliczenie), Język angielski (30 godz., 3 ECTS, egzamin), Metody numeryczne (30 godz., 2 ECTS, zaliczenie), Podstawy rachunkowości (60 godz., 4 ECTS, zaliczenie), Praktyka (0 godz., 4 ECTS, zaliczenie), Seminarium dyplomowe (30 godz., 2 ECTS, zaliczenie), Statystyka (60 godz., 4 ECTS, zaliczenie), Wykład monograficzny III (45 godz., 4 ECTS, egzamin), Zajęcia wybieralne 5.1 (60 godz., 5 ECTS, zaliczenie). Możesz wybrać jeden z wariantów zajęć wybieralnych: Badania operacyjne lub Teoria optymalizacji. Łącznie w semestrze jest 345 godzin i 30 ECTS.
   - Karty: Program studiów: Matematyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5
2. **Osoba pytająca:** ja jestem na 4 semestrze
   - Pytanie rozumiane jako: „Jakie mam zajęcia na 4. semestrze?”
   - **Asystent** (odpowiedz, 11,1 s): Na 4. semestrze studiów na kierunku Matematyka, studia pierwszego stopnia, stacjonarne, masz następujące zajęcia obowiązkowe: 'Analiza matematyczna IV' (wykład i ćwiczenia, 4 ECTS), 'Ekonomia matematyczna' (wykład i ćwiczenia, 3 ECTS), 'Humanistyczne zajęcia wybieralne 4.1' (ćwiczenia, 2 ECTS, do wyboru między 'Kreowanie wizerunku personalnego' a 'Wizerunek własny w relacjach społecznych'), 'Język angielski' (laboratorium, 2 ECTS), 'Rachunek prawdopodobieństwa' (wykład i ćwiczenia, 5 ECTS), 'Równania różniczkowe' (wykład i ćwiczenia, 5 ECTS), 'Wstęp do teorii funkcji zespolonych' (wykład i ćwiczenia, 5 ECTS), 'Wychowanie fizyczne' (ćwiczenia, 0 ECTS), 'Wykład monograficzny II' (wykład i laboratorium, 4 ECTS). Łącznie 30 ECTS i 420 godzin zajęć. Zajęcia do wyboru w miejsce 'Humanistycznych zajęć wybieralnych 4.1' to: 'Kreowanie wizerunku personalnego' lub 'Wizerunek własny w relacjach spo…
   - Karty: Program studiów: Matematyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 4
3. **Osoba pytająca:** a z czego mam egzamin?
   - Pytanie rozumiane jako: „Jakie mam zajęcia na 4. semestrze — z których przedmiotów jest egzamin?”
   - **Asystent** (odpowiedz, 5,5 s): Na 4. semestrze studiów na kierunku Matematyka (studia pierwszego stopnia, stacjonarne) egzaminy są przewidziane z następujących przedmiotów: 'Ekonomia matematyczna', 'Rachunek prawdopodobieństwa', 'Równania różniczkowe' oraz 'Wstęp do teorii funkcji zespolonych'. Pozostałe przedmioty kończą się zaliczeniem bez egzaminu. Szczegółowe informacje o formie zaliczenia i egzaminów znajdują się w kartach zajęć dostępnych w systemie USOS. Pełna lista przedmiotów obowiązkowych semestru 4 (9 przedmiotów) jest w tabeli „Program studiów” poniżej.
   - Karty: Program studiów: Matematyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 4
4. **Osoba pytająca:** a kto prowadzi ten trzeci przedmiot?
   - Pytanie rozumiane jako: „Kto prowadzi przedmiot „Równania różniczkowe”?”
   - **Asystent** (odpowiedz, 4,6 s): Przedmiot 'Równania różniczkowe' na kierunku Matematyka, studia pierwszego stopnia, stacjonarne, cykl kształcenia 2024/2025, jest prowadzony przez dr Pawła Bednarza w semestrze 4. Koordynatorem przedmiotu jest dr Urszula Bednarz.
   - Karty: Karta przedmiotu: Równania różniczkowe (Matematyka)
5. **Osoba pytająca:** ile zapłacę jak go nie zdam i będę powtarzał?
   - Pytanie rozumiane jako: „Ile zapłacę za powtarzanie przedmiotu „Równania różniczkowe”?”
   - **Asystent** (odpowiedz, 9,5 s): Opłata za powtarzanie przedmiotu 'Równania różniczkowe' wynosi 1380 zł. Kwota ta została obliczona jako iloczyn liczby godzin powtarzanych zajęć (60 godzin) i stawki godzinowej ustalonej dla Wydziału Matematyki i Fizyki Stosowanej (23 zł za godzinę) [5].
   - Karty: Program studiów: Matematyka, pierwszego stopnia, stacjonarne, 2024/2025; Wyliczenie opłaty

### R4-07 ✓ — Lotnictwo i kosmonautyka: semestr 7 → korekta 6 → egzaminy → trzeci przedmiot → opłata

Profil USOS: Lotnictwo i kosmonautyka, I st., WBMiL, rocznik 2023/2024.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 11,8 s): W semestrze 7 na kierunku Lotnictwo i kosmonautyka, studia pierwszego stopnia, stacjonarne, specjalność Pilotaż, masz następujące zajęcia: 1. Eksploatacja statków latających (wykład 15h, laboratorium 15h, 2 ECTS, zaliczenie), 2. Konstrukcja i osiągi samolotu 3 (wykład 30h, laboratorium 15h, 3 ECTS, zaliczenie), 3. Meteorologia 3 (ćwiczenia 15h, 1 ECTS, zaliczenie), 4. Nawigacja 3 (wykład 30h, ćwiczenia 30h, 4 ECTS, egzamin), 5. Planowanie lotu (wykład 15h, ćwiczenia 45h, 4 ECTS, zaliczenie), 6. Pokładowe systemy sterowania (wykład 30h, laboratorium 15h, 4 ECTS, egzamin), 7. Prawo lotnicze i przepisy 3 (wykład 30h, 2 ECTS, zaliczenie), 8. Przygotowanie do lotów 4 (ćwiczenia 15h, 1 ECTS, zaliczenie), 9. Silniki lotnicze (wykład 30h, 3 ECTS, zaliczenie), 10. Trening kondycyjny 3 (ćwiczenia 30h, 0 ECTS, zaliczenie), 11. Wytrzymałość konstrukcji lotniczych (C) (wykład 30h, laboratorium 15h, 4…
   - Karty: Program studiów: Lotnictwo i kosmonautyka, pierwszego stopnia, stacjonarne, 2023/2024, semestr 7
2. **Osoba pytająca:** ja jestem na 6 semestrze
   - Pytanie rozumiane jako: „Jakie mam zajęcia na 6. semestrze?”
   - **Asystent** (odpowiedz, 13,6 s): Na 6. semestrze studiów na kierunku Lotnictwo i kosmonautyka, studia pierwszego stopnia, stacjonarne, profil ogólnoakademicki, cykl kształcenia 2023/2024, masz następujące zajęcia obowiązkowe: 1. Fizjologia i psychologia lotnicza (30 godz., 3 ECTS, zaliczenie), 2. Język obcy (30 godz., 3 ECTS, egzamin), 3. Konstrukcja i osiągi samolotu 2 (45 godz., 4 ECTS, egzamin), 4. Prawo lotnicze i przepisy 2 (30 godz., 3 ECTS, zaliczenie), 5. Procedury operacyjne (30 godz., 3 ECTS, zaliczenie), 6. Przygotowanie do lotów 3 (15 godz., 1 ECTS, zaliczenie), 7. Technologia lotnicza (C) (45 godz., 3 ECTS, zaliczenie), 8. Trening kondycyjny 2 (30 godz., 0 ECTS, zaliczenie), 9. Wyposażenie pokładowe (45 godz., 4 ECTS, egzamin), 10. Wyposażenie radiowe (45 godz., 4 ECTS, egzamin), 11. Łączność lotnicza 2 (30 godz., 2 ECTS, zaliczenie). Łącznie 375 godzin i 30 ECTS. Szczegóły mogą być dostępne w planie studió…
   - Karty: Program studiów: Lotnictwo i kosmonautyka, pierwszego stopnia, stacjonarne, 2023/2024, semestr 6
3. **Osoba pytająca:** a z czego mam egzamin?
   - Pytanie rozumiane jako: „Jakie mam zajęcia na 6. semestrze — z których przedmiotów jest egzamin?”
   - **Asystent** (odpowiedz, 8,0 s): Na 6. semestrze studiów na kierunku Lotnictwo i kosmonautyka (profil Pilotaż) egzaminy są przewidziane z następujących przedmiotów: 'Język obcy', 'Konstrukcja i osiągi samolotu 2', 'Wyposażenie pokładowe' oraz 'Wyposażenie radiowe'. Pozostałe przedmioty kończą się zaliczeniem bez egzaminu. Egzaminy odbywają się w sesji egzaminacyjnej, a student ma prawo do dwóch terminów egzaminu z każdego przedmiotu kończącego się egzaminem, w tym jednego w sesji zasadniczej i jednego w sesji poprawkowej.
   - Karty: Program studiów: Lotnictwo i kosmonautyka, pierwszego stopnia, stacjonarne, 2023/2024, semestr 6
4. **Osoba pytająca:** a kto prowadzi ten trzeci przedmiot?
   - Pytanie rozumiane jako: „Kto prowadzi przedmiot „Wyposażenie pokładowe”?”
   - **Asystent** (odpowiedz, 10,1 s): Przedmiot 'Wyposażenie pokładowe' na kierunku Lotnictwo i kosmonautyka, studia pierwszego stopnia, stacjonarne, cykl kształcenia 2023/2024, prowadzi mgr inż. Łukasz Wałek w semestrze 6. Koordynatorem przedmiotu jest dr hab. inż. prof. PRz Grzegorz Kopecki.
   - Karty: Karta przedmiotu: Wyposażenie pokładowe (Lotnictwo i kosmonautyka)
5. **Osoba pytająca:** ile zapłacę jak go nie zdam i będę powtarzał?
   - Pytanie rozumiane jako: „Ile zapłacę za powtarzanie przedmiotu „Wyposażenie pokładowe”?”
   - **Asystent** (odpowiedz, 9,0 s): Opłata za powtarzanie przedmiotu 'Wyposażenie pokładowe' wynosi 900 zł. Kwota ta wynika z mnożenia liczby godzin zajęć (45 godzin) przez stawkę godzinową 20 zł, ustaloną dla Wydziału Budowy Maszyn i Lotnictwa w cyklu kształcenia 2023/2024 [5]. Dotyczy to zarówno semestru 4, jak i 6, w których przedmiot jest realizowany.
   - Karty: Program studiów: Lotnictwo i kosmonautyka, pierwszego stopnia, stacjonarne, 2023/2024; Wyliczenie opłaty

### R4-08 ✓ — Zarządzanie i inżynieria produkcji: semestr 3 → korekta 2 → egzaminy → trzeci przedmiot → opłata

Profil USOS: Zarządzanie i inżynieria produkcji, I st., WMT, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 10,9 s): W semestrze 3 na kierunku Zarządzanie i inżynieria produkcji, studia pierwszego stopnia, stacjonarne, masz następujące zajęcia: 1) Informatyka przemysłowa (wykład 30 godz., laboratorium 30 godz., 6 ECTS, egzamin), 2) Język obcy (ćwiczenia 30 godz., 2 ECTS, zaliczenie), 3) Kontrola i badania nieniszczące (wykład 15 godz., laboratorium 15 godz., 2 ECTS, zaliczenie), 4) Podstawy metrologii (wykład 15 godz., laboratorium 30 godz., 4 ECTS, zaliczenie), 5) Rachunek kosztów dla inżynierów (wykład 15 godz., projekt/seminarium 15 godz., 3 ECTS, zaliczenie), 6) Technologie obróbki skrawaniem (wykład 15 godz., laboratorium 15 godz., 2 ECTS, zaliczenie), 7) Technologie spajania (wykład 15 godz., laboratorium 15 godz., 2 ECTS, zaliczenie), 8) Teoretyczne podstawy projektowania inżynierskiego (wykład 30 godz., ćwiczenia 15 godz., projekt/seminarium 15 godz., 5 ECTS, zaliczenie), 9) Zarządzanie produkc…
   - Karty: Program studiów: Zarządzanie i inżynieria produkcji, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3
2. **Osoba pytająca:** ja jestem na 2 semestrze
   - Pytanie rozumiane jako: „Jakie mam zajęcia na 2. semestrze?”
   - **Asystent** (odpowiedz, 11,6 s): Na 2. semestrze studiów na kierunku Zarządzanie i inżynieria produkcji, studia pierwszego stopnia, stacjonarne, Wydział Mechaniczno-Technologiczny w Stalowej Woli, cykl kształcenia 2025/2026, masz następujące zajęcia obowiązkowe: Chemia procesów produkcyjnych (30 godz., 3 ECTS, egzamin), Fizyka metali (30 godz., 3 ECTS, zaliczenie), Język angielski - podstawy terminologii technicznej (30 godz., 2 ECTS, zaliczenie), Marketing (30 godz., 3 ECTS, zaliczenie), Matematyka stosowana (75 godz., 7 ECTS, egzamin), Technologie informatyczne (30 godz., 3 ECTS, zaliczenie), Technologie odlewnicze (30 godz., 2 ECTS, zaliczenie), Technologie przeróbki plastycznej (30 godz., 2 ECTS, zaliczenie), Technologie tworzyw sztucznych (30 godz., 2 ECTS, zaliczenie), Wprowadzenie do współczesnych materiałów (30 godz., 3 ECTS, egzamin), Wychowanie fizyczne (30 godz., 0 ECTS, zaliczenie). Łącznie 375 godzin i 30 E…
   - Karty: Program studiów: Zarządzanie i inżynieria produkcji, pierwszego stopnia, stacjonarne, 2025/2026, semestr 2
3. **Osoba pytająca:** a z czego mam egzamin?
   - Pytanie rozumiane jako: „Jakie mam zajęcia na 2. semestrze — z których przedmiotów jest egzamin?”
   - **Asystent** (odpowiedz, 6,3 s): Na 2. semestrze studiów na kierunku Zarządzanie i inżynieria produkcji, studia pierwszego stopnia, stacjonarne, Wydział Mechaniczno-Technologiczny w Stalowej Woli, cykl kształcenia 2025/2026, egzaminy są przewidziane z następujących przedmiotów: 'Chemia procesów produkcyjnych' oraz 'Wprowadzenie do współczesnych materiałów'. Pozostałe przedmioty kończą się zaliczeniem. Pełna lista przedmiotów obowiązkowych semestru 2 (11 przedmiotów) jest w tabeli „Program studiów” poniżej.
   - Karty: Program studiów: Zarządzanie i inżynieria produkcji, pierwszego stopnia, stacjonarne, 2025/2026, semestr 2
4. **Osoba pytająca:** a kto prowadzi ten trzeci przedmiot?
   - Pytanie rozumiane jako: „Kto prowadzi przedmiot 'Wprowadzenie do współczesnych materiałów' na 2. semestrze studiów na kierunku Zarządzanie i inżynieria produkcji, studia pierwszego stopnia, stacjonarne, Wydział Mechaniczno-Technologiczny w Stalowej Woli, cykl kształcenia 2025/2026?”
   - **Asystent** (odpowiedz, 12,6 s): Informacja o prowadzącym przedmiot 'Wprowadzenie do współczesnych materiałów' na 2. semestrze studiów na kierunku Zarządzanie i inżynieria produkcji, studia pierwszego stopnia, stacjonarne, Wydział Mechaniczno-Technologiczny w Stalowej Woli, cykl kształcenia 2025/2026, nie wynika z podanych przepisów. Dane te są dostępne w karcie przedmiotu w KRK, gdzie wskazano, że koordynatorem i prowadzącym jest dr inż. Wiesław Żelasko.
   - Karty: Karta przedmiotu: Wprowadzenie do współczesnych materiałów (Zarządzanie i inżynieria produkcji)
5. **Osoba pytająca:** ile zapłacę jak go nie zdam i będę powtarzał?
   - Pytanie rozumiane jako: „Ile zapłacę za powtarzanie przedmiotu 'Wprowadzenie do współczesnych materiałów' na 2. semestrze studiów na kierunku Zarządzanie i inżynieria produkcji, studia pierwszego stopnia, stacjonarne, Wydział Mechaniczno-Technologiczny w Stalowej Woli, cykl kształcenia 2025/2026, jeśli go nie zdam?”
   - **Asystent** (odpowiedz, 19,5 s): Opłata za powtarzanie przedmiotu 'Wprowadzenie do współczesnych materiałów' na 2. semestrze studiów na kierunku Zarządzanie i inżynieria produkcji, studia pierwszego stopnia, stacjonarne, Wydział Mechaniczno-Technologiczny w Stalowej Woli, cykl kształcenia 2025/2026, wynosi 690 zł [1]. Opłata jest obliczana jako iloczyn liczby godzin powtarzanych zajęć (30 godzin) i stawki godzinowej (23 zł). Dziekan może określić indywidualną opłatę, ale w tym przypadku wynosi ona 690 zł.
   - Etapy: analiza 7,6 s, wyszukiwanie 0,9 s, weryfikacja 0,1 s, odpowiedz 10,9 s
   - Karty: Program studiów: Zarządzanie i inżynieria produkcji, pierwszego stopnia, stacjonarne, 2025/2026; Wyliczenie opłaty

### R4-09 ✓ — Elektrotechnika: semestr 3 → korekta 2 → egzaminy → trzeci przedmiot → opłata

Profil USOS: Elektrotechnika, I st., WEiI, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 18,9 s): W semestrze 3 studiów na kierunku Elektrotechnika, studia pierwszego stopnia, stacjonarne, Wydział Elektrotechniki i Informatyki, masz następujące zajęcia: Automatyka i sterowanie (60 godz., 4 ECTS, zaliczenie), Elektronika (60 godz., 4 ECTS, zaliczenie), Inżynieria materiałowa w elektrotechnice (45 godz., 4 ECTS, egzamin), Język obcy (30 godz., 2 ECTS, zaliczenie), Metrologia elektryczna (45 godz., 4 ECTS, egzamin), Podstawy mechaniki i mechatroniki (35 godz., 3 ECTS, zaliczenie), Sygnały i układy (55 godz., 5 ECTS, egzamin), Teoria pola elektromagnetycznego (60 godz., 4 ECTS, zaliczenie). Łączna liczba punktów ECTS wynosi 33, co jest zgodne z wymogami § 29 ust. 4 Regulaminu studiów wyższych na Politechnice Rzeszowskiej [4].
   - Etapy: analiza 3,1 s, wyszukiwanie 2,0 s, weryfikacja 0,1 s, odpowiedz 13,6 s
   - Przyciski: „Bezpieczeństwo i niezawodność systemów elektrycznych”; „Odnawialne źródła energii i technika świetlna”; „Sterowanie napędami elektrycznymi”
   - Karty: Program studiów: Elektrotechnika, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3
2. **Osoba pytająca:** ja jestem na 2 semestrze
   - Pytanie rozumiane jako: „Jakie mam zajęcia na 2. semestrze?”
   - **Asystent** (odpowiedz, 8,8 s): Na 2. semestrze studiów na kierunku Elektrotechnika, studia pierwszego stopnia, stacjonarne, masz następujące zajęcia: 'Fizyczne podstawy techniki II', 'Matematyka II', 'Metody numeryczne', 'Ochrona własności intelektualnej', 'Podstawy metrologii', 'Podstawy techniki cyfrowej', 'Statystyka i rachunek prawdopodobieństwa', 'Teoria obwodów' oraz 'Wychowanie fizyczne'. Szczegółowe informacje o formie zajęć (wykład, ćwiczenia, laboratorium) i liczbie godzin znajdziesz w planie studiów.
   - Przyciski: „Bezpieczeństwo i niezawodność systemów elektrycznych”; „Odnawialne źródła energii i technika świetlna”; „Sterowanie napędami elektrycznymi”
   - Karty: Program studiów: Elektrotechnika, pierwszego stopnia, stacjonarne, 2025/2026, semestr 2
3. **Osoba pytająca:** a z czego mam egzamin?
   - Pytanie rozumiane jako: „Jakie mam zajęcia na 2. semestrze — z których przedmiotów jest egzamin?”
   - **Asystent** (odpowiedz, 6,2 s): Na 2. semestrze studiów na kierunku Elektrotechnika, studia pierwszego stopnia, stacjonarne, Wydział Elektrotechniki i Informatyki, cykl kształcenia 2025/2026, egzaminy są przewidziane z następujących przedmiotów: 'Fizyczne podstawy techniki II' oraz 'Teoria obwodów'. Pozostałe przedmioty kończą się zaliczeniem. Pełna lista przedmiotów obowiązkowych semestru 2 (9 przedmiotów) jest w tabeli „Program studiów” poniżej.
   - Przyciski: „Bezpieczeństwo i niezawodność systemów elektrycznych”; „Odnawialne źródła energii i technika świetlna”; „Sterowanie napędami elektrycznymi”
   - Karty: Program studiów: Elektrotechnika, pierwszego stopnia, stacjonarne, 2025/2026, semestr 2
4. **Osoba pytająca:** a kto prowadzi ten trzeci przedmiot?
   - Pytanie rozumiane jako: „Kto prowadzi przedmiot 'Metody numeryczne' na 2. semestrze studiów na kierunku Elektrotechnika, studia pierwszego stopnia, stacjonarne?”
   - **Asystent** (odpowiedz, 8,0 s): Przedmiot 'Metody numeryczne' na 2. semestrze studiów na kierunku Elektrotechnika, studia pierwszego stopnia, stacjonarne, prowadzi mgr inż. Anna Kocan-Krawczyk. Koordynatorem przedmiotu jest dr inż. Edyta Prędka-Masłyk. Zajęcia odbywają się w Katedrze Elektrotechniki i Podstaw Informatyki.
   - Karty: Karta przedmiotu: Metody numeryczne (Elektrotechnika)
5. **Osoba pytająca:** ile zapłacę jak go nie zdam i będę powtarzał?
   - Pytanie rozumiane jako: „Ile zapłacę za powtarzanie przedmiotu 'Metody numeryczne' na 2. semestrze studiów na kierunku Elektrotechnika, studia pierwszego stopnia, stacjonarne, jeśli go nie zdam?”
   - **Asystent** (odpowiedz, 21,0 s): Opłata za powtarzanie przedmiotu 'Metody numeryczne' na 2. semestrze studiów na kierunku Elektrotechnika, studia pierwszego stopnia, stacjonarne, wynosi 1035 zł. Opłata jest obliczana jako iloczyn liczby godzin powtarzanych zajęć (45 godzin) i stawki godzinowej ustalonej dla cyklu kształcenia i formy studiów (23 zł za godzinę) [20]. Wysokość indywidualnej opłaty określa dziekan, ale w tym przypadku wynika ona wprost z przepisów i danych programu studiów.
   - Etapy: analiza 5,7 s, wyszukiwanie 1,0 s, weryfikacja 0,1 s, odpowiedz 14,2 s
   - Karty: Program studiów: Elektrotechnika, pierwszego stopnia, stacjonarne, 2025/2026; Wyliczenie opłaty

### R4-10 ✓ — Zarządzanie: semestr 3 → korekta 2 → egzaminy → trzeci przedmiot → opłata

Profil USOS: Zarządzanie, I st., WZ, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 17,5 s): W semestrze 3 studiów na kierunku Zarządzanie, studia pierwszego stopnia, stacjonarne, Wydział Zarządzania, cykl kształcenia 2025/2026, masz następujące zajęcia: 'Autoprezentacja' (15 godz., 1 ECTS, zaliczenie), 'Badania marketingowe' (60 godz., 5 ECTS, egzamin), 'Informatyka w zarządzaniu' (30 godz., 2 ECTS, zaliczenie), 'Język obcy' (30 godz., 2 ECTS, zaliczenie), 'Podstawy funkcjonowania samorządu terytorialnego' (15 godz., 1 ECTS, zaliczenie), 'Rachunkowość finansowa' (60 godz., 6 ECTS, egzamin), 'Zachowania organizacyjne' (45 godz., 4 ECTS, zaliczenie), 'Zarządzanie jakością' (45 godz., 3 ECTS, zaliczenie), 'Zarządzanie projektami' (30 godz., 2 ECTS, zaliczenie), 'Zarządzanie zasobami ludzkimi' (45 godz., 4 ECTS, egzamin). Łączna liczba punktów ECTS wynosi 33, co jest zgodne z regulaminem studiów.
   - Etapy: analiza 0,8 s, wyszukiwanie 1,1 s, weryfikacja 0,1 s, odpowiedz 15,6 s
   - Przyciski: „E-commerce i handel międzynarodowy”; „Kierownik projektu”; „Nowoczesny marketing”; „Zarządzanie finansami”; „Zrównoważone zarządzanie organizacją”
   - Karty: Program studiów: Zarządzanie, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3
2. **Osoba pytająca:** ja jestem na 2 semestrze
   - Pytanie rozumiane jako: „Jakie mam zajęcia na 2. semestrze?”
   - **Asystent** (odpowiedz, 9,1 s): Na 2. semestrze studiów na kierunku Zarządzanie, studia pierwszego stopnia, stacjonarne, Wydział Zarządzania, cykl kształcenia 2025/2026, masz następujące zajęcia obowiązkowe: Finanse (45 godz., 4 ECTS, egzamin), Język obcy (30 godz., 2 ECTS, zaliczenie), Marketing (60 godz., 5 ECTS, egzamin), Nauka o organizacji (30 godz., 3 ECTS, zaliczenie), Podstawy prawa prywatnego (30 godz., 3 ECTS, egzamin), Polityki wspólnotowe (30 godz., 3 ECTS, zaliczenie), Socjologia (30 godz., 3 ECTS, zaliczenie), Statystyka opisowa (60 godz., 5 ECTS, egzamin), Technologie informacyjne (30 godz., 2 ECTS, zaliczenie), Wychowanie fizyczne II (30 godz., 0 ECTS, zaliczenie). Lista przedmiotów wynika bezpośrednio z programu studiów dla Twojego kierunku i semestru.
   - Przyciski: „E-commerce i handel międzynarodowy”; „Kierownik projektu”; „Nowoczesny marketing”; „Zarządzanie finansami”; „Zrównoważone zarządzanie organizacją”
   - Karty: Program studiów: Zarządzanie, pierwszego stopnia, stacjonarne, 2025/2026, semestr 2
3. **Osoba pytająca:** a z czego mam egzamin?
   - Pytanie rozumiane jako: „Jakie mam zajęcia na 2. semestrze — z których przedmiotów jest egzamin?”
   - **Asystent** (odpowiedz, 5,6 s): Na 2. semestrze studiów na kierunku Zarządzanie, studia pierwszego stopnia, stacjonarne, Wydział Zarządzania, cykl kształcenia 2025/2026, egzaminy są z następujących przedmiotów: Finanse, Marketing, Podstawy prawa prywatnego, Statystyka opisowa. Pozostałe przedmioty kończą się zaliczeniem. Pełna lista przedmiotów obowiązkowych semestru 2 (10 przedmiotów) jest w tabeli „Program studiów” poniżej.
   - Przyciski: „E-commerce i handel międzynarodowy”; „Kierownik projektu”; „Nowoczesny marketing”; „Zarządzanie finansami”; „Zrównoważone zarządzanie organizacją”
   - Karty: Program studiów: Zarządzanie, pierwszego stopnia, stacjonarne, 2025/2026, semestr 2
4. **Osoba pytająca:** a kto prowadzi ten trzeci przedmiot?
   - Pytanie rozumiane jako: „Kto prowadzi przedmiot „Podstawy prawa prywatnego”?”
   - **Asystent** (odpowiedz, 5,8 s): Przedmiot 'Podstawy prawa prywatnego' na kierunku Zarządzanie, studia pierwszego stopnia, stacjonarne, cykl kształcenia 2025/2026, jest prowadzony przez dr Małgorzatę Polinceusz, która jest koordynatorem tego przedmiotu. Zajęcia są realizowane przez Katedrę Prawa i Administracji.
   - Karty: Karta przedmiotu: Podstawy prawa prywatnego (Zarządzanie)
5. **Osoba pytająca:** ile zapłacę jak go nie zdam i będę powtarzał?
   - Pytanie rozumiane jako: „Ile zapłacę za powtarzanie przedmiotu „Podstawy prawa prywatnego”?”
   - **Asystent** (odpowiedz, 8,2 s): Opłata za powtarzanie przedmiotu 'Podstawy prawa prywatnego' wynosi 480 zł. Kwota ta została obliczona jako iloczyn liczby godzin powtarzanych zajęć (30 godzin) i stawki godzinowej dla Wydziału Zarządzania (16 zł za godzinę) [5].
   - Karty: Program studiów: Zarządzanie, pierwszego stopnia, stacjonarne, 2025/2026; Wyliczenie opłaty

### R5-01 ✓ — inna osoba / inny kierunek: Mechanika i budowa maszyn — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma w tym semestrze mój współlokator z mechaniki i budowy maszyn 2 semestr studia magisterskie?
   - **Asystent** (dopytanie, 2,5 s): Kierunek „Mechanika i budowa maszyn” jest prowadzony na dwóch wydziałach: WBMiL (Rzeszów) i WMT (Stalowa Wola), a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „WBMiL (Rzeszów), II stopień, stacjonarne”; „WBMiL (Rzeszów), II stopień, niestacjonarne”; „WMT (Stalowa Wola), II stopień, stacjonarne”; „WMT (Stalowa Wola), II stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: WBMiL (Rzeszów), II stopień, stacjonarne]
   - **Asystent** (odpowiedz, 10,1 s): Aby ustalić, jakie zajęcia ma Twój współlokator z mechaniki i budowy maszyn na 2 semestrze studiów magisterskich stacjonarnych, należy sprawdzić program studiów dla kierunku Mechanika i budowa maszyn, Wydział Budowy Maszyn i Lotnictwa, cykl kształcenia 2025/2026. W podanych danych wymieniono przedmioty wspólne dla wszystkich specjalności w semestrze 2: 'Dynamika maszyn', 'Język obcy 2', 'Przedmiot humanistyczny 2 - Etyka / Komunikacja społeczna'. Dodatkowo, przedmioty specjalnościowe zależą od wybranej specjalności, której nie znamy. Aby poznać dokładny plan zajęć współlokatora, należy sprawdzić jego specjalność w systemie uczelni.
   - Przyciski: „Badania i rozwój w gospodarce”; „Komputerowo wspomagane wytwarzanie”; „Napędy mechaniczne”; „Pojazdy samochodowe - Badania i eksploatacja pojazdów samochodowych”; „Pojazdy samochodowe - Zaawansowane napędy pojazdów samochodowych”; „Programowanie i automatyzacja obróbki - Systemy CAD/CAM w zastosowaniach”; „Programowanie i automatyzacja obróbki - Zaawansowane programowanie obrabiarek CNC”; „Programowanie i automatyzacja obróbki - Zaawansowane programowanie pomiarów współrzędnościowych”
   - Karty: Program studiów: Mechanika i budowa maszyn, drugiego stopnia, stacjonarne, 2025/2026, semestr 2
3. **Osoba pytająca:** a na 3 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 3. semestrze mój współlokator z mechaniki i budowy maszyn 2 semestr studia magisterskie (kierunek Mechanika i budowa maszyn, WBMiL, studia drugiego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 10,5 s): Na 3. semestrze studiów magisterskich na kierunku Mechanika i budowa maszyn (WBMiL, studia stacjonarne) Twój współlokator ma następujące zajęcia: 'Praca dyplomowa' (0 godzin, 20 ECTS, zaliczenie) oraz 'Wykład monograficzny' (15 godzin wykładu, 1 ECTS, zaliczenie). Dodatkowo, w zależności od wybranej specjalności, ma przedmioty specjalnościowe, takie jak np. 'Badania i pomiary przekładni', 'Napędy elektryczne', 'Przekładnie stożkowe i hipoidalne', 'Seminarium dyplomowe' (dla specjalności Napędy mechaniczne) lub inne wymienione w programie studiów. Program może się różnić w zależności od rocznika i wybranej specjalności.
   - Przyciski: „Badania i rozwój w gospodarce”; „Komputerowo wspomagane wytwarzanie”; „Napędy mechaniczne”; „Pojazdy samochodowe - Badania i eksploatacja pojazdów samochodowych”; „Pojazdy samochodowe - Zaawansowane napędy pojazdów samochodowych”; „Programowanie i automatyzacja obróbki - Systemy CAD/CAM w zastosowaniach”; „Programowanie i automatyzacja obróbki - Zaawansowane programowanie obrabiarek CNC”; „Programowanie i automatyzacja obróbki - Zaawansowane programowanie pomiarów współrzędnościowych”
   - Karty: Program studiów: Mechanika i budowa maszyn, drugiego stopnia, stacjonarne, 2025/2026, semestr 3

### R5-02 ✓ — inna osoba / inny kierunek: Mechanika i budowa maszyn — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** jakie zajęcia ma współlokator z mechaniki i budowy maszyn 2 semestr studia magisterskie
   - **Asystent** (dopytanie, 1,9 s): Kierunek „Mechanika i budowa maszyn” jest prowadzony na dwóch wydziałach: WBMiL (Rzeszów) i WMT (Stalowa Wola), a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „WBMiL (Rzeszów), II stopień, stacjonarne”; „WBMiL (Rzeszów), II stopień, niestacjonarne”; „WMT (Stalowa Wola), II stopień, stacjonarne”; „WMT (Stalowa Wola), II stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: WMT (Stalowa Wola), II stopień, stacjonarne]
   - **Asystent** (odpowiedz, 10,4 s): Współlokator z mechaniki i budowy maszyn na 2 semestrze studiów magisterskich (kierunek Mechanika i budowa maszyn, WMT, studia drugiego stopnia, stacjonarne) ma następujące zajęcia: 'Dynamika maszyn' (30 godz., 2 ECTS), 'Język angielski - terminologia techniczna' (45 godz., 3 ECTS), 'Praktyka przemysłowa' (120h, 4 ECTS, bez godzin zajęć), 'Przedmiot human. 2 - Prawne i etyczne aspekty robotyki' (15 godz., 2 ECTS). Dodatkowo, w zależności od wybranej specjalności, ma przedmioty specjalnościowe, np. dla specjalności 'Robotyzacja i organizacja procesów wytwarzania' są to m.in. 'Automatyzacja', 'Produkcja odchudzona', 'Robotyzacja procesów wytwarzania', a dla specjalności 'Informatyczne wspomaganie procesów wytwarzania' - 'Komputerowe wspomaganie projektowania', 'Systemy CAD/CAM/CAE w obróbce mechanicznej'. Program studiów może się różnić dla innych roczników.
   - Przyciski: „Informatyczne wspomaganie procesów wytwarzania”; „Robotyzacja i organizacja procesów wytwarzania”
   - Karty: Program studiów: Mechanika i budowa maszyn, drugiego stopnia, stacjonarne, 2025/2026, semestr 2
3. **Osoba pytająca:** a na 3 semestrze?
   - Pytanie rozumiane jako: „jakie zajęcia ma współlokator z mechaniki i budowy maszyn 3. semestrze studia magisterskie (kierunek Mechanika i budowa maszyn, WMT, studia drugiego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 11,5 s): Współlokator na 3. semestrze studiów magisterskich (kierunek Mechanika i budowa maszyn, WMT, studia drugiego stopnia, stacjonarne) ma następujące zajęcia: 'Praca dyplomowa' (15 ECTS, zaliczenie), 'Praktyka dyplomowa (240h)' (8 ECTS, zaliczenie), 'Recykling' (2 ECTS, zaliczenie, 30 godz. zajęć) oraz 'Seminarium dyplomowe' (1 ECTS, zaliczenie, 15 godz. zajęć). Dodatkowo, w zależności od wybranej specjalności, może mieć przedmioty specjalnościowe, takie jak 'Kontrola i metody badawcze' i 'Robotyzacja produkcji' (dla specjalności W - Informatyczne wspomaganie procesów wytwarzania) lub 'Sterowanie przepływem produkcji' i 'Współczesne metody badawcze' (dla specjalności R - Robotyzacja i organizacja procesów wytwarzania).
   - Przyciski: „Informatyczne wspomaganie procesów wytwarzania”; „Robotyzacja i organizacja procesów wytwarzania”
   - Karty: Program studiów: Mechanika i budowa maszyn, drugiego stopnia, stacjonarne, 2025/2026, semestr 3

### R5-03 ✓ — inna osoba / inny kierunek: Budownictwo — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** jakie zajęcia są na budownictwie na 2 semestrze?
   - **Asystent** (dopytanie, 2,1 s): Kierunek „Budownictwo” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „I stopień, niestacjonarne”; „II stopień, stacjonarne”; „II stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 9,4 s): Na drugim semestrze studiów pierwszego stopnia, stacjonarnych na kierunku Budownictwo (cykl kształcenia 2025/2026, Wydział Budownictwa, Inżynierii Środowiska i Architektury), obowiązują następujące zajęcia: Fizyka (3 ECTS, egzamin), Geodezja (6 ECTS, egzamin), Grafika inżynierska (4 ECTS, zaliczenie), Matematyka (6 ECTS, egzamin), Materiały budowlane (3 ECTS, zaliczenie), Mechanika teoretyczna (6 ECTS, egzamin), Technologie BIM (2 ECTS, zaliczenie) oraz Wychowanie fizyczne (0 ECTS, zaliczenie). Łącznie jest to 30 ECTS i 410 godzin zajęć.
   - Karty: Program studiów: Budownictwo, pierwszego stopnia, stacjonarne, 2025/2026, semestr 2
3. **Osoba pytająca:** a na 3 semestrze?
   - Pytanie rozumiane jako: „jakie zajęcia są na budownictwie na 3. semestrze (kierunek Budownictwo, studia pierwszego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 8,3 s): Na 3. semestrze studiów pierwszego stopnia, stacjonarnych na kierunku Budownictwo, obowiązują następujące zajęcia: Budownictwo ogólne (60 godz., 4 ECTS), Fizyka budowli (60 godz., 4 ECTS), Język obcy (30 godz., 2 ECTS), Mechanika gruntów i fundamentowanie (45 godz., 4 ECTS), Technologia betonu (60 godz., 5 ECTS), Wytrzymałość materiałów (135 godz., 11 ECTS). Łącznie 390 godzin i 30 ECTS. Praktyka zawodowa nie jest wliczana do zajęć dydaktycznych semestru.
   - Karty: Program studiów: Budownictwo, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3

### R5-04 ✓ — inna osoba / inny kierunek: Informatyka — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma w tym semestrze moja siostra na informatyce?
   - **Asystent** (dopytanie, 4,2 s): Kierunek „Informatyka” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „I stopień, niestacjonarne”; „II stopień, stacjonarne”; „II stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: II stopień, stacjonarne]
   - **Asystent** (dopytanie, 2,6 s): Na którym semestrze jest ta osoba? Kierunek „Informatyka” (II stopień, stacjonarne) ma 3 semestrów, a każdy ma inny plan zajęć.
   - Przyciski: „1. semestr”; „2. semestr”; „3. semestr”
3. **Osoba pytająca:** [przycisk: 1. semestr]
   - **Asystent** (odpowiedz, 15,6 s): Na pierwszym semestrze studiów drugiego stopnia na kierunku Informatyka (profil ogólnoakademicki, stacjonarne) Twoja siostra ma następujące zajęcia wspólne dla wszystkich specjalności: 'Język angielski w nauce i technice' (30 godz., 2 ECTS, zaliczenie). Dodatkowo, w zależności od wybranej specjalności, będzie miała przedmioty specjalnościowe. Dla specjalności 'Systemy i sieci komputerowe' są to: 'Administracja sieciowych systemów operacyjnych I', 'Inżynieria systemów złożonych', 'Modelowanie i analiza systemów informatycznych', 'Projektowanie i eksploatacja sieci komputerowych I', 'Systemy konwergentne', 'Technologie informatyczne dla przemysłu 4.0 (S)', 'Zastosowania informatyki I'. Dla specjalności 'Cyberbezpieczeństwo i technologie chmurowe': 'Audyt informatyczny', 'Bezpieczeństwo aplikacji webowych', 'Bezpieczeństwo sieci komputerowych I', 'Biometryczne metody zabezpieczeń', 'Kryptog…
   - Etapy: analiza 2,9 s, wyszukiwanie 0,9 s, weryfikacja 0,1 s, odpowiedz 11,6 s
   - Przyciski: „Cyberbezpieczeństwo i technologie chmurowe”; „Inżynieria inteligentnych systemów informatycznych”; „Systemy i sieci komputerowe”
   - Karty: Program studiów: Informatyka, drugiego stopnia, stacjonarne, 2025/2026, semestr 1
4. **Osoba pytająca:** a na 2 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 2. semestrze moja siostra na informatyce (kierunek Informatyka, studia drugiego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 11,0 s): Na 2. semestrze studiów drugiego stopnia na kierunku Informatyka (profil ogólnoakademicki, stacjonarne) Twoja siostra ma następujące zajęcia wspólne dla wszystkich specjalności: 'Historia idei i odkryć naukowych' (30 godz., 2 ECTS, zaliczenie), 'Seminarium dyplomowe' (15 godz., 1 ECTS, zaliczenie), 'Wybrane zagadnienia z informatyki w języku obcym' (30 godz., 3 ECTS, zaliczenie). Dodatkowo, w zależności od wybranej specjalności, ma przedmioty specjalnościowe, np. dla specjalności 'Systemy i sieci komputerowe' są to m.in. 'Administracja sieciowych systemów operacyjnych II', 'Bezpieczeństwo systemów teleinformatycznych', a dla 'Cyberbezpieczeństwo i technologie chmurowe' - 'Bezpieczeństwo hurtowni danych', 'Bezpieczeństwo rozwiązań chmurowych'. Aby poznać dokładny plan zajęć, należy sprawdzić wybraną specjalność w systemie uczelni.
   - Przyciski: „Cyberbezpieczeństwo i technologie chmurowe”; „Inżynieria inteligentnych systemów informatycznych”; „Systemy i sieci komputerowe”
   - Karty: Program studiów: Informatyka, drugiego stopnia, stacjonarne, 2025/2026, semestr 2

### R5-05 ✓ — inna osoba / inny kierunek: Zarządzanie i inżynieria produkcji — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 3 semestrze kolega z ZIP I stopnia?
   - **Asystent** (dopytanie, 2,2 s): Kierunek „Zarządzanie i inżynieria produkcji” jest prowadzony na dwóch wydziałach: WBMiL (Rzeszów) i WMT (Stalowa Wola), a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „WBMiL (Rzeszów), I stopień, stacjonarne”; „WBMiL (Rzeszów), I stopień, niestacjonarne”; „WMT (Stalowa Wola), I stopień, stacjonarne”; „WMT (Stalowa Wola), I stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: WMT (Stalowa Wola), I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 12,0 s): Na 3 semestrze studiów stacjonarnych pierwszego stopnia na kierunku Zarządzanie i inżynieria produkcji (WMT) kolega ma następujące zajęcia obowiązkowe: 'Informatyka przemysłowa' (6 ECTS, egzamin), 'Język obcy' (2 ECTS, zaliczenie), 'Kontrola i badania nieniszczące' (2 ECTS, zaliczenie), 'Podstawy metrologii' (4 ECTS, zaliczenie), 'Rachunek kosztów dla inżynierów' (3 ECTS, zaliczenie), 'Technologie obróbki skrawaniem' (2 ECTS, zaliczenie), 'Technologie spajania' (2 ECTS, zaliczenie), 'Teoretyczne podstawy projektowania inżynierskiego' (5 ECTS, zaliczenie), 'Zarządzanie produkcją i usługami' (4 ECTS, egzamin). Łącznie 30 ECTS i 360 godzin zajęć. Program może się różnić dla innych roczników.
   - Karty: Program studiów: Zarządzanie i inżynieria produkcji, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3
3. **Osoba pytająca:** a na 4 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 4. semestrze kolega z ZIP I stopnia (kierunek Zarządzanie i inżynieria produkcji, WMT, studia pierwszego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 11,1 s): Na 4. semestrze kierunku Zarządzanie i inżynieria produkcji (ZIP), studia pierwszego stopnia, stacjonarne, profil praktyczny, na Wydziale Mechaniczno-Technologicznym (WMT), w cyklu kształcenia 2025/2026, obowiązują następujące przedmioty: 1) Badania operacyjne (4 ECTS, egzamin), 2) Język obcy (3 ECTS, zaliczenie), 3) Podstawy konstrukcji maszyn (5 ECTS, zaliczenie), 4) Rachunek prawdopodobieństwa, statystyka i analiza danych (6 ECTS, egzamin), 5) Technologie automatyzacji i robotyzacji (6 ECTS, egzamin), 6) Technologie internetowe i bazy danych (3 ECTS, zaliczenie), 7) Termodynamika (3 ECTS, zaliczenie). Łącznie 30 ECTS i 360 godzin zajęć. Program może się różnić dla innych roczników.
   - Karty: Program studiów: Zarządzanie i inżynieria produkcji, pierwszego stopnia, stacjonarne, 2025/2026, semestr 4

### R5-06 ✓ — inna osoba / inny kierunek: Zarządzanie i inżynieria produkcji — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 3 semestrze kolega z ZIP I stopnia?
   - **Asystent** (dopytanie, 0,5 s): Kierunek „Zarządzanie i inżynieria produkcji” jest prowadzony na dwóch wydziałach: WBMiL (Rzeszów) i WMT (Stalowa Wola), a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „WBMiL (Rzeszów), I stopień, stacjonarne”; „WBMiL (Rzeszów), I stopień, niestacjonarne”; „WMT (Stalowa Wola), I stopień, stacjonarne”; „WMT (Stalowa Wola), I stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: WBMiL (Rzeszów), I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 10,2 s): Na 3 semestrze studiów stacjonarnych pierwszego stopnia na kierunku Zarządzanie i inżynieria produkcji (WBMiL) kolega ma następujące zajęcia: Grafika inżynierska (4 ECTS, zaliczenie), Informatyka (5 ECTS, egzamin), Język obcy (2 ECTS, zaliczenie), Materiałoznawstwo (5 ECTS, zaliczenie), Ochrona własności intelektualnej (1 ECTS, zaliczenie), Statystyka matematyczna i rachunek prawdopodobieństwa (3 ECTS, egzamin), Technologie plastycznego kształtowania materiałów metalicznych (3 ECTS, zaliczenie), Termodynamika (3 ECTS, zaliczenie), Wychowanie fizyczne 1 (0 ECTS, zaliczenie), Wytrzymałość materiałów (4 ECTS, egzamin). Program może się różnić dla innych roczników.
   - Przyciski: „Informatyka w zarządzaniu przedsiębiorstwem”; „Systemy zapewnienia jakości produkcji”; „Zarządzanie systemami produkcyjnymi”
   - Karty: Program studiów: Zarządzanie i inżynieria produkcji, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3
3. **Osoba pytająca:** a na 4 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 4. semestrze kolega z ZIP I stopnia (kierunek Zarządzanie i inżynieria produkcji, WBMiL, studia pierwszego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 18,6 s): Na 4. semestrze studiów stacjonarnych I stopnia na kierunku Zarządzanie i inżynieria produkcji (WBMiL) kolega ma następujące zajęcia: Badania operacyjne (45 godz., 4 ECTS, egzamin), Bazy danych (45 godz., 4 ECTS, zaliczenie), Inżynieria wytwarzania: Obróbka ubytkowa (45 godz., 3 ECTS, zaliczenie), Inżynieria wytwarzania: Technologia maszyn (45 godz., 4 ECTS, egzamin), Język obcy (30 godz., 2 ECTS, zaliczenie), Logistyka w przedsiębiorstwie (30 godz., 2 ECTS, zaliczenie), Mechanika płynów (30 godz., 2 ECTS, zaliczenie), Metrologia elektroniczna (30 godz., 2 ECTS, zaliczenie), Podstawy metrologii (30 godz., 2 ECTS, zaliczenie), Projektowanie inżynierskie (60 godz., 5 ECTS, egzamin), Wychowanie fizyczne 2 (30 godz., 0 ECTS, zaliczenie). Łącznie jest to 210 godzin zajęć i 25 ECTS w semestrze.
   - Etapy: analiza 2,5 s, wyszukiwanie 0,8 s, weryfikacja 0,1 s, odpowiedz 15,2 s
   - Przyciski: „Informatyka w zarządzaniu przedsiębiorstwem”; „Systemy zapewnienia jakości produkcji”; „Zarządzanie systemami produkcyjnymi”
   - Karty: Program studiów: Zarządzanie i inżynieria produkcji, pierwszego stopnia, stacjonarne, 2025/2026, semestr 4

### R5-07 ✓ — inna osoba / inny kierunek: Logistyka — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie przedmioty ma na 2 semestrze moja koleżanka z logistyki?
   - **Asystent** (dopytanie, 2,0 s): Kierunek „Logistyka” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „I stopień, niestacjonarne”; „II stopień, stacjonarne”; „II stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 11,2 s): Na 2 semestrze studiów pierwszego stopnia, stacjonarnych na kierunku Logistyka (profil ogólnoakademicki, cykl kształcenia 2026/2027, Wydział Zarządzania), Twoja koleżanka ma następujące przedmioty obowiązkowe: Chemia (30 godz., 2 ECTS, zaliczenie), Inżynieria systemów i analiza systemowa (45 godz., 4 ECTS, egzamin), Logistyka i zarządzanie łańcuchem dostaw (45 godz., 2 ECTS, zaliczenie), Matematyka II (45 godz., 4 ECTS, egzamin), Statystyka (60 godz., 5 ECTS, zaliczenie), Techniki wytwarzania (45 godz., 3 ECTS, zaliczenie), Technologie informacyjne (30 godz., 2 ECTS, zaliczenie), Towaroznawstwo (60 godz., 5 ECTS, egzamin), Wychowanie fizyczne II (30 godz., 0 ECTS, zaliczenie), Zarządzanie produkcją i usługami (45 godz., 3 ECTS, zaliczenie). Dla innych roczników program może się różnić.
   - Przyciski: „Obsługa portów lotniczych”; „Systemy transportowe”; „Zarządzanie procesami logistycznymi”
   - Karty: Program studiów: Logistyka, pierwszego stopnia, stacjonarne, 2026/2027, semestr 2
3. **Osoba pytająca:** a na 3 semestrze?
   - Pytanie rozumiane jako: „Jakie przedmioty ma na 3. semestrze moja koleżanka z logistyki (kierunek Logistyka, studia pierwszego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 10,2 s): Na 3. semestrze studiów pierwszego stopnia, stacjonarnych na kierunku Logistyka (profil ogólnoakademicki, cykl kształcenia 2025/2026, Wydział Zarządzania), Twoja koleżanka ma następujące przedmioty obowiązkowe: Grafika inżynierska (3 ECTS, zaliczenie), Infrastruktura logistyczna (3 ECTS, zaliczenie), Język obcy (2 ECTS, zaliczenie), Logistyka dystrybucji (2 ECTS, zaliczenie), Logistyka zaopatrzenia i produkcji (5 ECTS, egzamin), Normalizacja i system zarządzania jakością w logistyce (4 ECTS, zaliczenie), Podstawy gospodarki odpadami (4 ECTS, zaliczenie), Techniczne aspekty transportu (2 ECTS, zaliczenie), Wnioskowanie statystyczne (5 ECTS, egzamin). Dla innego rocznika program może się różnić.
   - Przyciski: „Obsługa portów lotniczych”; „Systemy transportowe”; „Zarządzanie procesami logistycznymi”
   - Karty: Program studiów: Logistyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3

### R5-08 ✓ — inna osoba / inny kierunek: Zarządzanie — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Co ma na 4 semestrze mój brat na zarządzaniu?
   - **Asystent** (dopytanie, 2,9 s): Kierunek „Zarządzanie” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „I stopień, niestacjonarne”; „II stopień, stacjonarne”; „II stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 12,0 s): Na 4 semestrze studiów pierwszego stopnia, stacjonarnych na kierunku Zarządzanie, Twój brat ma następujące przedmioty wspólne dla wszystkich specjalności: Ekonometria (wykład i laboratorium, 45 godz., 3 ECTS, egzamin), Język obcy (ćwiczenia, 30 godz., 2 ECTS, zaliczenie), People management skills (wykład i ćwiczenia, 30 godz., 2 ECTS, zaliczenie), Proseminarium (ćwiczenia, 15 godz., 1 ECTS, zaliczenie), Public Relations (wykład i ćwiczenia, 30 godz., 2 ECTS, zaliczenie), Zarządzanie rozwojem regionalnym (wykład i ćwiczenia, 30 godz., 2 ECTS, zaliczenie). Dodatkowo, w zależności od wybranej specjalności, ma przedmioty specjalnościowe, których lista jest podana w programie studiów. Praktyka zawodowa (3 ECTS) jest przewidziana na semestrze 5.
   - Przyciski: „E-commerce i handel międzynarodowy”; „Kierownik projektu”; „Nowoczesny marketing”; „Zarządzanie finansami”; „Zrównoważone zarządzanie organizacją”
   - Karty: Program studiów: Zarządzanie, pierwszego stopnia, stacjonarne, 2025/2026, semestr 4
3. **Osoba pytająca:** a na 5 semestrze?
   - Pytanie rozumiane jako: „Co ma na 5. semestrze mój brat na zarządzaniu (kierunek Zarządzanie, studia pierwszego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 12,4 s): Na 5. semestrze studiów pierwszego stopnia, stacjonarnych na kierunku Zarządzanie, Twój brat ma następujące przedmioty wspólne dla wszystkich specjalności: 'Analiza ekonomiczno-finansowa' (3 ECTS, egzamin), 'Finanse przedsiębiorstw' (2 ECTS, zaliczenie), 'Język obcy' (3 ECTS, egzamin), 'Podstawy ubezpieczeń' (2 ECTS, zaliczenie), 'Praktyka zawodowa' (3 ECTS, zaliczenie), 'Prognozowanie i symulacje' (3 ECTS, zaliczenie), 'Seminarium I' (2 ECTS, zaliczenie). Dodatkowo, w zależności od wybranej specjalności, będzie miał przedmioty specjalnościowe, których lista jest podana w danych z programu studiów. Praktyka zawodowa w wymiarze 3 ECTS jest rozliczana po 5. semestrze.
   - Przyciski: „E-commerce i handel międzynarodowy”; „Kierownik projektu”; „Nowoczesny marketing”; „Zarządzanie finansami”; „Zrównoważone zarządzanie organizacją”
   - Karty: Program studiów: Zarządzanie, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5

### R5-09 ✓ — inna osoba / inny kierunek: Biotechnologia — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 3 semestrze znajoma z biotechnologii?
   - **Asystent** (dopytanie, 2,0 s): Kierunek „Biotechnologia” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „II stopień, stacjonarne”; „II stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 9,8 s): Na 3 semestrze studiów pierwszego stopnia, stacjonarnych na kierunku Biotechnologia (profil ogólnoakademicki, cykl kształcenia 2025/2026), znajoma ma następujące zajęcia obowiązkowe: Aparatura chemiczna i biotechnologiczna (60 godz., 4 ECTS), Biochemia (45 godz., 3 ECTS), Biofizyka (15 godz., 1 ECTS), Chemia analityczna (45 godz., 3 ECTS), Chemia fizyczna (45 godz., 4 ECTS), Chemia organiczna (45 godz., 4 ECTS), Język obcy (30 godz., 2 ECTS), Kultury in vitro (30 godz., 2 ECTS), Mikrobiologia ogólna (60 godz., 5 ECTS), Statystyka i opracowanie wyników (30 godz., 2 ECTS). Program może się różnić dla innych roczników.
   - Przyciski: „Biochemia stosowana”; „Oczyszczanie i analiza produktów biotechnologicznych”
   - Karty: Program studiów: Biotechnologia, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3
3. **Osoba pytająca:** a na 4 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 4. semestrze znajoma z biotechnologii (kierunek Biotechnologia, studia pierwszego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 9,1 s): Na 4. semestrze studiów pierwszego stopnia, stacjonarnych na kierunku Biotechnologia (profil ogólnoakademicki, cykl kształcenia 2025/2026, Wydział Chemiczny) znajoma ma następujące zajęcia obowiązkowe: Biochemia (60 godz., 5 ECTS, egzamin), Chemia fizyczna (75 godz., 6 ECTS, egzamin), Chemia organiczna (75 godz., 6 ECTS, egzamin), Enzymologia (45 godz., 2 ECTS, zaliczenie), Informacja naukowo-techniczna (2 godz., 0 ECTS, zaliczenie), Język obcy (30 godz., 2 ECTS, zaliczenie), Mikrobiologia przemysłowa (60 godz., 5 ECTS, egzamin), Technologia biomateriałów (60 godz., 4 ECTS, zaliczenie). Program może się różnić dla innych roczników lub specjalności.
   - Przyciski: „Biochemia stosowana”; „Oczyszczanie i analiza produktów biotechnologicznych”
   - Karty: Program studiów: Biotechnologia, pierwszego stopnia, stacjonarne, 2025/2026, semestr 4

### R5-10 ✓ — inna osoba / inny kierunek: Technologia chemiczna — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma w tym semestrze mój chłopak na technologii chemicznej?
   - **Asystent** (dopytanie, 2,3 s): Kierunek „Technologia chemiczna” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „II stopień, stacjonarne”; „II stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: II stopień, stacjonarne]
   - **Asystent** (dopytanie, 3,6 s): Na którym semestrze jest ta osoba? Kierunek „Technologia chemiczna” (II stopień, stacjonarne) ma 3 semestrów, a każdy ma inny plan zajęć.
   - Przyciski: „1. semestr”; „2. semestr”; „3. semestr”
3. **Osoba pytająca:** [przycisk: 2. semestr]
   - **Asystent** (odpowiedz, 19,9 s): Na 2. semestrze studiów drugiego stopnia na kierunku Technologia chemiczna (profil ogólnoakademicki, cykl kształcenia 2025/2026) program studiów nie przewiduje przedmiotów wspólnych dla wszystkich specjalności. Zajęcia zależą od wybranej specjalności. Dostępne specjalności i przedmioty to: 1) Analiza chemiczna w przemyśle i środowisku: 'Analiza przepływowa i biosensory', 'Analiza śladowa', 'Metody analizy polimerów', 'Metody analizy technicznej', 'Metody analizy związków organicznych', 'Metody elektrochemiczne w analizie chemicznej', 'Techniki rozdziału i zatężania analitów'; 2) Inżynieria produktu i procesów proekologicznych: 'Bezpieczeństwo i optymalizacja procesów', 'Biodegradowalne produkty polimerowe', 'Bioreaktory', 'Ceramiczne produkty porowate', 'Inżynieria nowoczesnych produktów powłokotwórczych', 'Inżynieria produktów nanostrukturalnych i kompozytowych', 'Komputerowe projektowa…
   - Etapy: analiza 2,1 s, wyszukiwanie 0,4 s, weryfikacja 0,1 s, odpowiedz 17,3 s
   - Przyciski: „Analiza chemiczna w przemyśle i środowisku”; „Inżynieria materiałów polimerowych”; „Inżynieria produktu i procesów proekologicznych”; „Technologia organiczna i tworzywa sztuczne”; „Technologia produktów leczniczych”
   - Karty: Program studiów: Technologia chemiczna, drugiego stopnia, stacjonarne, 2025/2026, semestr 2
4. **Osoba pytająca:** a na 3 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 3. semestrze mój chłopak na technologii chemicznej (kierunek Technologia chemiczna, studia drugiego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 7,1 s): Na 3. semestrze studiów drugiego stopnia na kierunku Technologia chemiczna (profil ogólnoakademicki, cykl kształcenia 2025/2026) obowiązują następujące zajęcia: 1) Laboratorium dyplomowe (90 godzin, 8 ECTS, zaliczenie), 2) Praca dyplomowa (0 godzin, 20 ECTS, zaliczenie), 3) Seminarium dyplomowe (15 godzin, 2 ECTS, zaliczenie). Program może się różnić dla innych roczników lub specjalności.
   - Przyciski: „Analiza chemiczna w przemyśle i środowisku”; „Inżynieria materiałów polimerowych”; „Inżynieria produktu i procesów proekologicznych”; „Technologia organiczna i tworzywa sztuczne”; „Technologia produktów leczniczych”
   - Karty: Program studiów: Technologia chemiczna, drugiego stopnia, stacjonarne, 2025/2026, semestr 3

### R5-11 ✓ — inna osoba / inny kierunek: Automatyka i robotyka — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 1 semestrze mój znajomy z automatyki i robotyki?
   - **Asystent** (dopytanie, 2,1 s): Kierunek „Automatyka i robotyka” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „II stopień, stacjonarne”
2. **Osoba pytająca:** [przycisk: II stopień, stacjonarne]
   - **Asystent** (odpowiedz, 13,3 s): Na pierwszym semestrze studiów drugiego stopnia, stacjonarnych na kierunku Automatyka i robotyka (profil praktyczny, cykl kształcenia 2025/2026) na Wydziale Elektrotechniki i Informatyki Politechniki Rzeszowskiej, Twój znajomy ma następujące zajęcia obowiązkowe: 1. Język angielski w nauce i technice (30 godz., 2 ECTS, zaliczenie), 2. Metody matematyczne automatyki i robotyki (30 godz., 3 ECTS, egzamin), 3. Praktyka zawodowa (0 godz., 9 ECTS, zaliczenie), 4. Projekt (75 godz., 6 ECTS, zaliczenie), 5. Systemy wbudowane i wieloagentowe (30 godz., 3 ECTS, egzamin), 6. Technologie wytwarzania w systemach produkcyjnych (30 godz., 2 ECTS, zaliczenie), 7. Wyzwania technologiczne i etyczne Przemysłu 4.0 (30 godz., 3 ECTS, egzamin), 8. Zarządzanie projektami (30 godz., 2 ECTS, zaliczenie). Łącznie 255 godzin i 30 ECTS. Program może się różnić dla innych roczników.
   - Karty: Program studiów: Automatyka i robotyka, drugiego stopnia, stacjonarne, 2025/2026, semestr 1
3. **Osoba pytająca:** a na 2 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 2. semestrze mój znajomy z automatyki i robotyki (kierunek Automatyka i robotyka, studia drugiego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 14,7 s): Na 2. semestrze studiów drugiego stopnia, stacjonarnych na kierunku Automatyka i robotyka (profil praktyczny, cykl kształcenia 2025/2026) na Wydziale Elektrotechniki i Informatyki Politechniki Rzeszowskiej, Twój znajomy ma następujące zajęcia obowiązkowe: 1. Inżynieria oprogramowania (wykład 15h, laboratorium 15h, 3 ECTS, zaliczenie), 2. Inżynieria produkcji (wykład 15h, projekt/seminarium 15h, 3 ECTS, zaliczenie), 3. Język angielski w nauce i technice (ćwiczenia 30h, 2 ECTS, zaliczenie), 4. Moduł wybierany 1 (wykład 15h, laboratorium 15h, 3 ECTS, egzamin), 5. Moduł wybierany 2 (wykład 15h, laboratorium 15h, 3 ECTS, egzamin), 6. Prawne i ekonomiczne aspekty działalności inżynierskiej (wykład 15h, projekt/seminarium 15h, 2 ECTS, zaliczenie), 7. Projekt (projekt/seminarium 75h, 5 ECTS, zaliczenie), 8. Seminarium dyplomowe (ćwiczenia 10h, 1 ECTS, zaliczenie), 9. Systemy informatyki przemysł…
   - Karty: Program studiów: Automatyka i robotyka, drugiego stopnia, stacjonarne, 2025/2026, semestr 2

### R5-12 ✓ — inna osoba / inny kierunek: Elektronika i telekomunikacja — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 5 semestrze kolega z elektroniki i telekomunikacji?
   - **Asystent** (dopytanie, 2,6 s): Kierunek „Elektronika i telekomunikacja” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „II stopień, stacjonarne”
2. **Osoba pytająca:** [przycisk: I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 12,1 s): Na 5 semestrze kierunku Elektronika i Telekomunikacja (studia pierwszego stopnia, stacjonarne) kolega ma następujące zajęcia: 'Architektura komputerów i systemy operacyjne' (wykład, laboratorium, projekt/seminarium), 'Podstawy techniki mikroprocesorowej' (wykład, laboratorium), 'Pracownia problemowa' (projekt/seminarium), 'Praktyka zawodowa' (zaliczenie), 'Przedmiot humanistyczny' (wykład), 'Przedmiot nauki społeczne' (wykład), 'Systemy EDA' (wykład, laboratorium, projekt/seminarium), 'Systemy i sieci telekomunikacyjne' (wykład, laboratorium), 'Technika b.w.cz.' (wykład, laboratorium). Łącznie jest to 6 przedmiotów obowiązkowych. Program może się różnić dla innych roczników.
   - Przyciski: „Elektroniczne systemy pomiarowe i diagnostyczne”; „Telekomunikacja”; „Urządzenia elektroniczne”
   - Karty: Program studiów: Elektronika i telekomunikacja, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5
3. **Osoba pytająca:** a na 6 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 6. semestrze kolega z elektroniki i telekomunikacji (kierunek Elektronika i telekomunikacja, studia pierwszego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 11,5 s): Na 6. semestrze studiów stacjonarnych pierwszego stopnia na kierunku Elektronika i telekomunikacja (profil ogólnoakademicki, cykl kształcenia 2024/2025) kolega ma następujące zajęcia wspólne dla wszystkich specjalności: 'Konstrukcja i technologia urządzeń elektronicznych' (60 godz., 5 ECTS, egzamin), 'Metody i środki zarządzania złożonymi systemami sieciowymi' (50 godz., 4 ECTS, zaliczenie), 'Ochrona własności intelektualnej' (15 godz., 1 ECTS, zaliczenie) oraz 'Seminarium dyplomowe' (15 godz., 1 ECTS, zaliczenie). Dodatkowo, w zależności od wybranej specjalności, ma przedmioty specjalnościowe, np. dla specjalności 'Elektroniczne systemy pomiarowe i diagnostyczne' są to m.in. 'Elektroniczne przyrządy i techniki pomiarowe' i 'Wirtualne systemy pomiarowe', a dla specjalności 'Telekomunikacja' - 'Specjalizowane systemy telekomunikacyjne' i 'Układy telekomunikacyjne'. Program może się różnić…
   - Przyciski: „Elektroniczne systemy pomiarowe i diagnostyczne”; „Telekomunikacja”; „Urządzenia elektroniczne”
   - Karty: Program studiów: Elektronika i telekomunikacja, pierwszego stopnia, stacjonarne, 2024/2025, semestr 6

### R5-13 ✓ — inna osoba / inny kierunek: Elektrotechnika — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Co ma na 2 semestrze koleżanka na elektrotechnice?
   - **Asystent** (dopytanie, 1,6 s): Kierunek „Elektrotechnika” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „I stopień, niestacjonarne”; „II stopień, stacjonarne”; „II stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: II stopień, stacjonarne]
   - **Asystent** (odpowiedz, 8,6 s): Na 2 semestrze studiów drugiego stopnia na kierunku Elektrotechnika (stacjonarne) koleżanka ma następujące przedmioty wspólne dla wszystkich specjalności: 'Seminarium dyplomowe' (15 godz., 1 ECTS, zaliczenie) oraz 'Wybrane zagadnienia elektrotechniki i elektroenergetyki. (w j. obcym)' (35 godz., 3 ECTS, zaliczenie). Dodatkowo, w zależności od wybranej specjalności, ma przedmioty specjalnościowe, takie jak np. 'Bezpieczeństwo elektrowni jądrowych' (specjalność BN), 'Diagnostyka systemów przetwarzania energii elektrycznej' (specjalność SN) lub 'Energetyka jądrowa' (specjalność OZ). Program studiów może się różnić dla innych roczników.
   - Przyciski: „Bezpieczeństwo i niezawodność systemów elektrycznych”; „Odnawialne źródła energii i technika świetlna”; „Sterowanie napędami elektrycznymi”
   - Karty: Program studiów: Elektrotechnika, drugiego stopnia, stacjonarne, 2025/2026, semestr 2
3. **Osoba pytająca:** a na 3 semestrze?
   - Pytanie rozumiane jako: „Co ma na 3. semestrze koleżanka na elektrotechnice (kierunek Elektrotechnika, studia drugiego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 11,2 s): Na 3. semestrze studiów drugiego stopnia, stacjonarnych na kierunku Elektrotechnika, koleżanka ma następujące przedmioty wspólne dla wszystkich specjalności: 'Praca dyplomowa' (10 ECTS, zaliczenie), 'Rozproszone systemy automatyki' (2 ECTS, zaliczenie), 'Seminarium dyplomowe' (1 ECTS, zaliczenie), 'Wykład monograficzny' (2 ECTS, zaliczenie). Dodatkowo, w zależności od wybranej specjalności, ma przedmioty specjalnościowe, np. dla specjalności BN: 'Bezpieczeństwo energetyczne Unii Europejskiej', 'Ekologia pola elektromagnetycznego', 'Pomiary elektryczne wielkości nieelektrycznych (BN)', 'Zakłócenia w układach elektroenergetycznych', 'Zarządzanie energetyką prosumencką (BN)'; dla OZ: 'Kogeneracja i systemy rozproszone', 'Projektowanie iluminacji', 'Wspólny rynek energii Unii Europejskiej', 'Zaawansowane układy przekształcania energii', 'Zarządzanie energetyką prosumencką (OZ)'; dla SN: 'Pro…
   - Przyciski: „Bezpieczeństwo i niezawodność systemów elektrycznych”; „Odnawialne źródła energii i technika świetlna”; „Sterowanie napędami elektrycznymi”
   - Karty: Program studiów: Elektrotechnika, drugiego stopnia, stacjonarne, 2025/2026, semestr 3

### R5-14 ✓ — inna osoba / inny kierunek: Architektura — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma moja dziewczyna na architekturze na 3 semestrze?
   - **Asystent** (dopytanie, 3,5 s): Kierunek „Architektura” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „II stopień, stacjonarne”
2. **Osoba pytająca:** [przycisk: I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 16,3 s): Na 3 semestrze studiów stacjonarnych pierwszego stopnia na kierunku Architektura (cykl kształcenia 2025/2026) Twoja dziewczyna ma następujące zajęcia obowiązkowe: 1) Historia architektury polskiej 1 (wykład i ćwiczenia, 45 godz., 3 ECTS, egzamin), 2) Instalacje budowlane (wykład i ćwiczenia, 30 godz., 2 ECTS, zaliczenie), 3) Język obcy (ćwiczenia, 30 godz., 2 ECTS, zaliczenie), 4) Konstrukcje budowlane 1 (wykład i ćwiczenia, 30 godz., 2 ECTS, zaliczenie), 5) Projektowanie architektoniczne - zabudowa mieszkaniowa 1 (wykład i projekt, 75 godz., 5 ECTS, egzamin), 6) Projektowanie energooszczędne w architekturze i urbanistyce (wykład i projekt, 45 godz., 3 ECTS, zaliczenie), 7) Projektowanie krajobrazu i terenów zielonych (wykład i projekt, 75 godz., 4 ECTS, zaliczenie), 8) Projektowanie urbanistyczne 1 (wykład i projekt, 45 godz., 4 ECTS, egzamin), 9) Rysunek architektoniczny, techniki wars…
   - Etapy: analiza 4,2 s, wyszukiwanie 1,3 s, weryfikacja 0,1 s, odpowiedz 10,8 s
   - Karty: Program studiów: Architektura, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3
3. **Osoba pytająca:** a na 4 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma moja dziewczyna na architekturze na 4. semestrze (kierunek Architektura, studia pierwszego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 15,1 s): Na 4. semestrze studiów pierwszego stopnia na kierunku Architektura (stacjonarne) są następujące przedmioty: 'Historia architektury polskiej 2', 'Instalacje budowlane', 'Język obcy', 'Konstrukcje budowlane 2', 'Modelowanie wspomagane komputerowo', 'Praktyka inwentaryzacyjna', 'Projektowanie architektoniczne - usługi 1', 'Projektowanie osadnictwa wiejskiego', 'Projektowanie uniwersalne', 'Projektowanie urbanistyczne 2', 'Projektowanie urbanistyczne miast 1', 'Rysunek architektoniczny, techniki warsztatowe, modelowanie, malarstwo'. Łącznie 12 przedmiotów, 420 godzin i 31 ECTS. Program może się różnić dla innych roczników.
   - Etapy: analiza 2,8 s, wyszukiwanie 0,5 s, weryfikacja 0,1 s, odpowiedz 11,7 s
   - Karty: Program studiów: Architektura, pierwszego stopnia, stacjonarne, 2025/2026, semestr 4

### R5-15 ✓ — inna osoba / inny kierunek: Inżynieria środowiska — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma w tym semestrze kuzyn na inżynierii środowiska?
   - **Asystent** (dopytanie, 2,3 s): Kierunek „Inżynieria środowiska” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „I stopień, niestacjonarne”; „II stopień, stacjonarne”; „II stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: I stopień, stacjonarne]
   - **Asystent** (dopytanie, 2,9 s): Na którym semestrze jest ta osoba? Kierunek „Inżynieria środowiska” (I stopień, stacjonarne) ma 7 semestrów, a każdy ma inny plan zajęć.
   - Przyciski: „1. semestr”; „2. semestr”; „3. semestr”; „4. semestr”; „5. semestr”; „6. semestr”; „7. semestr”
3. **Osoba pytająca:** [przycisk: 3. semestr]
   - **Asystent** (odpowiedz, 11,7 s): Na 3. semestrze studiów stacjonarnych pierwszego stopnia na kierunku Inżynieria środowiska (cykl kształcenia 2025/2026, Wydział Budownictwa, Inżynierii Środowiska i Architektury) kuzyn ma następujące zajęcia obowiązkowe: 'Język obcy' (30 godz., 2 ECTS, zaliczenie), 'Mechanika gruntów i geotechnika' (45 godz., 4 ECTS, zaliczenie), 'Mechanika i wytrzymałość materiałów' (40 godz., 3 ECTS, egzamin), 'Mechanika płynów' (60 godz., 5 ECTS, egzamin), 'Podstawy budownictwa i konstrukcje inżynierskie' (45 godz., 4 ECTS, zaliczenie), 'Podstawy konstrukcji urządzeń mechanicznych' (35 godz., 3 ECTS, zaliczenie), 'Podstawy termodynamiki technicznej' (75 godz., 5 ECTS, egzamin), 'Technologia i urządzenia do uzdatniania wody I' (60 godz., 4 ECTS, zaliczenie). Łącznie 390 godzin i 30 ECTS. Program może się różnić dla innych roczników.
   - Karty: Program studiów: Inżynieria środowiska, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3
4. **Osoba pytająca:** a na 4 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 4. semestrze kuzyn na inżynierii środowiska (kierunek Inżynieria środowiska, studia pierwszego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 12,3 s): Na 4. semestrze kierunku Inżynieria środowiska (studia pierwszego stopnia, stacjonarne) w cyklu kształcenia 2025/2026 na Wydziale Budownictwa, Inżynierii Środowiska i Architektury Politechniki Rzeszowskiej kuzyn ma następujące zajęcia obowiązkowe: 1) Gospodarka odpadami (60 godz., 4 ECTS, egzamin), 2) Język obcy (30 godz., 2 ECTS, zaliczenie), 3) Ochrona powietrza (30 godz., 3 ECTS, zaliczenie), 4) Podstawy budownictwa i konstrukcje inżynierskie (30 godz., 3 ECTS, zaliczenie), 5) Technologia i urządzenia do oczyszczania ścieków (60 godz., 4 ECTS, zaliczenie), 6) Technologia i urządzenia do uzdatniania wody II (60 godz., 4 ECTS, egzamin), 7) Wentylacja i klimatyzacja (60 godz., 4 ECTS, zaliczenie), 8) Wodociągi i systemy zaopatrzenia w wodę (75 godz., 6 ECTS, zaliczenie). Łącznie 405 godzin i 30 ECTS. Program może się różnić dla innych roczników.
   - Karty: Program studiów: Inżynieria środowiska, pierwszego stopnia, stacjonarne, 2025/2026, semestr 4

### R5-16 ✓ — inna osoba / inny kierunek: Geodezja i planowanie przestrzenne — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 1 semestrze ktoś z geodezji?
   - **Asystent** (dopytanie, 2,1 s): Kierunek „Geodezja i planowanie przestrzenne” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „I stopień, niestacjonarne”; „II stopień, stacjonarne”; „II stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: II stopień, stacjonarne]
   - **Asystent** (odpowiedz, 15,3 s): Na pierwszym semestrze studiów drugiego stopnia, stacjonarnych na kierunku Geodezja i planowanie przestrzenne (cykl kształcenia 2025/2026, Wydział Budownictwa, Inżynierii Środowiska i Architektury) obowiązują następujące przedmioty: 1) Geozagrożenia (wykład 15h, projekt/seminarium 30h, 3 ECTS, zaliczenie), 2) Kompleksowe programowanie prac scalenia i wymiany gruntów (wykład 30h, laboratorium 30h, 4 ECTS, zaliczenie), 3) Metrologia i testowanie instrumentów geodezyjnych (wykład 10h, laboratorium 20h, 2 ECTS, zaliczenie), 4) Podstawy przedsiębiorczości (wykład 10h, laboratorium 30h, 3 ECTS, zaliczenie), 5) Prawo pracy i ochrona własności intelektualnej (wykład 20h, 2 ECTS, zaliczenie), 6) Technologie proekologiczne i ocena oddziaływania na środowisko (wykład 10h, laboratorium 30h, 3 ECTS, zaliczenie), 7) Współczesne problemy planowania przestrzennego, regionalnego i urbanistyki (wykład 20h…
   - Etapy: analiza 2,5 s, wyszukiwanie 0,5 s, weryfikacja 0,2 s, odpowiedz 12,1 s
   - Karty: Program studiów: Geodezja i planowanie przestrzenne, drugiego stopnia, stacjonarne, 2025/2026, semestr 1
3. **Osoba pytająca:** a na 2 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 2. semestrze ktoś z geodezji (kierunek Geodezja i planowanie przestrzenne, studia drugiego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 11,7 s): Na 2. semestrze kierunku Geodezja i planowanie przestrzenne (studia drugiego stopnia, stacjonarne) w cyklu kształcenia 2025/2026 obowiązują następujące przedmioty: 1) Anglojęzyczne nazewnictwo techniczne (30 godz., 2 ECTS, zaliczenie), 2) Badania i monitoring obiektów budowlanych (45 godz., 3 ECTS, zaliczenie), 3) Budownictwo energooszczędne i zrównoważone (45 godz., 3 ECTS, zaliczenie), 4) Geodezyjne pomiary specjalne (60 godz., 4 ECTS, zaliczenie), 5) Programowanie zagadnień geoinformatycznych (45 godz., 3 ECTS, zaliczenie), 6) Rewitalizacja terenów zdegradowanych (60 godz., 4 ECTS, zaliczenie), 7) Zaawansowane metody opracowywania obserwacji geodezyjnych (65 godz., 5 ECTS, egzamin), 8) Zaawansowane planowanie przestrzenne i projektowanie urbanistyczne (65 godz., 5 ECTS, egzamin). Łącznie 415 godzin i 29 ECTS. Program może się różnić dla innych roczników.
   - Karty: Program studiów: Geodezja i planowanie przestrzenne, drugiego stopnia, stacjonarne, 2025/2026, semestr 2

### R5-17 ✓ — inna osoba / inny kierunek: Lotnictwo i kosmonautyka — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 3 semestrze kolega z lotnictwa i kosmonautyki?
   - **Asystent** (dopytanie, 2,0 s): Kierunek „Lotnictwo i kosmonautyka” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „II stopień, stacjonarne”
2. **Osoba pytająca:** [przycisk: I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 9,8 s): Na 3 semestrze studiów pierwszego stopnia, stacjonarnych na kierunku Lotnictwo i kosmonautyka, kolega ma następujące zajęcia: Język obcy (30 godz., 2 ECTS, zaliczenie), Matematyka 3 (45 godz., 3 ECTS, zaliczenie), Mechanika ogólna 2 (45 godz., 4 ECTS, egzamin), Mechanika płynów (60 godz., 4 ECTS, zaliczenie), Modelowanie przestrzenne (30 godz., 2 ECTS, zaliczenie), Podstawy elektroniki (60 godz., 4 ECTS, zaliczenie), Podstawy zarządzania (30 godz., 2 ECTS, zaliczenie), Termodynamika (60 godz., 5 ECTS, egzamin), Wytrzymałość materiałów i konstrukcji 1 (60 godz., 4 ECTS, egzamin). Program może się różnić dla innych roczników.
   - Przyciski: „Awionika”; „Pilotaż”; „Samoloty”; „Silniki lotnicze”; „Zarządzanie ruchem lotniczym”
   - Karty: Program studiów: Lotnictwo i kosmonautyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3
3. **Osoba pytająca:** a na 4 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 4. semestrze kolega z lotnictwa i kosmonautyki (kierunek Lotnictwo i kosmonautyka, studia pierwszego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 11,9 s): Na 4. semestrze kierunku Lotnictwo i kosmonautyka (studia pierwszego stopnia, stacjonarne) kolega ma następujące zajęcia wspólne dla wszystkich specjalności: 'Aerodynamika 1' (wykład i laboratorium, 3 ECTS, egzamin), 'Język obcy' (ćwiczenia, 2 ECTS, zaliczenie), 'Wytrzymałość materiałów i konstrukcji 2' (wykład, ćwiczenia, laboratorium, 5 ECTS, egzamin), 'Zarys techniki kosmicznej' (wykład i projekt/seminarium, 2 ECTS, zaliczenie). Dodatkowo, w zależności od wybranej specjalności, ma przedmioty specjalnościowe, których lista zależy od wybranego bloku (np. Pilotaż, Awionika, Samoloty, Silniki lotnicze, Zarządzanie ruchem lotniczym). Program może się różnić dla innych roczników.
   - Przyciski: „Awionika”; „Pilotaż”; „Samoloty”; „Silniki lotnicze”; „Zarządzanie ruchem lotniczym”
   - Karty: Program studiów: Lotnictwo i kosmonautyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 4

### R5-18 ✓ — inna osoba / inny kierunek: Mechatronika — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 2 semestrze znajomy z mechatroniki?
   - **Asystent** (dopytanie, 2,2 s): Kierunek „Mechatronika” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „II stopień, stacjonarne”
2. **Osoba pytająca:** [przycisk: I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 10,0 s): Na 2 semestrze studiów pierwszego stopnia, stacjonarnych na kierunku Mechatronika (profil ogólnoakademicki, cykl kształcenia 2026/2027, Wydział Budowy Maszyn i Lotnictwa), obowiązują następujące przedmioty: 1) Elektrotechnika i elektronika (60 godz., 5 ECTS, egzamin), 2) Grafika inżynierska 2 (60 godz., 4 ECTS, zaliczenie), 3) Matematyka 2 (75 godz., 7 ECTS, egzamin), 4) Mechanika ogólna 1 (60 godz., 5 ECTS, egzamin), 5) Nauka o materiałach 2 (60 godz., 4 ECTS, zaliczenie), 6) Podstawy informatyki (60 godz., 5 ECTS, zaliczenie). Program może się różnić dla innych roczników lub wydziałów.
   - Przyciski: „Informatyka i robotyka”; „Komputerowo wspomagane projektowanie”
   - Karty: Program studiów: Mechatronika, pierwszego stopnia, stacjonarne, 2026/2027, semestr 2
3. **Osoba pytająca:** a na 3 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 3. semestrze znajomy z mechatroniki (kierunek Mechatronika, studia pierwszego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 10,0 s): Na 3. semestrze studiów stacjonarnych pierwszego stopnia na kierunku Mechatronika (profil ogólnoakademicki, cykl kształcenia 2025/2026) obowiązują następujące zajęcia: Inżynieria wytwarzania 1 (4 ECTS, 45 godz.), Język obcy (2 ECTS, 30 godz.), Mechanika ogólna 2 (5 ECTS, 60 godz.), Napędy elektryczne (3 ECTS, 30 godz.), Obliczeniowe systemy informatyczne (4 ECTS, 60 godz.), Systemy CAD (3 ECTS, 45 godz.), Układy wizyjne (4 ECTS, 45 godz.), WF 1 (0 ECTS, 30 godz.), Wytrzymałość materiałów (5 ECTS, 60 godz.). Program może różnić się dla innych roczników lub specjalności.
   - Przyciski: „Informatyka i robotyka”; „Komputerowo wspomagane projektowanie”
   - Karty: Program studiów: Mechatronika, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3

### R5-19 ✓ — inna osoba / inny kierunek: Inżynieria materiałowa — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma w tym semestrze współlokator z inżynierii materiałowej?
   - **Asystent** (dopytanie, 2,4 s): Kierunek „Inżynieria materiałowa” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „II stopień, stacjonarne”; „II stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: I stopień, stacjonarne]
   - **Asystent** (dopytanie, 2,6 s): Na którym semestrze jest ta osoba? Kierunek „Inżynieria materiałowa” (I stopień, stacjonarne) ma 7 semestrów, a każdy ma inny plan zajęć.
   - Przyciski: „1. semestr”; „2. semestr”; „3. semestr”; „4. semestr”; „5. semestr”; „6. semestr”; „7. semestr”
3. **Osoba pytająca:** [przycisk: 5. semestr]
   - **Asystent** (odpowiedz, 12,8 s): Na 5. semestrze studiów stacjonarnych pierwszego stopnia na kierunku Inżynieria materiałowa (profil ogólnoakademicki, cykl kształcenia 2024/2025, Wydział Budowy Maszyn i Lotnictwa) współlokator ma następujące zajęcia wspólne dla wszystkich specjalności: 'Badania mikroskopowe' (wykład 30h, laboratorium 15h, 3 ECTS, zaliczenie), 'Język obcy' (ćwiczenia 30h, 2 ECTS, zaliczenie), 'Materiały ceramiczne' (wykład 30h, laboratorium 30h, 5 ECTS, egzamin), 'Obróbka cieplna i cieplno-chemiczna' (wykład 30h, laboratorium 45h, 4 ECTS, egzamin), 'Praktyka produkcyjna' (0h, 5 ECTS, zaliczenie), 'Termodynamika stopów' (wykład 30h, ćwiczenia 15h, 3 ECTS, zaliczenie). Dodatkowo, w zależności od wybranej specjalności, ma przedmioty specjalnościowe (np. dla 'Materiałów specjalnych': 'Inżynieria powierzchni stopów technicznych', 'Krystalizacja kierunkowa i monokrystalizacja'; dla 'Technologii materiałowych':…
   - Przyciski: „Materiały specjalne”; „Technologie materiałowe”
   - Karty: Program studiów: Inżynieria materiałowa, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5
4. **Osoba pytająca:** a na 6 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 6. semestrze współlokator z inżynierii materiałowej (kierunek Inżynieria materiałowa, studia pierwszego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 11,6 s): Na 6. semestrze studiów stacjonarnych pierwszego stopnia na kierunku Inżynieria materiałowa (profil ogólnoakademicki, cykl kształcenia 2024/2025) współlokator ma następujące zajęcia wspólne dla wszystkich specjalności: "Język obcy" (30 godz., 3 ECTS, egzamin), "Metody analizy składu chemicznego i fazowego" (60 godz., 4 ECTS, egzamin), "Obróbka ubytkowa i spajanie" (60 godz., 4 ECTS, zaliczenie). Dodatkowo, w zależności od wybranej specjalności, ma przedmioty specjalnościowe, takie jak np. "Inżynieria powierzchni", "Konstrukcyjne materiały polimerowe", "Materiały kompozytowe i funkcjonalne", "Stopy żaroodporne i żarowytrzymałe", "Zintegrowane metody zarządzania" (dla specjalności Technologie materiałowe) lub "Korozja wysokotemperaturowa", "Nadstopy", "Warstwy żaroodporne i żarowytrzymałe", "Wybrane właściwości polimerów", "Zarządzanie w przemyśle" (dla specjalności Materiały specjalne). P…
   - Przyciski: „Materiały specjalne”; „Technologie materiałowe”
   - Karty: Program studiów: Inżynieria materiałowa, pierwszego stopnia, stacjonarne, 2024/2025, semestr 6

### R5-20 ✓ — inna osoba / inny kierunek: Matematyka — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 3 semestrze koleżanka z matematyki?
   - **Asystent** (dopytanie, 2,4 s): Kierunek „Matematyka” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „II stopień, stacjonarne”
2. **Osoba pytająca:** [przycisk: I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 10,6 s): Na 3 semestrze studiów pierwszego stopnia, stacjonarnych na kierunku Matematyka, koleżanka ma następujące zajęcia: 'Analiza matematyczna III' (wykład i ćwiczenia, egzamin), 'Ekonomia II' (wykład i ćwiczenia, egzamin), 'Język angielski' (laboratorium, zaliczenie), 'Teoria grafów i sieci' (wykład i laboratorium, zaliczenie), 'Teoria miary' (wykład i ćwiczenia, zaliczenie), 'Topologia przestrzeni metrycznych' (wykład i ćwiczenia, egzamin), 'Wstęp do programowania i algorytmów' (laboratorium, zaliczenie), 'Wychowanie fizyczne' (ćwiczenia, zaliczenie) oraz 'Wykład monograficzny I' (wykład i ćwiczenia, zaliczenie). Łącznie jest to 30 ECTS i 420 godzin zajęć.
   - Karty: Program studiów: Matematyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3
3. **Osoba pytająca:** a na 4 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 4. semestrze koleżanka z matematyki (kierunek Matematyka, studia pierwszego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 10,7 s): Na 4. semestrze studiów pierwszego stopnia, stacjonarnych na kierunku Matematyka, koleżanka ma następujące zajęcia obowiązkowe: Analiza matematyczna IV (60 godz., 4 ECTS), Ekonomia matematyczna (45 godz., 3 ECTS), Humanistyczne zajęcia wybieralne 4.1 (30 godz., 2 ECTS), Język angielski (30 godz., 2 ECTS), Rachunek prawdopodobieństwa (60 godz., 5 ECTS), Równania różniczkowe (60 godz., 5 ECTS), Wstęp do teorii funkcji zespolonych (60 godz., 5 ECTS), Wychowanie fizyczne (30 godz., 0 ECTS), Wykład monograficzny II (45 godz., 4 ECTS). Dodatkowo może wybrać jeden z przedmiotów humanistycznych: Kreowanie wizerunku personalnego lub Wizerunek własny w relacjach społecznych. Łącznie 420 godzin i 30 ECTS. Program może się różnić dla innych roczników.
   - Karty: Program studiów: Matematyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 4

### R5-21 ✓ — inna osoba / inny kierunek: Inżynieria w medycynie — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 1 semestrze kolega z inżynierii w medycynie?
   - **Asystent** (dopytanie, 2,4 s): Kierunek „Inżynieria w medycynie” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „II stopień, stacjonarne”
2. **Osoba pytająca:** [przycisk: II stopień, stacjonarne]
   - **Asystent** (odpowiedz, 13,5 s): Na pierwszym semestrze studiów drugiego stopnia, stacjonarnych na kierunku Inżynieria w medycynie (cykl kształcenia 2025/2026, Wydział Matematyki i Fizyki Stosowanej), obowiązują następujące przedmioty: Biomechanika narządu ruchu (60 godz., 5 ECTS, egzamin), Biomechatronika I (30 godz., 2 ECTS, zaliczenie), Inżynieria odwrotna i techniki przyrostowe (30 godz., 2 ECTS, zaliczenie), Język obcy specjalistyczny (30 godz., 2 ECTS, zaliczenie), Języki programowania w zastosowaniach biomedycznych (30 godz., 2 ECTS, zaliczenie), Mechanika płynów biologicznych (45 godz., 4 ECTS, egzamin), Metody badań biomateriałów i tkanek (30 godz., 2 ECTS, zaliczenie), Metody eksperymentalne biofizyki (45 godz., 2 ECTS, zaliczenie), Modelowanie struktur i procesów biologicznych (30 godz., 2 ECTS, zaliczenie), Napędy specjalne (30 godz., 2 ECTS, zaliczenie), Optoelektronika w medycynie (30 godz., 2 ECTS, zalicz…
   - Karty: Program studiów: Inżynieria w medycynie, drugiego stopnia, stacjonarne, 2025/2026, semestr 1
3. **Osoba pytająca:** a na 2 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 2. semestrze kolega z inżynierii w medycynie (kierunek Inżynieria w medycynie, studia drugiego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 14,5 s): Na 2. semestrze studiów drugiego stopnia, stacjonarnych na kierunku Inżynieria w medycynie (cykl kształcenia 2025/2026), kolega ma następujące zajęcia obowiązkowe: 1. Analiza numeryczna i doświadczalna w zastosowaniach medycznych (45 godz., 3 ECTS, zaliczenie), 2. Biomechatronika II (45 godz., 3 ECTS, zaliczenie), 3. Eksploracja i analiza danych medycznych (45 godz., 3 ECTS, egzamin), 4. Inżynieria powierzchni (30 godz., 2 ECTS, zaliczenie), 5. Kompozyty, nanokompozyty i biokompozyty (30 godz., 2 ECTS, zaliczenie), 6. Modelowanie przepływów (15 godz., 2 ECTS, zaliczenie), 7. Projektowanie urządzeń i przyrządów rehabilitacyjnych (30 godz., 3 ECTS, zaliczenie), 8. Proseminarium (30 godz., 2 ECTS, zaliczenie), 9. Rzeczywistość wirtualna i rozszerzona VR/AR (45 godz., 3 ECTS, zaliczenie), 10. Sztuczna inteligencja i sieci neuronowe (45 godz., 3 ECTS, egzamin), 11. Wychowanie fizyczne (15 god…
   - Karty: Program studiów: Inżynieria w medycynie, drugiego stopnia, stacjonarne, 2025/2026, semestr 2

### R5-22 ✓ — inna osoba / inny kierunek: Finanse i rachunkowość — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 3 semestrze mój znajomy z finansów i rachunkowości?
   - **Asystent** (dopytanie, 2,2 s): Kierunek „Finanse i rachunkowość” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „I stopień, niestacjonarne”; „II stopień, stacjonarne”; „II stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 12,8 s): Na 3 semestrze studiów pierwszego stopnia, stacjonarnych na kierunku Finanse i rachunkowość (profil ogólnoakademicki, cykl kształcenia 2025/2026, Wydział Zarządzania), Twój znajomy ma następujące zajęcia obowiązkowe: Audyt wewnętrzny (30 godz., 2 ECTS, zaliczenie), Ekonometria (45 godz., 4 ECTS, egzamin), Finanse branżowe (30 godz., 2 ECTS, zaliczenie), Finanse publiczne (30 godz., 3 ECTS, egzamin), Język obcy (30 godz., 2 ECTS, zaliczenie - do wyboru: angielski, francuski, niemiecki, rosyjski), Rachunkowość finansowa I (60 godz., 4 ECTS, zaliczenie), Rynki finansowe (60 godz., 6 ECTS, egzamin), Ubezpieczenia (60 godz., 5 ECTS, egzamin), Zarządzanie zasobami ludzkimi (30 godz., 2 ECTS, zaliczenie). Dodatkowo może wybrać jeden lektorat językowy zamiast obowiązkowego języka obcego. Program może się różnić dla innych roczników lub wydziałów.
   - Przyciski: „Bankowość i rynki kapitałowe”; „Rachunkowość i podatki”
   - Karty: Program studiów: Finanse i rachunkowość, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3
3. **Osoba pytająca:** a na 4 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 4. semestrze mój znajomy z finansów i rachunkowości (kierunek Finanse i rachunkowość, studia pierwszego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 7,8 s): Kierunek Finanse i rachunkowość, studia pierwszego stopnia, stacjonarne, cykl kształcenia 2025/2026 (Wydział Zarządzania): na 4. semestrze w planie są „Controlling finansowy”, „Język obcy”, „Matematyka finansowa”, „Metodyka badań marketingowych”, „Proseminarium”, „Rachunkowość finansowa II”. Pozostałe przedmioty zależą od specjalności. W semestrze są też przedmioty do wyboru (jeden wariant w miejsce pozycji planu). Pełna lista z godzinami, punktami ECTS i formą zaliczenia jest w tabeli „Program studiów” poniżej.
   - Przyciski: „Bankowość i rynki kapitałowe”; „Rachunkowość i podatki”
   - Karty: Program studiów: Finanse i rachunkowość, pierwszego stopnia, stacjonarne, 2025/2026, semestr 4

### R5-23 ✓ — inna osoba / inny kierunek: Bezpieczeństwo wewnętrzne — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 2 semestrze siostra z bezpieczeństwa wewnętrznego?
   - **Asystent** (dopytanie, 2,0 s): Kierunek „Bezpieczeństwo wewnętrzne” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „I stopień, niestacjonarne”; „II stopień, stacjonarne”; „II stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: II stopień, stacjonarne]
   - **Asystent** (odpowiedz, 10,9 s): Na 2 semestrze studiów drugiego stopnia, stacjonarnych na kierunku Bezpieczeństwo wewnętrzne, siostra ma następujące zajęcia wspólne dla wszystkich specjalności: 'Bezpieczeństwo informacji niejawnych' (30 godz., 2 ECTS), 'Gotowość obronna państwa' (30 godz., 2 ECTS), 'Język obcy specjalistyczny II' (30 godz., 2 ECTS), 'Polityka bezpieczeństwa UE' (30 godz., 3 ECTS, egzamin), 'Prywatyzacja bezpieczeństwa' (30 godz., 3 ECTS, zaliczenie), 'Strategia bezpieczeństwa narodowego' (30 godz., 3 ECTS, zaliczenie), 'Zarządzanie systemami bezpieczeństwa wewnętrznego' (45 godz., 3 ECTS, egzamin). Dokładny program może zależeć od wybranej specjalności, której nie znamy. Praktyka zawodowa (360 godz., 12 ECTS) jest realizowana w semestrze 4.
   - Przyciski: „Bezpieczeństwo informacyjne”; „Bezpieczeństwo lotnicze”; „Kryminologia i kryminalistyka”
   - Karty: Program studiów: Bezpieczeństwo wewnętrzne, drugiego stopnia, stacjonarne, 2026/2027, semestr 2
3. **Osoba pytająca:** a na 3 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 3. semestrze siostra z bezpieczeństwa wewnętrznego (kierunek Bezpieczeństwo wewnętrzne, studia drugiego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 11,5 s): Na 3. semestrze studiów drugiego stopnia na kierunku Bezpieczeństwo wewnętrzne (profil praktyczny, stacjonarne) siostra ma następujące zajęcia: 'Język obcy specjalistyczny III', 'Kierowanie i dowodzenie w organizacji zhierarchizowanej', 'Prawo pracy', 'Seminarium dyplomowe I', 'Stany nadzwyczajne', 'Wykład monograficzny'. Dodatkowo, w zależności od wybranej specjalności, będzie miała przedmioty specjalnościowe, takie jak np. 'Badania i dokumentowanie kryminalistyczne' (dla specjalności Kryminologia i kryminalistyka), 'Badanie wypadków lotniczych' (dla specjalności Bezpieczeństwo lotnicze) lub 'Bezpieczeństwo i wiarygodność informacji' (dla specjalności Bezpieczeństwo informacyjne). Program studiów dla cyklu 2025/2026 jest dostępny na stronie Wydziału Zarządzania i może się różnić dla innych roczników.
   - Przyciski: „Bezpieczeństwo informacyjne”; „Bezpieczeństwo lotnicze”; „Kryminologia i kryminalistyka”
   - Karty: Program studiów: Bezpieczeństwo wewnętrzne, drugiego stopnia, stacjonarne, 2025/2026, semestr 3

### R5-24 ✓ — inna osoba / inny kierunek: Inteligentne systemy i technologie produkcji — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 1 semestrze kolega z inteligentnych systemów i technologii produkcji?
   - **Asystent** (dopytanie, 2,1 s): Kierunek „Inteligentne systemy i technologie produkcji” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „I stopień, niestacjonarne”; „II stopień, stacjonarne”; „II stopień, niestacjonarne”
2. **Osoba pytająca:** [przycisk: I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 12,1 s): Na pierwszym semestrze studiów stacjonarnych pierwszego stopnia na kierunku Inteligentne systemy i technologie produkcji (profil praktyczny, cykl kształcenia 2026/2027) kolega ma następujące zajęcia obowiązkowe: Chemia (45 godz., 4 ECTS), Fizyka i podstawy modelowania (60 godz., 5 ECTS), Historia techniki i rozwoju gospodarczego / Wybrane zagadnienia zrównoważonego rozwoju (30 godz., 2 ECTS), Język angielski (30 godz., 2 ECTS), Matematyka i programowanie w MATLAB (75 godz., 5 ECTS), Media społecznościowe i komunikacja cyfrowa / Społeczeństwo informacyjne (30 godz., 3 ECTS), OZE i paliwa alternatywne (45 godz., 4 ECTS), Ochrona własności intelektualnej (15 godz., 1 ECTS), Szkic inżynierski (45 godz., 4 ECTS), Wychowanie fizyczne (30 godz., 0 ECTS). Łącznie 405 godzin i 30 ECTS. Program może się różnić dla innych roczników.
   - Karty: Program studiów: Inteligentne systemy i technologie produkcji, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1
3. **Osoba pytająca:** a na 2 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 2. semestrze kolega z inteligentnych systemów i technologii produkcji (kierunek Inteligentne systemy i technologie produkcji, studia pierwszego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 13,5 s): Na 2. semestrze studiów pierwszego stopnia, stacjonarnych na kierunku Inteligentne systemy i technologie produkcji (profil praktyczny, cykl kształcenia 2026/2027) kolega ma następujące zajęcia obowiązkowe: 1) Automatyka i sterowanie w przemyśle (45 godz., 3 ECTS, zaliczenie), 2) Drony i pojazdy specjalne (45 godz., 3 ECTS, zaliczenie), 3) Grafika komputerowa i technologie LED (45 godz., 3 ECTS, zaliczenie), 4) Język angielski (30 godz., 2 ECTS, zaliczenie), 5) Matematyka dyskretna i programowanie w Python (75 godz., 6 ECTS, egzamin), 6) Systemy CAD i druk 3D (45 godz., 4 ECTS, egzamin), 7) Technologie tworzyw sztucznych (45 godz., 3 ECTS, zaliczenie), 8) Wprowadzenie do algorytmów i struktur danych (30 godz., 3 ECTS, zaliczenie), 9) Wstęp do programowania w C/C++ (30 godz., 3 ECTS, zaliczenie), 10) Wychowanie fizyczne (30 godz., 0 ECTS, zaliczenie). Łącznie 420 godzin i 30 ECTS. Dla inny…
   - Karty: Program studiów: Inteligentne systemy i technologie produkcji, pierwszego stopnia, stacjonarne, 2026/2027, semestr 2

### R5-25 ✓ — inna osoba / inny kierunek: Inżynieria farmaceutyczna — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 3 semestrze koleżanka z inżynierii farmaceutycznej?
   - **Asystent** (dopytanie, 2,2 s): Kierunek „Inżynieria farmaceutyczna” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „II stopień, stacjonarne”
2. **Osoba pytająca:** [przycisk: I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 12,1 s): Na 3 semestrze studiów stacjonarnych pierwszego stopnia na kierunku Inżynieria farmaceutyczna (profil ogólnoakademicki, cykl kształcenia 2025/2026) koleżanka ma następujące zajęcia obowiązkowe: Biochemia ogólna i stosowana (wykład 30h, laboratorium 30h, 5 ECTS, egzamin), Chemia analityczna (wykład 15h, laboratorium 30h, 3 ECTS, zaliczenie), Chemia fizyczna (wykład 30h, ćwiczenia 30h, laboratorium 30h, 8 ECTS, egzamin), Chemia organiczna (wykład 30h, ćwiczenia 30h, laboratorium 30h, 8 ECTS, egzamin), Język obcy (ćwiczenia 30h, 2 ECTS, zaliczenie), Mikrobiologiczna czystość leków (wykład 15h, laboratorium 15h, 2 ECTS, zaliczenie), Statystyka i opracowanie wyników (wykład 15h, laboratorium 15h, 2 ECTS, zaliczenie). Łącznie 375 godzin i 30 ECTS. Program może się różnić dla innych roczników.
   - Karty: Program studiów: Inżynieria farmaceutyczna, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3
3. **Osoba pytająca:** a na 4 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 4. semestrze koleżanka z inżynierii farmaceutycznej (kierunek Inżynieria farmaceutyczna, studia pierwszego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 15,5 s): Na 4. semestrze studiów stacjonarnych pierwszego stopnia na kierunku Inżynieria farmaceutyczna (profil ogólnoakademicki, cykl kształcenia 2025/2026) koleżanka ma następujące zajęcia: Chemia farmaceutyczna (wykład 30h, 2 ECTS, zaliczenie), Farmakognozja (wykład 15h + laboratorium 15h, 2 ECTS, zaliczenie), Informacja naukowo-techniczna (laboratorium 2h, 0 ECTS, zaliczenie), Język obcy (ćwiczenia 30h, 3 ECTS, egzamin), Podstawy obliczeń inżynierskich (wykład 15h + ćwiczenia 15h, 2 ECTS, zaliczenie), Procesy mechaniczne w przemyśle farmaceutycznym (wykład 30h + ćwiczenia 15h + laboratorium 15h + projekt/seminarium 10h, 6 ECTS, egzamin), Przedmiot wybierany 4.1 (laboratorium 15h, 1 ECTS, zaliczenie), Przedmiot wybierany 4.2 (wykład 15h + laboratorium 15h, 2 ECTS, zaliczenie), Przedmiot wybierany 4.3 (wykład 15h + laboratorium 15h, 2 ECTS, zaliczenie), Przedmiot wybierany 4.4 (wykład 15h + lab…
   - Etapy: analiza 3,4 s, wyszukiwanie 0,5 s, weryfikacja 0,2 s, odpowiedz 11,5 s
   - Karty: Program studiów: Inżynieria farmaceutyczna, pierwszego stopnia, stacjonarne, 2025/2026, semestr 4

### R5-26 ✓ — inna osoba / inny kierunek: Inżynieria środków transportu — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 1 semestrze współlokator z inżynierii środków transportu?
   - **Asystent** (dopytanie, 3,1 s): Kierunek „Inżynieria środków transportu” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „II stopień, stacjonarne”
2. **Osoba pytająca:** [przycisk: II stopień, stacjonarne]
   - **Asystent** (odpowiedz, 13,7 s): Na 1 semestrze studiów drugiego stopnia, stacjonarnych na kierunku Inżynieria środków transportu (cykl kształcenia 2025/2026, Wydział Budowy Maszyn i Lotnictwa), współlokator ma następujące zajęcia obowiązkowe: 1) Bariery rozwoju cywilizacji (45 godz., 3 ECTS, zaliczenie), 2) Bezpieczeństwo systemów transportowych (30 godz., 2 ECTS, zaliczenie), 3) Etyka zawodowa inżyniera (30 godz., 2 ECTS, zaliczenie), 4) Język obcy (30 godz., 2 ECTS, zaliczenie), 5) Mechanika stosowana (30 godz., 3 ECTS, zaliczenie), 6) Metody matematyczne w transporcie (30 godz., 3 ECTS, zaliczenie), 7) Modelowanie procesów transportowych (60 godz., 4 ECTS, egzamin), 8) Niezawodność systemów transportowych (30 godz., 2 ECTS, zaliczenie), 9) Sterowanie i zarządzanie w systemach transportowych (60 godz., 4 ECTS, egzamin), 10) Systemy pomiarowe w transporcie (30 godz., 2 ECTS, zaliczenie), 11) Systemy teleinformatyczne …
   - Przyciski: „Diagnostyka i rzeczoznawstwo samochodowe”; „Ekoinżynieria środków transportu samochodowego”; „Środki techniczne w logistyce i spedycji”
   - Karty: Program studiów: Inżynieria środków transportu, drugiego stopnia, stacjonarne, 2025/2026, semestr 1
3. **Osoba pytająca:** a na 2 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 2. semestrze współlokator z inżynierii środków transportu (kierunek Inżynieria środków transportu, studia drugiego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 10,6 s): Na 2. semestrze studiów drugiego stopnia, stacjonarnych na kierunku Inżynieria środków transportu, współlokator ma następujące zajęcia wspólne dla wszystkich specjalności: 'Język obcy' (30 godzin, 2 ECTS, zaliczenie) oraz 'Technologie przewozów intermodalnych' (45 godzin, 3 ECTS, zaliczenie). Dodatkowo, w zależności od wybranej specjalności, ma przedmioty specjalnościowe, takie jak np. 'Badania drogowe i symulacyjne pojazdów samochodowych' (dla specjalności Diagnostyka i rzeczoznawstwo samochodowe), 'Badania emisji zanieczyszczeń i zużycia energii środków transportu' (dla specjalności Ekoinżynieria środków transportu samochodowego) lub 'Centra logistyczne' (dla specjalności Środki techniczne w logistyce i spedycji). Dokładny program zależy od wybranej specjalności, którą student może ustawić w systemie 'Twoje studia'.
   - Przyciski: „Diagnostyka i rzeczoznawstwo samochodowe”; „Ekoinżynieria środków transportu samochodowego”; „Środki techniczne w logistyce i spedycji”
   - Karty: Program studiów: Inżynieria środków transportu, drugiego stopnia, stacjonarne, 2025/2026, semestr 2

### R5-27 ✓ — inna osoba / inny kierunek: Energetyka — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 4 semestrze brat z energetyki?
   - **Asystent** (dopytanie, 1,8 s): Kierunek „Energetyka” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „II stopień, stacjonarne”
2. **Osoba pytająca:** [przycisk: I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 11,2 s): Na 4 semestrze kierunku Energetyka (studia pierwszego stopnia, stacjonarne) brat ma następujące zajęcia obowiązkowe: Elektroenergetyka (wykład, ćwiczenia, laboratorium, 75 godz., 5 ECTS, egzamin), Instalacje elektryczne (wykład, projekt/seminarium, 60 godz., 4 ECTS, zaliczenie), Język obcy (ćwiczenia, 30 godz., 2 ECTS, zaliczenie), Ogrzewnictwo (wykład, projekt/seminarium, 60 godz., 5 ECTS, egzamin), Podstawy automatyki (wykład, ćwiczenia, laboratorium, 75 godz., 5 ECTS, egzamin), Pomiary wielkości fizycznych w energetyce (wykład, laboratorium, 30 godz., 3 ECTS, zaliczenie), Wentylacja i klimatyzacja (wykład, laboratorium, projekt/seminarium, 60 godz., 4 ECTS, zaliczenie), Wodociągi i systemy zaopatrzenia w wodę (wykład, projekt/seminarium, 45 godz., 2 ECTS, zaliczenie). Łącznie 435 godzin i 30 ECTS. Program może się różnić dla innych roczników.
   - Karty: Program studiów: Energetyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 4
3. **Osoba pytająca:** a na 5 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 5. semestrze brat z energetyki (kierunek Energetyka, studia pierwszego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 10,9 s): Na 5. semestrze kierunku Energetyka (studia pierwszego stopnia, stacjonarne) brat ma następujące zajęcia obowiązkowe: 1) Budownictwo wodne w energetyce (60 godz., 5 ECTS, zaliczenie), 2) Ciepłownictwo (45 godz., 4 ECTS, egzamin), 3) Energetyka jądrowa (60 godz., 4 ECTS, zaliczenie), 4) Język obcy (30 godz., 2 ECTS, zaliczenie), 5) Moduł wybieralny 4 (40 godz., 4 ECTS, zaliczenie), 6) Ochrona powietrza (40 godz., 3 ECTS, zaliczenie), 7) Odpady i substancje niebezpieczne (30 godz., 2 ECTS, zaliczenie), 8) Pompy ciepła i energia geotermalna (75 godz., 5 ECTS, egzamin), 9) Sieci i instalacje gazowe (45 godz., 3 ECTS, zaliczenie). Łącznie 425 godzin i 32 ECTS. Program może się różnić dla innych roczników.
   - Karty: Program studiów: Energetyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5

### R5-28 ✓ — inna osoba / inny kierunek: Nowoczesne materiały lotnicze — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 2 semestrze znajoma z nowoczesnych materiałów lotniczych?
   - **Asystent** (dopytanie, 4,1 s): Kierunek „Nowoczesne materiały lotnicze” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „II stopień, stacjonarne”
2. **Osoba pytająca:** [przycisk: I stopień, stacjonarne]
   - **Asystent** (odpowiedz, 13,3 s): Na 2 semestrze kierunku Nowoczesne materiały lotnicze (studia pierwszego stopnia, stacjonarne) w cyklu kształcenia 2026/2027 na Wydziale Budowy Maszyn i Lotnictwa Politechniki Rzeszowskiej obowiązują następujące przedmioty: 1) Badania właściwości mechanicznych materiałów inżynierskich (45 godz., 3 ECTS, zaliczenie), 2) Chemia fizyczna (45 godz., 4 ECTS, egzamin), 3) Fizyka ciała stałego (60 godz., 5 ECTS, egzamin), 4) Matematyka 2 (60 godz., 5 ECTS, egzamin), 5) Mechanika ogólna (30 godz., 2 ECTS, zaliczenie), 6) Nauka o materiałach 1 (45 godz., 3 ECTS, zaliczenie), 7) Podstawy elektrotechniki i elektroniki (45 godz., 3 ECTS, zaliczenie), 8) Wybrane elementy programowania (45 godz., 3 ECTS, zaliczenie), 9) Wychowanie fizyczne 2 (30 godz., 0 ECTS, zaliczenie), 10) Zarys techniki lotniczej (15 godz., 2 ECTS, zaliczenie). Łącznie 420 godzin i 30 ECTS. Dla innych roczników program może się r…
   - Karty: Program studiów: Nowoczesne materiały lotnicze, pierwszego stopnia, stacjonarne, 2026/2027, semestr 2
3. **Osoba pytająca:** a na 3 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 3. semestrze znajoma z nowoczesnych materiałów lotniczych (kierunek Nowoczesne materiały lotnicze, studia pierwszego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 14,4 s): Na 3. semestrze kierunku Nowoczesne materiały lotnicze (studia pierwszego stopnia, stacjonarne) w cyklu kształcenia 2026/2027 obowiązują następujące przedmioty: Badania mikroskopowe (4 ECTS, egzamin), Język obcy (2 ECTS, zaliczenie), Konstrukcja silników lotniczych (2 ECTS, zaliczenie), Krystalizacja materiałów inżynierskich (4 ECTS, zaliczenie), Metody analizy składu chemicznego materiałów (2 ECTS, zaliczenie), Nauka o materiałach 2 (5 ECTS, egzamin), Projektowanie inżynierskie (3 ECTS, zaliczenie), Rentgenografia strukturalna i metody analizy składu fazowego (2 ECTS, zaliczenie), Wytrzymałość materiałów (3 ECTS, zaliczenie), Zarządzanie jakością w badaniach i produkcji lotniczej (3 ECTS, zaliczenie). Łącznie 30 ECTS i 420 godzin zajęć. Program może się różnić dla innych roczników.
   - Karty: Program studiów: Nowoczesne materiały lotnicze, pierwszego stopnia, stacjonarne, 2026/2027, semestr 3

### R5-29 ✓ — inna osoba / inny kierunek: Inżynieria wzornictwa przemysłowego — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma na 1 semestrze kolega z inżynierii wzornictwa przemysłowego?
   - **Asystent** (dopytanie, 3,0 s): Kierunek „Inżynieria wzornictwa przemysłowego” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Pytanie dotyczy innej osoby albo innego kierunku niż w Twoim profilu USOS, więc nie przyjmuję stopnia ani formy studiów z profilu. Wybierz, o który wariant chodzi:
   - Przyciski: „I stopień, stacjonarne”; „II stopień, stacjonarne”
2. **Osoba pytająca:** [przycisk: II stopień, stacjonarne]
   - **Asystent** (odpowiedz, 15,2 s): Na pierwszym semestrze studiów drugiego stopnia, stacjonarnych na kierunku Inżynieria wzornictwa przemysłowego (cykl kształcenia 2026/2027, Wydział Budowy Maszyn i Lotnictwa), obowiązują następujące przedmioty: 1) Design thinking (wykład i projekt/seminarium, 45 godz., 3 ECTS, zaliczenie), 2) Język obcy (ćwiczenia, 30 godz., 2 ECTS, zaliczenie), 3) Modelowanie geometrii powierzchni przedmiotów użytkowych (wykład i laboratorium, 60 godz., 5 ECTS, egzamin), 4) Odlewnictwo artystyczne (wykład i laboratorium, 45 godz., 3 ECTS, zaliczenie), 5) Projektowanie graficzne w twórczości cyfrowej (wykład i projekt/seminarium, 60 godz., 4 ECTS, zaliczenie), 6) Przedmiot wybieralny 1 (do wyboru: Rekonstrukcja obiektów artystycznych i technicznych lub Nowoczesne technologie w rekonstrukcji zabytków i sztuki, wykład i laboratorium, 45 godz., 3 ECTS, zaliczenie), 7) Społeczne i prawne uwarunkowania twórcz…
   - Etapy: analiza 2,8 s, wyszukiwanie 1,1 s, weryfikacja 0,2 s, odpowiedz 11,2 s
   - Karty: Program studiów: Inżynieria wzornictwa przemysłowego, drugiego stopnia, stacjonarne, 2026/2027, semestr 1
3. **Osoba pytająca:** a na 2 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 2. semestrze kolega z inżynierii wzornictwa przemysłowego (kierunek Inżynieria wzornictwa przemysłowego, studia drugiego stopnia, stacjonarne)?”
   - **Asystent** (odpowiedz, 18,0 s): Na 2. semestrze studiów drugiego stopnia, stacjonarnych na kierunku Inżynieria wzornictwa przemysłowego (profil ogólnoakademicki, cykl kształcenia 2026/2027) na Wydziale Budowy Maszyn i Lotnictwa Politechniki Rzeszowskiej, kolega ma następujące zajęcia obowiązkowe: 1. Design i ochrona pracy projektowej (30 godz. wykładu, 3 ECTS, zaliczenie), 2. Język obcy (30 godz. ćwiczeń, 2 ECTS, zaliczenie), 3. Modelowanie 3D-CAD obiektów artystycznych (60 godz. - 15 wykładu, 45 laboratorium, 4 ECTS, zaliczenie), 4. Modelowanie i analiza SGP w projektowaniu wyrobów (30 godz. laboratorium, 2 ECTS, zaliczenie), 5. Podstawy mechatroniki (60 godz. - 30 wykładu, 30 laboratorium, 4 ECTS, zaliczenie), 6. Projektowanie i sztuka współczesna (45 godz. - 15 wykładu, 30 laboratorium, 3 ECTS, zaliczenie), 7. Projektowanie wnętrz i elementów wyposażenia (60 godz. - 30 wykładu, 30 projektu/seminarium, 4 ECTS, zalicz…
   - Etapy: analiza 3,6 s, wyszukiwanie 1,3 s, weryfikacja 0,2 s, odpowiedz 12,9 s
   - Karty: Program studiów: Inżynieria wzornictwa przemysłowego, drugiego stopnia, stacjonarne, 2026/2027, semestr 2

### R5-30 ✓ — inna osoba / inny kierunek: Informatyka — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie zajęcia ma w tym semestrze kolega z informatyki I stopnia?
   - **Asystent** (dopytanie, 1,8 s): Na którym semestrze jest ta osoba? Kierunek „Informatyka” (I stopień, stacjonarne) ma 7 semestrów, a każdy ma inny plan zajęć.
   - Przyciski: „1. semestr”; „2. semestr”; „3. semestr”; „4. semestr”; „5. semestr”; „6. semestr”; „7. semestr”
2. **Osoba pytająca:** [przycisk: 5. semestr]
   - **Asystent** (odpowiedz, 9,5 s): Na podstawie dostępnych danych z programu studiów dla kierunku Informatyka I stopnia, stacjonarne, profil ogólnoakademicki, cykl kształcenia 2024/2025, Wydział Elektrotechniki i Informatyki, można określić przedmioty obowiązujące na 5. semestrze. Są to przedmioty wspólne dla wszystkich specjalności: 'Język obcy' (30 godz., 2 ECTS), 'Praktyka' (0 godz., 5 ECTS), 'Przedmiot humanistyczny' (30 godz., 2 ECTS). Dodatkowo, w zależności od wybranej specjalności, kolega będzie miał przedmioty specjalnościowe, które różnią się w zależności od wybranego bloku (np. TT, Z, AA, AI). Aby poznać dokładny plan zajęć, należy sprawdzić wybraną specjalność w systemie uczelni.
   - Przyciski: „Informatyka w przedsiębiorstwie”; „Inżynieria systemów informatycznych”; „Inżynieria systemów złożonych”; „Sztuczna inteligencja”; „Studia niestacjonarne”
   - Karty: Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5
3. **Osoba pytająca:** a na 6 semestrze?
   - Pytanie rozumiane jako: „Jakie zajęcia ma na 6. semestrze kolega z informatyki I stopnia?”
   - **Asystent** (odpowiedz, 6,0 s): Kierunek Informatyka, studia pierwszego stopnia, stacjonarne, cykl kształcenia 2024/2025 (Wydział Elektrotechniki i Informatyki): na 6. semestrze w planie są „Język obcy”, „Seminarium dyplomowe”. Pozostałe przedmioty zależą od specjalności. Pełna lista z godzinami, punktami ECTS i formą zaliczenia jest w tabeli „Program studiów” poniżej.
   - Przyciski: „Informatyka w przedsiębiorstwie”; „Inżynieria systemów informatycznych”; „Inżynieria systemów złożonych”; „Sztuczna inteligencja”; „Studia niestacjonarne”
   - Karty: Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 6

### R6-01 ✓ — Informatyka: lista semestru bez specjalności → wybór specjalności

Profil USOS: Informatyka, I st., WEiI, rocznik 2024/2025.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 10,2 s): Aby sprawdzić swoje zajęcia w semestrze 5 na kierunku Informatyka, studia pierwszego stopnia, stacjonarne, Wydział Elektrotechniki i Informatyki, cykl kształcenia 2024/2025, należy zalogować się do systemu USOS lub sprawdzić plan studiów na stronie wydziału. W semestrze 5 obowiązują przedmioty wspólne: 'Język obcy' (30 godz., 2 ECTS), 'Praktyka' (0 godz., 5 ECTS), 'Przedmiot humanistyczny' (30 godz., 2 ECTS). Dodatkowo, w zależności od wybranej specjalności, obowiązują przedmioty specjalnościowe, takie jak 'Cyberbezpieczeństwo', 'Sieci komputerowe II' czy 'Systemy bazodanowe klasy enterprise I'. Dokładny plan zajęć jest dostępny w systemie USOS lub na stronie wydziału.
   - Przyciski: „Informatyka w przedsiębiorstwie”; „Inżynieria systemów informatycznych”; „Inżynieria systemów złożonych”; „Sztuczna inteligencja”
   - Karty: Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5
2. **Osoba pytająca:** [przycisk: Informatyka w przedsiębiorstwie]
   - **Asystent** (odpowiedz, 14,0 s): W semestrze 5 na specjalności Informatyka w przedsiębiorstwie masz następujące zajęcia: 1. Cyberbezpieczeństwo (wykład 30h, laboratorium 15h, projekt/seminarium 15h, 5 ECTS, egzamin), 2. Interakcja człowiek-komputer (wykład 25h, laboratorium 15h, 3 ECTS, zaliczenie), 3. Język obcy (ćwiczenia 30h, 2 ECTS, zaliczenie), 4. Moduł 1 wybierany (TT) (wykład 25h, laboratorium 15h, 3 ECTS, zaliczenie), 5. Praktyka (0h, 5 ECTS, zaliczenie), 6. Przedmiot humanistyczny (wykład 30h, 2 ECTS, zaliczenie), 7. Sieci komputerowe II (wykład 25h, laboratorium 30h, 4 ECTS, zaliczenie), 8. Systemy mobilne i satelitarne (wykład 25h, laboratorium 30h, 4 ECTS, egzamin), 9. Zarządzanie projektami (wykład 15h, laboratorium 15h, 2 ECTS, zaliczenie). Łącznie 340 godzin i 30 ECTS.
   - Karty: Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5

### R6-02 ✓ — Lotnictwo i kosmonautyka: lista semestru bez specjalności → wybór specjalności

Profil USOS: Lotnictwo i kosmonautyka, I st., WBMiL, rocznik 2023/2024.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 7,7 s): Aby sprawdzić swoje zajęcia w bieżącym semestrze (7. semestr, kierunek Lotnictwo i kosmonautyka, studia pierwszego stopnia, stacjonarne), należy zalogować się do systemu USOS lub sprawdzić plan zajęć na stronie wydziału. Dane z programu studiów wskazują, że w 7. semestrze obowiązują przedmioty zależne od wybranej specjalności. Jeśli nie wybrałeś/wybrałaś jeszcze specjalności, możesz to zrobić w systemie USOS. Przedmioty wspólne dla wszystkich specjalności w tym semestrze nie są wymienione, więc należy sprawdzić szczegóły dla swojej specjalności. Pamiętaj, że plan studiów jest udostępniany na stronie wydziału zgodnie z przepisami uczelni.
   - Przyciski: „Awionika”; „Pilotaż”; „Samoloty”; „Silniki lotnicze”; „Zarządzanie ruchem lotniczym”
   - Karty: Program studiów: Lotnictwo i kosmonautyka, pierwszego stopnia, stacjonarne, 2023/2024, semestr 7
2. **Osoba pytająca:** [przycisk: Awionika]
   - **Asystent** (odpowiedz, 11,2 s): W semestrze 7 na specjalności Awionika (kierunek Lotnictwo i kosmonautyka, studia I stopnia, stacjonarne) masz następujące zajęcia obowiązkowe: 1. Eksploatacja statków latających (15 godz., 2 ECTS, zaliczenie), 2. Instalacje pokładowe 2 (90 godz., 6 ECTS, egzamin), 3. Lotnicze układy pomiarowe (45 godz., 3 ECTS, zaliczenie), 4. Niezawodność i diagnostyka urządzeń awioniki (30 godz., 5 ECTS, zaliczenie), 5. Prawo i przepisy lotnicze (30 godz., 3 ECTS, zaliczenie), 6. Technika eksperymentu (30 godz., 2 ECTS, zaliczenie), 7. Technika symulacji lotu (45 godz., 5 ECTS, zaliczenie), 8. Wybrane zagadnienia MTO (60 godz., 4 ECTS, zaliczenie). Łącznie 345 godzin i 30 ECTS. Szczegółowy harmonogram zajęć (dni, godziny) jest dostępny w systemie USOS lub na stronie wydziału.
   - Karty: Program studiów: Lotnictwo i kosmonautyka, pierwszego stopnia, stacjonarne, 2023/2024, semestr 7

### R6-03 ✓ — Mechanika i budowa maszyn: lista semestru bez specjalności → wybór specjalności

Profil USOS: Mechanika i budowa maszyn, I st., WBMiL, rocznik 2024/2025.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 17,3 s): W semestrze 5 studiów na kierunku Mechanika i budowa maszyn, studia pierwszego stopnia, stacjonarne, Wydział Budowy Maszyn i Lotnictwa, cykl kształcenia 2024/2025, masz następujące zajęcia: 'Język obcy' (30 godz., 2 ECTS, zaliczenie), 'Mechanika płynów' (60 godz., 3 ECTS, zaliczenie), 'Napęd i sterowanie maszyn' (45 godz., 3 ECTS, zaliczenie), 'Obróbka skrawaniem i narzędzia' (60 godz., 4 ECTS, egzamin), 'Podstawy automatyki i robotyki' (75 godz., 4 ECTS, zaliczenie), 'Podstawy konstrukcji maszyn 2' (60 godz., 5 ECTS, egzamin), 'Podstawy technologii maszyn' (45 godz., 2 ECTS, zaliczenie), 'Praktyka kierunkowa' (0 godz., 5 ECTS, zaliczenie), 'Przeróbka plastyczna' (45 godz., 2 ECTS, zaliczenie). Łączna liczba punktów ECTS wynosi 33, co jest zgodne z wymogami regulaminu studiów (§ 29 ust. 4) [4].
   - Etapy: analiza 0,4 s, wyszukiwanie 1,1 s, weryfikacja 0,1 s, odpowiedz 15,8 s
   - Przyciski: „Inżynieria napędów pojazdów samochodowych”; „Inżynieria odlewnictwa”; „Inżynieria odnawialnych źródeł energii”; „Inżynieria pojazdów samochodowych”; „Inżynieria spawalnictwa”; „Komputerowo wspomagane wytwarzanie”; „Napędy mechaniczne”; „Programowanie i automatyzacja obróbki”
   - Karty: Program studiów: Mechanika i budowa maszyn, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5
2. **Osoba pytająca:** [przycisk: Inżynieria napędów pojazdów samochodowych]
   - **Asystent** (odpowiedz, 12,4 s): W semestrze 5 na specjalności Inżynieria napędów pojazdów samochodowych masz następujące zajęcia: Język obcy (30 godz., 2 ECTS, zaliczenie), Mechanika płynów (60 godz., 3 ECTS, zaliczenie), Napęd i sterowanie maszyn (45 godz., 3 ECTS, zaliczenie), Obróbka skrawaniem i narzędzia (60 godz., 4 ECTS, egzamin), Podstawy automatyki i robotyki (75 godz., 4 ECTS, zaliczenie), Podstawy konstrukcji maszyn 2 (60 godz., 5 ECTS, egzamin), Podstawy technologii maszyn (45 godz., 2 ECTS, zaliczenie), Praktyka kierunkowa (0 godz., 5 ECTS, zaliczenie), Przeróbka plastyczna (45 godz., 2 ECTS, zaliczenie). Łącznie 420 godzin i 30 ECTS.
   - Karty: Program studiów: Mechanika i budowa maszyn, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5

### R6-04 ✓ — Zarządzanie: lista semestru bez specjalności → wybór specjalności

Profil USOS: Zarządzanie, I st., WZ, rocznik 2024/2025.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 11,7 s): W semestrze 5 studiów pierwszego stopnia na kierunku Zarządzanie (profil ogólnoakademicki, cykl kształcenia 2024/2025) masz następujące zajęcia wspólne dla wszystkich specjalności: 'Analiza ekonomiczno-finansowa' (wykład i ćwiczenia, 45 godz., 3 ECTS, egzamin), 'Finanse przedsiębiorstw' (wykład i ćwiczenia, 45 godz., 2 ECTS, zaliczenie), 'Język obcy' (ćwiczenia, 30 godz., 3 ECTS, egzamin), 'Podstawy ubezpieczeń' (wykład i ćwiczenia, 30 godz., 2 ECTS, zaliczenie), 'Praktyka zawodowa' (0 godz., 3 ECTS, zaliczenie), 'Prognozowanie i symulacje' (wykład i laboratorium, 45 godz., 3 ECTS, zaliczenie), 'Seminarium I' (projekt/seminarium, 30 godz., 2 ECTS, zaliczenie). Dodatkowo, w zależności od wybranej specjalności, masz przedmioty specjalnościowe, takie jak np. 'Analiza danych w e-commerce i handlu międzynarodowym' (dla specjalności BT 2), 'Digital marketing' (dla specjalności BT 3), 'Fundusze…
   - Przyciski: „E-commerce i handel międzynarodowy”; „Kierownik projektu”; „Nowoczesny marketing”; „Zarządzanie finansami”; „Zrównoważone zarządzanie organizacją”
   - Karty: Program studiów: Zarządzanie, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5
2. **Osoba pytająca:** [przycisk: E-commerce i handel międzynarodowy]
   - **Asystent** (odpowiedz, 15,1 s): W semestrze 5 na specjalności E-commerce i handel międzynarodowy masz następujące zajęcia: 'Analiza danych w e-commerce i handlu międzynarodowym' (wykład i laboratorium, 45 godz., 3 ECTS, egzamin), 'Analiza ekonomiczno-finansowa' (wykład i ćwiczenia, 45 godz., 3 ECTS, egzamin), 'Business coaching' (ćwiczenia, 30 godz., 2 ECTS, zaliczenie), 'Finanse przedsiębiorstw' (wykład i ćwiczenia, 45 godz., 2 ECTS, zaliczenie), 'Język obcy' (ćwiczenia, 30 godz., 3 ECTS, egzamin), 'Logistyka w handlu elektronicznym' (wykład i laboratorium, 45 godz., 3 ECTS, zaliczenie), 'Podstawy ubezpieczeń' (wykład i ćwiczenia, 30 godz., 2 ECTS, zaliczenie), 'Prawne aspekty w handlu międzynarodowym' (wykład i ćwiczenia, 30 godz., 2 ECTS, zaliczenie), 'Prognozowanie i symulacje' (wykład i laboratorium, 45 godz., 3 ECTS, zaliczenie), 'Seminarium I' (projekt/seminarium, 30 godz., 2 ECTS, zaliczenie), 'Zrównoważone zar…
   - Etapy: analiza 3,0 s, wyszukiwanie 1,1 s, weryfikacja 0,1 s, odpowiedz 10,9 s
   - Karty: Program studiów: Zarządzanie, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5

### R6-05 ✓ — Technologia chemiczna: lista semestru bez specjalności → wybór specjalności

Profil USOS: Technologia chemiczna, I st., WCh, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 9,6 s): W semestrze 3 studiów na kierunku Technologia chemiczna, studia pierwszego stopnia, stacjonarne, Wydział Chemiczny, cykl kształcenia 2025/2026, masz następujące zajęcia: Chemia analityczna (wykład 30h, ćwiczenia 15h, laboratorium 45h, 7 ECTS, egzamin), Chemia fizyczna (wykład 30h, ćwiczenia 30h, laboratorium 15h, 7 ECTS, egzamin), Chemia ogólna i nieorganiczna (laboratorium 45h, 2 ECTS, zaliczenie), Chemia organiczna (wykład 30h, ćwiczenia 30h, laboratorium 15h, 7 ECTS, egzamin), Język obcy (ćwiczenia 30h, 2 ECTS, zaliczenie), Materiałoznawstwo chemiczne i korozja (wykład 15h, laboratorium 30h, 3 ECTS, zaliczenie), Statystyka i opracowanie wyników (wykład 15h, laboratorium 15h, 2 ECTS, zaliczenie.
   - Przyciski: „Analiza chemiczna w przemyśle i środowisku”; „Inżynieria chemiczna i bioprocesowa”; „Technologia organiczna i tworzywa sztuczne”
   - Karty: Program studiów: Technologia chemiczna, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3
2. **Osoba pytająca:** [przycisk: Analiza chemiczna w przemyśle i środowisku]
   - **Asystent** (odpowiedz, 9,6 s): W semestrze 3 na specjalności Analiza chemiczna w przemyśle i środowisku masz następujące zajęcia: Chemia analityczna (wykład, ćwiczenia, laboratorium), Chemia fizyczna (wykład, ćwiczenia, laboratorium), Chemia ogólna i nieorganiczna (laboratorium), Chemia organiczna (wykład, ćwiczenia, laboratorium), Język obcy (ćwiczenia), Materiałoznawstwo chemiczne i korozja (wykład, laboratorium), Statystyka i opracowanie wyników (wykład, laboratorium). Łącznie 390 godzin i 30 ECTS.
   - Karty: Program studiów: Technologia chemiczna, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3

### R6-06 ✓ — Biotechnologia: lista semestru bez specjalności → wybór specjalności

Profil USOS: Biotechnologia, I st., WCh, rocznik 2024/2025.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 21,3 s): W semestrze 5 studiów pierwszego stopnia na kierunku Biotechnologia (profil ogólnoakademicki, Wydział Chemiczny) masz następujące zajęcia wspólne dla wszystkich specjalności: 1) Analiza instrumentalna (wykład 30h, laboratorium 45h, 5 ECTS, zaliczenie), 2) Biologia molekularna (wykład 30h, laboratorium 30h, 5 ECTS, egzamin), 3) Inżynieria bioprocesowa (wykład 30h, ćwiczenia 15h, 3 ECTS, zaliczenie), 4) Język obcy (ćwiczenia 30h, 2 ECTS, zaliczenie), 5) Techniki immunologiczne w biotechnologii (wykład 30h, laboratorium 30h, 4 ECTS, zaliczenie). Dodatkowo, w zależności od wybranej specjalności, masz przedmioty specjalnościowe (np. dla Biochemii stosowanej: Biochemia i fizjologia roślin, Chemia kosmetyków, Metody analizy w biochemii, Modelowanie biomolekularne; dla Oczyszczania i analizy produktów biotechnologicznych: Biokataliza, Biotechnologia ochrony środowiska, Biotechnologia roślin, Kom…
   - Etapy: analiza 0,5 s, wyszukiwanie 1,0 s, weryfikacja 0,1 s, odpowiedz 19,7 s
   - Przyciski: „Biochemia stosowana”; „Oczyszczanie i analiza produktów biotechnologicznych”
   - Karty: Program studiów: Biotechnologia, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5
2. **Osoba pytająca:** [przycisk: Biochemia stosowana]
   - **Asystent** (odpowiedz, 12,3 s): W semestrze 5 na specjalności Biochemia stosowana masz następujące zajęcia: Analiza instrumentalna (wykład 30h, laboratorium 45h, 5 ECTS, zaliczenie), Biochemia i fizjologia roślin (wykład 15h, laboratorium 15h, 2 ECTS, zaliczenie), Biologia molekularna (wykład 30h, laboratorium 30h, 5 ECTS, egzamin), Chemia kosmetyków (wykład 15h, laboratorium 15h, 2 ECTS, zaliczenie), Inżynieria bioprocesowa (wykład 30h, ćwiczenia 15h, 3 ECTS, zaliczenie), Język obcy (ćwiczenia 30h, 2 ECTS, zaliczenie), Metody analizy w biochemii (wykład 15h, laboratorium 15h, 3 ECTS, egzamin), Modelowanie biomolekularne (wykład 15h, laboratorium 15h, projekt/seminarium 15h, 4 ECTS, zaliczenie), Techniki immunologiczne w biotechnologii (wykład 30h, laboratorium 30h, 4 ECTS, zaliczenie). Łącznie 405 godzin i 30 ECTS.
   - Karty: Program studiów: Biotechnologia, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5

### R6-07 ✓ — Elektrotechnika: lista semestru bez specjalności → wybór specjalności

Profil USOS: Elektrotechnika, I st., WEiI, rocznik 2023/2024.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 10,0 s): W 7. semestrze studiów na kierunku Elektrotechnika, studia pierwszego stopnia, stacjonarne, masz następujące zajęcia: 'Praca dyplomowa' (10 ECTS, zaliczenie), 'Seminarium dyplomowe' (2 ECTS, zaliczenie), 'Technika mikroprocesorowa' (4 ECTS, zaliczenie), 'Wykład monograficzny' (2 ECTS, zaliczenie). Dodatkowo, w zależności od wybranej specjalności, masz przedmioty specjalnościowe, takie jak: dla specjalności D - 'Awaryjność i diagnostyka układów elektromaszynowych', 'Modelowanie i symulacja w systemie Matlab', 'Programowanie sterowników PLC'; dla specjalności EN - 'Eksploatacja instalacji energetycznych', 'Gospodarka energetyczna', 'Systemy Smart Grid', 'Układy i urządzenia potrzeb własnych elektrowni'; dla specjalności P - 'Gospodarka i zarządzanie w elektroenergetyce', 'Ochrona przepięciowa', 'Technika cyfrowa'. Aby poznać dokładny plan zajęć, sprawdź swoje konto w systemie USOS lub skon…
   - Przyciski: „Elektroenergetyka”; „Napędy elektryczne w energetyce, motoryzacji i lotnictwie”; „Przetwarzanie i użytkowanie energii elektrycznej”
   - Karty: Program studiów: Elektrotechnika, pierwszego stopnia, stacjonarne, 2023/2024, semestr 7
2. **Osoba pytająca:** [przycisk: Elektroenergetyka]
   - **Asystent** (odpowiedz, 12,5 s): W 7. semestrze studiów na specjalności Elektroenergetyka masz następujące zajęcia: 1) Eksploatacja instalacji energetycznych (wykład 30h, projekt/seminarium 15h, 3 ECTS), 2) Gospodarka energetyczna (wykład 25h, projekt/seminarium 25h, 3 ECTS), 3) Praca dyplomowa (0h, 10 ECTS), 4) Seminarium dyplomowe (ćwiczenia 15h, 2 ECTS), 5) Systemy Smart Grid (wykład 30h, projekt/seminarium 15h, 3 ECTS), 6) Technika mikroprocesorowa (wykład 30h, laboratorium 30h, 4 ECTS), 7) Układy i urządzenia potrzeb własnych elektrowni (wykład 30h, laboratorium 15h, 3 ECTS), 8) Wykład monograficzny (wykład 30h, 2 ECTS). Łącznie 290 godzin i 30 ECTS. Szczegóły znajdziesz w planie studiów na stronie wydziału.
   - Karty: Program studiów: Elektrotechnika, pierwszego stopnia, stacjonarne, 2023/2024, semestr 7

### R6-08 ✓ — Logistyka: lista semestru bez specjalności → wybór specjalności

Profil USOS: Logistyka, I st., WZ, rocznik 2024/2025.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 8,7 s): W semestrze 5 studiów na kierunku Logistyka, studia pierwszego stopnia, stacjonarne, Wydział Zarządzania, masz następujące zajęcia: 'Język obcy' (30 godz., 2 ECTS, zaliczenie), 'Praktyka zawodowa' (0 godz., 4 ECTS, zaliczenie), 'Projektowanie procesów II' (45 godz., 3 ECTS, egzamin), 'Proseminarium' (15 godz., 1 ECTS, zaliczenie). Dodatkowo, w zależności od wybranej specjalności, masz przedmioty specjalnościowe, takie jak np. 'Geografia gospodarcza', 'Infrastruktura transportu', 'Optymalizacja procesów transportowych' (dla specjalności BT 1), 'Infrastruktura transportu lotniczego', 'Koszty logistyczne w transporcie lotniczym' (dla specjalności BT 3), 'Opakowalnictwo', 'Optymalizacja procesów logistycznych' (dla specjalności BT 2). Aby poznać dokładny plan zajęć, sprawdź karty zajęć na stronie wydziału lub w systemie USOS.
   - Przyciski: „Obsługa portów lotniczych”; „Systemy transportowe”; „Zarządzanie procesami logistycznymi”
   - Karty: Program studiów: Logistyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5
2. **Osoba pytająca:** [przycisk: Obsługa portów lotniczych]
   - **Asystent** (odpowiedz, 13,3 s): W semestrze 5 na specjalności Obsługa portów lotniczych masz następujące zajęcia: 1) Infrastruktura transportu lotniczego (wykład i ćwiczenia, 45 godz., 4 ECTS), 2) Język obcy (ćwiczenia, 30 godz., 2 ECTS), 3) Koszty logistyczne w transporcie lotniczym (wykład i ćwiczenia, 30 godz., 2 ECTS), 4) Organizacja obsługi w portach i terminalach (wykład, ćwiczenia, projekt/seminarium, 75 godz., 5 ECTS), 5) Podróżni w portach i terminalach (wykład i ćwiczenia, 45 godz., 4 ECTS), 6) Praktyka zawodowa (4 ECTS, bez godzin), 7) Prawo i przepisy lotnicze (wykład, 30 godz., 2 ECTS), 8) Projektowanie procesów II (wykład i projekt/seminarium, 45 godz., 3 ECTS), 9) Proseminarium (ćwiczenia, 15 godz., 1 ECTS), 10) Wyposażenie pokładowe (wykład, ćwiczenia, projekt/seminarium, 45 godz., 3 ECTS). Łącznie 360 godzin i 30 ECTS. Informacje te wynikają bezpośrednio z planu studiów dla Twojego kierunku i semestru.
   - Karty: Program studiów: Logistyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5

### R6-09 ✓ — Bezpieczeństwo wewnętrzne: lista semestru bez specjalności → wybór specjalności

Profil USOS: Bezpieczeństwo wewnętrzne, II st., WZ, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 10,3 s): W semestrze 3 studiów drugiego stopnia na kierunku Bezpieczeństwo wewnętrzne (profil praktyczny, cykl kształcenia 2025/2026) masz następujące zajęcia wspólne dla wszystkich specjalności: 1) Język obcy specjalistyczny III (30 godz., 2 ECTS, zaliczenie), 2) Kierowanie i dowodzenie w organizacji zhierarchizowanej (45 godz., 4 ECTS, egzamin), 3) Prawo pracy (30 godz., 3 ECTS, zaliczenie), 4) Seminarium dyplomowe I (15 godz., 1 ECTS, zaliczenie), 5) Stany nadzwyczajne (30 godz., 2 ECTS, zaliczenie), 6) Wykład monograficzny (15 godz., 1 ECTS, zaliczenie). Dodatkowo, w zależności od wybranej specjalności, masz przedmioty specjalnościowe (np. dla SK 2: Badania i dokumentowanie kryminalistyczne, Czynności procesowe w postępowaniu przygotowawczym itd.; dla SK 1: Badanie wypadków lotniczych, Instytucje nadzoru lotniczego itd.; dla SK 3: Bezpieczeństwo i wiarygodność informacji, Bezpieczeństwo infor…
   - Przyciski: „Bezpieczeństwo informacyjne”; „Bezpieczeństwo lotnicze”; „Kryminologia i kryminalistyka”
   - Karty: Program studiów: Bezpieczeństwo wewnętrzne, drugiego stopnia, stacjonarne, 2025/2026, semestr 3
2. **Osoba pytająca:** [przycisk: Bezpieczeństwo informacyjne]
   - **Asystent** (odpowiedz, 15,7 s): W semestrze 3 na specjalności Bezpieczeństwo informacyjne (kierunek Bezpieczeństwo wewnętrzne, studia II stopnia, stacjonarne) masz następujące zajęcia: 1. Bezpieczeństwo i wiarygodność informacji (wykład i ćwiczenia, 30 godz., 4 ECTS, egzamin), 2. Bezpieczeństwo informacji w systemach informatycznych (wykład i laboratorium, 30 godz., 2 ECTS, zaliczenie), 3. Język obcy specjalistyczny III (ćwiczenia, 30 godz., 2 ECTS, zaliczenie), 4. Kierowanie i dowodzenie w organizacji zhierarchizowanej (wykład i ćwiczenia, 45 godz., 4 ECTS, egzamin), 5. Prawne aspekty informacji publicznej (wykład, 15 godz., 2 ECTS, zaliczenie), 6. Prawo pracy (wykład, 30 godz., 3 ECTS, zaliczenie), 7. Przestępczość przeciwko ochronie informacji (wykład i ćwiczenia, 30 godz., 2 ECTS, zaliczenie), 8. Seminarium dyplomowe I (ćwiczenia, 15 godz., 1 ECTS, zaliczenie), 9. Stany nadzwyczajne (wykład i ćwiczenia, 30 godz., 2…
   - Etapy: analiza 2,5 s, wyszukiwanie 1,2 s, weryfikacja 0,1 s, odpowiedz 11,9 s
   - Karty: Program studiów: Bezpieczeństwo wewnętrzne, drugiego stopnia, stacjonarne, 2025/2026, semestr 3

### R6-10 ✓ — Budownictwo: lista semestru bez specjalności → wybór specjalności

Profil USOS: Budownictwo, II st., WBIŚiA, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie mam zajęcia w tym semestrze?
   - **Asystent** (odpowiedz, 8,3 s): Aby sprawdzić swoje zajęcia w bieżącym semestrze (2. semestr, studia drugiego stopnia, stacjonarne, Budownictwo), zaloguj się do systemu USOS lub sprawdź plan studiów na stronie wydziału. W 2. semestrze masz przedmioty wspólne: 'Obcojęzyczne nazewnictwo techniczne' (30 godz., 2 ECTS, zaliczenie) i 'Prawo gospodarcze' (25 godz., 2 ECTS, zaliczenie). Dodatkowo, w zależności od wybranej specjalności, masz przedmioty specjalnościowe, np. dla specjalności 'Budowa i Utrzymanie Dróg' są to m.in. 'Budowa dróg II', 'Geoinżynieria drogowa II', itd. Pełna lista przedmiotów jest dostępna w Twoim planie studiów w USOS.
   - Przyciski: „Budowa i Utrzymanie Dróg”; „Budowa i Utrzymanie Mostów”; „Budownictwo Zrównoważone”; „Konstrukcje Budowlane i Inżynierskie”
   - Karty: Program studiów: Budownictwo, drugiego stopnia, stacjonarne, 2025/2026, semestr 2
2. **Osoba pytająca:** [przycisk: Budowa i Utrzymanie Dróg]
   - **Asystent** (odpowiedz, 13,8 s): W semestrze 2 na kierunku Budownictwo, specjalność Budowa i Utrzymanie Dróg, studia drugiego stopnia, stacjonarne, masz następujące zajęcia: 1. Budowa dróg II (wykład 15h, projekt/seminarium 15h, 2 ECTS, zaliczenie), 2. Geoinżynieria drogowa II (wykład 30h, projekt/seminarium 30h, 5 ECTS, egzamin), 3. Inżynieria ruchu drogowego (wykład 25h, laboratorium 15h, projekt/seminarium 30h, 5 ECTS, zaliczenie), 4. Konstrukcja nawierzchni drogowych (wykład 15h, projekt/seminarium 15h, 3 ECTS, zaliczenie), 5. Obcojęzyczne nazewnictwo techniczne (ćwiczenia 30h, 2 ECTS, zaliczenie), 6. Prawo gospodarcze (wykład 25h, 2 ECTS, zaliczenie), 7. Projektowanie geometryczne dróg II (wykład 25h, projekt/seminarium 30h, 5 ECTS, egzamin), 8. Technologia BIM w projektowaniu (wykład 15h, 1 ECTS, zaliczenie), 9. Technologia materiałów drogowych (wykład 30h, laboratorium 30h, 5 ECTS, egzamin). Łącznie 375 godzin i …
   - Karty: Program studiów: Budownictwo, drugiego stopnia, stacjonarne, 2025/2026, semestr 2

### R7-01 ✓ — Informatyka: „Jak zaliczyć matematykę?” — kilka przedmiotów

Profil USOS: Informatyka, I st., WEiI, rocznik 2024/2025.

1. **Osoba pytająca:** Jak zaliczyć matematykę?
   - **Asystent** (dopytanie, 3,0 s): Na kierunku „Informatyka” do pytania pasuje kilka przedmiotów: „Analiza matematyczna i algebra liniowa”, „Matematyka dyskretna 1”. O który chodzi?
   - Przyciski: „Analiza matematyczna i algebra liniowa (sem. 1)”; „Matematyka dyskretna 1 (sem. 2)”
2. **Osoba pytająca:** [przycisk: Analiza matematyczna i algebra liniowa (sem. 1)]
   - **Asystent** (odpowiedz, 10,8 s): Aby zaliczyć przedmiot 'Analiza matematyczna i algebra liniowa' na kierunku Informatyka, studia pierwszego stopnia, stacjonarne, cykl 2024/2025, należy spełnić następujące warunki: 1) Uzyskać zaliczenie z ćwiczeń, co wymaga zdobycia co najmniej połowy punktów z dwóch kolokwiów. Aktywność na zajęciach może podnieść ocenę o pół stopnia, jeśli student uzyskał co najmniej 3,0 z kolokwiów. 2) Przystąpić do obowiązkowego egzaminu pisemnego na ocenę 3.0 oraz (opcjonalnie) na ocenę wyższą. 3) Ostateczna ocena to średnia arytmetyczna ocen z ćwiczeń i egzaminu, zaokrąglona do pełnej oceny. Warunkiem przystąpienia do egzaminu jest zaliczenie ćwiczeń.
   - Karty: Karta przedmiotu: Analiza matematyczna i algebra liniowa (Informatyka)

### R7-02 ✓ — Informatyka: „Jak zaliczyć programowanie?” — kilka przedmiotów

Profil USOS: Informatyka, I st., WEiI, rocznik 2024/2025.

1. **Osoba pytająca:** Jak zaliczyć programowanie?
   - **Asystent** (dopytanie, 2,3 s): Na kierunku „Informatyka” do pytania pasuje kilka przedmiotów: „Narzędzia dla programistów”, „Programowanie w języku C”, „Wstęp do programowania”, „Programowanie w języku Java”, „Programowanie w języku C++”, „Zaawansowane programowanie w języku C++”, „Języki do programowania sztucznej inteligencji”, „Programowanie aplikacji webowych”. O który chodzi?
   - Przyciski: „Narzędzia dla programistów (sem. 1)”; „Programowanie w języku C (sem. 1)”; „Wstęp do programowania (sem. 1)”; „Programowanie w języku Java (sem. 2)”; „Programowanie w języku C++ (sem. 3)”; „Zaawansowane programowanie w języku C++ (sem. 4)”; „Języki do programowania sztucznej inteligencji (sem. 5)”; „Programowanie aplikacji webowych (sem. 5)”
2. **Osoba pytająca:** [przycisk: Narzędzia dla programistów (sem. 1)]
   - **Asystent** (odpowiedz, 10,2 s): Aby zaliczyć przedmiot 'Narzędzia dla programistów' na kierunku Informatyka, studia pierwszego stopnia, stacjonarne, cykl kształcenia 2024/2025, należy spełnić następujące warunki: 1) Na wykładzie uzyskać pozytywną ocenę z kolokwium zaliczeniowego, zdobywając więcej niż 50% maksymalnej liczby punktów. 2) Na laboratorium uzyskać pozytywną ocenę, zdobywając odpowiednią sumę punktów z wejściówek (0-5), z możliwością modyfikacji na podstawie aktywności. Ocena końcowa jest średnią ważoną zaliczenia wykładu (20%) i laboratorium (80%), pod warunkiem że obie formy zajęć mają ocenę pozytywną. Nie ma możliwości korzystania z materiałów pomocniczych podczas zaliczenia.
   - Karty: Karta przedmiotu: Narzędzia dla programistów (Informatyka)

### R7-03 ✓ — Technologia chemiczna: „Jak zaliczyć chemię?” — kilka przedmiotów

Profil USOS: Technologia chemiczna, I st., WCh, rocznik 2025/2026.

1. **Osoba pytająca:** Jak zaliczyć chemię?
   - **Asystent** (dopytanie, 2,2 s): Na kierunku „Technologia chemiczna” do pytania pasuje kilka przedmiotów: „Bezpieczna praca w laboratorium chemicznym - ocena i zarządzanie ryzykiem”, „Chemia ogólna i nieorganiczna”, „Chemia analityczna”, „Chemia fizyczna”, „Chemia organiczna”, „Materiałoznawstwo chemiczne i korozja”, „Podstawowe procesy przemysłu chemicznego i aparatura”, „Podstawy technologii chemicznej”. O który chodzi?
   - Przyciski: „Bezpieczna praca w laboratorium chemicznym - ocena i zarządzanie ryzykiem (sem. 1)”; „Chemia ogólna i nieorganiczna (sem. 1)”; „Chemia analityczna (sem. 3)”; „Chemia fizyczna (sem. 3)”; „Chemia organiczna (sem. 3)”; „Materiałoznawstwo chemiczne i korozja (sem. 3)”; „Podstawowe procesy przemysłu chemicznego i aparatura (sem. 4)”; „Podstawy technologii chemicznej (sem. 4)”
2. **Osoba pytająca:** [przycisk: Bezpieczna praca w laboratorium chemicznym - ocena i zarządzanie ryzykiem (sem. 1)]
   - **Asystent** (odpowiedz, 12,0 s): Aby zaliczyć przedmiot 'Bezpieczna praca w laboratorium chemicznym - ocena i zarządzanie ryzykiem' na kierunku Technologia chemiczna, studia pierwszego stopnia, stacjonarne, semestr 1, należy uzyskać pozytywną ocenę z zaliczenia pisemnego. Ocena negatywna to 2,0 (ndst) za 0,0-49,9% punktów, a oceny pozytywne to: 3,0 (dst) za 50,0-66,1%, 3,5 (+dst) za 66,2-75,1%, 4,0 (db) za 75,2-85,1%, 4,5 (+db) za 85,2-94,1%, 5,0 (bdb) za 94,2-100% punktów. Ocena końcowa (OK) obliczana jest jako OK = w·OZ, gdzie 'w' to współczynnik: 1,0 (pierwszy termin), 0,9 (drugi termin), 0,8 (trzeci termin), a następnie zaokrąglana zgodnie z zasadami Wydziału Chemicznego PRz. Podczas zaliczenia nie można korzystać z materiałów pomocniczych.
   - Karty: Karta przedmiotu: Bezpieczna praca w laboratorium chemicznym - ocena i zarządzanie ryzykiem (Technologia chemiczna)

### R7-04 ✓ — Inżynieria i analiza danych: „Jak zaliczyć statystykę?” — kilka przedmiotów

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jak zaliczyć statystykę?
   - **Asystent** (dopytanie, 3,0 s): Na kierunku „Inżynieria i analiza danych” do pytania pasuje kilka przedmiotów: „Analizy statystyczne”, „Statystyka wielowymiarowa”. O który chodzi?
   - Przyciski: „Analizy statystyczne (sem. 2)”; „Statystyka wielowymiarowa (sem. 2)”
2. **Osoba pytająca:** [przycisk: Analizy statystyczne (sem. 2)]
   - **Asystent** (odpowiedz, 8,2 s): Aby zaliczyć przedmiot 'Analizy statystyczne' na kierunku Inżynieria i analiza danych, studia drugiego stopnia, stacjonarne, w semestrze 2 cyklu kształcenia 2025/2026, należy uzyskać zaliczenie z laboratorium. Ocena końcowa jest ustalana na podstawie oceny z laboratorium, która obejmuje zaliczenie praktyczne przy komputerze. Wykład jest zaliczany poprzez realizację materiału podczas laboratorium. Nie ma możliwości korzystania z materiałów pomocniczych podczas zaliczenia.
   - Karty: Karta przedmiotu: Analizy statystyczne (Inżynieria i analiza danych)

### R7-05 ✓ — Zarządzanie: „Jak zaliczyć zarządzanie?” — kilka przedmiotów

Profil USOS: Zarządzanie, I st., WZ, rocznik 2024/2025.

1. **Osoba pytająca:** Jak zaliczyć zarządzanie?
   - **Asystent** (dopytanie, 2,7 s): Na kierunku „Zarządzanie” do pytania pasuje kilka przedmiotów: „Podstawy zarządzania”, „Informatyka w zarządzaniu”, „Zarządzanie projektami”, „Zarządzanie zasobami ludzkimi”, „Standardy zarządzania projektami”, „Systemy zarządzania w normach międzynarodowych”, „Zarządzanie gospodarką odpadami”, „Zarządzanie informacją i wiedzą”. O który chodzi?
   - Przyciski: „Podstawy zarządzania (sem. 1)”; „Informatyka w zarządzaniu (sem. 3)”; „Zarządzanie projektami (sem. 3)”; „Zarządzanie zasobami ludzkimi (sem. 3)”; „Standardy zarządzania projektami (sem. 4)”; „Systemy zarządzania w normach międzynarodowych (sem. 4)”; „Zarządzanie gospodarką odpadami (sem. 4)”; „Zarządzanie informacją i wiedzą (sem. 4)”
2. **Osoba pytająca:** [przycisk: Podstawy zarządzania (sem. 1)]
   - **Asystent** (odpowiedz, 9,9 s): Aby zaliczyć przedmiot 'Podstawy zarządzania' na studiach pierwszego stopnia, stacjonarnych na Wydziale Zarządzania Politechniki Rzeszowskiej (cykl kształcenia 2024/2025, semestr 1), należy spełnić następujące warunki: 1) Zdać egzamin pisemny z wykładu oraz uzyskać zaliczenie pisemne w formie testu z ćwiczeń. 2) Ocena końcowa jest średnią arytmetyczną ocen z wykładu i ćwiczeń, z uwzględnieniem aktywności na zajęciach. 3) Podczas egzaminu i zaliczenia nie można korzystać z materiałów pomocniczych. Szczegółowe wymagania i kryteria oceny są ustalone przez koordynatora zajęć i podane w karcie przedmiotu.
   - Karty: Karta przedmiotu: Podstawy zarządzania (Zarządzanie)

### R7-06 ✓ — Budownictwo: „Jak zaliczyć konstrukcje?” — kilka przedmiotów

Profil USOS: Budownictwo, I st., WBIŚiA, rocznik 2024/2025.

1. **Osoba pytająca:** Jak zaliczyć konstrukcje?
   - **Asystent** (dopytanie, 3,4 s): Na kierunku „Budownictwo” do pytania pasuje kilka przedmiotów: „Konstrukcje betonowe”, „Konstrukcje metalowe”, „Konstrukcje drewniane”, „Konstrukcje murowe”. O który chodzi?
   - Przyciski: „Konstrukcje betonowe (sem. 4)”; „Konstrukcje metalowe (sem. 5)”; „Konstrukcje drewniane (sem. 6)”; „Konstrukcje murowe (sem. 6)”
2. **Osoba pytająca:** [przycisk: Konstrukcje betonowe (sem. 4)]
   - **Asystent** (odpowiedz, 10,8 s): Aby zaliczyć przedmiot 'Konstrukcje betonowe' na kierunku Budownictwo, studia pierwszego stopnia, stacjonarne, cykl kształcenia 2024/2025, należy spełnić wymagania określone w karcie przedmiotu. Ocena końcowa jest ustalana jako średnia ważona ocen z wykładów (0,6 wagi) i projektu/seminarium (0,4 wagi). Warunki zaliczenia obejmują aktywny udział w wykładach (10%), pisemne zaliczenie (90%) z łącznym wynikiem co najmniej 51%. Dla ćwiczeń wymagane jest zaliczenie dwóch kolokwiów (90%), a dla laboratorium - opracowanie i zaliczenie raportów (80%). Projekt/seminarium wymaga terminowego zaliczenia (90%). Podczas egzaminu/zaliczenia można korzystać z norm projektowania konstrukcji: PN-EN 1990, PN-EN 1991, PN-EN 1992.
   - Karty: Karta przedmiotu: Konstrukcje betonowe (Budownictwo)

### R7-07 ✓ — Mechanika i budowa maszyn: „Jak zaliczyć mechanikę?” — kilka przedmiotów

Profil USOS: Mechanika i budowa maszyn, I st., WBMiL, rocznik 2024/2025.

1. **Osoba pytająca:** Jak zaliczyć mechanikę?
   - **Asystent** (dopytanie, 2,3 s): Na kierunku „Mechanika i budowa maszyn” do pytania pasuje kilka przedmiotów: „Mechanika ogólna 1”, „Mechanika ogólna 2”, „Mechanika płynów”, „Podstawy mechatroniki”, „Projektowanie napędów mechanicznych”. O który chodzi?
   - Przyciski: „Mechanika ogólna 1 (sem. 2)”; „Mechanika ogólna 2 (sem. 3)”; „Mechanika płynów (sem. 5)”; „Podstawy mechatroniki (sem. 6)”; „Projektowanie napędów mechanicznych (sem. 7)”
2. **Osoba pytająca:** [przycisk: Mechanika ogólna 1 (sem. 2)]
   - **Asystent** (odpowiedz, 10,0 s): Aby zaliczyć przedmiot 'Mechanika ogólna 1' na kierunku Mechanika i budowa maszyn, studia pierwszego stopnia, stacjonarne, cykl kształcenia 2024/2025, należy spełnić następujące warunki: 1) Uzyskać zaliczenie z ćwiczeń. 2) Przystąpić do egzaminu z wykładu, który sprawdza osiągnięcie efektu MEK3 dotyczącego kinematyki. Ocena z egzaminu zależy od poziomu wiedzy: ocena 3,0 za znajomość kinematyki punktu, ocena 4,0 za dodatkową znajomość kinematyki bryły, ocena 5,0 za znajomość kinematyki układu brył. Oceną z wykładu jest ocena z ostatniego egzaminu. Egzamin nie pozwala na korzystanie z materiałów pomocniczych.
   - Karty: Karta przedmiotu: Mechanika ogólna 1 (Mechanika i budowa maszyn)

### R7-08 ✓ — Matematyka: „Jak zaliczyć analizę?” — kilka przedmiotów

Profil USOS: Matematyka, I st., WMiFS, rocznik 2024/2025.

1. **Osoba pytająca:** Jak zaliczyć analizę?
   - **Asystent** (dopytanie, 2,6 s): Na kierunku „Matematyka” do pytania pasuje kilka przedmiotów: „Analiza matematyczna I”, „Wstęp do algebry liniowej i geometrii analitycznej”, „Analiza matematyczna II”, „Analiza matematyczna III”, „Analiza matematyczna IV”. O który chodzi?
   - Przyciski: „Analiza matematyczna I (sem. 1)”; „Wstęp do algebry liniowej i geometrii analitycznej (sem. 1)”; „Analiza matematyczna II (sem. 2)”; „Analiza matematyczna III (sem. 3)”; „Analiza matematyczna IV (sem. 4)”
2. **Osoba pytająca:** [przycisk: Analiza matematyczna I (sem. 1)]
   - **Asystent** (odpowiedz, 11,8 s): Aby zaliczyć przedmiot 'Analiza matematyczna I' na studiach pierwszego stopnia stacjonarnych na kierunku Matematyka (cykl kształcenia 2024/2025), należy spełnić następujące warunki: 1) Uczęszczać na zajęcia (wykład i ćwiczenia). 2) Zaliczyć oba sprawdziany pisemne na ćwiczeniach. 3) Zdać egzamin pisemny lub ustny z całego materiału wykładu. Aktywność na ćwiczeniach może podnieść ocenę maksymalnie o jeden stopień. Ocena końcowa jest ustalana na podstawie ocen z egzaminu i zaliczenia ćwiczeń. Terminy zaliczeń i egzaminów są ustalane przez wydział zgodnie ze szczegółową organizacją roku akademickiego.
   - Karty: Karta przedmiotu: Analiza matematyczna I (Matematyka)

### R8-01 ✓ — formularz: urlop → IOS

Profil USOS: Informatyka, I st., WEiI, rocznik 2024/2025.

1. **Osoba pytająca:** Skąd pobrać podanie o urlop dziekański?
   - **Asystent** (odpowiedz, 12,1 s): Wniosek o urlop dziekański można pobrać ze strony Wydziału Elektrotechniki i Informatyki (WEiI) w formacie DOCX. Formularz jest dostępny na karcie 'Formularze'. Wniosek należy złożyć w dziekanacie.
   - Karty: Formularze: 1
2. **Osoba pytająca:** a o indywidualną organizację studiów?
   - Pytanie rozumiane jako: „Gdzie można pobrać wniosek o indywidualną organizację studiów na Politechnice Rzeszowskiej?”
   - **Asystent** (odpowiedz, 15,3 s): Wniosek o indywidualną organizację studiów (IOS) na Politechnice Rzeszowskiej można pobrać ze strony Wydziału Elektrotechniki i Informatyki (WEiI) w formie pliku PDF. Dokładna nazwa formularza to 'Wniosek o udzielenie zgody na indywidualną organizację studiów (IOS)'. Wniosek należy złożyć w dziekanacie wydziału nie później niż w ciągu 2 pierwszych tygodni od rozpoczęcia zajęć lub zaistnienia przyczyny [7]. Przepisy nie wskazują bezpośrednio linku do formularza, ale zaleca się sprawdzenie strony wydziału lub systemu USOSweb.
   - Etapy: analiza 4,3 s, wyszukiwanie 1,1 s, weryfikacja 0,1 s, odpowiedz 9,8 s
   - Karty: Formularze: 1

### R8-02 ✓ — zagadnienia dyplomowe → studia I stopnia

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba pytająca:** Jakie są zagadnienia na egzamin dyplomowy?
   - **Asystent** (odpowiedz, 10,9 s): Zagadnienia na egzamin dyplomowy dla kierunku Inżynieria i analiza danych, studia drugiego stopnia, są dostępne na stronie internetowej Wydziału Matematyki i Fizyki Stosowanej [5]. Lista obejmuje 22 zagadnienia, przykładowe to: 1. Definicja i własności kongruencji. Małe twierdzenie Fermata. 2. Definicja i przykłady grup. Homomorfizm grup. Pełna lista jest dostępna na karcie 'Zagadnienia na egzamin dyplomowy'. Egzamin przeprowadzany jest w formie pisemnej przez Wydziałową Komisję Egzaminacyjną, a studenci losują zestaw pytań i odpowiadają na dwa z nich [5].
   - Karty: Zagadnienia: FDP (22)
2. **Osoba pytająca:** a na studiach I stopnia?
   - Pytanie rozumiane jako: „Jakie są zagadnienia na egzamin dyplomowy na studiach I stopnia na kierunku Inżynieria i analiza danych?”
   - **Asystent** (odpowiedz, 14,7 s): Zagadnienia na egzamin dyplomowy na studiach I stopnia na kierunku Inżynieria i analiza danych pochodzą ze strony Wydziału Matematyki i Fizyki Stosowanej (WMiFS) i obejmują 54 zagadnienia [1]. Przykładowe zagadnienia to: 1. Sposób reprezentacji liczb w standardzie IEEE 754, 2. Omówić najważniejszą różnicę pomiędzy układem asynchronicznym a synchronicznym, 3. Omówić różnice pomiędzy automatem Moore’a a automatem Mealy’ego. Pełna lista zagadnień jest dostępna na karcie 'Zagadnienia na egzamin dyplomowy' na stronie WMiFS.
   - Karty: Zagadnienia: FDP (54)

### R8-03 ✓ — opłata: bazy danych → algorytmy

Profil USOS: Informatyka, I st., WEiI, rocznik 2024/2025.

1. **Osoba pytająca:** Ile zapłacę za powtarzanie baz danych?
   - **Asystent** (odpowiedz, 14,3 s): Opłata za powtarzanie przedmiotu 'Bazy danych' wynosi 1380 zł. Kwota ta wynika z mnożenia liczby godzin zajęć (60 godzin) przez stawkę godzinową dla Wydziału Elektrotechniki i Informatyki (23 zł/godz.). Opłata jest ustalana indywidualnie przez dziekana, ale w tym przypadku wynika wprost z obowiązujących stawek i programu studiów.
   - Karty: Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2024/2025; Wyliczenie opłaty
2. **Osoba pytająca:** a za algorytmy i struktury danych?
   - Pytanie rozumiane jako: „Ile zapłacę za powtarzanie przedmiotu 'Algorytmy i struktury danych'?”
   - **Asystent** (odpowiedz, 17,0 s): Opłata za powtarzanie przedmiotu 'Algorytmy i struktury danych' wynosi 1380 zł. Kwota ta została obliczona jako iloczyn liczby godzin powtarzanych zajęć (60 godzin) i stawki godzinowej ustalonej dla Wydziału Elektrotechniki i Informatyki (23 zł za godzinę) [10]. Opłata nie zależy od liczby punktów ECTS i jest ustalana indywidualnie przez dziekana.
   - Etapy: analiza 5,1 s, wyszukiwanie 1,2 s, weryfikacja 0,1 s, odpowiedz 10,6 s
   - Karty: Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2024/2025; Wyliczenie opłaty

### R8-04 ✓ — warunek → formularz

Profil USOS: Logistyka, I st., WZ, rocznik 2024/2025.

1. **Osoba pytająca:** Jak dostać wpis warunkowy?
   - **Asystent** (odpowiedz, 12,9 s): Aby dostać wpis warunkowy, musisz złożyć wniosek do dziekana o powtórzenie niezaliczonych zajęć. Dług dopuszczalny nie może przekroczyć 8 punktów ECTS w semestrze, chyba że dziekan wyrazi zgodę na większy dług w uzasadnionych przypadkach. Musisz też uiścić opłatę za powtarzanie zajęć, chyba że dotyczy to pracy dyplomowej lub praktyki zawodowej.
2. **Osoba pytająca:** a skąd pobrać wniosek o wpis warunkowy?
   - Pytanie rozumiane jako: „Gdzie można pobrać wniosek o wpis warunkowy na Politechnice Rzeszowskiej?”
   - **Asystent** (odpowiedz, 22,0 s): Formularz: „Wniosek o rejestrację z długiem dopuszczalnym” — do pobrania ze strony wydziału (link na karcie „Formularze” poniżej).
   - Etapy: analiza 3,1 s, wyszukiwanie 0,2 s, weryfikacja 0,1 s
   - Karty: Formularze: 1

### R8-05 ✓ — karta przedmiotu → literatura

Profil USOS: Technologia chemiczna, I st., WCh, rocznik 2025/2026.

1. **Osoba pytająca:** Jak zaliczyć chemię fizyczną?
   - **Asystent** (odpowiedz, 9,6 s): Aby zaliczyć chemię fizyczną na studiach pierwszego stopnia, stacjonarnych na Wydziale Chemicznym w cyklu kształcenia 2025/2026, należy zdać egzamin pisemny obejmujący zakres materiału wykładu i ćwiczeń rachunkowych danego semestru. Egzamin składa się z części teoretycznej oraz zadań rachunkowych. Ocena zależy od ilości zdobytych punktów: 3,0 (50,0%-66,1%), 3,5 (66,2%-75,1%), 4,0 (75,2%-85,1%), 4,5 (85,2%-94,1%), 5,0 (94,2%-100%). Podczas egzaminu nie można korzystać z materiałów pomocniczych.
   - Karty: Karta przedmiotu: Chemia fizyczna (Technologia chemiczna)
2. **Osoba pytająca:** a jaka jest literatura?
   - Pytanie rozumiane jako: „Jaka jest literatura do przedmiotu chemia fizyczna na studiach pierwszego stopnia, stacjonarnych na Wydziale Chemicznym w cyklu kształcenia 2025/2026?”
   - **Asystent** (odpowiedz, 16,9 s): Literatura do przedmiotu chemia fizyczna na studiach pierwszego stopnia, stacjonarnych na Wydziale Chemicznym w cyklu kształcenia 2025/2026 obejmuje następujące pozycje: 1. Peter Atkins, Julio de Paula, James Keeler - Chemia Fizyczna (PWN Warszawa, 2022). 2. P.W. Atkins - Podstawy chemii fizycznej (PWN, Warszawa, 2009). 3. P.W. Atkins, C.A. Trapp - Chemia fizyczna. Zbiór zadań z rozwiązaniami (PWN, Warszawa, 2009). 4. R. Chang - Physical Chemistry for the Chemical and Biological Sciences (University Science Books, Sausalito, CA, 2000). Literatura wykorzystywana podczas zajęć ćwiczeniowych/laboratoryjnych: 1. P.W. Atkins, C.A. Trapp - Chemia Fizyczna, Zbiór zadań z rozwiązaniami (PWN Warszawa, 2009). 2. H.E. Avery, D.J. Shaw - Ćwiczenia rachunkowe z chemii fizycznej (PWN Warszawa, 1974). 3. A.W. Adamson - Zadania z chemii fizycznej (PWN Warszawa, 1978). 4. J. Demichowicz-Pigoniowa - Oblic…
   - Etapy: analiza 5,0 s, wyszukiwanie 1,0 s, weryfikacja 0,2 s, odpowiedz 10,8 s
   - Karty: Karta przedmiotu: Chemia fizyczna (Technologia chemiczna)

### R8-06 ✓ — karta przedmiotu → prowadzący

Profil USOS: Lotnictwo i kosmonautyka, I st., WBMiL, rocznik 2024/2025.

1. **Osoba pytająca:** Jak zaliczyć mechanikę płynów?
   - **Asystent** (odpowiedz, 17,5 s): Aby zaliczyć przedmiot 'Mechanika płynów' na kierunku Lotnictwo i kosmonautyka (studia pierwszego stopnia, stacjonarne, semestr 3), należy uzyskać pozytywne oceny z wykładu, ćwiczeń i laboratorium. Ocena końcowa jest średnią ważoną: 40% z wykładu, 30% z ćwiczeń i 30% z laboratorium. Na wykładzie ocena ustalana jest na podstawie testu sprawdzającego (wymagane min. 50% punktów na ocenę dostateczną). Na ćwiczeniach i laboratorium oceny wystawiane są na podstawie krótkich sprawdzianów i testów końcowych (również min. 50% punktów na ocenę dostateczną). Nie ma możliwości korzystania z materiałów pomocniczych podczas egzaminu/zaliczenia. Szczegółowe wymagania i terminy określa prowadzący zajęcia.
   - Etapy: analiza 2,7 s, wyszukiwanie 1,3 s, weryfikacja 0,1 s, odpowiedz 13,3 s
   - Karty: Karta przedmiotu: Mechanika płynów (Lotnictwo i kosmonautyka)
2. **Osoba pytająca:** a kto prowadzi ten przedmiot?
   - Pytanie rozumiane jako: „Kto prowadzi przedmiot 'Mechanika płynów' na kierunku Lotnictwo i kosmonautyka (studia pierwszego stopnia, stacjonarne, semestr 3) na Politechnice Rzeszowskiej?”
   - **Asystent** (odpowiedz, 10,3 s): Przedmiot 'Mechanika płynów' na kierunku Lotnictwo i kosmonautyka (studia pierwszego stopnia, stacjonarne, semestr 3) na Politechnice Rzeszowskiej prowadzi Katedra Inżynierii Lotniczej i Kosmicznej. Koordynatorami przedmiotu są dr inż. Małgorzata Kmiotek i dr Adrian Kordos.
   - Karty: Karta przedmiotu: Mechanika płynów (Lotnictwo i kosmonautyka)

### R8-07 ✓ — obiegówka → po obronie

Profil USOS: Zarządzanie i inżynieria produkcji, I st., WMT, rocznik 2025/2026.

1. **Osoba pytająca:** Gdzie znajdę obiegówkę?
   - **Asystent** (odpowiedz, 8,1 s): Elektroniczna karta obiegowa jest dostępna w systemie USOSweb. Instrukcje dotyczące jej wypełnienia i potwierdzenia znajdziesz na stronach: https://usos.prz.edu.pl/instrukcja_udzielania_odpowiedzi_na_pytania_obiegowki.pdf oraz https://usos.prz.edu.pl/instrukcja_wydawania_obiegowki_przez_pracownikow_dziekanatow.pdf [3].
2. **Osoba pytająca:** a kiedy trzeba ją złożyć?
   - Pytanie rozumiane jako: „Do kiedy należy złożyć elektroniczną kartę obiegową na Politechnice Rzeszowskiej?”
   - **Asystent** (odpowiedz, 8,7 s): Elektroniczną kartę obiegową należy złożyć najpóźniej na trzy dni robocze przed wyznaczonym terminem egzaminu dyplomowego [3]. Dotyczy to studentów, którzy muszą uregulować zobowiązania wobec Politechniki Rzeszowskiej, w szczególności wobec Biblioteki. Termin ten nie jest określony dla innych sytuacji, np. skreślenia z listy studentów.

### R8-08 ✓ — praktyki → godziny w programie

Profil USOS: Budownictwo, I st., WBIŚiA, rocznik 2024/2025.

1. **Osoba pytająca:** Ile godzin praktyki zawodowej jest na moim kierunku?
   - **Asystent** (odpowiedz, 8,0 s): Na kierunku Budownictwo, studia pierwszego stopnia, stacjonarne, Wydział Budownictwa, Inżynierii Środowiska i Architektury, praktyka zawodowa jest zaplanowana na 7 semestr i obejmuje 5 ECTS. Zgodnie z programem studiów, praktyka budowlana nie ma przypisanej liczby godzin (0 godz.), ale jest wymagana do zaliczenia. Szczegóły dotyczące wymiaru godzinowego praktyki zawodowej na tym kierunku nie są określone w podanych przepisach, ale z danych programu studiów wynika, że praktyka jest integralną częścią kształcenia i musi być zaliczona.
   - Karty: Program studiów: Budownictwo, pierwszego stopnia, stacjonarne, 2024/2025
2. **Osoba pytająca:** a w którym semestrze?
   - Pytanie rozumiane jako: „W którym semestrze odbywa się praktyka zawodowa na kierunku Budownictwo, studia pierwszego stopnia, stacjonarne, Wydział Budownictwa, Inżynierii Środowiska i Architektury?”
   - **Asystent** (odpowiedz, 14,0 s): Praktyka zawodowa na kierunku Budownictwo, studia pierwszego stopnia, stacjonarne, Wydział Budownictwa, Inżynierii Środowiska i Architektury, odbywa się w 7 semestrze. Zgodnie z programem studiów, praktyka budowlana jest zaplanowana na 7 semestr i ma wymiar 5 ECTS.
   - Karty: Program studiów: Budownictwo, pierwszego stopnia, stacjonarne, 2024/2025

## Pytania jednoturowe

| Id | Pytanie | Rodzaj | Czas | Karty | Wynik |
|---|---|---|---:|---|---|
| K1-01d | Jakie zajęcia ma na 1 semestrze mój kolega z architektury I stopnia? | odpowiedz | 11,4 | Program studiów: Architektura, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-01m | Jakie przedmioty są na 1 semestrze na architekturze I stopnia? | odpowiedz | 10,2 | Program studiów: Architektura, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-02d | Jakie zajęcia ma na 1 semestrze mój kolega z automatyki i robotyki I stopnia? | odpowiedz | 10,0 | Program studiów: Automatyka i robotyka, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-02m | Jakie przedmioty są na 1 semestrze na automatyce i robotyce I stopnia? | odpowiedz | 9,8 | Program studiów: Automatyka i robotyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-03d | Jakie zajęcia ma na 1 semestrze mój kolega z bezpieczeństwa wewnętrznego I stopnia? | odpowiedz | 12,7 | Program studiów: Bezpieczeństwo wewnętrzne, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-03m | Jakie przedmioty są na 1 semestrze na bezpieczeństwie wewnętrznym I stopnia? | odpowiedz | 12,8 | Program studiów: Bezpieczeństwo wewnętrzne, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-04d | Jakie zajęcia ma na 1 semestrze mój kolega z biotechnologii I stopnia? | odpowiedz | 8,9 | Program studiów: Biotechnologia, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-04m | Jakie przedmioty są na 1 semestrze na biotechnologii I stopnia? | odpowiedz | 11,7 | Program studiów: Biotechnologia, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-05d | Jakie zajęcia ma na 1 semestrze mój kolega z budownictwa I stopnia? | odpowiedz | 10,6 | Program studiów: Budownictwo, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-05m | Jakie przedmioty są na 1 semestrze na budownictwie I stopnia? | odpowiedz | 8,8 | Program studiów: Budownictwo, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-06d | Jakie zajęcia ma na 1 semestrze mój kolega z Chemical Engineering and Technology I stopnia | odpowiedz | 11,0 | Program studiów: Chemical Engineering and Technology, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-06m | Jakie przedmioty są na 1 semestrze na Chemical Engineering and Technology I stopnia? | odpowiedz | 8,0 | Program studiów: Chemical Engineering and Technology, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-07d | Jakie zajęcia ma na 1 semestrze mój kolega z Civil engineering I stopnia? | odpowiedz | 9,7 | Program studiów: Civil engineering, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-07m | Jakie przedmioty są na 1 semestrze na Civil engineering I stopnia? | odpowiedz | 8,1 | Program studiów: Civil engineering, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-08d | Jakie zajęcia ma na 1 semestrze mój kolega z Clean Energy II stopnia? | odpowiedz | 9,1 | Program studiów: Clean Energy, drugiego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-08m | Jakie przedmioty są na 1 semestrze na Clean Energy II stopnia? | odpowiedz | 7,6 | Program studiów: Clean Energy, drugiego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-09d | Jakie zajęcia ma na 1 semestrze mój kolega z elektromobilności I stopnia? | odpowiedz | 9,0 | Program studiów: Elektromobilność, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-09m | Jakie przedmioty są na 1 semestrze na elektromobilności I stopnia? | odpowiedz | 10,9 | Program studiów: Elektromobilność, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-10d | Jakie zajęcia ma na 1 semestrze mój kolega z elektroniki i telekomunikacji I stopnia? | odpowiedz | 10,4 | Program studiów: Elektronika i telekomunikacja, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-10m | Jakie przedmioty są na 1 semestrze na elektronice i telekomunikacji I stopnia? | odpowiedz | 10,4 | Program studiów: Elektronika i telekomunikacja, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-11d | Jakie zajęcia ma na 1 semestrze mój kolega z elektrotechniki I stopnia? | odpowiedz | 10,2 | Program studiów: Elektrotechnika, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-11m | Jakie przedmioty są na 1 semestrze na elektrotechnice I stopnia? | odpowiedz | 8,6 | Program studiów: Elektrotechnika, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-12d | Jakie zajęcia ma na 1 semestrze mój kolega z energetyki I stopnia? | odpowiedz | 9,4 | Program studiów: Energetyka, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-12m | Jakie przedmioty są na 1 semestrze na energetyce I stopnia? | odpowiedz | 9,0 | Program studiów: Energetyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-13d | Jakie zajęcia ma na 1 semestrze mój kolega z finansów i rachunkowości I stopnia? | odpowiedz | 12,9 | Program studiów: Finanse i rachunkowość, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-13m | Jakie przedmioty są na 1 semestrze na finansach i rachunkowości I stopnia? | odpowiedz | 11,4 | Program studiów: Finanse i rachunkowość, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-14d | Jakie zajęcia ma na 1 semestrze mój kolega z geodezji i planowania przestrzennego I stopni | odpowiedz | 11,5 | Program studiów: Geodezja i planowanie przestrzenne, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-14m | Jakie przedmioty są na 1 semestrze na geodezji i planowaniu przestrzennym I stopnia? | odpowiedz | 9,9 | Program studiów: Geodezja i planowanie przestrzenne, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-15d | Jakie zajęcia ma na 1 semestrze mój kolega z informatyki I stopnia? | odpowiedz | 9,4 | Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-15m | Jakie przedmioty są na 1 semestrze na informatyce I stopnia? | odpowiedz | 7,9 | Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-16d | Jakie zajęcia ma na 1 semestrze mój kolega z inteligentnych systemów i technologii produkc | odpowiedz | 10,7 | Program studiów: Inteligentne systemy i technologie produkcji, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-16m | Jakie przedmioty są na 1 semestrze na inteligentnych systemach i technologiach produkcji I | odpowiedz | 8,6 | Program studiów: Inteligentne systemy i technologie produkcji, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-17d | Jakie zajęcia ma na 1 semestrze mój kolega z inżynierii chemicznej i procesowej I stopnia? | odpowiedz | 13,8 | Program studiów: Inżynieria chemiczna i procesowa, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-17m | Jakie przedmioty są na 1 semestrze na inżynierii chemicznej i procesowej I stopnia? | odpowiedz | 9,9 | Program studiów: Inżynieria chemiczna i procesowa, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-18d | Jakie zajęcia ma na 1 semestrze mój kolega z inżynierii farmaceutycznej I stopnia? | odpowiedz | 12,0 | Program studiów: Inżynieria farmaceutyczna, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-18m | Jakie przedmioty są na 1 semestrze na inżynierii farmaceutycznej I stopnia? | odpowiedz | 12,0 | Program studiów: Inżynieria farmaceutyczna, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-19d | Jakie zajęcia ma na 1 semestrze mój kolega z inżynierii i analizy danych I stopnia? | odpowiedz | 11,9 | Program studiów: Inżynieria i analiza danych, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-19m | Jakie przedmioty są na 1 semestrze na inżynierii i analizie danych I stopnia? | odpowiedz | 10,3 | Program studiów: Inżynieria i analiza danych, pierwszego stopnia, stacjonarne, 2024/2025, semestr 1 | ✓ |
| K1-20d | Jakie zajęcia ma na 1 semestrze mój kolega z inżynierii materiałowej I stopnia? | odpowiedz | 10,4 | Program studiów: Inżynieria materiałowa, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-20m | Jakie przedmioty są na 1 semestrze na inżynierii materiałowej I stopnia? | odpowiedz | 10,0 | Program studiów: Inżynieria materiałowa, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-21d | Jakie zajęcia ma na 1 semestrze mój kolega z inżynierii mechanicznej I stopnia? | odpowiedz | 7,2 | Program studiów: Inżynieria mechaniczna, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-21m | Jakie przedmioty są na 1 semestrze na inżynierii mechanicznej I stopnia? | odpowiedz | 11,6 | Program studiów: Inżynieria mechaniczna, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-22d | Jakie zajęcia ma na 1 semestrze mój kolega z inżynierii procesów biznesowych I stopnia? | odpowiedz | 10,2 | Program studiów: Inżynieria procesów biznesowych, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-22m | Jakie przedmioty są na 1 semestrze na inżynierii procesów biznesowych I stopnia? | odpowiedz | 9,9 | Program studiów: Inżynieria procesów biznesowych, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-23d | Jakie zajęcia ma na 1 semestrze mój kolega z inżynierii w medycynie I stopnia? | odpowiedz | 10,7 | Program studiów: Inżynieria w medycynie, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-23m | Jakie przedmioty są na 1 semestrze na inżynierii w medycynie I stopnia? | odpowiedz | 10,2 | Program studiów: Inżynieria w medycynie, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-24d | Jakie zajęcia ma na 1 semestrze mój kolega z inżynierii wzornictwa przemysłowego I stopnia | odpowiedz | 12,0 | Program studiów: Inżynieria wzornictwa przemysłowego, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-24m | Jakie przedmioty są na 1 semestrze na inżynierii wzornictwa przemysłowego I stopnia? | odpowiedz | 16,9 | Program studiów: Inżynieria wzornictwa przemysłowego, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-25d | Jakie zajęcia ma na 1 semestrze mój kolega z inżynierii środków transportu I stopnia? | odpowiedz | 9,8 | Program studiów: Inżynieria środków transportu, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-25m | Jakie przedmioty są na 1 semestrze na inżynierii środków transportu I stopnia? | odpowiedz | 8,4 | Program studiów: Inżynieria środków transportu, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-26d | Jakie zajęcia ma na 1 semestrze mój kolega z inżynierii środowiska I stopnia? | odpowiedz | 9,3 | Program studiów: Inżynieria środowiska, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-26m | Jakie przedmioty są na 1 semestrze na inżynierii środowiska I stopnia? | odpowiedz | 13,1 | Program studiów: Inżynieria środowiska, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-27d | Jakie zajęcia ma na 1 semestrze mój kolega z logistyki I stopnia? | odpowiedz | 6,9 | Program studiów: Logistyka, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-27m | Jakie przedmioty są na 1 semestrze na logistyce I stopnia? | odpowiedz | 8,4 | Program studiów: Logistyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-28d | Jakie zajęcia ma na 1 semestrze mój kolega z lotnictwa i kosmonautyki I stopnia? | odpowiedz | 13,4 | Program studiów: Lotnictwo i kosmonautyka, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-28m | Jakie przedmioty są na 1 semestrze na lotnictwie i kosmonautyce I stopnia? | odpowiedz | 8,9 | Program studiów: Lotnictwo i kosmonautyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-29d | Jakie zajęcia ma na 1 semestrze mój kolega z matematyki I stopnia? | odpowiedz | 12,1 | Program studiów: Matematyka, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-29m | Jakie przedmioty są na 1 semestrze na matematyce I stopnia? | odpowiedz | 8,0 | Program studiów: Matematyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-30d | Jakie zajęcia ma na 1 semestrze mój kolega z mechaniki i budowy maszyn I stopnia? | odpowiedz | 12,3 | Program studiów: Mechanika i budowa maszyn, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-30m | Jakie przedmioty są na 1 semestrze na mechanice i budowie maszyn I stopnia? | odpowiedz | 10,3 | Program studiów: Mechanika i budowa maszyn, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-31d | Jakie zajęcia ma na 1 semestrze mój kolega z mechatroniki I stopnia? | odpowiedz | 13,8 | Program studiów: Mechatronika, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-31m | Jakie przedmioty są na 1 semestrze na mechatronice I stopnia? | odpowiedz | 9,9 | Program studiów: Mechatronika, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-32d | Jakie zajęcia ma na 1 semestrze mój kolega z Modern Management I stopnia? | odpowiedz | 11,1 | Program studiów: Modern Management, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-32m | Jakie przedmioty są na 1 semestrze na Modern Management I stopnia? | odpowiedz | 8,5 | Program studiów: Modern Management, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-33d | Jakie zajęcia ma na 1 semestrze mój kolega z nowoczesnych materiałów lotniczych I stopnia? | odpowiedz | 12,5 | Program studiów: Nowoczesne materiały lotnicze, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-33m | Jakie przedmioty są na 1 semestrze na nowoczesnych materiałach lotniczych I stopnia? | odpowiedz | 11,5 | Program studiów: Nowoczesne materiały lotnicze, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-34d | Jakie zajęcia ma na 1 semestrze mój znajomy ze Szkoły Doktorskiej? | odpowiedz | 22,1 | Program studiów: Szkoła Doktorska, szkoła doktorska, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-34m | Jakie przedmioty są na 1 semestrze w Szkole Doktorskiej? | odpowiedz | 10,3 | Program studiów: Szkoła Doktorska, szkoła doktorska, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-35d | Jakie zajęcia ma na 1 semestrze mój kolega z technologii chemicznej I stopnia? | odpowiedz | 11,8 | Program studiów: Technologia chemiczna, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-35m | Jakie przedmioty są na 1 semestrze na technologii chemicznej I stopnia? | odpowiedz | 12,2 | Program studiów: Technologia chemiczna, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-36d | Jakie zajęcia ma na 1 semestrze mój kolega z technologii wodorowych II stopnia? | odpowiedz | 13,8 | Program studiów: Technologie wodorowe, drugiego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-36m | Jakie przedmioty są na 1 semestrze na technologiach wodorowych II stopnia? | odpowiedz | 9,2 | Program studiów: Technologie wodorowe, drugiego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-37d | Jakie zajęcia ma na 1 semestrze mój kolega z transportu I stopnia? | odpowiedz | 9,6 | Program studiów: Transport, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-37m | Jakie przedmioty są na 1 semestrze na transporcie I stopnia? | odpowiedz | 9,7 | Program studiów: Transport, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-38d | Jakie zajęcia ma na 1 semestrze mój kolega z zarządzania I stopnia? | odpowiedz | 10,3 | Program studiów: Zarządzanie, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-38m | Jakie przedmioty są na 1 semestrze na zarządzaniu I stopnia? | odpowiedz | 8,9 | Program studiów: Zarządzanie, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-S01 | Jakie przedmioty są na 1 semestrze na infie I stopnia? | odpowiedz | 8,6 | Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-S02 | Jakie zajęcia są na 1 semestrze na AiR I stopnia? | odpowiedz | 9,2 | Program studiów: Automatyka i robotyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-S04 | Jakie przedmioty są na 1 semestrze na MiBM I stopnia? | odpowiedz | 6,3 | Program studiów: Mechanika i budowa maszyn, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-S05 | Jakie zajęcia ma na 1 semestrze koleżanka z LiK I stopnia? | odpowiedz | 12,9 | Program studiów: Lotnictwo i kosmonautyka, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-S06 | Jakie zajęcia ma na 1 semestrze mój wspólokator z budownictwa I stopnia? | odpowiedz | 8,9 | Program studiów: Budownictwo, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-S07 | Jakie przedmioty są na 1 semestrze na architektóry I stopnia? | odpowiedz | 7,2 | Program studiów: Architektura, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-S08 | Jakie przedmioty są na 1 semestrze na logistyce I stopnia? | odpowiedz | 1,9 | Program studiów: Logistyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-S09 | Jakie zajęcia ma na 1 semestrze kolega z budowlanki I stopnia? | odpowiedz | 9,4 | Program studiów: Budownictwo, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-S10 | Jakie przedmioty są na 1 semestrze na matmie I stopnia? | odpowiedz | 11,5 | Program studiów: Matematyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1 | ✓ |
| K1-S11 | Jakie zajęcia ma na 1 semestrze brat z elektryka I stopnia? | odpowiedz | 11,0 | Program studiów: Elektrotechnika, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-S12 | Jakie zajęcia ma na 1 semestrze siostra z biotechu I stopnia? | odpowiedz | 10,5 | Program studiów: Biotechnologia, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-S13 | Jakie zajęcia ma na 1 semestrze chłopak, który studiuje na kierunku inforamtyka I stopnia? | odpowiedz | 10,6 | Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| K1-S14 | Jakie zajęcia ma na 1 semestrze dziewczyna z finansów I stopnia? | odpowiedz | 12,3 | Program studiów: Finanse i rachunkowość, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1 | ✓ |
| P3-01 | Jak zaliczyć bazy danych? | odpowiedz | 8,9 | Karta przedmiotu: Bazy danych (Informatyka) | ✓ |
| P3-02 | Jak zaliczyć teorię obwodów? | odpowiedz | 9,6 | Karta przedmiotu: Teoria obwodów (Elektrotechnika) | ✓ |
| P3-03 | Jak zaliczyć podstawy robotyki? | odpowiedz | 10,0 | Karta przedmiotu: Podstawy robotyki (Automatyka i robotyka) | ✓ |
| P3-04 | Jak zaliczyć logistykę produkcji? | odpowiedz | 10,1 | Karta przedmiotu: Logistyka zaopatrzenia i produkcji (Logistyka) | ✓ |
| P3-05 | Jak zaliczyć rachunkowość finansową? | odpowiedz | 19,9 | Karta przedmiotu: Rachunkowość finansowa I (Finanse i rachunkowość); Karta przedmiotu: Rachunkowość finansowa II (Finans | ✓ |
| P3-06 | Jak zaliczyć mikroekonomię? | odpowiedz | 16,5 | Karta przedmiotu: Mikroekonomia (Zarządzanie) | ✓ |
| P3-07 | Jak zaliczyć chemię fizyczną? | odpowiedz | 2,2 | Karta przedmiotu: Chemia fizyczna (Technologia chemiczna) | ✓ |
| P3-08 | Jak zaliczyć mikrobiologię ogólną? | odpowiedz | 9,6 | Karta przedmiotu: Mikrobiologia ogólna (Biotechnologia) | ✓ |
| P3-09 | Jak zaliczyć chemię organiczną? | odpowiedz | 13,4 | Karta przedmiotu: Chemia organiczna (Inżynieria farmaceutyczna) | ✓ |
| P3-10 | Jak zaliczyć wytrzymałość materiałów? | odpowiedz | 11,9 | Karta przedmiotu: Wytrzymałość materiałów (Budownictwo) | ✓ |
| P3-11 | Jak zaliczyć historię architektury? | dopytanie | 2,3 |  | ✓ |
| P3-12 | Jak zaliczyć mechanikę płynów? | odpowiedz | 7,6 | Karta przedmiotu: Mechanika płynów (Inżynieria środowiska) | ✓ |
| P3-13 | Jak zaliczyć analizę matematyczną 1? | odpowiedz | 9,2 | Karta przedmiotu: Analiza matematyczna 1 (Matematyka) | ✓ |
| P3-14 | Jak zaliczyć statystykę wielowymiarową? | odpowiedz | 9,5 | Karta przedmiotu: Statystyka wielowymiarowa (Inżynieria i analiza danych) | ✓ |
| P3-15 | Jak zaliczyć fizykę 1? | odpowiedz | 10,0 | Karta przedmiotu: Fizyka I (Inżynieria w medycynie) | ✓ |
| P3-16 | Jak zaliczyć podstawy zarządzania? | odpowiedz | 15,1 | Karta przedmiotu: Podstawy zarządzania (Zarządzanie i inżynieria produkcji) | ✓ |
| P3-17 | Jak zaliczyć grafikę inżynierską 1? | odpowiedz | 11,2 | Karta przedmiotu: Grafika inżynierska 1 (Mechanika i budowa maszyn) | ✓ |
| P3-18 | Jak zaliczyć obróbkę ubytkową? | odpowiedz | 9,9 | Karta przedmiotu: Obróbka ubytkowa (Inteligentne systemy i technologie produkcji) | ✓ |
| P3-19 | Jak zaliczyć fizykę 1? | odpowiedz | 6,6 | Karta przedmiotu: Fizyka 1 (Lotnictwo i kosmonautyka) | ✓ |
| P3-20 | Jak zaliczyć termodynamikę? | odpowiedz | 8,5 | Karta przedmiotu: Termodynamika (Mechatronika) | ✓ |
| P3-21 | Jak zaliczyć wytrzymałość materiałów? | odpowiedz | 7,3 | Karta przedmiotu: Wytrzymałość materiałów 1 (Mechanika i budowa maszyn); Karta przedmiotu: Wytrzymałość materiałów 2 (Me | ✓ |
| P4-01 | Jaka jest literatura do algorytmów i struktur danych? | odpowiedz | 9,3 | Karta przedmiotu: Algorytmy i struktury danych (Informatyka) | ✓ |
| P4-02 | Jaka jest literatura do podstaw gospodarki magazynowej? | odpowiedz | 12,2 | Karta przedmiotu: Podstawy gospodarki magazynowej (Logistyka) | ✓ |
| P4-03 | Jaka jest literatura do mikrobiologii ogólnej? | odpowiedz | 10,3 | Karta przedmiotu: Mikrobiologia ogólna (Biotechnologia) | ✓ |
| P4-04 | Jaka jest literatura do mechaniki budowli? | odpowiedz | 12,0 | Karta przedmiotu: Mechanika budowli (Budownictwo) | ✓ |
| P4-05 | Jaka jest literatura do analizy matematycznej 1? | odpowiedz | 15,5 | Karta przedmiotu: Analiza matematyczna 1 (Matematyka) | ✓ |
| P4-06 | Jaka jest literatura do podstaw zarządzania? | odpowiedz | 10,4 | Karta przedmiotu: Podstawy zarządzania (Zarządzanie i inżynieria produkcji) | ✓ |
| P4-07 | Jaka jest literatura do mechaniki lotu? | odpowiedz | 10,0 | Karta przedmiotu: Mechanika lotu 1 (Lotnictwo i kosmonautyka); Karta przedmiotu: Mechanika lotu 2 (Lotnictwo i kosmonaut | ✓ |
| P5-01 | Kto prowadzi bazy danych na informatyce I stopnia? | odpowiedz | 7,3 | Karta przedmiotu: Bazy danych (Informatyka) | ✓ |
| P5-02 | Kto prowadzi mikrobiologię ogólną na biotechnologii I stopnia? | odpowiedz | 6,0 | Karta przedmiotu: Mikrobiologia ogólna (Biotechnologia) | ✓ |
| P5-03 | Kto prowadzi historię matematyki? | odpowiedz | 6,5 | Prowadzący przedmiotu: Przedmiot wybieralny II - Historia matematyki (Inżynieria i analiza danych (II st., stacjonarne)) | ✓ |
| P5-04 | Kto jest koordynatorem statystyki wielowymiarowej? | odpowiedz | 6,9 | Prowadzący przedmiotu: Statystyka wielowymiarowa (Inżynieria i analiza danych (II st., stacjonarne)) | ✓ |
| P5-05 | Jakie przedmioty prowadzi dr Stecko? | odpowiedz | 6,2 | Prowadzący: dr Justyna Stecko (25 przedmiotów) | ✓ |
| P5-06 | Jakie przedmioty prowadzi prof. Rogalski w tym semestrze? | odpowiedz | 7,7 | Prowadzący: prof. dr hab. inż. Tomasz Rogalski (25 przedmiotów, semestr zimowy 2026/27) | ✓ |
| P5-07 | Czego uczy dr Chmielowiec? | odpowiedz | 7,8 | Prowadzący: dr Andrzej Chmielowiec (25 przedmiotów) | ✓ |
| P6-01 | Jakie są zagadnienia na egzamin dyplomowy? | odpowiedz | 1,2 | Zagadnienia: FDP (22) | ✓ |
| P6-02 | Jakie są zagadnienia na egzamin dyplomowy? | odpowiedz | 8,3 | Zagadnienia: EF (22) | ✓ |
| P6-03 | Jakie są zagadnienia na egzamin dyplomowy? | odpowiedz | 9,2 | Zagadnienia: ZL (100) | ✓ |
| P6-04 | Jakie są zagadnienia na egzamin dyplomowy? | odpowiedz | 8,5 | Zagadnienia: BB (161) | ✓ |
| P6-05 | Jakie są zagadnienia na egzamin dyplomowy? | odpowiedz | 10,1 | Zagadnienia: CC (117) | ✓ |
| P6-06 | Jakie są zagadnienia na egzamin dyplomowy? | odpowiedz | 8,4 | Zagadnienia: ML (229) | ✓ |
| P6-07 | Jakie są zagadnienia na egzamin dyplomowy? | odpowiedz | 9,0 | Zagadnienia: KP (77) | ✓ |
| P7-01 | Skąd pobrać wniosek o indywidualną organizację studiów? | odpowiedz | 11,9 | Formularze: 1 | ✓ |
| P7-02 | Gdzie znajdę podanie o urlop od zajęć? | odpowiedz | 13,0 | Formularze: 1 | ✓ |
| P7-03 | Jaki wniosek złożyć o wpis warunkowy? | odpowiedz | 15,5 | Formularze: 1 | ✓ |
| P7-04 | Skąd wziąć formularz zgody na powtarzanie przedmiotu? | odpowiedz | 12,6 | Formularze: 1 | ✓ |
| P7-05 | Gdzie jest wniosek o przedłużenie terminu złożenia pracy dyplomowej? | odpowiedz | 12,0 | Formularze: 1 | ✓ |
| P7-06 | Skąd pobrać podanie o urlop zdrowotny? | odpowiedz | 13,0 | Formularze: 1 | ✓ |
| P7-07 | Gdzie znajdę wniosek o zmianę tematu pracy dyplomowej? | odpowiedz | 8,2 | Formularze: 1 | ✓ |
| P8-01 | Jak dostać zwolnienie z WF? | odpowiedz | 16,3 |  | ✓ |
| P8-02 | Ile wynosi kara za przetrzymanie książki z biblioteki? | odpowiedz | 12,0 |  | ✓ |
| P8-03 | Gdzie załatwić obiegówkę po obronie? | odpowiedz | 11,1 |  | ✓ |
| P8-04 | Czy CJO prowadzi lektorat z angielskiego dla studentów II stopnia? | odpowiedz | 15,3 |  | ✓ |
| P8-05 | Ile semestrów trwa kształcenie w Szkole Doktorskiej? | odpowiedz | 8,9 | Program studiów: Szkoła Doktorska, szkoła doktorska, stacjonarne, 2026/2027 | ✓ |
| P9-01 | Ile zapłacę za powtarzanie baz danych? | odpowiedz | 18,7 | Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2024/2025; Wyliczenie opłaty | ✓ |
| P9-02 | Ile kosztuje powtarzanie statystyki wielowymiarowej? | odpowiedz | 22,0 | Program studiów: Inżynieria i analiza danych, drugiego stopnia, stacjonarne, 2025/2026; Wyliczenie opłaty | ✓ |
| P9-03 | Ile zapłacę za powtarzanie logistyki produkcji? | odpowiedz | 13,3 | Program studiów: Logistyka, pierwszego stopnia, stacjonarne, 2024/2025; Wyliczenie opłaty | ✓ |
| P9-04 | Ile wynosi opłata za powtarzanie chemii fizycznej? | odpowiedz | 9,0 | Program studiów: Technologia chemiczna, pierwszego stopnia, stacjonarne, 2025/2026; Wyliczenie opłaty | ✓ |
| P9-05 | Ile zapłacę, jeśli będę powtarzać wytrzymałość materiałów? | odpowiedz | 14,4 | Program studiów: Budownictwo, pierwszego stopnia, stacjonarne, 2025/2026; Wyliczenie opłaty | ✓ |
| P9-06 | Ile kosztuje powtórka podstaw zarządzania? | odpowiedz | 7,6 | Program studiów: Zarządzanie i inżynieria produkcji, pierwszego stopnia, stacjonarne, 2025/2026; Wyliczenie opłaty | ✓ |
| P9-07 | Ile zapłacę za powtarzanie fizyki 1? | odpowiedz | 22,0 | Program studiów: Lotnictwo i kosmonautyka, pierwszego stopnia, stacjonarne, 2025/2026; Wyliczenie opłaty | ✓ |
| P9-08 | Ile zapłacę za powtarzanie 30 godzin wykładu? | odpowiedz | 22,0 | Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2024/2025; Wyliczenie opłaty | ✓ |
