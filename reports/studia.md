# Magazyn studiów

Raport generuje `python -m prz_asystent.studia buduj` (2026-11-09). Baza: `data/studia.sqlite` — poza indeksem wyszukiwania przepisów. Źródła: publiczny KRK (plany i karty przedmiotów, cykle aktywne), część 1 programów z uchwał Senatu dla 2026/2027 (BIP), słownik programów USOS.

Programy (kierunek, stopień, forma, cykl): 289, w tym z danymi z uchwał Senatu: 50. Karty (przedmiot, cykl): 17759, z czego 11013 wspólnych ze starszym albo nowszym cyklem (deduplikacja). Sekcje kart: 74104. Programy USOS przypisane do kierunków KRK: 99.

| Wydział | Programy | Bloki w cyklach | Wiersze planów | Karty potrzebne (przedmiot, cykl) | Karty w magazynie |
|---|---|---|---|---|---|
| PRz | 4 | 4 | 112 | 52 | 52 |
| WBIŚiA | 56 | 118 | 4576 | 2487 | 2487 |
| WBMiL | 60 | 264 | 12655 | 4866 | 4471 |
| WCh | 34 | 88 | 3900 | 1816 | 1816 |
| WEiI | 40 | 104 | 5251 | 2488 | 2488 |
| WMT | 20 | 56 | 1436 | 1069 | 1069 |
| WMiFS | 18 | 68 | 1172 | 858 | 858 |
| WZ | 61 | 270 | 10996 | 4570 | 4570 |

## Dane wydziałów, kalendarz i Szkoła Doktorska

- efekty kierunkowe: 968 bloków w cyklach z tabelą efektów (KRK, EFK=T);
- formularze (wykaz, decyzja 3): 319 pozycji;
- zagadnienia na egzamin dyplomowy: 5028 zagadnień dla 51 par (kierunek, stopień);
- semestry z kalendarza USOS: 70;
- Szkoła Doktorska (uchwała Senatu): programy w 4 cyklach.

## Kontrola: łączna liczba godzin z uchwały a suma planu w KRK

Rozbieżność trafia tylko do raportu; w odpowiedzi liczby z uchwały (część 1), przedmioty z KRK.

| Kierunek | Stopień | Forma | Cykl | Uchwała | KRK (bloki) |
|---|---|---|---|---|---|
| Geodezja i planowanie przestrzenne | drugiego stopnia | niestacjonarne | 2026/2027 | 1025 | [545] |
| Geodezja i planowanie przestrzenne | drugiego stopnia | stacjonarne | 2026/2027 | 1350 | [870] |
| Automatyka i robotyka | drugiego stopnia | stacjonarne | 2026/2027 | 1145 | [785] |
| Inżynieria i analiza danych | pierwszego stopnia | stacjonarne | 2026/2027 | 3395 | [2675] |
| Matematyka | drugiego stopnia | stacjonarne | 2026/2027 | 1500 | [60, 90, 120, 1500] |
| Matematyka | pierwszego stopnia | stacjonarne | 2026/2027 | 2265 | [0, 60, 90, 120, 480, 2265] |
| Bezpieczeństwo wewnętrzne | drugiego stopnia | niestacjonarne | 2026/2027 | 1134 | [222, 552] |
| Bezpieczeństwo wewnętrzne | drugiego stopnia | stacjonarne | 2026/2027 | 1395 | [285, 750, 1035] |
| Bezpieczeństwo wewnętrzne | pierwszego stopnia | niestacjonarne | 2026/2027 | 1948 | [309, 919] |
| Bezpieczeństwo wewnętrzne | pierwszego stopnia | stacjonarne | 2026/2027 | 2550 | [465, 1365] |
| Finanse i rachunkowość | drugiego stopnia | niestacjonarne | 2026/2027 | 1128 | [96, 489, 768] |
| Finanse i rachunkowość | drugiego stopnia | stacjonarne | 2026/2027 | 1440 | [120, 675, 1080] |
