# Rozbudowa o wszystkie kierunki: źródła, wykonalność i lista do odhaczania

Stan na 8.11.2026. Zakres: wszystko, czego potrzebuje osoba studiująca teraz, czyli bieżący rok akademicki 2026/2027.
Obejmuje to wszystkie kierunki, plany, karty przedmiotów i dokumenty wydziałów, bez cykli, które już się zakończyły.
Liczby pochodzą z pełnego spisu publicznego KRK (cztery cykle), ze stron wydziałów, z BIP i z USOS API.

## Najważniejsze wnioski

1. **To jest wykonalne, a KRK jest publiczne.** Audyt z 8.11 zakładał, że KRK wymaga logowania. To prawda tylko
   dla edytora (`krk.prz.edu.pl/ek.pl`). Moduł planów `krk.prz.edu.pl/plany.pl` i karty przedmiotów
   `krk.prz.edu.pl/karta.pl?mk=…&C=…` są dostępne bez logowania (strona ma `Robots: index, follow`).
   Są tam:
   - plany studiów wszystkich kierunków z podziałem na formy, stopnie i bloki (specjalności);
   - karty przedmiotów;
   - efekty kierunkowe.

   Wszystko dla dowolnego cyklu (parametr `C` = rok rozpoczęcia).
2. **„Bieżący rok” to cztery cykle, nie jeden.** Teraz studiują roczniki przyjęte w latach 2023–2026 na I stopniu
   i 2025–2026 na II stopniu, a każdy ma swój program i swoje karty. Ograniczenie do jednego cyklu odcięłoby
   starsze roczniki (np. 4. rok inżynierski ma program z 2023 r.). Bez historii znaczy tu: bez cykli zakończonych.
3. **Skala:** 40 kierunków, 338 bloków i 5703 karty w cyklu 2026/2027. Aktywnym rocznikom potrzeba 18 154 par (karta, cykl) z 968 bloków
   i 35,6 tys. wierszy planów. Karta ma średnio ok. 8 tys. znaków, więc całość to ok.
   148 mln znaków przed usunięciem powtórzeń. To ok. 9 razy więcej tekstu niż wszystkie brzmienia obecnego
   korpusu prawnego (16,9 mln znaków).
4. **Korpus prawny nie wymaga przebudowy.** Dochodzą do niego tylko nowe akty, w tym wydziałowe, z nowym atrybutem
   „wydział”.
5. **Programy, plany i karty wymagają nowego, osobnego magazynu.** Proponuję plik `data/studia.sqlite` zamiast
   tabel `programs` i `courses` doklejonych dziś do `korpus.sqlite`. Magazyn jest odpytywany po kluczu, a karty
   przeszukiwane pełnotekstowo (SQLite FTS5), ale tylko w obrębie programu osoby. Nie trafia do globalnego indeksu
   BM25 i wektorów, bo zalałby wyniki o przepisy.
6. **Profil USOS łączy się z KRK jednoznacznie.** Identyfikator programu w USOS to kod wydziału i kierunku z KRK
   plus forma i stopień:

   | Identyfikator USOS | Kierunek |
   |---|---|
   | `EF-DI` | Informatyka (`E`/`F`), stacjonarne (`D`), I stopień (`I`) |
   | `ZL-ZU` | Logistyka, niestacjonarne, II stopień |
   | `BA-DI/20` | Architektura |

   Z profilu da się więc trafić wprost w plan i karty. Brakuje tylko bloku (specjalności): osoba wybierze go
   w panelu „Twoje studia”.
7. **KRK rozwiązuje problem skanów z BIP.** Architektura, programy WCh i WMT są w BIP skanami bez tekstu, a w KRK
   mają pełne plany i karty. BIP zostaje jako podstawa prawna, czyli link do uchwały Senatu, i jako kontrola
   zgodności liczb.

## Co znaczy „bieżący rok” (aktywne cykle w roku 2026/2027)

| Studia | Semestrów | Aktywne cykle | Uwagi |
|---|---|---|---|
| I stopień inżynierskie, stacjonarne | 7 | 2023/24, 2024/25, 2025/26, 2026/27 | rocznik 2023 kończy w lutym 2027 r. |
| I stopień inżynierskie, niestacjonarne | 8 | 2023/24, 2024/25, 2025/26, 2026/27 | rocznik 2023 jest na 7. semestrze |
| I stopień licencjackie | 6 | 2024/25, 2025/26, 2026/27 | |
| II stopień | 3–4 | 2025/26, 2026/27 | nabór także od semestru letniego (luty) |

Osoby po urlopie albo powtarzające rok przechodzą zwykle do programu późniejszego cyklu, więc starszych cykli nie
potrzeba. Jeśli profil USOS poda cykl 2022/2023 albo starszy, odpowiedź powie wprost, że programu tego cyklu nie ma
w bazie.

## Źródła

