"""API tests (need: pip install -r requirements.txt; run: pytest). NOT yet run by the author of this scaffold."""
import io

from tests.conftest import as_user

A, B = as_user("alice"), as_user("bob")
JOB = {"source": "remotive", "title": "Python Developer", "company": "Acme", "url": "https://example.com/job/1",
       "location": "Remote", "skills": ["python"], "dedupe_key": "python developer|acme|remote"}


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_tracker_crud_and_history(client):
    r = client.post("/api/applications", json={"company": "Acme", "job_title": "Dev"}, headers=A)
    assert r.status_code == 201
    app_id = r.json()["id"]
    assert client.patch(f"/api/applications/{app_id}", json={"status": "interview", "notes": "Round 1"}, headers=A).json()["status"] == "interview"
    detail = client.get(f"/api/applications/{app_id}", headers=A).json()
    assert [e["to_status"] for e in detail["history"]] == ["saved", "interview"]
    assert client.delete(f"/api/applications/{app_id}", headers=A).status_code == 204
    assert client.get(f"/api/applications/{app_id}", headers=A).status_code == 404


def test_tracker_validation(client):
    assert client.post("/api/applications", json={"company": "  ", "job_title": "x"}, headers=A).status_code == 422
    assert client.post("/api/applications", json={"company": "A", "job_title": "B", "status": "bogus"}, headers=A).status_code == 422
    assert client.post("/api/applications", json={"company": "A", "job_title": "B", "job_url": "javascript:alert(1)"}, headers=A).status_code == 422
    assert client.post("/api/applications", json={"company": "A", "job_title": "B", "job_url": "ftp://example.com/job"}, headers=A).status_code == 422
    assert client.post("/api/applications", json={"company": "A", "job_title": "B", "job_url": "http://localhost/job"}, headers=A).status_code == 422
    assert client.post("/api/applications", json={"company": "A", "job_title": "B", "job_url": "http://127.0.0.1/job"}, headers=A).status_code == 422


def test_user_cannot_access_other_users_records(client):
    app_id = client.post("/api/applications", json={"company": "Secret", "job_title": "Hidden"}, headers=A).json()["id"]
    assert client.get(f"/api/applications/{app_id}", headers=B).status_code == 404
    assert client.patch(f"/api/applications/{app_id}", json={"notes": "hack"}, headers=B).status_code == 404
    assert client.delete(f"/api/applications/{app_id}", headers=B).status_code == 404
    assert all(x["id"] != app_id for x in client.get("/api/applications", headers=B).json())


def test_save_job_creates_tracker_record_once(client):
    h = as_user("carol")
    assert client.post("/api/jobs/saved", json=JOB, headers=h).status_code == 201
    assert client.post("/api/jobs/saved", json=JOB, headers=h).status_code == 201  # duplicate -> same row
    assert len(client.get("/api/jobs/saved", headers=h).json()) == 1
    apps = client.get("/api/applications", headers=h).json()
    assert len(apps) == 1 and apps[0]["status"] == "saved"


def test_save_job_rejects_unsafe_urls(client):
    h = as_user("unsafe")
    unsafe_jobs = (
        {**JOB, "url": "javascript:alert(1)"},
        {**JOB, "url": "ftp://example.com/job"},
        {**JOB, "url": "http://localhost/job"},
        {**JOB, "url": "http://127.0.0.1/job"},
    )
    for unsafe in unsafe_jobs:
        assert client.post("/api/jobs/saved", json=unsafe, headers=h).status_code == 422
    assert client.get("/api/jobs/saved", headers=h).json() == []


def test_mark_applied_only_on_user_action(client):
    h = as_user("dave")
    client.post("/api/jobs/saved", json=JOB, headers=h)
    assert client.get("/api/applications", headers=h).json()[0]["status"] == "saved"   # saving never marks applied
    assert client.post("/api/jobs/applied", json=JOB, headers=h).status_code == 201
    app = client.get("/api/applications", headers=h).json()[0]
    assert app["status"] == "applied" and app["applied_on"]


def test_resume_rejects_bad_uploads(client):
    jd = "Python developer needed with SQL and Git experience for a junior role."
    def post(name, data):
        return client.post("/api/resume/analyze", headers=A, data={"job_description": jd, "use_ai": "false"},
                           files={"file": (name, io.BytesIO(data), "application/octet-stream")})
    assert post("cv.exe", b"hello").status_code == 422
    assert post("cv.pdf", b"").status_code == 422
    assert post("cv.pdf", b"not really a pdf").status_code == 422
    assert post("cv.docx", b"PK\x03\x04garbage").status_code == 422
    r = client.post("/api/resume/analyze", headers=A, data={"job_description": "", "use_ai": "false"},
                    files={"file": ("cv.pdf", io.BytesIO(b"%PDF-1.4"), "application/pdf")})
    assert r.status_code == 422


