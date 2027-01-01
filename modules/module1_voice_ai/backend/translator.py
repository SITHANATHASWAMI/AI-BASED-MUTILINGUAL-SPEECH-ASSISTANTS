"""Multi-engine 7,923-language translator powered by Google Gemini LLM with persistent caching and fallbacks."""

from __future__ import annotations

import hashlib
import json
import re
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx

from modules.module1_voice_ai.backend.config.settings import SUPPORTED_LANGUAGES, get_module_output_dir, settings

# Instant zero-latency offline phrasebook for common greetings, support & emergency words
INSTANT_PHRASEBOOK: Dict[str, Dict[str, str]] = {
    "hi": {"ta": "வணக்கம்", "hi": "नमस्ते", "te": "నమస్కారం", "kn": "ನಮಸ್ಕಾರ", "bn": "নমস্কার", "es": "Hola", "fr": "Bonjour", "ml": "നമസ്കാരം", "mr": "नमस्कार", "ar": "مرحبا", "ja": "こんにちは", "de": "Hallo"},
    "hello": {"ta": "வணக்கம்", "hi": "नमस्ते", "te": "నమస్కారం", "kn": "ನಮಸ್ಕಾರ", "bn": "নমস্কার", "es": "Hola", "fr": "Bonjour", "ml": "നമസ്കാരം", "mr": "नमस्कार", "ar": "مرحبا", "ja": "こんにちは", "de": "Hallo"},
    "good morning": {"ta": "காலை வணக்கம்", "hi": "सुप्रभात", "te": "శుభోదయం", "kn": "ಶುಭೋದಯ", "bn": "সুপ্রভাত", "es": "Buenos días", "fr": "Bonjour"},
    "good night": {"ta": "இனிய இரவு", "hi": "शुभ रात्रि", "te": "శుభరాత్రి", "kn": "ಶುಭ ರಾತ್ರಿ", "bn": "শুভ রাত্রি", "es": "Buenas noches", "fr": "Bonne nuit"},
    "thank you": {"ta": "நன்றி", "hi": "धन्यवाद", "te": "ధన్యవాదాలు", "kn": "ಧನ್ಯವಾದಗಳು", "bn": "ধন্যবাদ", "es": "Gracias", "fr": "Merci"},
    "thanks": {"ta": "நன்றி", "hi": "धन्यवाद", "te": "ధన్యవాదాలు", "kn": "ಧನ್ಯವಾದಗಳು", "bn": "ধন্যবাদ", "es": "Gracias", "fr": "Merci"},
    "how are you": {"ta": "நீங்கள் எப்படி இருக்கிறீர்கள்?", "hi": "आप कैसे हैं?", "te": "మీరు ఎలా ఉన్నారు?", "kn": "ನೀವು ಹೇಗಿದ್ದೀರಿ?", "bn": "আপনি কেমন আছেন?", "es": "¿Cómo estás?", "fr": "Comment allez-vous ?"},
    "help me": {"ta": "எனக்கு உதவுங்கள்", "hi": "मेरी मदद करें", "te": "నాకు సహాయం చేయండి", "kn": "ನನಗೆ ಸಹಾಯ ಮಾಡಿ", "bn": "আমাকে সাহায্য করুন", "es": "Ayúdame", "fr": "Aidez-moi"},
    "i need help": {"ta": "எனக்கு உதவி தேவை", "hi": "मुझे मदद चाहिए", "te": "నాకు సహాయం కావాలి", "kn": "ನನಗೆ ಸಹಾಯ ಬೇಕು", "bn": "আমার সাহায্য দরকার", "es": "Necesito ayuda", "fr": "J'ai besoin d'aide"},
    "call police": {"ta": "காவல்துறையை அழையுங்கள்", "hi": "पुलिस को बुलाएं", "te": "పోలీసులను పిలవండి", "kn": "ಪೊಲೀಸರಿಗೆ ಕರೆ ಮಾಡಿ", "bn": "পুলিশকে ডাকুন", "es": "Llama a la policía", "fr": "Appelez la police"},
    "call ambulance": {"ta": "ஆம்புலன்ஸை அழையுங்கள்", "hi": "एम्बुलेंस बुलाएं", "te": "అంబులెన్స్ పిలవండి", "kn": "ಆಂಬ್ಯುಲೆನ್ಸ್ ಕರೆ ಮಾಡಿ", "bn": "অ্যাম্বুলেন্স ডাকুন", "es": "Llama a una ambulancia", "fr": "Appelez une ambulance"},
    "where is the hospital": {"ta": "மருத்துவமனை எங்கே உள்ளது?", "hi": "अस्पताल कहाँ है?", "te": "ఆసుపత్రి ఎక్కడ ఉంది?", "kn": "ಆಸ್ಪತ್ರೆ ಎಲ್ಲಿದೆ?", "bn": "হাসপাতাল কোথায়?", "es": "¿Dónde está el hospital?", "fr": "Où est l'hôpital ?"},
}

