# Audyt planów studiów: test na 180+ scenariuszach

Data: 2026-11-09. Scenariusze: `tests/test_scenariuszy_studia.py` (212 scenariuszy w 10 kategoriach), raport generuje `.venv\Scripts\python.exe -I tests/test_scenariuszy_studia.py`.

Scenariusze przechodzą przez cały potok asystenta (rozmowa, profil USOS, analiza pytania, karty danych, kontrole) na prawdziwym magazynie `data/studia.sqlite` i katalogu przepisów z `data/korpus.sqlite`. Model językowy i wyszukiwanie przepisów zastępują atrapy, więc wynik dotyczy danych i logiki (semestr, plan, specjalność, warianty do wyboru, prowadzący, opłaty, zagadnienia, rozmowa), a nie brzmienia odpowiedzi — to sprawdza ewaluacja z Bielikiem (`reports/ewaluacja-przedmioty.md`). Wzorce liczy SQL na tabelach magazynu (przedmioty z bloków wskazanych w scenariuszu, karty, zagadnienia), a stawki są przepisane z zał. 4 zarządzeń o wysokości opłat.

**Wynik: 212 z 212 scenariuszy (100%).**

## Kategorie

| Kategoria | Scenariusze | Zaliczone |
|---|---|---|
| 1. Semestry i cykle | 34 | 34 |
| 2. Specjalności i przedmioty do wyboru | 28 | 28 |
| 3. Przedmioty i nazwy potoczne | 25 | 25 |
| 4. Prowadzący i koordynatorzy | 22 | 22 |
| 5. Opłaty za powtarzanie | 21 | 21 |
| 6. Egzamin dyplomowy, praca dyplomowa, praktyki | 21 | 21 |
| 7. Rozmowy wieloturowe | 20 | 20 |
| 8. Braki w profilu, inne kierunki | 16 | 16 |
| 9. Spójność magazynu (przegląd) | 14 | 14 |
| 10. Dane dla aplikacji (API, panel) | 11 | 11 |

## Wydziały

| Wydział | Scenariusze | Zaliczone |
|---|---|---|
| WEiI | 65 | 65 |
| WZ | 25 | 25 |
| WCh | 12 | 12 |
| WBIŚiA | 18 | 18 |
| WMiFS | 41 | 41 |
| WMT | 10 | 10 |
| WBMiL | 19 | 19 |
| ogólnouczelniane (bez wydziału) | 22 | 22 |

## Anomalie wykryte w audycie i poprawione

- „co mam na 2 semestrze?” nie dawało listy semestru (rozpoznawane były tylko „jakie zajęcia…”) — `studies.semester_request`.
- „Jakie przedmioty prowadzi dr X w tym semestrze?” szło do listy zajęć osoby pytającej; teraz karta „Prowadzący” ma pierwszeństwo, a „w tym semestrze” zawęża przedmioty prowadzącego do bieżącego semestru roczników (`people.teachers_card`).
- Ta sama nazwa kierunku na dwóch wydziałach (Zarządzanie i inżynieria produkcji, Mechanika i budowa maszyn: WBMiL i WMT) — profil z wydziałem WMT dostawał plan WBMiL; teraz wydział z profilu albo skrót w pytaniu („ZIP na WMT”) zawęża programy (`match.programs_for`).
- Opłata: liczba godzin z pytania („30 godzin wykładów”) nie była liczona (godziny × stawka), a przy specjalności z profilu brane były przedmioty innych specjalności (`fees.fee_case`).
- Kontrola liczb: numeracja listy w odpowiedzi („10.”, „11.”) nie jest liczbą bez podstawy (`checks.without_list_numbers`).
- Bez wybranej specjalności przedmioty wspólne są osobno od przedmiotów specjalności, bez sumy godzin i ECTS.
- Przedmioty z literówką w KRK („Zjęcia wybieralne 2”) nie dają fałszywego braku na liście semestru.
- Na telefonie siatka aplikacji rosła do szerokości podpisu przycisku „Twoje studia” (przewijanie w poziomie).
- Pytanie bez stopnia („fizyka 1 na LiK”, „jak zaliczyć fizykę 1 na MiBM”) brało pierwszy program kierunku (II st., z „Fizyką współczesną” albo bez przedmiotu); teraz program, w którego planie przedmiot pasuje — najpierw z numerem z pytania (`match.best_programme`, karta programu i karta przedmiotu).
- Pytanie wymieniające własny kierunek („jakie mam zajęcia w tym semestrze na infie?”) gubiło specjalność, semestr i wydział z profilu — pokazywało przedmioty wszystkich specjalności (`match.studies`).
- „Jakie zajęcia ma dr X?” (szyk z „ma” po „zajęcia”) nie dawało karty „Prowadzący”.
- Studia niestacjonarne dostawały stawkę godzinową z zał. 4 (dotyczy tylko stacjonarnych) — teraz bez stawki, kwotę ustala dziekan.

## Scenariusze