| Źródło | Co daje | Dostęp | Ile (aktywne cykle) | Odświeżanie |
|---|---|---|---|---|
| KRK `plany.pl` | plan: przedmioty, semestr, jednostka, godziny W/C/L/P, ECTS, egzamin, obligatoryjność; bloki (specjalności) | publiczny HTML, `C=` cykl | 40 kierunków, ok. 330 bloków na cykl, ok. 11 tys. wierszy na cykl | jednorazowo (decyzja 4) |
| KRK `karta.pl` | karta przedmiotu (szczegóły niżej) | publiczny HTML w dwóch wersjach (`v1_html`, `html`) o tym samym układzie | ok. 5,0–5,7 tys. kart na cykl; 18 154 par (karta, cykl) | jednorazowo, z deduplikacją; brakująca karta w trakcie odpowiedzi |
| KRK efekty (`EFK=T`) | efekty kierunkowe (K_W01…) z odniesieniem do PRK | publiczny HTML | jedna strona na blok i cykl | jednorazowo |
| BIP — uchwały Senatu o programach | podstawa prawna programu; część 1 (semestry, ECTS, godziny, tytuł, praktyka) | PDF, część to skany | ok. 15–25 uchwał rocznie (2023–2026); mamy 2026: 50 programów | po posiedzeniach Senatu (IV–VI, XII) |
| Strony wydziałów (`*.prz.edu.pl/studenci`, WBMiL `/dla-studentow`) | formularze, praktyki, dyplomowanie, zagadnienia na egzamin dyplomowy, wybory specjalności, dziekanat | HTML i PDF/DOCX | 7 wydziałów, ok. 20 formularzy i 5–10 stron zasad na wydział | jednorazowo |
| USOS API (publiczne) | słownik programów (`progs/programme`, `progs/search`), wydziały, cykle dydaktyczne (`terms`) | JSON, metody publiczne | wszystkie programy uczelni | jednorazowo |
| BIP — akty ogólnouczelniane | korpus prawny (stan obecny) | jak dziś | 38 dzieł, 37,8 tys. brzmień | jak dziś (`corpus.sync`) |

Zawartość karty przedmiotu:
- cykl, kierunek, profil, poziom, forma, bloki;
- jednostka prowadząca;
- kod i status zajęć;
- formy zajęć z godzinami, ECTS i formą zaliczenia;
- język;
- koordynator i prowadzący (zapisywani — decyzja 2);
- cel kształcenia i literatura;
- wymagania wstępne;
- efekty uczenia się z metodami weryfikacji;
- treści programowe;
- nakład pracy;
- sposób ustalania ocen;
- przykładowe zadania.

## Wykonalność i baza danych

### Bez zmian

- **Korpus prawny** (`data/korpus.sqlite`: `documents`, `states`, `provisions`, `refs`, `definitions`), wersje
  przepisów, wyszukiwanie BM25 i wektorowe, weryfikator i odpowiedzi.
- **Nowe akty ogólnouczelniane** dochodzą jak dotąd (`corpus/sources.yaml`).
- **Akty wydziałowe** (regulaminy praktyk, zasady dyplomowania) wchodzą do korpusu jako dzieła z atrybutem wydziału.
  Ten atrybut działa jak grupy osób w `corpus/grupy.yaml`: przepisy innego wydziału niż wydział z pytania albo
  profilu tracą punkty w rankingu. Strony z zasadami wydziałów wchodzą jako „informacja jednostki”, bo ten mechanizm
  już istnieje.
- **Indeks** przyrośnie najwyżej o kilka tysięcy przepisów. Wektory urosną z 34 MB do ok. 45 MB, więc pamięć nie jest
  problemem.

### Do zbudowania: magazyn studiów `data/studia.sqlite`

Osobny plik zamiast tabel `programs` i `courses` w `korpus.sqlite`. Dziś `versions build` musi je zachowywać
i odtwarzać, a magazyn studiów ma inny cykl życia: migawka bieżącego roku, odświeżana w całości.

| Tabela | Klucz | Zawartość |
|---|---|---|
| `wydzialy` | kod KRK (`E`) | nazwa, skrót (WEiI), id w USOS (`RE00000`), adres strony dla studentów |
| `kierunki` | `W`+`K` (`EF`) | nazwa, warianty nazwy z pytań („infa”, „ZIP”), profil |
| `programy` | kierunek, stopień, forma, cykl | semestry, ECTS, godziny, tytuł, praktyka, uchwała BIP (link), stan kontroli BIP a KRK |
| `bloki` | `S` z KRK | program, nazwa bloku (specjalności) |
| `plan` | blok, semestr, `mk` | nazwa, jednostka, W/C/L/P, suma, ECTS, egzamin, obligatoryjny |
| `karty` | `mk`, cykl | nazwa, status, formy zajęć, ECTS, język, jednostka, skrót treści, data pobrania |
| `karty_sekcje` | karta, sekcja | cel, literatura, wymagania, efekty, treści, nakład pracy, ocenianie, zadania (tekst) |
| `karty_fts` | — | indeks pełnotekstowy SQLite FTS5 nad `karty_sekcje` |
| `efekty_kierunkowe` | blok, cykl, symbol | treść, odniesienie do PRK |
| `usos_programy` | id USOS (`EF-DI`) | kierunek, stopień, forma; mapowanie na `kierunki` |
| `pobrania` | adres | data, kod odpowiedzi, skrót treści (odświeżanie przyrostowe) |

