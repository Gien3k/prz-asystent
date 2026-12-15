# Audyt rozmów wieloturowych (Bielik, cały potok)

Data: 2026-11-11. Dialogi z reports/plan-naprawy-konwersacji.md (część 7.2) i pytania łączone; stan rozmowy i akcje przycisków jak w aplikacji, prawdziwy interpreter modelu.

- dialogi bez problemów: **14 z 14**;
- tury o dane bez wywołania modelu: 30 z 42 (71%);
- średni czas tury: 2.61 s (tury bez modelu: 1.00 s).

| Dialog | Wynik | Tury | Wywołania modelu |
|---|---|---|---|
| Z1 — rozmowa zgłoszona 9.3: powitanie, IOS, pracownia, „w tamtym roku”, prośba łączona | tak | 5 | 1 |
| D1 — zgłoszona rozmowa: współlokator z MiBM, odwołania, powrót do siebie | tak | 9 | 1 |
| D2 — prowadzący między rocznikami (Informatyka kwantowa) | tak | 4 | 4 |
| D3 — zmiana zdania i odpowiedź na dopytanie (bez profilu) | tak | 6 | 1 |
| D4 — skróty myślowe (profil) | tak | 5 | 0 |
| D5 — lepkość podmiotu przez dygresję prawną | tak | 7 | 0 |
| D6 — lista osób i zaimki | tak | 4 | 2 |
| D7 — odwołanie poza listą | tak | 2 | 0 |
| D8 — kierunek podany wprost jest lepki (bez profilu) | tak | 3 | 2 |
| D9 — „w tamtym semestrze” | tak | 2 | 1 |
| D12 — zasada pokrycia | tak | 2 | 1 |
| M1 — pytanie łączone: plan + formularz | tak | 1 | 0 |
| M2 — pytanie łączone: prowadzący + egzaminy | tak | 1 | 1 |
| M3 — pytanie łączone: formularz + przepis | tak | 1 | 0 |

## Z1 — rozmowa zgłoszona 9.3: powitanie, IOS, pracownia, „w tamtym roku”, prośba łączona

| Tura | Droga | Model | Czas | Problemy |
|---|---|---|---|---|
| cześć | pamiec | 0 | 0.12 s | — |
| potrzebuje wniosku o IOS | pamiec | 0 | 0.05 s | — |
| a kto prowadzi pracownię problemową 2? | model | 1 | 4.61 s | — |
| a w tamtym roku | pamiec | 0 | 3.07 s | — |
| a kto prowadzi sztuczną inteligęcję na moim wydziale ale na studiach inżynierski | pamiec | 0 | 4.05 s | — |

## D1 — zgłoszona rozmowa: współlokator z MiBM, odwołania, powrót do siebie

| Tura | Droga | Model | Czas | Problemy |
|---|---|---|---|---|
| jakie zajęcia ma mój współlokator z mechaniki i budowy maszyn | pamiec | 0 | 0.03 s | — |
| WBMiL (Rzeszów), II stopień, stacjonarne | akcja | 0 | 0.01 s | — |
| a jakie zajęcia ma w 2 semestrze? | pamiec | 0 | 0.01 s | — |
| a kto prowadzi ten pierwszy? | pamiec | 0 | 0.02 s | — |
| a ten drugi? | pamiec | 0 | 0.01 s | — |
| a u mnie? | model | 1 | 6.01 s | — |
| a z czego mam egzaminy? | pamiec | 0 | 0.01 s | — |
| ile zapłacę jak nie zdam tych dwóch pierwszych? | pamiec | 0 | 0.04 s | — |
| Wróć do kierunku współlokatora | akcja | 0 | 0.0 s | — |

## D2 — prowadzący między rocznikami (Informatyka kwantowa)

| Tura | Droga | Model | Czas | Problemy |
|---|---|---|---|---|
| kto prowadzi informatykę kwantową? | model | 1 | 7.59 s | — |
| a w roczniku 2026/2027? | model | 1 | 4.47 s | — |
| kiedy ma konsultacje? | model | 1 | 4.89 s | — |
| a u mnie kto to prowadzi? | model | 1 | 4.23 s | — |

## D3 — zmiana zdania i odpowiedź na dopytanie (bez profilu)

