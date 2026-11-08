# Ewaluacja: wyszukiwanie

Zbiór: `eval\pytania.yaml`, część: wszystkie, data: 2026-11-08. Raport generuje `python -m prz_asystent.evaluation run`.

| Kategoria | Pytań | Właściwy przepis w top 10 | MRR@10 | Top 10 obowiązuje w dniu pytania | Trafne cytaty | Trafne cytaty (ten sam paragraf) | Zacytowane wymagane przepisy | Fragmenty kluczowe w odpowiedzi | Właściwe zachowanie | Cytaty we właściwej wersji | Czas [s] |
|---|---|---|---|---|---|---|---|---|---|---|---|
| bez_odpowiedzi | 8 | — | — | 100% | — | — | — | — | 0% | 100% | 0.4 |
| czasowa | 14 | 100% | 0.93 | 100% | 45% | 67% | 100% | 100% | 100% | 100% | 0.2 |
| potoczna | 15 | 93% | 0.75 | 100% | 31% | 51% | 80% | 87% | 100% | 100% | 0.3 |
| prosta | 64 | 98% | 0.89 | 100% | 35% | 49% | 97% | 98% | 100% | 100% | 0.3 |
| rocznik | 7 | 100% | 0.92 | 100% | 33% | 39% | 100% | 100% | 100% | 100% | 0.4 |
| wieloprzepisowa | 19 | 84% | 0.83 | 100% | 49% | 68% | 63% | 76% | 100% | 100% | 0.3 |
| **razem** | 127 | 96% | 0.87 | 100% | 38% | 54% | 90% | 94% | 94% | 100% | 0.3 |

Czas odpowiedzi: 95% pytań w ciągu 0.5 s, najdłużej 1.0 s (odpowiedzi z pamięci podręcznej modelu liczą się jako natychmiastowe).

Pytania, dla których żaden wzorcowy przepis nie trafił do top 10:

- P027: Jakie są zasady ustalania wysokości opłat za studia na Politechnice Rzeszowskiej?
- X004: Czy zmieni się sposób wydawania dyplomu doktorskiego?
- K102: Biorę dziekankę na cały semestr. Czy mogę dalej mieszkać w akademiku?
