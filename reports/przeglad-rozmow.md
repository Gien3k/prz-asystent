# Przegląd ręczny 30 rozmów (Bielik, magazyn studiów)

> **Uwaga:** rozmowa 14 (M3) pokazuje stan sprzed poprawki — droga prawna dostawała całą prośbę łączoną i dopisała zdanie o pobieraniu formularza z USOSweb. Poprawione (część o przepisy osobno, wpisy pamięci szkieletów z polem `pytanie`), ale ponowny przebieg z modelem przerwał brak środków na koncie API (402); po doładowaniu: `evaluation rozmowy`, potem `evaluation przeglad`.

Data: 2026-11-11. Rozmowy z prawdziwym modelem (`data/eval_runs/rozmowy-2026-11-11.jsonl`, `data/eval_runs/audyt-2026-11-11.jsonl`), dzień w rozmowach: 9.11.2026. Każda tura: wiadomość, źródło zrozumienia (model, pamięć szkieletów albo przycisk), czas, pełny tekst odpowiedzi, karty i przyciski. Pod rozmową — pola do oceny. Raport: `python -I -m prz_asystent.evaluation przeglad`.

## Rozmowy z `evaluation rozmowy` (14, w tym rozmowa zgłoszona 9.3)

### 1. Z1 — rozmowa zgłoszona 9.3: powitanie, IOS, pracownia, „w tamtym roku”, prośba łączona

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026, semestr 2.

1. **Osoba:** cześć
   - Asystent (odpowiedz, rozumienie: pamięć szkieletów, 0,12 s):
     > Cześć! Jesteś na 2. semestrze kierunku Inżynieria i analiza danych (II st., stacjonarne, rocznik 2025/2026). W czym mogę pomóc? Mogę pokazać plan semestru, prowadzących i ich konsultacje, formularze dziekanatu albo odpowiedzieć na pytanie o przepisy.
     - Przyciski: Mój plan na ten semestr · Z czego mam egzaminy? · Zagadnienia na obronę
2. **Osoba:** potrzebuje wniosku o IOS
   - Asystent (odpowiedz, rozumienie: pamięć szkieletów, 0,05 s):
     > Formularz do pobrania ze strony WMiFS:
     > - Podanie o indywidualną organizację studiów (PDF)
     >  
     > Linki do plików są na karcie „Formularze” poniżej.
     - Karty: Formularze: 1
3. **Osoba:** a kto prowadzi pracownię problemową 2?
   - Asystent (odpowiedz, rozumienie: model, 4,61 s):
     - _Rozumiem:_ Kto prowadzi przedmiot Pracownia problemowa 2?
     > Przedmiot „Pracownia problemowa II” (Inżynieria i analiza danych, semestr 2) — według karty przedmiotu KRK:
     > - koordynator: dr inż. Andrzej Paszkiewicz
     - Karty: Karta przedmiotu: Pracownia problemowa II (Inżynieria i analiza danych)
     - Przyciski: Kiedy konsultacje? · Inne przedmioty tej osoby · Jak zaliczyć?
4. **Osoba:** a w tamtym roku
   - Asystent (odpowiedz, rozumienie: pamięć szkieletów, 3,07 s):
     > Rok wcześniej przedmiotu „Pracownia problemowa II” na tych studiach nie było — pierwszy rocznik tych studiów w planach to 2025/2026. Jest rocznik 2026/2027: w roczniku 2026/2027 koordynatorem jest dr inż. Andrzej Paszkiewicz (karta pod przyciskiem poniżej). Poniżej karta z rocznika 2025/2026 (edycja, którą masz w planie).
     - Karty: Karta przedmiotu: Pracownia problemowa II (Inżynieria i analiza danych)
     - Przyciski: Rocznik 2026/2027 · Kiedy konsultacje? · Inne przedmioty tej osoby · Jak zaliczyć?
5. **Osoba:** a kto prowadzi sztuczną inteligęcję na moim wydziale ale na studiach inżynierskich, dodatkowo daj mi wniosek o IOS
   - Asystent (odpowiedz, rozumienie: pamięć szkieletów, 4,05 s):
     > „sztuczną inteligęcję” — WMiFS, I stopień: pasujące przedmioty są na 2 kierunkach (Inżynieria i analiza danych, Inżynieria w medycynie).
     >  
     > Przedmiot „Wprowadzenie do sztucznej inteligencji” (Inżynieria i analiza danych, I st., semestr 5) — według karty przedmiotu KRK:
     > - koordynator: dr inż. Marcin Kowalik
     >  
     > Przedmiot „Sztuczna inteligencja w zastosowaniach biomedycznych” (Inżynieria w medycynie, I st., semestr 5) — według karty przedmiotu KRK:
     > - koordynator: dr hab. prof. PRz Czesław Jasiukiewicz, dr inż. Marcin Kowalik
     >  
     > Formularz do pobrania ze strony WMiFS:
     > - Podanie o indywidualną organizację studiów (PDF)
     >  
     > Linki do plików są na karcie „Formularze” poniżej.
     - Karty: Karta przedmiotu: Wprowadzenie do sztucznej inteligencji (Inżynieria i analiza danych); Karta przedmiotu: Sztuczna inteligencja w zastosowaniach biomedycznych (Inżynieria w medycynie); Formularze: 1
     - Przyciski: Kiedy konsultacje? · Inne przedmioty tej osoby · Jak zaliczyć?

Ocena: ☐ asystent zrozumiał, o co chodzi ☐ fakty zgadzają się z kartami (nazwy, osoby, liczby) ☐ brzmienie naturalne, bez powtórzeń i zdań-ogólników ☐ przyciski i podpowiedzi mają sens

### 2. D1 — zgłoszona rozmowa: współlokator z MiBM, odwołania, powrót do siebie

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026, semestr 2.

1. **Osoba:** jakie zajęcia ma mój współlokator z mechaniki i budowy maszyn
   - Asystent (dopytanie, rozumienie: pamięć szkieletów, 0,03 s):
     > Kierunek „Mechanika i budowa maszyn” jest prowadzony na dwóch wydziałach: WBMiL (Rzeszów) i WMT (Stalowa Wola) oraz ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Wybierz, o który wariant chodzi:
     - Przyciski: WBMiL (Rzeszów), I stopień, stacjonarne · WBMiL (Rzeszów), I stopień, niestacjonarne · WBMiL (Rzeszów), II stopień, stacjonarne · WBMiL (Rzeszów), II stopień, niestacjonarne · WMT (Stalowa Wola), II stopień, stacjonarne · WMT (Stalowa Wola), II stopień, niestacjonarne · Wróć do moich studiów
2. **Osoba:** WBMiL (Rzeszów), II stopień, stacjonarne
   - Asystent (odpowiedz, rozumienie: przycisk, 0,01 s):
     > Mechanika i budowa maszyn (WBMiL, II st., stacjonarne), 1. semestr: Twój współlokator ma 11 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 8. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan.
     >  
     > Egzaminy (2):
     > - Materiały inżynierskie
     > - Modelowanie w projektowaniu maszyn
     >  
     > Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
     - Karty: Program studiów: Mechanika i budowa maszyn, drugiego stopnia, stacjonarne, 2025/2026, semestr 1
     - Przyciski: Badania i rozwój w gospodarce · Komputerowo wspomagane wytwarzanie · Napędy mechaniczne · Pojazdy samochodowe - Badania i eksploatacja pojazdów samochodowych · Pojazdy samochodowe - Zaawansowane napędy pojazdów samochodowych · Programowanie i automatyzacja obróbki - Systemy CAD/CAM w zastosowaniach · Programowanie i automatyzacja obróbki - Zaawansowane programowanie obrabiarek CNC · Programowanie i automatyzacja obróbki - Zaawansowane programowanie pomiarów współrzędnościowych
3. **Osoba:** a jakie zajęcia ma w 2 semestrze?
   - Asystent (odpowiedz, rozumienie: pamięć szkieletów, 0,01 s):
     > Na 2. semestrze tego kierunku (Mechanika i budowa maszyn, II st.): Twój współlokator ma 3 przedmioty wspólne dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 8. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan.
     >  
     > Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
     - Karty: Program studiów: Mechanika i budowa maszyn, drugiego stopnia, stacjonarne, 2025/2026, semestr 2
     - Przyciski: Badania i rozwój w gospodarce · Komputerowo wspomagane wytwarzanie · Napędy mechaniczne · Pojazdy samochodowe - Badania i eksploatacja pojazdów samochodowych · Pojazdy samochodowe - Zaawansowane napędy pojazdów samochodowych · Programowanie i automatyzacja obróbki - Systemy CAD/CAM w zastosowaniach · Programowanie i automatyzacja obróbki - Zaawansowane programowanie obrabiarek CNC · Programowanie i automatyzacja obróbki - Zaawansowane programowanie pomiarów współrzędnościowych
4. **Osoba:** a kto prowadzi ten pierwszy?
   - Asystent (odpowiedz, rozumienie: pamięć szkieletów, 0,02 s):
     > Pierwszy na liście to „Dynamika maszyn”.
     >  
     > Przedmiot „Dynamika maszyn” (Mechanika i budowa maszyn, semestr 2) — według karty przedmiotu KRK:
     > - koordynator: dr hab. inż. prof. PRz Stanisław Noga
     - Karty: Karta przedmiotu: Dynamika maszyn (Mechanika i budowa maszyn)
     - Przyciski: Kiedy konsultacje? · Inne przedmioty tej osoby · Jak zaliczyć? · Wróć do moich studiów
5. **Osoba:** a ten drugi?
   - Asystent (odpowiedz, rozumienie: pamięć szkieletów, 0,01 s):
     > Drugi na liście to „Język obcy 2”.
     >  
     > Przedmiot „Język obcy 2” (semestr 2) nie ma w KRK karty z koordynatorem ani prowadzącymi, więc nie podam osoby — prowadzącego wskaże plan zajęć w USOS albo dziekanat.
     - Karty: Karta przedmiotu: Język obcy 2 (Inżynieria materiałowa)
     - Przyciski: Jak zaliczyć? · Literatura do przedmiotu · Opłata za powtarzanie · Wróć do moich studiów
6. **Osoba:** a u mnie?
   - Asystent (odpowiedz, rozumienie: model, 6,01 s):
     - _Rozumiem:_ Jakie zajęcia są w tym semestrze na moich studiach?
     > Wracając do Twojego kierunku (Inżynieria i analiza danych) — na 2. semestrze: w planie jest 11 przedmiotów — 430 godz. zajęć i 30 ECTS.
     >  
     > Egzaminy (3):
     > - Język Python w analizie danych
     > - Statystyka wielowymiarowa
     > - Zarządzanie projektami i ryzykiem
     >  
     > Są też przedmioty do wyboru (jeden wariant w miejsce pozycji planu). Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
     - Karty: Program studiów: Inżynieria i analiza danych, drugiego stopnia, stacjonarne, 2025/2026, semestr 2
     - Przyciski: Tylko egzaminy na 2. semestrze · 3. semestr · Wróć do kierunku współlokatora · 1. semestr · 2. semestr · 3. semestr
7. **Osoba:** a z czego mam egzaminy?
   - Asystent (odpowiedz, rozumienie: pamięć szkieletów, 0,01 s):
     > 2. semestr — egzaminem kończą się:
     > - Język Python w analizie danych
     > - Statystyka wielowymiarowa
     > - Zarządzanie projektami i ryzykiem
     >  
     > Pozostałe przedmioty kończą się zaliczeniem (forma zaliczenia każdego jest w tabeli poniżej).
     - Karty: Program studiów: Inżynieria i analiza danych, drugiego stopnia, stacjonarne, 2025/2026, semestr 2
     - Przyciski: Cały plan 2. semestru · Kto prowadzi „Język Python w analizie danych”? · Wróć do kierunku współlokatora · 1. semestr · 2. semestr · 3. semestr
8. **Osoba:** ile zapłacę jak nie zdam tych dwóch pierwszych?
   - Asystent (odpowiedz, rozumienie: pamięć szkieletów, 0,04 s):
     > Dwie pozycje z listy to „Analiza danych przemysłowych” i „Analizy statystyczne”.
     >  
     > Niezaliczone przedmioty:
     > - Analiza danych przemysłowych — 2 ECTS, powtarzanie: 30 godz. × 23 zł = 690 zł
     > - Analizy statystyczne — 3 ECTS, powtarzanie: 60 godz. × 23 zł = 1 380 zł
     >  
     > Dług: 5 ECTS — mieścisz się w limicie długu dopuszczalnego (8 ECTS w semestrze) — możliwy wpis na kolejny semestr z długiem [1].
     >  
     > Opłata za powtarzanie razem: 2 070 zł (godziny z planu × stawka wydziału) [3], [4].
     >  
     > Wniosek do pobrania jest na karcie poniżej.
     >  
     > Opłata za powtarzanie: „Analiza danych przemysłowych” (semestr 2): 30 godz. (wykład 15, laboratorium 15) × 23 zł = 690 zł; „Analizy statystyczne” (semestr 2): 60 godz. (wykład 30, laboratorium 30) × 23 zł = 1380 zł.
     - Karty: Wyliczenie opłaty
     - Przyciski: Wróć do kierunku współlokatora