| Tura | Droga | Model | Czas | Problemy |
|---|---|---|---|---|
| jakie zajęcia są na 3 semestrze informatyki | model | 1 | 1.98 s | — |
| pierwszy stopień | pamiec | 0 | 0.01 s | — |
| nie, jednak zaoczne | pamiec | 0 | 0.01 s | — |
| a rok wyżej? | pamiec | 0 | 0.01 s | — |
| a rocznik 2024/2025? | pamiec | 0 | 0.01 s | — |
| a egzaminy? | pamiec | 0 | 0.0 s | — |

## D4 — skróty myślowe (profil)

| Tura | Droga | Model | Czas | Problemy |
|---|---|---|---|---|
| co mam w tym semestrze | pamiec | 0 | 0.01 s | — |
| a na 1? | pamiec | 0 | 0.01 s | — |
| a egzaminy? | pamiec | 0 | 0.01 s | — |
| a na 3? | pamiec | 0 | 0.01 s | — |
| a poprzedni? | pamiec | 0 | 0.01 s | — |

## D5 — lepkość podmiotu przez dygresję prawną

| Tura | Droga | Model | Czas | Problemy |
|---|---|---|---|---|
| jakie zajęcia ma mój współlokator z mechaniki i budowy maszyn | pamiec | 0 | 0.02 s | — |
| WBMiL (Rzeszów), II stopień, stacjonarne | akcja | 0 | 0.01 s | — |
| a co to jest wpis warunkowy? | pamiec | 0 | 9.45 s | — |
| czy on może go dostać po 1 semestrze? | pamiec | 0 | 10.1 s | — |
| czy ja mogę wziąć urlop dziekański? | pamiec | 0 | 12.08 s | — |
| dzięki | pamiec | 0 | 0.01 s | — |
| a jakie ma egzaminy na 2? | pamiec | 0 | 0.01 s | — |

## D6 — lista osób i zaimki

| Tura | Droga | Model | Czas | Problemy |
|---|---|---|---|---|
| kto prowadzi Statystykę wielowymiarową i Analizy statystyczne? | pamiec | 0 | 3.0 s | — |
| kiedy ten pierwszy ma konsultacje? | pamiec | 0 | 0.03 s | — |
| jakie jeszcze przedmioty prowadzi? | model | 1 | 6.08 s | — |
| a ten drugi? | model | 1 | 5.49 s | — |

## D7 — odwołanie poza listą

| Tura | Droga | Model | Czas | Problemy |
|---|---|---|---|---|
| co mam w tym semestrze | pamiec | 0 | 0.01 s | — |
| a ten dwudziesty? | pamiec | 0 | 0.01 s | — |

## D8 — kierunek podany wprost jest lepki (bez profilu)

| Tura | Droga | Model | Czas | Problemy |
|---|---|---|---|---|
| ile semestrów ma budownictwo I stopnia? | model | 1 | 5.03 s | — |
| a jakie są zajęcia na 2? | pamiec | 0 | 0.01 s | — |
| a na architekturze? | model | 1 | 5.81 s | — |

## D9 — „w tamtym semestrze”

| Tura | Droga | Model | Czas | Problemy |
|---|---|---|---|---|
| co mam w tym semestrze | pamiec | 0 | 0.02 s | — |
| a kto prowadził informatykę kwantową w tamtym semestrze? | model | 1 | 4.66 s | — |

## D12 — zasada pokrycia

| Tura | Droga | Model | Czas | Problemy |
|---|---|---|---|---|
| Jakie mam zajęcia w tym semestrze? | pamiec | 0 | 0.02 s | — |
| Ile wynosi stypendium rektora w tym semestrze? | model | 1 | 7.27 s | — |

## M1 — pytanie łączone: plan + formularz

| Tura | Droga | Model | Czas | Problemy |
|---|---|---|---|---|
| jakie mam zajęcia w tym semestrze i skąd pobrać wniosek o IOS? | pamiec | 0 | 4.07 s | — |

## M2 — pytanie łączone: prowadzący + egzaminy

| Tura | Droga | Model | Czas | Problemy |
|---|---|---|---|---|
| kto prowadzi analizę statystyczną i z czego mam egzaminy? | model | 1 | 5.72 s | — |

## M3 — pytanie łączone: formularz + przepis

| Tura | Droga | Model | Czas | Problemy |
|---|---|---|---|---|
| skąd pobrać formularz o IOS i jakie są warunki stypendium rektora? | pamiec | 0 | 15.33 s | — |
