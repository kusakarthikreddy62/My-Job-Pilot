# API reference

All endpoints except `/api/health` require sign-in (Firebase ID token in `Authorization: Bearer …`; local dev mode uses an `X-Dev-User` header and is refused in production).
Interactive docs are served at `/docs` only when `APP_ENV` is not `production`.

| Method | Path | Notes | Rate limit (per user) |
|---|---|---|---|
| POST | `/api/ai/chat` |  | — |
| GET | `/api/applications` |  | — |
| POST | `/api/applications` |  | — |
| GET | `/api/applications/upcoming` | Applications with a reminder or interview date today or later (the user's own dates). | — |
| DELETE | `/api/applications/{app_id}` |  | — |
| GET | `/api/applications/{app_id}` |  | — |
| PATCH | `/api/applications/{app_id}` |  | — |
| GET | `/api/health` | Service status (no sign-in needed). | — |
| POST | `/api/interview/company` |  | — |
| POST | `/api/interview/feedback` | Optional AI review of the user's own practice answer. The text is sent to the AI provider only when the user clicks. | — |
| GET | `/api/interview/general` |  | — |
| POST | `/api/interview/job-specific` |  | — |
| POST | `/api/jobs/applied` | Called only when the user clicks 'I applied'. Nothing is ever submitted on the user's behalf. | — |
| POST | `/api/jobs/check-link` |  | — |
| GET | `/api/jobs/saved` |  | — |
| POST | `/api/jobs/saved` |  | — |
| DELETE | `/api/jobs/saved/{job_id}` |  | — |
| GET | `/api/jobs/search` |  | — |
| GET | `/api/me/dashboard` | Real numbers only. A new user gets zeros and nulls, which the UI shows as empty states. | — |
| DELETE | `/api/me/data` | Permanently deletes all of the user's stored data. Requires ?confirm=DELETE. | — |
| GET | `/api/me/export` | Everything stored about the signed-in user, as a JSON download. Resumes are never stored, so none are included. | — |
| GET | `/api/me/preferences` |  | — |
| PUT | `/api/me/preferences` |  | — |
| GET | `/api/practice/aptitude/history` |  | — |
| GET | `/api/practice/aptitude/meta` |  | — |
| GET | `/api/practice/aptitude/questions` |  | — |
| POST | `/api/practice/aptitude/submit` |  | — |
| GET | `/api/practice/coding` |  | — |
| GET | `/api/practice/coding/meta` |  | — |
| GET | `/api/practice/coding/progress` |  | — |
| GET | `/api/practice/coding/{pid}` |  | — |
| GET | `/api/practice/coding/{pid}/solution` |  | — |
| POST | `/api/practice/coding/{pid}/solved` |  | — |
| POST | `/api/practice/reviewed` | Records that the user reviewed an interview question (progress tracking). | — |
| POST | `/api/resume/analyze` |  | — |
| POST | `/api/resume/export-docx` | Builds a .docx from the user's edited draft. Nothing is stored. | — |
| DELETE | `/api/resume/history` | Removes the stored analysis summaries (job title, score, date). Resume files are never stored. | — |
