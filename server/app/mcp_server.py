"""TekAyet Model Context Protocol (MCP) server (stdio transport).

Exposes TekAyet's local, no-LLM hybrid retrieval engine and WhatsApp template
payload builder as structured MCP tools so coding agents and assistants can
query exact Quranic verses with calibrated abstention.

Run with:
    server/.venv/bin/python -m app.mcp_server
"""

from __future__ import annotations

from functools import lru_cache

from mcp.server.mcpserver import MCPServer

from app.channels.whatsapp import build_whatsapp_template_preview
from app.config import Settings
from app.retrieval.engine import HybridRetrievalEngine
from app.surah_names import format_verse_reference

mcp = MCPServer(
    name="tek-ayet",
    title="TekAyet Retrieval MCP Server",
    description=(
        "Local no-LLM Turkish Quran (Diyanet) single-verse retrieval, "
        "exact reference lookup, retrieval explainability, and WhatsApp template preview."
    ),
    version="2.0.0",
)


@lru_cache(maxsize=1)
def _get_engine() -> HybridRetrievalEngine:
    settings = Settings.from_env()
    engine = HybridRetrievalEngine(settings)
    engine.load()
    return engine


@mcp.tool(
    name="search_verse",
    description=(
        "Search the Diyanet Turkish Quran translation using local hybrid retrieval "
        "(BM25 + char n-gram TF-IDF + multilingual embeddings). Returns a single exact "
        "verse or explicitly abstains when confidence is below threshold. Never calls an LLM."
    ),
)
def search_verse(query: str) -> dict[str, object]:
    engine = _get_engine()
    result = engine.search(query, top_k=1)
    return {
        "answer": result.answer,
        "reference": result.reference,
        "method": result.method,
        "abstained": result.abstained,
        "confidence": result.confidence,
        "llm_calls_used": False,
        "sources": (
            [
                {
                    "id": result.best.verse["id"],
                    "surah_no": result.best.verse["surah_no"],
                    "ayah_no": result.best.verse["ayah_no"],
                    "reference": result.best.reference,
                    "score": result.best.score,
                    "matched_words": result.best.matched_words,
                }
            ]
            if (not result.abstained and result.best is not None)
            else []
        ),
    }


@mcp.tool(
    name="get_verse",
    description="Look up a single exact Quran verse by surah number (1-114) and ayah number.",
)
def get_verse(surah_no: int, ayah_no: int) -> dict[str, object]:
    engine = _get_engine()
    verse = engine.get_verse(surah_no, ayah_no)
    if verse is None:
        return {"found": False, "error": f"Verse {surah_no}:{ayah_no} not found"}
    return {
        "found": True,
        "id": verse["id"],
        "surah_no": verse["surah_no"],
        "ayah_no": verse["ayah_no"],
        "surah_name": verse["surah_name"],
        "reference": format_verse_reference(
            verse["surah_no"], verse["ayah_no"], verse.get("surah_name", "")
        ),
        "text_tr": verse["text_tr"],
        "juz_no": verse.get("juz_no"),
    }


@mcp.tool(
    name="explain_retrieval",
    description=(
        "Return top-K candidates and component score breakdown (BM25, char TF-IDF, "
        "dense semantic cosine, phrase bonus) to diagnose retrieval misses."
    ),
)
def explain_retrieval(query: str, top_k: int = 5) -> dict[str, object]:
    engine = _get_engine()
    clamped_k = max(1, min(10, top_k))
    result = engine.search(query, top_k=clamped_k)
    return {
        "query": query,
        "method": result.method,
        "abstained": result.abstained,
        "confidence": result.confidence,
        "embedding_enabled": engine.embedding_enabled,
        "reranker_enabled": engine.reranker.enabled,
        "abstain_threshold": engine.settings.abstain_threshold,
        "candidates": [
            {
                "id": c.verse["id"],
                "reference": c.reference,
                "score": c.score,
                "bm25_score": c.bm25_score,
                "semantic_score": c.semantic_score,
                "rerank_score": c.rerank_score,
                "matched_words": c.matched_words,
                "snippet": c.verse["text_tr"][:160],
            }
            for c in result.candidates
        ],
    }


@mcp.tool(
    name="check_index_status",
    description="Report local index readiness, verse count, embedding model status, and thresholds.",
)
def check_index_status() -> dict[str, object]:
    engine = _get_engine()
    return {
        "ready": engine.ready,
        "verse_count": engine.verse_count,
        "embedding_enabled": engine.embedding_enabled,
        "reranker_enabled": engine.reranker.enabled,
        "embedding_model": engine.settings.embedding_model,
        "reranker_model": engine.settings.reranker_model,
        "embeddings_mode": engine.settings.embeddings_mode,
        "embedding_unavailable_reason": engine.embedder.unavailable_reason,
        "abstain_threshold": engine.settings.abstain_threshold,
        "llm_calls_enabled": False,
    }


@mcp.tool(
    name="build_whatsapp_payload",
    description=(
        "Generate and validate a dry-run Meta WhatsApp Cloud API template payload "
        "for a TekAyet query. Never sends live messages."
    ),
)
def build_whatsapp_payload(
    query: str,
    recipient_phone: str = "+905550000000",
    template_name: str = "tek_ayet_daily_verse",
) -> dict[str, object]:
    engine = _get_engine()
    result = engine.search(query, top_k=1)
    return build_whatsapp_template_preview(
        result,
        recipient_phone=recipient_phone,
        template_name=template_name,
    )


if __name__ == "__main__":
    mcp.run(transport="stdio")
