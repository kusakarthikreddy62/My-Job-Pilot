import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.content import aptitude
from app.content.coding_data import COMPANY_FOCUS, COMPANY_NOTE, PROBLEMS, TOPICS, public_view
from app.core.security import get_current_uid
from app.db.models import PracticeAttempt
from app.db.session import get_db
from app.schemas.api import AptitudeSubmit, ReviewedIn

router = APIRouter(prefix="/api/practice", tags=["practice"])
_BY_ID = {p["id"]: p for p in PROBLEMS}


# ---------- coding ----------
@router.get("/coding/meta")
def coding_meta():
    return {"topics": TOPICS, "companies": COMPANY_FOCUS, "company_note": COMPANY_NOTE}


@router.get("/coding/progress")
def coding_progress(uid: str = Depends(get_current_uid), db: Session = Depends(get_db)):
    solved = set(db.scalars(select(PracticeAttempt.item_id).where(PracticeAttempt.uid == uid, PracticeAttempt.kind == "coding",
                                                                   PracticeAttempt.correct.is_(True))))
    out = []
    for t in TOPICS:
        ids = [p["id"] for p in PROBLEMS if p["topic"] == t]
        out.append({"topic": t, "total": len(ids), "solved": len([i for i in ids if i in solved])})
    return out


@router.get("/coding")
def coding_list(topic: str | None = None, difficulty: str | None = None, company: str | None = None,
                uid: str = Depends(get_current_uid), db: Session = Depends(get_db)):
    items = PROBLEMS
    if company in COMPANY_FOCUS:
        items = [p for p in items if p["topic"] in COMPANY_FOCUS[company]]
    if topic:
        items = [p for p in items if p["topic"] == topic]
    if difficulty:
        items = [p for p in items if p["difficulty"] == difficulty]
    solved = set(db.scalars(select(PracticeAttempt.item_id).where(PracticeAttempt.uid == uid, PracticeAttempt.kind == "coding",
                                                                   PracticeAttempt.correct.is_(True))))
    return [{**public_view(p), "solved": p["id"] in solved} for p in items]


@router.get("/coding/{pid}")
def coding_get(pid: str):
    if pid not in _BY_ID:
        raise HTTPException(404, "Problem not found.")
    return public_view(_BY_ID[pid])


@router.get("/coding/{pid}/solution")
def coding_solution(pid: str):
    if pid not in _BY_ID:
        raise HTTPException(404, "Problem not found.")
    return public_view(_BY_ID[pid], with_solution=True)


@router.post("/coding/{pid}/solved")
def coding_mark(pid: str, solved: bool = True, uid: str = Depends(get_current_uid), db: Session = Depends(get_db)):
    if pid not in _BY_ID:
        raise HTTPException(404, "Problem not found.")
    db.add(PracticeAttempt(uid=uid, kind="coding", item_id=pid, category=_BY_ID[pid]["topic"], correct=solved))
    db.commit()
    return {"ok": True}


# ---------- aptitude ----------
@router.get("/aptitude/meta")
def aptitude_meta():
    return {"categories": aptitude.CATEGORIES, "topics": aptitude.TOPICS, "companies": aptitude.COMPANY_SETS, "company_note": aptitude.COMPANY_NOTE}


@router.get("/aptitude/questions")
def aptitude_questions(category: str | None = None, difficulty: str | None = None, company: str | None = None,
                       topic: str | None = None,
                       n: int = Query(10, ge=1, le=50), uid: str = Depends(get_current_uid)):
    return {"session_id": uuid.uuid4().hex[:16],
            "questions": aptitude.list_questions(category, difficulty, company, n, topic=topic)}


@router.post("/aptitude/submit")
def aptitude_submit(body: AptitudeSubmit, uid: str = Depends(get_current_uid), db: Session = Depends(get_db)):
    graded = aptitude.grade(body.answers)
    if graded["total"] == 0:
        raise HTTPException(422, "No valid answers were submitted.")
    sid = body.session_id or uuid.uuid4().hex[:16]
    for r in graded["results"]:
        db.add(PracticeAttempt(uid=uid, kind="aptitude", item_id=r["id"], category=r["category"],
                               correct=r["is_correct"], session_id=sid))
    db.commit()
    return {**graded, "session_id": sid}


@router.get("/aptitude/history")
def aptitude_history(uid: str = Depends(get_current_uid), db: Session = Depends(get_db)):
    base = (PracticeAttempt.uid == uid) & (PracticeAttempt.kind == "aptitude")
    rows = db.execute(select(PracticeAttempt.category, PracticeAttempt.correct, PracticeAttempt.session_id, PracticeAttempt.at)
                      .where(base).order_by(PracticeAttempt.at.desc())).all()
    cats: dict[str, dict] = {}
    sessions: dict[str, dict] = {}
    for cat, ok, sid, at in rows:
        c = cats.setdefault(cat or "Other", {"category": cat, "attempted": 0, "correct": 0})
        c["attempted"] += 1
        c["correct"] += 1 if ok else 0
        s = sessions.setdefault(sid or "n/a", {"session_id": sid, "at": at.isoformat(), "total": 0, "correct": 0})
        s["total"] += 1
        s["correct"] += 1 if ok else 0
    return {"by_category": list(cats.values()), "sessions": list(sessions.values())[:20],
            "total_attempted": len(rows)}


@router.post("/reviewed")
def mark_reviewed(body: ReviewedIn, uid: str = Depends(get_current_uid), db: Session = Depends(get_db)):
    """Records that the user reviewed an interview question (progress tracking)."""
    exists = db.scalar(select(PracticeAttempt.id).where(PracticeAttempt.uid == uid, PracticeAttempt.kind == "interview",
                                                         PracticeAttempt.item_id == body.item_id))
    if not exists:
        db.add(PracticeAttempt(uid=uid, kind="interview", item_id=body.item_id, category=body.category))
        db.commit()
    return {"ok": True}
