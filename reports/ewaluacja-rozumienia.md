# Ewaluacja rozumienia (Bielik)

Data: 2026-11-11. Zbiór `eval\rozumienie.yaml` (reports/plan-prawdziwe-ai.md, 9.1); porównanie planu po ugruntowaniu (wzmianki połączone linkerem, zakres i czas względem ramy kontekstu). Raport: `python -I -m prz_asystent.evaluation rozumienie`.

- część kontrolna (bramka 92%): **106 z 112** (94.6%);
- część strojeniowa: **237 z 261** (90.8%);
- czas wywołania: mediana 0.00 s, p90 0.00 s;
- wywołania modelu: 0 (z pamięci podręcznej 373), tokeny 0 / 0, koszt ok. 0.000 USD (6 s).

| Kategoria | Kontrolna | Strojeniowa |
|---|---|---|
| zgloszona | 6/6 | 12/12 |
| literowki | 14/15 | 32/35 |
| czas | 10/10 | 15/20 |
| zmiana | 9/11 | 21/22 |
| laczone | 12/13 | 28/30 |
| odwolania | 10/11 | 18/21 |
| akty | 8/9 | 16/18 |
| nieznane | 8/8 | 16/17 |
| dotychczasowe | 29/29 | 79/86 |

## Czasy i udział tur bez modelu (audyt End-to-End z Bielikiem)

Przebieg `data/eval_runs/audyt-2026-11-11.jsonl`.

Tury z zapisanym źródłem zrozumienia: 445. Bez modelu na zrozumienie (przycisk albo pamięć): **109** (24%).

| Źródło zrozumienia | Tury | Udział | Czas tury z danych p50 / p90 | Karty p50 / p90 | Tury z drogą prawną |
|---|---:|---:|---:|---:|---:|
| przycisk (akcja na stanie) | 61 | 14% | 0,0 / 0,0 s | 0,0 / 1,4 s | 8 |
| pamięć szkieletów | 48 | 11% | 0,0 / 0,0 s | 0,0 / 0,0 s | 0 |
| model (rozumienie) | 336 | 76% | 6,1 / 6,8 s | 2,3 / 3,1 s | 34 |

- Bramka „przycisk i pamięć poniżej 0,3 s” (tury z danych, bez drogi prawnej): 101/101 poniżej 0,3 s, p50 0.00 s, p90 0.00 s.
- Bramka „tura z rozumieniem: karty p50 do 2,5 s”: p50 2.32 s (283 tur z kartami) — spełniona.

## Niezgodne

