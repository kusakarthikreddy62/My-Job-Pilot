from fastapi import APIRouter, Depends, HTTPException

from app.content.coding_data import COMPANY_FOCUS
from app.content.interview_data import QUESTIONS, TOPICS
from app.core.deps import rate_limit
from app.schemas.api import CompanyInterviewIn, FeedbackIn, JobInterviewIn
from app.services import ai_service

router = APIRouter(prefix="/api/interview", tags=["interview"])

QSHAPE = ('{"questions":[{"question":"...","answer":"...","simple_explanation":"...","example":"...",'
          '"difficulty":"Easy|Medium|Hard","follow_ups":["..."],"related_topics":["..."]}]}')
SYSTEM = ("You write interview PRACTICE material for beginners. Be technically correct and use simple language. "
          "Never claim a question was asked by any specific company. Do not invent facts about companies. "
          f"Return JSON only in exactly this shape: {QSHAPE}")


def _clean(items, provenance: str) -> list[dict]:
    out = []
    for i, it in enumerate(items if isinstance(items, list) else []):
        if not isinstance(it, dict) or not isinstance(it.get("question"), str) or not isinstance(it.get("answer"), str):
            continue
        diff = it.get("difficulty") if it.get("difficulty") in ("Easy", "Medium", "Hard") else "Medium"
        out.append({"id": f"ai-{i}", "topic": "AI generated", "question": it["question"][:600], "answer": it["answer"][:3000],
                    "simple_explanation": str(it.get("simple_explanation", ""))[:1500], "example": str(it.get("example", ""))[:1500],
                    "difficulty": diff, "follow_ups": [str(x)[:300] for x in (it.get("follow_ups") or [])][:5],
                    "related_topics": [str(x)[:80] for x in (it.get("related_topics") or [])][:6], "provenance": provenance})
    return out


@router.get("/general")
def general(topic: str | None = None):
    items = [{"id": f"iv-{i}", **q} for i, q in enumerate(QUESTIONS) if not topic or q["topic"] == topic]
    return {"topics": TOPICS, "questions": items,
            "label": "Practice questions written for this app. They are not verified company questions."}


@router.post("/job-specific")
async def job_specific(body: JobInterviewIn, uid: str = Depends(rate_limit("interview-ai", 10))):
    prompt = (f"Create 8 interview practice questions for this job. Cover required skills, responsibilities and the "
              f"technology stack mentioned. Mix technical and role-related questions.\nJOB TITLE: {body.job_title}\n"
              f"JOB DESCRIPTION:\n{body.description[:6000]}")
    try:
        data = ai_service.parse_json(await ai_service.generate(prompt, system=SYSTEM, json_mode=True, temperature=0.4))
    except ai_service.AIUnavailable as e:
        raise HTTPException(503, str(e)) from None
    qs = _clean(data.get("questions") if isinstance(data, dict) else data, "ai_generated")
    if not qs:
        raise HTTPException(502, "The AI did not return usable questions. Please try again.")
    return {"questions": qs, "label": "AI-generated practice questions based on this job description. Review answers critically; they may contain mistakes."}


@router.post("/company")
async def company(body: CompanyInterviewIn, uid: str = Depends(rate_limit("interview-ai", 10))):
    focus = COMPANY_FOCUS.get(next((c for c in COMPANY_FOCUS if c.lower() == body.company.strip().lower()), ""), [])
    result = {
        "company": body.company, "role": body.role,
        "verified_questions": [],
        "verified_note": "My Job Pilot does not hold verified historical interview questions for any company. Check candidate-experience sites yourself and treat them as unconfirmed.",
        "community_reported": [],
        "community_note": "No community-reported questions are stored. Candidate-experience sites (for example GeeksforGeeks or Glassdoor) publish these; read them there and keep their attribution. Treat them as unconfirmed.",
        "commonly_reported_topics": focus,
        "commonly_reported_note": ("Topic areas that preparation guides commonly associate with this company, for coding practice. Not a list of real questions."
                                   if focus else "No curated topic list for this company. The AI section below is general role preparation."),
        "questions": [], "ai_error": None,
        "label": "AI-generated practice questions for the role. They were NOT asked by the company, and AI may be wrong about company details.",
    }
    prompt = (f"Create 8 practice interview questions for a '{body.role}' role at a company like {body.company}. "
              "Include technical, coding-style, HR and project-related questions with follow-ups. "
              "Base them only on the role, not on claims about the company's real interviews.")
    try:
        data = ai_service.parse_json(await ai_service.generate(prompt, system=SYSTEM, json_mode=True, temperature=0.4))
        result["questions"] = _clean(data.get("questions") if isinstance(data, dict) else data, "ai_generated")
    except ai_service.AIUnavailable as e:
        result["ai_error"] = str(e)
    return result


FEEDBACK_SYSTEM = ("You give constructive feedback on a candidate's practice interview answer. Judge ONLY what the candidate wrote. "
                   "Do not invent facts about the candidate or the company, and do not rewrite their experience. "
                   'Return JSON only: {"strengths":["..."],"improvements":["..."],"missing_points":["..."],"overall":"one short sentence"} '
                   "with at most 4 items per list. Be kind, specific and brief.")


@router.post("/feedback")
async def feedback(body: FeedbackIn, uid: str = Depends(rate_limit("interview-ai", 10))):
    """Optional AI review of the user's own practice answer. The text is sent to the AI provider only when the user clicks."""
    prompt = f"QUESTION: {body.question}\n\nCANDIDATE ANSWER:\n{body.answer}"
    try:
        data = ai_service.parse_json(await ai_service.generate(prompt, system=FEEDBACK_SYSTEM, json_mode=True, temperature=0.3))
    except ai_service.AIUnavailable as e:
        raise HTTPException(503, str(e)) from None
    if not isinstance(data, dict):
        raise HTTPException(502, "The AI did not return usable feedback. Please try again.")

    def items(key: str) -> list[str]:
        v = data.get(key)
        return [str(x)[:400] for x in v][:4] if isinstance(v, list) else []

    return {"strengths": items("strengths"), "improvements": items("improvements"), "missing_points": items("missing_points"),
            "overall": str(data.get("overall", ""))[:400], "note": "AI feedback is a suggestion, not a grade."}
