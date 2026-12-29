"""Automatic language detector combining Unicode script analysis, code-mixed lexicons, and langdetect."""

from __future__ import annotations

import re
from typing import Dict, Optional, Tuple

from langdetect import DetectorFactory, detect_langs

from modules.module1_voice_ai.backend.config.settings import SUPPORTED_LANGUAGES

DetectorFactory.seed = 42

SCRIPT_RANGES: Dict[str, Tuple[int, int]] = {
    "hi-IN": (0x0900, 0x097F),  # Devanagari
    "bn-IN": (0x0980, 0x09FF),  # Bengali
    "ta-IN": (0x0B80, 0x0BFF),  # Tamil
    "te-IN": (0x0C00, 0x0C7F),  # Telugu
    "kn-IN": (0x0C80, 0x0CFF),  # Kannada
}

ROMANIZED_LEXICONS: Dict[str, set] = {
    "hi-IN": {
        "mera", "meri", "mere", "bill", "kitna", "hai", "batao", "kya", "shikayat",
        "namaste", "namastey", "namaskar", "mujhe", "chahiye", "data", "khatam", "karna", "baat", "karni",
        "rupaye", "baki", "ka", "ki", "ke", "nahi", "plan", "bataiye", "kripya",
        "madad", "dhanyawad", "dhanyavad", "shukriya", "paisa", "zyada", "agent", "se", "bhai",
        "bachao", "bacchao", "kaise", "aapka", "aap", "suprabhat", "hindi",
    },
    "ta-IN": {
        "enna", "evlo", "enoda", "ennoda", "sollunga", "sollu", "vanakkam", "vanakam",
        "vannakam", "vanagam", "vanakkum", "pugaar", "venum", "vendum",
        "kattanam", "thittam", "nandri", "illai", "irukku", "irukinga", "eppadi", "epdi",
        "pesanum", "pesalam", "udavi", "aapathu", "aapath", "tamil", "thamizh", "tamizh",
        "muthal", "romba", "nalla", "seri", "enna", "enga", "eppo", "kaalai", "iravu",
    },
    "te-IN": {
        "entha", "naa", "cheppandi", "namaskaram", "namaskaramu", "phiryadu", "kavali", "dhanyavadalu",
        "ledu", "undi", "matladali", "sahayam", "baki", "ekkuva", "bagunnara", "ela", "telugu",
    },
    "kn-IN": {
        "namaskara", "namaskaram", "dhanyavadagalu", "hegiddira", "sahaya", "duru", "eshtu", "beku",
        "heli", "baki", "kannada", "houdu", "illa",
    },
    "bn-IN": {
        "nomoshkar", "namaskar", "dhonyobad", "kemon", "achen", "shahajjo", "obhijog", "koto",
        "bengali", "bangla", "amar", "apni",
    },
    "es-ES": {
        "hola", "mi", "factura", "cuanto", "cuánto", "debo", "paquete", "queja",
        "quiero", "hablar", "con", "agente", "humano", "gracias", "ayuda", "sobrecargo",
        "reclamo", "planes", "disponibles", "tengo", "problema", "itinerancia", "socorro",
    },
    "fr-FR": {
        "bonjour", "bonsoir", "ma", "facture", "combien", "forfait", "plainte", "veux", "parler",
        "conseiller", "humain", "merci", "aide", "problème", "réseau", "itinérance",
        "disponibles", "quel", "est", "mon", "solde", "réclamation",
    },
}

# Unambiguous single-word greetings / signatures (handles STT transcribing Indic speech in Latin script)
SINGLE_WORD_SIGNATURES: Dict[str, set] = {
    "ta-IN": {"vanakkam", "vanakam", "vannakam", "vanagam", "vanakkum", "nandri", "eppadi", "epdi", "sollunga", "ennoda", "pugaar", "kattanam", "thittam", "udavi", "aapathu", "irukinga", "thamizh", "tamizh"},
    "hi-IN": {"namaste", "namastey", "dhanyawad", "dhanyavad", "shukriya", "shikayat", "bachao", "bacchao", "kripya", "suprabhat", "madad"},
    "te-IN": {"namaskaram", "namaskaramu", "dhanyavadalu", "phiryadu", "cheppandi", "bagunnara", "sahayam"},
    "kn-IN": {"namaskara", "dhanyavadagalu", "hegiddira", "sahaya"},
    "bn-IN": {"nomoshkar", "dhonyobad", "shahajjo", "obhijog"},
    "es-ES": {"hola", "gracias", "factura", "queja", "socorro", "ayuda", "paquete"},
    "fr-FR": {"bonjour", "bonsoir", "merci", "facture", "plainte", "forfait"},
}

SHORT_TO_LOCALE = {
    "en": "en-IN",
    "hi": "hi-IN",
    "ta": "ta-IN",
    "te": "te-IN",
    "kn": "kn-IN",
    "bn": "bn-IN",
    "es": "es-ES",
    "fr": "fr-FR",
}


