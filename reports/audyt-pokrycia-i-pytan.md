# Audyt pokrycia dokumentów i pytań: użytkownicy z kontem USOS PRz

Data: 8.11.2026. Zakres: luki w korpusie, integracja z USOS i KRK, typowe pytania studentów, doktorantów i pracowników.
W tym kroku nie zmieniano bazy ani kodu produkcyjnego. Jedyna zmiana to wiersz „Użytkownicy” w `PLAN.md`.

**Kto korzysta.** Asystent jest tylko dla osób z kontem USOS PRz: studentów, doktorantów i pracowników.
Kandydaci spoza uczelni nie mają dostępu. Rekrutacja dotyczy więc tylko studentów PRz, którzy idą na II stopień, na drugi kierunek albo do Szkoły Doktorskiej.

**Źródła dowodów.**
- **Baza `data/korpus.sqlite`.** Przepisy obowiązujące 8.11.2026, tabela `refs`, wyszukiwanie wzorców tematycznych.
- **Strony uczelni.** BIP, w.prz.edu.pl, cjo, csa, biblio i bon.prz.edu.pl, krk.prz.edu.pl.
- **Publiczna dokumentacja USOS API PRz.** `services/apiref/*`, bez kluczy i tokenów.
- **24 pytania kontrolne przez prawdziwego asystenta.** Dzień 8.11.2026, wyniki w tabeli niżej.

Skrypty i surowe wyniki leżą w katalogu tymczasowym sesji i nie trafiają do repozytorium.

## Najważniejsze wnioski

1. **Rdzeń jest pokryty dobrze.** Regulamin studiów, świadczeń, opłat, SD, pracy i wynagradzania odpowiadają na pytania o:
   - warunek (dług dopuszczalny), wznowienie, przeniesienie, urlopy, IOS, wynik na dyplomie;
   - legitymację, łączenie stypendiów, próg dochodu, pensum, ocenę okresową i urlop naukowy.

   W pytaniach kontrolnych z tych obszarów (20) 14 odpowiedzi było trafnych, a 3 częściowo trafne.
2. **Cztery luki dają odmowę.** Dotyczą zasad jednostek ogólnouczelnianych, czyli spraw codziennych:
   - **lektoraty i certyfikaty** — CJO;
   - **WF i zwolnienia** — CSA;
   - **biblioteka** — Regulamin CIB;
   - **obiegówka.**

   Pierwsze trzy mają publiczne, tekstowe dokumenty do dodania. Obiegówka nie ma dokumentu ogólnouczelnianego.
3. **Pytania z liczbą lub osobą potrzebują danych spoza aktów.** Chodzi o kierunek, cykl, wydział i liczbę godzin przedmiotu.
   - Przykład: opłata za powtarzanie to **liczba godzin × stawka godzinowa wydziału w cyklu** (zasady-oplat § 16, zarządzenie o wysokości opłat zał. 4).
   - Do pytania „2 przedmioty po 5 ECTS” potrzebne są godziny z programu studiów i wydział z profilu. Same ECTS nie wystarczą.

   USOS (`progs/student`) i programy studiów z BIP dostarczają dokładnie te dane.
4. **Trzy błędy logiki odpowiedzi** (sekcja 4) są ważniejsze niż kolejne dokumenty:
   - **Przepis odsyłający.** Formuła „osoba, o której mowa w ust. 1” została zastosowana do studenta. Ubezpieczenie zdrowotne: art. 325 dotyczy cudzoziemców zatrudnionych w uczelni.
   - **Reguła ogólna przed wyjątkiem.** Odpowiedź o legitymacji po obronie inżynierki zaczyna się od reguły ogólnej, a wyjątek z 31 października jest dopiero na końcu.
   - **Brak rozróżnienia grupy osób.** Pytanie „Czy mogę zmienić promotora?” dostało odpowiedź z Regulaminu SD zamiast § 48 ust. 6 Regulaminu studiów.
5. **KRK nie jest publiczne.** Strona przekierowuje do logowania CAS. Publiczne odpowiedniki to uchwały Senatu „w sprawie ustalenia programów studiów” w BIP, w PDF, w podziale na wydział i cykl.

   Te dane nie powinny trafiać do indeksu wyszukiwania. Należy je trzymać w osobnym, strukturalnym magazynie z kluczem (kierunek, stopień, forma, cykl).

## Pytania kontrolne (24, dzień 8.11.2026)

Ocena „trafna / częściowo / błędna” odnosi się do zgodności z treścią przepisów w bazie. Sprawdzono ją ręcznie przy każdym pytaniu.

