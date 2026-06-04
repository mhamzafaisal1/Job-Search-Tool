"""
Unified AI client — wraps Anthropic and OpenAI behind a single call_ai() function.

Priority:
  - If AI_PROVIDER=anthropic  → use Anthropic only
  - If AI_PROVIDER=openai     → use OpenAI only
  - If AI_PROVIDER=auto       → prefer Anthropic if key present, else OpenAI

Usage:
    from modules.ai_client import call_ai
    result: dict = call_ai(prompt)   # always returns parsed JSON dict
"""

import json
from functools import lru_cache
from rich.console import Console
from config import settings

console = Console()


def _get_provider() -> str:
    """Resolve which provider to use."""
    pref = settings.ai_provider.lower()

    if pref == "anthropic":
        if not settings.anthropic_api_key:
            raise EnvironmentError("AI_PROVIDER=anthropic but ANTHROPIC_API_KEY is not set.")
        return "anthropic"

    if pref == "openai":
        if not settings.openai_api_key:
            raise EnvironmentError("AI_PROVIDER=openai but OPENAI_API_KEY is not set.")
        return "openai"

    # auto
    if settings.anthropic_api_key:
        return "anthropic"
    if settings.openai_api_key:
        return "openai"

    raise EnvironmentError(
        "No AI key found. Set ANTHROPIC_API_KEY or OPENAI_API_KEY in your .env file."
    )


@lru_cache(maxsize=1)
def _provider() -> str:
    p = _get_provider()
    console.print(f"[dim]AI provider: {p}[/dim]")
    return p


def _parse_json(text: str) -> dict:
    """Strip markdown fences and extract the first valid JSON object or array."""
    import re
    text = text.strip()
    # Strip markdown code fences
    if text.startswith("```"):
        lines = text.split("\n")
        text = "\n".join(lines[1:-1]).strip()
    # Extract first JSON object or array (handles extra text after JSON)
    match = re.search(r'(\{[\s\S]*\}|\[[\s\S]*\])', text)
    if match:
        text = match.group(1)
    return json.loads(text)


def _call_anthropic(prompt: str, max_tokens: int) -> str:
    import anthropic
    client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
    msg = client.messages.create(
        model=settings.anthropic_model,
        max_tokens=max_tokens,
        messages=[{"role": "user", "content": prompt}],
    )
    return msg.content[0].text


def _call_openai(prompt: str, max_tokens: int) -> str:
    from openai import OpenAI
    client = OpenAI(api_key=settings.openai_api_key)
    response = client.chat.completions.create(
        model=settings.openai_model,
        max_tokens=max_tokens,
        response_format={"type": "json_object"},
        messages=[
            {
                "role": "system",
                "content": "You are a helpful assistant. Always respond with valid JSON.",
            },
            {"role": "user", "content": prompt},
        ],
    )
    return response.choices[0].message.content


def call_ai(prompt: str, max_tokens: int = 2000) -> dict:
    """
    Call whichever AI provider is configured and return a parsed JSON dict.
    All prompts in this project expect a JSON response.
    """
    provider = _provider()
    if provider == "anthropic":
        raw = _call_anthropic(prompt, max_tokens)
    else:
        raw = _call_openai(prompt, max_tokens)
    return _parse_json(raw)


def call_ai_text(prompt: str, max_tokens: int = 1500) -> str:
    """
    Same as call_ai but returns raw text (used for cover letter generation).
    """
    provider = _provider()
    if provider == "anthropic":
        return _call_anthropic(prompt, max_tokens).strip()
    else:
        from openai import OpenAI
        client = OpenAI(api_key=settings.openai_api_key)
        response = client.chat.completions.create(
            model=settings.openai_model,
            max_tokens=max_tokens,
            messages=[{"role": "user", "content": prompt}],
        )
        return response.choices[0].message.content.strip()
