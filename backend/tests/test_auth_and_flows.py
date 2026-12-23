"""Authentication, consent, status and pagination tests. Need the installed requirements (`pytest`). Not run in the authoring sandbox."""
import asyncio
import io
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi import HTTPException

from tests.conftest import as_user

A = as_user("alice")


class _S:
    def __init__(self, auth_mode="firebase", production=True):
        self.auth_mode = auth_mode
        self.is_production = production
        self.firebase_credentials_file = ""


def test_firebase_missing_header_is_401(monkeypatch):
    from app.core import security
    monkeypatch.setattr(security, "get_settings", lambda: _S())
    with pytest.raises(HTTPException) as e:
        security.get_current_uid(authorization=None, x_dev_user="attacker")
    assert e.value.status_code == 401


def test_firebase_invalid_or_expired_token_is_401(monkeypatch, caplog):
    from app.core import security
    monkeypatch.setattr(security, "get_settings", lambda: _S())
    monkeypatch.setattr(security, "_init_firebase", lambda: None)

    def boom(token):
        raise ValueError("expired")

    monkeypatch.setattr("firebase_admin.auth.verify_id_token", boom)
    with pytest.raises(HTTPException) as e:
        security.get_current_uid(authorization="Bearer abc", x_dev_user=None)
    assert e.value.status_code == 401 and "expired" not in e.value.detail  # no internal details leaked
    assert "Firebase ID token verification failed (ValueError)" in caplog.text
    assert "abc" not in caplog.text


def test_firebase_valid_token_uses_verified_uid_not_header(monkeypatch):
    from app.core import security
    monkeypatch.setattr(security, "get_settings", lambda: _S())
    monkeypatch.setattr(security, "_init_firebase", lambda: None)
    monkeypatch.setattr("firebase_admin.auth.verify_id_token", lambda t: {"uid": "real-uid"})
    assert security.get_current_uid(authorization="Bearer good", x_dev_user="attacker") == "real-uid"


def test_firebase_init_failure_denies_access(monkeypatch, caplog):
    from app.core import security
    monkeypatch.setattr(security, "get_settings", lambda: _S())

    def fail():
        raise RuntimeError("no credentials")

    monkeypatch.setattr(security, "_init_firebase", fail)
    with pytest.raises(HTTPException) as e:
        security.get_current_uid(authorization="Bearer good", x_dev_user=None)
    assert e.value.status_code == 401
    assert "Firebase Admin initialization failed (RuntimeError)" in caplog.text
    assert "no credentials" not in caplog.text


def test_firebase_initialization_is_thread_safe(monkeypatch):
    import firebase_admin

    from app.core import security

    monkeypatch.setattr(security, "get_settings", lambda: _S())
    monkeypatch.setattr(security, "_firebase_ready", False)
    start = threading.Barrier(8)
    entered_initialization = threading.Event()
    allow_initialization_to_finish = threading.Event()
    calls = 0
    calls_lock = threading.Lock()

    def initialize_app(_credential):
        nonlocal calls
        with calls_lock:
            calls += 1
        entered_initialization.set()
        if not allow_initialization_to_finish.wait(timeout=5):
            raise TimeoutError("test initialization timed out")

    monkeypatch.setattr(firebase_admin, "initialize_app", initialize_app)

    def initialize():
        start.wait(timeout=5)
        security._init_firebase()

    with ThreadPoolExecutor(max_workers=8) as executor:
        futures = [executor.submit(initialize) for _ in range(8)]
        assert entered_initialization.wait(timeout=5)
        time.sleep(0.05)
        allow_initialization_to_finish.set()
        for future in futures:
            future.result(timeout=5)

    assert calls == 1
    assert security._firebase_ready is True


def test_firebase_initialization_failure_can_be_retried(monkeypatch):
    import firebase_admin

    from app.core import security

    monkeypatch.setattr(security, "get_settings", lambda: _S())
    monkeypatch.setattr(security, "_firebase_ready", False)

    def fail_initialization(_credential):
        raise RuntimeError("temporary initialization failure")

    monkeypatch.setattr(firebase_admin, "initialize_app", fail_initialization)

    with pytest.raises(RuntimeError, match="temporary initialization failure"):
        security._init_firebase()

    assert security._firebase_ready is False

    successful_calls = 0

    def initialize_successfully(_credential):
        nonlocal successful_calls
        successful_calls += 1

    monkeypatch.setattr(firebase_admin, "initialize_app", initialize_successfully)
    security._init_firebase()

    assert successful_calls == 1
    assert security._firebase_ready is True