| # | Pytanie | Wynik | Ocena i uwagi |
|---|---|---|---|
| 1 | Mam warunek z matematyki, czy przejdę na następny semestr? | odpowiedź | **częściowo** — jako [1] zacytowany Regulamin studiów **podyplomowych** § 28; „8 ECTS” poprawnie (§ 42 ust. 2), ale brak § 42 ust. 3 (zajęcia kontynuowane), ust. 5 (dwa semestry na uzupełnienie) i ust. 9 (opłata); bezsensowne podpytanie „zasady dotyczące warunków na PRz” |
| 2 | Ile wynosi dopuszczalny dług ECTS? | odpowiedź | trafna (§ 42 ust. 2) |
| 3 | 2 niezdane przedmioty po 5 ECTS — ile zapłacę (stacjonarne)? | dopytanie o cykl | poprawne dopytanie, ale niewystarczające: po podaniu cyklu nadal brak wydziału i liczby godzin (opłata = godziny × stawka) |
| 4 | Dochód 1800 zł na osobę — czy łapię się na socjalne? | odpowiedź | trafna (próg 2099,7 zł w 2026/2027); brakuje kwoty z progu 823,01–2099,7 zł → 1480 zł/mies. (porozumienie, sem. zimowy) |
| 5 | Urlop zdrowotny a nieuwarunkowany | odpowiedź | trafna (§ 46 ust. 3 i 8); wyszukiwanie zaczęło od Regulaminu pracy § 41 (urlop dla poratowania zdrowia pracownika) — w regulaminie studiów to „urlop chorobowy” |
| 6 | Urlop krótkoterminowy a dziekanka | odpowiedź | trafna (§ 46 ust. 2, 11, 14) |
| 7 | Stypendium rektora i socjalne jednocześnie | odpowiedź | trafna (38%, § 16) |
| 8 | Po inżynierce — stypendium rektora na magisterce? | odpowiedź | **częściowo** — warunki z § 31 ust. 4 („spełni **odpowiednio** następujące warunki”) potraktowane jako łączne; właściwy jest pkt 2 (I rok II stopnia, kryteria spełnione na ostatnim roku I stopnia); kontrola wykryła cytat nieobecny w przepisie |
| 9 | Drugi kierunek a stypendium socjalne | odpowiedź | trafna (§ 7) |
| 10 | Straciłem pracę — wyższe socjalne? | odpowiedź | trafna co do trybu (dochód utracony, § 27) |
| 11 | Jak wznowić studia po skreśleniu? | odpowiedź | trafna (§ 45) |
| 12 | Stacjonarne → niestacjonarne | odpowiedź | trafna (§ 23) |
| 13 | Ile kosztuje duplikat legitymacji? | odpowiedź | trafna (33 zł, rozporządzenie § 36) |
| 14 | Czy legitymacja jest ważna po obronie inżynierki? | odpowiedź | **częściowo** — najpierw „przestaje być ważna”, dopiero na końcu wyjątek: absolwent I stopnia do 31 października (Regulamin § 10 ust. 4); powinno być odwrotnie |
| 15 | Czy uczelnia zgłasza studenta do ubezpieczenia zdrowotnego? | odpowiedź | **błędna podstawa** — art. 325 ust. 2 dotyczy „osoby, o której mowa w ust. 1”, czyli cudzoziemca zatrudnionego w uczelni; zasady zgłaszania studentów są w ustawie o świadczeniach opieki zdrowotnej, której nie ma w korpusie |
| 16 | Jak oblicza się wynik studiów na dyplomie? | odpowiedź | trafna (§ 53 ust. 3–5) |
| 17 | Czy mogę zmienić promotora? | odpowiedź | **niewłaściwa grupa** — odpowiedź dla doktoranta (Regulamin SD § 13); dla studenta: § 48 ust. 6 („za zgodą dziekana”) |
| 18 | Zwolnienie lekarskie — jak zaliczyć WF? | odmowa | luka w korpusie (CSA) |
| 19 | Nieoddana książka w terminie | odmowa | luka w korpusie (Regulamin CIB) |
| 20 | Jak rozliczyć obiegówkę po obronie? | odmowa | brak dokumentu ogólnouczelnianego |
| 21 | Czy FCE zwalnia z egzaminu B2? | odmowa | luka w korpusie (CJO) |
| 22 | Pensum adiunkta | odpowiedź | trafna (240 / 360 godz., Regulamin pracy § 23) |
| 23 | Jak często ocena okresowa NA? | odpowiedź | trafna (art. 128, statut § 61); kryteria i tryb — luka |
| 24 | Komu przysługuje płatny urlop naukowy? | odpowiedź | trafna (art. 130–131, Regulamin pracy § 41) |

Podsumowanie wyników:
- **14 trafnych** i 3 częściowe w obszarach pokrytych.
- **1 błędna podstawa** (ubezpieczenie) i 1 niewłaściwa grupa (promotor).
- **4 odmowy**, wszystkie zgodne ze stanem korpusu.
- **1 poprawne dopytanie**, które nie prowadzi jednak do odpowiedzi.

---

## 1. Brakujące dokumenty dostępne w sieci (do dodania)

**Priorytety:**
- **P1** — częste pytania, dziś odmowa, dokument publiczny i tekstowy;
- **P2** — rzadsze pytania albo dokument wymagający obróbki;
- **P3** — dla kompletności.

Każdy dokument przechodzi pełną ścieżkę z `PLAN.md`: sources.yaml, pobranie, podział na przepisy, wersje, a potem ewaluacja.

