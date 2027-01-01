"""Lightweight SQLite query cache keyed by normalized Turkish concept stems.

No hardcoded full-sentence questions:
- Keys are derived dynamically by lowercasing, ASCII-folding, stripping general
  Turkish stopwords/inflectional suffixes, deduplicating, and sorting tokens.
- Lookups check exact key match first, then fall back to general stem-prefix
  overlap against cached keyword sets so paraphrases like
  "Sinirlendiğimde karşılık vermeli miyim?" match cached keyword entries like
  "sinir|ofke|karsilik" at 0 token cost.
"""

from __future__ import annotations

import json
import logging
import sqlite3
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from app.retrieval.turkish import fold_ascii, stem_tr, tokenize

logger = logging.getLogger("tek_ayet.cache")


def build_stem_list(text: str) -> list[str]:
    """Return sorted, unique, ASCII-folded stems for a query or keyword phrase."""
    tokens = tokenize(text)
    if not tokens:
        return []
    return sorted({fold_ascii(stem_tr(tok)) for tok in tokens if tok})


def build_cache_key(text: str) -> str:
    """Build a canonical, order-independent, ASCII-folded stem key."""
    return "|".join(build_stem_list(text))


def _stems_match(a: str, b: str) -> bool:
    """General Turkish stem match: exact or shared prefix (min 4 chars)."""
    if a == b:
        return True
    shorter, longer = (a, b) if len(a) <= len(b) else (b, a)
    if len(shorter) < 4:
        return False
    return longer.startswith(shorter)


@dataclass(frozen=True)
class CachedSelection:
    key: str
    surah_no: int
    ayah_no: int
    abstained: bool
    method: str
    confidence: float


