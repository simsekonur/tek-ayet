"""Pure 2-stage neural semantic retrieval engine for TekAyet.

No hardcoded verse references, no explicit surah shortcuts, no hardcoded
greeting rules, no topics.json memorization, and no external LLM calls.

Stage 1 (Recall):
    Dense multilingual sentence embeddings (`intfloat/multilingual-e5-large`)
    combined with light general BM25 to gather the top-K candidate verses.

Stage 2 (Precision Reranking):
    Multilingual cross-encoder (`BAAI/bge-reranker-v2-m3-int8`) scoring each
    `(query, verse)` pair with full token-by-token cross-attention.

Abstention:
    When confidence is below `ABSTAIN_THRESHOLD`, the engine abstains honestly
    and responds with Bakara suresi 232. ayet: "…Allah bilir, siz bilmezsiniz."
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
from rank_bm25 import BM25Okapi

from app.config import Settings
from app.retrieval.embeddings import DenseEmbedder
from app.retrieval.reranker import CrossEncoderReranker
from app.retrieval.turkish import fold_ascii, stem_tr, tokenize
from app.surah_names import format_verse_reference

logger = logging.getLogger("tek_ayet.retrieval")

ABSTAIN_VERSE_ID = "2|232"
ABSTAIN_TEXT = "…Allah bilir, siz bilmezsiniz."


@dataclass(frozen=True)
class RetrievalCandidate:
    verse: dict[str, Any]
    reference: str
    score: float
    bm25_score: float = 0.0
    semantic_score: float = 0.0
    rerank_score: float | None = None
    matched_words: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class RetrievalResult:
    answer: str
    reference: str | None
    method: str
    abstained: bool
    confidence: float
    best: RetrievalCandidate | None
    candidates: list[RetrievalCandidate]


def _normalize_scores(arr: np.ndarray) -> np.ndarray:
    max_val = float(arr.max()) if arr.size else 0.0
    if max_val <= 1e-9:
        return np.zeros_like(arr, dtype=np.float32)
    return np.clip(arr / max_val, 0.0, 1.0).astype(np.float32)


class HybridRetrievalEngine:
    """2-stage neural retrieval engine (bi-encoder + BM25 -> cross-encoder)."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.verses: list[dict[str, Any]] = []
        self.verse_by_id: dict[str, dict[str, Any]] = {}
        self._stem_sets: list[set[str]] = []
        self._bm25: BM25Okapi | None = None
        self.embedder = DenseEmbedder(
            model_name=settings.embedding_model,
            cache_dir=settings.cache_dir,
            mode=settings.embeddings_mode,
        )
        self.reranker = CrossEncoderReranker(
            model_name=settings.reranker_model,
            enabled=settings.reranker_enabled,
        )
        self._ready = False

    @property
    def ready(self) -> bool:
        return self._ready

    @property
    def verse_count(self) -> int:
        return len(self.verses)

    @property
    def embedding_enabled(self) -> bool:
        return self.embedder.enabled

    def load(self) -> None:
        verses_path: Path = self.settings.verses_path
        with verses_path.open("r", encoding="utf-8") as f:
            self.verses = json.load(f)

        self.verse_by_id = {v["id"]: v for v in self.verses}
        raw_texts: list[str] = []
        corpus: list[list[str]] = []
        self._stem_sets = []

        for v in self.verses:
            text_tr = v.get("text_tr", "")
            raw_texts.append(text_tr)
            stems = [stem_tr(tok) for tok in tokenize(text_tr)]
            corpus.append(stems if stems else ["_"])
            self._stem_sets.append(set(stems))

        self._bm25 = BM25Okapi(corpus, k1=1.4, b=0.65)
        self.embedder.build_or_load(raw_texts)
        self.reranker.load()
        self._ready = True
        logger.info(
            "Retrieval engine ready",
            extra={
                "structured": {
                    "verse_count": len(self.verses),
                    "embedding_enabled": self.embedder.enabled,
                    "reranker_enabled": self.reranker.enabled,
                    "embeddings_mode": self.settings.embeddings_mode,
                    "abstain_threshold": self.settings.abstain_threshold,
                }
            },
        )

    def get_verse(self, surah_no: int, ayah_no: int) -> dict[str, Any] | None:
        return self.verse_by_id.get(f"{surah_no}|{ayah_no}")

    def _abstain_result(
        self, confidence: float, candidates: list[RetrievalCandidate]
    ) -> RetrievalResult:
        verse = self.verse_by_id.get(ABSTAIN_VERSE_ID)
        reference = (
            format_verse_reference(verse["surah_no"], verse["ayah_no"], verse.get("surah_name", ""))
            if verse is not None
            else "Bakara suresi 232. ayet"
        )
        best_abstain = (
            RetrievalCandidate(
                verse=verse,
                reference=reference,
                score=round(confidence, 2),
            )
            if verse is not None
            else None
        )
        return RetrievalResult(
            answer=ABSTAIN_TEXT,
            reference=reference,
            method="abstain",
            abstained=True,
            confidence=round(confidence, 2),
            best=best_abstain,
            candidates=candidates,
        )

    def search(
        self, question: str, top_k: int = 5, *, use_reranker: bool = True
    ) -> RetrievalResult:
        if not self._ready:
            return RetrievalResult(
                answer="Kur'an veritabanı henüz yüklenmedi.",
                reference=None,
                method="error",
                abstained=True,
                confidence=0.0,
                best=None,
                candidates=[],
            )

        query = (question or "").strip()
        if not query:
            return self._abstain_result(confidence=0.0, candidates=[])

        n_docs = len(self.verses)
        query_tokens = tokenize(query)
        query_stems = [stem_tr(tok) for tok in query_tokens]

        # --- Stage 1: Recall across all 6,236 verses ---
        bm25_raw = (
            np.asarray(self._bm25.get_scores(query_stems), dtype=np.float32)
            if (self._bm25 is not None and query_stems)
            else np.zeros(n_docs, dtype=np.float32)
        )
        bm25_norm = _normalize_scores(bm25_raw)

        semantic_raw = self.embedder.cosine_scores(query)
        using_semantic = semantic_raw is not None
        if using_semantic and semantic_raw is not None:
            semantic_clamped = np.clip(semantic_raw, 0.0, 1.0).astype(np.float32)
            sem_p50 = float(np.median(semantic_clamped))
            sem_max = float(semantic_clamped.max())
            semantic_rank = np.clip(
                (semantic_clamped - sem_p50) / max(1e-6, sem_max - sem_p50), 0.0, 1.0
            ).astype(np.float32)
            stage1_scores = 0.80 * semantic_rank + 0.20 * bm25_norm
            method = "hybrid_semantic"
        else:
            semantic_clamped = np.zeros(n_docs, dtype=np.float32)
            stage1_scores = bm25_norm
            method = "lexical_bm25"

        rerank_on = use_reranker and self.reranker.enabled and using_semantic
        pool_k = (
            max(top_k, min(self.settings.rerank_top_k, n_docs))
            if rerank_on
            else max(1, min(top_k, n_docs))
        )
        pool_indices = np.argpartition(-stage1_scores, pool_k - 1)[:pool_k]
        pool_indices = pool_indices[np.argsort(-stage1_scores[pool_indices])]

        # --- Stage 2: Cross-Encoder Reranking (full query-verse attention) ---
        rerank_scores: np.ndarray | None = None
        if rerank_on and pool_k > 1:
            pool_docs = [self.verses[int(i)]["text_tr"] for i in pool_indices]
            raw_rr = self.reranker.score(query, pool_docs)
            if raw_rr is not None and len(raw_rr) == len(pool_indices):
                order = np.argsort(-raw_rr)
                pool_indices = pool_indices[order]
                rerank_scores = raw_rr[order]

        k = max(1, min(top_k, len(pool_indices)))
        top_indices = pool_indices[:k]
        best_idx = int(top_indices[0])
        best_rr = float(rerank_scores[0]) if rerank_scores is not None else None
        best_sem = float(semantic_clamped[best_idx]) if using_semantic else 0.0
        best_bm25 = float(bm25_raw[best_idx])

        # --- Confidence Calibration (used for honest abstention) ---
        if best_rr is not None:
            # BGE-M3 reranker outputs raw logits:
            #   out-of-domain queries typically score <= -5.0
            #   relevant Turkish Quranic answers typically score >= -3.8 (up to +5.0)
            confidence = float(1.0 / (1.0 + np.exp(-(best_rr + 4.0) * 0.85)))
        elif using_semantic:
            is_e5 = "e5" in self.settings.embedding_model.lower()
            floor = 0.78 if is_e5 else 0.45
            scale = 7.0 if is_e5 else 2.2
            confidence = float(np.clip((best_sem - floor) * scale, 0.0, 0.99))
        else:
            hits = sum(1 for s in query_stems if s in self._stem_sets[best_idx])
            coverage = hits / max(1, len(query_stems))
            if hits == 0 or (len(query_stems) >= 3 and coverage < 0.40):
                confidence = 0.15
            else:
                confidence = float(np.clip(0.30 + best_bm25 / 25.0 + 0.15 * coverage, 0.0, 0.95))

        candidates: list[RetrievalCandidate] = []
        for pos, idx in enumerate(top_indices):
            i = int(idx)
            verse = self.verses[i]
            matched = [
                tok
                for tok, s in zip(query_tokens, query_stems, strict=False)
                if s in self._stem_sets[i]
                or (len(s) >= 4 and fold_ascii(s) in {fold_ascii(x) for x in self._stem_sets[i]})
            ]
            rr_val = float(rerank_scores[pos]) if rerank_scores is not None else None
            c_score = (
                float(1.0 / (1.0 + np.exp(-(rr_val + 4.0) * 0.85)))
                if rr_val is not None
                else confidence
            )
            reference = format_verse_reference(
                verse["surah_no"], verse["ayah_no"], verse.get("surah_name", "")
            )
            candidates.append(
                RetrievalCandidate(
                    verse=verse,
                    reference=reference,
                    score=round(min(0.99, max(0.0, c_score)), 2),
                    bm25_score=round(float(bm25_raw[i]), 3),
                    semantic_score=round(float(semantic_clamped[i]), 3),
                    rerank_score=round(rr_val, 3) if rr_val is not None else None,
                    matched_words=matched,
                )
            )

        best_cand = candidates[0] if candidates else None
        if best_cand is None or confidence < self.settings.abstain_threshold:
            return self._abstain_result(confidence=confidence, candidates=candidates)

        return RetrievalResult(
            answer=best_cand.verse["text_tr"],
            reference=best_cand.reference,
            method=method,
            abstained=False,
            confidence=round(confidence, 2),
            best=best_cand,
            candidates=candidates,
        )
