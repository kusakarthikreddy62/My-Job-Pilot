# Test report — actual results only

**Environment:** sandbox with Python 3.12, Java 21, Node 22, **no internet access**. Packages that could not be installed there: FastAPI, Starlette, SQLAlchemy, Alembic, Pydantic, httpx, pytest, ruff, PyMuPDF, firebase-admin, and every npm package. Therefore **the application as a whole (server + database + browser) has not been started or exercised.** Nothing below should be read as "the app works end to end".

## 0. Evidence read from the author's own machine (folder uploaded after the first delivery)
Read directly from the uploaded zip, not re-run here:
- `backend/.pytest_cache`: **60 tests collected, `lastfailed` is empty** (no recorded failures in the last run). 60 equals the size of the earlier build's suite (17 API + 29 logic + 9 ops + 5 coding), so the earlier backend — including the FastAPI API tests and the database layer — appears to pass on a real installation. (A cache file is evidence, not a log; the run itself was not seen.)
- `backend/.ruff_cache/0.17.8`: Ruff was run. The folder contains Ruff-style fixes (`datetime.UTC`, `re.IGNORECASE`, import order, unused imports, stricter handling of empty/invalid Firebase tokens). Those edits were merged into this version (see the changes list in the delivery note).
- `frontend/node_modules`: installed with **firebase 13.5.1, lucide-react 1.94.0, react-router-dom 7.18.8, recharts 3.11.3, vite 8.4.4, typescript 7.0.2**. `package.json` now uses these versions. All 30 lucide icon names, 10 react-router names and 7 recharts names imported by the code were checked against the installed type definitions: **none missing**.
- **No evidence** that `tsc`, `vite build`, vitest or Playwright were ever run: no build output, no vitest/Playwright/testing-library in `node_modules`.

## 1. Commands that were run, and results

| # | Command (folder `backend`) | Result |
|---|---|---|
| 1 | `PYTHONPATH=. python -m unittest tests.test_ops tests.test_logic tests.test_coding_content` | **Ran 48 tests — OK** (also run verbosely: 48 individual passes) |
| 2 | `python tools/static_check.py` | **No problems found** (unused imports, names used but never defined, and an import-smoke of every `app.*` module with third-party packages stubbed). It found 3 real unused imports on its first run; they were fixed and the check re-run. |
| 3 | `python -m compileall -q app tests scripts alembic` | OK |
| 4 | Migration/model column comparison script | `saved_jobs`, `applications`, `application_events`, `practice_attempts`, `resume_runs` match 0001; `preferences` (uid, data) matched by eye. Migration 0002 only updates data and adds two indexes that mirror `models.py`. |
| 5 | Secret scan (`grep` for Google/OpenAI/GitHub key patterns and private-key headers) over the whole folder | none found |
| 6 | Bracket-balance script over all `.ts`/`.tsx` files | no unbalanced brackets (a very weak check, **not** a type check) |
| 6b | Import-name check against the user's installed lucide-react / react-router-dom / recharts | all names exist |
| 7 | `node --experimental-strip-types` check of `frontend/src/lib/format.ts` (earlier build) | OK |

### What the 48 tests cover
- **Coding bank:** every one of the 14 Python solutions executed against its test cases; every Java solution compiled and run with Java 21 against its checks; all topics covered; solutions and hidden tests not exposed by the public view; test cases exposed.
- **Aptitude bank:** 29 of 39 questions have a formula that is recomputed and compared to the marked option, and no other option may also equal the result. This check **caught a wrongly keyed answer (qa-19) that I wrote**; it was fixed. The other 10 (verbal, syllogism, blood relation) have no formula and were reviewed by hand only.
- **Interview bank:** every entry complete, every topic covered, provenance labels present.
- **Job logic:** HTML cleaning; missing salary/location stay empty; unsafe URLs rejected; duplicate detection across sources; stale flag; filters; date-posted filter (unknown dates excluded); pagination (clamping, empty list); Remotive/Arbeitnow/Adzuna payload parsers incl. empty/malformed entries.
- **Resume logic:** skill extraction (java vs javascript, ambiguous words, aliases); matcher scoring; formatting issues; section extraction and missing-information list; anti-invention check; upload validation for PDF/DOCX/TXT (empty, wrong extension, fake content, binary .txt, too large, too little text).
- **Dashboard rules:** next actions derived only from real counts.
- **Infrastructure helpers:** rate limiter, database URL normalization, AI-response JSON parsing, DOCX export round trip, SQLite backup + rotation.

## 2. Written but NOT run (requires installing the requirements)
- `backend/tests/test_api.py` and `backend/tests/test_auth_and_flows.py` (≈ 30 tests): tracker CRUD and user isolation, all 8 statuses and rejection of the old one, save/applied flow, upload rejection, AI consent requirement, TXT analysis without AI, history deletion, export/delete of own data without touching other users, reminders, rate-limit 429, DOCX endpoint, coding progress, security headers, pagination with one failing provider, dashboard activity, **Firebase auth boundary** (missing header, invalid/expired token, valid token ignores spoofed header, initialization failure denies access, dev auth refused in production, production config rejects dev auth).
- `ruff check .`
- Frontend: `npm run lint`, `npm run typecheck`, `npm run test` (component tests in `tests/ui.test.tsx`, helper tests), `npm run build`.
- Playwright (`e2e/smoke.spec.ts`): all pages open, tracker add/status/delete, aptitude test, coding solution hidden, resume consent gating, theme persistence, sign-out — on desktop and mobile profiles.
- `alembic upgrade head` on empty SQLite and PostgreSQL; backup/restore against PostgreSQL; Docker build.

## 3. Integrations that could not be verified
Adzuna, Remotive and Arbeitnow live responses · Gemini calls (model name, JSON mode, quotas) · Firebase sign-in and token verification · PDF extraction with real files (PyMuPDF) · deployment on Vercel/Render.

## 4. Known risks to expect on first run
- The React/TypeScript code has **never been compiled**; expect some type errors or small runtime errors on the first `npm run typecheck` / `npm run dev`.
- `react-router-dom`, `recharts`, `firebase`, `lucide-react` now use the versions that really installed on the author's machine. The dev-only packages (`vitest ^4`, `jsdom ^27`, `@testing-library/*`, `@playwright/test`) were still chosen without registry access and are not in the lockfile yet; the first `npm install` may report a peer conflict with Vite 8 — send the message if so.
- The hand-written Alembic migrations have never been executed.
- Not claimed secure or bug-free.