| Prio. | Dokument | URL | Forma | Obsłuży pytania |
|---|---|---|---|---|
| P1 | **Regulamin Centrum Informacji Bibliotecznej (CIB)** — zał. do zarządzenia nr 118/2024 z 6.12.2024 | https://biblio.prz.edu.pl/fcp/4GBUKOQtTKlQhbx08SlkTUgdQX2o8DAoHNiwFE1xVT35BG1gnBVcoFW8SBDRKHg/13/code_BAVwbJQ1MLE1wBEQoGhkfBlAHXTgg/regulamin_cib-1.pdf | PDF, 13 s., warstwa tekstowa | limity (§ 7: pracownicy 50, studenci / doktoranci / podyplomowi 25, osoby z UR 10), ważność konta (§ 4), prolongata i blokada konta przy zwłoce (§ 11 — **bez opłat dziennych**), zgubienie książki (§ 12: odkupienie), opłata 15 zł za uszkodzoną etykietę; pyt. 19 |
| P1 | **Egzamin lektoratowy B2 (CJO)** — strona z zasadami egzaminu | https://cjo.prz.edu.pl/egzaminy-uczelniane/lektoratowe | HTML | termin (pierwszy dzień sesji, 70 min), punktacja (max 80, zaliczenie od 48, skala ocen), poprawka i egzamin komisyjny, certyfikat B2+ zwalnia z egzaminu, **nie z zajęć**; pyt. 21 |
| P1 | CJO: wybór języka na studiach II stopnia | https://cjo.prz.edu.pl/studenci/wybor-jezyka-obcego-na-studiach-uzupelniajacych | HTML | studenci PRz idący na II stopień |
| P1 | **Wychowanie fizyczne i Alternatywne Formy WF (CSA)** | https://csa.prz.edu.pl/dydaktyka/wychowanie-fizyczne ; https://csa.prz.edu.pl/dydaktyka/wychowanie-fizyczne/alternatywne-formy-wychowania-fizycznego | HTML | WF obowiązkowy (30/15/10 godz., zaliczenie na ocenę, 0 ECTS), niezaliczenie = powtarzanie z opłatą, **brak całkowitego zwolnienia** — AFWF dla osób ze wsparciem BON lub zwolnieniem lekarskim > 3 tyg. (Pracownia Usprawniania Ruchowego, „Zdrowy kręgosłup”); pyt. 18 |
| P2 | Regulamin CSA — zarządzenie nr 21/2021 (wg opisu w wyszukiwarce: przypadki szczególne rozstrzyga Dyrektor CSA) | do odnalezienia w BIP / na csa.prz.edu.pl | — | podstawa prawna dla stron CSA; dodać, jeśli tekst jest publiczny |
| P1 | **Rzecznik Praw Studentów** — zarządzenie nr 92/2021 z 30.09.2021 (ustanowienie funkcji) i nr 103/2024 z 17.10.2024 (powołanie) | https://w.prz.edu.pl/uczelnia/dobre-praktyki/rzecznik-praw-studentow | HTML + PDF zarządzeń | „do kogo się zwrócić”, zakres (także doktoranci i słuchacze podyplomowych); domyka odesłanie z Regulaminu studiów § 4 ust. 8 („określa rektor w drodze zarządzenia”) |
| P2 | Odpowiedzialność dyscyplinarna studentów — strona i zarządzenie nr 130/2020 (rzecznicy dyscyplinarni ds. studentów i doktorantów); mediatorzy — zarządzenie nr 103/2021 | https://w.prz.edu.pl/uczelnia/odpowiedzialnosc-dyscyplinarna/studenci | HTML + PDF | kto prowadzi sprawę, mediacja; ustawa (art. 307 i n.) już jest w korpusie — to uzupełnienie organizacyjne |
| P2 | **Regulamin zarządzania prawami autorskimi, prawami pokrewnymi i prawami własności przemysłowej** — uchwała Senatu nr 51/2020 z 26.11.2020 | https://bip.prz.edu.pl/download/dLLW09DThOVUANdANBeXlGfEMvOAgTJCkrHgM7RntuDVd7LWJNPHUB,5ZajF5QXh5UCpVNX5Uc39xPnRtcAhHZ3FudEN-KmB3ew09YScLOnkTdw/7_uchwala_nr_51_2020.pdf (strona: https://bip.prz.edu.pl/akty-prawne/regulaminy/regulamin-zarzadzania-prawami-autorskimi) | PDF | „czyja jest praca dyplomowa / wynalazek pracownika”, komercjalizacja, wynagrodzenie twórcy; dziś tylko ustawa |
| P2 | **Biuro ds. Osób z Niepełnosprawnościami** — zarządzenie nr 113/2022 (regulamin wykorzystania dotacji na zadania dla osób z niepełnosprawnościami; zmienia nr 3/2021), nr 54/2021 i regulamin wypożyczalni sprzętu | https://bon.prz.edu.pl/akty-prawne-i-dokumenty | DOCX / PDF | formy wsparcia (asystent, sprzęt, dostosowanie egzaminów — dziś tylko Regulamin studiów § 12 ust. 4), wypożyczenie sprzętu; DOCX wymaga dodania czytnika albo konwersji |
| P2 | **Ocena okresowa nauczycieli akademickich** — zarządzenie nr 94/2021 z 1.10.2021 (zasady oceny w 2021 r.) | https://wch.prz.edu.pl/fcp/iGBUKOQtTKlQhbx08SlkTVhZeUTgtCgg9ACFDC0RGS35BG1gnBVcoFW8SBDRKHg/5/public/pliki/pracownicy/ocena/zarzadzenie_nr_94_rektora_prz_z_01_10_2021_w_spr_zasad_przepr_oceny_okresowej_nauczyc_akadem_w_2021_7.pdf | PDF | kryteria, arkusz, tryb odwołania; **przed dodaniem sprawdzić w BIP, czy jest nowsze zarządzenie** (ocena co 4 lata — kolejna mogła się odbyć w 2025 r.; tego nie znaleziono w audycie) |
| P3 | Regulamin korzystania z infrastruktury badawczej | https://bip.prz.edu.pl/akty-prawne/regulaminy/regulamin-korzystania-z-infrastruktury-badawczej | HTML / PDF | pracownicy i doktoranci: dostęp do aparatury, odpłatność |
| P3 | Zarządzenie nr 72/2019 (archiwizacja prac dyplomowych) — przywoływane w obowiązujących przepisach, brak w bazie | do odnalezienia w BIP | — | „co się dzieje z pracą po obronie”, wersja w APD |
| P3 | Statut — uchwała nr 47/2020 (przywoływana numerem) | BIP | — | sprawdzić, czy to wersja / zmiana statutu, którą baza ma pod innym numerem; jeśli nie — dodać jako zmianę |
| — | Ustawa o świadczeniach opieki zdrowotnej finansowanych ze środków publicznych — **wyciąg** z przepisów o ubezpieczeniu studentów i doktorantów oraz o ich zgłaszaniu przez uczelnię | ISAP | tekst jednolity | pyt. 15; decyzja w sekcji 5 (akt spoza PRz — dziś korpus ma tylko ustawę PSWiN i rozporządzenie o studiach). Numery artykułów trzeba ustalić na tekście jednolitym przed dodaniem |

**Nie dodawać:**
- **Księga jakości CJO.** Ma klauzulę zakazu kopiowania, więc zostaje w kategorii „inny”.
- **Księga jakości CSA 2023.** Treść dubluje stronę WF.
- **Studenckie ABC 2026.** Poradnik ma 20 stron, niewiele treści normatywnej i dubluje regulamin. Można go wskazać jako źródło „gdzie co załatwić” w sekcji 5.
- **Zarządzenia 83/2022 i 84/2022** (utworzenie studiów) i **54/2019** (stare zasady praktyk). Mają tylko znaczenie historyczne.

**Odesłania w obowiązujących przepisach (tabela `refs`):**
- **Akty powołane numerem.** Spośród 3195 odesłań 73 są nierozwiązane. To głównie załączniki z `swiadczenia-ustalenia` (zał. 1–9) i `domy-studenckie` (zał. 20–22), czyli wzory wniosków, oraz kilka odesłań wewnętrznych. Aktów powołanych numerem w bazie praktycznie nie brakuje, poza 72/2019 i 47/2020 z tabeli wyżej.
- **Odesłania ogólne.** Formuła „odrębnych przepisów” występuje ~192 razy, „odrębny regulamin” 16 razy, „określa rektor w drodze zarządzenia” 3 razy. Najważniejsze, które da się domknąć:
  - **Regulamin studiów § 4 ust. 8** — Rzecznik Praw Studentów (P1);
  - **§ 37 ust. 5** — egzaminy językowe: „odrębne przepisy ustalone przez Centrum Języków Obcych” (P1, CJO);
  - **§ 11 ust. 1 pkt 26** — wsparcie BON „na zasadach określonych w odrębnych przepisach” (P2).

---

## 2. Plan integracji USOS Profile + KRK

### 2.1. Co jest dostępne

**USOS API PRz** (usosapps.prz.edu.pl, wersja 7.3.1, 580 metod) — publiczną dokumentację sprawdzono 8.11.2026.

| Metoda | Dostęp | Co daje |
|---|---|---|
| `services/progs/student` | consumer + token użytkownika, **zakres `studies`** | lista programów osoby: `programme` (id, nazwa), `status` (active, cancelled, graduated_before_diploma, graduated_end_of_study…), `admission_date`, `stages`, `is_primary` |
| `services/progs/programme` | publiczna | `name`, `faculty`, `mode_of_studies` (forma), `level_of_studies`, `level` (first_cycle / second_cycle / long_cycle / phd_school / third_cycle), `duration`, `professional_status` (tytuł) |
| `services/progs/student_programme`, `services/progs/stage` | jak wyżej | szczegóły programu i etapu (rok / semestr) |
| `services/users/user` | token | `student_status`, `staff_status` (0 / 1 niebędący NA / 2 nauczyciel akademicki), `phd_student_status`, `student_programmes`, `employment_positions`, `employment_functions` |
| `services/fac/faculty`, `services/terms/*` | publiczne | nazwy wydziałów, cykle dydaktyczne |
| `services/courses/user_ects_points`, `services/credits/*`, `services/grades/*` | token + zakres `grades` / `studies` | ECTS i oceny — **nie używać** (sekcja 5) |

