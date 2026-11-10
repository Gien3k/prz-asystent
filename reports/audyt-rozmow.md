# Audyt rozmów wieloturowych (Bielik, cały potok)

Data: 2026-11-10. Dialogi z reports/plan-naprawy-konwersacji.md (część 7.2) i pytania łączone; stan rozmowy i akcje przycisków jak w aplikacji, prawdziwy interpreter modelu.

- dialogi bez problemów: **13 z 13**;
- tury o dane bez wywołania modelu: 37 z 38 (97%);
- średni czas tury: 3.01 s (tury bez modelu: 0.38 s).

| Dialog | Wynik | Tury | Wywołania modelu |
|---|---|---|---|
| D1 — zgłoszona rozmowa: współlokator z MiBM, odwołania, powrót do siebie | tak | 9 | 0 |
| D2 — prowadzący między rocznikami (Informatyka kwantowa) | tak | 4 | 0 |
| D3 — zmiana zdania i odpowiedź na dopytanie (bez profilu) | tak | 6 | 0 |
| D4 — skróty myślowe (profil) | tak | 5 | 0 |
| D5 — lepkość podmiotu przez dygresję prawną | tak | 7 | 3 |
| D6 — lista osób i zaimki | tak | 4 | 0 |
| D7 — odwołanie poza listą | tak | 2 | 0 |
| D8 — kierunek podany wprost jest lepki (bez profilu) | tak | 3 | 0 |
| D9 — „w tamtym semestrze” | tak | 2 | 0 |
| D12 — zasada pokrycia | tak | 2 | 1 |
| M1 — pytanie łączone: plan + formularz | tak | 1 | 0 |
| M2 — pytanie łączone: prowadzący + egzaminy | tak | 1 | 0 |
| M3 — pytanie łączone: formularz + przepis | tak | 1 | 1 |

## D1 — zgłoszona rozmowa: współlokator z MiBM, odwołania, powrót do siebie

| Tura | Droga | Model | Czas | Problemy |
|---|---|---|---|---|
| jakie zajęcia ma mój współlokator z mechaniki i budowy maszyn | leksykon | 0 | 0.19 s | — |
| WBMiL (Rzeszów), II stopień, stacjonarne | akcja | 0 | 0.03 s | — |
| a jakie zajęcia ma w 2 semestrze? | leksykon | 0 | 0.04 s | — |
| a kto prowadzi ten pierwszy? | leksykon | 0 | 0.02 s | — |
| a ten drugi? | leksykon | 0 | 8.26 s | — |
| a u mnie? | leksykon | 0 | 0.03 s | — |
| a z czego mam egzaminy? | leksykon | 0 | 0.02 s | — |
| ile zapłacę jak nie zdam tych dwóch pierwszych? | leksykon | 0 | 0.05 s | — |
| Wróć do kierunku współlokatora | akcja | 0 | 0.01 s | — |

## D2 — prowadzący między rocznikami (Informatyka kwantowa)

| Tura | Droga | Model | Czas | Problemy |
|---|---|---|---|---|
| kto prowadzi informatykę kwantową? | leksykon | 0 | 0.04 s | — |
| a w roczniku 2026/2027? | leksykon | 0 | 0.02 s | — |
| kiedy ma konsultacje? | leksykon | 0 | 0.3 s | — |
| a u mnie kto to prowadzi? | leksykon | 0 | 0.02 s | — |

## D3 — zmiana zdania i odpowiedź na dopytanie (bez profilu)

| Tura | Droga | Model | Czas | Problemy |
|---|---|---|---|---|
| jakie zajęcia są na 3 semestrze informatyki | leksykon | 0 | 0.03 s | — |
| pierwszy stopień | leksykon | 0 | 0.01 s | — |
| nie, jednak zaoczne | leksykon | 0 | 0.01 s | — |
| a rok wyżej? | leksykon | 0 | 0.01 s | — |
| a rocznik 2024/2025? | leksykon | 0 | 0.01 s | — |
| a egzaminy? | leksykon | 0 | 0.01 s | — |

