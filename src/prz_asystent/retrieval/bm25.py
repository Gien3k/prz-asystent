"""BM25 na lematach: indeks odwrócony z wagami policzonymi z góry, w tablicach numpy."""

from __future__ import annotations

import math
from collections import Counter

import numpy as np


class BM25:
    def __init__(self, documents: list[list[str]], k1: float = 1.2, b: float = 0.75) -> None:
        self.size = len(documents)
        lengths = np.array([len(document) for document in documents], dtype=np.float32)
        average = float(lengths.mean()) if self.size else 1.0
        postings: dict[str, tuple[list[int], list[int]]] = {}
        for index, document in enumerate(documents):
            for term, count in Counter(document).items():
                ids, counts = postings.setdefault(term, ([], []))
                ids.append(index)
                counts.append(count)
        self.weights: dict[str, tuple[np.ndarray, np.ndarray]] = {}
        for term, (ids, counts) in postings.items():
            ids_array = np.array(ids, dtype=np.int64)
            tf = np.array(counts, dtype=np.float32)
            idf = math.log(1 + (self.size - len(ids) + 0.5) / (len(ids) + 0.5))
            norm = tf + k1 * (1 - b + b * lengths[ids_array] / average)
            self.weights[term] = (ids_array, (idf * tf * (k1 + 1) / norm).astype(np.float32))

    def scores(self, query: list[str]) -> np.ndarray:
        """Ocena każdego dokumentu; każdy termin zapytania liczy się raz."""
        result = np.zeros(self.size, dtype=np.float32)
        for term in set(query):
            if term in self.weights:
                ids, weights = self.weights[term]
                result[ids] += weights
        return result