9. **Osoba:** Wróć do kierunku współlokatora
   - Asystent (odpowiedz, rozumienie: przycisk, 0,0 s):
     > Mechanika i budowa maszyn (WBMiL, II st., stacjonarne), 2. semestr: żaden przedmiot obowiązkowy nie kończy się egzaminem — wszystkie kończą się zaliczeniem.
     - Karty: Program studiów: Mechanika i budowa maszyn, drugiego stopnia, stacjonarne, 2025/2026, semestr 2
     - Przyciski: Badania i rozwój w gospodarce · Komputerowo wspomagane wytwarzanie · Napędy mechaniczne · Pojazdy samochodowe - Badania i eksploatacja pojazdów samochodowych · Pojazdy samochodowe - Zaawansowane napędy pojazdów samochodowych · Programowanie i automatyzacja obróbki - Systemy CAD/CAM w zastosowaniach · Programowanie i automatyzacja obróbki - Zaawansowane programowanie obrabiarek CNC · Programowanie i automatyzacja obróbki - Zaawansowane programowanie pomiarów współrzędnościowych

Ocena: ☐ asystent zrozumiał, o co chodzi ☐ fakty zgadzają się z kartami (nazwy, osoby, liczby) ☐ brzmienie naturalne, bez powtórzeń i zdań-ogólników ☐ przyciski i podpowiedzi mają sens

### 3. D2 — prowadzący między rocznikami (Informatyka kwantowa)

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026, semestr 2.

1. **Osoba:** kto prowadzi informatykę kwantową?
   - Asystent (odpowiedz, rozumienie: model, 7,59 s):
     - _Rozumiem:_ Kto prowadzi przedmiot Informatyka kwantowa na studiach stacjonarnych II stopnia na kierunku Inżynieria i analiza danych na WMiFS w 2. semestrze rocznika 2025/2026?
     > Przedmiot „Informatyka kwantowa” (Inżynieria i analiza danych, semestr 1) — według karty przedmiotu KRK:
     > - koordynator: dr Ryszard Stagraczyński
     - Karty: Karta przedmiotu: Informatyka kwantowa (Inżynieria i analiza danych)
     - Przyciski: Kiedy konsultacje? · Inne przedmioty tej osoby · Jak zaliczyć?
2. **Osoba:** a w roczniku 2026/2027?
   - Asystent (odpowiedz, rozumienie: model, 4,47 s):
     - _Rozumiem:_ Kto prowadzi Informatykę kwantową w roczniku 2026/2027?
     > W roczniku 2026/2027 przedmiot „Informatyka kwantowa” na kierunku Inżynieria i analiza danych w 1. semestrze jest koordynowany przez dr. inż. Marcina Kowalika. Przedmiot ma 2 ECTS i kończy się zaliczeniem.
     - Karty: Karta przedmiotu: Informatyka kwantowa (Inżynieria i analiza danych)
     - Przyciski: Kiedy konsultacje? · Inne przedmioty tej osoby · Jak zaliczyć?
3. **Osoba:** kiedy ma konsultacje?
   - Asystent (odpowiedz, rozumienie: model, 4,89 s):
     - _Rozumiem:_ Kiedy dr inż. Marcin Kowalik ma konsultacje?
     > Konsultacje — dr inż. Marcin Kowalik (z kart przedmiotów KRK):
     > - Zgodnie z informacją w USOS
     >  
     > Ta osoba ma w kartach 10 przedmiotów — lista jest w tabeli poniżej.
     - Karty: Prowadzący: dr inż. Marcin Kowalik (10 przedmiotów)
     - Przyciski: W tym semestrze · W semestrze letnim
4. **Osoba:** a u mnie kto to prowadzi?
   - Asystent (odpowiedz, rozumienie: model, 4,23 s):
     - _Rozumiem:_ Kto prowadzi przedmiot Informatyka kwantowa na moich studiach?
     > Przedmiot „Informatyka kwantowa” (Inżynieria i analiza danych, semestr 1) — według karty przedmiotu KRK:
     > - koordynator: dr Ryszard Stagraczyński
     - Karty: Karta przedmiotu: Informatyka kwantowa (Inżynieria i analiza danych)
     - Przyciski: Kiedy konsultacje? · Inne przedmioty tej osoby · Jak zaliczyć?

Ocena: ☐ asystent zrozumiał, o co chodzi ☐ fakty zgadzają się z kartami (nazwy, osoby, liczby) ☐ brzmienie naturalne, bez powtórzeń i zdań-ogólników ☐ przyciski i podpowiedzi mają sens

### 4. D3 — zmiana zdania i odpowiedź na dopytanie (bez profilu)

1. **Osoba:** jakie zajęcia są na 3 semestrze informatyki
   - Asystent (dopytanie, rozumienie: model, 1,98 s):
     - _Rozumiem:_ Jakie zajęcia są na 3. semestrze kierunku Informatyka?
     > Kierunek „Informatyka” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Wybierz, o który wariant chodzi:
     - Przyciski: I stopień, stacjonarne · I stopień, niestacjonarne · II stopień, stacjonarne · II stopień, niestacjonarne · Wróć do moich studiów
2. **Osoba:** pierwszy stopień
   - Asystent (odpowiedz, rozumienie: pamięć szkieletów, 0,01 s):
     > Informatyka (WEiI, I st., stacjonarne), 3. semestr: 8 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 4. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan.
     >  
     > Egzaminy (3):
     > - Grafika komputerowa
     > - Programowanie w języku C++
     > - Systemy operacyjne
     >  
     > Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
     - Karty: Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3
     - Przyciski: Informatyka w przedsiębiorstwie · Inżynieria systemów informatycznych · Inżynieria systemów złożonych · Sztuczna inteligencja · Tylko egzaminy na 3. semestrze · 4. semestr tego kierunku · 1. semestr · 2. semestr
3. **Osoba:** nie, jednak zaoczne
   - Asystent (odpowiedz, rozumienie: pamięć szkieletów, 0,01 s):
     > Na studiach niestacjonarne ten sam semestr (3.): 7 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 4. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan.
     >  
     > Egzaminy (2):
     > - Metody numeryczne
     > - Programowanie w języku C++
     - Karty: Program studiów: Informatyka, pierwszego stopnia, niestacjonarne, 2025/2026, semestr 3
     - Przyciski: Informatyka w przedsiębiorstwie · Inżynieria systemów informatycznych · Inżynieria systemów złożonych · Sztuczna inteligencja · Tylko egzaminy na 3. semestrze · 4. semestr tego kierunku · 1. semestr · 2. semestr
4. **Osoba:** a rok wyżej?
   - Asystent (odpowiedz, rozumienie: pamięć szkieletów, 0,01 s):
     > W 5. semestrze (Informatyka, I st.): 9 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 4. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan.
     >  
     > Egzaminy (2):
     > - Sieci komputerowe I
     > - Sztuczna inteligencja
     - Karty: Program studiów: Informatyka, pierwszego stopnia, niestacjonarne, 2025/2026, semestr 5
     - Przyciski: Informatyka w przedsiębiorstwie · Inżynieria systemów informatycznych · Inżynieria systemów złożonych · Sztuczna inteligencja · Tylko egzaminy na 5. semestrze · 6. semestr tego kierunku · 1. semestr · 2. semestr
5. **Osoba:** a rocznik 2024/2025?
   - Asystent (odpowiedz, rozumienie: pamięć szkieletów, 0,01 s):
     > Rocznik 2024/2025, 5. semestr: 9 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 4. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan.
     >  
     > Egzaminy (2):
     > - Sieci komputerowe I
     > - Sztuczna inteligencja
     - Karty: Program studiów: Informatyka, pierwszego stopnia, niestacjonarne, 2024/2025, semestr 5
     - Przyciski: Informatyka w przedsiębiorstwie · Inżynieria systemów informatycznych · Inżynieria systemów złożonych · Sztuczna inteligencja · Tylko egzaminy na 5. semestrze · 6. semestr tego kierunku · 1. semestr · 2. semestr
6. **Osoba:** a egzaminy?
   - Asystent (odpowiedz, rozumienie: pamięć szkieletów, 0,0 s):
     > 5. semestr — egzaminem kończą się:
     > - Sieci komputerowe I
     > - Sztuczna inteligencja
     >  
     > Pozostałe przedmioty kończą się zaliczeniem (forma zaliczenia każdego jest w tabeli poniżej).
     - Karty: Program studiów: Informatyka, pierwszego stopnia, niestacjonarne, 2024/2025, semestr 5
     - Przyciski: Informatyka w przedsiębiorstwie · Inżynieria systemów informatycznych · Inżynieria systemów złożonych · Sztuczna inteligencja · Cały plan 5. semestru · Kto prowadzi „Sieci komputerowe I”? · Ile zapłacę, jeśli nie zdam? · 1. semestr

Ocena: ☐ asystent zrozumiał, o co chodzi ☐ fakty zgadzają się z kartami (nazwy, osoby, liczby) ☐ brzmienie naturalne, bez powtórzeń i zdań-ogólników ☐ przyciski i podpowiedzi mają sens

### 5. D4 — skróty myślowe (profil)

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026, semestr 2.

1. **Osoba:** co mam w tym semestrze
   - Asystent (odpowiedz, rozumienie: pamięć szkieletów, 0,01 s):
     > Inżynieria i analiza danych (II st., stacjonarne, cykl 2025/2026), 2. semestr: w planie jest 11 przedmiotów — 430 godz. zajęć i 30 ECTS.
     >  
     > Egzaminy (3):
     > - Język Python w analizie danych
     > - Statystyka wielowymiarowa
     > - Zarządzanie projektami i ryzykiem
     >  
     > Są też przedmioty do wyboru (jeden wariant w miejsce pozycji planu). Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
     - Karty: Program studiów: Inżynieria i analiza danych, drugiego stopnia, stacjonarne, 2025/2026, semestr 2
     - Przyciski: Tylko egzaminy na 2. semestrze · 3. semestr · 1. semestr · 2. semestr · 3. semestr
2. **Osoba:** a na 1?
   - Asystent (odpowiedz, rozumienie: pamięć szkieletów, 0,01 s):
     > W 1. semestrze (Inżynieria i analiza danych, II st.): w planie jest 10 przedmiotów — 420 godz. zajęć i 30 ECTS.
     >  
     > Egzaminy (3):
     > - Elementy algebry abstrakcyjnej i teorii liczb
     > - Metody probabilistyczne w analizie ryzyka
     > - Zaawansowane metody eksploracji danych
     >  
     > Są też przedmioty do wyboru (jeden wariant w miejsce pozycji planu). Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
     - Karty: Program studiów: Inżynieria i analiza danych, drugiego stopnia, stacjonarne, 2025/2026, semestr 1
     - Przyciski: Tylko egzaminy na 1. semestrze · 2. semestr · 1. semestr · 2. semestr · 3. semestr
3. **Osoba:** a egzaminy?
   - Asystent (odpowiedz, rozumienie: pamięć szkieletów, 0,01 s):
     > 1. semestr — egzaminem kończą się:
     > - Elementy algebry abstrakcyjnej i teorii liczb
     > - Metody probabilistyczne w analizie ryzyka
     > - Zaawansowane metody eksploracji danych
     >  
     > Pozostałe przedmioty kończą się zaliczeniem (forma zaliczenia każdego jest w tabeli poniżej).
     - Karty: Program studiów: Inżynieria i analiza danych, drugiego stopnia, stacjonarne, 2025/2026, semestr 1
     - Przyciski: Cały plan 1. semestru · Kto prowadzi „Elementy algebry abstrakcyjnej i teorii liczb”? · Ile zapłacę, jeśli nie zdam? · 1. semestr · 2. semestr · 3. semestr
4. **Osoba:** a na 3?
   - Asystent (odpowiedz, rozumienie: pamięć szkieletów, 0,01 s):
     > W 3. semestrze (Inżynieria i analiza danych, II st.) — egzaminem kończy się:
     > - Zastosowania sztucznej inteligencji w analizie danych medycznych
     >  
     > Pozostałe przedmioty kończą się zaliczeniem (forma zaliczenia każdego jest w tabeli poniżej).
     - Karty: Program studiów: Inżynieria i analiza danych, drugiego stopnia, stacjonarne, 2025/2026, semestr 3
     - Przyciski: Cały plan 3. semestru · Kto prowadzi „Zastosowania sztucznej inteligencji w analizie danych medycznych”? · Ile zapłacę, jeśli nie zdam? · 1. semestr · 2. semestr · 3. semestr
5. **Osoba:** a poprzedni?
   - Asystent (odpowiedz, rozumienie: pamięć szkieletów, 0,01 s):
     > Na 2. semestrze tego kierunku (Inżynieria i analiza danych, II st.) — egzaminem kończą się:
     > - Język Python w analizie danych
     > - Statystyka wielowymiarowa
     > - Zarządzanie projektami i ryzykiem
     >  
     > Pozostałe przedmioty kończą się zaliczeniem (forma zaliczenia każdego jest w tabeli poniżej).
     - Karty: Program studiów: Inżynieria i analiza danych, drugiego stopnia, stacjonarne, 2025/2026, semestr 2
     - Przyciski: Cały plan 2. semestru · Kto prowadzi „Język Python w analizie danych”? · Ile zapłacę, jeśli nie zdam? · 1. semestr · 2. semestr · 3. semestr

