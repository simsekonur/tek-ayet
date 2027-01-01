from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SERVER_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = REPO_ROOT / "data"
VERSES_PATH = DATA_DIR / "verses.json"
EMBEDDINGS_CACHE_DIR = DATA_DIR / ".cache"
CACHE_DB_PATH = EMBEDDINGS_CACHE_DIR / "query_cache.sqlite3"

DEFAULT_EMBEDDING_MODEL = "intfloat/multilingual-e5-large"
DEFAULT_RERANKER_MODEL = "BAAI/bge-reranker-v2-m3-int8"
DEFAULT_GEMINI_MODEL = "gemini-3.1-flash-lite"


def _load_dotenv_file(path: Path) -> None:
    """Minimal stdlib .env loader (never overrides already-set env vars)."""
    if not path.exists():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


@dataclass(frozen=True)
class Settings:
    port: int
    embeddings_mode: str  # "auto" | "required" | "off"
    embedding_model: str
    reranker_model: str
    reranker_enabled: bool
    rerank_top_k: int
    abstain_threshold: float
    gemini_api_key: str
    gemini_model: str
    agent_enabled: bool
    cache_enabled: bool
    cache_ttl_seconds: int
    cache_db_path: Path
    cors_origins: tuple[str, ...]
    verses_path: Path
    cache_dir: Path

    @classmethod
    def from_env(cls) -> Settings:
        _load_dotenv_file(SERVER_DIR / ".env")

        raw_mode = os.getenv("EMBEDDINGS_MODE", "auto").strip().lower()
        if raw_mode not in {"auto", "required", "off"}:
            raw_mode = "auto"

        raw_origins = os.getenv(
            "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
        )
        origins = tuple(o.strip() for o in raw_origins.split(",") if o.strip())

        rerank_raw = os.getenv("RERANKER_ENABLED", "auto").strip().lower()
        reranker_enabled = (
            raw_mode != "off" if rerank_raw == "auto" else rerank_raw in {"1", "true", "yes", "on"}
        )

        gemini_api_key = os.getenv("GEMINI_API_KEY", "").strip()
        agent_raw = os.getenv("AGENT_ENABLED", "auto").strip().lower()
        agent_enabled = (
            bool(gemini_api_key)
            if agent_raw == "auto"
            else agent_raw in {"1", "true", "yes", "on"}
        )

        cache_raw = os.getenv("CACHE_ENABLED", "true").strip().lower()
        cache_enabled = cache_raw not in {"0", "false", "no", "off"}

        return cls(
            port=int(os.getenv("PORT", "3001")),
            embeddings_mode=raw_mode,
            embedding_model=os.getenv("EMBEDDING_MODEL", DEFAULT_EMBEDDING_MODEL).strip(),
            reranker_model=os.getenv("RERANKER_MODEL", DEFAULT_RERANKER_MODEL).strip(),
            reranker_enabled=reranker_enabled,
            rerank_top_k=int(os.getenv("RERANK_TOP_K", "40")),
            abstain_threshold=float(os.getenv("ABSTAIN_THRESHOLD", "0.40")),
            gemini_api_key=gemini_api_key,
            gemini_model=os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip(),
            agent_enabled=agent_enabled,
            cache_enabled=cache_enabled,
            cache_ttl_seconds=int(os.getenv("CACHE_TTL_SECONDS", str(86_400 * 30))),
            cache_db_path=Path(os.getenv("CACHE_DB_PATH", str(CACHE_DB_PATH))),
            cors_origins=origins,
            verses_path=Path(os.getenv("VERSES_PATH", str(VERSES_PATH))),
            cache_dir=Path(os.getenv("EMBEDDINGS_CACHE_DIR", str(EMBEDDINGS_CACHE_DIR))),
        )
