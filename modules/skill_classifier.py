"""
Core engine. For a given job + resume:
  1. Extract required/preferred skills from JD via AI
  2. Look up each skill in the local skill_profiles graph
  3. Classify each skill vs user background via AI
  4. Compute overall match score
  5. Determine application strategy
"""

import json
import time
from pathlib import Path
from rich.console import Console

from config import settings
from modules.models import (
    Job, ResumeData, SkillStatus, ApplicationStrategy,
    ExtractedSkills, SkillClassification, JobAnalysis,
)
from modules.ai_client import call_ai

console = Console()

# Load skill profiles graph
_PROFILES_PATH = Path(__file__).parent.parent / "data" / "skill_profiles.json"
try:
    with open(_PROFILES_PATH) as f:
        SKILL_PROFILES: dict = {p["skill"].lower(): p for p in json.load(f)}
except FileNotFoundError:
    SKILL_PROFILES = {}


# ── Prompts ───────────────────────────────────────────────────────────────────

EXTRACTION_PROMPT = """
Extract skills from this job description.

Return ONLY valid JSON:
{{
  "required": ["list of must-have skills"],
  "preferred": ["list of nice-to-have skills explicitly mentioned as preferred"],
  "nice_to_have": ["list of bonus/optional skills"],
  "job_level": "junior|mid|senior"
}}

JOB DESCRIPTION:
{jd}
"""

CLASSIFICATION_PROMPT = """
You are an aggressive but defensibility-aware resume strategist.

Classify this skill given the candidate's background.

SKILL TO CLASSIFY: {skill}

CANDIDATE'S RESUME BACKGROUND:
- Skills listed: {resume_skills}
- Experience roles: {experience_summary}
- Projects: {projects_summary}

SKILL PROFILE FROM DATABASE (may be empty if skill is uncommon):
{skill_profile}

Return ONLY valid JSON:
{{
  "status": "verified|adjacent|learnable_quickly|stretch|blocked",
  "defensibility_score": <float 1.0-5.0>,
  "safe_wording": "<approved resume phrasing or null>",
  "blocked_wording": ["<list of phrasings to avoid>"],
  "proof_project_needed": <true|false>,
  "proof_project_description": "<brief description of what to build, or null>",
  "estimated_proof_hours": <integer or null>,
  "interview_prep_needed": <true|false>,
  "evidence": ["<list of resume items that support this claim>"]
}}

Classification rules:
- verified (5/5): candidate has clearly used this in production or projects
- adjacent (4/5): very close to existing skills, defensible with broad phrasing
- learnable_quickly (3-3.5/5): needs a small proof project first; 2-8 hours
- stretch (2-2.5/5): risky; only use very cautious language if at all
- blocked (1/5): too far from background; do not include
"""


# ── Helpers ───────────────────────────────────────────────────────────────────

def _call_ai(prompt: str) -> dict:
    return call_ai(prompt, max_tokens=1500)


def _experience_summary(resume: ResumeData) -> str:
    parts = []
    for exp in resume.experience:
        skills_str = ", ".join(exp.skills[:5]) if exp.skills else "N/A"
        parts.append(f"{exp.role} at {exp.company} ({exp.duration}) — skills: {skills_str}")
    return "; ".join(parts) if parts else "No experience listed"


def _projects_summary(resume: ResumeData) -> str:
    parts = []
    for proj in resume.projects:
        tech = ", ".join(proj.get("technologies", [])[:5])
        parts.append(f"{proj.get('name', 'Project')}: {tech}")
    return "; ".join(parts) if parts else "No projects listed"


def _score_strategy(classifications: list[SkillClassification]) -> tuple[float, ApplicationStrategy]:
    """Compute overall match score and recommend application strategy."""
    if not classifications:
        return 0.0, ApplicationStrategy.RED_ZONE

    score_map = {
        SkillStatus.VERIFIED: 100,
        SkillStatus.ADJACENT: 80,
        SkillStatus.LEARNABLE_QUICKLY: 55,
        SkillStatus.STRETCH: 30,
        SkillStatus.BLOCKED: 0,
    }

    total = sum(score_map[c.status] for c in classifications)
    avg = total / len(classifications)

    if avg >= 75:
        strategy = ApplicationStrategy.CONSERVATIVE
    elif avg >= 45:
        strategy = ApplicationStrategy.AGGRESSIVE
    else:
        strategy = ApplicationStrategy.RED_ZONE

    return round(avg, 1), strategy


