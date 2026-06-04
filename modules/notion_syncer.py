"""
Notion integration (API 2025-09-03).
- Creates Jobs + Companies databases with schema on the data source
- Stores database + data_source IDs in .notion_state.json
- Creates job pages under the jobs data source
"""

import json
from pathlib import Path
from datetime import date
from rich.console import Console
from notion_client import Client

from modules.models import Job, JobAnalysis, ApplicationStrategy
from config import settings

console = Console()
notion = Client(auth=settings.notion_api_key) if settings.notion_api_key else None

STATE_FILE = Path(".notion_state.json")

REQUIRED_JOBS_PROPERTIES = {
    "Name",
    "Company",
    "Location",
    "URL",
    "Source",
    "Status",
    "Application Strategy",
    "Match Score",
    "Resume Action",
    "Required Skills",
    "Date Added",
    "Salary",
    "Resume Path",
    "Cover Letter Path",
    "Notes",
}


def _load_state() -> dict:
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text())
    return {}


def _save_state(state: dict):
    STATE_FILE.write_text(json.dumps(state, indent=2))


def _jobs_schema() -> dict:
    return {
        "Name": {"title": {}},
        "Company": {"rich_text": {}},
        "Location": {"rich_text": {}},
        "URL": {"url": {}},
        "Source": {
            "select": {
                "options": [
                    {"name": "Adzuna", "color": "blue"},
                    {"name": "JSearch", "color": "purple"},
                    {"name": "Manual", "color": "gray"},
                ]
            }
        },
        "Status": {
            "select": {
                "options": [
                    {"name": "Not Applied", "color": "gray"},
                    {"name": "Applied", "color": "yellow"},
                    {"name": "Interview", "color": "orange"},
                    {"name": "Offer", "color": "green"},
                    {"name": "Rejected", "color": "red"},
                ]
            }
        },
        "Application Strategy": {
            "select": {
                "options": [
                    {"name": "Conservative", "color": "green"},
                    {"name": "Aggressive", "color": "yellow"},
                    {"name": "Red Zone", "color": "red"},
                ]
            }
        },
        "Match Score": {"number": {"format": "percent"}},
        "Resume Action": {
            "select": {
                "options": [
                    {"name": "Use Current", "color": "green"},
                    {"name": "Tailored", "color": "blue"},
                ]
            }
        },
        "Resume Path": {"rich_text": {}},
        "Cover Letter Path": {"rich_text": {}},
        "Required Skills": {"rich_text": {}},
        "Salary": {"rich_text": {}},
        "Date Added": {"date": {}},
        "Notes": {"rich_text": {}},
    }


def _companies_schema() -> dict:
    return {
        "Name": {"title": {}},
        "Industry": {"rich_text": {}},
        "Website": {"url": {}},
        "Notes": {"rich_text": {}},
        "Status": {
            "select": {
                "options": [
                    {"name": "Watching", "color": "gray"},
                    {"name": "Applied", "color": "yellow"},
                    {"name": "Interested", "color": "green"},
                    {"name": "Not Interested", "color": "red"},
                ]
            }
        },
    }


def _resolve_data_source_id(database_id: str) -> str:
    """Get the primary data source ID for a database (2025-09-03 API)."""
    db = notion.databases.retrieve(database_id=database_id)
    sources = db.get("data_sources") or []
    if not sources:
        raise RuntimeError(
            f"No data sources found for database {database_id}. "
            "Delete .notion_state.json and re-run to recreate databases."
        )
    return sources[0]["id"]


def _ensure_data_source_schema(data_source_id: str, full_schema: dict, required_names: set[str]):
    """Add any missing columns to an existing data source."""
    ds = notion.data_sources.retrieve(data_source_id=data_source_id)
    existing = set((ds.get("properties") or {}).keys())
    missing = required_names - existing
    if not missing:
        return

    console.print(f"[dim]  Adding Notion columns: {', '.join(sorted(missing))}[/dim]")
    to_add = {name: full_schema[name] for name in missing if name in full_schema}
    if to_add:
        notion.data_sources.update(data_source_id=data_source_id, properties=to_add)