def test_concurrent_preferences_and_saved_jobs_use_same_firebase_identity(client, monkeypatch):
    import firebase_admin

    from app.core import security

    monkeypatch.setattr(security, "get_settings", lambda: _S())
    monkeypatch.setattr(security, "_firebase_ready", False)
    initialization_started = threading.Event()
    allow_initialization_to_finish = threading.Event()
    calls = 0
    calls_lock = threading.Lock()

    def initialize_app(_credential):
        nonlocal calls
        with calls_lock:
            calls += 1
        initialization_started.set()
        if not allow_initialization_to_finish.wait(timeout=5):
            raise TimeoutError("test initialization timed out")

    verified_tokens = []

    def verify_id_token(token):
        verified_tokens.append(token)
        return {"uid": "shared-user"}

    class ObservedLock:
        def __init__(self):
            self._lock = threading.Lock()
            self._attempts = 0
            self._attempts_lock = threading.Lock()
            self.second_acquire_attempted = threading.Event()

        def __enter__(self):
            with self._attempts_lock:
                self._attempts += 1
                if self._attempts == 2:
                    self.second_acquire_attempted.set()
            if not self._lock.acquire(timeout=5):
                raise TimeoutError("test lock acquisition timed out")
            return self

        def __exit__(self, _exc_type, _exc_value, _traceback):
            self._lock.release()

    observed_lock = ObservedLock()
    monkeypatch.setattr(security, "_firebase_init_lock", observed_lock)
    monkeypatch.setattr(firebase_admin, "initialize_app", initialize_app)
    monkeypatch.setattr("firebase_admin.auth.verify_id_token", verify_id_token)
    start = threading.Barrier(2)
    headers = {"Authorization": "Bearer shared-test-token"}

    def get(path):
        start.wait(timeout=5)
        return client.get(path, headers=headers)

    with ThreadPoolExecutor(max_workers=2) as executor:
        preferences = executor.submit(get, "/api/me/preferences")
        saved_jobs = executor.submit(get, "/api/jobs/saved")
        try:
            assert initialization_started.wait(timeout=5)
            assert observed_lock.second_acquire_attempted.wait(timeout=5)
        finally:
            allow_initialization_to_finish.set()
        preference_response = preferences.result(timeout=10)
        saved_jobs_response = saved_jobs.result(timeout=10)

    assert preference_response.status_code == 200
    assert saved_jobs_response.status_code == 200
    assert calls == 1
    assert verified_tokens == ["shared-test-token", "shared-test-token"]


def test_dev_auth_refused_in_production(monkeypatch):
    from app.core import security
    monkeypatch.setattr(security, "get_settings", lambda: _S(auth_mode="dev", production=True))
    with pytest.raises(HTTPException) as e:
        security.get_current_uid(authorization=None, x_dev_user=None)
    assert e.value.status_code == 500


def test_production_config_rejects_dev_auth(monkeypatch):
    from app.core import config
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("AUTH_MODE", "dev")
    config.get_settings.cache_clear()
    with pytest.raises(RuntimeError):
        config.get_settings()
    monkeypatch.undo()
    config.get_settings.cache_clear()


def test_protected_routes_need_identity_in_firebase_mode(client, monkeypatch):
    from app.core import security
    monkeypatch.setattr(security, "get_settings", lambda: _S())
    for path in ("/api/applications", "/api/jobs/saved", "/api/me/dashboard", "/api/practice/coding"):
        assert client.get(path).status_code == 401, path


def test_new_statuses_accepted_and_old_one_rejected(client):
    for s in ("saved", "interested", "applied", "assessment", "interview", "offer", "rejected", "withdrawn"):
        assert client.post("/api/applications", json={"company": "C", "job_title": "T", "status": s}, headers=A).status_code == 201, s
    assert client.post("/api/applications", json={"company": "C", "job_title": "T", "status": "selected"}, headers=A).status_code == 422