def detect_language(text: str, language_hint: Optional[str] = None) -> Dict[str, object]:
    """Identify the spoken/written language with confidence and detection method."""
    cleaned = (text or "").strip()
    if not cleaned:
        fallback = language_hint if language_hint in SUPPORTED_LANGUAGES else "en-IN"
        return {
            "language_code": fallback,
            "language_name": SUPPORTED_LANGUAGES[fallback]["name"],
            "confidence": 0.5,
            "method": "empty_fallback",
            "is_code_mixed": False,
        }

    # 1. Native Unicode script detection (most accurate for Indic languages)
    script_counts: Dict[str, int] = {code: 0 for code in SCRIPT_RANGES}
    latin_count = 0
    for ch in cleaned:
        cp = ord(ch)
        if ("a" <= ch.lower() <= "z"):
            latin_count += 1
        for code, (lo, hi) in SCRIPT_RANGES.items():
            if lo <= cp <= hi:
                script_counts[code] += 1

    top_script, top_count = max(script_counts.items(), key=lambda x: x[1])
    total_alpha = sum(script_counts.values()) + latin_count
    if top_count >= 2:
        ratio = top_count / max(1, total_alpha)
        conf = round(min(0.99, 0.72 + ratio * 0.27), 4)
        return {
            "language_code": top_script,
            "language_name": SUPPORTED_LANGUAGES[top_script]["name"],
            "confidence": conf,
            "method": "unicode_script",
            "is_code_mixed": latin_count >= 3,
        }

    # 2. Unambiguous single-word signature greetings/terms (e.g., STT hears Tamil "Vanakkam" as Latin text)
    words = re.findall(r"[a-zA-ZÀ-ÿ]+", cleaned.lower())
    word_set = set(words)
    for code, sigs in SINGLE_WORD_SIGNATURES.items():
        if word_set & sigs:
            matched_count = len(word_set & sigs)
            conf = round(min(0.98, 0.92 + matched_count * 0.03), 4)
            return {
                "language_code": code,
                "language_name": SUPPORTED_LANGUAGES[code]["name"],
                "confidence": conf,
                "method": "romanized_signature",
                "is_code_mixed": True,
            }

    # 3. Romanized code-mixing lexicon check (Hinglish, Tanglish, Tenglish, Kannada, Bengali, Spanish, French)
    english_overlap = {"bill", "plan", "data", "agent", "network", "sim", "roaming", "status"}
    scores: Dict[str, int] = {}
    for code, lex in ROMANIZED_LEXICONS.items():
        hits = word_set & lex
        distinctive = hits - english_overlap if code.endswith("-IN") else hits
        if len(distinctive) >= 2:
            scores[code] = len(distinctive) * 2 + len(hits)

    if scores:
        best_code, best_score = max(scores.items(), key=lambda x: x[1])
        conf = round(min(0.94, 0.65 + min(best_score, 6) * 0.045), 4)
        return {
            "language_code": best_code,
            "language_name": SUPPORTED_LANGUAGES[best_code]["name"],
            "confidence": conf,
            "method": "code_mixed_lexicon",
            "is_code_mixed": best_code.endswith("-IN"),
        }

    # 3b. Short English telecom query guard (prevents langdetect misclassifying e.g. "Show me available 5G plans." as French)
    english_core = {
        "the", "is", "are", "my", "me", "i", "you", "your", "we", "our", "show", "give",
        "tell", "check", "what", "when", "where", "how", "which", "who", "can", "want",
        "need", "please", "help", "talk", "speak", "connect", "transfer", "available",
        "plans", "plan", "package", "packages", "validity", "bill", "bills", "details",
        "amount", "due", "outstanding", "invoice", "status", "complaint", "register",
        "ticket", "network", "internet", "working", "slow", "roaming", "human", "agent",
        "support", "upgrade", "change", "switch", "balance", "payment", "refund", "not",
        "about", "this", "that", "for", "with", "from", "have", "has", "do", "does",
    }
    non_en_distinct = set().union(*[
        lex - english_overlap for lex in ROMANIZED_LEXICONS.values()
    ])
    en_hits = word_set & english_core
    non_en_hits = word_set & non_en_distinct
    if len(en_hits) >= 2 and not non_en_hits:
        chosen_en = language_hint if language_hint in {"en-US", "en-IN"} else "en-IN"
        return {
            "language_code": chosen_en,
            "language_name": SUPPORTED_LANGUAGES[chosen_en]["name"],
            "confidence": round(min(0.96, 0.80 + len(en_hits) * 0.04), 4),
            "method": "english_lexicon",
            "is_code_mixed": False,
        }

    # 4. Statistical langdetect fallback
    try:
        candidates = detect_langs(cleaned)
        if candidates:
            top = candidates[0]
            mapped = SHORT_TO_LOCALE.get(top.lang)
            if mapped:
                if mapped == "en-IN" and language_hint in {"en-US", "en-IN"}:
                    mapped = language_hint
                return {
                    "language_code": mapped,
                    "language_name": SUPPORTED_LANGUAGES[mapped]["name"],
                    "confidence": round(min(0.97, float(top.prob)), 4),
                    "method": "langdetect_statistical",
                    "is_code_mixed": False,
                }
    except Exception:
        pass

    # 4. Hint or default English (India)
    chosen = language_hint if language_hint in SUPPORTED_LANGUAGES else "en-IN"
    return {
        "language_code": chosen,
        "language_name": SUPPORTED_LANGUAGES[chosen]["name"],
        "confidence": 0.62,
        "method": "hint_or_default",
        "is_code_mixed": False,
    }
