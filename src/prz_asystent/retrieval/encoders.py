"""Modele wyszukiwania: embeddingi (wyszukiwanie znaczeniowe) i reranker (porządkowanie kandydatów).

Modele pobierane są z Hugging Face do katalogu models/hf. Rejestr zawiera kandydatów porównywanych w Etapie 6
(wyniki: reports/wyszukiwanie.md).
"""

from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass
from pathlib import Path

import numpy as np

log = logging.getLogger(__name__)
# Najmniej wolnej pamięci karty na jeden model wyszukiwania (FP16 z buforami: embeddingi i reranker po ok. 1–1,2 GB).
_MIN_FREE_GPU = 1_500_000_000


@dataclass(frozen=True)
class EmbedderSpec:
    model: str
    query_prefix: str = ""
    max_tokens: int = 512
    trust_remote_code: bool = False


@dataclass(frozen=True)
class RerankerSpec:
    model: str
    max_tokens: int = 512
    trust_remote_code: bool = False


_QWEN_TASK = "Instruct: Given a question about university regulations, retrieve legal provisions that answer it\nQuery: "
# Wybrane w Etapie 6: mmlw-v2 i polish-v3 (licencja Gemma). Starszych wersji modeli S. Dadasa (mmlw-retrieval-roberta-
# large, polish-reranker-roberta-v2) nie porównywaliśmy: to poprzednicy wybranych modeli, a dla rerankera autor podaje
# wyższe wyniki v3 m.in. na tekstach administracji publicznej.
EMBEDDERS = {
    "mmlw-v2": EmbedderSpec("sdadas/mmlw-retrieval-roberta-large-v2", query_prefix="[query]: "),
    "bge-m3": EmbedderSpec("BAAI/bge-m3", max_tokens=1024),
    "qwen3-0.6b": EmbedderSpec("Qwen/Qwen3-Embedding-0.6B", query_prefix=_QWEN_TASK, max_tokens=1024),
}
RERANKERS = {
    "polish-v3": RerankerSpec("sdadas/polish-reranker-roberta-v3", max_tokens=1024, trust_remote_code=True),
    "bge-v2-m3": RerankerSpec("BAAI/bge-reranker-v2-m3", max_tokens=1024),
}


class Embedder:
    def __init__(self, name: str, models_dir: Path, device: str | None = None) -> None:
        from sentence_transformers import SentenceTransformer

        self.name, self.spec = name, EMBEDDERS[name]
        self.device = _device(device)
        self.model = SentenceTransformer(
            self.spec.model, device=self.device, cache_folder=str(models_dir / "hf"),
            trust_remote_code=self.spec.trust_remote_code, model_kwargs=_model_kwargs(self.device),
        )
        self.model.max_seq_length = self.spec.max_tokens

    def queries(self, texts: list[str]) -> np.ndarray:
        return self._encode([self.spec.query_prefix + text for text in texts], batch_size=32)

    def passages(self, texts: list[str]) -> np.ndarray:
        return self._encode(texts, batch_size=16)

    def _encode(self, texts: list[str], batch_size: int) -> np.ndarray:
        vectors = self.model.encode(texts, batch_size=batch_size, normalize_embeddings=True, convert_to_numpy=True)
        return np.asarray(vectors, dtype=np.float32)


class Reranker:
    def __init__(self, name: str, models_dir: Path, device: str | None = None) -> None:
        import torch
        from sentence_transformers import CrossEncoder

        self.name, self.spec = name, RERANKERS[name]
        self.device = _device(device)
        self.model = CrossEncoder(
            self.spec.model, device=self.device, cache_folder=str(models_dir / "hf"),
            trust_remote_code=self.spec.trust_remote_code, model_kwargs=_model_kwargs(self.device),
            max_length=self.spec.max_tokens, activation_fn=torch.nn.Identity(),
        )

    def scores(self, query: str, passages: list[str]) -> np.ndarray:
        """Surowe oceny (logity): im wyższa, tym lepiej fragment odpowiada na pytanie."""
        if not passages:
            return np.zeros(0, dtype=np.float32)
        predicted = self.model.predict([(query, passage) for passage in passages], batch_size=16)
        return np.asarray(predicted, dtype=np.float32).reshape(-1)


class VectorCache:
    """Wektory fragmentów zapisane według skrótu treści: przy zmianie korpusu liczymy tylko nowe fragmenty."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.keys: list[str] = []
        self.vectors = np.zeros((0, 0), dtype=np.float16)
        if path.exists():
            saved = np.load(path)
            self.keys, self.vectors = list(saved["keys"]), saved["vectors"]
        self.index = {key: number for number, key in enumerate(self.keys)}

    def get(self, embedder: Embedder, texts: list[str]) -> np.ndarray:
        keys = [hashlib.sha1(text.encode("utf-8")).hexdigest() for text in texts]
        missing = sorted({key: index for index, key in enumerate(keys) if key not in self.index}.values())
        if missing:
            computed = embedder.passages([texts[index] for index in missing]).astype(np.float16)
            self.vectors = computed if not self.keys else np.vstack([self.vectors, computed])
            for index in missing:
                self.index[keys[index]] = len(self.keys)
                self.keys.append(keys[index])
            self.path.parent.mkdir(parents=True, exist_ok=True)
            np.savez(self.path, keys=np.array(self.keys), vectors=self.vectors)
        return self.vectors[[self.index[key] for key in keys]].astype(np.float32)


def _device(device: str | None) -> str:
    """Urządzenie modelu: wskazane w ustawieniach, a bez wskazania karta — o ile ma dość wolnej pamięci. Na
    współdzielonej karcie zajętej przez inne procesy model działa wolniej na procesorze zamiast kończyć start błędem
    braku pamięci (i restartować kontener w pętli)."""
    import torch

    if device:
        return device
    if not torch.cuda.is_available():
        return "cpu"
    free, _ = torch.cuda.mem_get_info()
    if free < _MIN_FREE_GPU:
        log.warning("Na karcie wolne tylko %.1f GB: model wyszukiwania działa na procesorze", free / 1e9)
        return "cpu"
    return "cuda"


def _model_kwargs(device: str) -> dict:
    import torch

    return {"dtype": torch.float16} if device.startswith("cuda") else {}