def test_resume_ai_requires_consent(client):
    jd = "Python developer needed with SQL and Git experience for a junior role."
    r = client.post("/api/resume/analyze", headers=A, data={"job_description": jd, "use_ai": "true", "ai_consent": "false"},
                    files={"file": ("cv.txt", io.BytesIO(b"x" * 50), "text/plain")})
    assert r.status_code == 422 and "agree" in r.json()["detail"]


def test_resume_txt_analysis_without_ai_sends_nothing_out(client):
    resume = ("Priya Sharma\npriya@example.com +91 98765 43210\nEDUCATION\nB.Sc Computer Science 2025\nSKILLS\nPython SQL Git\n"
              "PROJECTS\n- Built an attendance tracker in Python used by 120 students\nEXPERIENCE\n- Intern at Acme maintaining Excel reports for 3 months\n")
    jd = "We need a Python developer with SQL, Django and Docker knowledge. Git is required."
    r = client.post("/api/resume/analyze", headers=A, data={"job_description": jd, "use_ai": "false"},
                    files={"file": ("cv.txt", io.BytesIO(resume.encode()), "text/plain")})
    body = r.json()
    assert r.status_code == 200 and body["ai_used"] is False and body["suggestions"] == []
    assert "python" in body["matching_skills"] and "docker" in body["missing_skills"]
    assert "education" in body["extracted"]
    assert client.delete("/api/resume/history", headers=A).json()["deleted"] >= 1


def test_job_search_pagination_and_provider_failure_isolated(client, monkeypatch):
    from app.services import job_sources
    from app.services.normalize import build_job

    async def good(q, **_):
        return [build_job(source="fake", external_id=i, title=f"Dev {i}", company=f"Co {i}", location="Remote",
                          url=f"https://example.com/{i}", description="python", posted=None) for i in range(45)]

    async def bad(q, **_):
        raise RuntimeError("quota")

    monkeypatch.setattr(job_sources, "SOURCES", {"fake": good, "broken": bad})
    monkeypatch.setitem(job_sources.ATTRIBUTION, "fake", "Jobs via Fake")
    monkeypatch.setitem(job_sources.ATTRIBUTION, "broken", "x")
    job_sources._cache.clear()
    r = client.get("/api/jobs/search?q=dev&page=2&page_size=20", headers=as_user("pager")).json()
    assert r["total"] == 45 and r["pages"] == 3 and len(r["jobs"]) == 20
    assert {s["source"]: s["ok"] for s in r["sources"]} == {"fake": True, "broken": False}
    assert all(j["last_checked"] for j in r["jobs"])


def test_search_preserves_partial_results_and_other_provider_results(monkeypatch):
    from app.services import job_sources
    from app.services.normalize import build_job

    partial_calls = []

    async def partial(q, **_):
        partial_calls.append(q)
        job = build_job(
            source="adzuna", external_id=1, title="Python Developer", company="Acme",
            location="Hyderabad", url="https://example.com/1", description="Python",
            posted="2026-12-01T00:00:00Z",
        )
        raise job_sources.PartialProviderResult([job], "Partial results; later page unavailable")

    async def other(q, **_):
        return [build_job(
            source="remotive", external_id=2, title="Remote Python Developer", company="Beta",
            location="Worldwide", url="https://example.com/2", description="Python remote",
            posted="2026-12-02T00:00:00Z", remote_flag=True,
        )]

    monkeypatch.setattr(job_sources, "SOURCES", {"adzuna": partial, "remotive": other})
    monkeypatch.setitem(job_sources.ATTRIBUTION, "adzuna", "Jobs via Adzuna")
    monkeypatch.setitem(job_sources.ATTRIBUTION, "remotive", "Jobs via Remotive")
    job_sources._cache.clear()

    first = asyncio.run(job_sources.search_jobs(q="python"))
    second = asyncio.run(job_sources.search_jobs(q="python"))

    assert len(first["jobs"]) >= 1
    assert {job["source"] for job in first["jobs"]} >= {"adzuna", "remotive"}
    assert any(source["source"] == "adzuna" and source["ok"] is False
               and source["count"] == 1 for source in first["sources"])
    assert len(partial_calls) == 2
    partial_key = job_sources._provider_cache_key(
        "adzuna", "python", None, None, None, None, None, None, None, False
    )
    assert partial_key not in job_sources._cache
    assert second["total"] == first["total"]


