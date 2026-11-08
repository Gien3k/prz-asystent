# Ewaluacja: bm25-naiwny

Zbiór: `eval\pytania.yaml`, część: wszystkie, data: 2026-10-27. Raport generuje `python -m prz_asystent.evaluation run`.

| Kategoria | Pytań | Właściwy przepis w top 10 | MRR@10 | Top 10 obowiązuje w dniu pytania | Trafne cytaty | Zacytowane wymagane przepisy | Fragmenty kluczowe w odpowiedzi | Właściwe zachowanie | Cytaty we właściwej wersji | Czas [s] |
|---|---|---|---|---|---|---|---|---|---|---|
| bez_odpowiedzi | 12 | — | — | 100% | — | — | — | 0% | 100% | 0.0 |
| czasowa | 9 | 67% | 0.67 | 33% | 22% | 67% | 44% | 100% | 67% | 0.0 |
| potoczna | 9 | 22% | 0.22 | 100% | 7% | 22% | 22% | 100% | 100% | 0.0 |
| prosta | 35 | 80% | 0.65 | 100% | 25% | 74% | 66% | 100% | 100% | 0.0 |
| rocznik | 7 | 0% | 0.00 | 86% | 0% | 0% | 0% | 86% | 100% | 0.0 |
| wieloprzepisowa | 18 | 64% | 0.56 | 100% | 28% | 42% | 39% | 100% | 100% | 0.0 |
| **razem** | 90 | 62% | 0.53 | 92% | 21% | 54% | 47% | 86% | 97% | 0.0 |

Pytania, dla których żaden wzorcowy przepis nie trafił do top 10:

- P002: Co się dzieje, gdy podejrzewa się studenta o plagiat?
- P018: Jakie osiągnięcia sportowe są uznawane za kwalifikujące do świadczeń?
- P024: Jaka jest misja Uczelni według statutu?
- P027: Jakie są zasady ustalania wysokości opłat za studia na Politechnice Rzeszowskiej?
- P028: Jakie opłaty pobiera uczelnia od studentów?
- P029: Jak oblicza się wysokość opłat za powtarzanie przedmiotów na studiach?
- P031: Jak składa się komisja dyscyplinarna i kto wchodzi w jej skład?
- C021: Jakie wymagania musi spełniać kandydat na rektora Politechniki Rzeszowskiej?
- C022: Jakie wymagania musi spełniać kandydat na rektora Politechniki Rzeszowskiej?
- W006: Co powinien zrobić student, jeśli nauczyciel akademicki nie ogłosi wyników zaliczenia lub egzaminu w wyznaczonym terminie?
- K001: Jakie warunki muszę spełnić, żeby dostać stypendium socjalne, jeśli mieszkam w DS-ie?
- K002: Kto może dostać stypendium rektorskie na pierwszym roku studiów?
- K005: Jak wygląda komis i kto w nim zasiada?
- K006: Jakie są kryteria dochodowe, aby dostać socjal?
- K007: Czy muszę coś złożyć, żeby potwierdzić, że nie mieszkam w akademiku?
- R002: Ile wynosi opłata za semestr niestacjonarnych studiów pierwszego stopnia na budownictwie? Zaczynam studia w tym roku.
- R003: Studiuję zaocznie budownictwo pierwszego stopnia od 2024 roku. Ile płacę za semestr?
- R004: Ile kosztuje semestr niestacjonarnego budownictwa pierwszego stopnia dla osób, które zaczęły studia w 2023 roku?
- R005: Ile kosztuje semestr zaocznych studiów drugiego stopnia z elektrotechniki dla rocznika 2026/2027?
- R006: Od 2025 roku studiuję niestacjonarnie budownictwo na studiach magisterskich. Ile płacę za semestr?
- R007: Zacząłem studia w 2018 roku i nadal studiuję. Według jakiego programu kontynuuję studia?
- X001: Od kiedy obowiązują zmiany w regulaminie studiów, które Senat przyjął w kwietniu 2026 roku?
- X004: Czy zmieni się sposób wydawania dyplomu doktorskiego?
- C101: Jaką średnią trzeba było mieć na dyplom z wyróżnieniem w 2020 roku?
- K101: Czy po pierwszym roku mogę iść na dziekankę bez podawania powodu?
- K102: Biorę dziekankę na cały semestr. Czy mogę dalej mieszkać w akademiku?