**Odpowiedź:**
- pytanie o przedmiot („jak zaliczyć bazy danych”, „jaka literatura do analizy”, „czy z fizyki jest egzamin”) trafia
  w program z pytania albo z profilu;
- potem przedmiot jest dopasowywany po nazwie (jest już `programs/match.matching_courses`);
- potem odczytywane są sekcje karty po kluczu: ocenianie, literatura i tak dalej;
- pytanie ogólne („na którym przedmiocie są sieci neuronowe”) przeszukuje FTS5 tylko w kartach programu osoby
  (kilkaset kart), a reranker ocenia kilkadziesiąt najlepszych fragmentów;
- karta trafia do odpowiedzi jako osobna karta „Karta przedmiotu” z linkiem do KRK, tak jak dziś „Program studiów”.

**Co się przy okazji poprawi:**
- opłata za powtarzanie zajęć dla cykli 2023–2025 (dziś godziny są tylko dla 2026/2027);
- kierunki ze skanów w BIP;
- wybór bloku w profilu.

**Rozmiar i koszty:**

| Pozycja | Szacunek |
|---|---|
| tekst kart | ok. 148 mln znaków przed usunięciem powtórzeń; bez powtórzeń mniej, bo kody w cyklach pokrywają się w 95% (5385 z 5631) |
| plik `studia.sqlite` z FTS5 | ok. 0,3–0,5 GB |
| pierwsze pobranie | ok. 19 tys. zapytań (18 154 karty i ok. 1000 planów); przy 0,5 s przerwy ok. 3 godzin (w nocy, jednorazowo); odpowiedź KRK trwa ok. 0,1 s |
| odświeżanie | bez okresowego odświeżania (decyzja 4); kartę spoza migawki aplikacja pobiera przy pytaniu |
| pamięć serwera | bez wzrostu: karty nie idą do wektorów, FTS5 czyta z dysku |

**Ryzyka:**
- **Zmiana HTML w KRK.**
  - Dwa formaty kart już istnieją.
  - Parser opiera się na nagłówkach sekcji, które są stałe.
  - Testy z zapisanymi stronami wychwycą zmianę.
- **Niezgodność KRK z BIP.**
  - Kontrola jak dziś w `reports/programy.md`: godziny i ECTS z KRK porównane z częścią 1 uchwały.
  - Rozbieżność trafia do raportu, nie do odpowiedzi.
- **Obciążenie KRK.**
  - Jedno zapytanie naraz, z losową przerwą 1,5–4 s.
  - Pobieranie jednorazowe i nocą, po jednym wydziale, z pominięciem kart już pobranych.
  - Deduplikacja kart między cyklami.
  - Nagłówek `User-Agent` przeglądarki (decyzja 4).
- **Dane osobowe w kartach** (koordynator, prowadzący, konsultacje): dane publiczne z KRK, zapisywane (decyzja 2).

## Lista do odhaczania

Oznaczenia: ✅ jest w systemie, ◐ częściowo, ⬜ brak.

Tabele pokazują stan z 9.11.2026 (po Etapie H). Bieżący stan, liczony na żywo z plików projektu, pokazuje strona „Stan danych”
(http://127.0.0.1:8003, usługa `stan` w `deploy/docker-compose.dev.yml` albo
`python -I -m prz_asystent.status`). Lista pozycji, z którą strona porównuje projekt, jest w
`corpus/plan-dokumentow.yaml`. Po dodaniu albo zmianie pozycji wystarczy odświeżyć stronę.

### A. Akty ogólnouczelniane (korpus prawny)

✅ Są w korpusie (38 dzieł):
- regulaminy:
  - regulamin studiów;
  - regulamin świadczeń i ustalenia z Samorządem;
  - regulamin stypendiów z własnego funduszu;
  - regulamin Szkoły Doktorskiej;
  - regulamin studiów podyplomowych;
  - regulamin domów studenckich;
  - regulamin Samorządu Studenckiego;
  - regulamin zajęć zdalnych;
  - regulamin CIB;
  - regulamin praw autorskich;
  - regulamin pracy, wynagradzania i organizacyjny;
  - przeciwdziałanie mobbingowi;
- statut;
- opłaty: zasady, powtarzanie, wysokość;
- organizacja roku akademickiego;
- rekrutacja na studia i do Szkoły Doktorskiej;
- praktyki studenckie (zasady uczelniane);
- prace dyplomowe (zasady uczelniane);
- Erasmus+;
- CJO (Księga Jakości i informacja o egzaminach);
- CSA (WF i AFWF);
- Rzecznik Praw Studentów;
- BON;
- sprawy dyscyplinarne;
- stopnie (doktor, habilitacja);
- ustawa PSWiN;
- rozporządzenia: w sprawie studiów, stypendiów ministra, wynagrodzeń;
- wyciąg z ustawy o świadczeniach opieki zdrowotnej.

