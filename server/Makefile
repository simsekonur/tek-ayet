.PHONY: dev dev-lite mcp test lint eval

dev:
	.venv/bin/uvicorn app.main:app --reload --host 127.0.0.1 --port 3001

dev-lite:
	EMBEDDINGS_MODE=off RERANKER_ENABLED=false .venv/bin/uvicorn app.main:app --reload --host 127.0.0.1 --port 3001

mcp:
	.venv/bin/python -m app.mcp_server

test:
	.venv/bin/pytest -q

lint:
	.venv/bin/ruff check app eval tests

eval:
	.venv/bin/python -m eval.evaluate --embeddings-mode off --min-hit1 0.35 --min-ood-abstain 0.80
