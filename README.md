# My Job Pilot
*Your Career Journey, Guided by AI.*

Discover real jobs from authorized sources, check your resume against a job, practise interviews, coding and aptitude, and track every application. **My Job Pilot never applies to jobs for you**: you always finish the application on the employer's own site.

> **Verification status:** backend `ruff check .` passes. The latest local backend run reported **121 passed, 1 skipped**, with 3 existing FastAPI/Starlette deprecation warnings. Frontend Copilot validation reported **20 unit tests passed**, successful TypeScript type-checking, a successful production build, and **16 Playwright tests passed** across desktop and mobile. These are local results, not live production verification. `TEST_REPORT.md` lists the remaining evidence and limitations.

## 1. Features
Dashboard (real data only, recent activity, next steps, reminders) · Job Discovery (Adzuna, Remotive, Arbeitnow; filters, date posted, pagination, de-duplication, last-checked time, link check) · Saved jobs and Application Tracker (8 statuses, notes, history, reminders) · Resume Analyzer (PDF/DOCX/TXT, section extraction, matched/missing skills, optional AI suggestions with explicit consent, Word download) · Interview Prep (general, job-specific, company; practise-and-feedback; clear labels for AI-generated vs curated) · Coding Practice (14 problems, Java + Python solutions, hints, test cases, progress) · Aptitude Practice (39 questions, timed tests, history) · AI Assistant · Privacy & data (export, delete) · Dark/light theme (navy + purple).

## 2. Technology
React 19 · TypeScript · Vite · Tailwind CSS 4 · React Router · Lucide · Recharts · Firebase Auth | Python 3.11+ · FastAPI · SQLAlchemy · Alembic · Pydantic · SQLite (local) / PostgreSQL (production) | Google Gemini | Pytest · Ruff · Vitest · Playwright · oxlint.

## 3. Folder structure
```
My-Job-Pilot-Complete/
├─ backend/        FastAPI app (app/), migrations (alembic/), tests/, scripts/, tools/, docs/ (API.md, OPERATIONS.md), Dockerfile
├─ frontend/       React app (src/pages, src/components, src/lib), tests/, e2e/, vercel.json
├─ render.yaml     Optional Render blueprint
├─ README.md  TEST_REPORT.md
```

## 4. Prerequisites
Python 3.11+ (3.12 recommended), Node.js 20.19+ , Git. Optional keys: Gemini, Adzuna, Firebase project.

## 5–10. Local setup on Windows (two terminals)
**Terminal 1 — backend** (folder `backend`):
```
py -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload --port 8000
```
Check http://127.0.0.1:8000/api/health → `{"status":"ok",...}`. Tables are created automatically in local mode (see Database below).

**Terminal 2 — frontend** (folder `frontend`):
```
npm ci
copy .env.example .env.local
npm run dev
```
Open http://localhost:5173 and choose “Continue as local test user”. Use `npm ci` so `package.json` and `package-lock.json` remain reproducible.

### Environment variables
Backend `backend/.env` (see `.env.example`): `APP_ENV`, `AUTH_MODE` (`dev` locally, `firebase` in production), `FRONTEND_ORIGINS`, `DATABASE_URL`, `GEMINI_API_KEY`, `GEMINI_MODEL`, `ADZUNA_APP_ID/KEY/COUNTRY`, `FIREBASE_CREDENTIALS_FILE`, `AUTO_CREATE_TABLES`, `AI_PROVIDER`, `MAX_RESUME_MB`.
Frontend `frontend/.env.local`: `VITE_AUTH_MODE`, `VITE_FIREBASE_*`, `VITE_API_BASE` (production only). **Never put the Gemini key in a frontend variable.**

### Database
Local: SQLite file, created automatically. Production: PostgreSQL, `AUTO_CREATE_TABLES=false`, migrations run with `alembic upgrade head` (the Docker image does this at start). Back up with `python scripts/backup_sqlite.py` (SQLite) or `pg_dump` (PostgreSQL). Details: `backend/docs/OPERATIONS.md`. If you have an old local `jobpilot.db` from an earlier version, delete it once.

### Firebase (Google sign-in)
1. Create a project at console.firebase.google.com → Authentication → enable **Google**.
2. Project settings → add a Web app; copy its config into `frontend/.env.local` and set `VITE_AUTH_MODE=firebase`.
3. Project settings → Service accounts → generate a private key JSON; **store it outside the project folder**, and set `FIREBASE_CREDENTIALS_FILE` to its path and `AUTH_MODE=firebase` in `backend/.env`.
4. Authentication → Settings → Authorized domains: add your Vercel domain.

### Gemini
Create a key at https://aistudio.google.com, put it in `backend/.env` as `GEMINI_API_KEY`. Check the model name and free-tier limits there; set `GEMINI_MODEL` if needed. Without a key, every AI feature shows a clear message and the rest works.

### Adzuna
Free keys at https://developer.adzuna.com → `ADZUNA_APP_ID`, `ADZUNA_APP_KEY`. Without them only Remotive (remote jobs) and Arbeitnow (mostly Europe) are searched. LinkedIn, Indeed, Naukri and Internshala are **not** integrated (no unrestricted public API).

## 11. Running tests
Backend (folder `backend`, venv active): `ruff check .` · `pytest` · `python tools/static_check.py`
Frontend (folder `frontend`): `npm run lint` · `npm run typecheck` · `npm run test` · `npm run build`
End-to-end: start both servers, `npx playwright install chromium` once, then `npm run e2e` in `frontend`.

## 12. Deployment
**Backend on Render:** New → Blueprint → select this repo (`render.yaml`), or create a Docker web service with root `backend`. Create a PostgreSQL database (check the plan: free databases may expire), then set env vars: `APP_ENV=production`, `AUTH_MODE=firebase`, `AUTO_CREATE_TABLES=false`, `DATABASE_URL`, `FRONTEND_ORIGINS=https://<your-vercel-domain>`, `GEMINI_API_KEY`, Firebase credentials (use a Render secret file and point `FIREBASE_CREDENTIALS_FILE` at it), optional Adzuna keys. Health check path: `/api/health`.
**Frontend on Vercel:** import the repo, root directory `frontend`, framework Vite, env vars `VITE_AUTH_MODE=firebase`, `VITE_FIREBASE_*`, `VITE_API_BASE=https://<your-render-service>.onrender.com`. `vercel.json` handles page refreshes.
Then test the live site: sign in, search jobs, save one, upload a resume, sign out. Nothing here was deployed or tested by the author.

## 13. Known limitations
Live Firebase, Gemini, Adzuna, production hosting and PostgreSQL deployments were not verified locally (see TEST_REPORT.md) · local Playwright coverage does not prove live integrations · rate limits/caches are in-memory (single instance) · the coding page does not run code · link-check cannot fully prevent DNS-rebinding between its check and fetch (each redirect hop is re-validated) · resume parsing of scanned/image PDFs is unsupported · content banks are a starter size (14 coding, 39 aptitude, 22 interview) · LinkedIn/Indeed/Naukri/Internshala not integrated · free hosting tiers have quotas and sleep.

## 14. Troubleshooting
- `ModuleNotFoundError` → venv not active (`venv\Scripts\activate`).
- Frontend shows “Cannot reach the server” → backend not running on port 8000.
- `npm ci` dependency error → send the full message and verify that `package-lock.json` matches `package.json`.
- AI says “not configured” → add `GEMINI_API_KEY` and restart the backend.
- Browser shows CORS error in production → set `FRONTEND_ORIGINS` to your exact Vercel URL.
- Old `jobpilot.db` errors about missing columns → delete the file and restart.

API reference: `backend/docs/API.md`.
