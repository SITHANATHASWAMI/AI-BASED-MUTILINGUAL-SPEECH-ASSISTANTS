"""Module 10: 7,900+ World Languages ISO 639-3 Catalog (powered by pycountry)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List

import pycountry

from modules.module1_voice_ai.backend.config.settings import SUPPORTED_LANGUAGES, get_module_output_dir, write_module_output

# Languages with direct Google Translate / gTTS broad Tier-2 coverage
TIER_2_ALPHA2 = {
    "af", "am", "ar", "az", "be", "bg", "bn", "bs", "ca", "cs", "cy", "da", "de",
    "el", "en", "eo", "es", "et", "eu", "fa", "fi", "fr", "ga", "gl", "gu", "ha",
    "he", "hi", "hr", "hu", "hy", "id", "ig", "is", "it", "ja", "jv", "ka", "kk",
    "km", "kn", "ko", "ku", "ky", "la", "lo", "lt", "lv", "mg", "mi", "mk", "ml",
    "mn", "mr", "ms", "mt", "my", "ne", "nl", "no", "ny", "or", "pa", "pl", "ps",
    "pt", "ro", "ru", "sd", "si", "sk", "sl", "sm", "sn", "so", "sq", "sr", "st",
    "su", "sv", "sw", "ta", "te", "tg", "th", "tl", "tr", "uk", "ur", "uz", "vi",
    "xh", "yi", "yo", "zh", "zu",
}

TIER_1_ALPHA2 = {meta["short"] for meta in SUPPORTED_LANGUAGES.values()}
TIER_1_LOCALE_BY_SHORT = {meta["short"]: code for code, meta in SUPPORTED_LANGUAGES.items()}


class WorldLanguagesCatalog:
    """Indexes and serves all 7,900+ ISO 639-3 world languages with support tiers."""

    def __init__(self) -> None:
        self.out_dir = get_module_output_dir("module1_voice_ai")
        self._catalog: List[Dict[str, Any]] = []
        self._build_in_memory()

    def _build_in_memory(self) -> None:
        items: List[Dict[str, Any]] = []
        for lang in pycountry.languages:
            alpha3 = getattr(lang, "alpha_3", "") or ""
            alpha2 = getattr(lang, "alpha_2", "") or ""
            name = getattr(lang, "name", "") or ""
            if not name:
                continue

            if alpha2 in TIER_1_ALPHA2:
                tier = 1
                tier_label = "Neural Voice + Gemini LLM"
                locale = TIER_1_LOCALE_BY_SHORT.get(alpha2, f"{alpha2}")
            elif alpha2 in TIER_2_ALPHA2:
                tier = 2
                tier_label = "Gemini LLM + Translate/Voice Relay"
                locale = alpha2
            else:
                tier = 3
                tier_label = "Gemini LLM Universal Translation (ISO 639-3)"
                locale = alpha3 or name[:3].lower()

            items.append(
                {
                    "code": locale,
                    "alpha_3": alpha3,
                    "alpha_2": alpha2,
                    "name": name,
                    "tier": tier,
                    "tier_label": tier_label,
                    "type": getattr(lang, "type", "L"),
                }
            )

        # Sort featured Tier 1 first, then Tier 2, then Tier 3 alphabetically
        items.sort(key=lambda x: (x["tier"], x["name"].lower()))
        self._catalog = items

    def export_catalog(self) -> Dict[str, Any]:
        stats = self.stats()
        payload = {
            "exported_at": datetime.now(timezone.utc).isoformat(),
            **stats,
            "languages": self._catalog,
        }
        path = write_module_output("module1_voice_ai", "world_languages_7923.json", payload)
        return {**stats, "artifact_path": str(path)}

    def stats(self) -> Dict[str, Any]:
        t1 = sum(1 for x in self._catalog if x["tier"] == 1)
        t2 = sum(1 for x in self._catalog if x["tier"] == 2)
        t3 = sum(1 for x in self._catalog if x["tier"] == 3)
        return {
            "total_languages": len(self._catalog),
            "tier_1_neural_voice_nlg": t1,
            "tier_2_translate_relay": t2,
            "tier_3_iso639_registry": t3,
            "standard": "ISO 639-3 / pycountry",
        }

    def find_by_code(self, code: str) -> Dict[str, Any] | None:
        if not code:
            return None
        key = code.strip().lower()
        short = key.split("-")[0]
        for item in self._catalog:
            if item["code"].lower() == key or item["alpha_3"].lower() == key or (item["alpha_2"] and item["alpha_2"].lower() == short):
                return item
        return None

    def search(self, query: str = "", tier: int = 0, limit: int = 60, offset: int = 0) -> Dict[str, Any]:
        q = (query or "").strip().lower()
        filtered = self._catalog
        if tier in (1, 2, 3):
            filtered = [x for x in filtered if x["tier"] == tier]
        if q:
            filtered = [
                x
                for x in filtered
                if q in x["name"].lower() or q in x["alpha_3"].lower() or q in x["alpha_2"].lower() or q in x["code"].lower()
            ]
        return {
            "total_matches": len(filtered),
            "offset": offset,
            "limit": limit,
            "stats": self.stats(),
            "items": filtered[offset : offset + limit],
        }


world_languages = WorldLanguagesCatalog()
