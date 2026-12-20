"""Safe online backup of the SQLite database (works while the app is running).
Usage (from the backend folder):  python scripts/backup_sqlite.py [--keep 14] [--dir backups]
For PostgreSQL use pg_dump instead (see docs/OPERATIONS.md)."""
import argparse
import os
import sqlite3
from datetime import UTC, datetime
from pathlib import Path


def sqlite_path(url: str) -> Path:
    if not url.startswith("sqlite:///"):
        raise SystemExit("DATABASE_URL is not a SQLite database. Use pg_dump for PostgreSQL.")
    return Path(url[len("sqlite:///"):])


def backup(db_file: Path, out_dir: Path, keep: int = 14) -> Path:
    if not db_file.exists():
        raise SystemExit(f"Database file not found: {db_file}")
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / f"{db_file.stem}-{datetime.now(UTC).strftime('%Y%m%d-%H%M%S')}.db"
    src = sqlite3.connect(db_file)
    dst = sqlite3.connect(target)
    try:
        src.backup(dst)  # consistent snapshot even if the app is writing
    finally:
        dst.close()
        src.close()
    old = sorted(out_dir.glob(f"{db_file.stem}-*.db"))
    for f in old[:-keep] if keep > 0 else []:
        f.unlink()
    return target


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep", type=int, default=14)
    ap.add_argument("--dir", default="backups")
    a = ap.parse_args()
    print("Backup written to", backup(sqlite_path(os.environ.get("DATABASE_URL", "sqlite:///./jobpilot.db")), Path(a.dir), a.keep))
