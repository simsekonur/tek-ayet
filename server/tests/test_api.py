from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.retrieval.engine import ABSTAIN_TEXT


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    cache_path = tmp_path_factory.mktemp("cache") / "query_cache.sqlite3"
    cfg = replace(
        Settings.from_env(),
        embeddings_mode="off",
        reranker_enabled=False,
        agent_enabled=False,
        cache_db_path=cache_path,
    )
    app = create_app(cfg)
    with TestClient(app) as c:
        yield c


def test_health_endpoint_reports_no_llm(client: TestClient):
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["verse_count"] == 6236
    assert body["llm_calls_enabled"] is False
    assert "X-Request-ID" in res.headers


def test_chat_endpoint_returns_single_verse_without_duplicate_ref(client: TestClient):
    res = client.post("/api/chat", json={"message": "Kalpler ancak Allah'ı anmakla huzur bulur"})
    assert res.status_code == 200
    body = res.json()
    assert body["abstained"] is False
    assert body["reference"] == "Ra'd suresi 28. ayet"
    assert body["reference"] not in body["answer"]
    assert len(body["sources"]) == 1


def test_chat_endpoint_returns_bakara_232_on_out_of_domain(client: TestClient):
    res = client.post("/api/chat", json={"message": "Bitcoin fiyatı yarın yükselir mi?"})
    assert res.status_code == 200
    body = res.json()
    assert body["abstained"] is True
    assert body["method"] == "abstain"
    assert body["answer"] == ABSTAIN_TEXT
    assert body["reference"] == "Bakara suresi 232. ayet"


def test_get_verse_endpoint(client: TestClient):
    res = client.get("/api/verses/25/63")
    assert res.status_code == 200
    body = res.json()
    assert body["id"] == "25|63"
    assert body["reference"] == "Furkan suresi 63. ayet"


def test_metrics_endpoint_tracks_requests(client: TestClient):
    res = client.get("/api/metrics")
    assert res.status_code == 200
    body = res.json()
    assert body["total_requests"] >= 2
    assert body["total_abstentions"] >= 1
    assert 0.0 <= body["abstention_rate"] <= 1.0


def test_whatsapp_preview_endpoint_validates_payload(client: TestClient):
    res = client.post(
        "/api/channels/whatsapp/preview",
        json={
            "message": "Kalpler ancak Allah'ı anmakla huzur bulur",
            "recipient_phone": "+905551112233",
            "template_name": "tek_ayet_daily_verse",
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["dry_run"] is True
    assert body["ready_to_send"] is False
    assert body["validation_errors"] == []
    assert body["message_payload"]["messaging_product"] == "whatsapp"