def _create_jobs_database(parent_page_id: str) -> tuple[str, str]:
    """Create jobs database + data source with full schema. Returns (database_id, data_source_id)."""
    response = notion.databases.create(
        parent={"type": "page_id", "page_id": parent_page_id},
        title=[{"type": "text", "text": {"content": "Job Applications"}}],
        initial_data_source={"properties": _jobs_schema()},
    )
    db_id = response["id"]
    data_source_id = _resolve_data_source_id(db_id)
    return db_id, data_source_id


def _create_companies_database(parent_page_id: str) -> tuple[str, str]:
    response = notion.databases.create(
        parent={"type": "page_id", "page_id": parent_page_id},
        title=[{"type": "text", "text": {"content": "Companies"}}],
        initial_data_source={"properties": _companies_schema()},
    )
    db_id = response["id"]
    data_source_id = _resolve_data_source_id(db_id)
    return db_id, data_source_id


def setup_notion() -> dict:
    """
    Idempotent setup. Creates databases once and caches IDs locally.
    Repairs schema on existing data sources if columns are missing.
    """
    if not settings.notion_api_key or not settings.notion_parent_page_id:
        console.print("[yellow]Notion skipped — NOTION_API_KEY / NOTION_PARENT_PAGE_ID not set[/yellow]")
        return {}

    state = _load_state()

    # Migrate older state files that only stored database_id
    if state.get("jobs_db_id") and not state.get("jobs_data_source_id"):
        state["jobs_data_source_id"] = _resolve_data_source_id(state["jobs_db_id"])
    if state.get("companies_db_id") and not state.get("companies_data_source_id"):
        state["companies_data_source_id"] = _resolve_data_source_id(state["companies_db_id"])
    if state.get("jobs_data_source_id"):
        _save_state(state)

    if state.get("jobs_db_id") and state.get("jobs_data_source_id"):
        _ensure_data_source_schema(
            state["jobs_data_source_id"],
            _jobs_schema(),
            REQUIRED_JOBS_PROPERTIES,
        )
        if state.get("companies_data_source_id"):
            _ensure_data_source_schema(
                state["companies_data_source_id"],
                _companies_schema(),
                set(_companies_schema().keys()),
            )
        console.print("[dim]Notion databases already set up.[/dim]")
        return state

    console.print("[bold cyan]Setting up Notion databases...[/bold cyan]")
    parent_id = settings.notion_parent_page_id

    jobs_db_id, jobs_ds_id = _create_jobs_database(parent_id)
    companies_db_id, companies_ds_id = _create_companies_database(parent_id)

    state = {
        "jobs_db_id": jobs_db_id,
        "jobs_data_source_id": jobs_ds_id,
        "companies_db_id": companies_db_id,
        "companies_data_source_id": companies_ds_id,
    }
    _save_state(state)
    console.print(f"[green]✓ Notion setup complete[/green]")
    console.print(f"  Jobs DB: {jobs_db_id}")
    console.print(f"  Jobs data source: {jobs_ds_id}")
    return state


def _strategy_label(strategy: ApplicationStrategy) -> str:
    return {
        ApplicationStrategy.CONSERVATIVE: "Conservative",
        ApplicationStrategy.AGGRESSIVE: "Aggressive",
        ApplicationStrategy.RED_ZONE: "Red Zone",
    }.get(strategy, "Unknown")


def _resume_action_label(action: str) -> str:
    return "Use Current" if action == "use_current" else "Tailored"


def _source_label(job: Job) -> str:
    return {"adzuna": "Adzuna", "jsearch": "JSearch"}.get(job.source.value, "Manual")


