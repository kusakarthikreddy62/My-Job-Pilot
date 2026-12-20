"""Tests for pure logic: normalization, de-duplication, skills, matcher, resume validation, aptitude and interview content."""
import asyncio
import math
import unittest
from datetime import UTC, datetime, timedelta
from fractions import Fraction
from unittest.mock import patch

import httpx

from app.content import aptitude
from app.content.interview_data import QUESTIONS, TOPICS
from app.services import matcher, normalize
from app.services.dashboard_logic import next_actions
from app.services.resume_parser import ResumeError, extract_text, validate_upload
from app.services.skills import extract_skills
from app.services.source_parsers import parse_adzuna, parse_arbeitnow, parse_remotive

RESUME = """Priya Sharma
priya@example.com | +91 98765 43210
EDUCATION
B.Sc Computer Science, 2025
SKILLS
Python, SQL, HTML, CSS, Git
PROJECTS
- Built a student attendance tracker in Python and SQLite used by 120 students
- Designed a responsive portfolio website using HTML and CSS
EXPERIENCE
Intern, Data Entry - maintained spreadsheets in Excel for 3 months and reported weekly summaries to the team lead
"""
JD = "We need a Python developer with SQL, Django, REST API and Docker knowledge. Git is required. Freshers welcome."


class TestSkills(unittest.TestCase):
    def test_extract_basic(self):
        s = extract_skills("Experienced in Python, JavaScript, C++ and Node.js with React.")
        for want in ("python", "javascript", "c++", "node.js", "react"):
            self.assertIn(want, s)

    def test_java_not_inside_javascript(self):
        self.assertNotIn("java", extract_skills("Only JavaScript here"))
        self.assertIn("java", extract_skills("Java and Spring Boot"))

    def test_ambiguous_single_letters(self):
        self.assertNotIn("go", extract_skills("I want to go home and run r times"))
        self.assertIn("go", extract_skills("Skills: Python, Go, SQL"))

    def test_aliases(self):
        self.assertIn("javascript", extract_skills("Strong JS and ReactJS"))
        self.assertIn("react", extract_skills("Strong JS and ReactJS"))