Ocena: ☐ asystent zrozumiał, o co chodzi ☐ fakty zgadzają się z kartami (nazwy, osoby, liczby) ☐ brzmienie naturalne, bez powtórzeń i zdań-ogólników ☐ przyciski i podpowiedzi mają sens

### 6. D5 — lepkość podmiotu przez dygresję prawną

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026, semestr 2.

1. **Osoba:** jakie zajęcia ma mój współlokator z mechaniki i budowy maszyn
   - Asystent (dopytanie, rozumienie: pamięć szkieletów, 0,02 s):
     > Kierunek „Mechanika i budowa maszyn” jest prowadzony na dwóch wydziałach: WBMiL (Rzeszów) i WMT (Stalowa Wola) oraz ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Wybierz, o który wariant chodzi:
     - Przyciski: WBMiL (Rzeszów), I stopień, stacjonarne · WBMiL (Rzeszów), I stopień, niestacjonarne · WBMiL (Rzeszów), II stopień, stacjonarne · WBMiL (Rzeszów), II stopień, niestacjonarne · WMT (Stalowa Wola), II stopień, stacjonarne · WMT (Stalowa Wola), II stopień, niestacjonarne · Wróć do moich studiów
2. **Osoba:** WBMiL (Rzeszów), II stopień, stacjonarne
   - Asystent (odpowiedz, rozumienie: przycisk, 0,01 s):
     > Mechanika i budowa maszyn (WBMiL, II st., stacjonarne), 1. semestr: Twój współlokator ma 11 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 8. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan.
     >  
     > Egzaminy (2):
     > - Materiały inżynierskie
     > - Modelowanie w projektowaniu maszyn
     >  
     > Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
     - Karty: Program studiów: Mechanika i budowa maszyn, drugiego stopnia, stacjonarne, 2025/2026, semestr 1
     - Przyciski: Badania i rozwój w gospodarce · Komputerowo wspomagane wytwarzanie · Napędy mechaniczne · Pojazdy samochodowe - Badania i eksploatacja pojazdów samochodowych · Pojazdy samochodowe - Zaawansowane napędy pojazdów samochodowych · Programowanie i automatyzacja obróbki - Systemy CAD/CAM w zastosowaniach · Programowanie i automatyzacja obróbki - Zaawansowane programowanie obrabiarek CNC · Programowanie i automatyzacja obróbki - Zaawansowane programowanie pomiarów współrzędnościowych
3. **Osoba:** a co to jest wpis warunkowy?
   - Asystent (odpowiedz, rozumienie: pamięć szkieletów, 9,45 s):
     > Wpis warunkowy to sytuacja, w której student zostaje zarejestrowany na kolejny semestr z długiem dopuszczalnym, czyli niezaliczeniem określonych zajęć. Zgodnie z § 42 ust. 1 Regulaminu studiów, warunkiem rejestracji jest uzyskanie wymaganej liczby punktów ECTS, pomniejszonej o dopuszczalny dług. Dług ten nie może przekroczyć 8 punktów ECTS w semestrze (§ 42 ust. 2), chyba że dziekan wyrazi zgodę na większy dług w uzasadnionych przypadkach (§ 42 ust. 7) [7]. Student z wpisem warunkowym musi uzupełnić brakujące zaliczenia w ciągu dwóch kolejnych semestrów (§ 42 ust. 5) i może być zobowiązany do uiszczenia opłaty za powtarzanie zajęć (§ 42 ust. 9).
     - Przyciski: Wróć do moich studiów
4. **Osoba:** czy on może go dostać po 1 semestrze?
   - Asystent (odpowiedz, rozumienie: pamięć szkieletów, 10,1 s):
     > Tak, może otrzymać stypendium rektora podczas urlopu, ale musi zaliczyć pierwszy semestr studiów i spełnić warunki określone w regulaminie.
     - Przyciski: Wróć do moich studiów
5. **Osoba:** czy ja mogę wziąć urlop dziekański?
   - Asystent (odpowiedz, rozumienie: pamięć szkieletów, 12,08 s):
     > Tak, możesz wziąć urlop dziekański na Politechnice Rzeszowskiej. Dostępne są różne rodzaje urlopów, w tym chorobowy, losowy, rodzicielski i nieuwarunkowany. Urlop może być krótkoterminowy (do 4 tygodni) lub długoterminowy (semestralny lub roczny) [23]. Aby otrzymać urlop nieuwarunkowany, musisz zaliczyć co najmniej pierwszy rok studiów na studiach pierwszego stopnia lub pierwszy semestr na studiach drugiego stopnia [29]. Wniosek o urlop należy złożyć w dziekanacie przed rozpoczęciem kolejnego semestru [30].
     - Przyciski: Wróć do moich studiów
6. **Osoba:** dzięki
   - Asystent (odpowiedz, rozumienie: pamięć szkieletów, 0,01 s):
     > Nie ma sprawy. Jeśli chcesz, pytaj dalej — o plan innego semestru, prowadzących, formularze albo przepisy.
     - Przyciski: Wróć do moich studiów
7. **Osoba:** a jakie ma egzaminy na 2?
   - Asystent (odpowiedz, rozumienie: pamięć szkieletów, 0,01 s):
     > Na 2. semestrze tego kierunku (Mechanika i budowa maszyn, II st.): żaden przedmiot obowiązkowy nie kończy się egzaminem — wszystkie kończą się zaliczeniem.
     - Karty: Program studiów: Mechanika i budowa maszyn, drugiego stopnia, stacjonarne, 2025/2026, semestr 2
     - Przyciski: Badania i rozwój w gospodarce · Komputerowo wspomagane wytwarzanie · Napędy mechaniczne · Pojazdy samochodowe - Badania i eksploatacja pojazdów samochodowych · Pojazdy samochodowe - Zaawansowane napędy pojazdów samochodowych · Programowanie i automatyzacja obróbki - Systemy CAD/CAM w zastosowaniach · Programowanie i automatyzacja obróbki - Zaawansowane programowanie obrabiarek CNC · Programowanie i automatyzacja obróbki - Zaawansowane programowanie pomiarów współrzędnościowych

Ocena: ☐ asystent zrozumiał, o co chodzi ☐ fakty zgadzają się z kartami (nazwy, osoby, liczby) ☐ brzmienie naturalne, bez powtórzeń i zdań-ogólników ☐ przyciski i podpowiedzi mają sens

### 7. D6 — lista osób i zaimki

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026, semestr 2.

1. **Osoba:** kto prowadzi Statystykę wielowymiarową i Analizy statystyczne?
   - Asystent (odpowiedz, rozumienie: pamięć szkieletów, 3,0 s):
     > Przedmiot „Statystyka wielowymiarowa” (Inżynieria i analiza danych, semestr 2) — według karty przedmiotu KRK:
     > - koordynator: dr hab. prof. PRz Leszek Olszowy
     >  
     > Przedmiot „Analizy statystyczne” (Inżynieria i analiza danych, semestr 2) — według karty przedmiotu KRK:
     > - koordynator: dr Mirosław Liana
     - Karty: Karta przedmiotu: Statystyka wielowymiarowa (Inżynieria i analiza danych); Karta przedmiotu: Analizy statystyczne (Inżynieria i analiza danych)
     - Przyciski: Kiedy konsultacje? · Inne przedmioty tej osoby · Jak zaliczyć?
2. **Osoba:** kiedy ten pierwszy ma konsultacje?
   - Asystent (odpowiedz, rozumienie: pamięć szkieletów, 0,03 s):
     > Pierwszy na liście to „dr hab. prof. PRz Leszek Olszowy”.
     >  
     > Konsultacje — dr hab. prof. PRz Leszek Olszowy (z kart przedmiotów KRK):
     > - podane w harmonogramie pracy jednostki.
     > - Zgodnie z informacjami zawartymi w wizytówce pracownika
     > - termin konsultacji podany w harmonogramie pracy Katedry Analizy Nieliniowei.
     >  
     > Ta osoba ma w kartach 14 przedmiotów — lista jest w tabeli poniżej.
     - Karty: Prowadzący: dr hab. prof. PRz Leszek Olszowy (14 przedmiotów)
     - Przyciski: W tym semestrze · W semestrze letnim
3. **Osoba:** jakie jeszcze przedmioty prowadzi?
   - Asystent (odpowiedz, rozumienie: model, 6,08 s):
     - _Rozumiem:_ Jakie jeszcze przedmioty prowadzi dr hab. prof. PRz Leszek Olszowy?
     > dr hab. prof. PRz Leszek Olszowy prowadzi w semestrze zimowym 2026/27 7 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Matematyka (3), Inżynieria i analiza danych (2), Finanse i rachunkowość (1), Inżynieria środowiska (1). Na przykład:
     > - Statystyka wielowymiarowa
     > - Wykład monograficzny II - Numeryczna algebra liniowa
     > - Analiza funkcjonalna
     > - Matematyka
     > - Matematyka I
     >  
     > Pełna lista z kierunkami i semestrami jest w tabeli poniżej.
     >  
     > Łącznie w kartach: 14; semestr zimowy 2026/27: 7; semestr letni 2026/27: 4.
     >  
     > Konsultacje (z kart przedmiotów):
     > - podane w harmonogramie pracy jednostki.
     > - Zgodnie z informacjami zawartymi w wizytówce pracownika
     > - termin konsultacji podany w harmonogramie pracy Katedry Analizy Nieliniowei.
     >  
     > Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
     - Karty: Prowadzący: dr hab. prof. PRz Leszek Olszowy (7 przedmiotów, semestr zimowy 2026/27)
     - Przyciski: W semestrze letnim · Kiedy konsultacje?
4. **Osoba:** a ten drugi?
   - Asystent (odpowiedz, rozumienie: model, 5,49 s):
     - _Rozumiem:_ Kiedy dr Mirosław Liana ma konsultacje i jakie przedmioty prowadzi?
     > Drugi na liście to „dr Mirosław Liana”.
     >  
     > Konsultacje — dr Mirosław Liana (z kart przedmiotów KRK):
     > - w terminach podanych w harmonogramie pracy jednostki.
     > - w terminach podanych w harmonogramie pracy jednostki
     >  
     > Ta osoba ma w kartach 4 przedmioty — lista jest w tabeli poniżej.
     >  
     > Drugi na liście to „dr Mirosław Liana”.
     >  
     > dr Mirosław Liana prowadzi 4 przedmioty według kart przedmiotów KRK:
     > - Analizy statystyczne — Inżynieria i analiza danych (II st., stacjonarne)
     > - Podstawy zarządzania zapasami — Logistyka (I st., niestacjonarne i stacjonarne)
     > - Statystyka — Finanse i rachunkowość (I st., stacjonarne)
     > - Sterowanie zapasami — Logistyka (I st., stacjonarne i niestacjonarne)
     >  
     > Łącznie w kartach: 4; semestr zimowy 2026/27: 1; semestr letni 2026/27: 3.
     >  
     > Konsultacje (z kart przedmiotów):
     > - w terminach podanych w harmonogramie pracy jednostki.
     > - w terminach podanych w harmonogramie pracy jednostki
     >  
     > Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
     - Karty: Prowadzący: dr Mirosław Liana (4 przedmiotów)
     - Przyciski: W tym semestrze · W semestrze letnim · Kiedy konsultacje?

Ocena: ☐ asystent zrozumiał, o co chodzi ☐ fakty zgadzają się z kartami (nazwy, osoby, liczby) ☐ brzmienie naturalne, bez powtórzeń i zdań-ogólników ☐ przyciski i podpowiedzi mają sens

### 8. D7 — odwołanie poza listą

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026, semestr 2.

1. **Osoba:** co mam w tym semestrze
   - Asystent (odpowiedz, rozumienie: pamięć szkieletów, 0,01 s):
     > Inżynieria i analiza danych (II st., stacjonarne, cykl 2025/2026), 2. semestr: w planie jest 11 przedmiotów — 430 godz. zajęć i 30 ECTS.
     >  
     > Egzaminy (3):
     > - Język Python w analizie danych
     > - Statystyka wielowymiarowa
     > - Zarządzanie projektami i ryzykiem
     >  
     > Są też przedmioty do wyboru (jeden wariant w miejsce pozycji planu). Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
     - Karty: Program studiów: Inżynieria i analiza danych, drugiego stopnia, stacjonarne, 2025/2026, semestr 2
     - Przyciski: Tylko egzaminy na 2. semestrze · 3. semestr · 1. semestr · 2. semestr · 3. semestr
2. **Osoba:** a ten dwudziesty?
   - Asystent (dopytanie, rozumienie: pamięć szkieletów, 0,01 s):
     > O który przedmiot chodzi? Napisz jego nazwę albo wybierz z listy pokazanej wyżej.

Ocena: ☐ asystent zrozumiał, o co chodzi ☐ fakty zgadzają się z kartami (nazwy, osoby, liczby) ☐ brzmienie naturalne, bez powtórzeń i zdań-ogólników ☐ przyciski i podpowiedzi mają sens

### 9. D8 — kierunek podany wprost jest lepki (bez profilu)