**Ustalenia z dokumentacji:**
- **Uprawnienia administracyjne nie są potrzebne.** Wystarcza zgoda osoby na zakres `studies` przy logowaniu.
- **Cykl kształcenia (rocznik) nie ma osobnego pola.** Wylicza się go z `admission_date`: rok akademicki przyjęcia, czyli przyjęcie we wrześniu 2025 daje cykl 2025/2026. Etap z `stages` służy do kontroli. Wyliczony cykl trzeba pokazać osobie i pozwolić go poprawić, bo zdarzają się wznowienia, powtarzanie i zmiany kierunku.
- **Obecne `api/auth.py` nie prosi o żaden zakres.** `oauth/request_token` dostaje tylko `oauth_callback`, a `users/user` wywołuje się z polem `id`.

**KRK** (krk.prz.edu.pl) przekierowuje do `/ek.pl`, a stamtąd do logowania CAS. **Nie jest publiczne.** Pobieranie z KRK wymagałoby konta technicznego lub zgody CI PRz. Nie planujemy tego.

**Publiczny odpowiednik KRK** to uchwały Senatu „w sprawie ustalenia programów studiów” w BIP. Jest jedna na wydział i cykl, z załącznikami na każdy kierunek.

Przykład — posiedzenie 30.06.2026 (https://bip.prz.edu.pl/akty-prawne/uchwaly-senatu/2026/30062026):
- **U 46/2026 WCh** — 7 załączników, ~58 MB, prawdopodobnie skany;
- **U 47/2026 WEiI** — 9 załączników, 2,2 MB;
- **U 48/2026 WMiFS** — 4 załączniki;
- **U 49 i 50/2026 WZ.**

Razem to ~26 plików i ~65 MB.

Struktura programu na przykładzie Informatyki I st. (PDF, 51 s., ~330 tys. znaków):
- **część 1 „Podstawowe informacje o kierunku”:**
  - poziom i profil;
  - dyscypliny z udziałem %;
  - **liczba semestrów** (stacjonarne 7 / niestacjonarne 8);
  - **ECTS** (210);
  - **łączna liczba godzin** (2650 / 1630);
  - tytuł zawodowy, wymagania wstępne, sylwetka absolwenta;
- **część 2: efekty uczenia się** — największa część;
- **plan studiów** z godzinami i ECTS w semestrach;
- **praktyka zawodowa** (semestr 6, 6 ECTS, 160 godz.).

Plany studiów każdego wydziału są też podlinkowane z https://w.prz.edu.pl/studenci (np. WCh: /studenci/programy-studiow/po-polsku).

### 2.2. Architektura: dane programu oddzielone od indeksu

```
logowanie USOS (zakres studies)
   └─ progs/student + progs/programme  →  profil w sesji (cookie, podpisane):
        { rola: student|doktorant|pracownik, programy: [ {kierunek, wydział, stopień, forma, cykl, status} ], wybrany }
             │                         (pokazany osobie, edytowalny, bez nr albumu i ocen)
             ▼
pytanie ──► analiza (QuestionInfo) ──► wybór zakresu:
             │   • rola → filtr grupy aktów (studia / SD / pracownicy / podyplomowe)
             │   • cykl, forma → już istniejące mechanizmy cohort/cycle (zasady opłat, wysokości opłat)
             │   • kierunek tylko wtedy, gdy pytanie dotyczy programu / godzin / praktyki
             ▼
     ┌───────────────────────────┐        ┌───────────────────────────────────────┐
     │ indeks BM25 + wektory     │        │ magazyn programów (osobna tabela)      │
     │ (akty prawne — bez zmian) │        │ programs(kierunek, stopien, forma,     │
     └───────────────────────────┘        │   cykl, wydzial, semestry, ects,       │
                                          │   godziny, tytul, praktyka, uchwala)   │
                                          │ courses(program_id, semestr, nazwa,    │
                                          │   godziny_w/c/l/p, ects, forma_zal)    │
                                          └───────────────────────────────────────┘
                                                     ▲ zapytanie po kluczu, nigdy pełnotekstowo
```

**Zasady:**
1. **Program to nie przepis.** Dane programu nie trafiają do indeksu wyszukiwania. Gdyby trafiły, ~65 MB efektów uczenia się zalałoby wyniki dla wszystkich i rozmyło trafność przepisów. Magazyn odpytuje się wyłącznie po kluczu (kierunek, stopień, forma, cykl).
2. **Pobieramy tylko parametry.** Wyciągamy część 1 i plan studiów: przedmioty, godziny, ECTS, forma zaliczenia, praktyka. Efektów uczenia się nie pobieramy.
3. **Źródło jest jawne.** Każda wartość ma odnośnik do uchwały i załącznika w BIP. W odpowiedzi pojawia się jako osobna karta „Program studiów”, nie jako cytat przepisu.
4. **Bez kierunku nie ma kroku programowego.** Jeśli nie ma profilu ani kierunku w pytaniu, odpowiedź opiera się wyłącznie na przepisach, a dopytanie dotyczy kierunku tylko wtedy, gdy liczba zależy od programu.
5. **Profil ma pierwszeństwo nad domysłem, pytanie nad profilem.** Jeśli pytanie wymienia cykl lub kierunek, wygrywa pytanie. Przykład: student II stopnia pyta o swoją inżynierkę.

### 2.3. Kolejność wdrożenia (po decyzji, w Etapie 10 lub osobno)

1. **Zakres i profil.** Zakres `studies` w `request_token`, wywołanie `progs/student` i `progs/programme`, profil w sesji, widok „Twoje studia” z możliwością poprawy, test bez sieci (nagrane odpowiedzi API).
2. **Rola jako filtr grupy aktów.** To rozwiązuje pytanie 17 o promotora (sekcja 4.3).
3. **Cykl i forma z profilu.** Trafiają do istniejącego `dopytanie`, więc pytanie 3 nie wymaga już dopytania o cykl.
4. **Magazyn programów** z jednego wydziału (WEiI — małe pliki tekstowe). Na nim parser części 1 i planu, ręczna kontrola 3 kierunków, potem pozostałe wydziały. Skany WCh mają osobną decyzję (OCR).
5. **Obliczenia** korzystające z magazynu (sekcja 4.4).

**Ryzyka:**
- **Zgoda na zakres.** Część osób odmówi `studies` — wtedy działa tryb jak dziś.
- **Profil jest danymi osobowymi.** Trzymamy go tylko w sesji, bez zapisu w `historia.sqlite`, z minimalnymi polami.
- **Programy się zmieniają.** Klucz zawiera cykl, a uchwały zmieniające traktujemy jak nowe wersje.

---

## 3. Rozbudowa słownika potocznego (`corpus/slownik.yaml`)

Obecnie słownik ma 44 wpisy. Sprawdzono, które sformułowania z pytań kontrolnych nie są dziś rozwijane. Reguły dopasowania:
- **Odmiana:** temat (bez końcowej samogłoski przy długości > 4) plus dozwolone końcówki.
- **Skrótowce:** terminy pisane w całości wielkimi literami są dopasowywane z rozróżnieniem wielkości liter.

Propozycje: pary `potoczne → termin`, a terminy są dosłownie z aktów w bazie.

| Potoczne | → Termin(y) z aktów | Uzasadnienie / źródło |
|---|---|---|
| `dług ECTS` | dług dopuszczalny, rejestracja na kolejny semestr | Regulamin studiów § 42; pyt. 1–2 |
| `deficyt punktów` | dług dopuszczalny | w aktach „deficyt” nie występuje |
| `wpis warunkowy` | dług dopuszczalny, rejestracja na kolejny semestr | w regulaminie studiów nie występuje (tylko stypendium z własnego funduszu § 5) |
| `warunek z` | dług dopuszczalny, powtarzanie zajęć | celowo z przyimkiem: samo „warunek” jest zbyt ogólne („warunkiem rejestracji…”) — wymaga sprawdzenia, czy dopasowanie wielowyrazowe obsłuży „warunek z matematyki” |
| `warun` (istniejący) | + **dług dopuszczalny** | dopisać trzeci termin; dziś tylko powtarzanie zajęć i rejestracja |
| `urlop zdrowotny` | urlop chorobowy | regulamin studiów § 46 ust. 3 mówi „urlop chorobowy”; pyt. 5 trafiło najpierw w Regulamin pracy |
| `reaktywacja` / `reaktywować studia` | wznowienie studiów | § 45 |
| `powrót na studia` | wznowienie studiów | § 45 |
| `przejście na zaoczne` | przeniesienie ze studiów stacjonarnych na studia niestacjonarne | § 23; „zaoczne” już rozwija się do „niestacjonarne” — sprawdzić, czy wystarczy |
| `opłata za warunek` | opłata za powtarzanie zajęć, stawka godzinowa | zasady-oplat § 16; eval P029 dziś nie trafia w top 10 |
| `mLegitymacja` | legitymacja studencka w postaci elektronicznego dokumentu mobilnego | ustawa / rozporządzenie |
| `duplikat legitki` | duplikat legitymacji studenckiej | `legitka` już jest; sprawdzić złożenie |
| `poślizg z pracą` / `przedłużenie obrony` | przedłużenie terminu złożenia pracy dyplomowej | § 48 / § 49 (do sprawdzenia, który ustęp) |
| `pensum` | roczny wymiar zajęć dydaktycznych | Regulamin pracy § 23; dziś działa tylko dzięki dosłownemu „pensum” |
| `obniżka pensum` | obniżenie wymiaru zajęć dydaktycznych | Regulamin pracy § 23 ust. 11 |
| `nagroda rektorska` (pracownicy) | nagroda rektora | Regulamin wynagradzania, statut § 67 |
| `lektorat` | zajęcia z języka obcego, egzamin z języka obcego | po dodaniu CJO (P1) |
| `zwolnienie z wf-u` | alternatywne formy wychowania fizycznego | po dodaniu CSA (P1) |
| `obiegówka` | karta obiegowa | **dopiero po** dodaniu źródła (dziś tylko Regulamin CIB wspomina ją przy podyplomowych) |
| `kara za książkę` / `przetrzymanie książki` | blokada konta, prolongata | po dodaniu Regulaminu CIB (P1) |

**Nie dodawać:**
- **samego `warunek`** — za ogólne, rozszerzałoby setki pytań;
- **`promotor`** — działa dosłownie;
- **`egzamin komisyjny`** — dosłownie;
- **`wznowienie`** — dosłownie.

**Ryzyko dla ewaluacji.** Słownik zmienia zapytania wyszukiwania, także dla pytań testowych kategorii „potoczna” (15 pytań).
- **Po każdej partii zmian:** pełny przebieg `python -m prz_asystent.evaluation run --system odpowiedzi --split wszystkie` i porównanie z `reports/ewaluacja-odpowiedzi.md`.
- **Punkt odniesienia z 8.11.2026:** właściwy przepis w top 10 w 94% pytań, MRR 0,85, trafne cytaty 62%, właściwe zachowanie 100%.
- **Kryterium:** żadna kategoria nie spada, a P029 powinno wejść do top 10.

---

## 4. Ulepszenia logiki odpowiedzi, porównań pojęć i obliczeń

Każdy punkt opisuje, co dziś zawodzi (z dowodem), jak to naprawić i jak nie zepsuć ewaluacji. Wszystkie zmiany wymagają testów jednostkowych i pełnej ewaluacji przed włączeniem.

### 4.1. Przepisy odsyłające („osoba, o której mowa w ust. 1”) — błąd, priorytet wysoki

- **Dziś.** W pytaniu 15 art. 325 ust. 2 trafił do odpowiedzi bez ust. 1. Model uznał, że chodzi o studenta, a chodzi o cudzoziemca zatrudnionego w uczelni.
- **Naprawa.** Mechanizm ma dwie części:
  - **Ust. 1 obok ust. 2.** Jeśli ustęp ze źródeł zaczyna się od „Osoba / Student / …, o którym mowa w ust. N” albo zawiera taką formułę, do kontekstu dołącza się ust. N tej samej jednostki. Dopasowanie to wyrażenie regularne, a powiązanie biorą rozwiązane odesłania wewnętrzne z tabeli `refs`. W kontekście ust. N jest oznaczony jako „kontekst”, nie jako osobne źródło.
  - **Kontrola w `checks`.** Jeśli przepis cytowany na poparcie zdania o studencie dotyczy podmiotu z ustępu, do którego odsyła, a pytanie tego podmiotu nie wymienia, kontrola zgłasza problem i prosi o poprawkę.
- **Ewaluacja.** Zmienia się tylko kontekst przy przepisach z takim odesłaniem. Trzeba sprawdzić liczbę pytań testowych, w których to występuje; pozostałe dostają identyczny prompt i trafiają w pamięć podręczną.

### 4.2. Wyjątek przed regułą ogólną — częściowo, priorytet średni

- **Dziś.** W pytaniu 14 jest najpierw „legitymacja przestaje być ważna”, a na końcu „absolwent I stopnia — do 31 października”. Sytuacja z pytania (inżynierka) to właśnie ten wyjątek.
- **Naprawa (prompt).** Reguła: „Jeśli przepis ma szczególne brzmienie dla sytuacji z pytania (stopień, forma, grupa osób), zacznij od niego; regułę ogólną podaj tylko, gdy wyjaśnia różnicę”.
- **Wspomagająco: znacznik w analizie pytania.** Pytanie zawiera stopień, np. „inżynierka” → I stopień. Przepis ze źródeł ma klauzulę „zaś w przypadku …”, „z wyjątkiem …”, „z zastrzeżeniem …” odpowiadającą temu stopniowi. Wtedy szkic dostaje wskazówkę, który fragment jest właściwy.
- **Ewaluacja.** Zmiana promptu unieważnia pamięć podręczną dla wszystkich pytań, więc przebieg potrwa długo. Wymaga pełnego porównania kategorii „fragmenty kluczowe” i „trafne cytaty”.

### 4.3. Grupa osób: student, doktorant, słuchacz podyplomowych, pracownik — priorytet wysoki

- **Dziś.**
  - W pytaniu 17 „zmiana promotora” trafiła w Regulamin SD § 13, a dla studenta właściwy jest § 48 ust. 6.
  - W pytaniu 1 jako pierwsze źródło trafił Regulamin studiów podyplomowych § 28.
  - Asystent nie ma pojęcia grupy osób: w `answering/` nie ma filtra ani znacznika.
- **Naprawa.**
  - **Mapa aktów na grupy** w `corpus/` (dane, nie kod):
    - studenci: regulamin-studiow, regulamin-swiadczen, zasady-oplat…;
    - doktoranci: regulamin-szkoly-doktorskiej, rekrutacja-szkola-doktorska…;
    - słuchacze: regulamin-studiow-podyplomowych;
    - pracownicy: regulamin-pracy, regulamin-wynagradzania, przeciwdzialanie-mobbingowi…;
    - wspólne: statut, ustawa, rozporządzenie, domy-studenckie.
  - **Grupa z pytania** („doktorant”, „słuchacz”, „jako pracownik”) albo z profilu USOS (rola, `level` = phd_school).
  - **Gdy grupy nie da się ustalić** (brak profilu i brak wskazówki), a najlepsze źródła pochodzą z aktów różnych grup: albo krótka odpowiedź dla każdej grupy z osobnymi nagłówkami (jak porównanie okresów), albo dopytanie „Pytasz jako student czy doktorant?”.

    Rekomendacja: nagłówki dla każdej grupy, bo dopytanie wydłuża rozmowę, a karty są już osobne.
  - **Gdy grupa jest znana,** źródła z aktów innej grupy dostają karę w rankingu. Nie usuwamy ich, bo przepis z SD może być przywołany przez Regulamin studiów.
- **Ewaluacja.** Pytania testowe nie mają profilu, więc tryb bez profilu musi zachowywać się jak dziś, z wyjątkiem pytań wieloznacznych. Trzeba dodać pytania testowe: „zmiana promotora” (student), „zmiana promotora” (doktorant, z wskazówką w treści), „warunek z matematyki”.

### 4.4. Obliczenia — priorytet średni (po USOS i magazynie programów)

- **Dziś.**
  - **Pytanie 3.** Asystent dopytuje o cykl. Po podaniu cyklu nadal nie ma wydziału ani liczby godzin, a wzór (zasady-oplat § 16: liczba godzin × stawka) jest poprawnie w bazie. Pytanie testowe P029 o sam wzór nie trafia w top 10.
  - **Pytanie 4.** Próg dochodu jest poprawny, ale nie pada kwota z przedziału, choć tabela progów jest w bazie: 0–823 zł → 1600 zł, 823,01–2099,7 zł → 1480 zł (sem. zimowy 2026/2027).
- **Naprawa.**
  1. **Obliczenia robi kod, nie model.** Moduł obliczeń ma dwa typy:
     - **(a) „opłata za powtarzanie”:** godziny przedmiotu z magazynu programów (sekcja 2) albo podane przez osobę × stawka godzinowa wydziału w cyklu (zał. 4, odczyt z tabeli — mechanizm tabel już jest w `layout.py`);
     - **(b) „przedział dochodu”:** liczba z pytania przypisana do wiersza tabeli progów.

     Wynik trafia do szkicu jako fakt z odwołaniem do wiersza tabeli i przepisu ze wzorem. Model go nie liczy, tylko opisuje.
  2. **Dopytanie obejmuje wszystkie brakujące dane naraz:** cykl, wydział, liczba godzin („ile godzin ma przedmiot w planie studiów — znajdziesz w USOSweb / planie studiów”). Z profilem USOS dopytanie znika.
  3. **ECTS to nie godziny.** Asystent nigdy nie przelicza ECTS na godziny. Zawsze mówi wprost, że opłata zależy od godzin.
  4. **Kontrola liczb w `checks`.** Każda liczba w odpowiedzi z obliczeniem musi wynikać z wartości w źródłach lub z wyniku modułu. Dziś `contains` sprawdza tylko cytaty.
- **Ewaluacja.** Moduł uruchamia się tylko przy rozpoznanym typie obliczenia i liczbie w pytaniu. Trzeba dodać kategorię testową „obliczenie” (5–8 pytań) z wzorcowym wynikiem liczbowym, a pozostałe kategorie się nie zmieniają.

### 4.5. Porównania pojęć — priorytet niski (działa)

- **Dziś.** Pytania 5–6 dostały trafne odpowiedzi. Wyszukiwanie dla „urlop zdrowotny” zaczęło jednak od urlopu pracownika.
- **Naprawa.**
  - Słownik: `urlop zdrowotny → urlop chorobowy` (sekcja 3).
  - Filtr grupy osób (4.3).
  - Dla pytania „czym się różni A od B” `comparison_topic` szuka dziś każdego pojęcia osobno. Warto wymagać, by oba pojęcia miały źródła **z tego samego aktu**, jeśli taki akt istnieje: dla urlopów jest to § 46.
- **Ewaluacja.** Dotyczy tylko typu porównania pojęć. Pytań testowych tego typu jest mało, więc trzeba dodać 3–4.

### 4.6. Wyliczenia „odpowiednio” i warunki alternatywne — priorytet średni

- **Dziś.** W pytaniu 8 przepis § 31 ust. 4 („spełni **odpowiednio** następujące warunki: 1) … 2) … 3) … 4)”) potraktowano jako warunki łączne. Kontrola wykryła przy tym cytat, którego nie ma w treści przepisu.
- **Naprawa.**
  - **Prompt.** Jeśli przepis ma wyliczenie poprzedzone „odpowiednio” albo „jeden z”, warunki są alternatywne według sytuacji. Odpowiedź wybiera punkt pasujący do pytania.
  - **Znacznik z analizy.** „Po inżynierce” plus „na magisterce” oznacza „pierwszy rok II stopnia” i wskazuje pkt 2.
  - **Kontrola.** Gdy odpowiedź wymienia ≥ 3 punkty z takiego wyliczenia jako łączne („oraz”), kontrola zgłasza problem.
