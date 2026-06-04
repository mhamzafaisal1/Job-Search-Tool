from pydantic import BaseModel
from typing import Optional
from enum import Enum


class SkillStatus(str, Enum):
    VERIFIED = "verified"              # directly in resume
    ADJACENT = "adjacent"              # close enough to phrase broadly
    LEARNABLE_QUICKLY = "learnable_quickly"  # claim after proof project
    STRETCH = "stretch"                # risky; use cautious language only
    BLOCKED = "blocked"                # do not include


class ApplicationStrategy(str, Enum):
    CONSERVATIVE = "conservative"      # strong match, use current resume
    AGGRESSIVE = "aggressive"          # some gaps, tailor aggressively
    RED_ZONE = "red_zone"              # too many gaps, skip or use minimal claims


class JobSource(str, Enum):
    ADZUNA = "adzuna"
    JSEARCH = "jsearch"


class Job(BaseModel):
    id: str
    title: str
    company: str
    location: str
    description: str
    url: str
    salary: Optional[str] = None
    date_posted: Optional[str] = None
    source: JobSource


class ExperienceEntry(BaseModel):
    company: str
    role: str
    duration: str
    bullets: list[str]
    skills: list[str] = []


class ResumeData(BaseModel):
    name: str
    email: Optional[str] = None
    phone: Optional[str] = None
    linkedin: Optional[str] = None
    summary: Optional[str] = None
    skills: list[str] = []
    experience: list[ExperienceEntry] = []
    education: list[dict] = []
    projects: list[dict] = []


class SkillClassification(BaseModel):
    skill: str
    status: SkillStatus
    defensibility_score: float          # 1.0 to 5.0
    safe_wording: Optional[str] = None  # phrasing approved for resume
    blocked_wording: list[str] = []     # phrasing to avoid
    proof_project_needed: bool = False
    proof_project_description: Optional[str] = None
    estimated_proof_hours: Optional[int] = None
    interview_prep_needed: bool = False
    evidence: list[str] = []            # resume evidence supporting the claim


class ExtractedSkills(BaseModel):
    required: list[str]
    preferred: list[str]
    nice_to_have: list[str]
    job_level: str                       # junior / mid / senior


class JobAnalysis(BaseModel):
    job_id: str
    job_title: str
    company: str
    extracted_skills: ExtractedSkills
    classified_skills: list[SkillClassification]
    overall_match_score: float           # 0 to 100
    application_strategy: ApplicationStrategy
    resume_action: str                   # "use_current" or "tailor"
    strategy_reasoning: str


class TailoredResume(BaseModel):
    job_id: str
    company: str
    job_title: str
    name: str
    email: Optional[str] = None
    phone: Optional[str] = None
    linkedin: Optional[str] = None
    tailored_summary: str
    tailored_skills: list[str]
    tailored_experience: list[ExperienceEntry]
    education: list[dict] = []
    projects: list[dict] = []
    changes_made: list[str] = []


class CoverLetter(BaseModel):
    job_id: str
    company: str
    job_title: str
    content: str


class NotionJobEntry(BaseModel):
    job: Job
    analysis: JobAnalysis
    resume_path: Optional[str] = None
    cover_letter_path: Optional[str] = None
    notion_page_id: Optional[str] = None