class TestNormalize(unittest.TestCase):
    def test_strip_html(self):
        self.assertEqual(normalize.strip_html("<p>Hello <b>World</b></p><script>x()</script>"), "Hello World")

    def test_missing_fields_dropped(self):
        self.assertIsNone(normalize.build_job(source="x", external_id=1, title="", company="A", location=None,
                                              url="https://a.com", description="", posted=None))
        self.assertIsNone(normalize.build_job(source="x", external_id=1, title="T", company="A", location=None,
                                              url="javascript:alert(1)", description="", posted=None))

    def test_missing_salary_location_stay_none(self):
        j = normalize.build_job(source="x", external_id=1, title="Python Intern", company="Acme", location=None,
                                url="https://a.com/1", description="<p>Learn Python</p>", posted=None)
        self.assertIsNone(j["salary_text"])
        self.assertIsNone(j["location"])
        self.assertEqual(j["job_type"], "internship")
        self.assertIn("python", j["skills"])

    def test_dedupe_across_sources(self):
        a = normalize.build_job(source="remotive", external_id=1, title="Python Developer", company="Acme Inc.",
                                location="Remote", url="https://a.com/1", description="", posted=None)
        b = normalize.build_job(source="adzuna", external_id=2, title="python developer", company="ACME inc",
                                location="remote", url="https://a.com/1", description="", posted=None)
        out = normalize.dedupe_jobs([a, b])
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["also_listed_on"], ["adzuna"])

    def test_different_urls_are_not_false_duplicates(self):
        a = normalize.build_job(source="s", external_id=1, title="Python Developer", company="Acme",
                                location="Hyderabad", url="https://a.com/jobs/1", description="", posted=None)
        b = normalize.build_job(source="s", external_id=2, title="Python Developer", company="Acme",
                                location="Hyderabad, Telangana, India", url="https://b.com/jobs/2", description="", posted=None)
        self.assertEqual(len(normalize.dedupe_jobs([a, b])), 2)

    def test_hyderabad_location_aliases_are_long_key_safe(self):
        a = normalize.dedupe_key("Developer", "Acme", "Secunderabad", "https://example.com/1")
        b = normalize.dedupe_key("Developer", "Acme", "Hyderabad, Telangana, India", "https://example.com/1")
        self.assertEqual(a, b)
        self.assertLessEqual(len(a), 64)

    def test_rank_jobs_exact_partial_and_unrelated(self):
        exact_old = normalize.build_job(
            source="s", external_id=1, title="Python Developer", company="Acme",
            location="Hyderabad", url="https://x.com/1", description="Backend developer",
            posted="2026-01-01T00:00:00Z",
        )
        partial_new = normalize.build_job(
            source="s", external_id=2, title="Senior Python Engineer", company="Beta",
            location="Hyderabad", url="https://x.com/2", description="Python backend",
            posted="2026-12-01T00:00:00Z",
        )
        unrelated = normalize.build_job(
            source="s", external_id=3, title="Sales Executive", company="Gamma",
            location="Mumbai", url="https://x.com/3", description="Customer accounts",
            posted="2026-12-20T00:00:00Z",
        )

        ranked = normalize.rank_jobs([partial_new, unrelated, exact_old], "Python Developer")

        self.assertEqual([j["title"] for j in ranked], [
            "Python Developer",
            "Senior Python Engineer",
            "Sales Executive",
        ])

    def test_parse_date_normalizes_utc_z_and_offsets(self):
        utc = normalize.parse_date("2026-12-21T12:30:45Z")
        zulu = normalize.parse_date("2026-12-21T12:30:45+00:00")
        positive = normalize.parse_date("2026-12-21T18:00:45+05:30")
        negative = normalize.parse_date("2026-12-21T07:30:45-05:00")

        self.assertEqual(utc, zulu)
        self.assertEqual(utc, positive)
        self.assertEqual(negative, normalize.parse_date("2026-12-21T12:30:45Z"))
        self.assertEqual(normalize.parse_date("2026-12-21T12:30:45-05:00"),
                         normalize.parse_date("2026-12-21T17:30:45Z"))
        self.assertEqual(utc.tzinfo, UTC)
        self.assertEqual(normalize.parse_date("2026-12-21T12:30:45Z").isoformat(), "2026-12-21T12:30:45+00:00")

    def test_parse_date_missing_and_invalid(self):
        self.assertIsNone(normalize.parse_date(None))
        self.assertIsNone(normalize.parse_date(""))
        self.assertIsNone(normalize.parse_date("not-a-date"))
        self.assertIsNone(normalize.parse_date("2026-13-40"))

    def test_expired_exact_boundaries(self):
        now = datetime(2026, 12, 21, tzinfo=UTC)
        at_60 = now - timedelta(days=60)
        at_61 = now - timedelta(days=61)

        self.assertFalse(normalize.is_possibly_expired(at_60, now=now))
        self.assertTrue(normalize.is_possibly_expired(at_61, now=now))

    def test_expired_filter_preserves_unknown_dates_by_default(self):
        now = datetime(2026, 12, 21, tzinfo=UTC)
        jobs = [
            normalize.build_job(source="s", external_id=1, title="Fresh", company="A",
                                location="Hyderabad", url="https://example.com/1", description="",
                                posted=(now - timedelta(days=1)).isoformat()),
            normalize.build_job(source="s", external_id=2, title="Expired", company="B",
                                location="Hyderabad", url="https://example.com/2", description="",
                                posted=(now - timedelta(days=61)).isoformat()),
            normalize.build_job(source="s", external_id=3, title="Unknown", company="C",
                                location="Hyderabad", url="https://example.com/3", description="",
                                posted=None),
        ]

        self.assertEqual([j["title"] for j in normalize.apply_filters(jobs, now=now)],
                         ["Fresh", "Expired", "Unknown"])
        self.assertEqual([j["title"] for j in normalize.apply_filters(jobs, exclude_expired=True, now=now)],
                         ["Fresh", "Unknown"])

    def test_rank_dates_use_actual_instants_and_unknown_last(self):
        jobs = [
            normalize.build_job(source="s", external_id=1, title="Older Offset", company="A",
                                location="Remote", url="https://example.com/1", description="",
                                posted="2026-12-21T12:00:00+05:30", remote_flag=True),
            normalize.build_job(source="s", external_id=2, title="Newest Z", company="B",
                                location="Remote", url="https://example.com/2", description="",
                                posted="2026-12-21T07:00:00Z", remote_flag=True),
            normalize.build_job(source="s", external_id=3, title="Unknown", company="C",
                                location="Remote", url="https://example.com/3", description="",
                                posted=None, remote_flag=True),
        ]

        ranked = normalize.rank_jobs(jobs)

        self.assertEqual(ranked[0]["title"], "Newest Z")
        self.assertEqual(ranked[-1]["title"], "Unknown")
        self.assertEqual(jobs[0]["posted_at"], "2026-12-21T06:30:00Z")
        self.assertEqual(jobs[1]["posted_at"], "2026-12-21T07:00:00Z")

    def test_expired_detection(self):
        old = datetime.now(UTC) - timedelta(days=120)
        self.assertTrue(normalize.is_possibly_expired(old))
        self.assertFalse(normalize.is_possibly_expired(datetime.now(UTC)))
        self.assertFalse(normalize.is_possibly_expired(None))

    def test_filters(self):
        jobs = [normalize.build_job(source="s", external_id=i, title=t, company=c, location=loc, url=f"https://x.com/{i}",
                                    description=d, posted=None)
                for i, (t, c, loc, d) in enumerate([
                    ("Python Developer", "Acme", "Hyderabad, India", "Python SQL"),
                    ("Sales Executive", "Beta", "Mumbai", "Customer service"),
                    ("Remote React Developer", "Gamma", "Anywhere", "React remote"),
                ])]
        self.assertEqual(len(normalize.apply_filters(jobs, q="python")), 1)
        self.assertEqual(len(normalize.apply_filters(jobs, location="hyderabad")), 1)
        self.assertEqual(len(normalize.apply_filters(jobs, skill="react")), 1)
        self.assertEqual(normalize.apply_filters(jobs, q="nonexistent"), [])

    def test_hyderabad_location_variants(self):
        variants = ("Hyderabad", "Hyderabad, Telangana, India", "SECUNDERABAD", "Hitec-City")
        for location in variants:
            self.assertTrue(normalize.location_matches(location, "Hyderabad"))
        self.assertTrue(normalize.location_matches("Hyderabad, Telangana, India", "  Hyderabad, Telangana, India "))
        self.assertTrue(normalize.location_matches("Secunderabad, Telangana", "secunderabad"))
        self.assertFalse(normalize.location_matches("Mumbai, Maharashtra, India", "Hyderabad"))

    def test_india_location_matching(self):
        self.assertTrue(normalize.location_matches("Pune, Maharashtra, India", "India"))
        self.assertTrue(normalize.location_matches("Hyderabad, Telangana", "India"))
        self.assertTrue(normalize.location_matches("New Delhi, Delhi, India", "India"))
        self.assertFalse(normalize.location_matches("Berlin, Germany", "India"))
        self.assertFalse(normalize.location_matches(None, "India"))

    def test_remote_location_eligibility(self):
        self.assertEqual(normalize.remote_location_eligibility("Worldwide"), "worldwide")
        self.assertEqual(normalize.remote_location_eligibility("India"), "india")
        self.assertEqual(normalize.remote_location_eligibility("Europe, UK"), "excluded")
        self.assertEqual(normalize.remote_location_eligibility("Remote"), "ambiguous")
        self.assertEqual(normalize.remote_location_eligibility(None), "ambiguous")

    def test_remote_jobs_location_filters(self):
        worldwide = normalize.build_job(
            source="remotive", external_id=1, title="Remote Developer", company="Acme",
            location="Worldwide", url="https://x.com/1", description="Remote developer",
            posted=None, remote_flag=True,
        )
        india = normalize.build_job(
            source="s", external_id=2, title="Remote Developer", company="Beta",
            location="India only", url="https://x.com/2", description="Remote developer",
            posted=None, remote_flag=True,
        )
        excluded = normalize.build_job(
            source="remotive", external_id=3, title="Remote Developer", company="Gamma",
            location="USA, Canada, Europe", url="https://x.com/3", description="Remote developer",
            posted=None, remote_flag=True,
        )
        ambiguous = normalize.build_job(
            source="s", external_id=4, title="Remote Developer", company="Delta",
            location="Remote", url="https://x.com/4", description="Remote developer",
            posted=None, remote_flag=True,
        )

        india_results = normalize.apply_filters(
            [worldwide, india, excluded, ambiguous],
            location="India",
        )
        self.assertEqual(
            [job["company"] for job in india_results],
            ["Acme", "Beta", "Delta"],
        )

        hyderabad_results = normalize.apply_filters(
            [worldwide, india, excluded, ambiguous],
            location="Hyderabad",
        )
        self.assertEqual(hyderabad_results, [])

    def test_salary_format(self):
        self.assertIsNone(normalize.format_salary(None, None, "₹"))
        self.assertIn("300,000", normalize.format_salary(300000, 500000, "₹"))


