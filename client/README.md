# TekAyet — Frontend (`client`)

React 18 + TypeScript + Vite + Tailwind CSS chat interface for TekAyet's no-LLM Python backend.

## Highlights

- Strict TypeScript types (`src/types.ts`) mirroring FastAPI Pydantic schemas (`server/app/schemas.py`).
- **Single reference display:** `answer` renders only the verse translation; the reference and match percentage (`Eşleşme: %XX`) render exclusively inside `SourceCitation.tsx`.
- **Honest abstention UI:** Clearly highlights when no reliable match is found (`Eşleşme bulunamadı`).
- Accessible semantics (`<header>`, `<main>`, `<footer>`, `<search>`, labeled `<textarea>`, `aria-live="polite"` status announcements, IME-safe `Enter` submission, visible `:focus-visible` outlines).
- Header badge shows the live retrieval mode from `/api/health`.

## Commands

```bash
npm install
npm run dev        # http://localhost:5173 (proxies /api -> http://localhost:3001)
npm run typecheck  # tsc --noEmit
npm run build      # typecheck + Vite production bundle
```