| Id | Kategoria | Wydział | Scenariusz | Pytania | Wynik |
|---|---|---|---|---|---|
| S1-01 | 1 | WEiI | I st., rocznik 2023/2024 → semestr 7 | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S1-02 | 1 | WEiI | I st., rocznik 2024/2025 → semestr 5 | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S1-03 | 1 | WEiI | I st., rocznik 2025/2026 → semestr 3 | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S1-04 | 1 | WEiI | I st., rocznik 2026/2027 → semestr 1 | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S1-05 | 1 | WZ | I st. 6-semestralne, rocznik 2024/2025 → semestr 5 | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S1-06 | 1 | WZ | I st. 6-semestralne, rocznik 2023/2024 — studia już zakończone (semestr 7 > 6) | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S1-07 | 1 | WCh | I st., rocznik 2025/2026 → semestr 3 (specjalność) | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S1-09 | 1 | WMiFS | I st. 6-semestralne, rocznik 2024/2025 → semestr 5 | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S1-11 | 1 | WBMiL | I st. 8-semestralne, rocznik 2023/2024 → semestr 7 (Pilotaż) | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S1-12 | 1 | WBMiL | I st. niestacjonarne 8-semestralne, rocznik 2024/2025 → semestr 5 | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S1-13 | 1 | WEiI | I st. niestacjonarne, rocznik 2023/2024 → semestr 7 | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S1-17 | 1 | WMiFS | II st. 3-semestralne od lata, rocznik 2025/2026 → semestr 2 | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S1-18 | 1 | WEiI | II st. od lata ze specjalnością, rocznik 2025/2026 → semestr 2 | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S1-19 | 1 | WCh | II st. od lata, rocznik 2025/2026 → semestr 2 | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S1-20 | 1 | WBIŚiA | II st. od lata (Architektura), rocznik 2025/2026 → semestr 2 | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S1-22 | 1 | WMiFS | II st. od lata, rocznik 2026/2027 — jeszcze się nie zaczęły | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S1-23 | 1 | WBMiL | II st. od lata, rocznik 2025/2026 → semestr 2 | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S1-24 | 1 | WZ | II st. 4-semestralne od października, rocznik 2025/2026 → semestr 3 | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S1-25 | 1 | WMiFS | II st. 4-semestralne, rocznik 2025/2026 → semestr 3 | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S1-26 | 1 | WZ | II st. 4-semestralne ze specjalnością (pełny plan SK), rocznik 2025/2026 → semestr 3 | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S1-27 | 1 | WBIŚiA | II st. niestacjonarne 4-semestralne, rocznik 2025/2026 → semestr 3 | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S1-33 | 1 | WMT | II st. WMT (ta sama nazwa kierunku co na WBMiL), rocznik 2025/2026 → semestr 2 | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S1-34 | 1 | WCh | I st., rocznik 2024/2025 → semestr 5 (Biochemia stosowana) | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S1-08 | 1 | WBIŚiA | I st. bez specjalności (plan A/B), rocznik 2024/2025 → semestr 5 | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S1-10 | 1 | WMT | I st. 8-semestralne WMT (ta sama nazwa co na WBMiL), rocznik 2025/2026 → semestr 3 | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S1-14 | 1 | WEiI | dzień w semestrze letnim (15.03.2026): rocznik 2025/2026 → semestr 2 | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S1-15 | 1 | WMiFS | dzień w semestrze letnim 2026/27 (10.03.2027): rocznik 2026/2027 → semestr 2 | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S1-16 | 1 | WZ | dodatek specjalnościowy, maj 2026: rocznik 2025/2026 → semestr 2 | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S1-21 | 1 | WMiFS | II st. od lata w marcu 2026 → semestr 1 | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S1-28 | 1 | WEiI | numer semestru w pytaniu: „co mam na 2 semestrze?” | „co mam na 2 semestrze?” | zaliczony |
| S1-29 | 1 | WZ | „Jakie zajęcia są na 6 semestrze?” (Logistyka, BT 2) | „Jakie zajęcia są na 6 semestrze?” | zaliczony |
| S1-30 | 1 | WMiFS | korekta w rozmowie: „ja jestem na 2 semestrze” | „jakie zajęcia mam w tym semestrze?” → „ja jestem na 2 semestrze” | zaliczony |
| S1-31 | 1 | WEiI | etap z USOS (semestr 4) ma pierwszeństwo przed kalendarzem | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S1-32 | 1 | WMiFS | data przyjęcia z USOS w październiku: II st. od zimy → semestr 3 | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S2-01 | 2 | WMiFS | bez specjalności, podgrupa wybieralna: semestr 2 (wybieralny II) | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S2-02 | 2 | WMiFS | rocznik 2026/2027, semestr 2 z pytania | „co mam na 2 semestrze?” | zaliczony |
| S2-03 | 2 | WMiFS | I st. z modułami do wyboru: semestr 5 | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S2-04 | 2 | WMiFS | języki i zajęcia wybieralne: semestr 3 | „Jakie zajęcia są na 3 semestrze?” | zaliczony |
| S2-05 | 2 | WMiFS | II st. z zajęciami wybieralnymi: semestr 2 | „co mam na 2 semestrze?” | zaliczony |
| S2-06 | 2 | WEiI | Elektromobilność: jeden plan, bez wariantów | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S2-07 | 2 | WMT | przedmioty do wyboru w semestrze 5 | „Jakie zajęcia są na 5 semestrze?” | zaliczony |
| S2-08 | 2 | WMT | II st. z grupą do wyboru (literówka w KRK „Predmioty”) | „co mam na 2 semestrze?” | zaliczony |
| S2-09 | 2 | WBIŚiA | plan A/B i moduły specjalnościowe do wyboru | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S2-10 | 2 | WZ | pełny program ramowy (Modern Management) i przedmioty do wyboru | „co mam na 4 semestrze?” | zaliczony |
| S2-11 | 2 | WZ | specjalność, lektoraty i praca dyplomowa do wyboru | „co mam na 3 semestrze?” | zaliczony |
| S2-12 | 2 | WEiI | specjalność AA: tylko jej przedmioty | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S2-13 | 2 | WEiI | specjalność AI: tylko jej przedmioty | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S2-14 | 2 | WEiI | bez wybranej specjalności: przedmioty wszystkich specjalności | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S2-15 | 2 | WBMiL | specjalność Inżynieria spawalnictwa | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S2-16 | 2 | WZ | specjalność BT 3 (część wspólna pominięta — zawarta w pełnych planach) | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S2-17 | 2 | WZ | plan wspólny i dodatek specjalnościowy | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S2-18 | 2 | WZ | pełny plan SK 2 (bez starych kopii części wspólnej) | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S2-19 | 2 | WBMiL | specjalność Pilotaż, semestr 7 | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S2-20 | 2 | WEiI | II st. od lata, specjalność OZ | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S2-21 | 2 | WZ | II st. od lata, specjalność i terminologia w języku obcym do wyboru | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S2-22 | 2 | WMiFS | stary profil z blokiem-podgrupą (2118): pełny plan, nie sama podgrupa | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S2-23 | 2 | WEiI | panel: Informatyka I st. — 4 specjalności | przegląd danych | zaliczony |
| S2-24 | 2 | WZ | panel: dodatki specjalnościowe BW, bez planu wspólnego do wyboru | przegląd danych | zaliczony |
| S2-25 | 2 | WBIŚiA | panel: duplikat „A i B” w KRK — kierunek bez specjalności | przegląd danych | zaliczony |
| S2-26 | 2 | WBMiL | panel: „Programowanie maszyn CNC” to specjalność | przegląd danych | zaliczony |
| S2-27 | 2 | WBMiL | panel: bez „Nowej grupy raportowej” wśród specjalności | przegląd danych | zaliczony |
| S2-28 | 2 | WMiFS | panel: kierunek bez specjalności — plan wspólny | przegląd danych | zaliczony |
| S3-01 | 3 | WEiI | „bazki na infie” | „Kto prowadzi bazki na infie I stopnia, rocznik 2024/2025?” | zaliczony |
| S3-02 | 3 | WMiFS | „analiza 1 na matematyce” | „Ile ECTS ma analiza 1 na matematyce I stopnia, rocznik 2026/2027?” | zaliczony |
| S3-03 | 3 | WEiI | „AiSD na infie” | „Jak zaliczyć AiSD na infie I stopnia, rocznik 2024/2025?” | zaliczony |
| S3-09 | 3 | WBMiL | „fizyka 1 na LiK” | „Ile ECTS ma fizyka 1 na LiK, rocznik 2025/2026?” | zaliczony |
| S3-10 | 3 | WEiI | „numerki na infie” | „Jak zaliczyć numerki na infie I stopnia, rocznik 2026/2027?” | zaliczony |
| S3-11 | 3 | WEiI | „GK na infie” | „Kto uczy GK na infie I stopnia, rocznik 2024/2025?” | zaliczony |
| S3-12 | 3 | WEiI | „dyskretna na infie” | „Czy z dyskretnej jest egzamin na infie I stopnia, rocznik 2025/2026?” | zaliczony |
| S3-13 | 3 | WBIŚiA | „wytrzymałka na budowlance” | „Jak zdać wytrzymałkę na budowlance I stopnia, rocznik 2025/2026?” | zaliczony |
| S3-14 | 3 | WMiFS | „algebra na matmie” | „Ile godzin ma algebra na matmie I stopnia, rocznik 2025/2026?” | zaliczony |
| S3-16 | 3 | WMiFS | nazwa kierunku i przedmiotu w pytaniu | „Ile ECTS ma statystyka wielowymiarowa na inżynierii i analizie danych II stopnia, rocznik 2025/2026?” | zaliczony |
| S3-21 | 3 | WEiI | „na elektryku” | „Ile godzin ma teoria obwodów na elektryku I stopnia, rocznik 2025/2026?” | zaliczony |
| S3-22 | 3 | WCh | „na chemii” | „Jak zaliczyć chemię fizyczną na chemii I stopnia, rocznik 2025/2026?” | zaliczony |
| S3-23 | 3 | WCh | „na biotechu” | „Jakie są wymagania wstępne do mikrobiologii ogólnej na biotechu I stopnia, rocznik 2025/2026?” | zaliczony |
| S3-24 | 3 | WBMiL | „na mechatronice” | „Ile ECTS ma termodynamika na mechatronice I stopnia, rocznik 2026/2027?” | zaliczony |
| S3-25 | 3 | WBMiL | „fizyka 1 na MiBM” bez stopnia | „Jak zaliczyć fizykę 1 na MiBM, rocznik 2025/2026?” | zaliczony |
| S3-04 | 3 | WEiI | „SO” z profilu USOS | „Czy z SO jest egzamin?” | zaliczony |
| S3-05 | 3 | WEiI | „AiR” — program kierunku | „Ile trwa AiR?” | zaliczony |
| S3-06 | 3 | WEiI | „EiT” — program kierunku | „Ile semestrów ma EiT?” | zaliczony |
| S3-07 | 3 | WMT | „ZIP” — program kierunku | „Ile godzin praktyki zawodowej jest na ZIP?” | zaliczony |
| S3-08 | 3 | WBMiL | „1 semestr MiBM” — pełna lista semestru | „Jakie przedmioty są na 1 semestrze MiBM I stopnia, rocznik 2026/2027?” | zaliczony |
| S3-15 | 3 | WMiFS | „bazy danych na analizie danych” — przedmiot z planu | „W którym semestrze są bazy danych na analizie danych I stopnia, rocznik 2024/2025?” | zaliczony |
| S3-17 | 3 | WMiFS | nazwa kierunku w pytaniu o własne zajęcia nie wybiera przedmiotów | „jakie mam zajęcia w tym semestrze na analizie danych?” | zaliczony |
| S3-18 | 3 | WEiI | „3 semestr informatyki” — pełna lista wszystkich specjalności | „Jakie zajęcia są na 3 semestrze informatyki I stopnia, rocznik 2024/2025?” | zaliczony |
| S3-19 | 3 | WEiI | „na infie” w pytaniu o bieżący semestr z profilu ze specjalnością | „Jakie zajęcia mam w tym semestrze na infie I stopnia?” | zaliczony |
| S3-20 | 3 | WBIŚiA | „co mam na 1 semestrze na budowlance” | „co mam na 1 semestrze na budowlance I stopnia, rocznik 2026/2027?” | zaliczony |
| S4-01 | 4 | WEiI | koordynator przedmiotu z kierunku i rocznika w pytaniu | „Kto jest koordynatorem przedmiotu Bazy danych na informatyce I stopnia, rocznik 2024/2025?” | zaliczony |
| S4-02 | 4 | WCh | prowadzący (WCh) | „Kto prowadzi mikrobiologię ogólną na biotechnologii I stopnia, rocznik 2025/2026?” | zaliczony |
| S4-03 | 4 | WBIŚiA | prowadzący (WBIŚiA) | „Kto prowadzi mechanikę budowli na budownictwie I stopnia, rocznik 2025/2026?” | zaliczony |
| S4-05 | 4 | WEiI | dwóch koordynatorów na karcie | „Kto uczy teorii obwodów na elektrotechnice I stopnia, rocznik 2025/2026?” | zaliczony |
| S4-06 | 4 | WCh | dwóch koordynatorów (WCh) | „Kto prowadzi chemię fizyczną na technologii chemicznej I stopnia, rocznik 2025/2026?” | zaliczony |
| S4-07 | 4 | WZ | prowadzący (WZ) | „Kto prowadzi rachunkowość finansową na zarządzaniu I stopnia, rocznik 2024/2025?” | zaliczony |
| S4-08 | 4 | WBMiL | prowadzący (WBMiL) | „Kto prowadzi termodynamikę na lotnictwie I stopnia, rocznik 2026/2027?” | zaliczony |
| S4-09 | 4 | WMiFS | koordynator (WMiFS) | „Kto jest koordynatorem algebry liniowej na matematyce I stopnia, rocznik 2025/2026?” | zaliczony |
| S4-10 | 4 | WBMiL | prowadzący (mechatronika) | „Kto prowadzi wytrzymałość materiałów na mechatronice I stopnia, rocznik 2026/2027?” | zaliczony |
| S4-04 | 4 | WMiFS | koordynator z profilu USOS | „Kto jest koordynatorem statystyki wielowymiarowej?” | zaliczony |
| S4-11 | 4 | WEiI | przedmioty osoby (nazwisko z tytułem) | „Jakie przedmioty prowadzi dr hab. Strzałka?” | zaliczony |
| S4-12 | 4 | WMiFS | nazwisko w dopełniaczu | „Czego uczy prof. Górnickiego?” | zaliczony |
| S4-14 | 4 | WEiI | imię zawęża osoby o tym samym nazwisku | „Jakie przedmioty prowadzi dr inż. Bartosz Trybus?” | zaliczony |
| S4-15 | 4 | WMiFS | magister — prowadząca zajęcia | „Z czym ma zajęcia mgr inż. Joanna Rysz?” | zaliczony |
| S4-16 | 4 | WEiI | przedmioty osoby w bieżącym semestrze | „Jakie przedmioty prowadzi dr hab. Strzałka w tym semestrze?” | zaliczony |
| S4-17 | 4 | WMiFS | „koordynuje” | „Jakie przedmioty koordynuje prof. Olszowy?” | zaliczony |
| S4-18 | 4 | WCh | mgr Strzałka (tytuł zawęża) | „Jakie przedmioty prowadzi mgr Strzałka?” | zaliczony |
| S4-13 | 4 | WEiI | trzy osoby o tym samym nazwisku — dopytanie o osobę | „Jakie zajęcia ma dr Trybus?” | zaliczony |
| S4-19 | 4 | PRz | nieznane nazwisko — bez wymyślonej karty | „Jakie przedmioty prowadzi dr Zażółćgęślak?” | zaliczony |
| S4-20 | 4 | WMiFS | przedmiot bez kierunku — karty o tej nazwie | „Kto prowadzi historię matematyki?” | zaliczony |
| S4-21 | 4 | WEiI | „bazy danych” bez kierunku — tylko karty o dokładnie tej nazwie | „Kto jest koordynatorem przedmiotu bazy danych?” | zaliczony |
| S4-22 | 4 | WMiFS | koordynator bez kierunku | „Kto uczy statystyki wielowymiarowej?” | zaliczony |
| S5-01 | 5 | WEiI | przedmiot i rocznik w pytaniu | „Ile zapłacę za powtarzanie baz danych na informatyce I stopnia, rocznik 2024/2025?” | zaliczony |
| S5-02 | 5 | WEiI | nowa stawka 2026/2027 | „Ile zapłacę za powtarzanie baz danych na informatyce I stopnia, rocznik 2026/2027?” | zaliczony |
| S5-07 | 5 | WZ | stawka WZ | „Ile kosztuje powtarzanie rachunkowości finansowej na zarządzaniu I stopnia, rocznik 2024/2025?” | zaliczony |
| S5-08 | 5 | WCh | stawka WCh | „Ile kosztuje powtarzanie chemii fizycznej na technologii chemicznej I stopnia, rocznik 2025/2026?” | zaliczony |
| S5-09 | 5 | WMiFS | stawka WMiFS 2026/2027 | „Ile kosztuje powtarzanie algebry liniowej na matematyce I stopnia, rocznik 2026/2027?” | zaliczony |
| S5-11 | 5 | WBMiL | stawka WBMiL | „Ile zapłacę za powtarzanie fizyki 1 na lotnictwie I stopnia, rocznik 2025/2026?” | zaliczony |
| S5-12 | 5 | WBIŚiA | stawka WBIŚiA 2026/2027 | „Ile zapłacę za powtarzanie mechaniki budowli na budownictwie I stopnia, rocznik 2026/2027?” | zaliczony |
| S5-20 | 5 | WEiI | rocznik 2023/2024 | „Ile zapłacę za powtarzanie grafiki komputerowej na informatyce I stopnia, rocznik 2023/2024?” | zaliczony |
| S5-10 | 5 | WMT | ZIP na WMT (skrót wydziału w pytaniu) | „Ile zapłacę za powtarzanie termodynamiki na ZIP na WMT, rocznik 2025/2026?” | zaliczony |
| S5-03 | 5 | PRz | ECTS bez rocznika i kierunku — dopytanie o brakujące dane | „Mam 2 niezdane przedmioty po 5 ECTS — ile zapłacę?” | zaliczony |
| S5-04 | 5 | WEiI | ECTS z profilem: stawka bez kwoty, opłata nie zależy od ECTS | „Mam 2 niezdane przedmioty po 5 ECTS — ile zapłacę?” | zaliczony |
| S5-05 | 5 | WEiI | liczba godzin w pytaniu: 30 godz. × stawka | „Ile kosztuje powtarzanie 30 godzin wykładów z matematyki na informatyce I stopnia dla rocznika 2025/2026?” | zaliczony |
| S5-06 | 5 | WBIŚiA | 45 h ćwiczeń z fizyki (WBIŚiA) | „Ile zapłacę za powtarzanie 45 h ćwiczeń z fizyki na budownictwie I stopnia, rocznik 2024/2025?” | zaliczony |
| S5-13 | 5 | WEiI | studia niestacjonarne — kwotę ustala dziekan | „Ile zapłacę za powtarzanie baz danych na informatyce niestacjonarnej I stopnia, rocznik 2024/2025?” | zaliczony |
| S5-14 | 5 | WEiI | cykl 2020/2021 — inna zasada, bez stawki godzinowej | „Ile zapłacę za powtarzanie baz danych na informatyce I stopnia, rocznik 2020/2021?” | zaliczony |
| S5-15 | 5 | WEiI | przedmiot z profilu USOS | „Ile zapłacę za powtarzanie systemów operacyjnych?” | zaliczony |
| S5-16 | 5 | WMiFS | wariant do wyboru (podgrupa wybieralna) | „Ile zapłacę za powtarzanie historii matematyki?” | zaliczony |
| S5-17 | 5 | WEiI | „warunek z baz danych” z profilu | „Ile zapłacę za warunek z baz danych?” | zaliczony |
| S5-18 | 5 | WEiI | same ECTS przy profilu: bez przeliczania ECTS na godziny | „Ile kosztuje powtarzanie przedmiotu za 10 ECTS?” | zaliczony |
| S5-19 | 5 | PRz | rocznik bez wydziału — stawki wszystkich wydziałów | „Ile kosztuje powtarzanie zajęć dla rocznika 2025/2026?” | zaliczony |
| S5-21 | 5 | WZ | specjalność BT 3 z profilu: „e-commerce” to przedmiot tej specjalności, nie BT 2 | „Ile zapłacę za powtarzanie e-commerce?” | zaliczony |
| S6-01 | 6 | WEiI | obrona inżynierska | „Jakie są zagadnienia na obronę inżynierską na informatyce?” | zaliczony |
| S6-02 | 6 | WZ | egzamin magisterski | „Jakie są zagadnienia na egzamin magisterski na zarządzaniu?” | zaliczony |
| S6-03 | 6 | WZ | egzamin dyplomowy I st. | „Jakie są zagadnienia na egzamin dyplomowy na logistyce I stopnia?” | zaliczony |
| S6-05 | 6 | WBIŚiA | II st. budownictwa | „Jakie są zagadnienia na egzamin dyplomowy na budownictwie II stopnia?” | zaliczony |
| S6-06 | 6 | WCh | I st. technologii chemicznej | „Jakie są zagadnienia na egzamin dyplomowy na technologii chemicznej I stopnia?” | zaliczony |
| S6-07 | 6 | WBMiL | zagadnienia bez stopnia w źródle (WBMiL) | „Jakie są zagadnienia na egzamin dyplomowy na mechanice i budowie maszyn I stopnia?” | zaliczony |
| S6-08 | 6 | WMiFS | II st. matematyki | „Jakie są zagadnienia na egzamin dyplomowy na matematyce II stopnia?” | zaliczony |
| S6-09 | 6 | WBIŚiA | II st. architektury | „Jakie są zagadnienia na egzamin dyplomowy na architekturze II stopnia?” | zaliczony |
| S6-11 | 6 | WBMiL | I st. lotnictwa | „Jakie są zagadnienia na egzamin dyplomowy na lotnictwie I stopnia?” | zaliczony |
| S6-12 | 6 | WMiFS | II st. analizy danych | „Jakie są zagadnienia na egzamin dyplomowy na inżynierii i analizie danych II stopnia?” | zaliczony |
| S6-21 | 6 | WMT | I st. ZIP (WMT) | „Jakie są zagadnienia na egzamin dyplomowy na ZIP na WMT?” | zaliczony |
| S6-04 | 6 | WZ | zagadnienia z profilu USOS | „Jakie są zagadnienia na egzamin dyplomowy?” | zaliczony |
| S6-20 | 6 | WBMiL | zagadnienia II st. z profilu (WBMiL, źródło bez stopnia) | „Jakie są zagadnienia na egzamin dyplomowy?” | zaliczony |
| S6-10 | 6 | WBIŚiA | kierunek bez zagadnień — bez wymyślonej listy | „Jakie są zagadnienia na egzamin dyplomowy na Civil engineering?” | zaliczony |
| S6-13 | 6 | PRz | praca dyplomowa (przepisy): „Kto może być promotorem?” | „Kto może być promotorem?” | zaliczony |
| S6-14 | 6 | PRz | praca dyplomowa (przepisy): „Czy mogę zmienić promotora?” | „Czy mogę zmienić promotora?” | zaliczony |
| S6-15 | 6 | WZ | wydział z pytania w wyszukiwaniu: „Jakie są zasady praktyk na WZ?” | „Jakie są zasady praktyk na WZ?” | zaliczony |
| S6-17 | 6 | WEiI | wydział z pytania w wyszukiwaniu: „Jakie są zasady praktyk na WEiI?” | „Jakie są zasady praktyk na WEiI?” | zaliczony |
| S6-19 | 6 | WMiFS | wydział z pytania w wyszukiwaniu: „Gdzie złożyć pracę dyplomową na WMiFS?” | „Gdzie złożyć pracę dyplomową na WMiFS?” | zaliczony |
| S6-16 | 6 | WZ | dokumenty przed praktyką — formularze wydziału kierunku | „Jakie dokumenty muszę złożyć przed praktyką na logistyce?” | zaliczony |
| S6-18 | 6 | WEiI | praktyka zawodowa w programie | „Ile trwa praktyka zawodowa na informatyce I stopnia, rocznik 2024/2025?” | zaliczony |
| S7-01 | 7 | PRz | czesne bez rocznika — dopytanie | „Ile płacę za semestr?” | zaliczony |
| S7-02 | 7 | WEiI | odpowiedź na dopytanie: kierunek i rocznik | „Ile płacę za semestr?” → „To kierunek Informatyka, rocznik 2024/2025” | zaliczony |
| S7-03 | 7 | WEiI | trzecia tura: inny semestr bez zgubienia kierunku i rocznika | „Ile płacę za semestr?” → „To kierunek Informatyka, rocznik 2024/2025” → „A na drugim semestrze jak to wyglądało?” | zaliczony |
| S7-04 | 7 | PRz | opłata bez rocznika — dopytanie o wszystko naraz | „Ile zapłacę za powtarzanie baz danych?” | zaliczony |
| S7-05 | 7 | WEiI | odpowiedź na dopytanie o opłatę | „Ile zapłacę za powtarzanie baz danych?” → „2024/2025, informatyka I stopnia” | zaliczony |
| S7-06 | 7 | WEiI | trzecia tura: inny rocznik | „Ile zapłacę za powtarzanie baz danych?” → „2024/2025, informatyka I stopnia” → „A dla rocznika 2026/2027?” | zaliczony |
| S7-07 | 7 | WMiFS | rozmowa o semestrach, tura 1: semestr 2 | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S7-08 | 7 | WMiFS | rozmowa o semestrach, tura 2: semestr 2 | „jakie zajęcia mam w tym semestrze?” → „ja jestem na 2 semestrze” | zaliczony |
| S7-09 | 7 | WMiFS | rozmowa o semestrach, tura 3: semestr 1 | „jakie zajęcia mam w tym semestrze?” → „ja jestem na 2 semestrze” → „a na pierwszym?” | zaliczony |
| S7-10 | 7 | WMiFS | rozmowa o semestrach, tura 4: semestr 3 | „jakie zajęcia mam w tym semestrze?” → „ja jestem na 2 semestrze” → „a na pierwszym?” → „a na trzecim semestrze?” | zaliczony |
| S7-11 | 7 | WEiI | „a na czwartym?” zachowuje kierunek z pierwszego pytania | „Jakie przedmioty są na 3 semestrze informatyki I stopnia, rocznik 2024/2025?” → „a na czwartym?” | zaliczony |
| S7-12 | 7 | WBIŚiA | zmiana kierunku w rozmowie (architektura zamiast informatyki) | „Ile semestrów trwa informatyka I stopnia?” → „A jak to wygląda na architekturze?” | zaliczony |
| S7-13 | 7 | WEiI | „chodzi o 4 semestr” po pytaniu o bieżący semestr | „jakie zajęcia mam w tym semestrze?” → „chodzi o 4 semestr” | zaliczony |
| S7-14 | 7 | WEiI | druga tura o innym przedmiocie (koordynator) | „Kto prowadzi bazy danych na informatyce I stopnia, rocznik 2024/2025?” → „a systemy operacyjne?” | zaliczony |
| S7-15 | 7 | PRz | dopytanie o opłatę, odpowiedź samym rocznikiem | „Ile zapłacę za powtarzanie baz danych?” → „2024/2025” | zaliczony |
| S7-16 | 7 | WEiI | „a w tym semestrze?” — zajęcia prowadzącego teraz | „Jakie przedmioty prowadzi dr hab. Strzałka?” → „a w tym semestrze?” | zaliczony |
| S7-17 | 7 | WMiFS | po liście semestru pytanie o przedmiot — karta przedmiotu, nie lista | „jakie zajęcia mam w tym semestrze?” → „Ile ECTS ma statystyka wielowymiarowa?” | zaliczony |
| S7-18 | 7 | WEiI | „jestem na drugim semestrze” ze specjalnością z profilu | „jakie zajęcia mam w tym semestrze?” → „jestem na drugim semestrze” | zaliczony |
| S7-19 | 7 | WMiFS | „co mam na 2 semestrze?”, potem „a na trzecim?” | „co mam na 2 semestrze?” → „a na trzecim?” | zaliczony |
| S7-20 | 7 | WZ | II st. bez specjalności: „ja jestem na 4 semestrze” | „jakie zajęcia mam w tym semestrze?” → „ja jestem na 4 semestrze” | zaliczony |
| S8-01 | 8 | PRz | bez profilu i kierunku — bez wymyślonej listy | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S8-02 | 8 | WBIŚiA | student informatyki pyta o architekturę — kierunek z pytania | „Jakie przedmioty są na 1 semestrze architektury I stopnia?” | zaliczony |
| S8-03 | 8 | WBIŚiA | inny kierunek w pytaniu o program | „Ile semestrów trwa architektura?” | zaliczony |
| S8-04 | 8 | WEiI | profil wyłączony | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S8-05 | 8 | WEiI | rocznik poprawiony w „Twoje studia” (2025/2026) | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S8-06 | 8 | PRz | kierunek spoza KRK (Fizyka techniczna) — bez karty | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S8-07 | 8 | WEiI | semestr i rocznik z pytania przed etapem z USOS | „Jakie przedmioty są na 3 semestrze informatyki I stopnia dla rocznika 2025/2026?” | zaliczony |
| S8-08 | 8 | WEiI | II stopień w pytaniu, rocznik profilu bez II stopnia — bez listy I stopnia | „jakie zajęcia mam w tym semestrze na II stopniu?” | zaliczony |
| S8-09 | 8 | WEiI | profil bez rocznika — prośba o semestr | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S8-10 | 8 | WEiI | rocznik wybrany w aplikacji inny niż w profilu — semestr z kalendarza | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S8-11 | 8 | WEiI | bez profilu: semestr z pytania, najnowszy cykl (zaznaczony) | „co mam na 2 semestrze informatyki I stopnia?” | zaliczony |
| S8-12 | 8 | WMiFS | rocznik II st., który się jeszcze nie zaczął | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S8-13 | 8 | WZ | studia zakończone (rocznik 2023/2024, 6 semestrów) | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S8-14 | 8 | WEiI | nazwa kierunku z USOS inna niż w KRK — kierunek z id programu | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S8-15 | 8 | PRz | Szkoła Doktorska: semestr 5 rocznika 2024/2025 | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S8-16 | 8 | WMT | profil WMT: ZIP z WMT, nie z WBMiL | „jakie zajęcia mam w tym semestrze?” | zaliczony |
| S9-WEiI-plan | 9 | WEiI | plan każdego semestru z bloków programu i tego samego cyklu, warianty osobno | przegląd danych | zaliczony |
| S9-WEiI-bloki | 9 | WEiI | rodzaje bloków: plan albo co najmniej dwie specjalności, suma ECTS semestru | przegląd danych | zaliczony |
| S9-WZ-plan | 9 | WZ | plan każdego semestru z bloków programu i tego samego cyklu, warianty osobno | przegląd danych | zaliczony |
| S9-WZ-bloki | 9 | WZ | rodzaje bloków: plan albo co najmniej dwie specjalności, suma ECTS semestru | przegląd danych | zaliczony |
| S9-WCh-plan | 9 | WCh | plan każdego semestru z bloków programu i tego samego cyklu, warianty osobno | przegląd danych | zaliczony |
| S9-WCh-bloki | 9 | WCh | rodzaje bloków: plan albo co najmniej dwie specjalności, suma ECTS semestru | przegląd danych | zaliczony |
| S9-WBIŚiA-plan | 9 | WBIŚiA | plan każdego semestru z bloków programu i tego samego cyklu, warianty osobno | przegląd danych | zaliczony |
| S9-WBIŚiA-bloki | 9 | WBIŚiA | rodzaje bloków: plan albo co najmniej dwie specjalności, suma ECTS semestru | przegląd danych | zaliczony |
| S9-WMiFS-plan | 9 | WMiFS | plan każdego semestru z bloków programu i tego samego cyklu, warianty osobno | przegląd danych | zaliczony |
| S9-WMiFS-bloki | 9 | WMiFS | rodzaje bloków: plan albo co najmniej dwie specjalności, suma ECTS semestru | przegląd danych | zaliczony |
| S9-WMT-plan | 9 | WMT | plan każdego semestru z bloków programu i tego samego cyklu, warianty osobno | przegląd danych | zaliczony |
| S9-WMT-bloki | 9 | WMT | rodzaje bloków: plan albo co najmniej dwie specjalności, suma ECTS semestru | przegląd danych | zaliczony |
| S9-WBMiL-plan | 9 | WBMiL | plan każdego semestru z bloków programu i tego samego cyklu, warianty osobno | przegląd danych | zaliczony |
| S9-WBMiL-bloki | 9 | WBMiL | rodzaje bloków: plan albo co najmniej dwie specjalności, suma ECTS semestru | przegląd danych | zaliczony |
| S10-01 | 10 | PRz | karta semestru: suma 430 godz. i 30 ECTS, 2 warianty z pozycją planu | przegląd danych | zaliczony |
| S10-02 | 10 | PRz | karta semestru bez specjalności: bez sumy, przedmioty z nazwą specjalności | przegląd danych | zaliczony |
| S10-03 | 10 | PRz | panel FDP: bez specjalności, plan wspólny, 3 semestry, wyliczony 2 | przegląd danych | zaliczony |
| S10-04 | 10 | PRz | panel EF: 4 specjalności, 7 semestrów, wyliczony 5 | przegląd danych | zaliczony |
| S10-05 | 10 | PRz | panel: semestr wybrany w „Twoje studia” | przegląd danych | zaliczony |
| S10-06 | 10 | PRz | panel z etapem z USOS: źródło „USOS” | przegląd danych | zaliczony |
| S10-07 | 10 | PRz | karta „Prowadzący”: osoba i kierunki przedmiotów | przegląd danych | zaliczony |
| S10-08 | 10 | PRz | karta „Prowadzący” bez kierunku: koordynatorzy przedmiotu | przegląd danych | zaliczony |
| S10-09 | 10 | PRz | API: semestr 0–12, 13 odrzucony | przegląd danych | zaliczony |
| S10-10 | 10 | PRz | ciasteczko profilu: semestr spoza zakresu pominięty | przegląd danych | zaliczony |
| S10-11 | 10 | PRz | panel profilu wyłączonego | przegląd danych | zaliczony |
