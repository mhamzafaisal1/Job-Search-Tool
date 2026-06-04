"""
Fetches jobs from Adzuna and JSearch (RapidAPI), deduplicates, and returns
a clean list of Job objects ready for analysis.
"""

import requests
import hashlib
import time
from rich.console import Console
from modules.models import Job, JobSource
from config import settings

console = Console()

JOB_ROLES = [
    "Software Engineer",
    "Backend Developer",
    "Full Stack Developer",
]

ADZUNA_BASE = "https://api.adzuna.com/v1/api/jobs"
JSEARCH_BASE = "https://jsearch.p.rapidapi.com/search"


def _make_job_id(url: str, company: str, title: str) -> str:
    """Stable ID from url or company+title combo."""
    raw = url or f"{company.lower()}-{title.lower()}"
    return hashlib.md5(raw.encode()).hexdigest()[:12]


# ── Adzuna ────────────────────────────────────────────────────────────────────

def fetch_adzuna(role: str, n: int = 5) -> list[Job]:
    if not settings.adzuna_app_id or not settings.adzuna_app_key:
        console.print("[yellow]Adzuna skipped — ADZUNA_APP_ID / ADZUNA_APP_KEY not set[/yellow]")
        return []
    country = settings.job_search_country
    url = f"{ADZUNA_BASE}/{country}/search/1"
    params = {
        "app_id": settings.adzuna_app_id,
        "app_key": settings.adzuna_app_key,
        "what": role,
        "where": settings.job_search_city,
        "results_per_page": n,
        "content-type": "application/json",
    }

    try:
        resp = requests.get(url, params=params, timeout=10)
        resp.raise_for_status()
        data = resp.json()
    except Exception as e:
        console.print(f"[yellow]Adzuna error for '{role}': {e}[/yellow]")
        return []

    jobs = []
    for item in data.get("results", []):
        company = item.get("company", {}).get("display_name", "Unknown")
        title = item.get("title", "")
        job_url = item.get("redirect_url", "")
        salary_min = item.get("salary_min")
        salary_max = item.get("salary_max")
        salary = None
        if salary_min and salary_max:
            salary = f"${int(salary_min):,} - ${int(salary_max):,}"
        elif salary_min:
            salary = f"From ${int(salary_min):,}"

        jobs.append(Job(
            id=_make_job_id(job_url, company, title),
            title=title,
            company=company,
            location=item.get("location", {}).get("display_name", settings.job_search_city),
            description=item.get("description", ""),
            url=job_url,
            salary=salary,
            date_posted=item.get("created", ""),
            source=JobSource.ADZUNA,
        ))

    return jobs


# ── JSearch (RapidAPI) ────────────────────────────────────────────────────────

def fetch_jsearch(role: str, n: int = 5) -> list[Job]:
    if not settings.jsearch_api_key:
        console.print("[yellow]JSearch skipped — JSEARCH_API_KEY not set[/yellow]")
        return []
    headers = {
        "X-RapidAPI-Key": settings.jsearch_api_key,
        "X-RapidAPI-Host": "jsearch.p.rapidapi.com",
    }
    params = {
        "query": f"{role} in {settings.job_search_city}",
        "page": "1",
        "num_pages": "1",
    }

    try:
        resp = requests.get(JSEARCH_BASE, headers=headers, params=params, timeout=10)
        resp.raise_for_status()
        data = resp.json()
    except Exception as e:
        console.print(f"[yellow]JSearch error for '{role}': {e}[/yellow]")
        return []

    jobs = []
    for item in (data.get("data") or [])[:n]:
        title = item.get("job_title", "")
        company = item.get("employer_name", "Unknown")
        job_url = item.get("job_apply_link") or item.get("job_google_link", "")

        salary = None
        s_min = item.get("job_min_salary")
        s_max = item.get("job_max_salary")
        s_period = item.get("job_salary_period", "")
        if s_min and s_max:
            salary = f"${int(s_min):,} - ${int(s_max):,} {s_period}".strip()

        jobs.append(Job(
            id=_make_job_id(job_url, company, title),
            title=title,
            company=company,
            location=f"{item.get('job_city', '')}, {item.get('job_state', '')}".strip(", "),
            description=item.get("job_description", ""),
            url=job_url,
            salary=salary,
            date_posted=item.get("job_posted_at_datetime_utc", ""),
            source=JobSource.JSEARCH,
        ))

    return jobs


# ── Deduplication ─────────────────────────────────────────────────────────────

def _is_duplicate(job: Job, seen: list[Job]) -> bool:
    """Deduplicate by URL, then by company+title similarity."""
    for s in seen:
        if job.url and job.url == s.url:
            return True
        # fuzzy: same company and title starts with same 20 chars
        if (job.company.lower() == s.company.lower() and
                job.title.lower()[:20] == s.title.lower()[:20]):
            return True
    return False


# ── Main entry point ──────────────────────────────────────────────────────────

def fetch_all_jobs(limit_per_source: int | None = None) -> list[Job]:
    n = limit_per_source or settings.jobs_per_source
    all_jobs: list[Job] = []

    console.print(f"\n[bold cyan]Fetching jobs from Adzuna + JSearch...[/bold cyan]")

    for role in JOB_ROLES:
        console.print(f"  [dim]→ {role}[/dim]")

        az_jobs = fetch_adzuna(role, n)
        time.sleep(0.5)
        js_jobs = fetch_jsearch(role, n)
        time.sleep(0.5)

        for job in az_jobs + js_jobs:
            if not _is_duplicate(job, all_jobs):
                all_jobs.append(job)

    console.print(f"[green]✓ {len(all_jobs)} unique jobs fetched[/green]")
    return all_jobs
