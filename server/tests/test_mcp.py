import os

from app.mcp_server import (
    _get_engine,
    build_whatsapp_payload,
    check_index_status,
    explain_retrieval,
    get_verse,
    search_verse,
)


def test_mcp_tools_end_to_end(monkeypatch):
    monkeypatch.setenv("EMBEDDINGS_MODE", "off")
    _get_engine.cache_clear()

    status = check_index_status()
    assert status["ready"] is True
    assert status["verse_count"] == 6236
    assert status["llm_calls_enabled"] is False

    verse = get_verse(2, 232)
    assert verse["found"] is True
    assert verse["reference"] == "Bakara suresi 232. ayet"

    search = search_verse("Kalpler ancak Allah'ı anmakla huzur bulur")
    assert search["abstained"] is False
    assert search["llm_calls_used"] is False
    assert search["reference"] not in search["answer"]

    explain = explain_retrieval("Kalpler ancak Allah'ı anmakla huzur bulur", top_k=3)
    assert len(explain["candidates"]) == 3
    assert explain["candidates"][0]["id"] == "13|28"

    wa = build_whatsapp_payload("Kalpler ancak Allah'ı anmakla huzur bulur")
    assert wa["dry_run"] is True
    assert wa["validation_errors"] == []

    _get_engine.cache_clear()
    os.environ.pop("EMBEDDINGS_MODE", None)
