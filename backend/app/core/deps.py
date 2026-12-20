from fastapi import Depends, HTTPException

from app.core.ratelimit import limiter
from app.core.security import get_current_uid


def rate_limit(name: str, limit: int, window: int = 60):
    """FastAPI dependency: at most `limit` calls per `window` seconds per user for this named action."""

    def dep(uid: str = Depends(get_current_uid)) -> str:
        ok, retry = limiter.check(f"{name}:{uid}", limit, window)
        if not ok:
            raise HTTPException(429, f"Too many requests. Please wait {retry} seconds and try again.",
                                headers={"Retry-After": str(retry)})
        return uid

    return dep