⬜ Do dodania (znalezione 8.11.2026):

| Status | Akt | Po co | Źródło |
|---|---|---|---|
| ⬜ | zarządzenie Rektora nr 108/2021 — elektroniczna karta obiegowa | pytanie kontrolne 20 z audytu („obiegówka”) kończyło się odmową | plik na stronie WEiI „do pobrania” |
| ⬜ | uchwała Senatu nr 51/2019 — potwierdzanie efektów uczenia się | uznawanie efektów zdobytych poza studiami | BIP |
| ⬜ | uchwała Senatu nr 29/2025 — zasady tworzenia programów studiów | pytania o konstrukcję programu (ECTS za praktyki, przedmioty do wyboru) | BIP |
| ⬜ | zarządzenie Rektora nr 122/2020 — Uczelniany System Zapewniania Jakości Kształcenia | ankiety, hospitacje, weryfikacja efektów (raczej dla pracowników) | do odnalezienia w BIP |
| ⬜ | zarządzenie Rektora nr 19/2023 — przechowywanie prac etapowych | „jak długo uczelnia trzyma moje kolokwium” | do odnalezienia w BIP |
| ✅ | wykaz formularzy ogólnouczelnianych (IOS, zwolnienie z opłat do Rektora) | pytania „jaki wniosek złożyć” | strony „do pobrania” wydziałów (wzory wspólne) i strony świadczeń; magazyn studiów, tabela `formularze` (9.11.2026) |

Stan 9.11.2026: zarządzenia 108/2021, uchwały 51/2019 i 29/2025 są w korpusie; zarządzeń 122/2020 i 19/2023 nie ma
w BIP (pominięte); wykaz formularzy jest w magazynie studiów. Strona „Stan danych”: akty 42/42.

### B. Uchwały Senatu z programami studiów (BIP, podstawa prawna)

| Status | Cykl | Posiedzenia z uchwałami programowymi | Uwagi |
|---|---|---|---|
| ◐ | 2026/2027 | 30.04.2026 (21–24), 28.05.2026 (34–36), 30.06.2026 (46–50) | 50 programów w magazynie; 38 wariantów bez uchwały z tekstem (12 plików to skany: część WBMiL, WBIŚiA, WMT, WCh) pominiętych — decyzja: pokryte z KRK, bo kierunek ma w cyklu komplet planów i kart; 9 wariantów WBMiL czeka na komplet kart |
| ⬜ | 2025/2026 | 24.04.2025, 29.05.2025, 30.06.2025 | numery do spisania z BIP |
| ⬜ | 2024/2025 | 25.04.2024 (10, 11), 23.05.2024 (14–18), 28.06.2024, 17.10.2024 (13) | tylko I stopień |
| ⬜ | 2023/2024 | 30.03.2023 (15–17), 27.04.2023 (21–24), 25.05.2023 (29–40), 29.06.2023 (66–70), 21.12.2023 (82, 83) | tylko I stopień |
| ⬜ | zmiany programów | uchwały „w sprawie zmian w programach” z lat 2023–2026 | wersje programu w obrębie cyklu |

Numery uchwał z lat 2023–2025 wyszukano automatycznie w treści stron posiedzeń. Przed pobraniem trzeba je sprawdzić
ręcznie: część może dotyczyć tworzenia kierunków albo zmian, a uchwały grudniowe — naboru na II stopień od semestru
letniego.

### C. Kierunki w KRK (plany, karty, efekty) — cykle aktywne

Liczby kart to unikalne karty w danym cyklu dla całego kierunku (wszystkie bloki, stopnie i formy). Karty II stopnia
są potrzebne tylko z cykli 2025 i 2026. „Program BIP 2026/27” to obecny magazyn z uchwał.

