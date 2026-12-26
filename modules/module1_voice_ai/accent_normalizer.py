"""Accent & code-switching normalizer for spoken multilingual telecom queries."""

from __future__ import annotations

import re
from typing import Dict, List, Tuple

# Maps regional accent misrecognitions & colloquial telecom phrases to canonical hints
# Note: preserves the original utterance while producing a normalized search/intent text.
PHRASE_REPLACEMENTS: List[Tuple[str, str]] = [
    # Common STT homophones / Indian English accent variations
    (r"\bwalk\s*tell\b", "voxtel"),
    (r"\bvox\s*tell\b", "voxtel"),
    (r"\bpost\s*paid\b", "postpaid"),
    (r"\bpre\s*paid\b", "prepaid"),
    (r"\be\s*sim\b", "esim"),
    (r"\bwi\s*fi\b", "wifi"),
    (r"\bfive\s*g\b", "5g"),
    (r"\bfour\s*g\b", "4g"),
    (r"\bre\s*charge\b", "recharge"),
    (r"\bbilling\s+disput[ed]*\b", "bill dispute"),
    (r"\bover\s*charged?\b", "overcharged"),
    (r"\bcall\s+drops?\b", "call drop"),
    (r"\bcmp\s*[- ]?\s*(\d{4,6})\b", r"CMP-\1"),
    (r"\binv\s*[- ]?\s*(\d{4})\s*[- ]?\s*(\d{4})\b", r"INV-\1-\2"),
]

