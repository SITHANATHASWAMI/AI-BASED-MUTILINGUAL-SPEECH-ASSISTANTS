"""Multi-engine live translator supporting instant phrasebook + Google GTX + deep-translator fallback."""

from __future__ import annotations

from typing import Dict, Tuple

import httpx

from config.settings import SUPPORTED_LANGUAGES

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


def translate_text(text: str, target_locale: str, source_locale: str = "auto") -> Tuple[str, bool]:
    """Translate text into target language via instant phrasebook -> Google GTX -> deep-translator fallback."""
    cleaned = (text or "").strip()
    if not cleaned or not target_locale:
        return cleaned, False

    target_short = resolve_short_code(target_locale)
    source_short = "auto" if not source_locale or source_locale == "auto" else resolve_short_code(source_locale)

    if source_short == target_short and source_short != "auto":
        return cleaned, True

    # 1. Instant zero-latency phrasebook match
    phrase_hit = INSTANT_PHRASEBOOK.get(cleaned.lower().strip("?!.,"))
    if phrase_hit and target_short in phrase_hit:
        return phrase_hit[target_short], True

    # 2. Primary live engine: Google GTX endpoint (fast & accurate, no key needed)
    try:
        with httpx.Client(timeout=8.0) as client:
            resp = client.get(
                "https://translate.googleapis.com/translate_a/single",
                params={
                    "client": "gtx",
                    "sl": source_short,
                    "tl": target_short,
                    "dt": "t",
                    "q": cleaned,
                },
            )
            if resp.status_code == 200:
                data = resp.json()
                translated = "".join(seg[0] for seg in (data[0] or []) if seg and seg[0])
                if translated and translated.strip():
                    return translated.strip(), True
    except Exception:
        pass

    # 3. Secondary live engine: deep-translator GoogleTranslator
    try:
        from deep_translator import GoogleTranslator

        translated = GoogleTranslator(source=source_short, target=target_short).translate(cleaned)
        if translated and translated.strip():
            return translated.strip(), True
    except Exception:
        pass

    return cleaned, False
