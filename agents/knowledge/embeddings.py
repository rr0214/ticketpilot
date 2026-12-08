"""Embedders for the knowledge agent. One interface, two implementations, chosen in config/models.yaml.

    wordllama  Local static embeddings (WordLlama l2_supercat, 256-dim). The weights ship inside the pip wheel, so
               it runs in the cloud sandbox and in CI with no network and no key: ~2 ms per query, $0.
               Weaker than a transformer embedder on paraphrase and non-English text; the hybrid keyword arm and the
               reranker cover most of that gap (measured in the eval's per-stage ablation).
    voyage     voyage-3.5 via API with output_dimension=256 (Matryoshka), Anthropic's recommended embeddings
               partner. Stronger semantics and multilingual. Needs VOYAGE_API_KEY and api.voyageai.com allowed
               in the environment's network policy. Same column, so switching = re-run ingestion.

Both return L2-normalized float32 vectors so cosine distance in pgvector is meaningful.
"""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Protocol

import numpy as np


class Embedder(Protocol):
    name: str
    dimensions: int

    def embed_documents(self, texts: list[str]) -> np.ndarray: ...
    def embed_query(self, text: str) -> np.ndarray: ...


def _normalize(m: np.ndarray) -> np.ndarray:
    m = np.asarray(m, dtype=np.float32)
    norms = np.linalg.norm(m, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return m / norms


class WordLlamaEmbedder:
    def __init__(self, dimensions: int = 256):
        import wordllama
        from wordllama import WordLlama

        # The wheel bundles weights + tokenizer; pointing the cache at the package dir means no download is ever
        # attempted (Hugging Face is not reachable from the cloud sandbox, and CI should not depend on it).
        self._wl = WordLlama.load(cache_dir=Path(wordllama.__file__).parent, disable_download=True, dim=256,
                                  trunc_dim=dimensions if dimensions < 256 else None)
        self.dimensions = dimensions
        self.name = f"wordllama-l2_supercat-{dimensions}"

    def embed_documents(self, texts: list[str]) -> np.ndarray:
        return _normalize(self._wl.embed(texts))

    def embed_query(self, text: str) -> np.ndarray:
        return self.embed_documents([text])[0]


class VoyageEmbedder:
    URL = "https://api.voyageai.com/v1/embeddings"

    def __init__(self, model: str = "voyage-3.5", dimensions: int = 256):
        self.key = os.environ.get("VOYAGE_API_KEY")
        if not self.key:
            raise RuntimeError("VOYAGE_API_KEY is not set (and api.voyageai.com must be allowed by the network policy)")
        self.model, self.dimensions = model, dimensions
        self.name = f"{model}-{dimensions}"

    def _embed(self, texts: list[str], input_type: str) -> np.ndarray:
        import requests

        out = []
        for i in range(0, len(texts), 128):  # API batch limit
            r = requests.post(self.URL, timeout=30, headers={"Authorization": f"Bearer {self.key}"},
                              json={"input": texts[i:i + 128], "model": self.model, "input_type": input_type,
                                    "output_dimension": self.dimensions})
            r.raise_for_status()
            out.extend(d["embedding"] for d in sorted(r.json()["data"], key=lambda d: d["index"]))
        return _normalize(np.array(out))

    def embed_documents(self, texts: list[str]) -> np.ndarray:
        return self._embed(texts, "document")

    def embed_query(self, text: str) -> np.ndarray:
        return self._embed([text], "query")[0]


@lru_cache(maxsize=4)
def get_embedder(provider: str, dimensions: int = 256, voyage_model: str = "voyage-3.5") -> Embedder:
    if provider == "wordllama":
        return WordLlamaEmbedder(dimensions)
    if provider == "voyage":
        return VoyageEmbedder(voyage_model, dimensions)
    raise ValueError(f"unknown embedding provider {provider!r}")


def to_pgvector(v: np.ndarray) -> str:
    return "[" + ",".join(f"{x:.6f}" for x in v) + "]"
