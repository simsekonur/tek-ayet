---
name: add-api-endpoint
description: Add a typed FastAPI endpoint in server/app and consume it safely from the React + TypeScript client with tests and observability.
---

# Add a Typed API Endpoint

## Steps

1. **Define Pydantic request/response models** in `server/app/schemas.py`.
2. **Implement the route** in `server/app/main.py`:
   - Enforce input validation via Pydantic.
   - Do not expose secrets or make external LLM calls.
   - Log structured context (never raw sensitive payloads) and update metrics if relevant.
3. **Mirror types** in `client/src/types.ts` and add a typed helper in `client/src/services/api.ts`.
4. **Add tests** in `server/tests/test_api.py` covering both happy path and invalid input / abstention cases.
5. **Run verification**:
   ```bash
   cd server && .venv/bin/ruff check app eval tests && .venv/bin/pytest -q
   cd ../client && npm run typecheck && npm run build
   ```
