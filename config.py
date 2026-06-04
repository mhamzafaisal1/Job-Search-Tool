from pydantic import model_validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # AI — at least one key required; AI_PROVIDER controls preference
    anthropic_api_key: str | None = None
    openai_api_key: str | None = None
    ai_provider: str = "auto"  # "auto" | "anthropic" | "openai"

    # Model overrides (optional)
    anthropic_model: str = "claude-opus-4-6"
    openai_model: str = "gpt-4o"

    # Job APIs
    adzuna_app_id: str | None = None
    adzuna_app_key: str | None = None
    jsearch_api_key: str | None = None

    # Notion
    notion_api_key: str | None = None
    notion_parent_page_id: str | None = None

    # Search config
    job_search_location: str = "us"
    job_search_country: str = "us"
    job_search_city: str = "New York"
    jobs_per_source: int = 5
    match_score_threshold: float = 70.0

    # File paths
    resume_path: str = "resume.docx"
    output_dir: str = "data/output"

    @model_validator(mode="after")
    def require_ai_key(self) -> "Settings":
        if not self.anthropic_api_key and not self.openai_api_key:
            raise ValueError(
                "Set at least one of ANTHROPIC_API_KEY or OPENAI_API_KEY in .env"
            )
        pref = self.ai_provider.lower()
        if pref == "anthropic" and not self.anthropic_api_key:
            raise ValueError("AI_PROVIDER=anthropic requires ANTHROPIC_API_KEY")
        if pref == "openai" and not self.openai_api_key:
            raise ValueError("AI_PROVIDER=openai requires OPENAI_API_KEY")
        return self

    class Config:
        env_file = ".env"


settings = Settings()