1. **Osoba:** ile semestrów ma budownictwo I stopnia?
   - Asystent (odpowiedz, rozumienie: model, 5,03 s):
     - _Rozumiem:_ Ile semestrów trwają studia I stopnia na kierunku Budownictwo?
     > Studia I stopnia na kierunku Budownictwo trwają 7 semestrów. Program obejmuje 211 punktów ECTS, 2505 godzin zajęć oraz 160 godzin praktyki zawodowej (w semestrze 7). Absolwenci uzyskują tytuł zawodowy inżyniera. Dotyczy to cyklu kształcenia 2026/2027 na studiach stacjonarnych. Szczegóły programu znajdują się w tabeli „Program studiów”.
     - Karty: Program studiów: Budownictwo, pierwszego stopnia, stacjonarne, 2026/2027
     - Przyciski: Studia niestacjonarne · Wróć do moich studiów
2. **Osoba:** a jakie są zajęcia na 2?
   - Asystent (odpowiedz, rozumienie: pamięć szkieletów, 0,01 s):
     > W 2. semestrze (Budownictwo, I st.): w planie jest 8 przedmiotów — 410 godz. zajęć i 30 ECTS.
     >  
     > Egzaminy (4):
     > - Fizyka
     > - Geodezja
     > - Matematyka
     > - Mechanika teoretyczna
     >  
     > Pytanie nie podaje rocznika — to plan cyklu 2026/2027; dla innego rocznika może się różnić. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
     - Karty: Program studiów: Budownictwo, pierwszego stopnia, stacjonarne, 2026/2027, semestr 2
     - Przyciski: Tylko egzaminy na 2. semestrze · 3. semestr tego kierunku · 1. semestr · 2. semestr · 3. semestr · 4. semestr · 5. semestr · 6. semestr
3. **Osoba:** a na architekturze?
   - Asystent (odpowiedz, rozumienie: model, 5,81 s):
     - _Rozumiem:_ Jakie zajęcia są na 2. semestrze kierunku Architektura?
     > Architektura (WBIŚiA, I st., stacjonarne), 2. semestr: w planie jest 12 przedmiotów — 420 godz. zajęć i 29 ECTS.
     >  
     > Egzaminy (2):
     > - Budownictwo ogólne i materiałoznawstwo
     > - Geometria wykreślna
     >  
     > Pytanie nie podaje rocznika — to plan cyklu 2026/2027; dla innego rocznika może się różnić. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
     - Karty: Program studiów: Architektura, pierwszego stopnia, stacjonarne, 2026/2027, semestr 2
     - Przyciski: Tylko egzaminy na 2. semestrze · 3. semestr tego kierunku · 1. semestr · 2. semestr · 3. semestr · 4. semestr · 5. semestr · 6. semestr

Ocena: ☐ asystent zrozumiał, o co chodzi ☐ fakty zgadzają się z kartami (nazwy, osoby, liczby) ☐ brzmienie naturalne, bez powtórzeń i zdań-ogólników ☐ przyciski i podpowiedzi mają sens

### 10. D9 — „w tamtym semestrze”

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026, semestr 2.

1. **Osoba:** co mam w tym semestrze
   - Asystent (odpowiedz, rozumienie: pamięć szkieletów, 0,02 s):
     > Inżynieria i analiza danych (II st., stacjonarne, cykl 2025/2026), 2. semestr: w planie jest 11 przedmiotów — 430 godz. zajęć i 30 ECTS.
     >  
     > Egzaminy (3):
     > - Język Python w analizie danych
     > - Statystyka wielowymiarowa
     > - Zarządzanie projektami i ryzykiem
     >  
     > Są też przedmioty do wyboru (jeden wariant w miejsce pozycji planu). Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
     - Karty: Program studiów: Inżynieria i analiza danych, drugiego stopnia, stacjonarne, 2025/2026, semestr 2
     - Przyciski: Tylko egzaminy na 2. semestrze · 3. semestr · 1. semestr · 2. semestr · 3. semestr
2. **Osoba:** a kto prowadził informatykę kwantową w tamtym semestrze?
   - Asystent (odpowiedz, rozumienie: model, 4,66 s):
     - _Rozumiem:_ Kto prowadził przedmiot Informatyka kwantowa w poprzednim semestrze?
     > W poprzednim semestrze przedmiot „Informatyka kwantowa” nie był prowadzony, ponieważ pierwszy rocznik tych studiów w planach to 2025/2026. W roczniku 2026/2027 koordynatorem przedmiotu jest dr inż. Marcin Kowalik. (karta pod przyciskiem „Rocznik 2026/2027”)
     - Karty: Karta przedmiotu: Informatyka kwantowa (Inżynieria i analiza danych)
     - Przyciski: Rocznik 2026/2027 · Kiedy konsultacje? · Inne przedmioty tej osoby · Jak zaliczyć?

Ocena: ☐ asystent zrozumiał, o co chodzi ☐ fakty zgadzają się z kartami (nazwy, osoby, liczby) ☐ brzmienie naturalne, bez powtórzeń i zdań-ogólników ☐ przyciski i podpowiedzi mają sens

### 11. D12 — zasada pokrycia

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026, semestr 2.

1. **Osoba:** Jakie mam zajęcia w tym semestrze?
   - Asystent (odpowiedz, rozumienie: pamięć szkieletów, 0,02 s):
     > Inżynieria i analiza danych (II st., stacjonarne, cykl 2025/2026), 2. semestr: w planie jest 11 przedmiotów — 430 godz. zajęć i 30 ECTS.
     >  
     > Egzaminy (3):
     > - Język Python w analizie danych
     > - Statystyka wielowymiarowa
     > - Zarządzanie projektami i ryzykiem
     >  
     > Są też przedmioty do wyboru (jeden wariant w miejsce pozycji planu). Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
     - Karty: Program studiów: Inżynieria i analiza danych, drugiego stopnia, stacjonarne, 2025/2026, semestr 2
     - Przyciski: Tylko egzaminy na 2. semestrze · 3. semestr · 1. semestr · 2. semestr · 3. semestr
2. **Osoba:** Ile wynosi stypendium rektora w tym semestrze?
   - Asystent (odpowiedz, rozumienie: model, 7,27 s):
     > Stypendium rektora w semestrze zimowym roku akademickiego 2026/2027 wynosi 1400 zł miesięcznie [1].

Ocena: ☐ asystent zrozumiał, o co chodzi ☐ fakty zgadzają się z kartami (nazwy, osoby, liczby) ☐ brzmienie naturalne, bez powtórzeń i zdań-ogólników ☐ przyciski i podpowiedzi mają sens

### 12. M1 — pytanie łączone: plan + formularz

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026, semestr 2.

1. **Osoba:** jakie mam zajęcia w tym semestrze i skąd pobrać wniosek o IOS?
   - Asystent (odpowiedz, rozumienie: pamięć szkieletów, 4,07 s):
     > Inżynieria i analiza danych (II st., stacjonarne, cykl 2025/2026), 2. semestr: w planie jest 11 przedmiotów — 430 godz. zajęć i 30 ECTS.
     >  
     > Egzaminy (3):
     > - Język Python w analizie danych
     > - Statystyka wielowymiarowa
     > - Zarządzanie projektami i ryzykiem
     >  
     > Są też przedmioty do wyboru (jeden wariant w miejsce pozycji planu). Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
     >  
     > Formularz do pobrania ze strony WMiFS:
     > - Podanie o indywidualną organizację studiów (PDF)
     >  
     > Linki do plików są na karcie „Formularze” poniżej.
     - Karty: Program studiów: Inżynieria i analiza danych, drugiego stopnia, stacjonarne, 2025/2026, semestr 2; Formularze: 1
     - Przyciski: Tylko egzaminy na 2. semestrze · 3. semestr · 1. semestr · 2. semestr · 3. semestr

Ocena: ☐ asystent zrozumiał, o co chodzi ☐ fakty zgadzają się z kartami (nazwy, osoby, liczby) ☐ brzmienie naturalne, bez powtórzeń i zdań-ogólników ☐ przyciski i podpowiedzi mają sens

### 13. M2 — pytanie łączone: prowadzący + egzaminy

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026, semestr 2.

1. **Osoba:** kto prowadzi analizę statystyczną i z czego mam egzaminy?
   - Asystent (odpowiedz, rozumienie: model, 5,72 s):
     - _Rozumiem:_ Kto prowadzi przedmiot Analiza statystyczna na moich studiach i z jakich przedmiotów mam egzaminy w tym semestrze?
     > Przedmiot „Analizy statystyczne” na kierunku Inżynieria i analiza danych (II stopień, stacjonarne, rocznik 2025/2026, semestr 2) prowadzi dr Mirosław Liana. W tym semestrze egzaminy obowiązują z następujących przedmiotów: Język Python w analizie danych, Statystyka wielowymiarowa oraz Zarządzanie projektami i ryzykiem. Pozostałe przedmioty kończą się zaliczeniem.
     - Karty: Program studiów: Inżynieria i analiza danych, drugiego stopnia, stacjonarne, 2025/2026, semestr 2; Karta przedmiotu: Analizy statystyczne (Inżynieria i analiza danych)
     - Przyciski: Cały plan 2. semestru · Kto prowadzi „Język Python w analizie danych”? · Ile zapłacę, jeśli nie zdam? · 1. semestr · 2. semestr · 3. semestr

Ocena: ☐ asystent zrozumiał, o co chodzi ☐ fakty zgadzają się z kartami (nazwy, osoby, liczby) ☐ brzmienie naturalne, bez powtórzeń i zdań-ogólników ☐ przyciski i podpowiedzi mają sens

### 14. M3 — pytanie łączone: formularz + przepis

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026, semestr 2.

1. **Osoba:** skąd pobrać formularz o IOS i jakie są warunki stypendium rektora?
   - Asystent (odpowiedz, rozumienie: pamięć szkieletów, 15,33 s):
     > Formularz do pobrania ze strony WMiFS:
     > - Podanie o indywidualną organizację studiów (PDF)
     >  
     > Linki do plików są na karcie „Formularze” poniżej.
     >  
     > Aby pobrać formularz o IOS, zaloguj się do systemu USOSweb pod adresem https://usos.prz.edu.pl i znajdź wniosek w odpowiedniej sekcji [1]. Warunki stypendium rektora obejmują złożenie wniosku wraz z dokumentami potwierdzającymi osiągnięcia naukowe, artystyczne lub sportowe [3]. Szczegóły dotyczące wymaganych dokumentów i terminów składania wniosków znajdziesz w Regulaminie świadczeń dla studentów Politechniki Rzeszowskiej, § 32.
     - Karty: Formularze: 1

Ocena: ☐ asystent zrozumiał, o co chodzi ☐ fakty zgadzają się z kartami (nazwy, osoby, liczby) ☐ brzmienie naturalne, bez powtórzeń i zdań-ogólników ☐ przyciski i podpowiedzi mają sens

## Rozmowy wieloturowe z audytu End-to-End (16)

### 15. R2-01 — Paszkiewicz: wszystkie → w tym semestrze → u mnie na kierunku

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba:** Jakie przedmioty prowadzi dr Paszkiewicz?
   - Asystent (odpowiedz, rozumienie: model, 5,8 s):
     > dr inż. Andrzej Paszkiewicz prowadzi 18 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Informatyka (12), Inżynieria i analiza danych (6), Elektronika i telekomunikacja (2), Elektrotechnika (1). Na przykład:
     > - Administracja systemów rozproszonych
     > - Pracownia problemowa 2
     > - Projektowanie systemów i sieci komputerowych
     > - Sieci komputerowe
     > - Wprowadzenie do programowania w języku Python
     >  
     > Pełna lista z kierunkami i semestrami jest w tabeli poniżej.
     >  
     > Łącznie w kartach: 18; semestr zimowy 2026/27: 11; semestr letni 2026/27: 11.
     >  
     > Konsultacje (z kart przedmiotów):
     > - https://paszkiewicz.v.prz.edu.pl/pl/konsultacje
     >  
     > Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
     - Karty: Prowadzący: dr inż. Andrzej Paszkiewicz (18 przedmiotów)
2. **Osoba:** a w tym semestrze?
   - Asystent (odpowiedz, rozumienie: model, 6,4 s):
     - _Rozumiem:_ Jakie przedmioty prowadzi dr inż. Andrzej Paszkiewicz w semestrze zimowym 2026/2027?
     > dr inż. Andrzej Paszkiewicz prowadzi w semestrze zimowym 2026/27 11 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Informatyka (7), Inżynieria i analiza danych (3), Elektrotechnika (1). Na przykład:
     > - Pracownia problemowa 2
     > - Projektowanie systemów i sieci komputerowych
     > - Zarządzanie projektami i ryzykiem
     > - Bezpieczeństwo systemów IoT
     > - Projektowanie i eksploatacja sieci komputerowych 2
     >  
     > Pełna lista z kierunkami i semestrami jest w tabeli poniżej.
     >  
     > Łącznie w kartach: 18; semestr zimowy 2026/27: 11; semestr letni 2026/27: 11.
     >  
     > Konsultacje (z kart przedmiotów):
     > - https://paszkiewicz.v.prz.edu.pl/pl/konsultacje
     >  
     > Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
     - Karty: Prowadzący: dr inż. Andrzej Paszkiewicz (11 przedmiotów, semestr zimowy 2026/27)
