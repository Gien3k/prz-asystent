# Propozycje rozwoju asystenta PRz (rekonesans, 9.11.2026)

Tryb: sam rekonesans — bez zmian w kodzie i bazach, bez wywołań API Bielika. Źródła: `data/eval_runs/audyt-2026-11-09.jsonl`
(252 scenariusze, 393 odpowiedzi modelu), `data/eval_runs/odpowiedzi-wszystkie-2026-11-09.jsonl` (142 pytania),
`data/studia.sqlite`, `api/static/app.js`. Koszt i ryzyko: Mały / Średni / Duży.

## Najważniejsze ustalenia

- **Ściana tekstu:** żadna z 393 odpowiedzi audytu nie ma ani jednego znaku nowej linii. Aplikacja umie rysować akapity
  i listy (`renderText`), ale model ich nie produkuje; 95 odpowiedzi ma listę wciśniętą w jedno zdanie („1) …, 2) …”).
- **Model przepisuje tabelę, którą i tak pokazujemy:** 101 odpowiedzi wylicza godziny i ECTS każdego przedmiotu, choć ta
  sama tabela stoi niżej na karcie. Lista zajęć semestru to 215 tur, średnio 10,9 s każda.
- **Metryczka w kółko:** 104 odpowiedzi podają „studia … stopnia, stacjonarne”, 88 — pełną nazwę wydziału, 226 — cykl;
  w 39 przypadkach ta sama metryczka wraca w kolejnej turze tej samej rozmowy.
- **Czas:** mediana 10,2 s; 202 z 393 odpowiedzi powyżej 10 s, 45 powyżej 15 s. Etapy (mediana): analiza pytania 2,2 s,
  wyszukiwanie 0,7 s, odpowiedź modelu 6,9 s. 48 krótkich pytań (poniżej 45 znaków) czekało ponad 12 s.
- **Odpowiedzi awaryjne:** 14 odpowiedzi z danych karty (limit czasu albo zastąpiony tekst modelu). Są poprawne, ale to
  jedno długie zdanie zaczynające się od metryczki („Kierunek …, studia …, cykl kształcenia … (Wydział …): na 1.
  semestrze w planie są …”).
- **Cytaty:** precyzja 62,5% przy kompletności 91%; górna granica przy idealnym filtrze to 94%. Z 141 nietrafnych
  cytatów 65 to inne ustępy tego samego paragrafu, 44 — inny akt (często ustawa obok regulaminu), 32 — ten sam akt, inny
  paragraf. 107 z nich ma potwierdzony dosłowny cytat, więc sama kontrola cytatu ich nie odsieje. 54 ze 142 odpowiedzi
  ma dokładnie 3 cytaty. Najsilniejszy sygnał to pozycja w wyszukiwaniu: trafne cytaty mają medianę pozycji 0,
  nietrafne — 3.
- **Interfejs:** wiersze tabeli planu semestru i tabeli prowadzącego nie są klikalne; brak ocen odpowiedzi (kciuk),
  brak podpowiedzi kolejnych pytań, brak udostępniania i wydruku.
- **Dane:** 17 812 kart przedmiotów, 74 115 sekcji (treści, literatura, ocenianie, nakład pracy…), 8743 karty
  z godzinami konsultacji, 10 520 pozycji planu z egzaminem, 5028 zagadnień dyplomowych (33 kierunki; tylko 107
  powiązanych z kartą przedmiotu), 319 formularzy w 32 sprawach, 37 488 efektów kierunkowych, kalendarz semestrów USOS.

## Obszar 1. Jakość odpowiedzi, styl, formatowanie, czas

**#1 Odpowiedzi szablonowe bez modelu dla pytań czysto o dane.** Lista zajęć semestru, przedmioty prowadzącego,
zagadnienia, formularz, wyliczenie opłaty: całą treść znamy z bazy, a model tylko ją przepisuje (215 tur po 10,9 s).
Tekst składa kod (1–2 zdania + karta), model jest wołany tylko, gdy pytanie wymaga interpretacji („z czego najtrudniej
zdać?”, pytanie łączone z regulaminem). Efekt: odpowiedź poniżej 1 s zamiast ~11 s dla ponad połowy pytań o studia, zero
halucynacji w tych odpowiedziach. Koszt: Średni. Ryzyko: Małe — ewaluacja 142 pytań nietknięta; w ewaluacji przedmiotów
trzeba sprawdzić fragmenty kluczowe.

