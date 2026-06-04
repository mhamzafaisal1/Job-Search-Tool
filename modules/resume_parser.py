"""
Parses a .docx resume into a structured ResumeData object.
Uses python-docx to extract raw text, then AI to structure it.
"""

from docx import Document
from rich.console import Console

from modules.models import ResumeData, ExperienceEntry
from modules.ai_client import call_ai

console = Console()

PARSE_PROMPT = """
You are a resume parser. Extract structured data from the resume text below.

Return ONLY valid JSON matching this exact schema:
{
  "name": "string",
  "email": "string or null",
  "phone": "string or null",
  "linkedin": "string or null",
  "summary": "string or null",
  "skills": ["array of skill strings"],
  "experience": [
    {
      "company": "string",
      "role": "string",
      "duration": "string",
      "bullets": ["array of bullet point strings"],
      "skills": ["skills mentioned in this role"]
    }
  ],
  "education": [
    {
      "institution": "string",
      "degree": "string",
      "year": "string or null"
    }
  ],
  "projects": [
    {
      "name": "string",
      "description": "string",
      "technologies": ["array of tech used"]
    }
  ]
}

RESUME TEXT:
{resume_text}
"""


def extract_text_from_docx(path: str) -> str:
    """Extract all text from a .docx file, preserving paragraph structure."""
    doc = Document(path)
    paragraphs = []
    for para in doc.paragraphs:
        text = para.text.strip()
        if text:
            paragraphs.append(text)
    return "\n".join(paragraphs)


def parse_resume(resume_path: str) -> ResumeData:
    console.print(f"\n[bold cyan]Parsing resume:[/bold cyan] {resume_path}")

    raw_text = extract_text_from_docx(resume_path)

    if not raw_text.strip():
        raise ValueError(f"Could not extract text from {resume_path}")

    prompt = PARSE_PROMPT.replace("{resume_text}", raw_text)
    data = call_ai(prompt, max_tokens=2000)

    # Build structured model
    experience = [
        ExperienceEntry(
            company=e.get("company", ""),
            role=e.get("role", ""),
            duration=e.get("duration", ""),
            bullets=e.get("bullets", []),
            skills=e.get("skills", []),
        )
        for e in data.get("experience", [])
    ]

    resume = ResumeData(
        name=data.get("name", ""),
        email=data.get("email"),
        phone=data.get("phone"),
        linkedin=data.get("linkedin"),
        summary=data.get("summary"),
        skills=data.get("skills", []),
        experience=experience,
        education=data.get("education", []),
        projects=data.get("projects", []),
    )

    console.print(f"[green]✓ Resume parsed:[/green] {resume.name} | "
                  f"{len(resume.skills)} skills | "
                  f"{len(resume.experience)} roles")
    return resume
