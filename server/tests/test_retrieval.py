from dataclasses import replace

import pytest

from app.config import Settings
from app.retrieval.engine import ABSTAIN_TEXT, HybridRetrievalEngine


@pytest.fixture(scope="module")
def lexical_engine() -> HybridRetrievalEngine:
    cfg = replace(
        Settings.from_env(),
        embeddings_mode="off",
        reranker_enabled=False,
    )
    engine = HybridRetrievalEngine(cfg)
    engine.load()
    return engine


def test_empty_query_returns_bakara_232(lexical_engine: HybridRetrievalEngine):
    result = lexical_engine.search("   ")
    assert result.abstained is True
    assert result.method == "abstain"
    assert result.answer == ABSTAIN_TEXT
    assert result.reference == "Bakara suresi 232. ayet"
    assert result.reference not in result.answer


def test_out_of_domain_query_returns_bakara_232(lexical_engine: HybridRetrievalEngine):
    result = lexical_engine.search("Git rebase conflict nasıl çözülür?")
    assert result.abstained is True
    assert result.method == "abstain"
    assert result.answer == ABSTAIN_TEXT
    assert result.reference == "Bakara suresi 232. ayet"


def test_in_domain_query_returns_single_verse_without_duplicate_ref(
    lexical_engine: HybridRetrievalEngine,
):
    result = lexical_engine.search("Kalpler ancak Allah'ı anmakla huzur bulur")
    assert result.abstained is False
    assert result.best is not None
    assert result.best.verse["id"] == "13|28"
    assert result.reference is not None
    assert result.reference not in result.answer
