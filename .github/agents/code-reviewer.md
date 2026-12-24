# TekAyet PR Review Agent Rubric

Review every pull request against TekAyet's core invariants and common agent failure modes.

## Blocking Checks

1. **No LLM calls:** Fail any PR introducing OpenRouter, OpenAI, Anthropic, Gemini, or any generative fallback.
2. **No duplicate reference in `answer`:** When `abstained` is `false`, `answer` must equal `verse.text_tr` and must NOT contain `reference`.
3. **No memorization hacks:** Flag changes that raise default `TOPIC_PRIOR_WEIGHT` above `0.0` or add query-specific overrides to `data/topics.json` to make eval pass.
4. **Honest abstention preserved:** Out-of-domain queries must continue to return `abstained: true` and `sources: []`.
5. **Contract drift:** Ensure `server/app/schemas.py` and `client/src/types.ts` stay synchronized.
6. **Secrets & artifacts:** Reject any committed `.env`, API key, `node_modules/`, `.venv/`, `dist/`, or `data/.cache/`.
7. **Evidence required:** Retrieval changes must include before/after metrics from `server/eval/evaluate.py`.
8. **Accessibility & TypeScript:** Client changes must pass `npm run typecheck`, preserve `<label>` associations, keyboard access (`Enter` + IME safety), and semantic landmarks.
