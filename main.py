"""
Resume Tailor — Phase 0 Orchestrator

Full pipeline:
  1. Fetch jobs from Adzuna + JSearch
  2. Parse base resume (DOCX)
  3. For each job:
     a. Extract + classify skills vs resume
     b. Decide: use current resume or tailor
     c. Generate tailored resume (if needed)
     d. Generate cover letter
     e. Write .docx files
     f. Sync to Notion
  4. Print summary table

Usage:
  python main.py
  python main.py --limit 3       # process only 3 jobs
  python main.py --no-notion     # skip Notion sync (for testing)
"""

import argparse
import os
import sys
import time
from pathlib import Path

from rich.console import Console
from rich.table import Table

from config import settings
from modules.job_fetcher import fetch_all_jobs
from modules.resume_parser import parse_resume
from modules.skill_classifier import analyze_job
from modules.resume_tailor import tailor_resume, should_tailor
from modules.cover_letter import generate_cover_letter
from modules.docx_writer import write_resume, write_cover_letter
from modules.notion_syncer import setup_notion, create_job_entry
from modules.models import ApplicationStrategy

console = Console()


def parse_args():
    parser = argparse.ArgumentParser(description="Resume Tailor — Job automation pipeline")
    parser.add_argument("--limit", type=int, default=None, help="Max jobs to process")
    parser.add_argument("--no-notion", action="store_true", help="Skip Notion sync")
    parser.add_argument("--resume", type=str, default=settings.resume_path, help="Path to resume .docx")
    return parser.parse_args()


def print_summary(results: list[dict]):
    table = Table(title="Job Application Summary", show_lines=True)
    table.add_column("Job Title", style="bold white", max_width=30)
    table.add_column("Company", style="cyan", max_width=20)
    table.add_column("Score", justify="center")
    table.add_column("Strategy", justify="center")
    table.add_column("Action", justify="center")
    table.add_column("Resume", style="dim", max_width=25)

    for r in results:
        strategy = r["strategy"]
        strategy_color = {
            ApplicationStrategy.CONSERVATIVE: "green",
            ApplicationStrategy.AGGRESSIVE: "yellow",
            ApplicationStrategy.RED_ZONE: "red",
        }.get(strategy, "white")

        table.add_row(
            r["title"],
            r["company"],
            f"{r['score']:.0f}%",
            f"[{strategy_color}]{strategy.value}[/{strategy_color}]",
            r["action"],
            r.get("resume_file", "—"),
        )

    console.print()
    console.print(table)


def main():
    args = parse_args()

    console.rule("[bold blue]Resume Tailor — Starting Pipeline[/bold blue]")

    # ── Step 1: Fetch jobs ──
    jobs = fetch_all_jobs()
    if args.limit:
        jobs = jobs[: args.limit]
        console.print(f"[dim]Limited to {args.limit} jobs[/dim]")

    if not jobs:
        console.print("[red]No jobs fetched. Check your API keys and network.[/red]")
        sys.exit(1)

    # ── Step 2: Parse resume ──
    resume_path = args.resume
    if not Path(resume_path).exists():
        console.print(f"[red]Resume not found: {resume_path}[/red]")
        console.print("Set RESUME_PATH in .env or pass --resume path/to/resume.docx")
        sys.exit(1)

    resume = parse_resume(resume_path)

    # ── Step 3: Notion setup ──
    if not args.no_notion:
        setup_notion()

    output_dir = settings.output_dir
    results = []

    console.rule("[bold blue]Processing Jobs[/bold blue]")

    for i, job in enumerate(jobs, 1):
        console.print(f"\n[bold]({i}/{len(jobs)}) {job.title} @ {job.company}[/bold]")

        try:
            # Analyse
            analysis = analyze_job(job, resume)

            resume_file = None
            cover_file = None
            notion_page_id = None

            if should_tailor(analysis):
                # Generate tailored resume
                tailored = tailor_resume(resume, analysis)
                resume_file = write_resume(tailored, output_dir)

                # Generate cover letter
                cover = generate_cover_letter(tailored, job, analysis)
                cover_file = write_cover_letter(cover, output_dir)
            else:
                # Current resume is strong enough
                resume_file = str(Path(resume_path).resolve())
                console.print(f"  [green]✓ Current resume is strong enough ({analysis.overall_match_score:.0f}%)[/green]")

                # Still generate a cover letter
                # Use resume data as-is for cover letter
                from modules.models import TailoredResume, ExperienceEntry
                tr = TailoredResume(
                    job_id=job.id,
                    company=job.company,
                    job_title=job.title,
                    name=resume.name,
                    email=resume.email,
                    phone=resume.phone,
                    linkedin=resume.linkedin,
                    tailored_summary=resume.summary or "",
                    tailored_skills=resume.skills,
                    tailored_experience=resume.experience,
                    education=resume.education,
                    projects=resume.projects,
                )
                cover = generate_cover_letter(tr, job, analysis)
                cover_file = write_cover_letter(cover, output_dir)

            # Sync to Notion (non-fatal — files are already saved)
            if not args.no_notion:
                try:
                    notion_page_id = create_job_entry(
                        job=job,
                        analysis=analysis,
                        resume_path=resume_file,
                        cover_letter_path=cover_file,
                    )
                except Exception as notion_err:
                    console.print(f"  [yellow]Notion sync failed: {notion_err}[/yellow]")

            results.append({
                "title": job.title,
                "company": job.company,
                "score": analysis.overall_match_score,
                "strategy": analysis.application_strategy,
                "action": analysis.resume_action,
                "resume_file": Path(resume_file).name if resume_file else None,
                "notion_page_id": notion_page_id,
            })

            time.sleep(1)  # breathe between jobs

        except Exception as e:
            console.print(f"  [red]Error processing {job.title} @ {job.company}: {e}[/red]")
            import traceback
            traceback.print_exc()
            continue

    # ── Summary ──
    console.rule("[bold blue]Complete[/bold blue]")
    print_summary(results)

    conservative = sum(1 for r in results if r["strategy"] == ApplicationStrategy.CONSERVATIVE)
    aggressive = sum(1 for r in results if r["strategy"] == ApplicationStrategy.AGGRESSIVE)
    red_zone = sum(1 for r in results if r["strategy"] == ApplicationStrategy.RED_ZONE)

    console.print(
        f"\n[bold]Results:[/bold] {len(results)} jobs — "
        f"[green]{conservative} conservative[/green] | "
        f"[yellow]{aggressive} aggressive[/yellow] | "
        f"[red]{red_zone} red zone[/red]"
    )
    console.print(f"Files saved to: [cyan]{output_dir}/[/cyan]")
    if not args.no_notion:
        synced = sum(1 for r in results if r.get("notion_page_id"))
        if synced == len(results) and results:
            console.print("Notion database updated ✓")
        elif synced:
            console.print(f"Notion: {synced}/{len(results)} entries synced")
        elif results:
            console.print("[yellow]Notion sync had errors — see messages above[/yellow]")


if __name__ == "__main__":
    main()