class QueryCache:
    """Thread-safe SQLite cache storing verified `(surah_no, ayah_no)` selections."""

    def __init__(
        self,
        db_path: Path,
        *,
        enabled: bool = True,
        ttl_seconds: int = 86_400 * 30,
    ) -> None:
        self.db_path = db_path
        self.enabled = enabled
        self.ttl_seconds = ttl_seconds
        self._lock = threading.Lock()
        self._conn: sqlite3.Connection | None = None
        if self.enabled:
            self._init_db()

    def _init_db(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS query_cache (
                cache_key TEXT PRIMARY KEY,
                surah_no INTEGER NOT NULL,
                ayah_no INTEGER NOT NULL,
                abstained INTEGER NOT NULL,
                method TEXT NOT NULL,
                confidence REAL NOT NULL,
                hits INTEGER NOT NULL DEFAULT 0,
                created_at REAL NOT NULL,
                updated_at REAL NOT NULL
            )
            """
        )
        conn.commit()
        self._conn = conn

    def _record_hit(self, conn: sqlite3.Connection, row: tuple, now: float) -> CachedSelection:
        cache_key, surah_no, ayah_no, abstained, method, confidence, _created_at = row
        conn.execute(
            "UPDATE query_cache SET hits = hits + 1, updated_at = ? WHERE cache_key = ?",
            (now, cache_key),
        )
        conn.commit()
        return CachedSelection(
            key=str(cache_key),
            surah_no=int(surah_no),
            ayah_no=int(ayah_no),
            abstained=bool(abstained),
            method=str(method),
            confidence=float(confidence),
        )

    def get(self, query: str, *, extra_key: str = "") -> CachedSelection | None:
        if not self.enabled or self._conn is None:
            return None

        query_stems = build_stem_list(query)
        exact_keys = [k for k in ("|".join(query_stems), build_cache_key(extra_key)) if k]
        if not exact_keys:
            return None

        now = time.time()
        with self._lock:
            # 1. Exact primary-key lookup (fastest path)
            for key in exact_keys:
                row = self._conn.execute(
                    """
                    SELECT cache_key, surah_no, ayah_no, abstained, method, confidence, created_at
                    FROM query_cache
                    WHERE cache_key = ?
                    """,
                    (key,),
                ).fetchone()
                if row is None:
                    continue
                if self.ttl_seconds > 0 and (now - float(row[6])) > self.ttl_seconds:
                    self._conn.execute("DELETE FROM query_cache WHERE cache_key = ?", (row[0],))
                    self._conn.commit()
                    continue
                return self._record_hit(self._conn, row, now)

            # 2. Keyword stem-prefix overlap lookup (matches paraphrases without exact phrasing)
            if not query_stems:
                return None

            rows = self._conn.execute(
                """
                SELECT cache_key, surah_no, ayah_no, abstained, method, confidence, created_at
                FROM query_cache
                """
            ).fetchall()

            best_row: tuple | None = None
            best_score = 0.0
            best_matched = 0

            for row in rows:
                cache_key, _s, _a, abstained, _m, _c, created_at = row
                if self.ttl_seconds > 0 and (now - float(created_at)) > self.ttl_seconds:
                    self._conn.execute("DELETE FROM query_cache WHERE cache_key = ?", (cache_key,))
                    continue
                # Never fuzzily match abstentions — only exact abstain keys should short-circuit.
                if bool(abstained):
                    continue

                entry_stems = [s for s in str(cache_key).split("|") if s]
                if not entry_stems:
                    continue

                matched = sum(
                    1
                    for e_stem in entry_stems
                    if any(_stems_match(e_stem, q_stem) for q_stem in query_stems)
                )
                if matched == 0:
                    continue

                ratio = matched / len(entry_stems)
                is_strong = (
                    (len(entry_stems) == 1 and matched == 1 and len(entry_stems[0]) >= 4)
                    or (len(entry_stems) >= 2 and matched >= 2 and ratio >= 0.5)
                )
                if not is_strong:
                    continue

                score = ratio + (0.05 * matched)
                if score > best_score or (score == best_score and matched > best_matched):
                    best_score = score
                    best_matched = matched
                    best_row = row

            self._conn.commit()
            if best_row is not None:
                return self._record_hit(self._conn, best_row, now)

        return None

    def set(
        self,
        query: str,
        *,
        surah_no: int,
        ayah_no: int,
        abstained: bool,
        method: str,
        confidence: float,
        keywords: str = "",
    ) -> list[str]:
        if not self.enabled or self._conn is None:
            return []

        raw_keys = [build_cache_key(query)]
        if keywords.strip():
            raw_keys.append(build_cache_key(keywords))
        keys = list(dict.fromkeys(k for k in raw_keys if k))
        if not keys:
            return []

        now = time.time()
        with self._lock:
            for key in keys:
                self._conn.execute(
                    """
                    INSERT INTO query_cache
                        (cache_key, surah_no, ayah_no, abstained, method, confidence, hits, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, 0, ?, ?)
                    ON CONFLICT(cache_key) DO UPDATE SET
                        surah_no = excluded.surah_no,
                        ayah_no = excluded.ayah_no,
                        abstained = excluded.abstained,
                        method = excluded.method,
                        confidence = excluded.confidence,
                        updated_at = excluded.updated_at
                    """,
                    (
                        key,
                        int(surah_no),
                        int(ayah_no),
                        1 if abstained else 0,
                        method,
                        float(confidence),
                        now,
                        now,
                    ),
                )
            self._conn.commit()
        return keys

    def seed_from_file(self, seed_path: Path, *, method: str = "seed_cache") -> int:
        """Seed verified keyword -> `(surah_no, ayah_no)` entries using INSERT OR IGNORE."""
        if not self.enabled or self._conn is None or not seed_path.exists():
            return 0
        try:
            entries = json.loads(seed_path.read_text(encoding="utf-8"))
        except Exception as exc:
            logger.warning("Failed to load seed cache file %s: %s", seed_path, exc)
            return 0

        if not isinstance(entries, list):
            return 0

        inserted = 0
        now = time.time()
        with self._lock:
            for item in entries:
                if not isinstance(item, dict):
                    continue
                raw_kw = item.get("keywords") or item.get("query") or ""
                if isinstance(raw_kw, list):
                    raw_kw = " ".join(str(x) for x in raw_kw)
                key = build_cache_key(str(raw_kw).strip())
                if not key:
                    continue
                surah_no = int(item.get("surah_no", 0))
                ayah_no = int(item.get("ayah_no", 0))
                if not (1 <= surah_no <= 114 and ayah_no >= 1):
                    continue
                cursor = self._conn.execute(
                    """
                    INSERT OR IGNORE INTO query_cache
                        (cache_key, surah_no, ayah_no, abstained, method, confidence, hits, created_at, updated_at)
                    VALUES (?, ?, ?, 0, ?, 1.0, 0, ?, ?)
                    """,
                    (key, surah_no, ayah_no, method, now, now),
                )
                if cursor.rowcount > 0:
                    inserted += 1
            self._conn.commit()
        if inserted:
            logger.info(
                "Seeded query cache",
                extra={"structured": {"inserted": inserted, "path": str(seed_path)}},
            )
        return inserted

    def close(self) -> None:
        with self._lock:
            if self._conn is not None:
                self._conn.close()
                self._conn = None