def test_cache_capacity_expiry_and_eviction(monkeypatch):
    from app.services import job_sources

    job_sources._cache.clear()
    now = 1000.0
    job_sources._cache_put("expired", now - job_sources.CACHE_TTL, [])
    job_sources._purge_expired_cache(now)
    assert "expired" not in job_sources._cache

    for i in range(job_sources.CACHE_MAX + 5):
        job_sources._cache_put(f"key-{i}", 2000.0 + i, [])

    assert len(job_sources._cache) == job_sources.CACHE_MAX
    assert "key-0" not in job_sources._cache
    assert f"key-{job_sources.CACHE_MAX + 4}" in job_sources._cache
    job_sources._cache.clear()


def test_country_and_credentials_change_cache_keys(monkeypatch):
    from app.services import job_sources

    class S:
        adzuna_country = "in"
        adzuna_app_id = "secret-id"
        adzuna_app_key = "secret-key"

    monkeypatch.setattr(job_sources, "get_settings", lambda: S())
    key_in = job_sources._provider_cache_key("adzuna", "python", "Hyderabad", None, None, None, None, None, None, False)

    S.adzuna_country = "gb"
    key_gb = job_sources._provider_cache_key("adzuna", "python", "Hyderabad", None, None, None, None, None, None, False)
    S.adzuna_app_key = "changed-secret"
    key_changed = job_sources._provider_cache_key("adzuna", "python", "Hyderabad", None, None, None, None, None, None, False)

    assert key_in != key_gb
    assert key_gb != key_changed
    assert "secret-id" not in key_changed
    assert "secret-key" not in key_changed


def test_cached_job_crosses_stale_boundary(monkeypatch):
    from datetime import UTC, datetime, timedelta

    from app.services import job_sources
    from app.services.normalize import build_job

    async def dated(q, **_):
        return [build_job(
            source="fake", external_id=1, title="Developer", company="A",
            location="Remote", url="https://example.com/1", description="python",
            posted=(datetime.now(UTC) - timedelta(days=59)).isoformat(), remote_flag=True,
        )]

    monkeypatch.setattr(job_sources, "SOURCES", {"fake": dated})
    monkeypatch.setitem(job_sources.ATTRIBUTION, "fake", "Jobs via Fake")
    job_sources._cache.clear()

    first = asyncio.run(job_sources.search_jobs(q="python"))
    assert first["jobs"][0]["possibly_expired"] is False

    cache_key = next(iter(job_sources._cache))
    cached_at, jobs = job_sources._cache[cache_key]
    stale_jobs = [dict(jobs[0])]
    stale_jobs[0]["posted_at"] = (datetime.now(UTC) - timedelta(days=61)).isoformat()
    job_sources._cache[cache_key] = (cached_at, stale_jobs)

    refreshed = asyncio.run(job_sources.search_jobs(q="python"))
    assert refreshed["jobs"][0]["possibly_expired"] is True


def test_unknown_date_cached_job_remains_visible(monkeypatch):
    from app.services import job_sources
    from app.services.normalize import build_job

    async def unknown(q, **_):
        return [build_job(
            source="fake", external_id=1, title="Developer", company="A",
            location="Remote", url="https://example.com/1", description="python",
            posted=None, remote_flag=True,
        )]

    monkeypatch.setattr(job_sources, "SOURCES", {"fake": unknown})
    monkeypatch.setitem(job_sources.ATTRIBUTION, "fake", "Jobs via Fake")
    job_sources._cache.clear()

    result = asyncio.run(job_sources.search_jobs(q="python", exclude_expired=True))
    assert len(result["jobs"]) == 1
    assert result["jobs"][0]["possibly_expired"] is False
    job_sources._cache.clear()


