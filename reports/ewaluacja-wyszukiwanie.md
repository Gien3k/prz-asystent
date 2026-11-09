# Ewaluacja: wyszukiwanie

Zbiór: `eval\pytania.yaml`, część: wszystkie, data: 2026-11-09. Raport generuje `python -m prz_asystent.evaluation run`.

| Kategoria | Pytań | Właściwy przepis w top 10 | MRR@10 | Top 10 obowiązuje w dniu pytania | Trafne cytaty | Trafne cytaty (ten sam paragraf) | Zacytowane wymagane przepisy | Fragmenty kluczowe w odpowiedzi | Właściwe zachowanie | Cytaty we właściwej wersji | Czas [s] |
|---|---|---|---|---|---|---|---|---|---|---|---|
| bez_odpowiedzi | 6 | — | — | 100% | — | — | — | — | 0% | 100% | 0.4 |
| czasowa | 14 | 100% | 0.93 | 100% | 45% | 69% | 100% | 100% | 100% | 100% | 0.2 |
| potoczna | 20 | 92% | 0.76 | 100% | 32% | 48% | 82% | 90% | 100% | 100% | 0.3 |
| prosta | 75 | 97% | 0.87 | 100% | 35% | 47% | 96% | 97% | 100% | 100% | 0.3 |
| rocznik | 7 | 100% | 0.92 | 100% | 33% | 39% | 100% | 100% | 100% | 100% | 0.4 |
| wieloprzepisowa | 20 | 85% | 0.84 | 100% | 50% | 73% | 65% | 78% | 100% | 100% | 0.3 |
| **razem** | 142 | 95% | 0.86 | 100% | 38% | 53% | 90% | 94% | 96% | 100% | 0.3 |

Czas odpowiedzi: 95% pytań w ciągu 0.4 s, najdłużej 0.7 s (odpowiedzi z pamięci podręcznej modelu liczą się jako natychmiastowe).

Pytania, dla których żaden wzorcowy przepis nie trafił do top 10:

- P027: Jakie są zasady ustalania wysokości opłat za studia na Politechnice Rzeszowskiej?
- X004: Czy zmieni się sposób wydawania dyplomu doktorskiego?
- A011: Mój dochód na osobę w rodzinie to 1800 zł. Ile wyniesie moje stypendium socjalne?
- A012: Czy legitymacja jest ważna po obronie inżynierki?