3. **Osoba:** a które z nich są u mnie na kierunku?
   - Asystent (odpowiedz, rozumienie: model, 7,1 s):
     - _Rozumiem:_ Które z przedmiotów prowadzonych przez dr. inż. Andrzeja Paszkiewicza są na moim kierunku Inżynieria i analiza danych, II stopień, stacjonarne, WMiFS, rocznik 2025/2026?
     > dr inż. Andrzej Paszkiewicz prowadzi w semestrze zimowym 2026/27 na kierunku Inżynieria i analiza danych (II st.) 2 przedmioty według kart przedmiotów KRK:
     > - Pracownia problemowa 2 — Inżynieria i analiza danych (II st., stacjonarne)
     > - Zarządzanie projektami i ryzykiem — Inżynieria i analiza danych (II st., stacjonarne)
     >  
     > Łącznie w kartach: 18; semestr zimowy 2026/27: 2; semestr letni 2026/27: 0.
     >  
     > Konsultacje (z kart przedmiotów):
     > - https://paszkiewicz.v.prz.edu.pl/pl/konsultacje
     >  
     > Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
     - Karty: Prowadzący: dr inż. Andrzej Paszkiewicz (2 przedmiotów, semestr zimowy 2026/27, na kierunku Inżynieria i analiza danych (II st.))

Ocena: ☐ asystent zrozumiał, o co chodzi ☐ fakty zgadzają się z kartami (nazwy, osoby, liczby) ☐ brzmienie naturalne, bez powtórzeń i zdań-ogólników ☐ przyciski i podpowiedzi mają sens

### 16. R2-02 — Kowalik: w tym semestrze → nic więcej? → letni → współlokator z MiBM (zmiana tematu)

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba:** Jakie przedmioty prowadzi dr Kowalik w tym semestrze?
   - Asystent (odpowiedz, rozumienie: pamięć szkieletów, 0,0 s):
     > dr inż. Marcin Kowalik prowadzi w semestrze zimowym 2026/27 4 przedmioty według kart przedmiotów KRK:
     > - Seminarium dyplomowe — Inżynieria i analiza danych (I st., stacjonarne)
     > - Wprowadzenie do sztucznej inteligencji — Inżynieria i analiza danych (I st., stacjonarne)
     > - Sztuczna inteligencja i sieci neuronowe — Inżynieria w medycynie (II st., stacjonarne)
     > - Sztuczna inteligencja w zastosowaniach biomedycznych — Inżynieria w medycynie (I st., stacjonarne)
     >  
     > Łącznie w kartach: 10; semestr zimowy 2026/27: 4; semestr letni 2026/27: 5.
     >  
     > Konsultacje (z kart przedmiotów):
     > - Zgodnie z informacją w USOS
     >  
     > Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
     - Karty: Prowadzący: dr inż. Marcin Kowalik (4 przedmiotów, semestr zimowy 2026/27)
2. **Osoba:** to tylko tyle nie prowadzi nic więcej?
   - Asystent (odpowiedz, rozumienie: pamięć szkieletów, 0,0 s):
     > dr inż. Marcin Kowalik prowadzi 10 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Inżynieria i analiza danych (6), Inżynieria w medycynie (2), Informatyka (1), Lotnictwo i kosmonautyka (1). Na przykład:
     > - Elementy sztucznej inteligencji
     > - Informatyka kwantowa
     > - Seminarium dyplomowe
     > - Uczenie maszynowe
     > - Wprowadzenie do sztucznej inteligencji
     >  
     > Pełna lista z kierunkami i semestrami jest w tabeli poniżej.
     >  
     > Łącznie w kartach: 10; semestr zimowy 2026/27: 4; semestr letni 2026/27: 5.
     >  
     > Konsultacje (z kart przedmiotów):
     > - Zgodnie z informacją w USOS
     >  
     > Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
     - Karty: Prowadzący: dr inż. Marcin Kowalik (10 przedmiotów)
3. **Osoba:** a w semestrze letnim co prowadzi?
   - Asystent (odpowiedz, rozumienie: model, 6,5 s):
     - _Rozumiem:_ Jakie przedmioty prowadzi dr inż. Marcin Kowalik w semestrze letnim 2026/2027?
     > dr inż. Marcin Kowalik prowadzi w semestrze letnim 2026/27 5 przedmiotów według kart przedmiotów KRK:
     > - Informatyka kwantowa — Inżynieria i analiza danych (II st., stacjonarne)
     > - Uczenie maszynowe — Inżynieria i analiza danych (I st., stacjonarne)
     > - Zastosowania sztucznej inteligencji w analizie danych medycznych — Inżynieria i analiza danych (II st., stacjonarne)
     > - Biometryczne metody zabezpieczeń — Informatyka (II st., niestacjonarne)
     > - Fizyka współczesna — Lotnictwo i kosmonautyka (II st., stacjonarne)
     >  
     > Łącznie w kartach: 10; semestr zimowy 2026/27: 4; semestr letni 2026/27: 5.
     >  
     > Konsultacje (z kart przedmiotów):
     > - Zgodnie z informacją w USOS
     >  
     > Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
     - Karty: Prowadzący: dr inż. Marcin Kowalik (5 przedmiotów, semestr letni 2026/27)
4. **Osoba:** A jakie ma zajęcia w tym semestrze mój współlokator z mechaniki i budowy maszyn 2 semestr studia magisterskie?
   - Asystent (dopytanie, rozumienie: model, 2,8 s):
     - _Rozumiem:_ Jakie zajęcia ma współlokator na 2. semestrze studiów magisterskich na kierunku Mechanika i budowa maszyn?
     > Kierunek „Mechanika i budowa maszyn” jest prowadzony na dwóch wydziałach: WBMiL (Rzeszów) i WMT (Stalowa Wola), a plan zajęć zależy od wariantu. Wybierz, o który wariant chodzi:
     - Przyciski: WBMiL (Rzeszów), II stopień, stacjonarne · WBMiL (Rzeszów), II stopień, niestacjonarne · WMT (Stalowa Wola), II stopień, stacjonarne · WMT (Stalowa Wola), II stopień, niestacjonarne
5. **Osoba:** [przycisk: WBMiL (Rzeszów), II stopień, stacjonarne]
   - Asystent (odpowiedz, rozumienie: przycisk, 0,0 s):
     - _Rozumiem:_ WBMiL (Rzeszów), II stopień, stacjonarne
     > Na studiach stacjonarne ten sam semestr (2.): Twój współlokator ma 3 przedmioty wspólne dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 8. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan.
     >  
     > Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
     - Karty: Program studiów: Mechanika i budowa maszyn, drugiego stopnia, stacjonarne, 2025/2026, semestr 2
     - Przyciski: Badania i rozwój w gospodarce · Komputerowo wspomagane wytwarzanie · Napędy mechaniczne · Pojazdy samochodowe - Badania i eksploatacja pojazdów samochodowych · Pojazdy samochodowe - Zaawansowane napędy pojazdów samochodowych · Programowanie i automatyzacja obróbki - Systemy CAD/CAM w zastosowaniach · Programowanie i automatyzacja obróbki - Zaawansowane programowanie obrabiarek CNC · Programowanie i automatyzacja obróbki - Zaawansowane programowanie pomiarów współrzędnościowych

Ocena: ☐ asystent zrozumiał, o co chodzi ☐ fakty zgadzają się z kartami (nazwy, osoby, liczby) ☐ brzmienie naturalne, bez powtórzeń i zdań-ogólników ☐ przyciski i podpowiedzi mają sens

### 17. R2-03 — lista semestru → korekta → egzaminy → trzeci przedmiot → opłata za powtarzanie

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba:** Jakie mam zajęcia w tym semestrze?
   - Asystent (odpowiedz, rozumienie: pamięć szkieletów, 0,0 s):
     > Inżynieria i analiza danych (II st., stacjonarne, cykl 2025/2026), 2. semestr: w planie jest 11 przedmiotów — 430 godz. zajęć i 30 ECTS.
     >  
     > Egzaminy (3):
     > - Język Python w analizie danych
     > - Statystyka wielowymiarowa
     > - Zarządzanie projektami i ryzykiem
     >  
     > Są też przedmioty do wyboru (jeden wariant w miejsce pozycji planu). Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
     - Karty: Program studiów: Inżynieria i analiza danych, drugiego stopnia, stacjonarne, 2025/2026, semestr 2
2. **Osoba:** ja jestem na 2 semestrze
   - Asystent (odpowiedz, rozumienie: pamięć szkieletów, 0,0 s):
     > 2. semestr: w planie jest 11 przedmiotów — 430 godz. zajęć i 30 ECTS.
     >  
     > Egzaminy (3):
     > - Język Python w analizie danych
     > - Statystyka wielowymiarowa
     > - Zarządzanie projektami i ryzykiem
     >  
     > Są też przedmioty do wyboru (jeden wariant w miejsce pozycji planu). Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
     - Karty: Program studiów: Inżynieria i analiza danych, drugiego stopnia, stacjonarne, 2025/2026, semestr 2
3. **Osoba:** a z czego mam egzamin?
   - Asystent (odpowiedz, rozumienie: model, 5,5 s):
     - _Rozumiem:_ Z których przedmiotów są egzaminy w 2. semestrze na kierunku Inżynieria i analiza danych, II stopień, stacjonarne, WMiFS, rocznik 2025/2026?
     > 2. semestr — egzaminem kończą się:
     > - Język Python w analizie danych
     > - Statystyka wielowymiarowa
     > - Zarządzanie projektami i ryzykiem
     >  
     > Pozostałe przedmioty kończą się zaliczeniem (forma zaliczenia każdego jest w tabeli poniżej).
     - Karty: Program studiów: Inżynieria i analiza danych, drugiego stopnia, stacjonarne, 2025/2026, semestr 2
4. **Osoba:** a kto prowadzi ten trzeci przedmiot?
   - Asystent (odpowiedz, rozumienie: model, 5,4 s):
     - _Rozumiem:_ Kto prowadzi przedmiot Drzewa decyzyjne na 2. semestrze kierunku Inżynieria i analiza danych, II stopień, stacjonarne, WMiFS, rocznik 2025/2026?
     > Trzeci na liście to „Drzewa decyzyjne”.
     >  
     > Przedmiot „Drzewa decyzyjne” (Inżynieria i analiza danych, semestr 2) — według karty przedmiotu KRK:
     > - koordynator: dr hab. prof. PRz Andrzej Włoch
     - Karty: Karta przedmiotu: Drzewa decyzyjne (Inżynieria i analiza danych)
5. **Osoba:** ile zapłacę jak go nie zdam i będę powtarzał?
   - Asystent (odpowiedz, rozumienie: model, 5,7 s):
     - _Rozumiem:_ Ile zapłacę, jeśli nie zdam Drzew decyzyjnych i będę powtarzał ten przedmiot?
     > Jeśli nie zaliczysz przedmiotu „Drzewa decyzyjne” i będziesz go powtarzać, opłata wyniesie 690 zł. Kwota ta wynika z pomnożenia 30 godzin zajęć (15 godzin wykładu i 15 godzin laboratorium) przez stawkę 23 zł za godzinę. Obecnie masz 2 ECTS długu, co mieści się w dopuszczalnym limicie 8 ECTS na semestr, więc możesz kontynuować naukę z długiem. Wniosek o powtarzanie przedmiotu jest dostępny do pobrania.
     - Karty: Wyliczenie opłaty

Ocena: ☐ asystent zrozumiał, o co chodzi ☐ fakty zgadzają się z kartami (nazwy, osoby, liczby) ☐ brzmienie naturalne, bez powtórzeń i zdań-ogólników ☐ przyciski i podpowiedzi mają sens

### 18. R2-04 — dwuznaczna kontynuacja po prowadzącym → plan zajęć współlokatora

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba:** Jakie przedmioty prowadzi dr Kowalik?
   - Asystent (odpowiedz, rozumienie: model, 5,9 s):
     > dr inż. Marcin Kowalik prowadzi 10 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Inżynieria i analiza danych (6), Inżynieria w medycynie (2), Informatyka (1), Lotnictwo i kosmonautyka (1). Na przykład:
     > - Elementy sztucznej inteligencji
     > - Informatyka kwantowa
     > - Seminarium dyplomowe
     > - Uczenie maszynowe
     > - Wprowadzenie do sztucznej inteligencji
     >  
     > Pełna lista z kierunkami i semestrami jest w tabeli poniżej.
     >  
     > Łącznie w kartach: 10; semestr zimowy 2026/27: 4; semestr letni 2026/27: 5.
     >  
     > Konsultacje (z kart przedmiotów):
     > - Zgodnie z informacją w USOS
     >  
     > Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
     - Karty: Prowadzący: dr inż. Marcin Kowalik (10 przedmiotów)
2. **Osoba:** a u mojego współlokatora na mechanice?
   - Asystent (dopytanie, rozumienie: model, 2,4 s):
     - _Rozumiem:_ Jakie zajęcia ma współlokator na kierunku Mechanika i budowa maszyn?
     > Chodzi o zajęcia, które dr inż. Marcin Kowalik prowadzi na kierunku Mechanika i budowa maszyn, czy o plan zajęć współlokatora? Wybierz przyciskiem poniżej.
     - Przyciski: dr inż. Marcin Kowalik na kierunku Mechanika i budowa maszyn · Plan zajęć — współlokator (Mechanika i budowa maszyn)