**#2 Struktura wizualna odpowiedzi.** 0 z 393 odpowiedzi ma akapit albo listę. Polecenie dla modelu z przykładem
(pierwsze zdanie = odpowiedź wprost, potem lista punktów, najważniejsza liczba wyróżniona) plus poprawka w kodzie, która
rozbija wyliczenie „1) …, 2) …” na linie, a w aplikacji pogrubienie kwot, terminów i nazw przedmiotów. Koszt: Mały.
Ryzyko: Małe/Średnie — zmiana polecenia wymaga jednego przebiegu ewaluacji (kontrola fragmentów kluczowych i cytatów).

**#3 Metryczka raz, potem skrót.** Pełny opis (kierunek, stopień, forma, cykl, wydział) tylko na karcie i w pierwszej
odpowiedzi rozmowy; dalej „na Twoim kierunku” / „na 2. semestrze”. Pod maską: wskazówka dla modelu bez pełnej metryczki,
gdy poprzednia tura dotyczyła tego samego programu, i przycięcie metryczki w szablonach. Dotyczy 104 odpowiedzi,
39 powtórzeń w rozmowach. Koszt: Mały. Ryzyko: Małe.

**#4 Nie przepisuj tabeli.** Gdy karta ma tabelę, model dostaje nazwy przedmiotów bez godzin i ECTS oraz zakaz ich
wypisywania (101 odpowiedzi je powtarza; najdłuższa ma 2364 znaki). Odpowiedź skraca się o połowę, a czas modelu spada
proporcjonalnie do długości. Koszt: Mały (częściowo zbędne po #1). Ryzyko: Małe.

**#5 Analiza pytania bez modelu, gdy nie jest potrzebna.** Analiza (data stanu prawnego, rocznik, podział pytania)
kosztuje 2,2 s w każdej turze, także przy „Jakie mam zajęcia?”. Pytania bez dat, lat i spójników łączących sprawy
rozstrzyga wyrażenie regularne; model analizuje tylko resztę. Zysk ~2 s na większości pytań. Koszt: Mały. Ryzyko:
Średnie — trzeba porównać wynik z modelem na 142 pytaniach (na sucho, z pamięci podręcznej).

**#6 Lepsze odpowiedzi awaryjne i natychmiastowy szkic.** Odpowiedź awaryjna w tym samym formacie co szablon z #1 (zdanie
+ lista), a przy pytaniach o dane karta pojawia się od razu, zanim model skończy pisać (dziś karta czeka na cały tekst).
Użytkownik widzi wynik po ~1 s, tekst dopisuje się pod spodem. Koszt: Średni (zdarzenie „karty” w strumieniu SSE).
Ryzyko: Małe.

**#7 Krótki tryb odpowiedzi.** Limit długości zależny od pytania: pytanie zamknięte („czy…”, „ile…”, „kiedy…”) —
najwyżej 2–3 zdania, szczegóły w rozwijanym „Więcej”. Mediana 622 znaków, 50 odpowiedzi ponad 900. Koszt: Mały. Ryzyko:
Średnie — krótsza odpowiedź może zgubić fragment kluczowy (93% dziś); do sprawdzenia przebiegiem ewaluacji.

## Obszar 2. Precyzja cytowań

**#8 Dwa poziomy podstawy prawnej: „Podstawa” i „Zobacz też”.** Cytat zostaje w podstawie, gdy jest blisko najlepszego
cytowanego w rankingu wyszukiwania; pozostałe potwierdzone cytaty przechodzą do zwiniętej sekcji „Zobacz też” (nic nie
znika). Symulacja na 134 pytaniach z rankingiem z pliku wyników:

| Wariant | Trafne cytaty | Wymagane przepisy |
|---|---:|---:|
| dziś | 62,5% | 91,0% |
| pozycja ≤ najlepsza + 2 albo ten sam § co najlepszy | 67,4% | 89,6% |
| pozycja ≤ najlepsza + 2 albo pierwszy cytat modelu | 73,1% | 88,4% |
| pozycja ≤ najlepsza + 2 | 75,6% | 87,7% |
| tylko najlepszy | 85,8% | 77,2% |

Uczciwie: sam ranking nie daje wzrostu bez straty — każde +5 pkt precyzji kosztuje ~1,3 pkt kompletności, głównie
w pytaniach wieloprzepisowych (0,70 → 0,60–0,65). W działającym systemie zamiast pozycji są oceny rerankera (próg
względny do najlepszej), co powinno ciąć celniej; do potwierdzenia jednym przebiegiem ewaluacji. Koszt: Średni.
Ryzyko: Średnie.

**#9 Sąsiednie ustępy jako jeden cytat.** 65 ze 141 nietrafnych cytatów to inny ustęp tego samego paragrafu; miara
„ten sam paragraf” wynosi 78%. Gdy model cytuje 2–3 ustępy jednego paragrafu, karta pokazuje jeden wpis „§ 31 ust. 2–4”
z zaznaczonym ustępem wiodącym; do miary i do listy trafia ustęp z najwyższą oceną. Koszt: Średni. Ryzyko: Średnie
(kompletność przy wzorcach z kilkoma ustępami).