- **Ewaluacja.** Zmiana promptu wymaga pełnego przebiegu, najlepiej razem z 4.2 w jednym przebiegu.

### 4.7. Podział na podpytania — priorytet niski

- **Dziś.** W pytaniach 1, 11 i 12 pojawiły się podpytania puste treściowo: „Jakie są zasady dotyczące warunków na PRz?”, „Gdzie mogę znaleźć więcej informacji?”, „Jakie są koszty związane z wznowieniem?”. Nie szkodzą odpowiedzi, ale dokładają szum do wyszukiwania. W pytaniu 1 to właśnie podpytanie ogólne przyniosło regulamin podyplomowy.
- **Naprawa.** Odrzucać podpytania, które nie dodają pojęcia spoza pytania głównego albo są pytaniem „gdzie znaleźć informacje”. Reguła w kodzie: porównanie zbiorów słów treściowych po lematyzacji przybliżonej (jak w `contains`), bez zmiany promptu analizy.
- **Ewaluacja.** Zmienia zapytania tylko w pytaniach z podpytaniami. Wymaga przebiegu kategorii „wieloprzepisowa” i „potoczna”.

### 4.8. Kolejność zmian (propozycja)

Kolejność dobrana tak, żeby każdy przebieg ewaluacji porównywał jedną zmianę:
1. Słownik (3).
2. Przepisy odsyłające (4.1).
3. Grupa osób bez profilu (4.3).
4. Prompt: wyjątek + „odpowiednio” (4.2 i 4.6 razem).
5. Podpytania (4.7).
6. USOS i magazyn programów.
7. Obliczenia (4.4).

