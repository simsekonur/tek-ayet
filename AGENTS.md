# AGENTS.md — TekAyet Engineering Guide

TekAyet is a **no-LLM**, single-verse Turkish Quran (Diyanet) retrieval app with a **Python (FastAPI)** backend, **React + TypeScript** frontend, **MCP server**, **WhatsApp template payload builder**, and **evaluation harness**.

## Non-Negotiable Invariants

1. **Zero hallucinated verse text.** The Gemini tool-calling agent (`server/app/agent.py`) may ONLY call local tools (`search_verses`, `get_verse`, `select_verse`, `abstain`) and pick a verified `surah|ayah` ID. Final `answer` text MUST always come verbatim from `data/verses.json`. When `GEMINI_API_KEY` is unset or rate-limited (`429`), fall back cleanly to local retrieval.
2. **Single-verse answer, zero duplicate reference.** When returning a verse, `answer` MUST contain ONLY the verse text. Never append `\n\n{reference}` inside `answer` — the reference lives exclusively in `reference` and `sources[0].reference` (rendered by `SourceCitation.tsx` alongside `Eşleşme: %XX`).
3. **No hardcoded verse/surah/greeting shortcuts.** Do not add regex shortcuts for specific verses, surahs, or greetings in `turkish.py` or `engine.py`. Out-of-domain queries abstain honestly with Bakara suresi 232. ayet (`"…Allah bilir, siz bilmezsiniz."`).
4. **Typed end-to-end contracts.** Every backend response uses Pydantic models in `server/app/schemas.py` mirrored by TypeScript types in `client/src/types.ts`.
5. **Observable in production.** Structured JSON logs (`X-Request-ID`, `tool_calls`) and `/api/metrics` must stay accurate on every `/api/chat` request.
6. **Never commit secrets.** `GEMINI_API_KEY` belongs only in gitignored `server/.env`, never in `server/.env.example`.

## Layout

- `client/` — React 18 + TypeScript + Vite + Tailwind CSS (`npm run typecheck`, `npm run build`)
- `server/app/` — FastAPI app, `retrieval/` (hybrid engine), `channels/whatsapp.py`, `observability.py`, `mcp_server.py`
- `server/eval/` — Golden eval suite (`eval_cases.json`) and failure-analysis runner (`evaluate.py`)
- `server/tests/` — `pytest` unit/API/WhatsApp/MCP tests
- `data/` — `verses.json` (6,236 Diyanet Turkish verses) and optional `topics.json`
- `.agents/skills/` — Reusable team engineering skills
- `.github/agents/code-reviewer.md` — Automated PR review rubric
- `scripts/hooks/pre-commit` — Local git hook enforcing checks

## Standard Verification Commands

```bash
# Backend lint, tests, and retrieval eval gate
cd server
.venv/bin/ruff check app eval tests
.venv/bin/pytest -q
.venv/bin/python -m eval.evaluate --embeddings-mode off --min-hit1 0.65 --min-ood-abstain 0.80

# Full hybrid semantic evaluation (with local ONNX multilingual embeddings)
.venv/bin/python -m eval.evaluate --compare-topics

# Frontend typecheck & production build
cd client
npm run typecheck
npm run build
```

## Shared Team Skills

- `.agents/skills/tune-retrieval/SKILL.md` — Diagnose retrieval misses, add unseen eval cases, tune weights without overfitting.
- `.agents/skills/add-api-endpoint/SKILL.md` — Add a typed FastAPI endpoint + TypeScript client method + tests end-to-end.
