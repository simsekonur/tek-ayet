---
name: tune-retrieval
description: Diagnose TekAyet retrieval misses, expand the unseen evaluation suite, and tune hybrid scoring weights without overfitting to topics.json.
---

# Tune TekAyet Retrieval

Use this skill whenever a user reports a wrong verse, a missed paraphrase, or a false answer on an out-of-domain question.

## Rules

- **Never** patch a single failing query by hardcoding it into `data/topics.json`.
- **Never** add an external LLM call or fallback.
- Every fix must come with a regression test or eval case in `server/eval/eval_cases.json`.

## Steps

1. **Inspect the failure** using the MCP tool `explain_retrieval(query, top_k=5)` or:
   ```bash
   cd server
   .venv/bin/python -m eval.evaluate --compare-topics
   ```
   Classify the cause:
   - Normalization / stemming / Turkish character folding miss (`app/retrieval/turkish.py`)
   - Reference or surah parser miss (`detect_verse_reference`, `detect_explicit_surah`)
   - Lexical vs semantic weighting imbalance (`app/retrieval/engine.py`)
   - Confidence calibration / abstention threshold (`_calibrate_confidence`, `ABSTAIN_THRESHOLD`)
   - Missing unseen eval coverage (`server/eval/eval_cases.json`)
2. **Add the failing query** as an `unseen_paraphrase` or `out_of_domain` case in `server/eval/eval_cases.json`.
3. **Fix the root cause** in `server/app/retrieval/`.
4. **Verify generalization** (must pass with `TOPIC_PRIOR_WEIGHT=0.0`):
   ```bash
   cd server
   .venv/bin/ruff check app eval tests
   .venv/bin/pytest -q
   .venv/bin/python -m eval.evaluate --compare-topics
   ```
5. Report before/after `hit_at_1`, `hit_at_3`, `mrr`, `ood_abstention_rate`, and `false_abstentions`.
