# Wyszukiwanie: porównanie wariantów

Pytania: `eval\pytania.yaml`, część: strojenie (73 pytań), data: 2026-11-08. Raport generuje `python -m prz_asystent.retrieval porownaj`.

Miary: odsetek wzorcowych przepisów w pierwszej dziesiątce wyników (razem i według kategorii pytań), MRR@10 (1 / miejsce pierwszego trafnego wyniku), odsetek pytań, w których cała dziesiątka obowiązuje w dniu pytania albo jest oznaczona jako „jeszcze nie obowiązuje”, dopytanie o rocznik, gdy jest potrzebne, i średni czas.

| Wariant | Top 10 | MRR@10 | prosta | czasowa | wieloprzepisowa | potoczna | rocznik | Top 10 obowiązuje | Dopytanie o rocznik | Czas [s] |
|---|---|---|---|---|---|---|---|---|---|---|
| BM25 naiwny (punkt odniesienia z Etapu 5) | 57% | 0.44 | 71% | 50% | 55% | 36% | 0% | 90% | — | 0.00 |
| BM25 na lematach | 79% | 0.64 | 88% | 90% | 64% | 64% | 50% | 100% | — | 0.01 |
| embeddingi mmlw-v2 | 93% | 0.80 | 97% | 100% | 68% | 100% | 100% | 100% | — | 0.03 |
| BM25 + mmlw-v2 | 94% | 0.78 | 94% | 100% | 82% | 100% | 100% | 100% | — | 0.04 |
| BM25 + mmlw-v2 + reranker polish-v3 | 94% | 0.89 | 97% | 100% | 82% | 91% | 100% | 100% | — | 0.27 |
| BM25 + mmlw-v2 + reranker bge-v2-m3 | 97% | 0.84 | 97% | 100% | 91% | 100% | 100% | 100% | — | 0.30 |
| embeddingi bge-m3 | 93% | 0.76 | 97% | 100% | 77% | 91% | 100% | 100% | — | 0.03 |
| BM25 + bge-m3 | 93% | 0.76 | 94% | 100% | 77% | 100% | 100% | 100% | — | 0.04 |
| BM25 + bge-m3 + reranker polish-v3 | 96% | 0.90 | 97% | 100% | 91% | 91% | 100% | 100% | — | 0.31 |
| BM25 + bge-m3 + reranker bge-v2-m3 | 97% | 0.84 | 97% | 100% | 91% | 100% | 100% | 100% | — | 0.37 |
| embeddingi qwen3-0.6b | 90% | 0.72 | 94% | 100% | 64% | 91% | 100% | 100% | — | 0.07 |
| BM25 + qwen3-0.6b | 92% | 0.71 | 94% | 100% | 77% | 91% | 100% | 100% | — | 0.07 |
| BM25 + qwen3-0.6b + reranker polish-v3 | 93% | 0.88 | 97% | 100% | 73% | 91% | 100% | 100% | — | 0.34 |
| BM25 + qwen3-0.6b + reranker bge-v2-m3 | 94% | 0.85 | 97% | 100% | 73% | 100% | 100% | 100% | — | 0.38 |
| BM25 + mmlw-v2 + reranker bge-v2-m3, bez słownika potocznego | 96% | 0.80 | 97% | 100% | 91% | 91% | 100% | 100% | — | 0.30 |

## Najlepszy wariant: BM25 + mmlw-v2 + reranker bge-v2-m3

Pytania z brakującym wzorcowym przepisem w pierwszej dziesiątce:

- P027 (prosta, 0%): Jakie są zasady ustalania wysokości opłat za studia na Politechnice Rzeszowskiej?
- W004 (wieloprzepisowa, 50%): Jakie są zasady zaliczania zajęć i semestrów w ramach Indywidualnej Organizacji Studiów (IOS) na Politechnice Rzeszowskiej?
- W012 (wieloprzepisowa, 50%): Kto zatwierdza regulamin wyborów na Uczelni i jakie są zadania Uczelnianej Komisji Wyborczej?

Najwyższa ocena rerankera wśród wyników a pytania bez odpowiedzi w dokumentach (materiał do progu odmowy w Etapie 7):

| Pytania | Liczba | Min | Mediana | Maks |
|---|---|---|---|---|
| z odpowiedzią | 68 | -0.52 | 5.36 | 10.41 |
| bez odpowiedzi | 5 | -5.05 | -3.55 | 0.25 |
