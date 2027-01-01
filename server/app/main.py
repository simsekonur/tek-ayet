"""TekAyet FastAPI application."""

from __future__ import annotations

import time
import uuid
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.agent import GeminiVerseAgent
from app.cache import QueryCache
from app.channels.whatsapp import build_whatsapp_template_preview
from app.config import Settings
from app.observability import MetricsRegistry, configure_logging
from app.retrieval.engine import (
    ABSTAIN_TEXT,
    HybridRetrievalEngine,
    RetrievalCandidate,
    RetrievalResult,
)
from app.schemas import (
    ChatRequest,
    ChatResponse,
    HealthResponse,
    MetricsResponse,
    SourceCitation,
    VerseResponse,
    WhatsAppPreviewRequest,
    WhatsAppPreviewResponse,
)
from app.surah_names import format_verse_reference

logger = configure_logging()


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or Settings.from_env()
    engine = HybridRetrievalEngine(cfg)
    agent = GeminiVerseAgent(cfg, engine)
    cache = QueryCache(
        cfg.cache_db_path,
        enabled=cfg.cache_enabled,
        ttl_seconds=cfg.cache_ttl_seconds,
    )
    metrics = MetricsRegistry()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        engine.load()
        cache.seed_from_file(Path(__file__).resolve().parent / "seed_cache.json")
        yield
        cache.close()

    app = FastAPI(
        title="TekAyet API",
        version="2.0.0",
        description=(
            "Local no-LLM Turkish Quran (Diyanet) single-verse retrieval API "
            "using BM25 + char n-gram TF-IDF + multilingual dense embeddings."
        ),
        lifespan=lifespan,
    )

    app.state.settings = cfg
    app.state.engine = engine
    app.state.agent = agent
    app.state.cache = cache
    app.state.metrics = metrics

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(cfg.cors_origins),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def attach_request_id(request: Request, call_next):
        req_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
        request.state.request_id = req_id
        start = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            metrics.record_error()
            logger.exception(
                "Unhandled request error",
                extra={"structured": {"request_id": req_id, "path": request.url.path}},
            )
            raise
        elapsed_ms = round((time.perf_counter() - start) * 1000.0, 2)
        response.headers["X-Request-ID"] = req_id
        response.headers["X-Process-Time-Ms"] = str(elapsed_ms)
        return response

    @app.get("/api/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        return HealthResponse(
            status="ok" if engine.ready and engine.verse_count > 0 else "degraded",
            timestamp=datetime.now(UTC).isoformat(),
            verse_count=engine.verse_count,
            embedding_enabled=engine.embedding_enabled,
            reranker_enabled=engine.reranker.enabled,
            agent_enabled=agent.enabled,
            embedding_model=cfg.embedding_model,
            reranker_model=cfg.reranker_model,
            gemini_model=cfg.gemini_model if agent.enabled else "",
            embeddings_mode=cfg.embeddings_mode,
            llm_calls_enabled=agent.enabled,
            abstain_threshold=cfg.abstain_threshold,
        )

    @app.get("/api/metrics", response_model=MetricsResponse)
    def get_metrics() -> MetricsResponse:
        return MetricsResponse(**metrics.snapshot())

    @app.post("/api/chat", response_model=ChatResponse)
    def chat(payload: ChatRequest, request: Request) -> ChatResponse:
        start = time.perf_counter()
        tool_calls: list[str] = []
        cache_hit = False
        result: RetrievalResult | None = None

        cached = cache.get(payload.message)
        if cached is not None:
            verse = engine.get_verse(cached.surah_no, cached.ayah_no)
            if verse is not None:
                reference = format_verse_reference(
                    verse["surah_no"], verse["ayah_no"], verse.get("surah_name", "")
                )
                cand = RetrievalCandidate(
                    verse=verse, reference=reference, score=cached.confidence
                )
                result = RetrievalResult(
                    answer=ABSTAIN_TEXT if cached.abstained else verse["text_tr"],
                    reference=reference,
                    method=cached.method,
                    abstained=cached.abstained,
                    confidence=cached.confidence,
                    best=cand,
                    candidates=[cand],
                )
                cache_hit = True

        if result is None:
            outcome = agent.run(payload.message) if agent.enabled else None
            if outcome is not None:
                result = outcome.result
                tool_calls = outcome.tool_calls
                if result.best is not None:
                    cache.set(
                        payload.message,
                        surah_no=result.best.verse["surah_no"],
                        ayah_no=result.best.verse["ayah_no"],
                        abstained=result.abstained,
                        method=result.method,
                        confidence=result.confidence,
                        keywords=outcome.keywords,
                    )
            else:
                result = engine.search(payload.message, top_k=1)
                if result.best is not None:
                    cache.set(
                        payload.message,
                        surah_no=result.best.verse["surah_no"],
                        ayah_no=result.best.verse["ayah_no"],
                        abstained=result.abstained,
                        method=result.method,
                        confidence=result.confidence,
                    )

        latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
        req_id = getattr(request.state, "request_id", None)

        metrics.record_chat(result.method, result.abstained, latency_ms, cache_hit=cache_hit)
        logger.info(
            "chat_request",
            extra={
                "structured": {
                    "request_id": req_id,
                    "method": result.method,
                    "abstained": result.abstained,
                    "cache_hit": cache_hit,
                    "confidence": result.confidence,
                    "reference": result.reference,
                    "tool_calls": tool_calls,
                    "latency_ms": latency_ms,
                    "query_len": len(payload.message),
                }
            },
        )

        sources: list[SourceCitation] = []
        if result.best is not None:
            v = result.best.verse
            sources.append(
                SourceCitation(
                    id=v["id"],
                    surah_name=v["surah_name"],
                    surah_no=v["surah_no"],
                    ayah_no=v["ayah_no"],
                    reference=result.best.reference,
                    text_tr=v["text_tr"],
                    score=result.best.score,
                    matched_words=result.best.matched_words,
                )
            )

        return ChatResponse(
            # Invariant: answer does NOT repeat the reference (shown in citation card).
            answer=result.answer,
            reference=result.reference,
            method=result.method,  # type: ignore[arg-type]
            abstained=result.abstained,
            confidence=result.confidence,
            sources=sources,
            latency_ms=latency_ms,
            request_id=req_id,
            tool_calls=tool_calls,
            cache_hit=cache_hit,
        )

    @app.get("/api/verses/{surah_no}/{ayah_no}", response_model=VerseResponse)
    def get_verse(surah_no: int, ayah_no: int) -> VerseResponse:
        if not (1 <= surah_no <= 114 and ayah_no >= 1):
            raise HTTPException(status_code=400, detail="Invalid surah or ayah number.")
        verse = engine.get_verse(surah_no, ayah_no)
        if verse is None:
            raise HTTPException(status_code=404, detail="Verse not found.")
        return VerseResponse(
            id=verse["id"],
            surah_name=verse["surah_name"],
            surah_no=verse["surah_no"],
            ayah_no=verse["ayah_no"],
            reference=format_verse_reference(
                verse["surah_no"], verse["ayah_no"], verse.get("surah_name", "")
            ),
            text_tr=verse["text_tr"],
            juz_no=verse.get("juz_no"),
        )

    @app.post("/api/channels/whatsapp/preview", response_model=WhatsAppPreviewResponse)
    def whatsapp_preview(payload: WhatsAppPreviewRequest) -> WhatsAppPreviewResponse:
        result = engine.search(payload.message, top_k=1)
        preview = build_whatsapp_template_preview(
            result,
            recipient_phone=payload.recipient_phone,
            template_name=payload.template_name,
            language_code=payload.language_code,
        )
        return WhatsAppPreviewResponse(**preview)

    # Optional single-service production hosting: serve built React SPA if present.
    client_dist = (Path(__file__).resolve().parents[2] / "client" / "dist").resolve()
    if client_dist.is_dir():
        assets_dir = client_dist / "assets"
        if assets_dir.is_dir():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        index_file = client_dist / "index.html"

        @app.get("/{full_path:path}", include_in_schema=False)
        def serve_spa(full_path: str):
            if full_path.startswith("api/"):
                raise HTTPException(status_code=404, detail="Not found.")
            candidate = (client_dist / full_path).resolve()
            if full_path and candidate.is_relative_to(client_dist) and candidate.is_file():
                return FileResponse(str(candidate))
            if index_file.is_file():
                return FileResponse(str(index_file))
            raise HTTPException(status_code=404, detail="Frontend build not found.")

    return app


app = create_app()
