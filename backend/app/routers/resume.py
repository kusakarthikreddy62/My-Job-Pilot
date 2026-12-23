import asyncio
import logging
import threading

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import rate_limit
from app.db.models import ResumeRun
from app.db.session import get_db
from app.schemas.api import DocxIn
from app.services import ai_service, matcher
from app.services.docx_export import text_to_docx
from app.services.resume_parser import ResumeError, extract_text, validate_upload

router = APIRouter(prefix="/api/resume", tags=["resume"])
log = logging.getLogger("jobpilot.resume")
_RESUME_PROCESSING_SLOTS = threading.BoundedSemaphore(2)

SYSTEM = """You improve resumes for a specific job. STRICT RULES:
- Use ONLY facts present in the RESUME or in USER_EXTRA_INFO. Never invent skills, employers, internships, projects, certifications, numbers, achievements or degrees.
- 'existing' must be copied VERBATIM from the resume (one line or sentence).
- 'suggested' rewords that same fact to better address a job requirement, using stronger verbs and clearer structure. If a number is not in the resume, do not add one.
- Do not suggest adding a skill the resume does not show. If a job skill is missing, you may mention it in 'why' as something the candidate could learn or add ONLY if true.
Return JSON only: {"suggestions":[{"existing":"...","suggested":"...","why":"...","requirement":"..."}]} with at most 6 items."""


def _process_resume(kind: str, data: bytes, job_description: str) -> tuple[str, dict, dict, list[str]]:
    text = extract_text(kind, data)
    result = matcher.compare(text, job_description)
    sections = matcher.extract_sections(text)
    return text, result, sections, matcher.missing_information(sections)


async def _analyze_with_slot(file: UploadFile, job_description: str, job_title: str, extra_info: str,
                             use_ai: bool, ai_consent: bool, uid: str, db: Session,
                             slot: threading.BoundedSemaphore) -> dict:
    data = b""
    worker_owns_slot = False
    try:
        try:
            s = get_settings()
            data = await file.read(s.max_resume_mb * 1024 * 1024 + 1)  # never read more than the limit + 1 byte
            kind = validate_upload(file.filename or "", data, s.max_resume_mb)
            worker = asyncio.create_task(asyncio.to_thread(_process_resume, kind, data, job_description))
            try:
                text, result, sections, missing_information = await asyncio.shield(worker)
            except asyncio.CancelledError:
                worker.add_done_callback(lambda _: slot.release())
                worker_owns_slot = True
                raise
        except ResumeError as e:
            raise HTTPException(422, str(e)) from None
        data = b""
        return await _finish_analysis(
            text, result, sections, missing_information, job_description, job_title, extra_info,
            use_ai, ai_consent, uid, db,
        )
    finally:
        data = b""
        if not worker_owns_slot:
            slot.release()


async def _finish_analysis(text: str, result: dict, sections: dict, missing_information: list[str],
                           job_description: str, job_title: str, extra_info: str, use_ai: bool,
                           ai_consent: bool, uid: str, db: Session) -> dict:
    suggestions: list[dict] = []
    ai_note = None
    if use_ai:
        prompt = (f"JOB TITLE: {job_title[:200]}\nJOB DESCRIPTION:\n{job_description[:6000]}\n\n"
                  f"RESUME:\n{text[:8000]}\n\nUSER_EXTRA_INFO:\n{extra_info[:1500] or '(none)'}")
        try:
            raw = ai_service.parse_json(await ai_service.generate(prompt, system=SYSTEM, json_mode=True, temperature=0.2))
            items = raw.get("suggestions", []) if isinstance(raw, dict) else []
            for it in items[:6]:
                if not isinstance(it, dict) or not all(isinstance(it.get(k), str) for k in ("existing", "suggested", "why")):
                    continue
                check = matcher.verify_suggestion(text + "\n" + extra_info, it["existing"], it["suggested"])
                if not check["existing_found_in_resume"]:
                    continue  # the AI quoted something that is not in the resume: discard
                suggestions.append({"existing": it["existing"], "suggested": it["suggested"], "why": it["why"],
                                    "requirement": str(it.get("requirement", ""))[:300],
                                    "needs_review": bool(check["introduces_new_skills"]),
                                    "warning": (f"Mentions skills not found in your resume: {', '.join(check['introduces_new_skills'])}. "
                                                "Keep only if this is true for you.") if check["introduces_new_skills"] else None})
            if items and not suggestions:
                ai_note = "The AI's suggestions could not be matched to your resume text, so none are shown."
        except ai_service.AIUnavailable as e:
            ai_note = str(e)

    db.add(ResumeRun(uid=uid, job_title=job_title[:300] or None, score=result["score"]))
    db.commit()
    return {**result, "extracted": sections, "missing_information": missing_information,
            "ai_used": bool(use_ai and ai_consent), "suggestions": suggestions, "ai_note": ai_note, "resume_text": text,
            "stored": "Your resume file and text are not stored. Only the job title and score are saved for your dashboard."}


@router.post("/analyze")
async def analyze(file: UploadFile = File(...), job_description: str = Form(""), job_title: str = Form(""),
                  extra_info: str = Form(""), use_ai: bool = Form(False), ai_consent: bool = Form(False),
                  uid: str = Depends(rate_limit("resume", 6)), db: Session = Depends(get_db)):
    if len(job_description.strip()) < 30:
        raise HTTPException(422, "Please select a job or paste a job description (at least a few sentences).")
    if use_ai and not ai_consent:
        raise HTTPException(422, "To get AI suggestions you must agree to send your resume text to the AI provider (Google Gemini). "
                                 "Untick AI suggestions to analyze without sending anything out.")
    slot = _RESUME_PROCESSING_SLOTS
    if not slot.acquire(blocking=False):
        raise HTTPException(503, "Resume analysis is busy. Please try again shortly.")
    return await _analyze_with_slot(file, job_description, job_title, extra_info,
                                    use_ai, ai_consent, uid, db, slot)


@router.post("/export-docx")
def export_docx(body: DocxIn, uid: str = Depends(rate_limit("docx", 20))):
    """Builds a .docx from the user's edited draft. Nothing is stored."""
    data = text_to_docx(body.text)
    return Response(content=data, media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    headers={"Content-Disposition": 'attachment; filename="improved-resume-draft.docx"'})


@router.delete("/history")
def delete_history(uid: str = Depends(rate_limit("resume-history", 10)), db: Session = Depends(get_db)):
    """Removes the stored analysis summaries (job title, score, date). Resume files are never stored."""
    n = db.execute(delete(ResumeRun).where(ResumeRun.uid == uid)).rowcount
    db.commit()
    return {"deleted": n}
