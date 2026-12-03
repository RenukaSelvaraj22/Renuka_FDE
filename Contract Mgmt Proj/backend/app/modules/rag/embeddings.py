"""Embedding providers.

MVP uses a deterministic feature-hashing embedder so the pgvector pipeline works offline with
zero model downloads. Swap `get_embedder()` for a real model (e.g. a sentence-transformer, Azure
OpenAI, or Voyage) later — keep `settings.embedding_dim` in sync with the vector column.
"""
import hashlib
import math
import re
from typing import Protocol

from app.core.config import settings

_TOKEN = re.compile(r"[a-z0-9]+")
_STOP = {"the", "and", "of", "to", "a", "in", "for", "or", "by", "be", "is", "on", "with", "as", "any", "this", "shall", "will"}


class Embedder(Protocol):
    dim: int

    def embed(self, texts: list[str]) -> list[list[float]]: ...


class HashingEmbedder:
    def __init__(self, dim: int):
        self.dim = dim

    def _one(self, text: str) -> list[float]:
        vec = [0.0] * self.dim
        tokens = [t for t in _TOKEN.findall(text.lower()) if t not in _STOP]
        features = tokens + [f"{a}_{b}" for a, b in zip(tokens, tokens[1:])]  # unigrams + bigrams
        for f in features:
            h = int.from_bytes(hashlib.blake2b(f.encode(), digest_size=8).digest(), "big")
            vec[h % self.dim] += 1.0 if (h >> 63) & 1 else -1.0
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._one(t) for t in texts]


def get_embedder() -> Embedder:
    return HashingEmbedder(settings.embedding_dim)