| Wydział | Kierunek | Kod KRK/USOS | Stopnie i formy | Bloki 2026 | Karty 2026 / 2025 / 2024 / 2023 | Program BIP 2026/27 | Plany KRK (4 cykle) | Karty przedmiotów | Efekty kierunkowe | Egzamin dyplomowy: zagadnienia |
|---|---|---|---|---|---|---|---|---|---|---|
| WBIŚiA | Architektura | `BA` | I st, II st | 4 | 110 / 109 / 109 / 107 | ◐ II st | ✅ | ✅ | ✅ | ✅ |
| WBIŚiA | Budownictwo | `BB` | I nst, I st, II nst, II st | 13 | 210 / 210 / 208 / 210 | ◐ I nst, I st | ✅ | ✅ | ✅ | ✅ |
| WBIŚiA | Civil engineering | `BCE` | I st | 2 | 39 / 39 / 39 / 39 | ⬜ | ✅ | ✅ | ✅ | ⬜ |
| WBIŚiA | Energetyka | `BN` | I st, II st | 4 | 74 / 74 / 74 / 74 | ◐ I st | ✅ | ✅ | ✅ | ✅ |
| WBIŚiA | Geodezja i planowanie przestrzenne | `BG` | I nst, I st, II nst, II st | 4 | 122 / 122 / 122 / 122 | ◐ II nst, II st | ✅ | ✅ | ✅ | ✅ |
| WBIŚiA | Inżynieria środowiska | `BS` | I nst, I st, II nst, II st | 14 | 181 / 181 / 181 / 183 | ◐ I nst, I st | ✅ | ✅ | ✅ | ✅ |
| WBIŚiA | Transport | `BTD` | I st | 2 | 59 / 61 / 60 / 60 | ⬜ | ✅ | ✅ | ✅ | ✅ |
| WBMiL | Clean Energy | `MA` | II st | 2 | 29 / 29 / 29 / 29 | ⬜ | ✅ | ✅ | ✅ | ⬜ |
| WBMiL | Inżynieria mechaniczna | `MC` | I st | 4 | 74 / 74 / 74 / 74 | ⬜ | ✅ | ◐ | ✅ | ✅ |
| WBMiL | Inżynieria wzornictwa przemysłowego | `MW` | I st, II st | 3 | 89 / 70 / 70 / 70 | ✅ | ✅ | ◐ | ✅ | ✅ |
| WBMiL | Inżynieria środków transportu | `MS` | I st, II st | 6 | 143 / 146 / 146 / 145 | ✅ | ✅ | ◐ | ✅ | ✅ |
| WBMiL | Lotnictwo i kosmonautyka | `ML` | I st, II st | 11 | 263 / 263 / 247 / 247 | ⬜ | ✅ | ◐ | ✅ | ✅ |
| WBMiL | Mechanika i budowa maszyn | `MM` | I nst, I st, II nst, II st | 37 | 413 / 413 / 413 / 413 | ⬜ | ✅ | ◐ | ✅ | ✅ |
| WBMiL | Mechatronika | `ME` | I st, II st | 4 | 93 / 93 / 93 / 93 | ✅ | ✅ | ◐ | ✅ | ✅ |
| WBMiL | Nowoczesne materiały lotnicze | `MN` | I st, II st | 2 | 68 / — / — / — | ⬜ | ✅ | ◐ | ✅ | ⬜ |
| WBMiL | Zarządzanie i inżynieria produkcji | `MP` | I nst, I st, II nst, II st | 16 | 294 / 276 / 274 / 274 | ✅ | ✅ | ◐ | ✅ | ✅ |
| WCh | Biotechnologia | `CH` | I st, II nst, II st | 10 | 183 / 182 / 182 / 182 | ⬜ | ✅ | ✅ | ✅ | ✅ |
| WCh | Chemical Engineering and Technology | `CCE` | I st | 2 | 58 / 58 / 58 / 58 | ⬜ | ✅ | ✅ | ✅ | ⬜ |
| WCh | Inżynieria chemiczna i procesowa | `CP` | I st | 3 | 63 / 62 / 62 / 62 | ⬜ | ✅ | ✅ | ✅ | ✅ |
| WCh | Inżynieria farmaceutyczna | `CF` | I st, II st | 3 | 83 / 82 / 82 / 82 | ⬜ | ✅ | ✅ | ✅ | ✅ |
| WCh | Technologia chemiczna | `CC` | I st, II nst, II st | 13 | 192 / 189 / 189 / 189 | ◐ II st | ✅ | ✅ | ✅ | ✅ |
| WCh | Technologie wodorowe | `CW` | II nst, II st | 2 | 50 / 50 / 50 / 50 | ⬜ | ✅ | ✅ | ✅ | ⬜ |
| WEiI | Automatyka i robotyka | `EA` | I st, II st | 3 | 84 / 84 / 84 / 78 | ✅ | ✅ | ✅ | ✅ | ✅ |
| WEiI | Elektromobilność | `EM` | I st | 1 | 44 / 44 / 44 / 44 | ✅ | ✅ | ✅ | ✅ | ✅ |
| WEiI | Elektronika i telekomunikacja | `ET` | I st, II st | 4 | 87 / 87 / 87 / 87 | ✅ | ✅ | ✅ | ✅ | ✅ |
| WEiI | Elektrotechnika | `EE` | I nst, I st, II nst, II st | 12 | 279 / 279 / 181 / 181 | ✅ | ✅ | ✅ | ✅ | ✅ |
| WEiI | Informatyka | `EF` | I nst, I st, II nst, II st | 14 | 288 / 288 / 288 / 258 | ✅ | ✅ | ✅ | ✅ | ✅ |
| WMT | Inteligentne systemy i technologie produkcji | `KIP` | I nst, I st, II nst, II st | 12 | 167 / — / — / — | ⬜ | ✅ | ✅ | ✅ | ⬜ |
| WMT | Mechanika i budowa maszyn | `KM` | II nst, II st | 4 | 76 / 76 / 76 / — | ⬜ | ✅ | ✅ | ✅ | ✅ |
| WMT | Zarządzanie i inżynieria produkcji | `KP` | I nst, I st | 8 | 144 / 144 / 144 / — | ⬜ | ✅ | ✅ | ✅ | ✅ |
| WMiFS | Inżynieria i analiza danych | `FDP` | I st, II st | 3 | 80 / 95 / 92 / 91 | ◐ I st | ✅ | ✅ | ✅ | ✅ |
| WMiFS | Inżynieria w medycynie | `FI` | I st, II st | 2 | 69 / 75 / 91 / 99 | ◐ I st | ✅ | ✅ | ✅ | ✅ |
| WMiFS | Matematyka | `FK` | I st, II st | 21 | 110 / 77 / 77 / 78 | ✅ | ✅ | ✅ | ✅ | ✅ |
| WZ | Bezpieczeństwo wewnętrzne | `ZB` | I nst, I st, II nst, II st | 19 | 288 / 288 / 290 / 290 | ✅ | ✅ | ✅ | ✅ | ✅ |
| WZ | Finanse i rachunkowość | `ZF` | I nst, I st | 12 | 177 / 167 / 141 / 141 | ✅ | ✅ | ✅ | ✅ | ✅ |
| WZ | Finanse i rachunkowość | `ZFP` | II nst, II st | 8 | 96 / 88 / 86 / 86 | ✅ | ✅ | ✅ | ✅ | ✅ |
| WZ | Inżynieria procesów biznesowych | `ZIZ` | I nst, I st | 6 | 165 / 165 / 163 / 163 | ⬜ | ✅ | ✅ | ✅ | ⬜ |
| WZ | Logistyka | `ZL` | I nst, I st, II nst, II st | 16 | 218 / 240 / 264 / 264 | ◐ II nst, II st | ✅ | ✅ | ✅ | ✅ |
| WZ | Modern Management | `ZME` | I st, II st | 6 | 47 / 47 / 47 / — | ⬜ | ✅ | ✅ | ✅ | ✅ |
| WZ | Zarządzanie | `ZZ` | I nst, I st, II nst, II st | 26 | 394 / 394 / 394 / 397 | ✅ | ✅ | ✅ | ✅ | ✅ |

