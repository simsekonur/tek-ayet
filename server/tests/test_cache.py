from pathlib import Path

from app.cache import QueryCache, build_cache_key


def test_build_cache_key_normalizes_turkish_and_ignores_stopwords_and_order():
    k1 = build_cache_key("Nasıl sabrederim?")
    k2 = build_cache_key("nasil sabrederim")
    assert k1 == k2
    assert "nasil" not in k1

    assert build_cache_key("sabır ve namaz") == build_cache_key("namaz ile sabır")
    assert build_cache_key("Sabırla") == build_cache_key("sabır")


def test_query_cache_hits_on_concept_keywords_without_hardcoding(tmp_path: Path):
    cache = QueryCache(tmp_path / "cache.sqlite3", enabled=True, ttl_seconds=60)
    try:
        stored_keys = cache.set(
            "Nasıl sabrederim?",
            surah_no=2,
            ayah_no=153,
            abstained=False,
            method="gemini_agent",
            confidence=0.95,
            keywords="sabır",
        )
        assert "sabir" in stored_keys

        # Exact normalized phrasing hit
        hit_same = cache.get("nasil sabrederim")
        assert hit_same is not None
        assert (hit_same.surah_no, hit_same.ayah_no) == (2, 153)

        # Concept keyword hit ("Sabırla ilgili" -> key "sabir")
        hit_concept = cache.get("Sabırla ilgili")
        assert hit_concept is not None
        assert (hit_concept.surah_no, hit_concept.ayah_no) == (2, 153)
        assert hit_concept.method == "gemini_agent"

        # Unrelated query misses
        assert cache.get("huzur") is None
    finally:
        cache.close()


def test_query_cache_respects_ttl(tmp_path: Path):
    cache = QueryCache(tmp_path / "ttl.sqlite3", enabled=True, ttl_seconds=1)
    try:
        cache.set(
            "Huzuru nasıl bulurum?",
            surah_no=13,
            ayah_no=28,
            abstained=False,
            method="gemini_agent",
            confidence=0.95,
            keywords="huzur",
        )
        assert cache.get("huzur") is not None
        # Force expiration
        assert cache._conn is not None
        cache._conn.execute("UPDATE query_cache SET created_at = created_at - 10")
        cache._conn.commit()
        assert cache.get("huzur") is None
    finally:
        cache.close()


def test_query_cache_seeds_keywords_and_matches_paraphrases(tmp_path: Path):
    seed_path = Path(__file__).resolve().parents[1] / "app" / "seed_cache.json"
    cache = QueryCache(tmp_path / "seeded.sqlite3", enabled=True, ttl_seconds=60)
    try:
        inserted = cache.seed_from_file(seed_path)
        assert inserted == 10
        # Re-seeding is idempotent
        assert cache.seed_from_file(seed_path) == 0

        # Exact paraphrase from user's example (NOT stored as full sentence!)
        angry = cache.get("Sinirlendiğimde karşılık vermeli miyim?")
        assert angry is not None
        assert (angry.surah_no, angry.ayah_no) == (3, 134)
        assert angry.method == "seed_cache"

        # Original starter phrasings still hit via keyword overlap
        heavy = cache.get("Üzerimdeki sorumluluklar çok ağır, artık kaldıramayacak gibiyim.")
        assert heavy is not None
        assert (heavy.surah_no, heavy.ayah_no) == (2, 286)

        debt = cache.get("Arkadaşıma borç verdim yazıya dökeyim mi?")
        assert debt is not None
        assert (debt.surah_no, debt.ayah_no) == (2, 282)

        work = cache.get("Emek vermeden başarılı olmak mümkün mü?")
        assert work is not None
        assert (work.surah_no, work.ayah_no) == (53, 39)

        # Unrelated query does NOT falsely hit
        assert cache.get("Yarın İstanbul'da hava durumu nasıl?") is None
        assert cache.get("Bitcoin fiyatı yükselir mi?") is None
    finally:
        cache.close()
