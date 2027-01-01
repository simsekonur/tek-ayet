from __future__ import annotations

import json
import logging
import sys
import threading
import time
from collections import Counter, deque


class JsonFormatter(logging.Formatter):
    """Emit structured JSON log records suitable for production log aggregators."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, object] = {
            "ts": self.formatTime(record, datefmt="%Y-%m-%dT%H:%M:%SZ"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        extra = getattr(record, "structured", None)
        if isinstance(extra, dict):
            payload.update(extra)
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


def configure_logging(level: int = logging.INFO) -> logging.Logger:
    logger = logging.getLogger("tek_ayet")
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stderr)
        handler.setFormatter(JsonFormatter())
        logger.addHandler(handler)
    logger.setLevel(level)
    logger.propagate = False
    return logger


def _percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = (len(ordered) - 1) * (p / 100.0)
    low = int(idx)
    high = min(low + 1, len(ordered) - 1)
    frac = idx - low
    return round(ordered[low] * (1.0 - frac) + ordered[high] * frac, 2)


class MetricsRegistry:
    """Thread-safe in-memory metrics for production observability."""

    def __init__(self, window_size: int = 500) -> None:
        self._lock = threading.Lock()
        self._started_at = time.monotonic()
        self._total_requests = 0
        self._total_errors = 0
        self._total_abstentions = 0
        self._total_cache_hits = 0
        self._latencies: deque[float] = deque(maxlen=window_size)
        self._methods: Counter[str] = Counter()

    def record_chat(
        self, method: str, abstained: bool, latency_ms: float, *, cache_hit: bool = False
    ) -> None:
        with self._lock:
            self._total_requests += 1
            if abstained:
                self._total_abstentions += 1
            if cache_hit:
                self._total_cache_hits += 1
            self._latencies.append(latency_ms)
            self._methods[method] += 1

    def record_error(self) -> None:
        with self._lock:
            self._total_errors += 1

    def snapshot(self) -> dict[str, object]:
        with self._lock:
            latencies = list(self._latencies)
            total = self._total_requests
            abstentions = self._total_abstentions
            cache_hits = self._total_cache_hits
            return {
                "uptime_seconds": round(time.monotonic() - self._started_at, 2),
                "total_requests": total,
                "total_errors": self._total_errors,
                "total_abstentions": abstentions,
                "total_cache_hits": cache_hits,
                "abstention_rate": round(abstentions / total, 4) if total else 0.0,
                "cache_hit_rate": round(cache_hits / total, 4) if total else 0.0,
                "latency_p50_ms": _percentile(latencies, 50),
                "latency_p95_ms": _percentile(latencies, 95),
                "method_counts": dict(self._methods),
            }
