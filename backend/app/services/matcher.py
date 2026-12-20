"""Deterministic resume ↔ job comparison. Produces an ESTIMATE only; it is not an ATS score."""
import re

from app.services.skills import extract_skills

SECTION_WORDS = {
    "education": ["education", "academic"],
    "experience": ["experience", "employment", "internship", "work history"],
    "projects": ["project"],
    "skills": ["skills", "technologies", "technical skills"],
}
DISCLAIMER = ("This alignment score is an estimate based on keyword overlap. It is not an ATS result "
              "and does not predict whether you will be shortlisted or hired.")


def _words(text: str) -> set[str]:
    stop = {"the", "and", "for", "with", "you", "our", "will", "are", "have", "has", "from", "that", "this", "your",
            "who", "can", "all", "any", "not", "but", "such", "into", "work", "team", "role", "job", "years", "year",
            "experience", "ability", "strong", "good", "knowledge", "etc", "must", "should", "using", "use", "new"}
    return {w for w in re.findall(r"[a-z][a-z0-9+#.\-]{3,}", text.lower()) if w not in stop}


def detect_sections(resume_text: str) -> dict[str, bool]:
    lines = [ln.strip().lower() for ln in resume_text.splitlines() if 0 < len(ln.strip()) < 40]
    return {name: any(any(w in ln for w in words) for ln in lines) for name, words in SECTION_WORDS.items()}


def formatting_issues(resume_text: str) -> list[str]:
    issues: list[str] = []
    n = len(resume_text.split())
    if n < 120:
        issues.append("The resume has very little text (under ~120 words). Add detail about projects, internships or experience.")
    if n > 1200:
        issues.append("The resume is long (over ~1200 words). Most recruiters prefer 1–2 pages.")
    if not re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", resume_text):
        issues.append("No email address was found in the text.")
    if not re.search(r"(\+?\d[\d\s\-()]{8,}\d)", resume_text):
        issues.append("No phone number was found in the text.")
    sections = detect_sections(resume_text)
    for name, present in sections.items():
        if not present:
            issues.append(f"No clear '{name.title()}' section heading was detected.")
    if not re.search(r"^[\s]*[-•*▪●]", resume_text, re.MULTILINE):
        issues.append("No bullet points detected. Bullets make achievements easier to scan.")
    if not re.search(r"\d+\s*%|\b\d{2,}\b", resume_text):
        issues.append("No numbers found. Where true, add measurable results (counts, percentages, sizes).")
    return issues


def compare(resume_text: str, job_text: str) -> dict:
    resume_skills = extract_skills(resume_text)
    job_skills = extract_skills(job_text)
    matching = [s for s in job_skills if s in resume_skills]
    missing = [s for s in job_skills if s not in resume_skills]

    # "needs stronger evidence": skill listed but never appears in an experience/project line
    lines = [ln for ln in resume_text.splitlines() if len(ln.split()) > 6]
    weak = [s for s in matching if sum(1 for ln in lines if s in extract_skills(ln)) == 0]

    jw, rw = _words(job_text), _words(resume_text)
    keyword_overlap = (len(jw & rw) / len(jw)) if jw else 0.0
    skill_ratio = (len(matching) / len(job_skills)) if job_skills else None
    if skill_ratio is None:
        score = round(keyword_overlap * 100)
        basis = "No recognisable skills were found in the job text, so only general keyword overlap was used."
    else:
        score = round((0.7 * skill_ratio + 0.3 * keyword_overlap) * 100)
        basis = "70% skill overlap + 30% general keyword overlap."
    top_keywords = sorted(jw - rw, key=lambda w: (-len(w), w))[:15]

    return {
        "score": max(0, min(100, score)),
        "score_basis": basis,
        "disclaimer": DISCLAIMER,
        "resume_skills": resume_skills,
        "job_skills": job_skills,
        "matching_skills": matching,
        "missing_skills": missing,
        "skills_needing_evidence": weak,
        "missing_keywords": top_keywords,
        "sections_found": detect_sections(resume_text),
        "formatting_issues": formatting_issues(resume_text),
    }


def verify_suggestion(resume_text: str, existing: str, suggested: str) -> dict:
    """Guard against invented content: 'existing' must really be in the resume, and the suggestion
    must not introduce skills absent from both the resume and the user's extra info."""
    norm = lambda s: re.sub(r"\s+", " ", s.lower()).strip()
    existing_ok = bool(existing.strip()) and norm(existing) in norm(resume_text)
    new_skills = [s for s in extract_skills(suggested) if s not in extract_skills(resume_text)]
    return {"existing_found_in_resume": existing_ok, "introduces_new_skills": new_skills,
            "trusted": existing_ok and not new_skills}


HEADINGS = {
    "education": ("education", "academic", "qualification"),
    "experience": ("experience", "employment", "work history", "internship"),
    "projects": ("project",),
    "skills": ("skills", "technologies", "technical skills"),
    "certifications": ("certification", "courses", "licence", "license"),
    "summary": ("summary", "objective", "profile", "about"),
}


def _heading_of(line: str) -> str | None:
    t = line.strip().strip(":").lower()
    if not t or len(t) > 40 or len(t.split()) > 4:
        return None
    for name, words in HEADINGS.items():
        if any(w in t for w in words):
            return name
    return None


def extract_sections(resume_text: str, max_lines: int = 12) -> dict[str, list[str]]:
    """Group the resume's own lines under the heading they appear below. Only text from the resume is returned."""
    out: dict[str, list[str]] = {}
    current: str | None = None
    for raw in resume_text.splitlines():
        line = raw.strip()
        if not line:
            continue
        head = _heading_of(line)
        if head:
            current = head
            out.setdefault(current, [])
            continue
        if current and len(out[current]) < max_lines:
            out[current].append(line[:300])
    return {k: v for k, v in out.items() if v}


def missing_information(sections: dict[str, list[str]]) -> list[str]:
    labels = {"education": "Education details", "experience": "Work or internship experience (or say 'Fresher')",
              "projects": "Projects", "skills": "A skills list", "summary": "A short professional summary (optional)",
              "certifications": "Certifications or courses (optional)"}
    return [f"{label} not found in the resume text." for key, label in labels.items() if key not in sections]
