"""Stage-2 multilingual cross-encoder reranker via fastembed (ONNX INT8)."""

from __future__ import annotations

import logging

import numpy as np

logger = logging.getLogger("tek_ayet.reranker")


class CrossEncoderReranker:
    """Reranks top-K retrieved verses using full query-verse cross-attention."""

    def __init__(self, model_name: str, enabled: bool = True) -> None:
        self.model_name = model_name
        self.requested = enabled
        self.enabled = False
        self._model = None
        self.unavailable_reason: str | None = None

    def load(self) -> bool:
        if not self.requested:
            self.enabled = False
            self.unavailable_reason = "disabled"
            return False
        try:
            from fastembed.rerank.cross_encoder import TextCrossEncoder

            self._model = TextCrossEncoder(model_name=self.model_name)
            self.enabled = True
            logger.info(
                "Cross-encoder reranker ready",
                extra={"structured": {"model": self.model_name}},
            )
            return True
        except Exception as exc:
            self.enabled = False
            self.unavailable_reason = f"{type(exc).__name__}: {exc}"
            logger.warning(
                "Cross-encoder reranker unavailable; continuing with Stage-1 scores: %s",
                self.unavailable_reason,
            )
            return False

    def score(self, query: str, documents: list[str]) -> np.ndarray | None:
        if not self.enabled or self._model is None or not documents:
            return None
        try:
            raw = list(self._model.rerank(query, documents))
            return np.asarray(raw, dtype=np.float32)
        except Exception as exc:
            logger.warning("Reranker failed on query; falling back to Stage-1: %s", exc)
            return None