class TestUrlSecurity(unittest.TestCase):
    def test_http_https_and_provider_urls(self):
        from app.services.link_check import is_safe_url_syntax

        for url in (
            "https://example.com/jobs/1",
            "http://example.com/jobs/1",
            "https://adzuna.co.uk/jobs/123",
            "https://remotive.com/remote-jobs/python-123",
        ):
            self.assertTrue(is_safe_url_syntax(url), url)

    def test_unsafe_schemes_and_malformed_urls(self):
        from app.services.link_check import is_safe_url_syntax

        for url in (
            "javascript:alert(1)",
            "file:///etc/passwd",
            "ftp://example.com/job",
            "data:text/html,<h1>x</h1>",
            "https://",
            "https://exa mple.com/job",
            "https://user:pass@example.com/job",
        ):
            self.assertFalse(is_safe_url_syntax(url), url)

    def test_localhost_subdomains_and_ip_addresses(self):
        from app.services.link_check import is_safe_url_syntax

        for url in (
            "http://localhost/job",
            "http://api.localhost/job",
            "http://127.0.0.1/job",
            "http://10.0.0.1/job",
            "http://[::1]/job",
            "http://169.254.1.1/job",
        ):
            self.assertFalse(is_safe_url_syntax(url), url)

    @patch("app.services.link_check.socket.getaddrinfo")
    def test_dns_revalidation_blocks_private_resolution(self, getaddrinfo):
        from app.services.link_check import is_safe_public_url

        getaddrinfo.return_value = [(2, 1, 6, "", ("10.0.0.1", 443))]
        self.assertFalse(is_safe_public_url("https://example.com/job"))

    @patch("app.services.link_check.socket.getaddrinfo")
    def test_dns_revalidation_allows_public_resolution(self, getaddrinfo):
        from app.services.link_check import is_safe_public_url

        getaddrinfo.return_value = [(2, 1, 6, "", ("93.184.216.34", 443))]
        self.assertTrue(is_safe_public_url("https://example.com/job"))

    def test_redirect_safety_with_mocked_client(self):
        from app.services.link_check import check_link

        class NextRequest:
            def __init__(self, url):
                self.url = url

        class Response:
            def __init__(self, status_code, redirect_url=None, url="https://example.com/job"):
                self.status_code = status_code
                self.url = url
                self.is_redirect = redirect_url is not None
                self.next_request = NextRequest(redirect_url) if redirect_url else None

        class Client:
            def __init__(self, *args, **kwargs):
                self.responses = []

            async def __aenter__(self):
                return self

            async def __aexit__(self, exc_type, exc, tb):
                return False

            async def get(self, url):
                if not hasattr(self, "first"):
                    self.first = True
                    return Response(302, "http://127.0.0.1/private")
                raise AssertionError("unsafe redirect should stop requests")

        with (
            patch("app.services.link_check.httpx.AsyncClient", Client),
            patch(
                "app.services.link_check.is_safe_public_url",
                side_effect=lambda url: "127.0.0.1" not in url,
            ),
        ):
            result = asyncio.run(check_link("https://example.com/job"))

        self.assertEqual(result["status"], "unknown")
        self.assertIn("unsafe", result["detail"].lower())

    def test_more_than_three_redirects_returns_unknown(self):
        from app.services.link_check import check_link

        class NextRequest:
            def __init__(self, url):
                self.url = url

        class Response:
            is_redirect = True
            status_code = 302

            def __init__(self, url, next_url):
                self.url = url
                self.next_request = NextRequest(next_url)

        class Client:
            def __init__(self, *args, **kwargs):
                self.calls = 0

            async def __aenter__(self):
                return self

            async def __aexit__(self, exc_type, exc, tb):
                return False

            async def get(self, url):
                self.calls += 1
                if self.calls == 1:
                    return Response("https://example.com/job", "https://example.com/redirect/1")
                return Response(
                    f"https://example.com/redirect/{self.calls - 1}",
                    f"https://example.com/redirect/{self.calls}",
                )

        with (
            patch("app.services.link_check.httpx.AsyncClient", Client),
            patch("app.services.link_check.is_safe_public_url", return_value=True),
        ):
            result = asyncio.run(check_link("https://example.com/job"))

        self.assertEqual(result["status"], "unknown")
        self.assertIn("redirect limit", result["detail"].lower())

    def test_redirect_loop_with_mocked_client(self):
        from app.services.link_check import check_link

        class NextRequest:
            def __init__(self, url):
                self.url = url

        class Response:
            status_code = 302
            is_redirect = True

            def __init__(self, url):
                self.url = url
                self.next_request = NextRequest(url)

        class Client:
            def __init__(self, *args, **kwargs):
                pass

            async def __aenter__(self):
                return self

            async def __aexit__(self, exc_type, exc, tb):
                return False

            async def get(self, url):
                return Response(url)

        with (
            patch("app.services.link_check.httpx.AsyncClient", Client),
            patch("app.services.link_check.is_safe_public_url", return_value=True),
        ):
            result = asyncio.run(check_link("https://example.com/job"))

        self.assertEqual(result["status"], "unknown")
        self.assertIn("loop", result["detail"].lower())

    def test_timeout_with_mocked_client(self):
        from app.services.link_check import check_link

        class Client:
            def __init__(self, *args, **kwargs):
                pass

            async def __aenter__(self):
                return self

            async def __aexit__(self, exc_type, exc, tb):
                return False

            async def get(self, url):
                raise httpx.TimeoutException("timeout")

        with (
            patch("app.services.link_check.httpx.AsyncClient", Client),
            patch("app.services.link_check.is_safe_public_url", return_value=True),
        ):
            result = asyncio.run(check_link("https://example.com/job"))

        self.assertEqual(result["status"], "unknown")
        self.assertIn("timed out", result["detail"].lower())