**#10 Jeden akt wiodący: regulamin przed ustawą.** 44 nietrafne cytaty są z innego aktu niż wzorzec — typowo ustawa
(art. 83, art. 312) obok przepisu regulaminu, który ją powtarza. Reguła: gdy to samo rozstrzyga akt uczelni, ustawa
idzie do „Zobacz też”. Część tych przypadków to też braki wzorca — przegląd i dopisanie do `dopuszczalne` w
`eval/przeglad.yaml` (bez zmian w systemie). Koszt: Mały. Ryzyko: Małe.

**#11 Koniec z odruchem „trzech cytatów”.** 54 ze 142 odpowiedzi ma dokładnie 3 cytaty. Polecenie: „wskaż tylko
przepisy, bez których odpowiedź byłaby nieprawdziwa; zwykle 1–2”. Tanie, ale efekt znany dopiero po przebiegu
ewaluacji. Koszt: Mały. Ryzyko: Średnie (kompletność).

## Obszar 3. Interaktywność i UX

**#12 Klikalne przedmioty wszędzie.** Wiersz w tabeli planu semestru, w tabeli prowadzącego i w zagadnieniach otwiera
kartę przedmiotu w panelu bocznym (sekcje: zaliczenie, literatura, prowadzący, treści) — bez pytania do modelu, z
nowego punktu API `/api/przedmiot`. Dziś te tabele to ślepy zaułek. Koszt: Średni. Ryzyko: Małe.

**#13 Klikalni prowadzący.** Nazwisko na karcie przedmiotu otwiera listę jego przedmiotów i godziny konsultacji (8743
karty je mają). Koszt: Mały (dane i karta już są). Ryzyko: Małe.

**#14 Podpowiedzi kolejnych pytań.** Pod odpowiedzią 2–3 przyciski wyliczane z kart, bez modelu: po liście semestru —
„Z czego mam egzamin?”, „Ile kosztuje powtarzanie…?”; po karcie przedmiotu — „Literatura”, „Kto prowadzi?”; po
przepisie o urlopie — „Pobierz wniosek”. Mechanizm przycisków wyboru już istnieje. Koszt: Mały. Ryzyko: Małe.

**#15 Ocena odpowiedzi (kciuk w górę / w dół z powodem).** Dziś nie ma żadnego sygnału od użytkowników. Zapis w osobnej
tabeli bez treści rozmowy poza identyfikatorem; raport złych odpowiedzi na stronie stanu. To paliwo dla ewaluacji.
Koszt: Mały. Ryzyko: Małe (dane osobowe — tylko konto i identyfikator odpowiedzi).

**#16 Tabela planu przyjazna dla telefonu i filtrowanie.** Na telefonie wiersze jako karty (nazwa, ECTS, forma
zaliczenia), filtr „tylko egzaminy”, sortowanie po ECTS, wiersz sumy przypięty. Koszt: Mały. Ryzyko: Małe.

**#17 Udostępnij, wydrukuj, skopiuj link do przepisu.** Przycisk udostępniania odpowiedzi (Web Share na telefonie),
wydruk z podstawą prawną, stały link do przepisu w danym dniu. Koszt: Mały. Ryzyko: Małe.

**#18 Ekran startowy z profilu.** Zamiast ogólnych przykładów: „Twój 2. semestr: 11 przedmiotów, 3 egzaminy”, skróty
„Mój plan”, „Moje egzaminy”, „Formularze mojego wydziału”, najbliższy termin z kalendarza USOS. Koszt: Średni.
Ryzyko: Małe.

## Obszar 4. Nowe funkcje

**#19 Kalkulator „co mnie czeka, jeśli nie zdam”.** Student wskazuje przedmioty z planu (klik w tabeli); system liczy
dług ECTS, sprawdza próg wpisu warunkowego z regulaminu dla jego rocznika, liczy opłatę za powtarzanie (godziny ×
stawka wydziału) i podaje formularz wpisu warunkowego z linkiem. Łączy plan, regulamin, stawki i formularze — tego nie
daje USOS. Koszt: Średni. Ryzyko: Średnie (reguły długu trzeba zakodować i pokryć testami).

**#20 Trener obrony.** Z 5028 zagadnień: losowanie pytań dla kierunku i specjalności studenta, tryb fiszek, odhaczanie
opanowanych, eksport do PDF; dla zagadnienia podpowiedź przedmiotu i literatury z kart (dziś 107 zagadnień ma
powiązanie — resztę dopasuje wyszukiwanie w treściach kart). Koszt: Średni. Ryzyko: Małe.