3. **Osoba:** [przycisk: Plan zajęć — współlokator (Mechanika i budowa maszyn)]
   - Asystent (dopytanie, rozumienie: przycisk, 0,0 s):
     - _Rozumiem:_ Plan zajęć — współlokator (Mechanika i budowa maszyn)
     > Kierunek „Mechanika i budowa maszyn” jest prowadzony na dwóch wydziałach: WBMiL (Rzeszów) i WMT (Stalowa Wola) oraz ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Wybierz, o który wariant chodzi:
     - Przyciski: WBMiL (Rzeszów), I stopień, stacjonarne · WBMiL (Rzeszów), I stopień, niestacjonarne · WBMiL (Rzeszów), II stopień, stacjonarne · WBMiL (Rzeszów), II stopień, niestacjonarne · WMT (Stalowa Wola), II stopień, stacjonarne · WMT (Stalowa Wola), II stopień, niestacjonarne
4. **Osoba:** [przycisk: WBMiL (Rzeszów), I stopień, stacjonarne]
   - Asystent (odpowiedz, rozumienie: przycisk, 0,0 s):
     - _Rozumiem:_ WBMiL (Rzeszów), I stopień, stacjonarne
     > Mechanika i budowa maszyn (WBMiL, I st., stacjonarne), 1. semestr: Twój współlokator ma 9 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 9. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan.
     >  
     > Egzaminy (2):
     > - Fizyka 1
     > - Matematyka 1
     >  
     > Pytanie nie podaje rocznika — to plan cyklu 2026/2027; dla innego rocznika może się różnić.
     - Karty: Program studiów: Mechanika i budowa maszyn, pierwszego stopnia, stacjonarne, 2026/2027, semestr 1
     - Przyciski: Inżynieria napędów pojazdów samochodowych · Inżynieria odlewnictwa · Inżynieria odnawialnych źródeł energii · Inżynieria pojazdów samochodowych · Inżynieria spawalnictwa · Komputerowo wspomagane wytwarzanie · Napędy mechaniczne · Programowanie i automatyzacja obróbki

Ocena: ☐ asystent zrozumiał, o co chodzi ☐ fakty zgadzają się z kartami (nazwy, osoby, liczby) ☐ brzmienie naturalne, bez powtórzeń i zdań-ogólników ☐ przyciski i podpowiedzi mają sens

### 19. R2-07 — kilka osób o nazwisku (Trybus) → wybór osoby → letni

1. **Osoba:** Jakie zajęcia ma dr Trybus?
   - Asystent (dopytanie, rozumienie: model, 1,7 s):
     - _Rozumiem:_ Jakie przedmioty prowadzi dr Trybus?
     > W kartach przedmiotów KRK są 3 osoby o nazwisku Trybus: dr inż. Bartosz Trybus; prof. dr hab. inż. Leszek Trybus; dr inż. prof. PRz Mariusz Trybus. O którą osobę chodzi?
     - Przyciski: dr inż. Bartosz Trybus · prof. dr hab. inż. Leszek Trybus · dr inż. prof. PRz Mariusz Trybus
2. **Osoba:** [przycisk: dr inż. Bartosz Trybus]
   - Asystent (odpowiedz, rozumienie: przycisk, 0,0 s):
     - _Rozumiem:_ dr inż. Bartosz Trybus
     > dr inż. Bartosz Trybus prowadzi 9 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Informatyka (5), Automatyka i robotyka (4). Na przykład:
     > - Bazy danych
     > - Bezpieczeństwo aplikacji webowych
     > - Integrowanie aplikacji .NET z systemami baz danych
     > - Nowoczesne architektury systemów informatycznych i technologie programistyczne
     > - Nowoczesne technologie programistyczne
     >  
     > Pełna lista z kierunkami i semestrami jest w tabeli poniżej.
     >  
     > Łącznie w kartach: 9; semestr zimowy 2026/27: 7; semestr letni 2026/27: 4.
     >  
     > Konsultacje (z kart przedmiotów):
     > - informacja na stronie KIiA: https://office.kia.prz.edu.pl
     >  
     > Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
     - Karty: Prowadzący: dr inż. Bartosz Trybus (9 przedmiotów)
3. **Osoba:** a w semestrze letnim?
   - Asystent (odpowiedz, rozumienie: model, 6,3 s):
     - _Rozumiem:_ Jakie przedmioty prowadzi dr inż. Bartosz Trybus w semestrze letnim 2026/2027?
     > dr inż. Bartosz Trybus prowadzi w semestrze letnim 2026/27 4 przedmioty według kart przedmiotów KRK:
     > - Bazy danych — Informatyka (I st., niestacjonarne i stacjonarne)
     > - Bezpieczeństwo aplikacji webowych — Informatyka (II st., stacjonarne i niestacjonarne)
     > - Systemy operacyjne — Informatyka (I st., niestacjonarne)
     > - Systemy operacyjne LINUX/UNIX — Informatyka (I st., niestacjonarne)
     >  
     > Łącznie w kartach: 9; semestr zimowy 2026/27: 7; semestr letni 2026/27: 4.
     >  
     > Konsultacje (z kart przedmiotów):
     > - informacja na stronie KIiA: https://office.kia.prz.edu.pl
     >  
     > Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
     - Karty: Prowadzący: dr inż. Bartosz Trybus (4 przedmiotów, semestr letni 2026/27)

Ocena: ☐ asystent zrozumiał, o co chodzi ☐ fakty zgadzają się z kartami (nazwy, osoby, liczby) ☐ brzmienie naturalne, bez powtórzeń i zdań-ogólników ☐ przyciski i podpowiedzi mają sens

### 20. R2-09 — Strzałka (tytuł zawęża) → letni → u mnie na kierunku

Profil USOS: Informatyka, I st., WEiI, rocznik 2024/2025.

1. **Osoba:** Jakie przedmioty prowadzi dr hab. Strzałka?
   - Asystent (odpowiedz, rozumienie: model, 6,2 s):
     > dr hab. inż. prof. PRz Dominik Strzałka prowadzi 21 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Informatyka (15), Inżynieria i analiza danych (4), Elektrotechnika (2), Modern Management (1). Na przykład:
     > - AI in cybersecurity
     > - AI w cyberbezpieczeństwie
     > - Bezpieczeństwo rozwiązań chmurowych
     > - Elementy logiki i arytmetyki komputerów
     > - Historia idei i odkryć naukowych
     >  
     > Pełna lista z kierunkami i semestrami jest w tabeli poniżej.
     >  
     > Łącznie w kartach: 21; semestr zimowy 2026/27: 10; semestr letni 2026/27: 10.
     >  
     > Konsultacje (z kart przedmiotów):
     > - https://strzalka.v.prz.edu.pl/konsultacje
     > - Zgodnie z semestralnym harmonogramem pracy https://strzalka.v.prz.edu.pl/konsultacje
     >  
     > Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
     - Karty: Prowadzący: dr hab. inż. prof. PRz Dominik Strzałka (21 przedmiotów)
2. **Osoba:** a w semestrze letnim?
   - Asystent (odpowiedz, rozumienie: model, 6,4 s):
     - _Rozumiem:_ Jakie przedmioty prowadzi dr hab. inż. prof. PRz Dominik Strzałka w semestrze letnim 2026/2027?
     > dr hab. inż. prof. PRz Dominik Strzałka prowadzi w semestrze letnim 2026/27 10 przedmiotów według kart przedmiotów KRK, najwięcej na kierunkach: Informatyka (9), Inżynieria i analiza danych (1), Modern Management (1), Elektrotechnika (1). Na przykład:
     > - AI in cybersecurity
     > - Elementy logiki i arytmetyki komputerów
     > - Ideas and computer engineering
     > - Inżynieria systemów złożonych
     > - Modelowanie i analiza systemów informatycznych
     >  
     > Pełna lista z kierunkami i semestrami jest w tabeli poniżej.
     >  
     > Łącznie w kartach: 21; semestr zimowy 2026/27: 10; semestr letni 2026/27: 10.
     >  
     > Konsultacje (z kart przedmiotów):
     > - https://strzalka.v.prz.edu.pl/konsultacje
     > - Zgodnie z semestralnym harmonogramem pracy https://strzalka.v.prz.edu.pl/konsultacje
     >  
     > Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
     - Karty: Prowadzący: dr hab. inż. prof. PRz Dominik Strzałka (10 przedmiotów, semestr letni 2026/27)
3. **Osoba:** a które z nich są u mnie na kierunku?
   - Asystent (odpowiedz, rozumienie: model, 7,3 s):
     - _Rozumiem:_ Które z przedmiotów prowadzonych przez dr. hab. inż. prof. PRz Dominika Strzałkę są na moim kierunku Informatyka, I stopień, stacjonarne, WEiI, rocznik 2024/2025?
     > dr hab. inż. prof. PRz Dominik Strzałka prowadzi w semestrze letnim 2026/27 na kierunku Informatyka (I st.) 5 przedmiotów według kart przedmiotów KRK:
     > - AI in cybersecurity — Informatyka (I st., stacjonarne)
     > - Elementy logiki i arytmetyki komputerów — Informatyka (I st., niestacjonarne i stacjonarne)
     > - Ideas and computer engineering — Informatyka (I st., stacjonarne)
     > - Seminarium dyplomowe — Informatyka (I st., stacjonarne)
     > - Zarządzanie systemami i sieciami komputerowymi — Informatyka (I st., niestacjonarne)
     >  
     > Łącznie w kartach: 21; semestr zimowy 2026/27: 4; semestr letni 2026/27: 5.
     >  
     > Konsultacje (z kart przedmiotów):
     > - https://strzalka.v.prz.edu.pl/konsultacje
     > - Zgodnie z semestralnym harmonogramem pracy https://strzalka.v.prz.edu.pl/konsultacje
     >  
     > Karty przedmiotów części wydziałów są jeszcze pobierane (WBMiL: 4472 z 4866 kart), więc lista może być niepełna.
     - Karty: Prowadzący: dr hab. inż. prof. PRz Dominik Strzałka (5 przedmiotów, semestr letni 2026/27, na kierunku Informatyka (I st.))

Ocena: ☐ asystent zrozumiał, o co chodzi ☐ fakty zgadzają się z kartami (nazwy, osoby, liczby) ☐ brzmienie naturalne, bez powtórzeń i zdań-ogólników ☐ przyciski i podpowiedzi mają sens

### 21. R3-08 — zmiana tematu po prof. Tupaj: plan kierunku bez nazwiska z rozmowy

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba:** Jakie przedmioty prowadzi prof. Tupaj?
   - Asystent (odpowiedz, rozumienie: model, 1,8 s):
     > Dr hab. inż. prof. PRz Mirosław Tupaj prowadzi 25 przedmiotów, głównie na kierunkach Inteligentne systemy i technologie produkcji (15 przedmiotów), Zarządzanie i inżynieria produkcji (10 przedmiotów) oraz Mechanika i budowa maszyn (7 przedmiotów). Przykładowe przedmioty to: Badania nieniszczące złączy spawanych, Cieplno-chemiczne procesy obróbki materiałów, Inżynieria warstwy wierzchniej, Kontrola i badania nieniszczące, Kontrola i metody badawcze, Krystalizacja i właściwości stopów odlewniczych, Nowoczesne procesy odlewnicze, Obróbka laserowa i mikrolaserowa, Odlewnictwo w przemyśle motoryzacyjnym, Praca dyplomowa, Praktyka zawodowa I i II. Pełna lista przedmiotów
     - Karty: Prowadzący: dr hab. inż. prof. PRz Mirosław Tupaj (25 przedmiotów)
2. **Osoba:** A jakie zajęcia ma na 3 semestrze kolega z ZIP na WMT I stopnia?
   - Asystent (odpowiedz, rozumienie: model, 7,2 s):
     - _Rozumiem:_ Jakie zajęcia ma kolega na 3. semestrze studiów I stopnia na kierunku Zarządzanie i inżynieria produkcji na Wydziale Budowy Maszyn i Lotnictwa?
     > Zarządzanie i inżynieria produkcji (WMT, I st., stacjonarne), 3. semestr: Twój kolega ma 9 przedmiotów — 360 godz. zajęć i 30 ECTS.
     >  
     > Egzaminy (2):
     > - Informatyka przemysłowa
     > - Zarządzanie produkcją i usługami
     >  
     > Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić. Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
     - Karty: Program studiów: Zarządzanie i inżynieria produkcji, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3

Ocena: ☐ asystent zrozumiał, o co chodzi ☐ fakty zgadzają się z kartami (nazwy, osoby, liczby) ☐ brzmienie naturalne, bez powtórzeń i zdań-ogólników ☐ przyciski i podpowiedzi mają sens

### 22. R4-02 — Informatyka: semestr 5 → korekta 4 → egzaminy → trzeci przedmiot → opłata

Profil USOS: Informatyka, I st., WEiI, rocznik 2024/2025.

