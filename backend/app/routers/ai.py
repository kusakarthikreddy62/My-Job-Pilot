from fastapi import APIRouter, Depends, HTTPException

from app.core.deps import rate_limit
from app.schemas.api import ChatIn
from app.services import ai_service

router = APIRouter(prefix="/api/ai", tags=["ai"])

SYSTEM = """You are the My Job Pilot assistant, helping students, graduates and professionals with careers,
technical questions, coding, aptitude, interviews and resumes. Rules:
- Explain simply, as to a beginner. Give short examples.
- Do not make up facts. If you are unsure, say so plainly. Mark clearly what is a fact and what is a suggestion.
- You cannot browse the internet. For current salaries, openings, company news or deadlines, say you cannot verify them and suggest official sources.
- Never invent company interview questions or claim a question was asked by a company.
- Never invent details about the user's background; only use what they or the provided CONTEXT state.
- For resume help, only reword real experience; never add fake skills or achievements."""


@router.post("/chat")
async def chat(body: ChatIn, uid: str = Depends(rate_limit("ai-chat", 12))):
    convo = "\n".join(f"{m.role.upper()}: {m.content}" for m in body.history[-8:])
    prompt = (f"CONTEXT (may be empty):\n{body.context or '(none)'}\n\nCONVERSATION SO FAR:\n{convo or '(new conversation)'}\n\n"
              f"USER: {body.message}\nASSISTANT:")
    try:
        text = await ai_service.generate(prompt, system=SYSTEM, temperature=0.4)
    except ai_service.AIUnavailable as e:
        raise HTTPException(503, str(e)) from None
    return {"reply": text, "note": "AI answers can be wrong. Verify important information."}
