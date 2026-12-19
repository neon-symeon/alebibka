# aleBibka: frontend

React with TypeScript (Vite), Tailwind CSS and shadcn/ui. It talks to the backend only over HTTP.

- `npm run dev`: dev server on http://localhost:5173; `/api` and `/media` go to the backend on port 8000 (start it in `backend/`: `uv run uvicorn app.main:app --reload --port 8000`).
- `npm run api:types`: regenerates `src/api/schema.d.ts` from the running backend's OpenAPI; commit the result, so the build needs no backend.
- `npm run build`, `npm run lint`: checks before a commit.
