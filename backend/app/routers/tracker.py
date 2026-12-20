from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import get_current_uid
from app.db.models import Application, ApplicationEvent
from app.db.session import get_db
from app.schemas.api import ApplicationDetail, ApplicationIn, ApplicationOut, ApplicationUpdate

router = APIRouter(prefix="/api/applications", tags=["tracker"])


def _own(db: Session, uid: str, app_id: int) -> Application:
    """Every lookup is scoped to the signed-in user. Others' records look like 'not found'."""
    row = db.scalar(select(Application).where(Application.id == app_id, Application.uid == uid))
    if not row:
        raise HTTPException(404, "Application not found.")
    return row


def log_event(db: Session, uid: str, app: Application, old: str | None, new: str) -> None:
    db.add(ApplicationEvent(application_id=app.id, uid=uid, from_status=old, to_status=new))


@router.get("", response_model=list[ApplicationOut])
def list_applications(status: str | None = None, uid: str = Depends(get_current_uid), db: Session = Depends(get_db)):
    q = select(Application).where(Application.uid == uid).order_by(Application.updated_at.desc())
    if status:
        q = q.where(Application.status == status)
    return db.scalars(q).all()


@router.post("", response_model=ApplicationOut, status_code=201)
def create_application(body: ApplicationIn, uid: str = Depends(get_current_uid), db: Session = Depends(get_db)):
    data = body.model_dump()
    data["job_url"] = str(body.job_url) if body.job_url else None
    if body.status == "applied" and not body.applied_on:
        data["applied_on"] = date.today()  # the user chose "applied", so today is a reasonable default
    row = Application(uid=uid, **data)
    db.add(row)
    db.flush()
    log_event(db, uid, row, None, row.status)
    db.commit()
    return row


@router.get("/upcoming", response_model=list[ApplicationOut])
def upcoming(uid: str = Depends(get_current_uid), db: Session = Depends(get_db)):
    """Applications with a reminder or interview date today or later (the user's own dates)."""
    today = date.today()
    rows = db.scalars(select(Application).where(Application.uid == uid)).all()
    due = [a for a in rows if (a.reminder_date and a.reminder_date >= today) or (a.interview_date and a.interview_date >= today)]
    due.sort(key=lambda a: min(d for d in (a.reminder_date, a.interview_date) if d and d >= today))
    return due[:10]


@router.get("/{app_id}", response_model=ApplicationDetail)
def get_application(app_id: int, uid: str = Depends(get_current_uid), db: Session = Depends(get_db)):
    row = _own(db, uid, app_id)
    events = db.scalars(select(ApplicationEvent).where(ApplicationEvent.application_id == row.id,
                                                       ApplicationEvent.uid == uid).order_by(ApplicationEvent.at)).all()
    out = ApplicationDetail.model_validate(row)
    out.history = events
    return out


@router.patch("/{app_id}", response_model=ApplicationOut)
def update_application(app_id: int, body: ApplicationUpdate, uid: str = Depends(get_current_uid),
                       db: Session = Depends(get_db)):
    row = _own(db, uid, app_id)
    changes = body.model_dump(exclude_unset=True)
    if "job_url" in changes:
        changes["job_url"] = str(changes["job_url"]) if changes["job_url"] else None
    for required in ("company", "job_title", "status"):
        if required in changes and changes[required] is None:
            raise HTTPException(422, f"{required} cannot be empty.")
    old_status = row.status
    for k, v in changes.items():
        setattr(row, k, v)
    if row.status != old_status:
        if row.status == "applied" and not row.applied_on:
            row.applied_on = date.today()
        log_event(db, uid, row, old_status, row.status)
    db.commit()
    return row


@router.delete("/{app_id}", status_code=204)
def delete_application(app_id: int, uid: str = Depends(get_current_uid), db: Session = Depends(get_db)):
    row = _own(db, uid, app_id)
    for ev in db.scalars(select(ApplicationEvent).where(ApplicationEvent.application_id == row.id)):
        db.delete(ev)
    db.delete(row)
    db.commit()
    return Response(status_code=204)
