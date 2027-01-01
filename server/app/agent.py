"""Grounded Gemini Tool-Calling Agent for TekAyet.

The agent NEVER generates Quranic verse text. Instead, it runs a bounded
multi-turn tool-calling loop over local `data/verses.json` tools:

1. `search_verses(query, top_k)` — local semantic + BM25 candidate recall
2. `get_verse(surah_no, ayah_no)` — exact verse lookup & verification
3. `select_verse(surah_no, ayah_no, reason)` — commit one verified verse ID
4. `abstain(reason)` — decline out-of-domain questions (returns Bakara 2/232)

The final `answer` text is ALWAYS read directly from `data/verses.json`,
guaranteeing zero hallucinated or altered verses. If the Gemini API key is
missing or rate-limited (429), callers fall back cleanly to the local engine.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Any

import httpx

from app.config import Settings
from app.retrieval.engine import (
    ABSTAIN_TEXT,
    ABSTAIN_VERSE_ID,
    HybridRetrievalEngine,
    RetrievalCandidate,
    RetrievalResult,
)
from app.surah_names import format_verse_reference

logger = logging.getLogger("tek_ayet.agent")

GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"

SYSTEM_INSTRUCTION = (
    "Sen TekAyet adlı, Kur'an-ı Kerim Türkçe meali (Diyanet) üzerinden "
    "kullanıcının sorusuna YALNIZCA TEK BİR AYET seçen bir ajansın.\n"
    "Kurallar:\n"
    "1. Asla kendi cümlelerinle ayet yazma veya serbest cevap verme.\n"
    "2. Önce `search_verses` aracını çağırarak yerel veri tabanından aday ayetleri getir "
    "(gerekirse Türkçe kavramları daha açık bir arama sorgusuyla tekrar ara).\n"
    "3. Adayları değerlendir; gerekirse `get_verse` ile spesifik bir ayeti doğrula.\n"
    "4. Kullanıcının sorusunun niyetine ve duygusuna doğrudan cevap veren, anlamlı ve tam "
    "TEK bir ayet seç ve `select_verse(surah_no, ayah_no, reason)` aracını çağır.\n"
    "   - Örneğin 'Nasılsın?' gibi selamlaşma/hal-hatır sorularına merhamet, selâm veya "
    "hamd içeren uygun bir ayet (ör. Fâtır 35/34 veya En'âm 6/54) seçebilirsin.\n"
    "5. Eğer soru Kur'an'ın rehberlik alanıyla tamamen ilgisizse, günlük teknik/güncel "
    "bilgi istiyorsa mutlaka `abstain(reason)` çağır."
)

TOOL_DECLARATIONS: list[dict[str, Any]] = [
    {
        "name": "search_verses",
        "description": (
            "Search the local Diyanet Turkish Quran translation (6,236 verses) using "
            "semantic embeddings and BM25. Returns top candidate verses with IDs."
        ),
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "query": {
                    "type": "STRING",
                    "description": "Search query in Turkish expressing the core concept or theme.",
                },
                "top_k": {
                    "type": "INTEGER",
                    "description": "Number of candidate verses to return (1-15).",
                },
            },
            "required": ["query"],
        },
    },
    {
        "name": "get_verse",
        "description": "Fetch the exact Diyanet Turkish text of one Quran verse by surah and ayah number.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "surah_no": {"type": "INTEGER", "description": "Surah number (1-114)."},
                "ayah_no": {"type": "INTEGER", "description": "Ayah number within the surah."},
            },
            "required": ["surah_no", "ayah_no"],
        },
    },
    {
        "name": "select_verse",
        "description": "Commit the single best matching Quran verse as the final answer.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "surah_no": {"type": "INTEGER", "description": "Surah number (1-114)."},
                "ayah_no": {"type": "INTEGER", "description": "Ayah number within the surah."},
                "reason": {"type": "STRING", "description": "Brief Turkish/English rationale."},
                "keywords": {
                    "type": "STRING",
                    "description": (
                        "1-3 lowercase Turkish core concept root keywords summarizing "
                        "the user's question (used for concept-level response caching)."
                    ),
                },
            },
            "required": ["surah_no", "ayah_no", "reason"],
        },
    },
    {
        "name": "abstain",
        "description": (
            "Decline to answer when the question is out of domain for the Quran "
            "(e.g. crypto prices, coding/git errors, weather, sports scores)."
        ),
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "reason": {"type": "STRING", "description": "Brief rationale for abstaining."},
                "keywords": {
                    "type": "STRING",
                    "description": "1-3 lowercase Turkish core keywords of the out-of-domain query.",
                },
            },
            "required": ["reason"],
        },
    },
]


@dataclass(frozen=True)
class AgentOutcome:
    result: RetrievalResult
    tool_calls: list[str] = field(default_factory=list)
    keywords: str = ""


class GeminiVerseAgent:
    """Bounded multi-turn Gemini tool-calling agent grounded in `data/verses.json`."""

    def __init__(self, settings: Settings, engine: HybridRetrievalEngine) -> None:
        self.settings = settings
        self.engine = engine

    @property
    def enabled(self) -> bool:
        return bool(self.settings.agent_enabled and self.settings.gemini_api_key)

    def _call_gemini(self, contents: list[dict[str, Any]]) -> dict[str, Any]:
        url = f"{GEMINI_API_BASE}/{self.settings.gemini_model}:generateContent"
        payload: dict[str, Any] = {
            "system_instruction": {"parts": [{"text": SYSTEM_INSTRUCTION}]},
            "contents": contents,
            "tools": [{"function_declarations": TOOL_DECLARATIONS}],
            "tool_config": {"function_calling_config": {"mode": "ANY"}},
            "generation_config": {"temperature": 0.0, "max_output_tokens": 512},
        }
        with httpx.Client(timeout=20.0) as client:
            response = client.post(
                url,
                headers={"x-goog-api-key": self.settings.gemini_api_key},
                json=payload,
            )
            response.raise_for_status()
            return response.json()

    def _execute_tool(
        self, name: str, args: dict[str, Any]
    ) -> tuple[dict[str, Any], RetrievalResult | None]:
        if name == "search_verses":
            query = str(args.get("query", "")).strip()
            top_k = max(1, min(15, int(args.get("top_k", 8))))
            # Fast Stage-1 recall inside the agent loop (no cross-encoder overhead here).
            recall = self.engine.search(query, top_k=top_k, use_reranker=False)
            return (
                {
                    "candidates": [
                        {
                            "surah_no": c.verse["surah_no"],
                            "ayah_no": c.verse["ayah_no"],
                            "reference": c.reference,
                            "text_tr": c.verse["text_tr"],
                        }
                        for c in recall.candidates
                    ]
                },
                None,
            )

        if name == "get_verse":
            surah_no = int(args.get("surah_no", 0))
            ayah_no = int(args.get("ayah_no", 0))
            verse = self.engine.get_verse(surah_no, ayah_no)
            if verse is None:
                return {"found": False, "error": f"{surah_no}:{ayah_no} not found"}, None
            return (
                {
                    "found": True,
                    "surah_no": verse["surah_no"],
                    "ayah_no": verse["ayah_no"],
                    "reference": format_verse_reference(
                        verse["surah_no"], verse["ayah_no"], verse.get("surah_name", "")
                    ),
                    "text_tr": verse["text_tr"],
                },
                None,
            )

        if name == "select_verse":
            surah_no = int(args.get("surah_no", 0))
            ayah_no = int(args.get("ayah_no", 0))
            verse = self.engine.get_verse(surah_no, ayah_no)
            if verse is None:
                return {"ok": False, "error": f"Invalid verse {surah_no}:{ayah_no}"}, None
            reference = format_verse_reference(
                verse["surah_no"], verse["ayah_no"], verse.get("surah_name", "")
            )
            cand = RetrievalCandidate(verse=verse, reference=reference, score=0.95)
            final = RetrievalResult(
                answer=verse["text_tr"],
                reference=reference,
                method="gemini_agent",
                abstained=False,
                confidence=0.95,
                best=cand,
                candidates=[cand],
            )
            return {"ok": True, "selected": reference}, final

        if name == "abstain":
            verse = self.engine.verse_by_id.get(ABSTAIN_VERSE_ID)
            reference = (
                format_verse_reference(
                    verse["surah_no"], verse["ayah_no"], verse.get("surah_name", "")
                )
                if verse is not None
                else "Bakara suresi 232. ayet"
            )
            cand = (
                RetrievalCandidate(verse=verse, reference=reference, score=0.0)
                if verse is not None
                else None
            )
            final = RetrievalResult(
                answer=ABSTAIN_TEXT,
                reference=reference,
                method="abstain",
                abstained=True,
                confidence=0.0,
                best=cand,
                candidates=[cand] if cand is not None else [],
            )
            return {"ok": True, "abstained": True}, final

        return {"error": f"Unknown tool: {name}"}, None

    def run(self, question: str, max_turns: int = 2) -> AgentOutcome | None:
        """Run the grounded tool-calling loop. Returns None if unavailable/failed."""
        if not self.enabled:
            return None

        cleaned = (question or "").strip()
        if not cleaned:
            return None

        contents: list[dict[str, Any]] = [
            {"role": "user", "parts": [{"text": cleaned}]}
        ]
        tool_calls: list[str] = []

        for turn in range(max_turns):
            start = time.perf_counter()
            try:
                data = self._call_gemini(contents)
            except Exception as exc:
                logger.warning(
                    "Gemini agent call failed; falling back to local retrieval",
                    extra={"structured": {"turn": turn, "error": f"{type(exc).__name__}: {exc}"}},
                )
                return None

            candidates = data.get("candidates") or []
            if not candidates:
                return None

            model_content = candidates[0].get("content") or {}
            parts = model_content.get("parts") or []
            fn_calls = [p["functionCall"] for p in parts if "functionCall" in p]
            if not fn_calls:
                return None

            contents.append({"role": "model", "parts": parts})
            response_parts: list[dict[str, Any]] = []
            final_result: RetrievalResult | None = None
            final_keywords = ""

            for fc in fn_calls:
                t_name = str(fc.get("name", ""))
                t_args = fc.get("args") or {}
                tool_calls.append(t_name)
                t_output, maybe_final = self._execute_tool(t_name, t_args)
                response_parts.append(
                    {"functionResponse": {"name": t_name, "response": t_output}}
                )
                if maybe_final is not None:
                    final_result = maybe_final
                    final_keywords = str(t_args.get("keywords", "")).strip()

            elapsed_ms = round((time.perf_counter() - start) * 1000.0, 2)
            logger.info(
                "agent_turn",
                extra={
                    "structured": {
                        "turn": turn,
                        "tools": [fc.get("name") for fc in fn_calls],
                        "latency_ms": elapsed_ms,
                    }
                },
            )

            if final_result is not None:
                return AgentOutcome(
                    result=final_result,
                    tool_calls=tool_calls,
                    keywords=final_keywords,
                )

            contents.append({"role": "user", "parts": response_parts})

        logger.warning("Gemini agent reached max_turns without committing a verse")
        return None
