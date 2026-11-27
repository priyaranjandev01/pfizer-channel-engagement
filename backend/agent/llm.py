"""The one place that knows which model and provider we use (same pattern as LangChain 2)."""
import os
from pathlib import Path

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

load_dotenv()
load_dotenv(Path(__file__).resolve().parents[2] / ".env", override=False)

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_MODEL = os.getenv("MODEL", "openai/gpt-4o-mini")
DEFAULT_EXTRACTION_MODEL = "openai/gpt-4o-mini"


def get_llm(temperature: float = 0) -> ChatOpenAI:
    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        raise ValueError("OPENROUTER_API_KEY is not set. Locally: put it in .env. On Vercel: add it under Settings, Environment Variables.")
    return ChatOpenAI(model=DEFAULT_MODEL, api_key=api_key, base_url=OPENROUTER_BASE_URL, temperature=temperature)


def get_extraction_llm() -> ChatOpenAI:
    """Hosted OpenRouter JSON extraction. Disable SDK retries to bound calls."""
    key = os.getenv("OPENROUTER_API_KEY")
    if not key:
        raise ValueError("OPENROUTER_API_KEY is not configured. Use manual claim entry or configure the backend secret.")
    return ChatOpenAI(
        model=os.getenv("EXTRACTION_MODEL", DEFAULT_EXTRACTION_MODEL), api_key=key,
        base_url=OPENROUTER_BASE_URL, temperature=0,
        max_retries=0, timeout=30, max_tokens=8192,
    ).bind(response_format={"type": "json_object"})


def get_chat_llm() -> ChatOpenAI:
    """Hosted explanation/tool selection only; no automatic SDK retries."""
    key = os.getenv("OPENROUTER_API_KEY")
    if not key:
        raise ValueError("Chat provider is not configured.")
    return ChatOpenAI(model=os.getenv("CHAT_MODEL",DEFAULT_MODEL),api_key=key,
        base_url=OPENROUTER_BASE_URL,temperature=0,max_retries=0,timeout=30,max_tokens=1800)