Stan programów z BIP 2026/27: 14 kierunków w pełni (✅), 9 częściowo (◐) i 17 wcale (⬜). Wśród tych ostatnich są
kierunki ze skanów (WCh, WMT, Lotnictwo i kosmonautyka, Mechanika i budowa maszyn) oraz kierunki, których uchwał
z 2026 r. jeszcze nie spisano.

Co widać w spisie:
- **Nowe kierunki od 2026:** Nowoczesne materiały lotnicze i Inteligentne systemy i technologie produkcji (WMT) mają
  tylko cykl 2026.
- **Brak cyklu 2023:** WMT (Mechanika i budowa maszyn, ZIP) i Modern Management.
- **Karty zmieniają się między cyklami:** np. Elektrotechnika ma 181 kart w cyklach 2023–2024 i 279 od 2025,
  a Matematyka 78 i 110.

Kierunki z dwóch wydziałów (Zarządzanie i inżynieria produkcji, Mechanika i budowa maszyn: WBMiL i WMT) to osobne
programy. Strony KRK „H”, „T” i „W” to aliasy wydziałów F i Z (te same bloki), pominięte w liczbach.

### D. Dokumenty wydziałowe

Sekcje znalezione na stronach wydziałów 8.11.2026, sprawdzone ponownie 9.11.2026.

| Kategoria | WEiI | WZ | WCh | WBIŚiA | WMiFS | WMT | WBMiL | Do bazy jako |
|---|---|---|---|---|---|---|---|---|
| formularze i wnioski („do pobrania”) | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | wykaz (tytuł i link), bez treści |
| praktyki (zasady wydziałowe i kierunkowe) | ✅ | ✅ | ✅ | ✅ (+ praktyka architektoniczna) | ✅ | ✅ | ✅ | korpus z atrybutem wydziału |
| praca dyplomowa (procedury, wytyczne, szablony) | ✅ | ✅ | ✅ | ✅ (+ wytyczne Architektury) | ✅ | ✅ | ✅ | korpus albo informacja jednostki |
| egzamin dyplomowy (procedura i wykaz zagadnień na kierunek) | ✅ inż. i mgr | ✅ zagadnienia | ✅ | ✅ | ✅ | ✅ | ✅ „zagadnienia do weryfikacji efektów” | osobna tabela: zagadnienia na kierunek |
| wybory specjalności i przedmiotów (zasady, terminy) | pominięte¹ | pominięte² | ✅ | pominięte² | pominięte¹ | pominięte² | pominięte² | informacja jednostki |
| harmonogram obron i terminy egzaminów | ✅ | pominięte² | pominięte² | pominięte² | pominięte² | pominięte² | ✅ „egzaminy” | informacja jednostki (bieżący semestr) |
| dziekanat (godziny, kontakt), prodziekani | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | informacja jednostki |
| rozkłady zajęć | link | link | link | link | link | link | link | tylko link (plan zajęć zmienia się co tydzień) |
| ogłoszenia | pomijamy | | | | | | | — |

¹ Strona bez treści: tylko lista ogłoszeń o terminach wyborów (sprawdzone 9.11.2026).
² Brak sekcji na stronie wydziału (menu „dla studentów” sprawdzone 9.11.2026).

