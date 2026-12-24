from dataclasses import replace

import pytest

from app.agent import GeminiVerseAgent
from app.config import Settings
from app.retrieval.engine import ABSTAIN_TEXT, HybridRetrievalEngine


@pytest.fixture(scope="module")
def lexical_engine() -> HybridRetrievalEngine:
    cfg = replace(
        Settings.from_env(),
        embeddings_mode="off",
        reranker_enabled=False,
        agent_enabled=False,
    )
    engine = HybridRetrievalEngine(cfg)
    engine.load()
    return engine


def test_agent_loop_selects_exact_verse_without_llm_text(
    lexical_engine: HybridRetrievalEngine, monkeypatch
):
    cfg = replace(
        Settings.from_env(),
        embeddings_mode="off",
        reranker_enabled=False,
        gemini_api_key="test-key",
        agent_enabled=True,
    )
    agent = GeminiVerseAgent(cfg, lexical_engine)

    turns = [
        {
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {
                                "functionCall": {
                                    "name": "search_verses",
                                    "args": {"query": "sabır namaz yardım", "top_k": 5},
                                }
                            }
                        ]
                    }
                }
            ]
        },
        {
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {
                                "functionCall": {
                                    "name": "select_verse",
                                    "args": {
                                        "surah_no": 2,
                                        "ayah_no": 153,
                                        "reason": "Direct guidance on patience.",
                                    },
                                }
                            }
                        ]
                    }
                }
            ]
        },
    ]
    call_idx = {"i": 0}

    def fake_call(_contents):
        resp = turns[call_idx["i"]]
        call_idx["i"] += 1
        return resp

    monkeypatch.setattr(agent, "_call_gemini", fake_call)
    outcome = agent.run("Nasıl sabrederim?")
    assert outcome is not None
    assert outcome.tool_calls == ["search_verses", "select_verse"]
    assert outcome.result.method == "gemini_agent"
    assert outcome.result.abstained is False
    assert outcome.result.reference == "Bakara suresi 153. ayet"
    assert outcome.result.reference not in outcome.result.answer
    assert outcome.result.answer == lexical_engine.get_verse(2, 153)["text_tr"]


def test_agent_abstain_returns_bakara_232(lexical_engine: HybridRetrievalEngine, monkeypatch):
    cfg = replace(
        Settings.from_env(),
        embeddings_mode="off",
        reranker_enabled=False,
        gemini_api_key="test-key",
        agent_enabled=True,
    )
    agent = GeminiVerseAgent(cfg, lexical_engine)
    monkeypatch.setattr(
        agent,
        "_call_gemini",
        lambda _contents: {
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {
                                "functionCall": {
                                    "name": "abstain",
                                    "args": {"reason": "Out of domain"},
                                }
                            }
                        ]
                    }
                }
            ]
        },
    )
    outcome = agent.run("Bitcoin fiyatı yarın yükselir mi?")
    assert outcome is not None
    assert outcome.result.abstained is True
    assert outcome.result.method == "abstain"
    assert outcome.result.answer == ABSTAIN_TEXT
    assert outcome.result.reference == "Bakara suresi 232. ayet"


def test_agent_gracefully_returns_none_on_api_error(
    lexical_engine: HybridRetrievalEngine, monkeypatch
):
    cfg = replace(
        Settings.from_env(),
        embeddings_mode="off",
        reranker_enabled=False,
        gemini_api_key="test-key",
        agent_enabled=True,
    )
    agent = GeminiVerseAgent(cfg, lexical_engine)

    def boom(_contents):
        raise RuntimeError("429 Too Many Requests")

    monkeypatch.setattr(agent, "_call_gemini", boom)
    assert agent.run("Nasıl sabrederim?") is None