class TestSourceParsers(unittest.TestCase):
    def test_remotive(self):
        jobs = parse_remotive({"jobs": [{"id": 1, "title": "Python Dev", "company_name": "A", "url": "https://r.com/1",
                                          "candidate_required_location": "Worldwide", "description": "<p>x</p>",
                                          "publication_date": "2026-12-01T10:00:00", "salary": ""},
                                         {"id": 2, "title": "", "company_name": "B", "url": "https://r.com/2"}]})
        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0]["work_mode"], "remote")
        self.assertIsNone(jobs[0]["salary_text"])

    def test_arbeitnow(self):
        jobs = parse_arbeitnow({"data": [{"slug": "a-1", "title": "QA Engineer", "company_name": "C", "url": "https://a.com/1",
                                           "location": "Berlin", "remote": False, "description": "", "created_at": 1765000000,
                                           "job_types": ["full time"], "tags": ["Testing"]}]})
        self.assertEqual(jobs[0]["job_type"], "full_time")

    def test_adzuna(self):
        jobs = parse_adzuna({"_country": "in", "results": [{"id": "9", "title": "Data Analyst", "company": {"display_name": "D"},
                                                              "location": {"display_name": "Pune"}, "redirect_url": "https://az.com/9",
                                                              "salary_min": 400000, "salary_max": 600000, "salary_is_predicted": "1",
                                                              "created": "2026-12-10T00:00:00Z", "description": "SQL Excel"}]})
        self.assertIn("estimated", jobs[0]["salary_text"])
        self.assertEqual(jobs[0]["location"], "Pune")

    def test_empty_payloads(self):
        self.assertEqual(parse_remotive({}), [])
        self.assertEqual(parse_arbeitnow({}), [])
        self.assertEqual(parse_adzuna({}), [])


