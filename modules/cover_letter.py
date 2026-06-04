"""
Generates a tailored cover letter for a job application.
"""

from rich.console import Console

from modules.models import TailoredResume, Job, JobAnalysis, CoverLetter
from modules.ai_client import call_ai_text

console = Console()

COVER_LETTER_PROMPT = """
Write a professional, confident cover letter for this job application.

Guidelines:
- 3-4 paragraphs, no filler phrases like "I am writing to express my interest"
- Open with a specific hook — something concrete about why this company or role
- Second paragraph: match 2-3 key requirements with specific experience from the resume
- Third paragraph: highlight one differentiator or relevant project
- Close: confident call to action, no desperation
- Tone: direct, professional, not generic

CANDIDATE: {name}
TARGET ROLE: {job_title} at {company}
JOB DESCRIPTION (key points): {jd_summary}

CANDIDATE'S TAILORED SKILLS: {skills}
CANDIDATE'S TOP EXPERIENCE:
{experience}

APPLICATION STRATEGY: {strategy}

Return ONLY the cover letter text (no JSON, no subject line, no date).
"""


def generate_cover_letter(
    tailored_resume: TailoredResume,
    job: Job,
    analysis: JobAnalysis,
) -> CoverLetter:
    console.print(f"  [cyan]Writing cover letter for:[/cyan] {job.title} @ {job.company}")

    # Summarise top 2 experience entries
    exp_summary = []
    for e in tailored_resume.tailored_experience[:2]:
        bullets = " ".join(e.bullets[:2])
        exp_summary.append(f"{e.role} at {e.company}: {bullets}")

    prompt = COVER_LETTER_PROMPT.format(
        name=tailored_resume.name,
        job_title=job.title,
        company=job.company,
        jd_summary=job.description[:1500],
        skills=", ".join(tailored_resume.tailored_skills[:15]),
        experience="\n".join(exp_summary),
        strategy=analysis.application_strategy.value,
    )

    content = call_ai_text(prompt, max_tokens=1000)
    console.print(f"  [green]✓ Cover letter generated[/green]")

    return CoverLetter(
        job_id=job.id,
        company=job.company,
        job_title=job.title,
        content=content,
    )
