# Ewaluacja: odpowiedzi

Zbiór: `eval\pytania.yaml`, część: wszystkie, data: 2026-11-08. Raport generuje `python -m prz_asystent.evaluation run`.

| Kategoria | Pytań | Właściwy przepis w top 10 | MRR@10 | Top 10 obowiązuje w dniu pytania | Trafne cytaty | Trafne cytaty (ten sam paragraf) | Zacytowane wymagane przepisy | Fragmenty kluczowe w odpowiedzi | Właściwe zachowanie | Cytaty we właściwej wersji | Czas [s] |
|---|---|---|---|---|---|---|---|---|---|---|---|
| bez_odpowiedzi | 8 | — | — | 100% | — | — | — | — | 100% | — | 0.6 |
| czasowa | 14 | 100% | 0.90 | 100% | 82% | 93% | 100% | 100% | 100% | 100% | 1.3 |
| potoczna | 15 | 87% | 0.72 | 100% | 35% | 71% | 73% | 80% | 100% | 100% | 0.8 |
| prosta | 64 | 97% | 0.88 | 98% | 60% | 73% | 94% | 89% | 100% | 100% | 0.8 |
| rocznik | 7 | 100% | 0.92 | 100% | 92% | 92% | 100% | 100% | 100% | 100% | 0.8 |
| wieloprzepisowa | 19 | 87% | 0.81 | 100% | 63% | 77% | 71% | 89% | 100% | 100% | 0.8 |
| **razem** | 127 | 94% | 0.85 | 99% | 62% | 77% | 89% | 90% | 100% | 100% | 0.9 |

Czas odpowiedzi: 95% pytań w ciągu 1.4 s, najdłużej 18.3 s (odpowiedzi z pamięci podręcznej modelu liczą się jako natychmiastowe).

Pytania, dla których żaden wzorcowy przepis nie trafił do top 10:

- P027: Jakie są zasady ustalania wysokości opłat za studia na Politechnice Rzeszowskiej?
- P029: Jak oblicza się wysokość opłat za powtarzanie przedmiotów na studiach?
- K001: Jakie warunki muszę spełnić, żeby dostać stypendium socjalne, jeśli mieszkam w DS-ie?
- K006: Jakie są kryteria dochodowe, aby dostać socjal?
- X004: Czy zmieni się sposób wydawania dyplomu doktorskiego?
