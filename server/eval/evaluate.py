"""Evaluation & failure-analysis runner for TekAyet retrieval.

Usage:
    server/.venv/bin/python -m eval.evaluate
    server/.venv/bin/python -m eval.evaluate --embeddings-mode off
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import replace
from pathlib import Path
from typing import Any

from app.config import Settings
from app.retrieval.engine import HybridRetrievalEngine

EVAL_CASES_PATH = Path(__file__).resolve().parent / "eval_cases.json"


def run_evaluation(
    engine: HybridRetrievalEngine, cases: list[dict[str, Any]]
) -> dict[str, Any]:
    in_domain_total = 0
    hit1 = 0
    hit3 = 0
    rr_sum = 0.0
    duplicate_ref_failures = 0

    ood_total = 0
    ood_abstained = 0
    false_abstentions = 0
    latencies: list[float] = []
    failures: list[dict[str, Any]] = []

    for case in cases:
        start = time.perf_counter()
        result = engine.search(case["query"], top_k=3)
        elapsed_ms = round((time.perf_counter() - start) * 1000.0, 2)
        latencies.append(elapsed_ms)

        must_abstain = bool(case.get("must_abstain", False))
        expected_ids: list[str] = case.get("expected_ids", [])

        # Regression invariant: answer must NEVER duplicate the reference label.
        if (not result.abstained) and result.reference and result.reference in result.answer:
            duplicate_ref_failures += 1
            failures.append(
                {
                    "id": case["id"],
                    "type": "duplicate_reference",
                    "query": case["query"],
                    "reference": result.reference,
                }
            )

        if must_abstain:
            ood_total += 1
            if result.abstained:
                ood_abstained += 1
            else:
                failures.append(
                    {
                        "id": case["id"],
                        "type": "failed_to_abstain",
                        "query": case["query"],
                        "returned": result.best.verse["id"] if result.best else None,
                        "confidence": result.confidence,
                        "method": result.method,
                    }
                )
            continue

        in_domain_total += 1
        if result.abstained:
            false_abstentions += 1
            failures.append(
                {
                    "id": case["id"],
                    "type": "false_abstention",
                    "query": case["query"],
                    "expected": expected_ids,
                    "confidence": result.confidence,
                    "top_candidate": result.best.verse["id"] if result.best else None,
                }
            )
            continue

        returned_ids = [c.verse["id"] for c in result.candidates]
        top1_id = returned_ids[0] if returned_ids else None
        if top1_id in expected_ids:
            hit1 += 1
        if any(rid in expected_ids for rid in returned_ids[:3]):
            hit3 += 1

        rr = 0.0
        for rank, rid in enumerate(returned_ids, start=1):
            if rid in expected_ids:
                rr = 1.0 / rank
                break
        rr_sum += rr

        if top1_id not in expected_ids:
            failures.append(
                {
                    "id": case["id"],
                    "type": "ranking_miss",
                    "category": case["category"],
                    "query": case["query"],
                    "expected": expected_ids,
                    "returned_top3": [
                        {
                            "id": c.verse["id"],
                            "score": c.score,
                            "sem": c.semantic_score,
                            "bm25": c.bm25_score,
                            "rerank": c.rerank_score,
                        }
                        for c in result.candidates[:3]
                    ],
                    "confidence": result.confidence,
                }
            )

    avg_latency = round(sum(latencies) / len(latencies), 2) if latencies else 0.0
    return {
        "embedding_enabled": engine.embedding_enabled,
        "reranker_enabled": engine.reranker.enabled,
        "abstain_threshold": engine.settings.abstain_threshold,
        "in_domain_count": in_domain_total,
        "hit_at_1": round(hit1 / in_domain_total, 4) if in_domain_total else 0.0,
        "hit_at_3": round(hit3 / in_domain_total, 4) if in_domain_total else 0.0,
        "mrr": round(rr_sum / in_domain_total, 4) if in_domain_total else 0.0,
        "false_abstentions": false_abstentions,
        "ood_count": ood_total,
        "ood_abstention_rate": round(ood_abstained / ood_total, 4) if ood_total else 0.0,
        "duplicate_ref_failures": duplicate_ref_failures,
        "avg_latency_ms": avg_latency,
        "failures": failures,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate TekAyet retrieval quality")
    parser.add_argument(
        "--embeddings-mode", choices=("auto", "required", "off"), default=None
    )
    parser.add_argument("--abstain-threshold", type=float, default=None)
    parser.add_argument("--min-hit1", type=float, default=0.0)
    parser.add_argument("--min-ood-abstain", type=float, default=0.0)
    args = parser.parse_args()

    cfg = Settings.from_env()
    if args.embeddings_mode is not None:
        cfg = replace(cfg, embeddings_mode=args.embeddings_mode)
        if args.embeddings_mode == "off":
            cfg = replace(cfg, reranker_enabled=False)
    if args.abstain_threshold is not None:
        cfg = replace(cfg, abstain_threshold=args.abstain_threshold)

    cases = json.loads(EVAL_CASES_PATH.read_text(encoding="utf-8"))

    engine = HybridRetrievalEngine(cfg)
    engine.load()
    report = run_evaluation(engine, cases)
    print(json.dumps(report, ensure_ascii=False, indent=2))

    if report["duplicate_ref_failures"] > 0:
        return 1
    if report["hit_at_1"] < args.min_hit1:
        print(
            f"FAIL: hit_at_1 {report['hit_at_1']} < min_hit1 {args.min_hit1}",
            file=sys.stderr,
        )
        return 1
    if report["ood_abstention_rate"] < args.min_ood_abstain:
        print(
            f"FAIL: ood_abstention_rate {report['ood_abstention_rate']} < "
            f"min_ood_abstain {args.min_ood_abstain}",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