# ── Main ──────────────────────────────────────────────────────────────────────

def extract_job_skills(job: Job) -> ExtractedSkills:
    """Extract skills from a job description."""
    prompt = EXTRACTION_PROMPT.replace("{jd}", job.description[:4000])
    data = _call_ai(prompt)
    return ExtractedSkills(
        required=data.get("required", []),
        preferred=data.get("preferred", []),
        nice_to_have=data.get("nice_to_have", []),
        job_level=data.get("job_level", "mid"),
    )


def classify_skill(skill: str, resume: ResumeData) -> SkillClassification:
    """Classify a single skill against the candidate's resume."""
    profile = SKILL_PROFILES.get(skill.lower(), {})

    prompt = CLASSIFICATION_PROMPT.format(
        skill=skill,
        resume_skills=", ".join(resume.skills[:30]),
        experience_summary=_experience_summary(resume),
        projects_summary=_projects_summary(resume),
        skill_profile=json.dumps(profile, indent=2) if profile else "{}",
    )

    data = _call_ai(prompt)
    time.sleep(0.3)  # gentle rate limiting

    return SkillClassification(
        skill=skill,
        status=SkillStatus(data.get("status", "stretch")),
        defensibility_score=float(data.get("defensibility_score", 2.5)),
        safe_wording=data.get("safe_wording"),
        blocked_wording=data.get("blocked_wording", []),
        proof_project_needed=data.get("proof_project_needed", False),
        proof_project_description=data.get("proof_project_description"),
        estimated_proof_hours=data.get("estimated_proof_hours"),
        interview_prep_needed=data.get("interview_prep_needed", False),
        evidence=data.get("evidence", []),
    )


def analyze_job(job: Job, resume: ResumeData) -> JobAnalysis:
    """Full analysis: extract skills → classify each → score → strategy."""
    console.print(f"\n  [cyan]Analyzing:[/cyan] {job.title} @ {job.company}")

    # Step 1: extract skills from JD
    extracted = extract_job_skills(job)
    all_skills = list(dict.fromkeys(
        extracted.required + extracted.preferred + extracted.nice_to_have
    ))[:20]  # cap at 20 to stay within budget

    # Step 2: classify each skill
    classified = []
    for skill in all_skills:
        c = classify_skill(skill, resume)
        classified.append(c)
        icon = {
            SkillStatus.VERIFIED: "✓",
            SkillStatus.ADJACENT: "~",
            SkillStatus.LEARNABLE_QUICKLY: "⚡",
            SkillStatus.STRETCH: "⚠",
            SkillStatus.BLOCKED: "✗",
        }.get(c.status, "?")
        console.print(f"    {icon} {skill} [{c.status.value}] {c.defensibility_score}/5")

    # Step 3: score and strategy
    score, strategy = _score_strategy([c for c in classified if c.skill in extracted.required] or classified)
    resume_action = "use_current" if score >= settings.match_score_threshold else "tailor"

    reasoning_map = {
        ApplicationStrategy.CONSERVATIVE: f"Strong match ({score}%). Current resume covers most requirements.",
        ApplicationStrategy.AGGRESSIVE: f"Moderate match ({score}%). Tailor resume to bridge skill gaps.",
        ApplicationStrategy.RED_ZONE: f"Weak match ({score}%). Significant gaps — apply only with very targeted tailoring.",
    }

    console.print(f"  [bold]Score: {score}% | Strategy: {strategy.value} | Action: {resume_action}[/bold]")

    return JobAnalysis(
        job_id=job.id,
        job_title=job.title,
        company=job.company,
        extracted_skills=extracted,
        classified_skills=classified,
        overall_match_score=score,
        application_strategy=strategy,
        resume_action=resume_action,
        strategy_reasoning=reasoning_map[strategy],
    )
