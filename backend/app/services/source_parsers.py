"""Pure parsers: provider JSON payload -> normalized jobs. No network access here."""
from app.services.normalize import build_job, format_salary


def parse_remotive(payload: dict) -> list[dict]:
    out = []
    for j in payload.get("jobs", []):
        job = build_job(source="remotive", external_id=j.get("id"), title=j.get("title"), company=j.get("company_name"),
                        location=j.get("candidate_required_location"), url=j.get("url"), description=j.get("description"),
                        posted=j.get("publication_date"), salary_text=(j.get("salary") or None),
                        raw_type=j.get("job_type"), remote_flag=True, tags=j.get("tags"))
        if job:
            out.append(job)
    return out


def parse_arbeitnow(payload: dict) -> list[dict]:
    out = []
    for j in payload.get("data", []):
        job = build_job(source="arbeitnow", external_id=j.get("slug"), title=j.get("title"), company=j.get("company_name"),
                        location=j.get("location"), url=j.get("url"), description=j.get("description"),
                        posted=j.get("created_at"), raw_type=" ".join(j.get("job_types") or []),
                        remote_flag=bool(j.get("remote")), tags=j.get("tags"))
        if job:
            out.append(job)
    return out


def parse_adzuna(payload: dict) -> list[dict]:
    out = []
    for j in payload.get("results", []):
        salary = format_salary(j.get("salary_min"), j.get("salary_max"), "₹" if payload.get("_country") == "in" else None)
        if j.get("salary_is_predicted") in ("1", 1, True):
            salary = f"{salary} (estimated by Adzuna)" if salary else None
        job = build_job(source="adzuna", external_id=j.get("id"), title=j.get("title"),
                        company=(j.get("company") or {}).get("display_name"),
                        location=(j.get("location") or {}).get("display_name"), url=j.get("redirect_url"),
                        description=j.get("description"), posted=j.get("created"), salary_text=salary,
                        raw_type=f"{j.get('contract_time') or ''} {j.get('contract_type') or ''}")
        if job:
            out.append(job)
    return out