1. **Osoba:** Jakie mam zajęcia w tym semestrze?
   - Asystent (odpowiedz, rozumienie: pamięć szkieletów, 0,0 s):
     > Informatyka (I st., stacjonarne, cykl 2024/2025), 5. semestr: w planie jest 11 przedmiotów — 370 godz. zajęć i 30 ECTS.
     >  
     > Egzaminy (2):
     > - Integrowanie aplikacji .NET z systemami baz danych
     > - Programowanie aplikacji webowych
     >  
     > Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
     - Karty: Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5
2. **Osoba:** ja jestem na 4 semestrze
   - Asystent (odpowiedz, rozumienie: pamięć szkieletów, 0,0 s):
     > W 4. semestrze (Informatyka, I st.): w planie jest 9 przedmiotów — 405 godz. zajęć i 30 ECTS.
     >  
     > Egzaminy (3):
     > - Bazy danych
     > - Sieci komputerowe I
     > - Sztuczna inteligencja
     >  
     > Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
     - Karty: Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 4
3. **Osoba:** a z czego mam egzamin?
   - Asystent (odpowiedz, rozumienie: model, 4,4 s):
     - _Rozumiem:_ Z których przedmiotów są egzaminy w 4. semestrze Informatyki na studiach stacjonarnych na Wydziale Elektrotechniki i Informatyki?
     > 4. semestr — egzaminem kończą się:
     > - Bazy danych
     > - Sieci komputerowe I
     > - Sztuczna inteligencja
     >  
     > Pozostałe przedmioty kończą się zaliczeniem (forma zaliczenia każdego jest w tabeli poniżej).
     - Karty: Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2024/2025, semestr 4
4. **Osoba:** a kto prowadzi ten trzeci przedmiot?
   - Asystent (odpowiedz, rozumienie: model, 6,3 s):
     - _Rozumiem:_ Kto prowadzi przedmiot Inżynieria oprogramowania na 4. semestrze kierunku Informatyka, I stopień, stacjonarne, WEiI, rocznik 2024/2025?
     > Trzeci na liście to „Inżynieria oprogramowania”.
     >  
     > Przedmiot „Inżynieria oprogramowania” (Informatyka, semestr 4) — według karty przedmiotu KRK:
     > - koordynator: dr inż. Grzegorz Dec, dr inż. Krzysztof Świder
     > - semestr 4: dr inż. Bartosz Jędrzejec , termin konsultacji informacja na stronie KIiA: https://office.kia.prz.edu.pl
     > - semestr 4: prof. dr hab. inż. Mariusz Oszust , termin konsultacji informacja na stronie KIiA: https://office.kia.prz.edu.pl
     > - semestr 4: dr hab. inż. prof. PRz Tomasz Krzeszowski , termin konsultacji informacja na stronie KIiA: https://office.kia.prz.edu.pl
     > - semestr 4: dr inż. Piotr Woźniak , termin konsultacji informacja na stronie KIiA: https://office.kia.prz.edu.pl
     > - semestr 4: dr inż. Joanna Marnik , termin konsultacji informacja na stronie KIiA: https://office.kia.prz.edu.pl
     - Karty: Karta przedmiotu: Inżynieria oprogramowania (Informatyka)
5. **Osoba:** ile zapłacę jak go nie zdam i będę powtarzał?
   - Asystent (odpowiedz, rozumienie: model, 6,0 s):
     - _Rozumiem:_ Ile zapłacę, jeśli nie zdam Inżynierii oprogramowania i będę musiał powtarzać ten przedmiot?
     > Jeśli nie zaliczysz przedmiotu „Inżynieria oprogramowania” i będziesz musiał go powtarzać, opłata wyniesie 1 380 zł. Kwota ta wynika z pomnożenia 60 godzin zajęć (30 godzin wykładu, 15 godzin laboratorium, 15 godzin projektu/seminarium) przez stawkę 23 zł za godzinę. Twój dług ECTS wyniesie 5 punktów, co mieści się w dopuszczalnym limicie 8 ECTS na semestr, więc będziesz mógł kontynuować naukę w kolejnym semestrze z długiem. Wniosek o powtarzanie przedmiotu jest dostępny do pobrania.
     - Karty: Wyliczenie opłaty

Ocena: ☐ asystent zrozumiał, o co chodzi ☐ fakty zgadzają się z kartami (nazwy, osoby, liczby) ☐ brzmienie naturalne, bez powtórzeń i zdań-ogólników ☐ przyciski i podpowiedzi mają sens

### 23. R4-07 — Lotnictwo i kosmonautyka: semestr 7 → korekta 6 → egzaminy → trzeci przedmiot → opłata

Profil USOS: Lotnictwo i kosmonautyka, I st., WBMiL, rocznik 2023/2024.

1. **Osoba:** Jakie mam zajęcia w tym semestrze?
   - Asystent (odpowiedz, rozumienie: pamięć szkieletów, 0,0 s):
     > Lotnictwo i kosmonautyka (I st., stacjonarne, cykl 2023/2024), 7. semestr: w planie jest 12 przedmiotów — 435 godz. zajęć i 30 ECTS.
     >  
     > Egzaminy (2):
     > - Nawigacja 3
     > - Pokładowe systemy sterowania
     >  
     > Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
     - Karty: Program studiów: Lotnictwo i kosmonautyka, pierwszego stopnia, stacjonarne, 2023/2024, semestr 7
2. **Osoba:** ja jestem na 6 semestrze
   - Asystent (odpowiedz, rozumienie: pamięć szkieletów, 0,0 s):
     > W 6. semestrze (Lotnictwo i kosmonautyka, I st.): w planie jest 11 przedmiotów — 375 godz. zajęć i 30 ECTS.
     >  
     > Egzaminy (4):
     > - Język obcy
     > - Konstrukcja i osiągi samolotu 2
     > - Wyposażenie pokładowe
     > - Wyposażenie radiowe
     >  
     > Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
     - Karty: Program studiów: Lotnictwo i kosmonautyka, pierwszego stopnia, stacjonarne, 2023/2024, semestr 6
3. **Osoba:** a z czego mam egzamin?
   - Asystent (odpowiedz, rozumienie: model, 6,8 s):
     - _Rozumiem:_ Z których przedmiotów są egzaminy w 6. semestrze kierunku Lotnictwo i kosmonautyka na studiach stacjonarnych?
     > 6. semestr — egzaminem kończą się:
     > - Język obcy
     > - Konstrukcja i osiągi samolotu 2
     > - Wyposażenie pokładowe
     > - Wyposażenie radiowe
     >  
     > Pozostałe przedmioty kończą się zaliczeniem (forma zaliczenia każdego jest w tabeli poniżej).
     - Karty: Program studiów: Lotnictwo i kosmonautyka, pierwszego stopnia, stacjonarne, 2023/2024, semestr 6
4. **Osoba:** a kto prowadzi ten trzeci przedmiot?
   - Asystent (odpowiedz, rozumienie: model, 6,5 s):
     - _Rozumiem:_ Kto prowadzi przedmiot Konstrukcja i osiągi samolotu 2 na kierunku Lotnictwo i kosmonautyka, I stopień, stacjonarne, WBMiL, 6. semestr?
     > Trzeci na liście to „Konstrukcja i osiągi samolotu 2”.
     >  
     > Przedmiot „Konstrukcja i osiągi samolotu 2” (Lotnictwo i kosmonautyka, semestr 6) — według karty przedmiotu KRK (rocznik 2026/2027):
     > - koordynator: dr inż. Tomasz Lis
     > - semestr 6: dr inż. Tomasz Gałaczyński
     >  
     > Według karty rocznika 2026/2027 — karty rocznika 2023/2024 nie mam, więc osoby mogą być inne; sprawdź ją w KRK (odnośnik przy karcie).
     - Karty: Karta przedmiotu: Konstrukcja i osiągi samolotu 2 (Lotnictwo i kosmonautyka)
5. **Osoba:** ile zapłacę jak go nie zdam i będę powtarzał?
   - Asystent (odpowiedz, rozumienie: model, 5,6 s):
     - _Rozumiem:_ Ile zapłacę za powtarzanie przedmiotu Konstrukcja i osiągi samolotu 2, jeśli go nie zdam?
     > Opłata za powtarzanie przedmiotu „Konstrukcja i osiągi samolotu 2” wynosi 900 zł. Kwota ta wynika z mnożenia liczby godzin zajęć (45 godzin, w tym 30 godzin wykładów i 15 godzin laboratorium) przez stawkę godzinową 20 zł. Wysokość opłaty jest ustalana indywidualnie przez dziekana i nie zależy od punktów ECTS.
     - Karty: Program studiów: Lotnictwo i kosmonautyka, pierwszego stopnia, stacjonarne, 2023/2024; Wyliczenie opłaty

Ocena: ☐ asystent zrozumiał, o co chodzi ☐ fakty zgadzają się z kartami (nazwy, osoby, liczby) ☐ brzmienie naturalne, bez powtórzeń i zdań-ogólników ☐ przyciski i podpowiedzi mają sens

### 24. R5-03 — inna osoba / inny kierunek: Budownictwo — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba:** jakie zajęcia są na budownictwie na 2 semestrze?
   - Asystent (dopytanie, rozumienie: model, 2,1 s):
     - _Rozumiem:_ Jakie zajęcia są na 2. semestrze kierunku Budownictwo?
     > Kierunek „Budownictwo” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Wybierz, o który wariant chodzi:
     - Przyciski: I stopień, stacjonarne · I stopień, niestacjonarne · II stopień, stacjonarne · II stopień, niestacjonarne
2. **Osoba:** [przycisk: I stopień, stacjonarne]
   - Asystent (odpowiedz, rozumienie: przycisk, 0,0 s):
     - _Rozumiem:_ I stopień, stacjonarne
     > Budownictwo (WBIŚiA, I st., stacjonarne), 2. semestr: w planie jest 8 przedmiotów — 410 godz. zajęć i 30 ECTS.
     >  
     > Egzaminy (4):
     > - Fizyka
     > - Geodezja
     > - Matematyka
     > - Mechanika teoretyczna
     >  
     > Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
     - Karty: Program studiów: Budownictwo, pierwszego stopnia, stacjonarne, 2025/2026, semestr 2
3. **Osoba:** a na 3 semestrze?
   - Asystent (odpowiedz, rozumienie: model, 5,8 s):
     - _Rozumiem:_ Jakie zajęcia są na 3. semestrze kierunku Budownictwo na studiach stacjonarnych?
     > Na 3. semestrze tego kierunku (Budownictwo, I st.): w planie jest 6 przedmiotów — 390 godz. zajęć i 30 ECTS.
     >  
     > Egzaminy (1):
     > - Wytrzymałość materiałów
     >  
     > Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
     - Karty: Program studiów: Budownictwo, pierwszego stopnia, stacjonarne, 2025/2026, semestr 3

Ocena: ☐ asystent zrozumiał, o co chodzi ☐ fakty zgadzają się z kartami (nazwy, osoby, liczby) ☐ brzmienie naturalne, bez powtórzeń i zdań-ogólników ☐ przyciski i podpowiedzi mają sens

### 25. R5-10 — inna osoba / inny kierunek: Technologia chemiczna — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba:** Jakie zajęcia ma w tym semestrze mój chłopak na technologii chemicznej?
   - Asystent (dopytanie, rozumienie: model, 2,4 s):
     - _Rozumiem:_ Jakie zajęcia ma chłopak na kierunku Technologia chemiczna w tym semestrze?
     > Kierunek „Technologia chemiczna” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Wybierz, o który wariant chodzi:
     - Przyciski: I stopień, stacjonarne · II stopień, stacjonarne · II stopień, niestacjonarne
2. **Osoba:** [przycisk: II stopień, stacjonarne]
   - Asystent (odpowiedz, rozumienie: przycisk, 0,0 s):
     - _Rozumiem:_ II stopień, stacjonarne
     > Technologia chemiczna (WCh, II st., stacjonarne), 1. semestr: Twój chłopak ma 15 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 5. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan.
     >  
     > Egzaminy (2):
     > - Kataliza
     > - Reaktory chemiczne
     >  
     > Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
     - Karty: Program studiów: Technologia chemiczna, drugiego stopnia, stacjonarne, 2025/2026, semestr 1
     - Przyciski: Analiza chemiczna w przemyśle i środowisku · Inżynieria materiałów polimerowych · Inżynieria produktu i procesów proekologicznych · Technologia organiczna i tworzywa sztuczne · Technologia produktów leczniczych
3. **Osoba:** [przycisk: 2. semestr tego kierunku]
   - Asystent (odpowiedz, rozumienie: przycisk, 0,0 s):
     - _Rozumiem:_ 2. semestr tego kierunku
     > Na 2. semestrze tego kierunku (Technologia chemiczna, II st.): u Twój chłopak na tym semestrze wszystkie przedmioty zależą od specjalności. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan.
     >  
     > Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
     - Karty: Program studiów: Technologia chemiczna, drugiego stopnia, stacjonarne, 2025/2026, semestr 2
     - Przyciski: Analiza chemiczna w przemyśle i środowisku · Inżynieria materiałów polimerowych · Inżynieria produktu i procesów proekologicznych · Technologia organiczna i tworzywa sztuczne · Technologia produktów leczniczych
