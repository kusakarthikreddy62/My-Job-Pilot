from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import rate_limit
from app.core.security import get_current_uid
from app.db.models import Application, ApplicationEvent, SavedJob
from app.db.session import get_db
from app.schemas.api import JobIn, LinkIn, SavedJobOut
from app.services.job_sources import SOURCES, search_jobs
from app.services.link_check import check_link

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


@router.get("/search")
async def search(q: str | None = Query(None, max_length=100), location: str | None = Query(None, max_length=100),
                 company: str | None = Query(None, max_length=100), skill: str | None = Query(None, max_length=50),
                 job_type: str | None = Query(None, pattern="^(full_time|internship|part_time|contract)$"),
                 work_mode: str | None = Query(None, pattern="^(remote|hybrid)$"),
                 experience: str | None = Query(None, pattern="^(fresher|experienced)$"),
                 posted_within: int | None = Query(None, ge=1, le=365), page: int = Query(1, ge=1, le=100),
                 page_size: int = Query(20, ge=5, le=50),
                 exclude_expired: bool = Query(False),
                 source: str | None = Query(None), uid: str = Depends(rate_limit("job-search", 20))):
    sources = [source] if source in SOURCES else None
    return await search_jobs(q=q, location=location, job_type=job_type, work_mode=work_mode, experience=experience,
                             company=company, skill=skill, posted_within=posted_within, exclude_expired=exclude_expired,
                             page=page, page_size=page_size,
                             sources=sources)


@router.post("/check-link")
async def link_status(body: LinkIn, uid: str = Depends(rate_limit("link-check", 20))):
    return await check_link(str(body.url))


def _upsert_saved(db: Session, uid: str, job: JobIn) -> SavedJob:
    existing = db.scalar(select(SavedJob).where(SavedJob.uid == uid, SavedJob.dedupe_key == job.dedupe_key))
    if existing:
        return existing
    row = SavedJob(uid=uid, **{**job.model_dump(), "url": str(job.url)})
    db.add(row)
    db.flush()
    return row


def _tracker_row(db: Session, uid: str, saved: SavedJob, status: str) -> Application:
    app = db.scalar(select(Application).where(Application.uid == uid, Application.saved_job_id == saved.id))
    if app:
        return app
    app = Application(uid=uid, company=saved.company, job_title=saved.title, job_url=saved.url,
                      status=status, saved_job_id=saved.id)
    db.add(app)
    db.flush()
    db.add(ApplicationEvent(application_id=app.id, uid=uid, from_status=None, to_status=status))
    return app


@router.post("/saved", response_model=SavedJobOut, status_code=201)
def save_job(job: JobIn, uid: str = Depends(get_current_uid), db: Session = Depends(get_db)):
    saved = _upsert_saved(db, uid, job)
    _tracker_row(db, uid, saved, "saved")
    db.commit()
    return saved


@router.get("/saved", response_model=list[SavedJobOut])
def list_saved(uid: str = Depends(get_current_uid), db: Session = Depends(get_db)):
    return db.scalars(select(SavedJob).where(SavedJob.uid == uid).order_by(SavedJob.saved_at.desc())).all()


@router.delete("/saved/{job_id}", status_code=204)
def unsave(job_id: int, uid: str = Depends(get_current_uid), db: Session = Depends(get_db)):
    row = db.scalar(select(SavedJob).where(SavedJob.id == job_id, SavedJob.uid == uid))
    if not row:
        raise HTTPException(404, "Saved job not found.")
    # the tracker record stays (the user may already have applied); only the link is cleared
    for app in db.scalars(select(Application).where(Application.uid == uid, Application.saved_job_id == row.id)):
        app.saved_job_id = None
    db.delete(row)
    db.commit()
    return Response(status_code=204)


@router.post("/applied", status_code=201)
def mark_applied(job: JobIn, uid: str = Depends(get_current_uid), db: Session = Depends(get_db)):
    """Called only when the user clicks 'I applied'. Nothing is ever submitted on the user's behalf."""
    saved = _upsert_saved(db, uid, job)
    app = _tracker_row(db, uid, saved, "applied")
    if app.status != "applied":
        old = app.status
        app.status = "applied"
        db.add(ApplicationEvent(application_id=app.id, uid=uid, from_status=old, to_status="applied"))
    if not app.applied_on:
        app.applied_on = date.today()
    db.commit()
    return {"application_id": app.id, "saved_job_id": saved.id, "status": app.status}
