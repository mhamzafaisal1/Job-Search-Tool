"""
Writes TailoredResume and CoverLetter objects to clean, formatted .docx files.
Uses python-docx with consistent professional styling.
"""

import os
import re
from pathlib import Path
from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from rich.console import Console

from modules.models import TailoredResume, CoverLetter

console = Console()


def _set_font(run, name="Calibri", size=11, bold=False, color=None):
    run.font.name = name
    run.font.size = Pt(size)
    run.font.bold = bold
    if color:
        run.font.color.rgb = RGBColor(*color)


def _add_heading(doc: Document, text: str, level: int = 1):
    para = doc.add_paragraph()
    para.paragraph_format.space_before = Pt(6)
    para.paragraph_format.space_after = Pt(2)
    run = para.add_run(text.upper())
    _set_font(run, size=10, bold=True, color=(31, 73, 125))
    # Underline
    para.paragraph_format.border_bottom = None
    return para


def _add_section_divider(doc: Document):
    para = doc.add_paragraph()
    para.paragraph_format.space_before = Pt(0)
    para.paragraph_format.space_after = Pt(2)
    run = para.add_run("─" * 85)
    _set_font(run, size=8, color=(150, 150, 150))


def write_resume(tailored: TailoredResume, output_dir: str) -> str:
    """Write a tailored resume to .docx. Returns the saved file path."""
    Path(output_dir).mkdir(parents=True, exist_ok=True)

    safe_company = re.sub(r"[^\w]", "_", tailored.company)
    filename = f"resume_{safe_company}.docx"
    filepath = os.path.join(output_dir, filename)

    doc = Document()

    # Page margins
    for section in doc.sections:
        section.top_margin = Inches(0.75)
        section.bottom_margin = Inches(0.75)
        section.left_margin = Inches(0.9)
        section.right_margin = Inches(0.9)

    # ── Name & Contact ──
    name_para = doc.add_paragraph()
    name_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    name_run = name_para.add_run(tailored.name)
    _set_font(name_run, size=18, bold=True)

    contact_parts = [p for p in [tailored.email, tailored.phone, tailored.linkedin] if p]
    if contact_parts:
        contact_para = doc.add_paragraph()
        contact_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        contact_run = contact_para.add_run("  |  ".join(contact_parts))
        _set_font(contact_run, size=10, color=(80, 80, 80))

    # ── Summary ──
    if tailored.tailored_summary:
        _add_section_divider(doc)
        _add_heading(doc, "Summary")
        p = doc.add_paragraph(tailored.tailored_summary)
        _set_font(p.runs[0], size=10.5)
        p.paragraph_format.space_after = Pt(4)

    # ── Skills ──
    if tailored.tailored_skills:
        _add_section_divider(doc)
        _add_heading(doc, "Technical Skills")
        skills_text = "  •  ".join(tailored.tailored_skills)
        p = doc.add_paragraph(skills_text)
        _set_font(p.runs[0], size=10.5)

    # ── Experience ──
    if tailored.tailored_experience:
        _add_section_divider(doc)
        _add_heading(doc, "Experience")
        for exp in tailored.tailored_experience:
            # Role + Company line
            role_para = doc.add_paragraph()
            role_para.paragraph_format.space_before = Pt(4)
            role_para.paragraph_format.space_after = Pt(0)
            role_run = role_para.add_run(f"{exp.role}  —  {exp.company}")
            _set_font(role_run, size=11, bold=True)
            # Duration on same line, right-aligned via tab
            if exp.duration:
                role_para.add_run("\t")
                dur_run = role_para.add_run(exp.duration)
                _set_font(dur_run, size=10, color=(100, 100, 100))

            # Bullets
            for bullet in exp.bullets:
                b = doc.add_paragraph(style="List Bullet")
                b.paragraph_format.left_indent = Inches(0.25)
                b.paragraph_format.space_after = Pt(1)
                b_run = b.add_run(bullet)
                _set_font(b_run, size=10.5)

    # ── Projects ──
    if tailored.projects:
        _add_section_divider(doc)
        _add_heading(doc, "Projects")
        for proj in tailored.projects:
            proj_para = doc.add_paragraph()
            proj_para.paragraph_format.space_before = Pt(3)
            name_run = proj_para.add_run(proj.get("name", "Project") + ": ")
            _set_font(name_run, size=10.5, bold=True)
            desc_run = proj_para.add_run(proj.get("description", ""))
            _set_font(desc_run, size=10.5)
            tech = proj.get("technologies", [])
            if tech:
                proj_para.add_run(f"  [{', '.join(tech)}]")

    # ── Education ──
    if tailored.education:
        _add_section_divider(doc)
        _add_heading(doc, "Education")
        for edu in tailored.education:
            p = doc.add_paragraph()
            deg_run = p.add_run(f"{edu.get('degree', '')}  —  {edu.get('institution', '')}")
            _set_font(deg_run, size=10.5, bold=False)
            if edu.get("year"):
                p.add_run(f"  ({edu['year']})")

    doc.save(filepath)
    console.print(f"  [green]✓ Resume saved:[/green] {filepath}")
    return filepath


def write_cover_letter(cover: CoverLetter, output_dir: str) -> str:
    """Write cover letter to .docx. Returns the saved file path."""
    Path(output_dir).mkdir(parents=True, exist_ok=True)

    safe_company = re.sub(r"[^\w]", "_", cover.company)
    filename = f"cover_letter_{safe_company}.docx"
    filepath = os.path.join(output_dir, filename)

    doc = Document()
    for section in doc.sections:
        section.top_margin = Inches(1)
        section.bottom_margin = Inches(1)
        section.left_margin = Inches(1.1)
        section.right_margin = Inches(1.1)

    # Heading
    heading = doc.add_paragraph()
    heading.alignment = WD_ALIGN_PARAGRAPH.LEFT
    h_run = heading.add_run(f"{cover.job_title} — {cover.company}")
    _set_font(h_run, size=13, bold=True, color=(31, 73, 125))

    doc.add_paragraph()  # spacer

    # Body — split on double newline for paragraphs
    paragraphs = [p.strip() for p in cover.content.split("\n\n") if p.strip()]
    for para_text in paragraphs:
        p = doc.add_paragraph(para_text)
        p.paragraph_format.space_after = Pt(8)
        if p.runs:
            _set_font(p.runs[0], size=11)

    doc.save(filepath)
    console.print(f"  [green]✓ Cover letter saved:[/green] {filepath}")
    return filepath
