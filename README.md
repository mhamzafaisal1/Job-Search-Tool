# JobSearchTool (Resume Tailor)

Automates job search prep: fetches software-engineering listings, compares each job to your resume with AI, optionally tailors your resume, writes cover letters, and logs everything in Notion.

## Prerequisites

- **Python 3.10+** ([python.org](https://www.python.org/downloads/))
- API accounts (free tiers may be enough to start):
  - **Anthropic** and/or **OpenAI** (at least one for AI)
  - **Adzuna** (job listings)
  - **JSearch** on RapidAPI (job listings)
  - **Notion** (optional — for tracking applications)

## 1. Clone and enter the project

```bash
git clone <your-repo-url>
cd JobSearchTool
```

If this folder lives inside a larger monorepo, `cd` into `JobSearchTool` only.

## 2. Create a virtual environment (recommended)

**Windows (PowerShell):**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

**macOS / Linux:**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

> If `pip` is not on your PATH, use `python -m pip` instead (same on all platforms).

## 3. Configure environment variables

Copy the example file and edit it with your keys:

```bash
cp .env.example .env
```

**Windows (PowerShell):**

```powershell
Copy-Item .env.example .env
```

Open `.env` and fill in the values below. **Never commit `.env`** — it is gitignored.

### AI (required — at least one key)

| Variable | Description |
|----------|-------------|
| `ANTHROPIC_API_KEY` | From [Anthropic Console](https://console.anthropic.com/) |
| `OPENAI_API_KEY` | From [OpenAI Platform](https://platform.openai.com/api-keys) |
| `AI_PROVIDER` | `auto` (prefers Anthropic if both keys exist), `anthropic`, or `openai` |

### Job APIs (required)

| Variable | How to get it |
|----------|----------------|
| `ADZUNA_APP_ID` / `ADZUNA_APP_KEY` | Register at [developer.adzuna.com](https://developer.adzuna.com/) |
| `JSEARCH_API_KEY` | Subscribe to [JSearch on RapidAPI](https://rapidapi.com/letscrape-6bRBa3QguO5/api/jsearch) and copy the `X-RapidAPI-Key` |

### Notion (optional)

| Variable | How to get it |
|----------|----------------|
| `NOTION_API_KEY` | [notion.so/my-integrations](https://www.notion.so/my-integrations) → New integration → copy secret |
| `NOTION_PARENT_PAGE_ID` | Open a Notion page where databases should live → **⋯** → **Copy link** → use the 32-character ID from the URL |

**Notion connection steps:**

1. Create an integration and copy `NOTION_API_KEY`.
2. Open the parent page in Notion → **⋯** → **Connections** → add your integration.
3. Paste the page ID into `NOTION_PARENT_PAGE_ID`.

On first run with Notion enabled, the tool creates **Job Applications** and **Companies** databases under that page and saves IDs in `.notion_state.json` (also gitignored).

### Search and paths (optional defaults)

| Variable | Default | Meaning |
|----------|---------|---------|
| `JOB_SEARCH_CITY` | `New York` | City filter for job APIs |
| `JOB_SEARCH_COUNTRY` | `us` | Adzuna country code (`us`, `gb`, `au`, `ca`, …) |
| `JOBS_PER_SOURCE` | `5` | Jobs per API per role (3 roles × 2 APIs) |
| `MATCH_SCORE_THRESHOLD` | `70.0` | Above this %, keep your original resume |
| `RESUME_PATH` | `resume.docx` | Path to your base resume |
| `OUTPUT_DIR` | `data/output` | Where tailored files are written |

## 4. Add your resume

Place your resume in the project root (or set `RESUME_PATH` in `.env`):

```
JobSearchTool/resume.docx

Make sure your resume is under this exact name.
```

Must be a **`.docx`** file (Word). The tool extracts text and never commits this file to git.

## 5. Run the pipeline

**First test (cheap — 1 job, no Notion):**

```bash
python main.py --limit 1 --no-notion
```

**Full run with Notion:**

```bash
python main.py --limit 5
```

**Process all fetched jobs:**

```bash
python main.py
```

### CLI options

| Flag | Description |
|------|-------------|
| `--limit N` | Process only the first N jobs after fetch |
| `--no-notion` | Skip Notion sync (good for testing API keys) |
| `--resume PATH` | Override resume path for this run |

## 6. Where output goes

| Output | Location |
|--------|----------|
| Tailored resumes | `data/output/resume_{Company}.docx` |
| Cover letters | `data/output/cover_letter_{Company}.docx` |
| High-match jobs | Reuses `resume.docx` (no copy in `data/output`) |
| Notion tracker | Your Notion workspace (if enabled) |

Open the output folder:

- **Windows:** `explorer data\output`
- **macOS:** `open data/output`

> **Same company, multiple jobs:** files are named by company only, so later jobs can overwrite earlier ones (e.g. two Jobot roles → one `resume_Jobot.docx`).

## What the tool does per job

1. Fetches roles: Software Engineer, Backend Developer, Full Stack Developer (Adzuna + JSearch).
2. Parses your resume with AI.
3. Extracts JD skills and classifies fit (verified / adjacent / gap / blocked).
4. Scores match and picks strategy: **conservative**, **aggressive**, or **red_zone**.
5. Tailors resume if score &lt; `MATCH_SCORE_THRESHOLD`.
6. Always generates a cover letter.
7. Syncs to Notion (unless `--no-notion`).

## Troubleshooting

| Problem | Fix |
|---------|-----|
| `Resume not found` | Add `resume.docx` or set `RESUME_PATH` in `.env` |
| `Set at least one of ANTHROPIC_API_KEY or OPENAI_API_KEY` | Add a key to `.env` |
| OpenAI `insufficient_quota` | Add billing at OpenAI or switch to `AI_PROVIDER=anthropic` |
| `No jobs fetched` | Check Adzuna/JSearch keys and `JOB_SEARCH_CITY` |
| Notion property errors | Delete `.notion_state.json` and empty DBs in Notion, then re-run |
| Integration can’t access page | Connect the integration to the parent page in Notion |
| `pip` not recognized (Windows) | Use `python -m pip install -r requirements.txt` |

## Cost note

Each job uses many AI calls (skill extraction, per-skill classification, optional tailoring, cover letter). Start with `--limit 1` or `--limit 2` until you are comfortable with API usage.

## Project layout

```
JobSearchTool/
├── main.py                 # Entry point
├── config.py               # Settings from .env
├── requirements.txt
├── .env.example            # Template (copy to .env)
├── resume.docx             # Your file (not in git)
├── data/
│   ├── skill_profiles.json # Skill claim guidance for AI
│   └── output/             # Generated docs (not in git)
└── modules/
    ├── job_fetcher.py
    ├── resume_parser.py
    ├── skill_classifier.py
    ├── resume_tailor.py
    ├── cover_letter.py
    ├── docx_writer.py
    ├── notion_syncer.py
    └── ai_client.py
```

## License / sharing

Do not share `.env`, `resume.docx`, or `data/output/` — they contain secrets and personal data. Share only the repo; each person creates their own `.env` and resume.