## D4 — skróty myślowe (profil)

| Tura | Droga | Model | Czas | Problemy |
|---|---|---|---|---|
| co mam w tym semestrze | leksykon | 0 | 0.03 s | — |
| a na 1? | leksykon | 0 | 0.02 s | — |
| a egzaminy? | leksykon | 0 | 0.02 s | — |
| a na 3? | leksykon | 0 | 0.02 s | — |
| a poprzedni? | leksykon | 0 | 0.02 s | — |

## D5 — lepkość podmiotu przez dygresję prawną

| Tura | Droga | Model | Czas | Problemy |
|---|---|---|---|---|
| jakie zajęcia ma mój współlokator z mechaniki i budowy maszyn | leksykon | 0 | 0.04 s | — |
| WBMiL (Rzeszów), II stopień, stacjonarne | akcja | 0 | 0.03 s | — |
| a co to jest wpis warunkowy? | model | 1 | 74.39 s | — |
| czy on może go dostać po 1 semestrze? | model | 1 | 15.81 s | — |
| czy ja mogę wziąć urlop dziekański? | model | 1 | 13.98 s | — |
| dzięki | leksykon | 0 | 0.02 s | — |
| a jakie ma egzaminy na 2? | leksykon | 0 | 0.02 s | — |

## D6 — lista osób i zaimki

| Tura | Droga | Model | Czas | Problemy |
|---|---|---|---|---|
| kto prowadzi Statystykę wielowymiarową i Analizy statystyczne? | leksykon | 0 | 0.12 s | — |
| kiedy ten pierwszy ma konsultacje? | leksykon | 0 | 0.04 s | — |
| jakie jeszcze przedmioty prowadzi? | leksykon | 0 | 0.04 s | — |
| a ten drugi? | leksykon | 0 | 0.04 s | — |

## D7 — odwołanie poza listą

| Tura | Droga | Model | Czas | Problemy |
|---|---|---|---|---|
| co mam w tym semestrze | leksykon | 0 | 0.03 s | — |
| a ten dwudziesty? | leksykon | 0 | 0.01 s | — |

## D8 — kierunek podany wprost jest lepki (bez profilu)

| Tura | Droga | Model | Czas | Problemy |
|---|---|---|---|---|
| ile semestrów ma budownictwo I stopnia? | leksykon | 0 | 4.33 s | — |
| a jakie są zajęcia na 2? | leksykon | 0 | 0.02 s | — |
| a na architekturze? | leksykon | 0 | 0.02 s | — |

## D9 — „w tamtym semestrze”

| Tura | Droga | Model | Czas | Problemy |
|---|---|---|---|---|
| co mam w tym semestrze | leksykon | 0 | 0.03 s | — |
| a kto prowadził informatykę kwantową w tamtym semestrze? | leksykon | 0 | 0.04 s | — |

## D12 — zasada pokrycia

| Tura | Droga | Model | Czas | Problemy |
|---|---|---|---|---|
| Jakie mam zajęcia w tym semestrze? | leksykon | 0 | 0.04 s | — |
| Ile wynosi stypendium rektora w tym semestrze? | model | 1 | 6.86 s | — |

## M1 — pytanie łączone: plan + formularz

| Tura | Droga | Model | Czas | Problemy |
|---|---|---|---|---|
| jakie mam zajęcia w tym semestrze i skąd pobrać wniosek o IOS? | leksykon | 0 | 0.07 s | — |

## M2 — pytanie łączone: prowadzący + egzaminy

| Tura | Droga | Model | Czas | Problemy |
|---|---|---|---|---|
| kto prowadzi analizę statystyczną i z czego mam egzaminy? | leksykon | 0 | 0.06 s | — |

## M3 — pytanie łączone: formularz + przepis

| Tura | Droga | Model | Czas | Problemy |
|---|---|---|---|---|
| skąd pobrać formularz o IOS i jakie są warunki stypendium rektora? | leksykon | 1 | 16.11 s | — |
