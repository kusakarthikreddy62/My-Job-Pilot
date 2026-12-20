
"""Authentication. Firebase ID tokens are verified on the backend; 'dev' mode exists for local work only."""

import logging
from threading import Lock

from fastapi import Header, HTTPException, status

from app.core.config import get_settings

log = logging.getLogger(__name__)
_firebase_ready = False
_firebase_init_lock = Lock()


def _init_firebase() -> None:
    """Initialize Firebase Admin once."""
    global _firebase_ready

    if _firebase_ready:
        return

    with _firebase_init_lock:
        if _firebase_ready:
            return

        import firebase_admin
        from firebase_admin import credentials

        settings = get_settings()

        credential = (
            credentials.Certificate(settings.firebase_credentials_file)
            if settings.firebase_credentials_file
            else None
        )

        firebase_admin.initialize_app(credential)
        _firebase_ready = True


def get_current_uid(
    authorization: str | None = Header(default=None),
    x_dev_user: str | None = Header(default=None),
) -> str:
    """Return the authenticated user's ID.

    Every user-data query must filter by this ID.
    Development authentication is disabled in production.
    """
    settings = get_settings()

    if settings.auth_mode == "dev":
        if settings.is_production:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Development authentication is disabled in production.",
            )

        return (x_dev_user or "dev-user")[:64]

    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing sign-in token.",
        )

    token = authorization.split(" ", 1)[1].strip()

    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing sign-in token.",
        )

    try:
        _init_firebase()
    except Exception as exc:  # noqa: BLE001 - preserve fail-closed auth behavior.
        log.error("Firebase Admin initialization failed (%s)", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid sign-in token.",
        ) from None

    try:
        from firebase_admin import auth

        decoded_token = auth.verify_id_token(token)
        uid = decoded_token.get("uid")

        if not isinstance(uid, str) or not uid:
            raise ValueError("Firebase token did not contain a valid user ID.")

        return uid

    except Exception as exc:  # noqa: BLE001 - fail closed on any Firebase verification failure.
        log.warning("Firebase ID token verification failed (%s)", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid sign-in token.",
        ) from None