def test_job_search_exclude_expired_is_optional(client, monkeypatch):
    from datetime import UTC, datetime, timedelta

    from app.services import job_sources
    from app.services.normalize import build_job

    async def dated(q, **_):
        now = datetime.now(UTC)
        fresh = build_job(
            source="fake", external_id=1, title="Fresh Developer", company="A",
            location="Remote", url="https://example.com/fresh", description="python",
            posted=(now - timedelta(days=30)).isoformat(), remote_flag=True,
        )
        expired = build_job(
            source="fake", external_id=2, title="Expired Developer", company="B",
            location="Remote", url="https://example.com/expired", description="python",
            posted=(now - timedelta(days=61)).isoformat(), remote_flag=True,
        )
        return [fresh, expired]

    monkeypatch.setattr(job_sources, "SOURCES", {"fake": dated})
    monkeypatch.setitem(job_sources.ATTRIBUTION, "fake", "Jobs via Fake")
    job_sources._cache.clear()

    default = client.get("/api/jobs/search?q=developer&page=1&page_size=20", headers=A).json()
    excluded = client.get("/api/jobs/search?q=developer&exclude_expired=true&page=1&page_size=20", headers=A).json()

    assert {job["title"] for job in default["jobs"]} == {"Fresh Developer", "Expired Developer"}
    assert {job["title"] for job in excluded["jobs"]} == {"Fresh Developer"}


def test_job_search_ranks_exact_matches_before_partial_matches(client, monkeypatch):
    from app.services import job_sources
    from app.services.normalize import build_job

    async def ranked(q, **_):
        exact_old = build_job(
            source="fake", external_id=1, title="Python Developer", company="Acme",
            location="Hyderabad", url="https://example.com/1", description="Python",
            posted="2026-01-01T00:00:00Z",
        )
        partial_new = build_job(
            source="fake", external_id=2, title="Senior Python Engineer", company="Beta",
            location="Hyderabad", url="https://example.com/2", description="Python backend",
            posted="2026-12-01T00:00:00Z",
        )
        unrelated = build_job(
            source="fake", external_id=3, title="Sales Executive", company="Gamma",
            location="Mumbai", url="https://example.com/3", description="Customer accounts",
            posted="2026-12-20T00:00:00Z",
        )
        return [partial_new, unrelated, exact_old]

    monkeypatch.setattr(job_sources, "SOURCES", {"fake": ranked})
    monkeypatch.setitem(job_sources.ATTRIBUTION, "fake", "Jobs via Fake")
    job_sources._cache.clear()

    r = client.get("/api/jobs/search?q=Python%20Developer&page=1&page_size=20", headers=A).json()

    assert [j["title"] for j in r["jobs"]] == ["Python Developer", "Senior Python Engineer"]
    assert r["total"] == 2


def test_dashboard_has_activity_and_next_actions_from_real_data(client):
    h = as_user("newcomer")
    d = client.get("/api/me/dashboard", headers=h).json()
    assert d["recent_activity"] == [] and len(d["next_actions"]) >= 1
    client.post("/api/applications", json={"company": "Zed", "job_title": "Dev"}, headers=h)
    assert "Zed" in client.get("/api/me/dashboard", headers=h).json()["recent_activity"][0]["text"]


def test_interview_feedback_needs_ai(client):
    r = client.post("/api/interview/feedback", json={"question": "Tell me about yourself", "answer": "I am a student who builds apps."}, headers=A)
    assert r.status_code == 503


def test_adzuna_fetches_multiple_pages(monkeypatch):
    from app.services import job_sources

    class S:
        adzuna_app_id = "id"
        adzuna_app_key = "key"
        adzuna_country = "in"

    monkeypatch.setattr(job_sources, "get_settings", lambda: S())
    calls = []

    async def fake_get(url, params):
        calls.append(url)
        assert params["where"] == "Hyderabad"
        assert params["app_id"] == "id"
        assert params["app_key"] == "key"
        assert params["results_per_page"] == 50
        page = int(url.rsplit("/", 1)[1])
        results = [
            {"id": f"{page}-{i}", "title": f"Developer {i}", "company": {"display_name": "Acme"},
             "location": {"display_name": "Hyderabad"}, "redirect_url": f"https://example.com/{page}-{i}",
             "description": "Python", "created": "2026-12-01T00:00:00Z"}
            for i in range(50)
        ]
        return {"results": results}

    monkeypatch.setattr(job_sources, "_get_json", fake_get)

    jobs = asyncio.run(job_sources.fetch_adzuna("python", location="Hyderabad"))

    assert len(jobs) == 150
    assert [url.rsplit("/", 1)[1] for url in calls] == ["1", "2", "3"]


