"""Voice catalog mapping supported locales & accents to natural neural voices."""

from __future__ import annotations

from typing import Dict

from modules.module1_voice_ai.backend.config.settings import SUPPORTED_LANGUAGES


def get_voice_profile(language_code: str) -> Dict[str, str]:
    meta = SUPPORTED_LANGUAGES.get(language_code, SUPPORTED_LANGUAGES["en-IN"])
    return {
        "language_code": language_code if language_code in SUPPORTED_LANGUAGES else "en-IN",
        "language_name": meta["name"],
        "accent": meta["accent"],
        "edge_voice": meta["edge_voice"],
        "gtts_lang": meta["gtts_lang"],
        "speech_recognition_lang": meta["speech_recognition_lang"],
    }
