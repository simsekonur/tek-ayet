# TekAyet — Frontend (`client`)

React 18 + TypeScript + Vite + Tailwind CSS chat interface with a **Gemini-inspired responsive dark theme** for the TekAyet Python FastAPI backend.

## Highlights

- **Gemini-inspired dark UI:** `#131314` canvas, `#1e1f20` elevated surfaces and pill composer, `#282a2c` user bubbles, gradient accents, shimmer loading state, and one-click verse copy.
- **Responsive & mobile-ready:** Persistent sidebar on desktop (`lg+`), slide-over drawer on mobile, `100dvh`, `viewport-fit=cover`, safe-area bottom inset padding, and touch-friendly targets.
- **Client-side history:** Recent conversations saved in `localStorage` with **Yeni sohbet** and delete controls.
- **Strict TypeScript contracts:** `src/types.ts` mirrors FastAPI Pydantic schemas (`server/app/schemas.py`).
- **Single reference display:** `answer` renders only the verse text; the reference and match percentage (`Eşleşme: %XX`) render exclusively inside `SourceCitation.tsx`.
- **Honest abstention UI:** Highlights out-of-domain responses (`Doğrudan eşleşme yok`) showing Bakara suresi 232. ayet.
- **Accessible semantics:** `<header>`, `<main>`, `<footer>`, `<search>`, labeled `<textarea>`, `aria-live="polite"` status announcements, IME-safe `Enter` submission, and visible `:focus-visible` outlines.
- **Internal scroll containment:** Scrolls `<main>` directly via ref (`overscroll-contain`) so the outer viewport never shifts.

## Commands

```bash
npm install
npm run dev        # http://localhost:5173 (proxies /api -> http://localhost:3001)
npm run typecheck  # tsc --noEmit
npm run build      # typecheck + Vite production bundle
```