Stan 9.11.2026: 38 z 38 sekcji. Zamiast 30 sekcji z 8.11 jest 38, bo sprawdzenie stron wydziałów znalazło dziekanaty
wszystkich 7 wydziałów oraz egzamin dyplomowy WZ, WCh i WBIŚiA. Pominiętych jest 11 sekcji: 2 strony bez treści
(wybory WEiI i WMiFS) i 9, których wydziały nie mają. Strona „Stan danych” nie pokazuje już „sekcja nieustalona”.

### E. Integracje i słowniki

| Status | Pozycja | Uwagi |
|---|---|---|
| ✅ | profil USOS (zakres `studies`): kierunek, wydział, stopień, forma, cykl, semestr | działa od 8.11.2026 |
| ✅ | mapowanie id programu USOS → kierunek KRK (`EF-DI` → `E`/`F`, stacjonarne, I st.) | 99 ze 103 programów (pozostałe 4: studia podyplomowe), 9.11.2026 |
| ✅ | wybór bloku (specjalności) w „Twoje studia” | lista bloków z KRK dla kierunku i rocznika osoby, 9.11.2026 |
| ✅ | słownik nazw kierunków i przedmiotów z pytań („infa”, „ZIP”, „analiza 1”) | `corpus/slownik.yaml`: sekcje `kierunki` (z kontekstem: „na infie”), `kierunki_wprost` (skróty: AiR, EiT, ZIP, MiBM, LiK…) i `przedmioty` („analiza 1”, „bazki”, „AiSD”, „SO”); skrótu „JSA” nie ma w żadnym planie KRK |
| ✅ | cykle dydaktyczne z USOS (`terms`) | `services/terms/terms_index` (70 semestrów), tabela `terminy`; bieżący semestr osoby z rocznika |

### F. Poza KRK

| Status | Pozycja | Uwagi |
|---|---|---|
| ✅ | Szkoła Doktorska: program kształcenia i plan | uchwała Senatu nr 14/2023 (zał. 1) z BIP: 8 semestrów, 13 przedmiotów (28 wierszy planu), 590 godz., 28 ECTS, 23 efekty uczenia się, treści programowe; program `SD` dla cykli 2023–2026 |
| ✅ | kierunki anglojęzyczne (Civil engineering, Chemical Engineering and Technology, Clean Energy, Modern Management) | polskie odpowiedniki i „po angielsku” w słowniku; karty po angielsku (np. „Structural mechanics” dla „mechanika budowli”), odpowiedź po polsku z nazwą przedmiotu w oryginale |
| pominięte | studia podyplomowe (programy) | decyzja 5: nie dodajemy |

## Kolejność wdrażania

1. **Magazyn studiów i plany z KRK dla czterech cykli** — zrobione 9.11.2026 (sekcja „Stan wdrożenia”).
2. **Mapowanie USOS → KRK i wybór bloku w profilu** — zrobione 9.11.2026.
3. **Karty przedmiotów** — parser, FTS5, karta „Karta przedmiotu” i pobieranie w locie zrobione; komplet kart
   pobrany dla WEiI i WMiFS (9.11), a w Etapie H dla WCh, WMT, WBIŚiA i WZ. WBMiL — pobieranie w toku
   (`studia karty --wydzialy M`, wznawialne); brakującą kartę aplikacja pobiera też w trakcie odpowiedzi.
4. **Dokumenty wydziałowe** — zrobione 9.11.2026 (Etap H): praktyki, dyplomowanie, egzamin dyplomowy, wybory,
   harmonogramy i dziekanaty 7 wydziałów w korpusie z atrybutem wydziału; wykaz formularzy (decyzja 3) i zagadnienia
   na egzamin dyplomowy w magazynie studiów.
5. **Brakujące akty ogólnouczelniane** z tabeli A — zrobione 9.11.2026 (karta obiegowa, potwierdzanie efektów, zasady
   programów); zarządzeń 122/2020 i 19/2023 nie ma w BIP.
6. ~~Uchwały programowe 2023–2025 z BIP~~ — nie robimy (decyzja 1).
7. **Efekty kierunkowe, kierunki anglojęzyczne**, a na końcu **program Szkoły Doktorskiej** (decyzja 5) — zrobione
   9.11.2026 (Etap H).

## Decyzje (9.11.2026)

1. **Źródło planów:** KRK (`krk.prz.edu.pl/plany.pl`) jest głównym źródłem planów wszystkich 40 kierunków w aktywnych
   cyklach (I stopień: 2023–2026, II stopień: 2025–2026). Uchwał programowych z BIP z lat 2023–2025 nie pobieramy. Dla
   2026/2027 zostaje powiązanie z uchwałami, które już są (część 1: semestry, ECTS, tytuł, praktyka, link do uchwały).
2. **Koordynatorzy i prowadzący:** nazwiska z publicznych kart KRK zapisujemy i pokazujemy, bo studenci pytają, kto
   odpowiada za przedmiot.
