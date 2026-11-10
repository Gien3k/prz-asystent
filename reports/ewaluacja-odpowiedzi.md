# Ewaluacja: odpowiedzi

Zbiór: `eval\pytania.yaml`, część: wszystkie, data: 2026-11-10. Raport generuje `python -m prz_asystent.evaluation run`.

| Kategoria | Pytań | Właściwy przepis w top 10 | MRR@10 | Top 10 obowiązuje w dniu pytania | Trafne cytaty | Trafne cytaty (ten sam paragraf) | Zacytowane wymagane przepisy | Fragmenty kluczowe w odpowiedzi | Właściwe zachowanie | Cytaty we właściwej wersji | Czas [s] |
|---|---|---|---|---|---|---|---|---|---|---|---|
| bez_odpowiedzi | 6 | — | — | 100% | — | — | — | — | 100% | — | 2.2 |
| czasowa | 14 | 100% | 0.90 | 93% | 82% | 93% | 100% | 100% | 100% | 100% | 3.3 |
| potoczna | 20 | 92% | 0.75 | 100% | 58% | 85% | 90% | 88% | 95% | 100% | 3.0 |
| prosta | 75 | 95% | 0.87 | 99% | 73% | 86% | 92% | 93% | 99% | 100% | 3.1 |
| rocznik | 7 | 100% | 0.92 | 100% | 100% | 100% | 100% | 100% | 100% | 100% | 3.8 |
| wieloprzepisowa | 20 | 85% | 0.83 | 100% | 68% | 85% | 70% | 92% | 100% | 100% | 3.8 |
| **razem** | 142 | 94% | 0.85 | 99% | 72% | 87% | 90% | 93% | 99% | 100% | 3.2 |

Czas odpowiedzi: 95% pytań w ciągu 5.7 s, najdłużej 23.8 s (odpowiedzi z pamięci podręcznej modelu liczą się jako natychmiastowe).

Pytania, dla których żaden wzorcowy przepis nie trafił do top 10:

- P004: Co się dzieje, jeśli student nie zda części egzaminu lub nie przystąpi do niej w wyznaczonym terminie?
- P027: Jakie są zasady ustalania wysokości opłat za studia na Politechnice Rzeszowskiej?
- P029: Jak oblicza się wysokość opłat za powtarzanie przedmiotów na studiach?
- K006: Jakie są kryteria dochodowe, aby dostać socjal?
- X004: Czy zmieni się sposób wydawania dyplomu doktorskiego?
- A011: Mój dochód na osobę w rodzinie to 1800 zł. Ile wyniesie moje stypendium socjalne?