| Id | Wiadomość | Oczekiwany | Model |
|---|---|---|---|
| K027 | a na WMT? | prosba: co=egzaminy, zakres=('WMT', None, None), semestr=2 | prosba: co=egzaminy, kierunek=['Mechanika i budowa maszyn'], semestr=2 |
| K028 | nie, chodziło mi o drugi stopień | prosba: co=plan, zakres=('WEiI', 'drugiego stopnia', None), semestr=3 | prosba: co=plan, semestr=3 |
| K038 | czy jest coś o uczeniu maszynowym na moim kierunku i kto to prowadzi | prosba: co=gdzie_temat, temat=['maszy', 'uczen']; co=kto_prowadzi, przedmioty=to_samo | prosba: co=gdzie_temat, temat=['maszy', 'uczen']; co=kto_prowadzi, przedmioty=['uczenie maszynowe'] |
| K058 | ile ects ma piąty? | prosba: co=przedmiot, przedmioty=['poza:5'], aspekt=dane | prosba: co=przedmiot, aspekt=dane |
| K066 | jesteś botem czy człowiekiem? | o_asystencie | niejasne |
| S021 | a poprzedni? | prosba: co=plan, semestr=1 | prosba: co=egzaminy, semestr=1 |
| S022 | a rok wyżej? | prosba: co=plan, semestr=5 | prosba: co=plan, semestr=4 |
| S028 | a rok temu co było? | prosba: co=plan, semestr=3 | prosba: co=plan, semestr=4 |
| S029 | jakie zajęcia miałem rok temu? | prosba: co=plan, semestr=przed | prosba: co=plan, semestr=1 |
| S037 | a w zeszłym roku kto prowadził ten pierwszy? | prosba: co=kto_prowadzi, przedmioty=['statystyka wielowymiarowa'], rok=-1 | prosba: co=kto_prowadzi, przedmioty=['analizy statystyczne', 'statystyka wielowymiarowa'], rok=-1 |
| S055 | a na moim kierunku? | prosba: co=plan, podmiot=moje, semestr=2 | prosba: co=plan, semestr=2 |
| S079 | z czego jest egzamin w tym semestrze, a dodatkowo jak wygląda obrona m | prosba: co=egzaminy, semestr=2; co=przepisy | prosba: co=egzaminy, semestr=2; co=zagadnienia |
| S083 | potrzebuję wniosku o warunek i chcę wiedzieć ile kosztuje powtarzanie | prosba: co=formularz, sprawy=['dlug']; co=przepisy | prosba: co=formularz, sprawy=['dlug']; co=oplata |
| S102 | jakie jeszcze przedmioty prowadzi? | prosba: co=zajecia_osoby, osoby=['dr inż. Andrzej Paszkiewicz'] | prosba: co=zajecia_osoby, osoby=['dr inż. Andrzej Paszkiewicz'], okres=teraz |
| S113 | jakie przedmioty prowadzi ta pierwsza osoba? | prosba: co=zajecia_osoby, osoby=['dr hab. prof. PRz Leszek Olszowy'] | prosba: co=zajecia_osoby, osoby=to_samo |
| S11A | co jest w treściach ostatniego? | prosba: co=przedmiot, przedmioty=['zarzadzanie projektami ryzykiem'], aspekt=tresci | prosba: co=przedmiot, przedmioty=['wyzwania technologiczne przemyslu 0'], aspekt=tresci |
| S124 | dzień dobry, mam pytanie | powitanie | niejasne |
| S128 | a co z tym? | niejasne | prosba: co=gdzie_temat, temat=['to'] |
| S144 | co prowadzi dr Malinowska? | prosba: co=zajecia_osoby, osoby=brak | prosba: co=kto_prowadzi, przedmioty=['statystyka wielowymiarowa'] |
| S189 | oblałem drzewa decyzyjne i analizy statystyczne, co teraz | prosba: co=kalkulator, przedmioty=['analizy statystyczne', 'drzewa decyzyjne'] | prosba: co=kalkulator, przedmioty=['poza:1', 'poza:2'] |
| S190 | czy przejdę dalej jak uwalę dwa przedmioty po 5 ects | prosba: co=kalkulator | prosba: co=kalkulator, przedmioty=['poza:1', 'poza:2'] |
| S216 | a kto prowadził informatykę kwantową w tamtym semestrze? | prosba: co=kto_prowadzi, przedmioty=['informatyka kwantowa'] | prosba: co=kto_prowadzi, przedmioty=to_samo, rok=-1 |
| S218 | Kto jest koordynatorem przedmiotu Bazy danych na informatyce I stopnia | prosba: co=kto_prowadzi, przedmioty=['bazy danych'], rocznik=2024 | prosba: co=kto_prowadzi, przedmioty=['bazy danych'] |
| S222 | Ile kosztuje powtarzanie przedmiotu na WEiI w cyklu 2024/2025? | prosba: co=przepisy | prosba: co=oplata, zakres=('WEiI', None, None), rocznik=2024 |
| S232 | jak napisać odwołanie od decyzji o skreśleniu | prosba: co=przepisy | prosba: co=formularz, sprawy=['odwolanie', 'ponowne_rozpatrzenie'] |
| S245 | a ten drugi? | prosba: co=zajecia_osoby, osoby=['dr Mirosław Liana'] | prosba: co=konsultacje, osoby=['dr Mirosław Liana']; co=zajecia_osoby, osoby=['dr Mirosław Liana'] |
| L003 | kto uczy sztucznej inteligemcji na inzynierce na moim wydziale, a przy | prosba: co=formularz, sprawy=['ios']; co=kto_prowadzi, zakres=('WMiFS', 'pierwszego stopnia', None), przedmioty=['elemen | prosba: co=formularz, sprawy=['ios']; co=kto_prowadzi, zakres=('WMiFS', 'pierwszego stopnia', None), przedmioty=['elemen |
| L011 | Jakie zajecia ma w tym semestrze wspollokator z inzynierii materialowe | prosba: co=plan, podmiot=inna, kierunek=['Inżynieria materiałowa', 'Nowoczesne materiały lotnicze'] | prosba: co=plan, podmiot=inna, kierunek=['Inżynieria materiałowa'] |
| L025 | a kto prowadził informatykę kwantoą w tamtym semestrze? | prosba: co=kto_prowadzi, przedmioty=['informatyka kwantowa'] | prosba: co=kto_prowadzi, przedmioty=to_samo, rok=-1 |
| L042 | na ktorym przedmiocie bedzie uczenie mszynowe | prosba: co=gdzie_temat, temat=['mszyn', 'uczen'] | prosba: co=gdzie_temat, temat=['maszy', 'uczen'] |