4. **Osoba:** a na 3 semestrze?
   - Asystent (odpowiedz, rozumienie: model, 5,8 s):
     - _Rozumiem:_ Jakie zajęcia są na 3. semestrze kierunku Technologia chemiczna na studiach stacjonarnych II stopnia na Wydziale Chemicznym?
     > W 3. semestrze (Technologia chemiczna, II st.): Twój chłopak ma 3 przedmioty wspólne dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 5. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan.
     >  
     > Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
     - Karty: Program studiów: Technologia chemiczna, drugiego stopnia, stacjonarne, 2025/2026, semestr 3
     - Przyciski: Analiza chemiczna w przemyśle i środowisku · Inżynieria materiałów polimerowych · Inżynieria produktu i procesów proekologicznych · Technologia organiczna i tworzywa sztuczne · Technologia produktów leczniczych

Ocena: ☐ asystent zrozumiał, o co chodzi ☐ fakty zgadzają się z kartami (nazwy, osoby, liczby) ☐ brzmienie naturalne, bez powtórzeń i zdań-ogólników ☐ przyciski i podpowiedzi mają sens

### 26. R5-19 — inna osoba / inny kierunek: Inżynieria materiałowa — dopytanie i wybór

Profil USOS: Inżynieria i analiza danych, II st., WMiFS, rocznik 2025/2026.

1. **Osoba:** Jakie zajęcia ma w tym semestrze współlokator z inżynierii materiałowej?
   - Asystent (dopytanie, rozumienie: model, 2,4 s):
     - _Rozumiem:_ Jakie zajęcia ma współlokator na kierunku Inżynieria materiałowa w tym semestrze?
     > Kierunek „Inżynieria materiałowa” ma studia pierwszego stopnia i drugiego stopnia, a plan zajęć zależy od wariantu. Wybierz, o który wariant chodzi:
     - Przyciski: I stopień, stacjonarne · II stopień, stacjonarne · II stopień, niestacjonarne
2. **Osoba:** [przycisk: I stopień, stacjonarne]
   - Asystent (odpowiedz, rozumienie: przycisk, 0,0 s):
     - _Rozumiem:_ I stopień, stacjonarne
     > Inżynieria materiałowa (WBMiL, I st., stacjonarne), 1. semestr: Twój współlokator ma 9 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 2. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan.
     >  
     > Egzaminy (2):
     > - Chemia
     > - Fizyka 1
     >  
     > Pytanie nie podaje rocznika — to plan cyklu 2025/2026; dla innego rocznika może się różnić.
     - Karty: Program studiów: Inżynieria materiałowa, pierwszego stopnia, stacjonarne, 2025/2026, semestr 1
     - Przyciski: Materiały specjalne · Technologie materiałowe
3. **Osoba:** [przycisk: 5. semestr]
   - Asystent (odpowiedz, rozumienie: przycisk, 0,0 s):
     - _Rozumiem:_ 5. semestr
     > Na 5. semestrze tego kierunku (Inżynieria materiałowa, I st.): Twój współlokator ma 6 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 2. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan.
     >  
     > Egzaminy (2):
     > - Materiały ceramiczne
     > - Obróbka cieplna i cieplno-chemiczna
     >  
     > Pytanie nie podaje rocznika — to plan cyklu 2024/2025; dla innego rocznika może się różnić.
     - Karty: Program studiów: Inżynieria materiałowa, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5
     - Przyciski: Materiały specjalne · Technologie materiałowe
4. **Osoba:** a na 6 semestrze?
   - Asystent (odpowiedz, rozumienie: model, 6,2 s):
     - _Rozumiem:_ Jakie zajęcia są na 6. semestrze kierunku Inżynieria materiałowa na studiach stacjonarnych I stopnia na Wydziale Budowy Maszyn i Lotnictwa?
     > W 6. semestrze (Inżynieria materiałowa, I st.): Twój współlokator ma 3 przedmioty wspólne dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 2. Wybierz specjalność przyciskiem poniżej, a pokażę jej pełny plan.
     >  
     > Egzaminy (2):
     > - Język obcy
     > - Metody analizy składu chemicznego i fazowego
     >  
     > Pytanie nie podaje rocznika — to plan cyklu 2024/2025; dla innego rocznika może się różnić.
     - Karty: Program studiów: Inżynieria materiałowa, pierwszego stopnia, stacjonarne, 2024/2025, semestr 6
     - Przyciski: Materiały specjalne · Technologie materiałowe

Ocena: ☐ asystent zrozumiał, o co chodzi ☐ fakty zgadzają się z kartami (nazwy, osoby, liczby) ☐ brzmienie naturalne, bez powtórzeń i zdań-ogólników ☐ przyciski i podpowiedzi mają sens

### 27. R6-04 — Zarządzanie: lista semestru bez specjalności → wybór specjalności

Profil USOS: Zarządzanie, I st., WZ, rocznik 2024/2025.

1. **Osoba:** Jakie mam zajęcia w tym semestrze?
   - Asystent (odpowiedz, rozumienie: pamięć szkieletów, 0,0 s):
     > Zarządzanie (I st., stacjonarne, cykl 2024/2025), 5. semestr: 7 przedmiotów wspólnych dla wszystkich specjalności (w tabeli poniżej). Reszta zależy od specjalności — kierunek ma ich 5. Wybierz specjalność przyciskiem poniżej albo ustaw ją na stałe w „Twoje studia”.
     >  
     > Egzaminy (2):
     > - Analiza ekonomiczno-finansowa
     > - Język obcy
     - Karty: Program studiów: Zarządzanie, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5
     - Przyciski: E-commerce i handel międzynarodowy · Kierownik projektu · Nowoczesny marketing · Zarządzanie finansami · Zrównoważone zarządzanie organizacją
2. **Osoba:** [przycisk: E-commerce i handel międzynarodowy]
   - Asystent (odpowiedz, rozumienie: przycisk, 0,0 s):
     - _Rozumiem:_ E-commerce i handel międzynarodowy
     > 5. semestr: w planie jest 12 przedmiotów — 405 godz. zajęć i 30 ECTS.
     >  
     > Egzaminy (3):
     > - Analiza danych w e-commerce i handlu międzynarodowym
     > - Analiza ekonomiczno-finansowa
     > - Język obcy
     >  
     > Pełna lista z godzinami, ECTS i formą zaliczenia jest w tabeli poniżej.
     - Karty: Program studiów: Zarządzanie, pierwszego stopnia, stacjonarne, 2024/2025, semestr 5

Ocena: ☐ asystent zrozumiał, o co chodzi ☐ fakty zgadzają się z kartami (nazwy, osoby, liczby) ☐ brzmienie naturalne, bez powtórzeń i zdań-ogólników ☐ przyciski i podpowiedzi mają sens

### 28. R7-03 — Technologia chemiczna: „Jak zaliczyć chemię?” — kilka przedmiotów

Profil USOS: Technologia chemiczna, I st., WCh, rocznik 2025/2026.

1. **Osoba:** Jak zaliczyć chemię?
   - Asystent (dopytanie, rozumienie: model, 3,2 s):
     - _Rozumiem:_ Jak zaliczyć przedmiot Chemię na kierunku Technologia chemiczna, I stopień, stacjonarne, Wydział Chemiczny, rocznik 2025/2026?
     > Na kierunku „Technologia chemiczna” do pytania pasuje kilka przedmiotów: „Chemia analityczna”, „Chemia fizyczna”, „Chemia organiczna”, „Chemia i technologia polimerów”, „Chemia ogólna i nieorganiczna”. O który chodzi?
     - Przyciski: Chemia analityczna (sem. 3) · Chemia fizyczna (sem. 3) · Chemia organiczna (sem. 3) · Chemia i technologia polimerów (sem. 6) · Chemia ogólna i nieorganiczna (sem. 1)
2. **Osoba:** [przycisk: Chemia analityczna (sem. 3)]
   - Asystent (odpowiedz, rozumienie: przycisk, 7,5 s):
     - _Rozumiem:_ Chemia analityczna (sem. 3)
     > Podczas egzaminu z Chemii analitycznej na 3. semestrze studiów stacjonarnych pierwszego stopnia na kierunku Technologia chemiczna (cykl 2025/2026) student nie ma możliwości korzystania z materiałów pomocniczych. Ocena końcowa jest obliczana na podstawie wzoru: OK = 0,4 wOW + 0,4 wOL + 0,2 wOC, gdzie OW, OC i OL to pozytywne oceny z wykładu, ćwiczeń i laboratorium, a w to współczynnik zależny od terminu zaliczenia (w = 1,0 dla pierwszego terminu, w = 0,9 dla drugiego, w = 0,8 dla trzeciego). Ocena jest zaokrąglana zgodnie z WKZJK.
     - Karty: Karta przedmiotu: Chemia analityczna (Technologia chemiczna)

Ocena: ☐ asystent zrozumiał, o co chodzi ☐ fakty zgadzają się z kartami (nazwy, osoby, liczby) ☐ brzmienie naturalne, bez powtórzeń i zdań-ogólników ☐ przyciski i podpowiedzi mają sens

### 29. R8-03 — opłata: bazy danych → algorytmy

Profil USOS: Informatyka, I st., WEiI, rocznik 2024/2025.

1. **Osoba:** Ile zapłacę za powtarzanie baz danych?
   - Asystent (odpowiedz, rozumienie: model, 6,0 s):
     - _Rozumiem:_ Ile wynosi opłata za powtarzanie przedmiotu Bazy danych na studiach stacjonarnych I stopnia na Wydziale Elektrotechniki i Informatyki, rocznik 2024/2025?
     > Opłata za powtarzanie zajęć:
     > - „Bazy danych” (semestr 4): 60 godz. (wykład 30, laboratorium 15, projekt/seminarium 15) × 23 zł = 1380 zł
     >  
     > Zasada: liczba godzin powtarzanych zajęć × stawka godzinowa [1]. Stawka dla cyklu 2024/2025: 23 zł za godzinę [3]. Wysokość indywidualnej opłaty określa dziekan [2]; opłata nie zależy od punktów ECTS.
     - Karty: Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2024/2025; Wyliczenie opłaty
2. **Osoba:** a za algorytmy i struktury danych?
   - Asystent (odpowiedz, rozumienie: model, 4,8 s):
     - _Rozumiem:_ Ile zapłacę za powtarzanie przedmiotu Algorytmy i struktury danych?
     > Opłata za powtarzanie przedmiotu „Algorytmy i struktury danych” wynosi 1380 zł. Kwota ta wynika z pomnożenia liczby godzin zajęć (60 godzin, w tym 30 godzin wykładu, 15 godzin ćwiczeń i 15 godzin laboratorium) przez stawkę godzinową 23 zł. Opłata jest ustalana indywidualnie przez dziekana i nie zależy od punktów ECTS.
     - Karty: Program studiów: Informatyka, pierwszego stopnia, stacjonarne, 2024/2025; Wyliczenie opłaty

Ocena: ☐ asystent zrozumiał, o co chodzi ☐ fakty zgadzają się z kartami (nazwy, osoby, liczby) ☐ brzmienie naturalne, bez powtórzeń i zdań-ogólników ☐ przyciski i podpowiedzi mają sens

### 30. R8-08 — praktyki → godziny w programie

Profil USOS: Budownictwo, I st., WBIŚiA, rocznik 2024/2025.

1. **Osoba:** Ile godzin praktyki zawodowej jest na moim kierunku?
   - Asystent (odpowiedz, rozumienie: model, 6,7 s):
     - _Rozumiem:_ Ile godzin praktyki zawodowej jest w programie studiów na kierunku Budownictwo, I stopień, stacjonarne, WBIŚiA, rocznik 2024/2025?
     > Na kierunku Budownictwo, I stopień, stacjonarne, WBIŚiA, rocznik 2024/2025, program studiów przewiduje 7 semestrów, 211 ECTS i 2505 godzin zajęć. Tytuł zawodowy uzyskiwany po ukończeniu to inżynier. Szczegóły programu, w tym liczba godzin praktyki zawodowej, są dostępne w tabeli „Program studiów”. Dokładna liczba godzin praktyki zawodowej nie jest podana w dostępnych danych, ale można ją znaleźć w szczegółowym programie studiów.
     - Karty: Program studiów: Budownictwo, pierwszego stopnia, stacjonarne, 2024/2025
2. **Osoba:** a w którym semestrze?
   - Asystent (odpowiedz, rozumienie: model, 4,5 s):
     - _Rozumiem:_ W którym semestrze są praktyki zawodowe na kierunku Budownictwo?
     > Budownictwo (WBIŚiA, I st., stacjonarne, cykl 2024/2025): 7 semestrów, 211 ECTS, 2505 godzin zajęć, tytuł zawodowy: inżynier. Szczegóły programu są w tabeli „Program studiów” poniżej.
     - Karty: Program studiów: Budownictwo, pierwszego stopnia, stacjonarne, 2024/2025

Ocena: ☐ asystent zrozumiał, o co chodzi ☐ fakty zgadzają się z kartami (nazwy, osoby, liczby) ☐ brzmienie naturalne, bez powtórzeń i zdań-ogólników ☐ przyciski i podpowiedzi mają sens

