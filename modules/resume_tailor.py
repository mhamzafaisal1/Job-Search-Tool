"""
Takes a JobAnalysis + base resume and generates a tailored resume.
Uses only: verified, adjacent, and learnable_quickly (with safe wording) skills.
"""

import json
from rich.console import Console

from modules.models import (
    ResumeData, JobAnalysis, TailoredResume, ExperienceEntry,
    SkillStatus,
)
from modules.ai_client import call_ai

console = Console()

TAILOR_PROMPT = """
You are an aggressive but defensibility-aware resume strategist.

Tailor the candidate's resume for the target job. Your output must be honest but maximally strategic.

Rules:
1. You may ONLY use skills with status: verified, adjacent, or learnable_quickly
2. For learnable_quickly skills, use the safe_wording provided — do not invent stronger claims
3. Rewrite experience bullets to emphasize keywords from the job description where genuinely applicable
4. Do NOT invent employers, titles, degrees, certifications, or years of experience
5. Do NOT claim production experience for skills the candidate only knows at a prototype level
6. The tailored summary should be 2-3 sentences, confident, keyword-rich

TARGET JOB:
Title: {job_title}
Company: {company}
Required Skills: {required_skills}

CANDIDATE'S CURRENT RESUME:
{resume_json}

SKILL CLASSIFICATIONS (use these to decide what to include and how to phrase it):
{skill_classifications}

Return ONLY valid JSON:
{{
  "tailored_summary": "string",
  "tailored_skills": ["ordered list of skills to show, most relevant first"],
  "tailored_experience": [
    {{
      "company": "string",
      "role": "string",
      "duration": "string",
      "bullets": ["rewritten bullets emphasizing job-relevant keywords"],
      "skills": ["skills demonstrated in this role"]
    }}
  ],
  "changes_made": ["brief list of what was changed and why"]
}}
"""


def tailor_resume(resume: ResumeData, analysis: JobAnalysis) -> TailoredResume:
    console.print(f"  [cyan]Tailoring resume for:[/cyan] {analysis.job_title} @ {analysis.company}")

    # Build allowed skills summary for the prompt
    skill_summary = []
    for c in analysis.classified_skills:
        if c.status in (SkillStatus.VERIFIED, SkillStatus.ADJACENT, SkillStatus.LEARNABLE_QUICKLY):
            entry = {
                "skill": c.skill,
                "status": c.status.value,
                "safe_wording": c.safe_wording or "Use naturally",
            }
            skill_summary.append(entry)

    resume_dict = {
        "summary": resume.summary,
        "skills": resume.skills,
        "experience": [
            {
                "company": e.company,
                "role": e.role,
                "duration": e.duration,
                "bullets": e.bullets,
                "skills": e.skills,
            }
            for e in resume.experience
        ],
        "projects": resume.projects,
    }

    prompt = TAILOR_PROMPT.format(
        job_title=analysis.job_title,
        company=analysis.company,
        required_skills=", ".join(analysis.extracted_skills.required),
        resume_json=json.dumps(resume_dict, indent=2),
        skill_classifications=json.dumps(skill_summary, indent=2),
    )

    data = call_ai(prompt, max_tokens=3000)

    tailored_exp = [
        ExperienceEntry(
            company=e.get("company", ""),
            role=e.get("role", ""),
            duration=e.get("duration", ""),
            bullets=e.get("bullets", []),
            skills=e.get("skills", []),
        )
        for e in data.get("tailored_experience", [])
    ]

    console.print(f"  [green]✓ Resume tailored[/green] — {len(data.get('changes_made', []))} changes")

    return TailoredResume(
        job_id=analysis.job_id,
        company=analysis.company,
        job_title=analysis.job_title,
        name=resume.name,
        email=resume.email,
        phone=resume.phone,
        linkedin=resume.linkedin,
        tailored_summary=data.get("tailored_summary", resume.summary or ""),
        tailored_skills=data.get("tailored_skills", resume.skills),
        tailored_experience=tailored_exp,
        education=resume.education,
        projects=resume.projects,
        changes_made=data.get("changes_made", []),
    )


def should_tailor(analysis: JobAnalysis) -> bool:
    """Return False if current resume is strong enough (conservative strategy)."""
    return analysis.resume_action == "tailor"