class TestMatcher(unittest.TestCase):
    def test_compare(self):
        r = matcher.compare(RESUME, JD)
        for s in ("python", "sql", "git"):
            self.assertIn(s, r["matching_skills"])
        for s in ("django", "docker", "rest api"):
            self.assertIn(s, r["missing_skills"])
        self.assertTrue(0 <= r["score"] <= 100)
        self.assertIn("estimate", r["disclaimer"])

    def test_score_higher_for_better_match(self):
        good = matcher.compare(RESUME, "Looking for Python, SQL, Git and HTML skills.")["score"]
        bad = matcher.compare(RESUME, "Looking for Kubernetes, Terraform, AWS and Rust skills.")["score"]
        self.assertGreater(good, bad)

    def test_formatting_issues(self):
        issues = matcher.formatting_issues("short text only")
        self.assertTrue(any("little text" in i for i in issues))
        self.assertTrue(any("email" in i.lower() for i in issues))

    def test_suggestion_verification_blocks_invention(self):
        ok = matcher.verify_suggestion(RESUME, "Built a student attendance tracker in Python and SQLite",
                                       "Developed a Python and SQLite attendance tracker used by 120 students")
        self.assertTrue(ok["trusted"])
        fake_existing = matcher.verify_suggestion(RESUME, "Led a team of 10 engineers", "Led engineers")
        self.assertFalse(fake_existing["existing_found_in_resume"])
        new_skill = matcher.verify_suggestion(RESUME, "Built a student attendance tracker in Python and SQLite",
                                              "Built an attendance tracker in Python using Docker and Kubernetes")
        self.assertFalse(new_skill["trusted"])
        self.assertIn("docker", new_skill["introduces_new_skills"])