---

## 5. Rzeczy świadomie poza zakresem

| Temat | Dlaczego poza zakresem | Co asystent mówi zamiast tego |
|---|---|---|
| **Obiegówka (karta obiegowa)** | brak ogólnouczelnianego dokumentu; praktyka zależy od wydziału i dziekanatu (Regulamin CIB wspomina ją tylko przy podyplomowych) | dzisiejsza odmowa + wskazanie dziekanatu; wrócić, jeśli znajdzie się zarządzenie |
| **Oceny, ECTS, średnia, długi konkretnej osoby z USOS** (`grades`, `credits`, `courses/user_ects_points`) | dane osobowe o wynikach — asystent wyjaśnia przepisy, nie rozlicza osoby; ryzyko błędnej „decyzji” | „sprawdź w USOSweb”; obliczenia tylko na liczbach podanych w pytaniu |
| **Pobieranie z KRK** | wymaga logowania CAS (konto techniczne lub zgoda CI PRz) | programy z BIP (sekcja 2) |
| **Efekty uczenia się, karty przedmiotów (sylabusy)** | ogromny tekst, mała wartość dla pytań o zasady, zalałby indeks | link do planu studiów wydziału |
| **Harmonogramy, plany zajęć, terminy sesji z USOS (`tt/*`)** | dane operacyjne, nie przepisy; organizacja roku jest w korpusie | organizacja roku akademickiego (jest) |
| **Ubezpieczenie zdrowotne — pełna obsługa** | to przepisy ustawy o świadczeniach opieki zdrowotnej, nie PRz | **do decyzji**: dodać krótki wyciąg (sekcja 1) albo odmawiać z odesłaniem do dziekanatu; do czasu decyzji — naprawa 4.1, żeby nie odpowiadać na podstawie art. 325 |
| **Ubezpieczenie NNW / OC studenta** | brak dokumentu PRz poza praktykami (14 przepisów, praktyki i ustawa) | odpowiedź tylko w kontekście praktyk |
| **Poradniki i strony „jak załatwić”** (Studenckie ABC, strony dziekanatów) | niewiele treści normatywnej, częste zmiany; asystent cytuje akty | ewentualnie link w stopce odpowiedzi „gdzie to załatwić” |
| **Kodeks etyki** | podczas audytu nie znaleziono w BIP osobnego kodeksu etyki PRz (w korpusie tylko ustawa i samorząd) | do potwierdzenia; jeśli istnieje — P3 |
| **Rekrutacja kandydatów spoza PRz** | nie mają konta USOS, więc nie mają dostępu | rekrutacja tylko dla studentów PRz (II stopień, drugi kierunek, SD) — jest w korpusie |
| **Porady prawne w sprawach indywidualnych** (odwołania od decyzji, spory) | asystent wskazuje przepisy i tryb, nie ocenia sprawy | Rzecznik Praw Studentów (po dodaniu P1), samorząd |