**#21 Ścieżka sprawy krok po kroku.** Dla 32 spraw (urlop, IOS, wznowienie, zmiana tematu pracy…): kto może, termin,
formularz z linkiem, do kogo, co potem — złożone z przepisu (z cytatem) i wykazu formularzy wydziału studenta.
Koszt: Średni. Ryzyko: Średnie (opis kroków pisze model raz, offline, z ręcznym przeglądem — nie w czasie odpowiedzi).

**#22 Mapa semestru: obciążenie i egzaminy.** Widok semestru z nakładem pracy z kart (sekcja „nakład”, 6743 karty),
liczbą egzaminów (10 520 pozycji z egzaminem), godzinami kontaktowymi i ECTS; porównanie semestrów („najcięższy będzie
5.”). Koszt: Średni. Ryzyko: Małe.

**#23 Wyszukiwarka treści kształcenia.** „Gdzie na moim kierunku jest Python / uczenie maszynowe / MES?” — pełnotekstowo
po treściach i efektach 17 812 kart, z semestrem i prowadzącym; także „porównaj specjalności” (różnice przedmiotów
między blokami). Indeks FTS już istnieje. Koszt: Mały/Średni. Ryzyko: Małe.

**#24 Wybór specjalności i przedmiotów obieralnych.** Zestawienie specjalności kierunku obok siebie: przedmioty,
egzaminy, ECTS, prowadzący, zagadnienia dyplomowe danej specjalności; dla grup do wyboru — opisy wariantów z kart.
Koszt: Średni. Ryzyko: Małe.

**#25 Przypomnienia o terminach z regulaminu i kalendarza.** „Do 14 dni od rozpoczęcia semestru: wniosek o IOS”, sesja,
termin złożenia pracy — z kalendarza USOS i terminów w przepisach, pokazywane na ekranie startowym; opcjonalnie plik
kalendarza (.ics). Koszt: Średni. Ryzyko: Średnie (terminy z przepisów wymagają ręcznej listy i przeglądu).

**#26 Literatura przedmiotu z linkiem do biblioteki.** Pozycje z sekcji „literatura” (6747 kart) jako lista z
odnośnikiem do katalogu Biblioteki PRz (wyszukiwanie po tytule). Koszt: Mały. Ryzyko: Małe.

**#27 Tryb pracownika i doktoranta.** Dla prowadzącego: „moje przedmioty w tym semestrze”, kierunki, karty do
aktualizacji; dla doktoranta: program Szkoły Doktorskiej, ocena śródokresowa, terminy. Rola jest już w profilu USOS.
Koszt: Średni. Ryzyko: Małe.

**#28 „Co się zmieniło dla mojego rocznika”.** Korpus jest wersjonowany, a profil zna rocznik: lista zmian regulaminu,
opłat i stypendiów od ostatniej wizyty albo od początku semestru, z porównaniem brzmień. Koszt: Średni. Ryzyko:
Średnie.

## Rekomendowana kolejność

1. Szybkie i pewne: #1, #3, #4, #12, #13, #14, #15, #10.
2. Wymagające jednego przebiegu ewaluacji: #2, #5, #8 (+ #9), #11.
3. Funkcje wyróżniające: #19, #20, #23, potem #21 i #22.

## Stan wdrożenia (9.11.2026)

- **Etap 1 — wdrożone:** #1, #2 (w kodzie, bez zmiany polecenia części prawnej), #3, #4, #5, #6, #8 + #9 („Zobacz też” i
  grupy ustępów; reguła bez straty wymaganych przepisów), #10, #12, #13, #14, #16, #26. Ewaluacja 142 pytań: trafne
  cytaty 62% → 72% (ten sam paragraf 78% → 87%), wymagane przepisy 90% i fragmenty kluczowe 93% bez spadku; pytania
  o dane w 0,01–0,3 s.
- **Etap 2 — wdrożone:** #18 + #27 (pulpit według roli), #19 (kalkulator), #20 (trener obrony; 4473 zagadnienia
  powiązane z przedmiotami zamiast 107), #23 (treści kształcenia), #24 (porównanie specjalności i przedmiotów do wyboru).
- **Odrzucone:** #7, #11, #15, #17, #21, #22, #25, #28.
- **Znane ograniczenia:** pulpit pracownika nie zna nazwiska (nie przechowujemy danych osobowych z USOS) — kafelek
  podstawia szablon pytania; 17% zagadnień nie ma pewnego przedmiotu i zostaje bez podpowiedzi; przedmiot
  „kontynuowany” rozpoznajemy po numerze części i wymaganiach wstępnych kart — program w formie graficznej (§ 42 ust. 4)
  może wskazywać więcej; statusy trenera są w pamięci przeglądarki (jedno urządzenie).