# Multilingual / code-mixed semantic gloss appended ONLY as normalized hints for RAG/Intent
SEMANTIC_HINTS: Dict[str, str] = {
    # Hindi / Hinglish
    "बिल": "bill invoice",
    "बकाया": "outstanding due",
    "भुगतान": "payment",
    "पैकेज": "package plan",
    "प्लान": "plan package",
    "रिचार्ज": "recharge package",
    "अपग्रेड": "upgrade change plan",
    "शिकायत": "complaint ticket",
    "स्टेटस": "status track",
    "पुरानी": "existing status",
    "दर्ज": "register new log",
    "नेटवर्क": "network signal",
    "धीमा": "slow outage",
    "इंटरनेट": "internet data",
    "रोमिंग": "roaming international",
    "इंटरनेशनल": "international roaming",
    "एजेंट": "human agent",
    "मानव": "human agent",
    "अधिकारी": "human agent",
    "कस्टमर केयर": "human agent customer care",
    "ज्यादा पैसा": "overcharged dispute refund",
    "काट लिया": "deducted dispute refund",
    "कट गया": "deducted dispute refund",
    "नमस्ते": "hello greeting",
    "ईसिम": "esim sim",
    "सिम": "sim replacement",
    "रिप्लेसमेंट": "replacement sim",
    "mera bill": "my bill invoice",
    "kitna hai": "how much outstanding due",
    "bakaya": "outstanding due",
    "shikayat": "complaint ticket",
    "baat karni hai": "speak to human agent",
    "naye": "available new",
    "plan change": "change upgrade plan",
    "complaint register": "register new complaint",
    "khatam": "exhausted",
    # Tamil / Tanglish
    "பில்": "bill invoice",
    "நிலுவை": "outstanding due",
    "பில்லில்": "bill dispute",
    "தவறான": "wrong overcharged dispute",
    "கட்டணம்": "charge payment due",
    "பேக்கேஜ்": "package plan",
    "பேக்கேஜ்கள்": "package plan available",
    "திட்டம்": "plan package change",
    "திட்டத்தை": "plan package change",
    "மாற்ற": "change upgrade switch",
    "புகார்": "complaint ticket",
    "நிலை": "status track existing",
    "பதிவு": "register new log",
    "நெட்வொர்க்": "network signal",
    "சிக்னல்": "signal network outage",
    "ரோமிங்": "roaming international",
    "முகவர்": "human agent",
    "முகவருடன்": "human agent",
    "மனித": "human agent",
    "வணக்கம்": "hello greeting",
    "வாடிக்கையாளர் சேவை": "human agent customer care",
    "bill evlo": "bill how much outstanding",
    "pugaar": "complaint ticket",
    # Telugu / Tenglish
    "బిల్లు": "bill invoice",
    "బిల్లులో": "bill dispute overcharged",
    "అదనపు": "extra overcharged dispute",
    "బాకీ": "outstanding due",
    "ప్లాన్": "plan package",
    "ప్లాన్లు": "package plan available",
    "ప్యాకేజీ": "package plan",
    "ప్యాకేజీలు": "package plan available",
    "మార్చాలి": "change upgrade switch",
    "ఫిర్యాదు": "complaint ticket",
    "స్థితి": "status track existing",
    "నమోదు": "register new log",
    "నెట్‌వర్క్": "network signal",
    "సిగ్నల్": "signal network outage",
    "రోమింగ్": "roaming international",
    "ఏజెంట్": "human agent",
    "మానవ": "human agent",
    "నమస్కారం": "hello greeting",
    "bill entha": "bill how much outstanding",
    "phiryadu": "complaint ticket",
    # Kannada
    "ಬಿಲ್": "bill invoice",
    "ಬಾಕಿ": "outstanding due",
    "ಪ್ಯಾಕೇಜ್": "package plan available",
    "ದೂರು": "complaint ticket",
    "ದೂರಿನ": "complaint ticket",
    "ಸ್ಥಿತಿ": "status track existing",
    "ದಾಖಲಿಸಿ": "register new log",
    "ನೆಟ್‌ವರ್ಕ್": "network signal",
    "ರೋಮಿಂಗ್": "roaming international",
    "ಏಜೆಂಟ್": "human agent",
    "ನಮಸ್ಕಾರ": "hello greeting",
    # Bengali
    "বিল": "bill invoice",
    "বকেয়া": "outstanding due",
    "প্যাকেজ": "package plan available",
    "প্ল্যান": "plan package",
    "অভিযোগ": "complaint ticket",
    "অভিযোগের": "complaint ticket",
    "অবস্থা": "status track existing",
    "দায়ের": "register new log",
    "নেটওয়ার্ক": "network signal",
    "রোমিং": "roaming international",
    "এজেন্ট": "human agent",
    "হিউম্যান": "human agent",
    "নমস্কার": "hello greeting",
    # Spanish
    "factura": "bill invoice",
    "pendiente": "outstanding due",
    "cuánto debo": "how much outstanding bill",
    "paquete": "package plan",
    "paquetes": "package plan available",
    "planes": "package plan available",
    "cambiar": "change upgrade switch",
    "mejorar": "upgrade change plan",
    "queja": "complaint ticket",
    "estado": "status track existing",
    "registrar": "register new log",
    "reclamo": "complaint dispute",
    "red lenta": "slow network outage",
    "itinerancia": "roaming international",
    "agente": "human agent",
    "humano": "human agent",
    "reembolso": "refund dispute overcharged",
    "cobraron": "overcharged dispute",
    "sobrecargo": "overcharge dispute",
    "hola": "hello greeting",
    "esim": "esim sim",
    # French
    "facture": "bill invoice",
    "impayée": "outstanding due bill",
    "payer": "payment due bill",
    "solde": "outstanding due",
    "forfait": "package plan",
    "forfaits": "package plan available",
    "changer": "change upgrade switch",
    "plainte": "complaint ticket",
    "statut": "status track existing",
    "déposer": "register new log",
    "réclamation": "complaint dispute",
    "réseau": "network signal",
    "itinérance": "roaming international",
    "conseiller": "human agent",
    "humain": "human agent",
    "surfacturation": "overcharge dispute refund",
    "bonjour": "hello greeting",
}


def normalize_utterance(raw_text: str) -> Dict[str, object]:
    """Normalize accent/STT quirks and extract cross-lingual telecom anchor tokens."""
    cleaned = re.sub(r"\s+", " ", (raw_text or "").strip())
    normalized = cleaned
    applied_rules: List[str] = []

    for pattern, replacement in PHRASE_REPLACEMENTS:
        updated = re.sub(pattern, replacement, normalized, flags=re.IGNORECASE)
        if updated != normalized:
            applied_rules.append(f"{pattern} -> {replacement}")
            normalized = updated

    lowered = normalized.lower()
    matched_hints: List[str] = []
    for token, gloss in SEMANTIC_HINTS.items():
        if token.lower() in lowered:
            matched_hints.append(gloss)

    # Deduplicate hints while preserving order
    unique_hints = list(dict.fromkeys(matched_hints))
    augmented_text = f"{normalized} {' '.join(unique_hints)}".strip() if unique_hints else normalized

    return {
        "raw_text": cleaned,
        "normalized_text": normalized,
        "semantic_hints": unique_hints,
        "augmented_text": augmented_text,
        "applied_rules": applied_rules,
    }