---

## Decyzje do podjęcia

1. **Dokumenty P1** (Regulamin CIB, CJO, CSA, Rzecznik Praw Studentów) — dodać jako pierwszą partię?
2. **Strony HTML jednostek (CJO, CSA) jako źródła.** Dziś korpus to akty z BIP. Strony jednostek nie mają numeru aktu. Proponowany rodzaj dokumentu: „informacja jednostki”, z datą pobrania i osobnym oznaczeniem na karcie.
3. **Wyciąg z ustawy o świadczeniach opieki zdrowotnej** — dodać, czy zostawić odmowę?
4. **USOS: zakres `studies` i profil w sesji** — w Etapie 10 czy jako osobny etap?
5. **Magazyn programów z BIP** — najpierw WEiI, a skany WCh przez OCR czy pominąć?
6. **Kolejność poprawek logiki** (4.8) — zaczynamy od przepisów odsyłających i grupy osób?

---

## Stan wdrożenia (Etap E, 8.11.2026)

Decyzje 1–3 i 6 rozstrzygnięte: dokumenty P1 i wybrane P2 są w korpusie, strony jednostek wchodzą jako
„informacja jednostki”, wyciąg z ustawy jest dodany, a poprawki logiki 4.1–4.7 wdrożone. Decyzje 4 i 5 (USOS, programy
studiów) czekają.

**Dokumenty (sekcja 1):**
- **Regulamin CIB** (zał. do zarządzenia 118/2024) — 85 przepisów;
- **strona CJO o egzaminie lektoratowym B2** i **dwie strony CSA** (WF, Alternatywne Formy WF) — jako informacja
  jednostki: oznaczenie na karcie i w panelu („Informacja jednostki: …, strona WWW, stan z 08.11.2026”) i przy
  przepisie w prompcie;
- strona CJO o wyborze języka na II stopniu ma tylko menu — sync ją pomija;
- **Rzecznik Praw Studentów:** strona i zarządzenia 92/2021 i 103/2024;
- **regulamin praw autorskich** (uchwała 51/2020 — mimo tytułu zatwierdza cały regulamin, więc to akt bazowy);
- **BON:** zarządzenie 3/2021 ze zmianą 113/2022 (naniesioną, od 1.01.2023) i regulamin wypożyczalni (zarządzenie
  54/2021);
