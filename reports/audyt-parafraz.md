# Audyt parafraz (Bielik, cały potok)

> **Uwaga (11.11.2026):** ten przebieg przerwał brak środków na koncie dostawcy API (błąd 402 „Insufficient wallet balance”) — tury bez zrozumienia kończyły się dopytaniem po 0,2 s. Poprzedni przebieg na tym samym kodzie (przed poprawką pytania prawnego w prośbie łączonej, która tych pytań nie dotyczy): 66/66. Do powtórzenia po doładowaniu konta: `python -I -m prz_asystent.evaluation parafrazy`.


Data: 2026-11-11. Pytania w brzmieniach potocznych, w czasie przeszłym i przyszłym, nienapisane pod wzorce w kodzie; kontrola: pytania o przepisy nie mogą dostać karty danych.

**Wynik: 41/66.** Odpowiedzi natychmiastowe: 60; mediana czasu 0.1 s.

| Nr | Oczekiwana | Pytanie | Rozumiane jako | Karty | Czas | Wynik |
|---:|---|---|---|---|---:|---|
| 1 | program | Jakie miałem zajęcia na 1 semestrze studiów magisterskich i z czego były egzaminy? | — | Program studiów: Inżynieria i analiza danych, drugiego stopnia, stacjonarne, 202 | 4.2 | ✓ |
| 2 | program | Jakie miałem zajęcia na 1 semestrze studiów magisterskich | — | Program studiów: Inżynieria i analiza danych, drugiego stopnia, stacjonarne, 202 | 0.0 | ✓ |
| 3 | formularze | Potrzebuję wniosek o podanie na IOS | — | Formularze: 1 | 0.0 | ✓ |
| 4 | dopytanie | A jakie zajęcia ma mój współlokator który studiuje mechanikę i budowę maszyn na 2 semestrze studia magisterskie | — | — | 0.0 | ✓ |
| 5 | program | co ja właściwie mam teraz na studiach? | — | Program studiów: Inżynieria i analiza danych, drugiego stopnia, stacjonarne, 202 | 0.0 | ✓ |
| 6 | program | pokaż mi mój plan na ten semestr | — | Program studiów: Inżynieria i analiza danych, drugiego stopnia, stacjonarne, 202 | 0.0 | ✓ |
| 7 | program | wypisz przedmioty z czwartego semestru | — | Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2024/2025, semest | 0.0 | ✓ |
| 8 | program | Co mnie czeka na szóstym semestrze? | — | Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2024/2025, semest | 0.0 | ✓ |
| 9 | program | z czego będę miał egzaminy w tej sesji? | — | Program studiów: Inżynieria i analiza danych, drugiego stopnia, stacjonarne, 202 | 0.0 | ✓ |
| 10 | program | ile mam egzaminów w tym semestrze i z czego | — | Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2024/2025, semest | 0.0 | ✓ |
| 11 | program | przedmioty na 3 semie | — | Program studiów: Logistyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr  | 0.0 | ✓ |
| 12 | program | jakie przedmioty realizowałem na pierwszym roku w semestrze zimowym | — | Program studiów: Lotnictwo i kosmonautyka, pierwszego stopnia, stacjonarne, 2024 | 0.0 | ✓ |
| 13 | program | Co jest na 1 semestrze informatyki inżynierskiej stacjonarnie? | Jakie zajęcia są na 1. semestrze kierunku Informatyka, I stopnia, stacjonarnych? | Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2026/2027, semest | 6.7 | ✓ |
| 14 | dopytanie | moja dziewczyna jest na budownictwie, co ona ma na 3 semestrze? | — | — | 0.0 | ✓ |
| 15 | przedmiot | co trzeba zrobić żeby zdać bazy danych | — | Karta przedmiotu: Bazy danych (Informatyka) | 7.5 | ✓ |
| 16 | przedmiot | z jakich książek uczyć się do algorytmów i struktur danych | Jaka jest literatura do przedmiotu Algorytmy i struktury danych na moich studiach? | Karta przedmiotu: Algorytmy i struktury danych (Informatyka) | 10.8 | ✓ |
| 17 | przedmiot | ile ects jest za statystykę wielowymiarową | — | Karta przedmiotu: Statystyka wielowymiarowa (Inżynieria i analiza danych) | 0.0 | ✓ |
| 18 | przedmiot | kto wykłada systemy operacyjne | — | Karta przedmiotu: Systemy operacyjne (Informatyka) | 0.0 | ✓ |
| 19 | przedmiot | czy z ekonomii jest egzamin czy zaliczenie | Czy z przedmiotu Ekonomia jest egzamin czy zaliczenie na moich studiach? | Karta przedmiotu: Ekonomia (Logistyka) | 8.9 | ✓ |
| 20 | prowadzacy | czego uczy Paszkiewicz | — | Prowadzący: dr inż. Andrzej Paszkiewicz (18 przedmiotów) | 0.1 | ✓ |
| 21 | prowadzacy | u kogo ma zajęcia dr Kowalik, tzn. co on prowadzi | Jakie przedmioty prowadzi dr Kowalik? | Prowadzący: dr inż. Marcin Kowalik (10 przedmiotów) | 5.8 | ✓ |
| 22 | prowadzacy | kiedy mogę złapać dr Paszkiewicza na konsultacjach | Kiedy dr inż. Andrzej Paszkiewicz ma konsultacje? | Prowadzący: dr inż. Andrzej Paszkiewicz (18 przedmiotów) | 4.8 | ✓ |
| 23 | prowadzacy | jak się skontaktować z prof. Korkoszem, kiedy ma dyżur | Jak się skontaktować z prof. Korkoszem i kiedy ma dyżur? | Prowadzący: dr hab. inż. prof. PRz Mariusz Korkosz (24 przedmiotów) | 4.8 | ✓ |
| 24 | formularze | daj mi druk na dziekankę | — | Formularze: 1 | 0.0 | ✓ |
| 25 | formularze | chcę złożyć podanie o warunek, gdzie to jest | — | Formularze: 1 | 0.0 | ✓ |
| 26 | formularze | szukam wzoru podania o wznowienie studiów | — | Formularze: 1 | 0.0 | ✓ |
| 27 | formularze | jaki papier muszę złożyć żeby zrezygnować ze studiów | — | Formularze: 1 | 0.0 | ✓ |
| 28 | formularze | masz link do wniosku o powtarzanie przedmiotu? | — | Formularze: 1 | 0.0 | ✓ |
| 29 | oplata | ile mnie wyniesie poprawianie baz danych za rok | — | Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2024/2025; Wylicz | 0.0 | ✓ |
| 30 | oplata | koszt powtórki statystyki wielowymiarowej | — | Program studiów: Inżynieria i analiza danych, drugiego stopnia, stacjonarne, 202 | 0.0 | ✓ |
| 31 | kalkulator | oblałem drzewa decyzyjne i analizy statystyczne, co teraz | Co się stanie i ile zapłacę, jeśli nie zdałem przedmiotów Drzewa decyzyjne i Analizy staty | kalkulator | 5.7 | ✓ |
| 32 | kalkulator | czy przejdę dalej jak uwalę dwa przedmioty po 5 ects | Czy przejdę dalej, jeśli nie zdam dwóch przedmiotów po 5 ECTS? | kalkulator | 5.8 | ✓ |
| 33 | kalkulator | nie zaliczę pythona, co mi grozi i ile zapłacę | — | Program studiów: Inżynieria i analiza danych, drugiego stopnia, stacjonarne, 202 | 4.0 | ✓ |
| 34 | zagadnienia | z czego pytają na obronie magisterki | — | Zagadnienia: FDP (22) | 0.0 | ✓ |
| 35 | zagadnienia | pytania na egzamin inżynierski | — | Zagadnienia: EF (22) | 0.0 | ✓ |
| 36 | zagadnienia | co trzeba umieć na obronę licencjatu z logistyki | — | Zagadnienia: ZL (100) | 0.0 | ✓ |
| 37 | tresci | czy na moich studiach uczą dockera | — | tresci | 0.0 | ✓ |
| 38 | tresci | na którym przedmiocie będzie uczenie maszynowe | — | Karta przedmiotu: Zaawansowane metody eksploracji danych (Inżynieria i analiza d | 0.2 | ✓ |
| 39 | tresci | gdzie na politechnice można się nauczyć programowania robotów | Gdzie na Politechnice Rzeszowskiej można się nauczyć programowania robotów? | tresci | 2.1 | ✓ |
| 40 | porownanie | nie wiem którą specjalność wziąć, czym one się różnią | — | porownanie | 0.1 | ✓ |
| 41 | porownanie | co mogę sobie wybrać z obieralnych w tym semestrze | — | porownanie | 0.0 | ✓ |
| 42 | przepisy | Czy mogę wziąć urlop dziekański na pierwszym roku? | — | — | 0.6 | ✗ błąd odpowiedzi |
| 43 | przepisy | Ile wynosi stypendium rektora w tym semestrze? | — | — | 0.8 | ✗ błąd odpowiedzi |
| 44 | przepisy | Co grozi za plagiat w pracy dyplomowej? | — | — | 0.2 | ✗ pytanie o przepisy przechwycone przez dane: ['dopytanie'] |
| 45 | przepisy | Jaką średnią trzeba mieć na dyplom z wyróżnieniem? | — | — | 0.2 | ✗ pytanie o przepisy przechwycone przez dane: ['dopytanie'] |
| 46 | przepisy | Do kiedy trzeba złożyć pracę magisterską? | — | — | 0.2 | ✗ pytanie o przepisy przechwycone przez dane: ['dopytanie'] |
| 47 | przepisy | Kiedy zaczyna się sesja zimowa? | — | — | 0.1 | ✗ pytanie o przepisy przechwycone przez dane: [] |
| 48 | przepisy | Ile razy mogę podchodzić do egzaminu? | — | — | 0.2 | ✗ pytanie o przepisy przechwycone przez dane: ['dopytanie'] |
| 49 | przepisy | Czy mogę mieszkać w akademiku na urlopie dziekańskim? | — | — | 0.2 | ✗ pytanie o przepisy przechwycone przez dane: ['dopytanie'] |
| 50 | przepisy | Jakie warunki trzeba spełnić żeby dostać IOS? | — | — | 0.8 | ✗ błąd odpowiedzi |
| 51 | przepisy | Kto może dostać stypendium socjalne? | — | — | 0.2 | ✗ pytanie o przepisy przechwycone przez dane: ['dopytanie'] |
| 52 | przepisy | Co grozi za nieobecności na zajęciach? | — | — | 0.1 | ✗ pytanie o przepisy przechwycone przez dane: ['dopytanie'] |
| 53 | przepisy | Kiedy są ferie zimowe w tym semestrze? | — | — | 0.2 | ✗ pytanie o przepisy przechwycone przez dane: ['dopytanie'] |
| 54 | przepisy | Ile kosztuje akademik w tym semestrze? | — | — | 0.2 | ✗ pytanie o przepisy przechwycone przez dane: ['dopytanie'] |
| 55 | przedmiot | ile godzin ma grafika komputerowa | — | — | 0.2 | ✗ brak karty „przedmiot” (są: ['dopytanie']; dopytanie) |
| 56 | przedmiot | pokaż sylabus baz danych | — | — | 0.1 | ✗ brak karty „przedmiot” (są: ['dopytanie']; dopytanie) |
| 57 | przedmiot | kto jest koordynatorem grafiki komputerowej | — | — | 0.2 | ✗ brak karty „przedmiot” (są: ['dopytanie']; dopytanie) |
| 58 | formularze | muszę napisać podanie o przedłużenie terminu oddania pracy dyplomowej | — | — | 0.2 | ✗ brak karty „formularze” (są: ['dopytanie']; dopytanie) |
| 59 | prowadzacy | co prowadzi w lecie dr Kowalik | — | — | 0.1 | ✗ brak karty „prowadzacy” (są: żadne; dopytanie) |
| 60 | prowadzacy | jakie zajęcia ma teraz prof. Majka | — | — | 0.2 | ✗ brak karty „prowadzacy” (są: ['dopytanie']; dopytanie) |
| 61 | program | wypisz mi wszystkie egzaminy na 5 semestrze | — | — | 0.1 | ✗ brak karty „program” (są: ['dopytanie']; dopytanie) |
| 62 | program | co było na drugim semestrze | — | — | 0.2 | ✗ brak karty „program” (są: ['dopytanie']; dopytanie) |
| 63 | tresci | czy na logistyce jest coś o SAP | — | — | 0.1 | ✗ brak karty „tresci” (są: ['dopytanie']; dopytanie) |
| 64 | oplata | mam warunek z fizyki 1, ile zapłacę | — | — | 0.1 | ✗ brak karty „oplata” (są: ['dopytanie']; dopytanie) |
| 65 | zagadnienia | lista pytań na obronę inżynierską | — | — | 0.1 | ✗ brak karty „zagadnienia” (są: ['dopytanie']; dopytanie) |
| 66 | porownanie | jakie są specjalności na moim kierunku i która jest najlżejsza | — | — | 0.1 | ✗ brak karty „porownanie” (są: ['dopytanie']; dopytanie) |
