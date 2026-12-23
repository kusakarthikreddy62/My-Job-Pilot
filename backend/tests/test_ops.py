"""Tests for rate limiting, DB URL handling, DOCX export, AI response parsing and SQLite backup (stdlib + python-docx only)."""
import io
import sqlite3
import tempfile
import unittest
from pathlib import Path

from app.content.coding_data import PROBLEMS, public_view
from app.core.dburl import normalize_db_url
from app.core.ratelimit import SlidingWindowLimiter
from app.services.ai_service import AIUnavailable, parse_json
from app.services.docx_export import text_to_docx
from scripts.backup_sqlite import backup, sqlite_path

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class TestRateLimit(unittest.TestCase):
    def test_blocks_after_limit_and_recovers(self):
        t = [0.0]
        lim = SlidingWindowLimiter(clock=lambda: t[0])
        self.assertTrue(all(lim.check("u", 3, 60)[0] for _ in range(3)))
        ok, retry = lim.check("u", 3, 60)
        self.assertFalse(ok)
        self.assertGreaterEqual(retry, 1)
        t[0] = 61.0
        self.assertTrue(lim.check("u", 3, 60)[0])

    def test_users_are_independent(self):
        lim = SlidingWindowLimiter(clock=lambda: 0.0)
        for _ in range(2):
            lim.check("a", 2, 60)
        self.assertFalse(lim.check("a", 2, 60)[0])
        self.assertTrue(lim.check("b", 2, 60)[0])


class TestDbUrl(unittest.TestCase):
    def test_normalize(self):
        self.assertEqual(normalize_db_url("postgres://u:p@h/db"), "postgresql+psycopg://u:p@h/db")
        self.assertEqual(normalize_db_url("postgresql://u:p@h/db"), "postgresql+psycopg://u:p@h/db")
        self.assertEqual(normalize_db_url("postgresql+psycopg://u@h/db"), "postgresql+psycopg://u@h/db")
        self.assertEqual(normalize_db_url("sqlite:///./x.db"), "sqlite:///./x.db")


class TestAiParsing(unittest.TestCase):
    def test_plain_fenced_and_embedded(self):
        self.assertEqual(parse_json('{"a": 1}'), {"a": 1})
        self.assertEqual(parse_json('```json\n{"a": 1}\n```'), {"a": 1})
        self.assertEqual(parse_json('Sure! Here it is: {"a": [1, 2]} hope it helps'), {"a": [1, 2]})

    def test_garbage_raises_safe_error(self):
        for bad in ("", "no json here", "{broken"):
            with self.assertRaises(AIUnavailable):
                parse_json(bad)


class TestDocxExport(unittest.TestCase):
    def test_roundtrip(self):
        from docx import Document

        data = text_to_docx("PRIYA SHARMA\npriya@example.com\n\nSKILLS\n- Python\n- SQL\nBuilt an app")
        self.assertTrue(data.startswith(b"PK"))
        doc = Document(io.BytesIO(data))
        texts = [p.text for p in doc.paragraphs]
        self.assertIn("Python", texts)
        self.assertIn("Built an app", texts)
        self.assertTrue(any(p.style.name == "List Bullet" for p in doc.paragraphs))
        self.assertFalse(any(t.startswith("- ") for t in texts))


class TestBackup(unittest.TestCase):
    def test_backup_is_consistent_and_rotates(self):
        with tempfile.TemporaryDirectory() as d:
            db = Path(d) / "app.db"
            con = sqlite3.connect(db)
            con.execute("create table t(x)")
            con.execute("insert into t values (42)")
            con.commit()
            con.close()
            out = Path(d) / "bk"
            for i in range(3):
                # distinct names even within the same second
                (out).mkdir(exist_ok=True)
                (out / f"app-2000010{i}-000000.db").write_bytes(b"old")
            target = backup(db, out, keep=2)
            check_con = sqlite3.connect(target)
            try:
                self.assertEqual(
                    check_con.execute("select x from t").fetchone()[0], 42
                )
            finally:
                check_con.close()
            self.assertLessEqual(len(list(out.glob("app-*.db"))), 2)

    def test_sqlite_path_and_non_sqlite(self):
        self.assertEqual(sqlite_path("sqlite:///./a.db"), Path("./a.db"))
        with self.assertRaises(SystemExit):
            sqlite_path("postgresql://x")


class TestCodingPublicView(unittest.TestCase):
    def test_test_cases_exposed_but_solution_hidden(self):
        for p in PROBLEMS:
            v = public_view(p)
            self.assertGreaterEqual(len(v["test_cases"]), 3, p["id"])
            self.assertNotIn("python", v)
            self.assertNotIn("tests", v)
            self.assertNotIn("java_check", v)
            self.assertIn("python", public_view(p, with_solution=True))


class TestContainerStartupConfig(unittest.TestCase):
    def test_render_migrates_before_execing_uvicorn_and_keeps_health_check(self):
        dockerfile = (PROJECT_ROOT / "backend" / "Dockerfile").read_text(encoding="utf-8")
        render_config = (PROJECT_ROOT / "render.yaml").read_text(encoding="utf-8")

        self.assertIn("CMD [\"sh\", \"-c\", \"alembic upgrade head && exec uvicorn ", dockerfile)
        self.assertNotIn("preDeployCommand:", render_config)
        self.assertIn("healthCheckPath: /api/health", render_config)


if __name__ == "__main__":
    unittest.main()