def test_ai_unavailable_without_key(client):
    r = client.post("/api/ai/chat", json={"message": "hi"}, headers=A)
    assert r.status_code == 503 and "GEMINI_API_KEY" in r.json()["detail"]


def test_aptitude_flow_hides_then_reveals_answers(client):
    qs = client.get("/api/practice/aptitude/questions?n=3", headers=A).json()
    assert all("answer" not in q for q in qs["questions"])
    r = client.post("/api/practice/aptitude/submit", headers=A,
                    json={"session_id": qs["session_id"], "answers": {qs["questions"][0]["id"]: 0}})
    assert r.status_code == 200 and "explanation" in r.json()["results"][0]
    assert client.get("/api/practice/aptitude/history", headers=A).json()["total_attempted"] >= 1


def test_coding_solution_is_separate_endpoint(client):
    p = client.get("/api/practice/coding", headers=A).json()[0]
    assert "python" not in p and "java" not in p
    sol = client.get(f"/api/practice/coding/{p['id']}/solution", headers=A).json()
    assert "python" in sol and "java" in sol


def test_dashboard_empty_state_has_no_fake_data(client):
    d = client.get("/api/me/dashboard", headers=as_user("newbie")).json()
    assert d["applications"]["total"] == 0 and d["resume"] is None and d["saved_jobs"]["total"] == 0


def test_upcoming_and_dashboard_reminders(client):
    from datetime import date, timedelta
    h = as_user("erin")
    soon = (date.today() + timedelta(days=2)).isoformat()
    client.post("/api/applications", json={"company": "Soon Co", "job_title": "Dev", "reminder_date": soon}, headers=h)
    client.post("/api/applications", json={"company": "No Date", "job_title": "Dev"}, headers=h)
    up = client.get("/api/applications/upcoming", headers=h).json()
    assert [a["company"] for a in up] == ["Soon Co"]
    assert client.get("/api/me/dashboard", headers=h).json()["upcoming"][0]["company"] == "Soon Co"


def test_export_and_delete_my_data(client):
    h, other = as_user("frank"), as_user("gina")
    client.post("/api/applications", json={"company": "Mine", "job_title": "X"}, headers=h)
    client.post("/api/applications", json={"company": "Hers", "job_title": "Y"}, headers=other)
    exported = client.get("/api/me/export", headers=h)
    assert exported.status_code == 200 and "attachment" in exported.headers["content-disposition"]
    body = exported.json()
    assert [a["company"] for a in body["applications"]] == ["Mine"]  # never another user's data
    assert client.delete("/api/me/data", headers=h).status_code == 422          # needs confirmation
    assert client.delete("/api/me/data?confirm=DELETE", headers=h).status_code == 200
    assert client.get("/api/applications", headers=h).json() == []
    assert len(client.get("/api/applications", headers=other).json()) == 1       # others untouched


def test_docx_export_endpoint(client):
    r = client.post("/api/resume/export-docx", json={"text": "SKILLS\n- Python"}, headers=A)
    assert r.status_code == 200 and r.content.startswith(b"PK")
    assert client.post("/api/resume/export-docx", json={"text": ""}, headers=A).status_code == 422


def test_rate_limit_returns_429(client, monkeypatch):
    from app.core.ratelimit import limiter
    from app.routers import jobs
    limiter.reset()

    async def mocked_check_link(url):
        return {"status": "ok", "detail": "The link responds."}

    monkeypatch.setattr(jobs, "check_link", mocked_check_link)
    h = as_user("hank")
    codes = [client.post("/api/jobs/check-link", json={"url": "https://example.com/job"}, headers=h).status_code for _ in range(22)]
    assert 429 in codes and codes[0] == 200
    limiter.reset()


def test_coding_progress_and_test_cases(client):
    h = as_user("ivy")
    first = client.get("/api/practice/coding", headers=h).json()[0]
    assert first["test_cases"]
    client.post(f"/api/practice/coding/{first['id']}/solved", headers=h)
    prog = {t["topic"]: t for t in client.get("/api/practice/coding/progress", headers=h).json()}
    assert prog[first["topic"]]["solved"] == 1


def test_security_headers(client):
    r = client.get("/api/health")
    assert r.headers["x-content-type-options"] == "nosniff" and r.headers["cache-control"] == "no-store"
