"""Local ONNX multilingual dense embeddings via fastembed with content-hashed caching."""

from __future__ import annotations

import hashlib
import logging
import re
from pathlib import Path

import numpy as np

logger = logging.getLogger("tek_ayet.embeddings")


def _model_slug(model_name: str) -> str:
    return re.sub(r"[^a-zA-Z0-9._-]+", "_", model_name).strip("_")


def _uses_e5_prefixes(model_name: str) -> bool:
    return "e5" in model_name.lower()


def _texts_digest(texts: list[str], model_name: str) -> str:
    h = hashlib.sha256()
    h.update(model_name.encode("utf-8"))
    if _uses_e5_prefixes(model_name):
        h.update(b"|e5_prefix_v1")
    for text in texts:
        h.update(b"\n")
        h.update(text.encode("utf-8"))
    return h.hexdigest()[:16]


class DenseEmbedder:
    """Manages a local multilingual sentence embedding model and normalized verse matrix."""

    def __init__(self, model_name: str, cache_dir: Path, mode: str = "auto") -> None:
        self.model_name = model_name
        self.cache_dir = cache_dir
        self.mode = mode
        self._model = None
        self.matrix: np.ndarray | None = None
        self.enabled: bool = False
        self.unavailable_reason: str | None = None

    def _load_model(self):
        if self._model is None:
            from fastembed import TextEmbedding

            self._model = TextEmbedding(model_name=self.model_name)
        return self._model

    def build_or_load(self, texts: list[str]) -> bool:
        if self.mode == "off":
            self.enabled = False
            self.unavailable_reason = "EMBEDDINGS_MODE=off"
            return False

        digest = _texts_digest(texts, self.model_name)
        slug = _model_slug(self.model_name)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        cache_path = self.cache_dir / f"{slug}_{digest}.npy"

        if cache_path.exists():
            try:
                matrix = np.load(cache_path)
                if matrix.shape[0] == len(texts):
                    self.matrix = self._l2_normalize(matrix.astype(np.float32, copy=False))
                    self.enabled = True
                    # Load the query encoder lazily on first encode_query() call.
                    logger.info(
                        "Loaded cached verse embeddings",
                        extra={"structured": {"cache_path": str(cache_path), "shape": list(matrix.shape)}},
                    )
                    return True
            except Exception as exc:  # pragma: no cover - corrupt cache recovery
                logger.warning("Failed to read embedding cache, rebuilding: %s", exc)

        try:
            model = self._load_model()
            logger.info(
                "Computing verse embeddings with fastembed",
                extra={"structured": {"model": self.model_name, "count": len(texts)}},
            )
            passages = (
                [f"passage: {t}" for t in texts]
                if _uses_e5_prefixes(self.model_name)
                else texts
            )
            vectors = list(model.embed(passages, batch_size=32))
            matrix = self._l2_normalize(np.asarray(vectors, dtype=np.float32))
            np.save(cache_path, matrix)
            self.matrix = matrix
            self.enabled = True
            return True
        except Exception as exc:
            self.enabled = False
            self.unavailable_reason = f"{type(exc).__name__}: {exc}"
            if self.mode == "required":
                raise RuntimeError(
                    f"Dense embeddings required but failed to initialize: {self.unavailable_reason}"
                ) from exc
            logger.warning(
                "Dense embeddings unavailable; falling back to lexical hybrid: %s",
                self.unavailable_reason,
            )
            return False

    def encode_query(self, query: str) -> np.ndarray | None:
        if not self.enabled or self.matrix is None:
            return None
        try:
            model = self._load_model()
            formatted = f"query: {query}" if _uses_e5_prefixes(self.model_name) else query
            vec = next(iter(model.embed([formatted])))
            arr = np.asarray(vec, dtype=np.float32).reshape(1, -1)
            return self._l2_normalize(arr)[0]
        except Exception as exc:
            logger.warning("Query embedding failed; degrading query to lexical hybrid: %s", exc)
            return None

    def cosine_scores(self, query: str) -> np.ndarray | None:
        if not self.enabled or self.matrix is None:
            return None
        q_vec = self.encode_query(query)
        if q_vec is None:
            return None
        return self.matrix @ q_vec

    @staticmethod
    def _l2_normalize(arr: np.ndarray) -> np.ndarray:
        norms = np.linalg.norm(arr, axis=-1, keepdims=True)
        norms = np.where(norms == 0, 1.0, norms)
        return arr / norms