def create_job_entry(
    job: Job,
    analysis: JobAnalysis,
    resume_path: str | None = None,
    cover_letter_path: str | None = None,
) -> str | None:
    """Create a Notion page in the Jobs data source. Returns page_id or None if Notion not configured."""
    if not settings.notion_api_key:
        return None

    state = _load_state()
    if not state.get("jobs_data_source_id"):
        state = setup_notion()

    data_source_id = state.get("jobs_data_source_id")
    if not data_source_id:
        # Backfill data source ID from older .notion_state.json (database_id only)
        jobs_db_id = state.get("jobs_db_id")
        if jobs_db_id:
            data_source_id = _resolve_data_source_id(jobs_db_id)
            state["jobs_data_source_id"] = data_source_id
            _save_state(state)
            _ensure_data_source_schema(
                data_source_id, _jobs_schema(), REQUIRED_JOBS_PROPERTIES
            )
        else:
            return None

    required_skills = ", ".join(analysis.extracted_skills.required[:10])

    properties = {
        "Name": {"title": [{"text": {"content": job.title}}]},
        "Company": {"rich_text": [{"text": {"content": job.company}}]},
        "Location": {"rich_text": [{"text": {"content": job.location or ""}}]},
        "URL": {"url": job.url or None},
        "Source": {"select": {"name": _source_label(job)}},
        "Status": {"select": {"name": "Not Applied"}},
        "Application Strategy": {
            "select": {"name": _strategy_label(analysis.application_strategy)}
        },
        "Match Score": {"number": round(analysis.overall_match_score / 100, 2)},
        "Resume Action": {"select": {"name": _resume_action_label(analysis.resume_action)}},
        "Required Skills": {"rich_text": [{"text": {"content": required_skills}}]},
        "Date Added": {"date": {"start": date.today().isoformat()}},
    }

    if job.salary:
        properties["Salary"] = {"rich_text": [{"text": {"content": job.salary}}]}

    if resume_path:
        properties["Resume Path"] = {"rich_text": [{"text": {"content": resume_path}}]}

    if cover_letter_path:
        properties["Cover Letter Path"] = {
            "rich_text": [{"text": {"content": cover_letter_path}}]
        }

    children = [
        {
            "object": "block",
            "type": "callout",
            "callout": {
                "rich_text": [{"type": "text", "text": {"content": analysis.strategy_reasoning}}],
                "icon": {"emoji": "📊"},
                "color": "blue_background",
            },
        },
        {
            "object": "block",
            "type": "heading_2",
            "heading_2": {
                "rich_text": [{"type": "text", "text": {"content": "Skill Analysis"}}]
            },
        },
    ]

    for c in analysis.classified_skills:
        icon_map = {
            "verified": "✅",
            "adjacent": "🔵",
            "learnable_quickly": "⚡",
            "stretch": "⚠️",
            "blocked": "❌",
        }
        icon = icon_map.get(c.status.value, "•")
        text = f"{icon} {c.skill} — {c.status.value} ({c.defensibility_score}/5)"
        if c.safe_wording:
            text += f'\n   Safe wording: "{c.safe_wording}"'
        if c.proof_project_description:
            text += f"\n   Proof project: {c.proof_project_description} (~{c.estimated_proof_hours}h)"

        children.append({
            "object": "block",
            "type": "paragraph",
            "paragraph": {
                "rich_text": [{"type": "text", "text": {"content": text}}]
            },
        })

    response = notion.pages.create(
        parent={"type": "data_source_id", "data_source_id": data_source_id},
        properties=properties,
        children=children,
    )

    page_id = response["id"]
    console.print(f"  [green]✓ Notion entry created[/green] → {job.title} @ {job.company}")
    return page_id


def update_job_resume_paths(
    page_id: str,
    resume_path: str | None = None,
    cover_letter_path: str | None = None,
):
    """Update an existing Notion page with file paths after generation."""
    props = {}
    if resume_path:
        props["Resume Path"] = {"rich_text": [{"text": {"content": resume_path}}]}
    if cover_letter_path:
        props["Cover Letter Path"] = {"rich_text": [{"text": {"content": cover_letter_path}}]}
    if props:
        notion.pages.update(page_id=page_id, properties=props)
