"""Natural-language live translation command parser & 7,923-language translator service."""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from modules.module1_voice_ai.backend.config.settings import SUPPORTED_LANGUAGES, write_module_output
from modules.module1_voice_ai.backend.translator import translate_text_detailed
from modules.module1_voice_ai.backend.world_languages import world_languages

COMMON_LANG_ALIASES: Dict[str, str] = {
    "english": "en-IN",
    "eng": "en-IN",
    "hindi": "hi-IN",
    "hin": "hi-IN",
    "tamil": "ta-IN",
    "tam": "ta-IN",
    "telugu": "te-IN",
    "tel": "te-IN",
    "kannada": "kn-IN",
    "kan": "kn-IN",
    "bengali": "bn-IN",
    "bangla": "bn-IN",
    "ben": "bn-IN",
    "malayalam": "ml",
    "marathi": "mr",
    "gujarati": "gu",
    "punjabi": "pa",
    "urdu": "ur",
    "odia": "or",
    "oriya": "or",
    "spanish": "es-ES",
    "español": "es-ES",
    "french": "fr-FR",
    "français": "fr-FR",
    "german": "de",
    "arabic": "ar",
    "japanese": "ja",
    "korean": "ko",
    "chinese": "zh",
    "mandarin": "zh",
    "russian": "ru",
    "portuguese": "pt",
    "italian": "it",
    "dutch": "nl",
    "turkish": "tr",
    "vietnamese": "vi",
    "thai": "th",
    "indonesian": "id",
    "swahili": "sw",
    "zulu": "zu",
    "nepali": "ne",
    "sinhala": "si",
    "persian": "fa",
    "farsi": "fa",
}


def resolve_language_name(name_or_code: str) -> Optional[Dict[str, str]]:
    if not name_or_code:
        return None
    cleaned = name_or_code.strip().lower().rstrip("?.!,")
    if cleaned in COMMON_LANG_ALIASES:
        code = COMMON_LANG_ALIASES[cleaned]
        meta = SUPPORTED_LANGUAGES.get(code)
        if meta:
            return {"code": code, "name": meta["name"]}
        wl = world_languages.find_by_code(code)
        return {"code": code, "name": wl["name"] if wl else cleaned.title()}

    wl = world_languages.find_by_code(cleaned)
    if wl:
        return {"code": wl["code"], "name": wl["name"]}

    # Name search inside 7,923 ISO 639-3 catalog
    hits = world_languages.search(query=cleaned, limit=5).get("items", [])
    for h in hits:
        if h["name"].lower() == cleaned:
            return {"code": h["code"], "name": h["name"]}
    if hits and len(cleaned) >= 4:
        return {"code": hits[0]["code"], "name": hits[0]["name"]}
    return None


def parse_translate_command(raw_text: str) -> Optional[Dict[str, str]]:
    """Detect natural translation commands like 'translate hi to tamil', 'say hello in hindi', 'hi in tamil'."""
    text = (raw_text or "").strip()
    if not text:
        return None

    patterns = [
        # "translate <phrase> to/into/in <lang>"
        r"^(?:please\s+)?(?:translate|convert)\s+[\"']?(.+?)[\"']?\s+(?:to|into|in)\s+([a-zA-Z\u00C0-\u024F\s-]{2,28})[.?!]*$",
        # "how to say <phrase> in <lang>" / "say <phrase> in <lang>" / "what is <phrase> in <lang>"
        r"^(?:how\s+(?:do\s+(?:you|i)\s+|to\s+)?say|say|what(?:\s+is|'s))\s+[\"']?(.+?)[\"']?\s+in\s+([a-zA-Z\u00C0-\u024F\s-]{2,28})[.?!]*$",
        # "<phrase> in <lang>" (only if lang matches a real language)
        r"^[\"']?(.{1,120}?)[\"']?\s+in\s+([a-zA-Z]{3,20})[.?!]*$",
    ]

    for idx, pat in enumerate(patterns):
        m = re.match(pat, text, flags=re.IGNORECASE)
        if not m:
            continue
        phrase = m.group(1).strip().strip("\"'")
        lang_raw = m.group(2).strip()
        target = resolve_language_name(lang_raw)
        if target and phrase:
            # Guard against accidental false matches like "my bill in dec"
            if idx == 2 and lang_raw.lower() not in COMMON_LANG_ALIASES:
                continue
            return {
                "phrase": phrase,
                "target_code": target["code"],
                "target_name": target["name"],
            }
    return None


def perform_live_translation(
    text: str,
    target_code: str,
    source_code: str = "auto",
    trace_id: Optional[str] = None,
) -> Dict[str, Any]:
    tid = trace_id or f"trsl-{uuid.uuid4().hex[:8]}"
    resolved = resolve_language_name(target_code) or {"code": target_code, "name": target_code}
    det = translate_text_detailed(text, resolved["code"], source_locale=source_code)
    result = {
        "translation_id": tid,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "source_text": text,
        "source_code": source_code,
        "target_code": det.get("target_code") or resolved["code"],
        "target_name": det.get("target_name") or resolved["name"],
        "alpha_3": det.get("alpha_3", ""),
        "translated_text": det["translated_text"],
        "success": det["success"],
        "cached": det.get("cached", False),
        "engine": det.get("engine", "fallback_echo"),
    }
    path = write_module_output("module1_voice_ai", f"translations/{tid}.json", result)
    result["artifact_path"] = str(path)
    return result
