from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

RetrievalMethod = Literal[
    "gemini_agent",
    "seed_cache",
    "hybrid_semantic",
    "lexical_bm25",
    "abstain",
    "empty",
    "error",
]


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=1000)


class SourceCitation(BaseModel):
    id: str
    surah_name: str
    surah_no: int
    ayah_no: int
    reference: str
    text_tr: str
    score: float = Field(..., ge=0.0, le=1.0)
    matched_words: list[str] = Field(default_factory=list)


class ChatResponse(BaseModel):
    """Single-verse response contract.

    Invariant: `answer` contains ONLY the verse translation text.
    The reference lives exclusively in `reference` and `sources[0].reference`.
    """

    answer: str
    reference: str | None = None
    method: RetrievalMethod
    abstained: bool = False
    confidence: float = Field(..., ge=0.0, le=1.0)
    sources: list[SourceCitation] = Field(default_factory=list)
    latency_ms: float = 0.0
    request_id: str | None = None
    tool_calls: list[str] = Field(default_factory=list)
    cache_hit: bool = False


class VerseResponse(BaseModel):
    id: str
    surah_name: str
    surah_no: int
    ayah_no: int
    reference: str
    text_tr: str
    juz_no: int | None = None


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    timestamp: str
    verse_count: int
    embedding_enabled: bool
    reranker_enabled: bool = False
    agent_enabled: bool = False
    embedding_model: str
    reranker_model: str = ""
    gemini_model: str = ""
    embeddings_mode: str
    llm_calls_enabled: bool = False
    abstain_threshold: float


class MetricsResponse(BaseModel):
    uptime_seconds: float
    total_requests: int
    total_errors: int
    total_abstentions: int
    total_cache_hits: int = 0
    abstention_rate: float
    cache_hit_rate: float = 0.0
    latency_p50_ms: float
    latency_p95_ms: float
    method_counts: dict[str, int]


class WhatsAppPreviewRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=1000)
    recipient_phone: str = Field(
        default="+905550000000",
        pattern=r"^\+[1-9]\d{7,14}$",
        description="E.164 formatted recipient number for payload preview",
    )
    template_name: str = Field(
        default="tek_ayet_daily_verse",
        pattern=r"^[a-z0-9_]{3,64}$",
    )
    language_code: str = Field(default="tr", pattern=r"^[a-z]{2}(_[A-Z]{2})?$")


class WhatsAppPreviewResponse(BaseModel):
    ready_to_send: bool = False
    dry_run: bool = True
    note: str
    abstained: bool
    validation_errors: list[str] = Field(default_factory=list)
    template_definition: dict[str, object]
    message_payload: dict[str, object]
