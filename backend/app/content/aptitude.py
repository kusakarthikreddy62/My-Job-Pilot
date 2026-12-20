"""Aptitude bank loader. Correct answers are kept server-side and revealed only when grading."""
import json
import random
from pathlib import Path

_DATA = json.loads((Path(__file__).parent / "aptitude_data.json").read_text(encoding="utf-8"))
BY_ID = {q["id"]: q for q in _DATA}
CATEGORIES = sorted({q["category"] for q in _DATA})
TOPICS = sorted({q["topic"] for q in _DATA})
COMPANY_SETS = {
    "TCS": ["Quantitative Aptitude", "Logical Reasoning", "Verbal Ability"],
    "Infosys": ["Quantitative Aptitude", "Logical Reasoning", "Verbal Ability"],
    "Accenture": ["Quantitative Aptitude", "Logical Reasoning", "Verbal Ability"],
    "Wipro": ["Quantitative Aptitude", "Logical Reasoning", "Verbal Ability", "Data Interpretation"],
    "Cognizant": ["Quantitative Aptitude", "Logical Reasoning", "Verbal Ability"],
}
COMPANY_NOTE = "Company sets are practice mixes of commonly tested aptitude areas, not copies of real company papers."


def public(q: dict) -> dict:
    return {k: q[k] for k in ("id", "category", "topic", "difficulty", "question", "options")}


def list_questions(category=None, difficulty=None, company=None, n=None, seed=None, topic=None) -> list[dict]:
    items = _DATA
    if company and company in COMPANY_SETS:
        items = [q for q in items if q["category"] in COMPANY_SETS[company]]
    if category:
        items = [q for q in items if q["category"] == category]
    if topic:
        items = [q for q in items if q["topic"] == topic]
    if difficulty:
        items = [q for q in items if q["difficulty"] == difficulty]
    items = list(items)
    random.Random(seed).shuffle(items)
    return [public(q) for q in (items[:n] if n else items)]


def grade(answers: dict[str, int]) -> dict:
    results, correct = [], 0
    for qid, chosen in answers.items():
        q = BY_ID.get(qid)
        if not q:
            continue
        ok = chosen == q["answer"]
        correct += ok
        results.append({"id": qid, "category": q["category"], "chosen": chosen, "correct_index": q["answer"],
                        "is_correct": ok, "explanation": q["explanation"], "shortcut": q["shortcut"],
                        "similar": q["similar"], "question": q["question"], "options": q["options"]})
    return {"total": len(results), "correct": correct, "results": results}
