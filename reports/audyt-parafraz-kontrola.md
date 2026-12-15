# Audyt parafraz (Bielik, cały potok)

> **Uwaga (11.11.2026):** ten przebieg przerwał brak środków na koncie dostawcy API (błąd 402 „Insufficient wallet balance”) — tury bez zrozumienia kończyły się dopytaniem po 0,2 s. Poprzedni przebieg na tym samym kodzie (przed poprawką pytania prawnego w prośbie łączonej, która tych pytań nie dotyczy): 25/25. Do powtórzenia po doładowaniu konta: `python -I -m prz_asystent.evaluation parafrazy --kontrola`.


Data: 2026-11-11. Pytania w brzmieniach potocznych, w czasie przeszłym i przyszłym, nienapisane pod wzorce w kodzie; kontrola: pytania o przepisy nie mogą dostać karty danych.

**Wynik: 1/25.** Odpowiedzi natychmiastowe: 25; mediana czasu 0.2 s.

| Nr | Oczekiwana | Pytanie | Rozumiane jako | Karty | Czas | Wynik |
|---:|---|---|---|---|---:|---|
| 1 | program | co mam teraz, tzn. jakie przedmioty w tym semie | — | — | 0.4 | ✗ brak karty „program” (są: ['dopytanie']; dopytanie) |
| 2 | program | rozpiska przedmiotów na 7 semestr | — | — | 0.3 | ✗ brak karty „program” (są: ['dopytanie']; dopytanie) |
| 3 | program | plan studiów logistyka licencjat 2 semestr | — | — | 0.2 | ✗ brak karty „program” (są: żadne; dopytanie) |
| 4 | dopytanie | kumpel studiuje zarządzanie i inżynierię produkcji, co mają na czwartym semestrze | — | — | 0.2 | ✓ |
| 5 | przedmiot | jak wygląda zaliczenie z ekonomii | — | — | 0.2 | ✗ brak karty „przedmiot” (są: ['dopytanie']; dopytanie) |
| 6 | przedmiot | literatura do sieci komputerowych 1 | — | — | 0.2 | ✗ brak karty „przedmiot” (są: ['dopytanie']; dopytanie) |
| 7 | przedmiot | o czym jest przedmiot drzewa decyzyjne | — | — | 0.2 | ✗ brak karty „przedmiot” (są: ['dopytanie']; dopytanie) |
| 8 | prowadzacy | dr inż. Bartosz Trybus - jakie ma przedmioty | — | — | 0.2 | ✗ brak karty „prowadzacy” (są: żadne; dopytanie) |
| 9 | prowadzacy | godziny konsultacji dr Kowalika | — | — | 0.2 | ✗ brak karty „prowadzacy” (są: ['dopytanie']; dopytanie) |
| 10 | formularze | potrzebuję papier na urlop zdrowotny | — | — | 0.1 | ✗ brak karty „formularze” (są: ['dopytanie']; dopytanie) |
| 11 | formularze | gdzie jest podanie o IOS | — | — | 0.2 | ✗ brak karty „formularze” (są: ['dopytanie']; dopytanie) |
| 12 | formularze | wniosek o zmianę tematu pracy mgr - skąd | — | — | 0.2 | ✗ brak karty „formularze” (są: ['dopytanie']; dopytanie) |
| 13 | oplata | ile za warunek z algorytmów i struktur danych | — | — | 0.2 | ✗ brak karty „oplata” (są: ['dopytanie']; dopytanie) |
| 14 | kalkulator | jak nie zdam statystyki wielowymiarowej to co | — | — | 0.2 | ✗ brak karty „kalkulator” (są: ['dopytanie']; dopytanie) |
| 15 | zagadnienia | zagadnienia do obrony inżynierki z informatyki | — | — | 0.2 | ✗ brak karty „zagadnienia” (są: ['dopytanie']; dopytanie) |
| 16 | tresci | na czym uczą SQL-a | — | — | 0.2 | ✗ brak karty „tresci” (są: ['dopytanie']; dopytanie) |
| 17 | tresci | czy będę miał coś o cyberbezpieczeństwie | — | — | 0.2 | ✗ brak karty „tresci” (są: ['dopytanie']; dopytanie) |
| 18 | porownanie | specjalności na infie - porównanie | — | — | 0.2 | ✗ brak karty „porownanie” (są: ['dopytanie']; dopytanie) |
| 19 | przepisy | czy mogę powtarzać rok drugi raz | — | — | 0.2 | ✗ pytanie o przepisy przechwycone przez dane: ['dopytanie'] |
| 20 | przepisy | ile wynosi stypendium socjalne teraz | — | — | 0.2 | ✗ pytanie o przepisy przechwycone przez dane: ['dopytanie'] |
| 21 | przepisy | kiedy trzeba zapłacić czesne w tym semestrze | — | — | 0.2 | ✗ pytanie o przepisy przechwycone przez dane: ['dopytanie'] |
| 22 | przepisy | jak się odwołać od skreślenia z listy studentów | — | — | 0.2 | ✗ pytanie o przepisy przechwycone przez dane: ['dopytanie'] |
| 23 | przepisy | co mam zrobić żeby dostać stypendium rektora | — | — | 0.1 | ✗ pytanie o przepisy przechwycone przez dane: ['dopytanie'] |
| 24 | przepisy | jakie mam prawa jako student | — | — | 0.2 | ✗ pytanie o przepisy przechwycone przez dane: ['dopytanie'] |
| 25 | przepisy | ile mam czasu na oddanie pracy magisterskiej | — | — | 0.1 | ✗ pytanie o przepisy przechwycone przez dane: ['dopytanie'] |
