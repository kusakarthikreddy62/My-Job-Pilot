"""Pure rules that turn a user's REAL activity counts into suggested next steps. Nothing here is invented data."""


def next_actions(*, has_prefs: bool, resume_runs: int, applications_by_status: dict[str, int], aptitude_attempted: int,
                 coding_solved: int, interview_reviewed: int, interview_soon: bool, max_items: int = 4) -> list[dict]:
    a: list[dict] = []
    total = sum(applications_by_status.values())
    if interview_soon:
        a.append({"text": "You have an interview coming up. Practise likely questions.", "to": "/interview"})
    if not has_prefs:
        a.append({"text": "Set your job preferences to get matching jobs on this page.", "to": "/"})
    if total == 0:
        a.append({"text": "Search for jobs and save the ones you like.", "to": "/jobs"})
    if resume_runs == 0:
        a.append({"text": "Check your resume against a job you are interested in.", "to": "/resume"})
    saved_only = applications_by_status.get("saved", 0) + applications_by_status.get("interested", 0)
    if saved_only and not applications_by_status.get("applied", 0):
        a.append({"text": f"You have {saved_only} saved job(s). Review them and apply on the employer’s site.", "to": "/tracker"})
    if applications_by_status.get("applied", 0) and interview_reviewed == 0:
        a.append({"text": "You have applied to jobs. Start interview preparation.", "to": "/interview"})
    if aptitude_attempted == 0:
        a.append({"text": "Take your first aptitude practice test.", "to": "/aptitude"})
    if coding_solved == 0:
        a.append({"text": "Try an easy coding problem.", "to": "/coding"})
    return a[:max_items]