3. **Formularze:** tylko wykaz (tytuł, wydział lub jednostka, link do pobrania), bez treści pustych formularzy.
4. **Bez okresowego odświeżania:**
   - jednorazowa migawka w `data/studia.sqlite`, bez botów i harmonogramów dla KRK i stron wydziałów (temat na przyszłość);
   - deduplikacja kart między cyklami;
   - dla starszych cykli najpierw przedmioty z semestrów realizowanych w bieżącym i poprzednim roku;
   - kartę spoza migawki aplikacja pobiera w trakcie odpowiedzi i zapisuje na stałe;
   - skrypt pobierania używa nagłówka przeglądarki, losowej przerwy 1,5–4 s i pomija karty, które już są (wznawianie,
     po jednym wydziale).
5. **Studia podyplomowe i Szkoła Doktorska:** programów studiów podyplomowych nie dodajemy; program Szkoły Doktorskiej
   na koniec, po kierunkach.

## Stan wdrożenia (9.11.2026)

| Element | Stan |
|---|---|
| Magazyn studiów `data/studia.sqlite` | 289 programów (kierunek, stopień, forma, cykl) wszystkich 7 wydziałów, w tym 50 z danymi z części 1 uchwał 2026/2027 |
| Plany KRK | 968 bloków w aktywnych cyklach (I stopień 2023–2026, II stopień 2025–2026), surowe strony w `data/raw/krk/plany` |
| Karty przedmiotów | WEiI i WMiFS komplet: 3346 par (przedmiot, cykl) z 1636 stron (deduplikacja −52%), 17 971 sekcji |
| Karty pozostałych wydziałów | 14 808 par (WBIŚiA 2487, WBMiL 4866, WCh 1816, WMT 1069, WZ 4570): pobierane w trakcie odpowiedzi albo `studia karty --wydzialy …` |
| Słownik USOS → KRK | 99 ze 103 programów (pozostałe 4: studia podyplomowe) |
| Akty z tabeli A | 108/2021, 51/2019, 29/2025 w korpusie; 122/2020 i 19/2023 pominięte (nie ma ich w BIP) |
| Kontrola godzin uchwała–KRK | 12 rozbieżności w `reports/studia.md`, bo w KRK suma bloku obejmuje tylko jego przedmioty |

Pobieranie przebiegło bez błędów (nagłówek przeglądarki, przerwa 1,5–4 s). Postęp widać na stronie „Stan danych” (port
8003).

## Stan wdrożenia — Etap H (9.11.2026)

| Element | Stan |
|---|---|
| Strona „Stan danych” | akty 42/42, sekcje wydziałów 38/38 (11 pominiętych z podanym powodem), integracje i pozycje spoza KRK 7/7, plany 968/968, efekty 968/968, karty 17 405/18 154 (brakuje tylko części WBMiL), programy z uchwał 50/59 (38 wariantów pominiętych — pokryte z KRK; 9 wariantów WBMiL czeka na karty) |
| Wykaz formularzy | 319 pozycji 7 wydziałów i stron świadczeń, w tym 142 wzory ogólnouczelniane; karta „Formularze” w odpowiedzi |
| Dokumenty wydziałowe | 29 dzieł (praktyki, dyplomowanie, egzamin dyplomowy, wybory, harmonogramy, dziekanaty), 96 dokumentów, 537 przepisów; osobna pula kandydatów i −6 pkt dla dokumentów innego wydziału albo przy nieznanym wydziale |
| Zagadnienia na egzamin dyplomowy | 5028 zagadnień, 51 par (kierunek, stopień), 33 kierunki; pliki i strony wydziałów, moduł zagadnień dyplomowych KRK (tylko WEiI ma w nim treść) |
| Efekty kierunkowe | 968 bloków, 37 396 efektów |
| Karty przedmiotów | komplet dla WEiI, WMiFS, WCh, WMT, WBIŚiA i WZ: 13 288 par (przedmiot, cykl); WBMiL 4117 z 4866 — pobieranie w toku (`studia karty --wydzialy M`, wznawialne) |
| Słownik kierunków i przedmiotów | `corpus/slownik.yaml`: 18 kierunków z nazwą potoczną, 19 skrótów i nazw jednoznacznych, 24 wzorce przedmiotów |
| Cykle dydaktyczne USOS | 70 semestrów; bieżący semestr osoby z rocznika |
| Szkoła Doktorska | program z uchwały Senatu nr 14/2023: 13 przedmiotów, 8 semestrów, 590 godz., 28 ECTS, 23 efekty; cykle 2023–2026 |
| Kierunki anglojęzyczne | pytania po polsku dopasowują karty angielskie, odpowiedź po polsku |

Ewaluacja: 15 pytań o przedmioty (`reports/ewaluacja-przedmioty.md`) — zachowanie, właściwa karta i fragmenty kluczowe
po 100%; 142 pytania zbioru głównego — wyszukiwanie bez zmian (top 10 95%, MRR 0,86), odpowiedzi: wymagane przepisy
90%, fragmenty kluczowe 93% (P014 z kontrolą warunku zgody; wzorce B006 i B011 zatwierdzone), trafne cytaty 62%,
zachowanie 99%, wersje 100%.