def test_adzuna_stops_on_empty_and_short_final_pages(monkeypatch):
    from app.services import job_sources

    class S:
        adzuna_app_id = "id"
        adzuna_app_key = "key"
        adzuna_country = "in"

    monkeypatch.setattr(job_sources, "get_settings", lambda: S())

    async def short_page(url, params):
        page = int(url.rsplit("/", 1)[1])
        if page == 1:
            results = [
                {"id": f"1-{i}", "title": "Developer", "company": {"display_name": "Acme"},
                 "location": {"display_name": "Hyderabad"}, "redirect_url": f"https://example.com/{i}",
                 "description": "Python", "created": None}
                for i in range(50)
            ]
            return {"results": results}
        return {"results": [
            {"id": "2-1", "title": "Developer", "company": {"display_name": "Acme"},
             "location": {"display_name": "Hyderabad"}, "redirect_url": "https://example.com/short",
             "description": "Python", "created": None}
        ]}

    monkeypatch.setattr(job_sources, "_get_json", short_page)

    jobs = asyncio.run(job_sources.fetch_adzuna("python"))

    assert len(jobs) == 51


def test_adzuna_empty_page_stops_without_requesting_more(monkeypatch):
    from app.services import job_sources

    class S:
        adzuna_app_id = "id"
        adzuna_app_key = "key"
        adzuna_country = "in"

    monkeypatch.setattr(job_sources, "get_settings", lambda: S())
    calls = []

    async def empty_page(url, params):
        calls.append(url)
        return {"results": []}

    monkeypatch.setattr(job_sources, "_get_json", empty_page)

    jobs = asyncio.run(job_sources.fetch_adzuna("python"))

    assert jobs == []
    assert len(calls) == 1


def test_adzuna_partial_result_on_later_page_timeout(monkeypatch):
    from app.services import job_sources

    class S:
        adzuna_app_id = "id"
        adzuna_app_key = "key"
        adzuna_country = "in"

    monkeypatch.setattr(job_sources, "get_settings", lambda: S())

    async def first_then_timeout(url, params):
        if url.endswith("/1"):
            return {"results": [
                {
                    "id": str(i), "title": "Python Developer", "company": {"display_name": "Acme"},
                    "location": {"display_name": "Hyderabad"}, "redirect_url": f"https://example.com/{i}",
                    "description": "Python", "created": "2026-12-01T00:00:00Z",
                }
                for i in range(50)
            ]}
        raise TimeoutError("timed out")

    monkeypatch.setattr(job_sources, "_get_json", first_then_timeout)

    with pytest.raises(job_sources.PartialProviderResult) as exc:
        asyncio.run(job_sources.fetch_adzuna("python", location="Hyderabad"))

    assert len(exc.value.jobs) == 50
    assert exc.value.jobs[0]["title"] == "Python Developer"
    assert exc.value.error == "Partial results; later page unavailable"


def test_adzuna_partial_result_on_later_page_429(monkeypatch):
    from app.services import job_sources

    class S:
        adzuna_app_id = "id"
        adzuna_app_key = "key"
        adzuna_country = "in"

    monkeypatch.setattr(job_sources, "get_settings", lambda: S())

    async def first_then_quota(url, params):
        if url.endswith("/1"):
            return {"results": [
                {
                    "id": str(i), "title": "Python Developer", "company": {"display_name": "Acme"},
                    "location": {"display_name": "Hyderabad"}, "redirect_url": f"https://example.com/{i}",
                    "description": "Python", "created": "2026-12-01T00:00:00Z",
                }
                for i in range(50)
            ]}
        raise RuntimeError("rate limit / quota reached")

    monkeypatch.setattr(job_sources, "_get_json", first_then_quota)

    with pytest.raises(job_sources.PartialProviderResult) as exc:
        asyncio.run(job_sources.fetch_adzuna("python"))

    assert len(exc.value.jobs) == 50
    assert exc.value.error == "Partial results; later page quota reached"


def test_adzuna_partial_result_on_malformed_later_page(monkeypatch):
    from app.services import job_sources

    class S:
        adzuna_app_id = "id"
        adzuna_app_key = "key"
        adzuna_country = "in"

    monkeypatch.setattr(job_sources, "get_settings", lambda: S())

    async def first_then_malformed(url, params):
        if url.endswith("/1"):
            return {"results": [
                {
                    "id": str(i), "title": "Python Developer", "company": {"display_name": "Acme"},
                    "location": {"display_name": "Hyderabad"}, "redirect_url": f"https://example.com/{i}",
                    "description": "Python", "created": "2026-12-01T00:00:00Z",
                }
                for i in range(50)
            ]}
        return ["malformed", "not", "a", "provider", "object"]

    monkeypatch.setattr(job_sources, "_get_json", first_then_malformed)

    with pytest.raises(job_sources.PartialProviderResult) as exc:
        asyncio.run(job_sources.fetch_adzuna("python"))

    assert len(exc.value.jobs) == 50
    assert exc.value.error == "Partial results; later page unavailable"


