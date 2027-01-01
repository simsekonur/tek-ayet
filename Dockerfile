# Stage 1: Build React + TypeScript frontend
FROM node:20-alpine AS client-build
WORKDIR /app/client
COPY client/package.json client/package-lock.json ./
RUN npm ci
COPY client/ ./
RUN npm run build

# Stage 2: Run lightweight Python FastAPI backend + serve built frontend
FROM python:3.12-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    EMBEDDINGS_MODE=off \
    RERANKER_ENABLED=false \
    CACHE_ENABLED=true \
    PORT=3001

WORKDIR /app/server
COPY server/requirements-lite.txt ./
RUN pip install --no-cache-dir -r requirements-lite.txt

COPY server/app ./app
COPY data/verses.json /app/data/verses.json
COPY --from=client-build /app/client/dist /app/client/dist

EXPOSE 3001
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-3001}"]