_CACHE_LOCK = threading.Lock()
_MEMORY_CACHE: Dict[str, Dict[str, str]] = {}
_CACHE_LOADED = False


def _cache_file() -> Path:
    d = get_module_output_dir("module1_voice_ai") / "translations"
    d.mkdir(parents=True, exist_ok=True)
    return d / "llm_cache.json"


def _locales_dir() -> Path:
    d = get_module_output_dir("module1_voice_ai") / "locales"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _safe_locale_slug(code: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]", "_", (code or "en").strip().lower())


def _load_cache() -> None:
    global _CACHE_LOADED
    if _CACHE_LOADED:
        return
    path = _cache_file()
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                _MEMORY_CACHE.update(data)
        except Exception:
            pass
    _CACHE_LOADED = True


def _cache_get(key: str) -> Optional[Dict[str, str]]:
    with _CACHE_LOCK:
        _load_cache()
        return _MEMORY_CACHE.get(key)


def _cache_set(key: str, text: str, engine: str) -> None:
    with _CACHE_LOCK:
        _load_cache()
        _MEMORY_CACHE[key] = {"text": text, "engine": engine}
        if len(_MEMORY_CACHE) > 2500:
            # Keep the most recent entries
            for old_key in list(_MEMORY_CACHE.keys())[:500]:
                _MEMORY_CACHE.pop(old_key, None)
        try:
            _cache_file().write_text(
                json.dumps(_MEMORY_CACHE, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except Exception:
            pass


def resolve_short_code(target_locale: str) -> str:
    if not target_locale:
        return "en"
    raw = target_locale.strip().lower()
    if target_locale in SUPPORTED_LANGUAGES:
        return SUPPORTED_LANGUAGES[target_locale]["short"]
    short = raw.split("-")[0]
    if len(short) == 3:
        try:
            import pycountry

            match = pycountry.languages.get(alpha_3=short)
            if match and getattr(match, "alpha_2", None):
                return match.alpha_2
        except Exception:
            pass
    return short


def resolve_language_metadata(locale_code: str) -> Dict[str, Any]:
    """Resolve any locale, ISO 639-1, or ISO 639-3 code across the 7,923-language catalog."""
    raw = (locale_code or "").strip()
    if not raw or raw.lower() == "auto":
        return {
            "code": "auto",
            "name": "Auto-detect",
            "alpha_2": "",
            "alpha_3": "",
            "tier": 0,
        }
    if raw in SUPPORTED_LANGUAGES:
        meta = SUPPORTED_LANGUAGES[raw]
        alpha2 = meta["short"]
        alpha3 = ""
        try:
            import pycountry

            m = pycountry.languages.get(alpha_2=alpha2)
            alpha3 = getattr(m, "alpha_3", "") if m else ""
        except Exception:
            pass
        return {
            "code": raw,
            "name": meta["name"],
            "alpha_2": alpha2,
            "alpha_3": alpha3,
            "tier": 1,
        }

    from modules.module1_voice_ai.backend.world_languages import world_languages

    wl = world_languages.find_by_code(raw)
    if wl:
        return {
            "code": wl["code"],
            "name": wl["name"],
            "alpha_2": wl.get("alpha_2", ""),
            "alpha_3": wl.get("alpha_3", ""),
            "tier": wl.get("tier", 3),
        }
    short = resolve_short_code(raw)
    return {
        "code": raw,
        "name": raw,
        "alpha_2": short if len(short) == 2 else "",
        "alpha_3": raw if len(raw) == 3 else "",
        "tier": 3,
    }


def _clean_llm_translation(raw: str) -> str:
    text = (raw or "").strip()
    if text.startswith("```") and text.endswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\s*|\s*```$", "", text).strip()
    # Strip wrapping quotes only if the whole output is quoted
    if len(text) >= 2 and text[0] == text[-1] and text[0] in {'"', "'"}:
        text = text[1:-1].strip()
    return text


def _translate_with_gemini(
    text: str,
    target_meta: Dict[str, Any],
    source_meta: Dict[str, Any],
) -> Optional[str]:
    if not (settings.gemini_configured and settings.gemini_translation_enabled):
        return None
    from modules.module1_voice_ai.backend.gemini_client import generate_text

    target_desc = target_meta["name"]
    if target_meta.get("alpha_3"):
        target_desc += f" (ISO 639-3: {target_meta['alpha_3']}"
        if target_meta.get("alpha_2"):
            target_desc += f", ISO 639-1: {target_meta['alpha_2']}"
        target_desc += ")"
    elif target_meta.get("code"):
        target_desc += f" ({target_meta['code']})"

    if source_meta["code"] == "auto":
        source_clause = "Auto-detect the source language."
    else:
        src_desc = source_meta["name"]
        if source_meta.get("alpha_3"):
            src_desc += f" (ISO 639-3: {source_meta['alpha_3']})"
        source_clause = f"The source language is {src_desc}."

    system_instruction = (
        "You are VoxTel's universal multilingual translator covering all 7,923 ISO 639-3 world languages, "
        "including low-resource, regional, and indigenous languages. "
        "Translate faithfully into natural, spoken-friendly target language using its standard native script. "
        "Preserve numbers, currency codes (INR, USD), phone numbers (112, 108, 100, 101), and brand names exactly. "
        + ("Preserve every delimiter token [[|]] exactly. " if "[[|]]" in text else "")
        + "Output ONLY the translated text with no quotes, notes, romanization commentary, or explanations."
    )
    prompt = f"{source_clause}\nTranslate the following text into {target_desc}:\n\n{text}"
    out = generate_text(
        prompt,
        system_instruction=system_instruction,
        model=settings.gemini_model,
        temperature=0.1,
        timeout=30.0,
    )
    cleaned = _clean_llm_translation(out)
    return cleaned or None


def translate_text_detailed(
    text: str,
    target_locale: str,
    source_locale: str = "auto",
) -> Dict[str, Any]:
    """Translate into ANY of 7,923 ISO 639-3 languages with metadata (engine, cached, alpha_3)."""
    cleaned = (text or "").strip()
    target_meta = resolve_language_metadata(target_locale)
    source_meta = resolve_language_metadata(source_locale or "auto")

    if not cleaned or not target_locale:
        return {
            "translated_text": cleaned,
            "success": False,
            "engine": "empty",
            "cached": False,
            "target_code": target_meta["code"],
            "target_name": target_meta["name"],
            "alpha_3": target_meta["alpha_3"],
        }

    target_short = resolve_short_code(target_locale)
    source_short = "auto" if not source_locale or source_locale == "auto" else resolve_short_code(source_locale)

    if source_short == target_short and source_short != "auto":
        return {
            "translated_text": cleaned,
            "success": True,
            "engine": "same_language",
            "cached": False,
            "target_code": target_meta["code"],
            "target_name": target_meta["name"],
            "alpha_3": target_meta["alpha_3"],
        }

    # 1. Instant zero-latency phrasebook match
    phrase_hit = INSTANT_PHRASEBOOK.get(cleaned.lower().strip("?!.,"))
    if phrase_hit and target_short in phrase_hit:
        return {
            "translated_text": phrase_hit[target_short],
            "success": True,
            "engine": "phrasebook",
            "cached": True,
            "target_code": target_meta["code"],
            "target_name": target_meta["name"],
            "alpha_3": target_meta["alpha_3"],
        }

    # 2. Persistent translation cache lookup
    cache_key = hashlib.sha256(
        f"{source_meta['code']}|{target_meta['code']}|{target_meta.get('alpha_3','')}|{cleaned}".encode("utf-8")
    ).hexdigest()
    hit = _cache_get(cache_key)
    if hit and hit.get("text"):
        return {
            "translated_text": hit["text"],
            "success": True,
            "engine": f"cache:{hit.get('engine', 'llm')}",
            "cached": True,
            "target_code": target_meta["code"],
            "target_name": target_meta["name"],
            "alpha_3": target_meta["alpha_3"],
        }

    # 3. Primary Universal LLM Engine: Google Gemini (supports ALL 7,923 ISO 639-3 languages!)
    if settings.gemini_configured and settings.gemini_translation_enabled:
        try:
            translated = _translate_with_gemini(cleaned, target_meta, source_meta)
            if translated:
                engine_name = f"gemini:{settings.gemini_model}"
                _cache_set(cache_key, translated, engine_name)
                return {
                    "translated_text": translated,
                    "success": True,
                    "engine": engine_name,
                    "cached": False,
                    "target_code": target_meta["code"],
                    "target_name": target_meta["name"],
                    "alpha_3": target_meta["alpha_3"],
                }
        except Exception:
            pass

    # 4. Fallback: Google GTX endpoint via POST (supports multi-paragraph chunks without 414 URI Too Long)
    gtx_target = target_meta.get("alpha_2") or target_short
    gtx_source = source_meta.get("alpha_2") or source_short
    if gtx_target and len(gtx_target) == 2:
        try:
            with httpx.Client(timeout=12.0) as client:
                resp = client.post(
                    "https://translate.googleapis.com/translate_a/single",
                    params={
                        "client": "gtx",
                        "sl": "auto" if gtx_source == "auto" else gtx_source,
                        "tl": gtx_target,
                        "dt": "t",
                    },
                    data={"q": cleaned},
                )
                if resp.status_code == 200:
                    data = resp.json()
                    translated = "".join(seg[0] for seg in (data[0] or []) if seg and seg[0])
                    if translated and translated.strip():
                        translated = translated.strip()
                        _cache_set(cache_key, translated, "google_gtx")
                        return {
                            "translated_text": translated,
                            "success": True,
                            "engine": "google_gtx",
                            "cached": False,
                            "target_code": target_meta["code"],
                            "target_name": target_meta["name"],
                            "alpha_3": target_meta["alpha_3"],
                        }
        except Exception:
            pass

        # 5. Secondary fallback: deep-translator GoogleTranslator
        try:
            from deep_translator import GoogleTranslator

            translated = GoogleTranslator(
                source="auto" if gtx_source == "auto" else gtx_source,
                target=gtx_target,
            ).translate(cleaned)
            if translated and translated.strip():
                translated = translated.strip()
                _cache_set(cache_key, translated, "deep_translator")
                return {
                    "translated_text": translated,
                    "success": True,
                    "engine": "deep_translator",
                    "cached": False,
                    "target_code": target_meta["code"],
                    "target_name": target_meta["name"],
                    "alpha_3": target_meta["alpha_3"],
                }
        except Exception:
            pass

    return {
        "translated_text": cleaned,
        "success": False,
        "engine": "fallback_echo",
        "cached": False,
        "target_code": target_meta["code"],
        "target_name": target_meta["name"],
        "alpha_3": target_meta["alpha_3"],
    }


def translate_text(text: str, target_locale: str, source_locale: str = "auto") -> Tuple[str, bool]:
    """Backwards-compatible wrapper returning (translated_text, success)."""
    res = translate_text_detailed(text, target_locale, source_locale=source_locale)
    return res["translated_text"], bool(res["success"])


def list_cached_locales() -> List[Dict[str, Any]]:
    """List persistent UI locale JSON bundles saved on disk (i18n pattern inspired by NiceGUI #5840)."""
    items: List[Dict[str, Any]] = []
    for p in sorted(_locales_dir().glob("*.json")):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            items.append(
                {
                    "code": data.get("target_code", p.stem),
                    "name": data.get("target_name", p.stem),
                    "engine": data.get("engine", "unknown"),
                    "key_count": len(data.get("strings") or {}),
                    "updated_at": data.get("updated_at"),
                    "file": p.name,
                }
            )
        except Exception:
            continue
    return items


def translate_ui_bundle(
    strings: Dict[str, str],
    target_code: str,
    force_refresh: bool = False,
) -> Dict[str, Any]:
    """Translate an entire UI dictionary using Gemini structured JSON output + persistent disk locale file."""
    target_meta = resolve_language_metadata(target_code)
    code = target_meta["code"]
    if not strings or code.lower().startswith("en") or code == "auto":
        return {
            "target_code": code,
            "target_name": target_meta["name"],
            "translated": False,
            "engine": "default_en",
            "cached": False,
            "strings": strings,
        }

    keys = list(strings.keys())
    slug = _safe_locale_slug(code)
    locale_file = _locales_dir() / f"{slug}.json"
    source_hash = hashlib.sha256(
        json.dumps(strings, sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()[:16]

    # 1. Persistent locale JSON file hit (mirrors gettext compiled locale pattern from NiceGUI #5840)
    if not force_refresh and locale_file.exists():
        try:
            saved = json.loads(locale_file.read_text(encoding="utf-8"))
            saved_strings = saved.get("strings") or {}
            if saved.get("source_hash") == source_hash and all(k in saved_strings for k in keys):
                return {
                    "target_code": code,
                    "target_name": target_meta["name"],
                    "translated": True,
                    "engine": f"locale_cache:{saved.get('engine', 'llm')}",
                    "cached": True,
                    "strings": {k: saved_strings[k] for k in keys},
                }
        except Exception:
            pass

    translated_map: Optional[Dict[str, str]] = None
    engine_used = "fallback"

    # 2. Primary: Gemini LLM structured JSON translation across ALL 7,923 languages
    if settings.gemini_configured and settings.gemini_translation_enabled:
        try:
            from modules.module1_voice_ai.backend.gemini_client import generate_text

            target_desc = target_meta["name"]
            if target_meta.get("alpha_3"):
                target_desc += f" (ISO 639-3: {target_meta['alpha_3']})"

            schema = {
                "type": "object",
                "properties": {k: {"type": "string"} for k in keys},
                "required": keys,
            }
            system_instruction = (
                "You are a UI localization engine for VoxTel Global. "
                "Translate every JSON value naturally and concisely for web UI labels, buttons, and placeholders. "
                "Preserve JSON keys exactly, keep emojis, keep numbers like 7,923 and brand name VoxTel. "
                "Return strictly valid JSON."
            )
            prompt = (
                f"Translate all values in this UI strings JSON object into {target_desc}:\n"
                + json.dumps(strings, ensure_ascii=False, indent=2)
            )
            raw_json = generate_text(
                prompt,
                system_instruction=system_instruction,
                model=settings.gemini_model,
                temperature=0.1,
                response_format={
                    "type": "text",
                    "mime_type": "application/json",
                    "schema": schema,
                },
                timeout=30.0,
            )
            parsed = json.loads(raw_json)
            if isinstance(parsed, dict) and all(isinstance(parsed.get(k), str) and parsed.get(k).strip() for k in keys):
                translated_map = {k: parsed[k].strip() for k in keys}
                engine_used = f"gemini:{settings.gemini_model}"
        except Exception:
            translated_map = None

    # 3. Fallback: delimiter-joined translate_text_detailed (Google GTX / deep-translator / Gemini text)
    if translated_map is None:
        sep = "\n[[|]]\n"
        values = [str(strings[k]) for k in keys]
        res = translate_text_detailed(sep.join(values), code)
        if res["success"]:
            parts = [p.strip() for p in res["translated_text"].split("[[|]]")]
            if len(parts) == len(keys):
                translated_map = dict(zip(keys, parts))
                engine_used = res["engine"]

    if translated_map:
        payload = {
            "target_code": code,
            "target_name": target_meta["name"],
            "alpha_3": target_meta.get("alpha_3", ""),
            "engine": engine_used,
            "source_hash": source_hash,
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "strings": translated_map,
        }
        try:
            locale_file.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except Exception:
            pass
        return {
            "target_code": code,
            "target_name": target_meta["name"],
            "translated": True,
            "engine": engine_used,
            "cached": False,
            "strings": translated_map,
        }

    return {
        "target_code": code,
        "target_name": target_meta["name"],
        "translated": False,
        "engine": "fallback_en",
        "cached": False,
        "strings": strings,
    }