def test_adzuna_failure_is_propagated_for_source_isolation(monkeypatch):
    from app.services import job_sources

    class S:
        adzuna_app_id = "id"
        adzuna_app_key = "key"
        adzuna_country = "in"

    monkeypatch.setattr(job_sources, "get_settings", lambda: S())

    async def fail(url, params):
        raise RuntimeError("rate limit / quota reached")

    monkeypatch.setattr(job_sources, "_get_json", fail)

    with pytest.raises(RuntimeError, match="quota"):
        asyncio.run(job_sources.fetch_adzuna("python"))


def test_arbeitnow_partial_result_on_later_page_timeout(monkeypatch):
    from app.services import job_sources

    async def first_then_timeout(url, params):
        if url.endswith("page=1"):
            return {
                "data": [{
                    "slug": "job-1", "title": "Python Developer", "company_name": "Acme",
                    "location": "Berlin", "url": "https://example.com/1",
                    "description": "Python", "created_at": "2026-12-01T00:00:00Z",
                    "remote": False, "job_types": ["full time"], "tags": ["Python"],
                }],
                "links": {"next": "https://www.arbeitnow.com/api/job-board-api?page=2"},
            }
        raise TimeoutError("timed out")

    monkeypatch.setattr(job_sources, "_get_json", first_then_timeout)

    with pytest.raises(job_sources.PartialProviderResult) as exc:
        asyncio.run(job_sources.fetch_arbeitnow("python"))

    assert len(exc.value.jobs) == 1
    assert exc.value.jobs[0]["title"] == "Python Developer"
    assert exc.value.error == "Partial results; later page unavailable"


def test_arbeitnow_partial_result_on_later_page_429(monkeypatch):
    from app.services import job_sources

    async def first_then_quota(url, params):
        if url.endswith("page=1"):
            return {
                "data": [{
                    "slug": "job-1", "title": "Python Developer", "company_name": "Acme",
                    "location": "Berlin", "url": "https://example.com/1",
                    "description": "Python", "created_at": "2026-12-01T00:00:00Z",
                    "remote": False, "job_types": ["full time"], "tags": [],
                }],
                "links": {"next": "https://www.arbeitnow.com/api/job-board-api?page=2"},
            }
        raise RuntimeError("rate limit / quota reached")

    monkeypatch.setattr(job_sources, "_get_json", first_then_quota)

    with pytest.raises(job_sources.PartialProviderResult) as exc:
        asyncio.run(job_sources.fetch_arbeitnow("python"))

    assert len(exc.value.jobs) == 1
    assert exc.value.error == "Partial results; later page quota reached"


def test_arbeitnow_partial_result_on_malformed_later_page(monkeypatch):
    from app.services import job_sources

    async def first_then_malformed(url, params):
        if url.endswith("page=1"):
            return {
                "data": [{
                    "slug": "job-1", "title": "Python Developer", "company_name": "Acme",
                    "location": "Berlin", "url": "https://example.com/1",
                    "description": "Python", "created_at": "2026-12-01T00:00:00Z",
                    "remote": False, "job_types": ["full time"], "tags": [],
                }],
                "links": {"next": "https://www.arbeitnow.com/api/job-board-api?page=2"},
            }
        return ["malformed", "not", "a", "provider", "object"]

    monkeypatch.setattr(job_sources, "_get_json", first_then_malformed)

    with pytest.raises(job_sources.PartialProviderResult) as exc:
        asyncio.run(job_sources.fetch_arbeitnow("python"))

    assert len(exc.value.jobs) == 1
    assert exc.value.error == "Partial results; later page unavailable"