class TestResumeValidation(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(validate_upload("cv.pdf", b"%PDF-1.7 data", 5), "pdf")
        self.assertEqual(validate_upload("CV.DOCX", b"PK\x03\x04data", 5), "docx")

    def test_invalid(self):
        for name, data in [("cv.pdf", b""), ("cv.exe", b"hello"), ("cv.pdf", b"not a pdf"), ("cv.docx", b"%PDF-1.4")]:
            with self.assertRaises(ResumeError, msg=name):
                validate_upload(name, data, 5)

    def test_too_large(self):
        with self.assertRaises(ResumeError):
            validate_upload("cv.pdf", b"%PDF" + b"0" * (2 * 1024 * 1024), 1)


class TestNewBehaviour(unittest.TestCase):
    def _jobs(self):
        now = datetime.now(UTC)
        return [normalize.build_job(source="s", external_id=i, title=f"Job {i}", company=f"Co{i}", location="Pune",
                                    url=f"https://x.com/{i}", description="Python", posted=p)
                for i, p in enumerate([(now - timedelta(days=2)).isoformat(), (now - timedelta(days=40)).isoformat(), None])]

    def test_posted_within_filter(self):
        jobs = self._jobs()
        self.assertEqual([j["title"] for j in normalize.apply_filters(jobs, posted_within=7)], ["Job 0"])
        self.assertEqual(len(normalize.apply_filters(jobs, posted_within=60)), 2)  # unknown date excluded
        self.assertEqual(len(normalize.apply_filters(jobs)), 3)

    def test_paginate(self):
        items = list(range(45))
        p = normalize.paginate(items, 2, 20)
        self.assertEqual((p["items"][0], len(p["items"]), p["pages"], p["total"]), (20, 20, 3, 45))
        self.assertEqual(len(normalize.paginate(items, 99, 20)["items"]), 5)   # page clamped to the last page
        self.assertEqual(normalize.paginate([], 1, 20), {"items": [], "total": 0, "page": 1, "pages": 1, "page_size": 20})

    def test_txt_resume_support(self):
        self.assertEqual(validate_upload("cv.txt", b"Priya Sharma resume text", 5), "txt")
        with self.assertRaises(ResumeError):
            validate_upload("cv.txt", b"abc\x00def", 5)
        text = ("Priya Sharma priya@example.com " + "skills python sql git " * 10)
        self.assertIn("python", extract_text("txt", text.encode()))
        with self.assertRaises(ResumeError):
            extract_text("txt", b"too short")

    def test_extract_sections_and_missing(self):
        sec = matcher.extract_sections(RESUME)
        self.assertIn("B.Sc Computer Science, 2025", sec["education"])
        self.assertTrue(any("attendance tracker" in line for line in sec["projects"]))
        self.assertTrue(any("Excel" in line for line in sec["experience"]))
        self.assertNotIn("certifications", sec)
        missing = matcher.missing_information(sec)
        self.assertTrue(any("Certifications" in m for m in missing))
        self.assertFalse(any("Education" in m for m in missing))
        self.assertEqual(matcher.extract_sections("just one line of text"), {})

    def test_next_actions_use_real_state_only(self):
        new_user = next_actions(has_prefs=False, resume_runs=0, applications_by_status={}, aptitude_attempted=0, coding_solved=0,
                                interview_reviewed=0, interview_soon=False)
        self.assertEqual(len(new_user), 4)
        self.assertTrue(all("to" in a and a["text"] for a in new_user))
        busy = next_actions(has_prefs=True, resume_runs=2, applications_by_status={"applied": 3}, aptitude_attempted=5, coding_solved=2,
                            interview_reviewed=0, interview_soon=True)
        self.assertEqual(busy[0]["to"], "/interview")
        none_left = next_actions(has_prefs=True, resume_runs=1, applications_by_status={"applied": 1, "interview": 1}, aptitude_attempted=9,
                                 coding_solved=3, interview_reviewed=4, interview_soon=False)
        self.assertEqual(none_left, [])


class TestAptitude(unittest.TestCase):
    def test_every_calculated_answer_matches_marked_option(self):
        checked = 0
        for q in aptitude._DATA:
            self.assertEqual(len(q["options"]), 4, q["id"])
            self.assertEqual(len(set(q["options"])), 4, f"duplicate options in {q['id']}")
            self.assertIn(q["answer"], range(4), q["id"])
            self.assertTrue(q["explanation"], q["id"])
            if q["calc"]:
                got = eval(q["calc"], {"Fraction": Fraction, "math": math})
                opt = q["options"][q["answer"]].replace(",", "").replace("%", "").replace("°", "").replace("km", "").strip()
                self.assertEqual(Fraction(got), Fraction(opt), f"{q['id']}: computed {got}, marked {opt}")
                # the correct value must not appear as any OTHER option
                for i, o in enumerate(q["options"]):
                    if i != q["answer"]:
                        o2 = o.replace(",", "").replace("%", "").replace("°", "").replace("km", "").strip()
                        self.assertNotEqual(Fraction(o2), Fraction(got), f"{q['id']}: option {i} also correct")
                checked += 1
        self.assertGreaterEqual(checked, 27)

    def test_all_categories_present(self):
        self.assertGreaterEqual(len(aptitude.TOPICS), 12)
        self.assertIn("Number Systems", aptitude.TOPICS)
        self.assertEqual(set(aptitude.CATEGORIES), {"Quantitative Aptitude", "Logical Reasoning", "Verbal Ability", "Data Interpretation"})

    def test_public_hides_answers(self):
        for q in aptitude.list_questions():
            self.assertNotIn("answer", q)
            self.assertNotIn("explanation", q)

    def test_grading(self):
        g = aptitude.grade({"qa-01": 1, "qa-02": 0, "nope": 1})
        self.assertEqual((g["total"], g["correct"]), (2, 1))

    def test_filters(self):
        self.assertTrue(all(q["category"] == "Verbal Ability" for q in aptitude.list_questions(category="Verbal Ability")))
        self.assertEqual(len(aptitude.list_questions(n=5)), 5)


class TestInterviewContent(unittest.TestCase):
    def test_complete_entries(self):
        for q in QUESTIONS:
            for f in ("question", "answer", "simple_explanation", "example", "difficulty", "follow_ups", "related_topics"):
                self.assertTrue(q[f], f"{q['question']} missing {f}")
            self.assertEqual(q["provenance"], "curated_practice")
            self.assertIn(q["difficulty"], ("Easy", "Medium", "Hard"))

    def test_topics_covered(self):
        self.assertEqual(set(TOPICS), {q["topic"] for q in QUESTIONS})


if __name__ == "__main__":
    unittest.main()
