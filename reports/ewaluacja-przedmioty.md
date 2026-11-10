# Ewaluacja: pytania o przedmioty

Zbiór: `eval/przedmioty.yaml` (28 pytań), data: 2026-11-10. Raport generuje `python -m prz_asystent.evaluation przedmioty`. Odpowiedzi opierają się na magazynie studiów (karty przedmiotów z KRK, plany, program Szkoły Doktorskiej), więc miary są inne niż w zbiorze głównym: zachowanie, właściwa karta, fragmenty kluczowe (w odpowiedzi albo na pokazanej karcie) i liczba zdań z zasadami regulaminowymi bez podstawy, które kontrola usunęła.

| Miara | Wynik |
|---|---|
| zachowanie | 100% |
| karta | 100% |
| fragmenty kluczowe | 100% |
| usunięte zasady bez podstawy | 0 |
| średni czas | 0.9 s |

| Pytanie | Zakres | Rodzaj | Karta | Kluczowe | Usunięte zasady | Czas |
|---|---|---|---|---|---|---|
| S001: Kto jest koordynatorem przedmiotu Bazy danych na informatyce I stopnia? | koordynator | odpowiedz | tak | 100% | 0 | 0.2 s |
| S002: Jak zaliczyć bazy danych? | warunki zaliczenia (profil USOS) | odpowiedz | tak | 100% | 0 | 10.2 s |
| S003: Ile punktów ECTS ma przedmiot Algorytmy i struktury danych na informatyce I stopnia? | ECTS | odpowiedz | tak | 100% | 0 | 1.0 s |
| S004: Czy z systemów operacyjnych jest egzamin? | egzamin czy zaliczenie (skrót „SO” — słownik) | odpowiedz | tak | 100% | 0 | 1.9 s |
| S005: Jaka jest literatura do analizy matematycznej 1 na matematyce I stopnia? | literatura | odpowiedz | tak | 100% | 0 | 0.7 s |
| S006: Jakie są wymagania wstępne do algebry liniowej na matematyce I stopnia? | wymagania wstępne | odpowiedz | tak | 100% | 0 | 0.6 s |
| S007: Ile godzin ma mechanika budowli na budownictwie I stopnia i w którym semestrze jest? | godziny i semestr | odpowiedz | tak | 100% | 0 | 0.6 s |
| S008: Jak zaliczyć chemię fizyczną na technologii chemicznej I stopnia? | warunki zaliczenia (WCh, karta pobrana w Etapie H) | odpowiedz | tak | 100% | 0 | 1.5 s |
| S009: Kto prowadzi mikrobiologię ogólną na biotechnologii I stopnia? | koordynator i prowadzący (WCh) | odpowiedz | tak | 100% | 0 | 0.0 s |
| S010: Jak zaliczyć mechanikę budowli? | kierunek anglojęzyczny — pytanie po polsku, karta po angielsku | odpowiedz | tak | 100% | 0 | 2.2 s |
| S011: Na którym przedmiocie na informatyce I stopnia uczymy się o sieciach neuronowych? | wyszukiwanie w kartach (FTS5) | odpowiedz | tak | 100% | 0 | 0.1 s |
| S012: Ile punktów ECTS ma teoria obwodów na elektrotechnice I stopnia i czy kończy się egzaminem? | ECTS i forma zaliczenia | odpowiedz | tak | 100% | 0 | 0.5 s |
| S013: Kto prowadzi bazki na infie I stopnia? | nazwy potoczne kierunku i przedmiotu (słownik) | odpowiedz | tak | 100% | 0 | 0.0 s |
| S014: Jakie mam przedmioty w tym semestrze? | bieżący semestr z rocznika i kalendarza USOS (semestr 5); bez wybranej specjalności w tabeli są tylko przedmioty wspólne (10.11.2026), specjalność wybiera się przyciskiem | odpowiedz | tak | 100% | 0 | 1.3 s |
| S015: Jakie przedmioty są w programie Szkoły Doktorskiej? | program Szkoły Doktorskiej (uchwała Senatu) | odpowiedz | tak | 100% | 0 | 0.3 s |
| S016: jakie zajęcia mam w tym semestrze? | II stopień od semestru letniego (cykl 2025/2026 → semestr 2 w listopadzie 2026), warianty do wyboru | odpowiedz | tak | 100% | 0 | 1.2 s |
| S017: ja jestem na 2 semestrze | korekta semestru w rozmowie — pełna lista, nie przedmioty o podobnych nazwach | odpowiedz | tak | 100% | 0 | 0.0 s |
| S018: a na pierwszym? | druga korekta semestru w rozmowie („a na pierwszym?”) | odpowiedz | tak | 100% | 0 | 0.0 s |
| S019: Jakie mam przedmioty w tym semestrze? | II stopień od lata ze specjalnością (pełny plan specjalności) | odpowiedz | tak | 100% | 0 | 0.0 s |
| S020: jakie zajęcia mam w tym semestrze? | II stopień 4-semestralny od października (semestr 3), bez wybranej specjalności | odpowiedz | tak | 100% | 0 | 0.0 s |
| S021: Jakie mam zajęcia w tym semestrze? | plan wspólny i dodatek specjalnościowy (Przedmioty wspólne + Zarządzanie bezpieczeństwem transportu) | odpowiedz | tak | 100% | 0 | 1.4 s |
| S022: Jakie przedmioty są na 3 semestrze informatyki I stopnia? | numer semestru w pytaniu, bez profilu | odpowiedz | tak | 100% | 0 | 0.0 s |
| S023: Jakie zajęcia są na 3 semestrze? | grupy wybieralne (języki, zajęcia wybieralne) jako warianty do wyboru | odpowiedz | tak | 100% | 0 | 1.3 s |
| S024: jakie zajęcia mam w tym semestrze? | semestr z profilu (etap USOS albo wybór w „Twoje studia”) ma pierwszeństwo przed kalendarzem | odpowiedz | tak | 100% | 0 | 0.0 s |
| S025: Jakie przedmioty prowadzi dr hab. Strzałka? | przedmioty osoby z kart (nazwisko, tytuł zawęża osoby o tym samym nazwisku) | odpowiedz | tak | 100% | 0 | 0.1 s |
| S026: Kto prowadzi historię matematyki? | prowadzący przedmiotu bez kierunku w pytaniu i profilu | odpowiedz | tak | 100% | 0 | 0.0 s |
| S027: Kto jest koordynatorem statystyki wielowymiarowej? | koordynator przedmiotu z profilu (karta przedmiotu) | odpowiedz | tak | 100% | 0 | 1.4 s |
| S028: Czego uczy prof. Górnickiego? | nazwisko w dopełniaczu | odpowiedz | tak | 100% | 0 | 0.1 s |