def test_arbeitnow_follows_next_pagination(monkeypatch):
    from app.services import job_sources

    calls = []

    async def fake_get(url, params):
        calls.append(url)
        page = "1" if url.endswith("page=1") else "2"
        return {
            "data": [{
                "slug": f"job-{page}", "title": f"Developer {page}", "company_name": "Acme",
                "location": "Berlin", "url": f"https://example.com/{page}",
                "description": "Python", "created_at": "2026-12-01T00:00:00Z",
                "remote": False, "job_types": ["full time"], "tags": ["Python"],
            }],
            "links": {"next": "https://www.arbeitnow.com/api/job-board-api?page=2" if page == "1" else None},
        }

    monkeypatch.setattr(job_sources, "_get_json", fake_get)

    jobs = asyncio.run(job_sources.fetch_arbeitnow("python"))

    assert len(jobs) == 2
    assert calls == [
        "https://www.arbeitnow.com/api/job-board-api?page=1",
        "https://www.arbeitnow.com/api/job-board-api?page=2",
    ]


def test_arbeitnow_missing_malformed_and_loop_next_links(monkeypatch):
    from app.services import job_sources

    cases = [
        {"links": {}},
        {"links": {"next": "http://evil.example/api?page=2"}},
        {"links": {"next": "https://www.arbeitnow.com/api/job-board-api?page=1"}},
    ]

    for payload_links in cases:
        calls = []

        async def fake_get(url, params, calls=calls, payload_links=payload_links):
            calls.append(url)
            payload = {
                "data": [{
                    "slug": "job-1", "title": "Developer", "company_name": "Acme",
                    "location": "Berlin", "url": "https://example.com/1",
                    "description": "Python", "created_at": "2026-12-01T00:00:00Z",
                    "remote": False, "job_types": ["full time"], "tags": [],
                }],
                **payload_links,
            }
            return payload

        monkeypatch.setattr(job_sources, "_get_json", fake_get)
        jobs = asyncio.run(job_sources.fetch_arbeitnow("python"))

        assert len(jobs) == 1
        assert len(calls) == 1


def test_arbeitnow_maximum_page_limit(monkeypatch):
    from app.services import job_sources

    calls = []

    async def fake_get(url, params):
        calls.append(url)
        page = int(url.rsplit("=", 1)[1])
        return {
            "data": [{
                "slug": f"job-{page}", "title": f"Developer {page}", "company_name": "Acme",
                "location": "Berlin", "url": f"https://example.com/{page}",
                "description": "Python", "created_at": "2026-12-01T00:00:00Z",
                "remote": False, "job_types": ["full time"], "tags": [],
            }],
            "links": {"next": f"https://www.arbeitnow.com/api/job-board-api?page={page + 1}"},
        }

    monkeypatch.setattr(job_sources, "_get_json", fake_get)

    jobs = asyncio.run(job_sources.fetch_arbeitnow("python"))

    assert len(jobs) == 3
    assert len(calls) == 3


def test_duplicate_removal_across_provider_pages(monkeypatch):
    from app.services import job_sources
    from app.services.normalize import dedupe_jobs

    class S:
        adzuna_app_id = "id"
        adzuna_app_key = "key"
        adzuna_country = "in"

    monkeypatch.setattr(job_sources, "get_settings", lambda: S())

    async def duplicate_page(url, params):
        page = int(url.rsplit("/", 1)[1])
        count = 50
        results = [
            {"id": f"{page}-{i}", "title": f"Python Developer {i}", "company": {"display_name": "Acme"},
             "location": {"display_name": "Hyderabad"}, "redirect_url": f"https://example.com/{i}",
             "description": "Python", "created": "2026-12-01T00:00:00Z"}
            for i in range(count)
        ]
        if page == 3:
            return {"results": results[:1]}
        return {"results": results}

    monkeypatch.setattr(job_sources, "_get_json", duplicate_page)

    jobs = asyncio.run(job_sources.fetch_adzuna("python"))
    deduplicated = dedupe_jobs(jobs)

    assert len(deduplicated) == 50


def test_remotive_fetch_remains_search_and_limit_50(monkeypatch):
    from app.services import job_sources

    calls = []

    async def fake_get(url, params):
        calls.append((url, params))
        return {"jobs": []}

    monkeypatch.setattr(job_sources, "_get_json", fake_get)

    jobs = asyncio.run(job_sources.fetch_remotive("python"))

    assert jobs == []
    assert calls == [("https://remotive.com/api/remote-jobs", {"search": "python", "limit": 50})]
