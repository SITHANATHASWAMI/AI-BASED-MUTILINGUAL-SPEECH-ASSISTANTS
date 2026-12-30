"""Google Gemini Interactions API helper (google-genai SDK >= 3.8.0)."""

from __future__ import annotations

import threading
from typing import Any, Dict, Optional

from modules.module1_voice_ai.backend.config.settings import settings

_CLIENT_LOCK = threading.Lock()
_CACHED_CLIENT: Any = None
_CACHED_KEY: str = ""


def get_gemini_client():
    """Return a thread-safe lazily initialized google.genai.Client."""
    global _CACHED_CLIENT, _CACHED_KEY
    api_key = settings.gemini_api_key
    if not api_key:
        return None
    with _CLIENT_LOCK:
        if _CACHED_CLIENT is None or _CACHED_KEY != api_key:
            from google import genai

            _CACHED_CLIENT = genai.Client(
                api_key=api_key,
                http_options={"timeout": 25_000},
            )
            _CACHED_KEY = api_key
        return _CACHED_CLIENT


def generate_text(
    prompt: str,
    *,
    system_instruction: Optional[str] = None,
    model: Optional[str] = None,
    temperature: Optional[float] = None,
    max_output_tokens: Optional[int] = None,
    thinking_level: Optional[str] = None,
    response_format: Optional[Dict[str, Any]] = None,
    timeout: float = 20.0,
) -> str:
    """Run a stateless Interactions API call (store=False) and return output_text."""
    client = get_gemini_client()
    if client is None:
        raise RuntimeError("GEMINI_API_KEY is not configured")

    chosen_model = (model or settings.gemini_model).strip()
    gen_cfg: Dict[str, Any] = {}
    if temperature is not None:
        gen_cfg["temperature"] = temperature
    if max_output_tokens is not None:
        gen_cfg["max_output_tokens"] = max_output_tokens
    if thinking_level:
        gen_cfg["thinking_level"] = thinking_level

    kwargs: Dict[str, Any] = {
        "model": chosen_model,
        "input": prompt,
        "store": False,
        "timeout": timeout,
    }
    if system_instruction:
        kwargs["system_instruction"] = system_instruction
    if gen_cfg:
        kwargs["generation_config"] = gen_cfg
    if response_format:
        kwargs["response_format"] = response_format

    interaction = client.interactions.create(**kwargs)
    return (interaction.output_text or "").strip()


def generate_with_media(
    prompt: str,
    *,
    data: bytes,
    mime_type: str,
    model: Optional[str] = None,
    timeout: float = 30.0,
) -> str:
    """Run a stateless multimodal Interactions API call with inline image or PDF bytes."""
    import base64

    client = get_gemini_client()
    if client is None:
        raise RuntimeError("GEMINI_API_KEY is not configured")

    chosen_model = (model or settings.gemini_model).strip()
    media_type = "document" if mime_type == "application/pdf" else "image"
    b64 = base64.b64encode(data).decode("utf-8")

    interaction = client.interactions.create(
        model=chosen_model,
        input=[
            {"type": media_type, "data": b64, "mime_type": mime_type},
            {"type": "text", "text": prompt},
        ],
        store=False,
        timeout=timeout,
    )
    return (interaction.output_text or "").strip()
