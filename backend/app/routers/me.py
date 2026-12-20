from datetime import UTC, date, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.encoders import jsonable_encoder
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.security import get_current_uid
from app.db.models import Application, ApplicationEvent, PracticeAttempt, Preference, ResumeRun, SavedJob
from app.db.session import get_db
from app.schemas.api import Preferences
from app.services.dashboard_logic import next_actions

router = APIRouter(prefix="/api/me", tags=["me"])


@router.get("/preferences", response_model=Preferences)
def get_prefs(uid: str = Depends(get_current_uid), db: Session = Depends(get_db)):
    row = db.get(Preference, uid)
    return Preferences(**(row.data if row else {}))


@router.put("/preferences", response_model=Preferences)
def put_prefs(body: Preferences, uid: str = Depends(get_current_uid), db: Session = Depends(get_db)):
    row = db.get(Preference, uid)
    if row:
        row.data = body.model_dump()
    else:
        db.add(Preference(uid=uid, data=body.model_dump()))
    db.commit()
    return body


@router.get("/dashboard")
def dashboard(uid: str = Depends(get_current_uid), db: Session = Depends(get_db)):
    """Real numbers only. A new user gets zeros and nulls, which the UI shows as empty states."""
    status_counts = dict(db.execute(select(Application.status, func.count()).where(Application.uid == uid)
                                    .group_by(Application.status)).all())
    saved = db.scalars(select(SavedJob).where(SavedJob.uid == uid).order_by(SavedJob.saved_at.desc()).limit(5)).all()
    saved_total = db.scalar(select(func.count()).select_from(SavedJob).where(SavedJob.uid == uid)) or 0

    def attempts(kind: str):
        total = db.scalar(select(func.count()).select_from(PracticeAttempt).where(PracticeAttempt.uid == uid, PracticeAttempt.kind == kind)) or 0
        ok = db.scalar(select(func.count()).select_from(PracticeAttempt).where(PracticeAttempt.uid == uid, PracticeAttempt.kind == kind,
                                                                               PracticeAttempt.correct.is_(True))) or 0
        return total, ok

    apt_total, apt_ok = attempts("aptitude")
    _, cod_ok = attempts("coding")
    iv_total, _ = attempts("interview")
    runs = db.scalars(select(ResumeRun).where(ResumeRun.uid == uid).order_by(ResumeRun.at.desc()).limit(5)).all()
    last = runs[0] if runs else None
    today = date.today()
    upcoming = [a for a in db.scalars(select(Application).where(Application.uid == uid)).all()
                if (a.reminder_date and a.reminder_date >= today) or (a.interview_date and a.interview_date >= today)]
    upcoming.sort(key=lambda a: min(d for d in (a.reminder_date, a.interview_date) if d and d >= today))
    pref = db.get(Preference, uid)
    has_prefs = bool(pref and (pref.data.get("keywords") or pref.data.get("location")))
    run_count = db.scalar(select(func.count()).select_from(ResumeRun).where(ResumeRun.uid == uid)) or 0
    soon = any(a.interview_date and 0 <= (a.interview_date - today).days <= 7 for a in upcoming)

    # recent activity, merged from the user's own records
    events = db.scalars(select(ApplicationEvent).where(ApplicationEvent.uid == uid).order_by(ApplicationEvent.at.desc()).limit(8)).all()
    app_map = {a.id: a for a in db.scalars(select(Application).where(Application.id.in_([e.application_id for e in events]))).all()} if events else {}
    acts = [{"at": e.at.isoformat(), "text": f"{(app_map[e.application_id].job_title + ' at ' + app_map[e.application_id].company) if e.application_id in app_map else 'An application'}: "
             f"{'added as' if e.from_status is None else 'moved to'} {e.to_status}"} for e in events]
    acts += [{"at": r.at.isoformat(), "text": f"Analyzed resume for {r.job_title or 'a pasted job'} (estimated {r.score}/100)"} for r in runs]
    for p in db.scalars(select(PracticeAttempt).where(PracticeAttempt.uid == uid).order_by(PracticeAttempt.at.desc()).limit(8)).all():
        what = {"aptitude": "Answered an aptitude question", "coding": "Marked a coding problem", "interview": "Reviewed an interview question"}[p.kind]
        acts.append({"at": p.at.isoformat(), "text": f"{what}{f' ({p.category})' if p.category else ''}"})
    acts.sort(key=lambda x: x["at"], reverse=True)

    return {
        "recent_activity": acts[:8],
        "next_actions": next_actions(has_prefs=has_prefs, resume_runs=run_count, applications_by_status=status_counts,
                                     aptitude_attempted=apt_total, coding_solved=cod_ok, interview_reviewed=iv_total, interview_soon=soon),
        "applications": {"by_status": status_counts, "total": sum(status_counts.values())},
        "saved_jobs": {"total": saved_total, "recent": [{"id": j.id, "title": j.title, "company": j.company, "url": j.url} for j in saved]},
        "resume": {"last_score": last.score, "last_job": last.job_title, "at": last.at.isoformat()} if last else None,
        "resume_history": [{"job": r.job_title, "score": r.score, "at": r.at.isoformat()} for r in runs],
        "upcoming": [{"id": a.id, "company": a.company, "job_title": a.job_title, "status": a.status,
                      "reminder_date": a.reminder_date.isoformat() if a.reminder_date else None,
                      "interview_date": a.interview_date.isoformat() if a.interview_date else None} for a in upcoming[:5]],
        "aptitude": {"attempted": apt_total, "correct": apt_ok},
        "coding": {"solved": cod_ok},
        "interview": {"reviewed": iv_total},
    }


@router.get("/export")
def export_my_data(uid: str = Depends(get_current_uid), db: Session = Depends(get_db)):
    """Everything stored about the signed-in user, as a JSON download. Resumes are never stored, so none are included."""
    def rows(model, order):
        return db.scalars(select(model).where(model.uid == uid).order_by(order)).all()

    pref = db.get(Preference, uid)
    data = {
        "exported_at": datetime.now(UTC).isoformat(),
        "preferences": pref.data if pref else {},
        "saved_jobs": rows(SavedJob, SavedJob.id),
        "applications": rows(Application, Application.id),
        "application_history": rows(ApplicationEvent, ApplicationEvent.id),
        "practice_attempts": rows(PracticeAttempt, PracticeAttempt.id),
        "resume_analysis_summaries": rows(ResumeRun, ResumeRun.id),
        "note": "Uploaded resume files and their text are not stored by My Job Pilot.",
    }
    import json

    body = json.dumps(jsonable_encoder(data), indent=2, ensure_ascii=False)
    return Response(content=body, media_type="application/json",
                    headers={"Content-Disposition": 'attachment; filename="my-job-pilot-data.json"'})


@router.delete("/data")
def delete_my_data(confirm: str = Query(""), uid: str = Depends(get_current_uid), db: Session = Depends(get_db)):
    """Permanently deletes all of the user's stored data. Requires ?confirm=DELETE."""
    if confirm != "DELETE":
        raise HTTPException(422, "Type DELETE to confirm.")
    counts = {}
    for model in (ApplicationEvent, Application, SavedJob, PracticeAttempt, ResumeRun, Preference):
        counts[model.__tablename__] = db.execute(delete(model).where(model.uid == uid)).rowcount
    db.commit()
    return {"deleted": counts}
