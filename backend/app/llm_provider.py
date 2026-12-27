"""Provider-independent LLM tool-calling abstraction for Twiggy Genie V2.

Supports Google Gemini and Groq/OpenAI-compatible providers via environment
variables with strict timeouts, argument validation, and transparent fallback
to the deterministic rule-based agent when credentials are unavailable.
Never logs API keys or prompts containing secrets.
"""

import os
from dataclasses import dataclass
from typing import Any
import httpx

ALLOWED_MCP_TOOLS = {
    "search_restaurants",
    "get_menu",
    "add_to_cart",
    "view_cart",
    "preview_order",
    "place_order",
    "track_order",
    "cancel_order",
}


@dataclass
class LLMStatus:
    provider: str
    model: str
    configured: bool


def get_llm_status() -> LLMStatus:
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    groq_key = os.getenv("GROQ_API_KEY", "").strip()
    if gemini_key:
        return LLMStatus(
            provider="gemini",
            model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
            configured=True,
        )
    if groq_key:
        return LLMStatus(
            provider="groq",
            model=os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
            configured=True,
        )
    return LLMStatus(provider="rule-based-fallback", model="deterministic-v2", configured=False)


def validate_tool_call(tool_name: str, args: dict[str, Any] | None) -> tuple[bool, str]:
    """Validate that an LLM-proposed tool call is strictly within the 8 allowed MCP tools."""
    if tool_name not in ALLOWED_MCP_TOOLS:
        return False, f"Unknown or disallowed tool '{tool_name}'"
    if args is not None and not isinstance(args, dict):
        return False, "Tool arguments must be a JSON object"
    if tool_name == "add_to_cart":
        if not args or "dish_id" not in args:
            return False, "add_to_cart requires dish_id"
        qty = args.get("quantity", 1)
        if not isinstance(qty, int) or qty < 1 or qty > 20:
            return False, "quantity must be an integer between 1 and 20"
    if tool_name == "place_order":
        if not args or not str(args.get("confirmation_id", "")).strip():
            return False, "place_order requires a valid confirmation_id"
    return True, "ok"


def call_groq_chat(messages: list[dict], timeout: float = 12.0) -> dict | None:
    """Minimal Groq/OpenAI-compatible chat call. Returns None on failure so caller falls back."""
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key:
        return None
    model = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
    base_url = os.getenv("GROQ_BASE_URL", "https://api.groq.com/openai/v1").rstrip("/")
    try:
        resp = httpx.post(
            f"{base_url}/chat/completions",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={"model": model, "messages": messages, "temperature": 0.2},
            timeout=timeout,
        )
        if resp.status_code >= 300:
            return None
        return resp.json()
    except Exception:
        return None