- **sprawy dyscyplinarne:** na stronach uczelni nie ma już zarządzeń 130/2020 i 103/2021 — są aktualne: rzecznik
  dyscyplinarny (75/2026), komisje (uchwały 49 i 50/2024 ze zmianami 101 i 102/2025), mediator (105/2024);
- **wyciąg z ustawy o świadczeniach opieki zdrowotnej** (tekst ujednolicony z ELI, stan na 27.10.2026, bez 240 aktów
  zmieniających): art. 3 ust. 2 pkt 1, art. 5 pkt 3, art. 66 ust. 1 pkt 20 i ust. 2, art. 67 ust. 1 i 5, art. 73
  pkt 4, art. 75 ust. 4. Art. 86 ust. 1 pkt 6 jest w obecnym tekście uchylony.

**Słownik (sekcja 3):** wszystkie 20 wpisów; „warunek z” tylko z przyimkiem.

**Logika (sekcja 4):**
- 4.1 — ustęp, do którego odsyła przepis z wyników, zawsze w prompcie, a kontrola zgłasza przepis o osobie z ustępu
  zawężającego grupę (cudzoziemcy, pracownicy, doktoranci…);
- 4.2 i 4.6 — wskazówki przy pytaniu i kontrole bez zmiany stałego polecenia;
- 4.3 — grupy osób z `corpus/grupy.yaml`, obniżenie w rankingu i odpowiedź dla obu grup;
- 4.4b — przedział dochodu z tabeli progów wyliczany w kodzie;
- 4.5 — porównanie dwóch pojęć z preferencją wspólnego aktu;
- 4.7 — podpytania bez nowej treści odpadają.

**Pytania kontrolne:**

| # | Przed | Po |
|---|---|---|
| 1 | podyplomowe § 28 jako [1] | § 42 ust. 1–3 regulaminu studiów |
| 4 | sam próg | „1480 zł miesięcznie”, cytat z porozumienia |
| 8 | warunki „odpowiednio” połączone „oraz” | kryteria spełnione na ostatnim roku studiów I stopnia |
| 14 | reguła ogólna, wyjątek na końcu | odpowiedź zaczyna się od 31 października |
| 15 | art. 325 ust. 2 (cudzoziemcy) | art. 75 ust. 4 i art. 66 ust. 1 pkt 20 wyciągu z ustawy |
| 17 | tylko Szkoła Doktorska | student (§ 48 ust. 6) i doktorant (SD § 13) osobno |
| 18, 19, 21 | odmowa | AFWF CSA, blokada konta (§ 11 ust. 3 CIB), certyfikat B2 (CJO) |
| 20 | odmowa | odmowa (obiegówki nie ma w dokumentach ogólnouczelnianych) |

**Ewaluacja:** 142 pytania, w tym 15 nowych A001–A015. Na 127 dotychczasowych pytaniach:
- wymagane przepisy: 88,6% → 89,0%;
- fragmenty kluczowe: 89,8% → 90,3%;
- trafne cytaty: 61,5% → 60,7%;
- zachowanie: 100% → 99,2% (B012 jak wcześniej: treść poprawna, bez cytatu);
- top 10 wyszukiwania: bez zmian (96,6%).

Na 15 nowych pytaniach wymagane przepisy, fragmenty kluczowe i zachowanie mają po 100%. Szczegóły: `PLAN.md`,
Etap 9, wpis „Etap E”.

## Stan wdrożenia (Etap F, 8.11.2026)

Decyzje 4 i 5 zostały rozstrzygnięte. Profil studiów z USOS i magazyn programów są wdrożone osobno, przed Etapem 10.
Skany WCh i WMT zostały pominięte, bez OCR.

**Profil (sekcja 2.3, kroki 1–3):**
- **zgoda:** zakres `studies` jest opcjonalny. Bez zgody albo pod `/logowanie?studia=0` logowanie działa jak dotąd;
- **dane:** profil to rola, kierunek, wydział, stopień, forma, cykl (z `admission_date`) i semestr;
- **przechowywanie:** podpisane ciasteczko, bez numeru albumu, ocen i zapisu w `historia.sqlite`;
- **przełącznik „Twoje studia”:** pozwala wybrać program, poprawić cykl albo wyłączyć profil;
- **odpowiedzi:**
  - rola zawęża grupę aktów;
  - cykl z profilu zastępuje dopytanie o rocznik (z notką nad odpowiedzią i przyciskami zmiany rocznika);
  - rocznik, kierunek i forma z pytania mają pierwszeństwo.

**Magazyn programów (krok 4):**
- **zawartość:** tabele `programs` i `courses` w `data/korpus.sqlite`, poza indeksem;
- **źródła:** uchwały Senatu z 30.04, 28.05 i 30.06.2026 (cykl 2026/2027) dały 50 programów i 4339 zajęć:

  | Wydział | Programy |
  |---|---|
  | WZ | 16 |
  | WEiI | 13 |
  | WBMiL | 10 |
  | WBIŚiA | 8 |
  | WMiFS | 4 |
  | WCh | 1 |

- **pominięte:** 12 skanów bez warstwy tekstowej;
- **kontrola:** ręcznie sprawdzone 3 programy WEiI i 4 programy WMiFS (`reports/programy.md`);
- **odpowiedzi:** karta „Program studiów” z odnośnikiem do uchwały pojawia się tylko przy pytaniach o parametry programu.

**Obliczenia (4.4a, krok 5):**
- **zasada:** opłata za powtarzanie to liczba godzin × stawka wydziału dla cyklu (§ 16, zał. 4); ECTS nie wpływa na kwotę;
- **wyliczenie:** kod liczy kwotę, gdy przedmiot jest w magazynie; inaczej odpowiedź podaje stawkę i wzór;
- **dopytanie:** jedno, o wszystkie brakujące dane naraz;
- **cykle 2019/2020 i 2020/2021:** proporcja z zarządzenia 81/2021;
- **kontrola liczb:** `checks.fee_problems`.

Kategoria testowa „obliczenie” w ewaluacji jeszcze nie powstała. Na razie wyliczenia sprawdzają testy jednostkowe:
- Bazy danych na Informatyce: 60 × 27 = 1620 zł;
- Analiza matematyczna 1 na Matematyce: 120 × 29 = 3480 zł;
- stawka 23 zł dla cyklu 2024/2025.

**Pytania kontrolne:**

| # | Przed | Po |
|---|---|---|
| 3 | dopytanie o cykl, potem brak wydziału i godzin | z profilem: kwota liczona z godzin programu × stawka; bez profilu: jedno dopytanie o wszystkie dane |
| 17 | (Etap E) student i doktorant osobno | z profilem studenta tylko § 48 ust. 6 regulaminu studiów |

**Ewaluacja:** we wszystkich 142 pytaniach żadna miara się nie zmieniła. P029 podaje teraz obie zasady liczenia
opłaty. Szczegóły: `PLAN.md`, Etap 9, wpis „Etap F”.
