def normalize_db_url(url: str) -> str:
    """Hosts such as Render hand out 'postgres://...'. SQLAlchemy needs a driver name (we use psycopg 3)."""
    for old in ("postgres://", "postgresql://"):
        if url.startswith(old):
            return "postgresql+psycopg://" + url[len(old):]
    return url
