"""TF-IDF + LogisticRegression multilingual intent classifier with entity extraction."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.pipeline import FeatureUnion, Pipeline

from modules.module1_voice_ai.backend.config.settings import get_module_output_dir, write_module_output
from modules.module1_voice_ai.backend.language_detector import detect_language
from modules.module1_voice_ai.backend.training_data import INTENT_TRAINING_SAMPLES

MODEL_FILENAME = "intent_model.joblib"

# High-precision keyword boosters for reliable zero-miss coverage on short/code-mixed inputs
INTENT_KEYWORDS: Dict[str, List[str]] = {
    "human_handover": [
        "human agent", "real person", "supervisor", "manager", "live agent",
        "representative", "escalate", "callback", "talk to someone",
        "agent se baat", "अधिकारी से बात", "मानव एजेंट", "மனித முகவர்",
        "మానవ ఏజెంట్", "agente humano", "conseiller humain",
    ],
    "bill_dispute": [
        "overcharge", "overcharged", "wrong charge", "duplicate", "refund",
        "dispute", "incorrect fee", "deducted twice", "extra charge",
        "ज्यादा पैसा", "sobrecargo", "reembolso", "surfacturation",
    ],
    "complaint_status": [
        "cmp-", "ticket status", "complaint status", "existing complaint",
        "track my", "update on my complaint", "shikayat ka status",
        "शिकायत का स्टेटस", "புகார் நிலை", "ఫిర్యాదు స్థితి",
    ],
    "complaint_register": [
        "register a complaint", "new complaint", "log a ticket", "outage",
        "slow internet", "internet is not working", "internet not working",
        "no internet", "wifi not working", "no signal", "network issue",
        "call drop", "signal keeps dropping", "latency",
        "शिकायत दर्ज", "complaint register", "इंटरनेट काम नहीं कर रहा",
        "नेटवर्क नहीं आ रहा", "இணையம் வேலை செய்யவில்லை", "புகார் பதிவு",
        "ఫిర్యాదు నమోదు", "నెట్‌వర్క్ పని చేయడం లేదు",
    ],
    "roaming_info": [
        "roaming", "international", "abroad", "global roam", "itinerancia",
        "itinérance", "रोमिंग", "ரோமிங்", "రోమింగ్", "ರೋಮಿಂಗ್", "রোমিং",
    ],
    "package_change": [
        "upgrade my plan", "downgrade", "switch my package", "change my plan",
        "activate the", "अपग्रेड", "plan change", "cambiar mi paquete",
        "changer de forfait",
    ],
    "package_inquiry": [
        "available package", "service package", "plans", "prepaid", "postpaid",
        "broadband", "fiber plan", "recharge pack", "validity", "expire", "expiry",
        "valid till", "renewal date", "पैकेज", "वैधता", "பேக்கேஜ்", "வேலிடிட்டி",
        "ప్యాకేజీ", "ಪ್ಯಾಕೇಜ್", "প্যাকেজ", "paquetes", "forfaits",
    ],
    "bill_inquiry": [
        "outstanding bill", "bill details", "my bill", "due date", "bill amount",
        "invoice", "how much do i owe", "pending payment", "bill summary",
        "बकाया बिल", "bill kitna", "பில்", "బిల్లు", "ಬಿಲ್", "বিল", "factura", "facture",
    ],
    "general_faq": [
        "esim", "sim replacement", "lost sim", "port my number", "mnp", "kyc", "store",
    ],
}


def extract_entities(text: str) -> Dict[str, Any]:
    """Extract structured telecom entities from user utterance."""
    entities: Dict[str, Any] = {}
    ticket = re.search(r"\b(CMP-\d{4,6})\b", text, re.IGNORECASE)
    if ticket:
        entities["ticket_number"] = ticket.group(1).upper()

    inv = re.search(r"\b(INV-\d{4}-\d{4})\b", text, re.IGNORECASE)
    if inv:
        entities["bill_number"] = inv.group(1).upper()

    amount = re.search(r"(?:INR|Rs\.?|₹|\$|€)\s*(\d+(?:\.\d{1,2})?)", text, re.IGNORECASE)
    if amount:
        entities["amount"] = float(amount.group(1))

    phone = re.search(r"\b(\+?\d{10,12})\b", text)
    if phone:
        entities["phone_number"] = phone.group(1)

    for kw, pkg_name in [
        ("starter", "VoxTel Starter 5G"),
        ("smart postpaid", "VoxTel Smart Postpaid 75"),
        ("family max", "VoxTel Family Max 5G"),
        ("global roam", "VoxTel Global Roam 10D"),
        ("airfiber", "VoxTel AirFiber 150 Mbps"),
    ]:
        if kw in text.lower():
            entities["package_mention"] = pkg_name
            break

    return entities


def _build_pipeline() -> Pipeline:
    features = FeatureUnion(
        [
            ("word", TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, lowercase=True)),
            ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True, lowercase=True)),
        ]
    )
    return Pipeline(
        [
            ("features", features),
            ("clf", LogisticRegression(C=6.0, max_iter=1000, random_state=42)),
        ]
    )


def train_intent_model() -> Dict[str, Any]:
    """Train, cross-validate, serialize model, and store metrics in m03_language_intent/output/."""
    from modules.module1_voice_ai.backend.accent_normalizer import normalize_utterance

    out_dir = get_module_output_dir("module1_voice_ai")
    # Apply cross-lingual normalization so all 8 scripts share canonical intent anchor tokens
    texts = [normalize_utterance(t)["augmented_text"] for t, _ in INTENT_TRAINING_SAMPLES]
    labels = [y for _, y in INTENT_TRAINING_SAMPLES]

    pipeline = _build_pipeline()
    cv = StratifiedKFold(n_splits=4, shuffle=True, random_state=42)
    cv_scores = cross_val_score(pipeline, texts, labels, cv=cv, scoring="accuracy")

    pipeline.fit(texts, labels)
    model_path = out_dir / MODEL_FILENAME
    joblib.dump(pipeline, model_path)

    unique_labels = sorted(set(labels))
    metrics = {
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "model_path": str(model_path),
        "samples": len(texts),
        "intents": unique_labels,
        "intent_count": len(unique_labels),
        "cv_folds": 4,
        "cv_accuracy_mean": round(float(cv_scores.mean()), 4),
        "cv_accuracy_std": round(float(cv_scores.std()), 4),
        "cv_fold_scores": [round(float(s), 4) for s in cv_scores],
    }
    write_module_output("module1_voice_ai", "evaluation_metrics.json", metrics)
    return metrics


class LanguageIntentService:
    """Performs automatic language detection, intent classification, and entity extraction."""

    def __init__(self) -> None:
        self.out_dir = get_module_output_dir("module1_voice_ai")
        self.model_path: Path = self.out_dir / MODEL_FILENAME
        self._pipeline: Optional[Pipeline] = None

    def _get_model(self) -> Pipeline:
        if self._pipeline is not None:
            return self._pipeline
        if not self.model_path.exists():
            train_intent_model()
        try:
            self._pipeline = joblib.load(self.model_path)
        except Exception:
            # Handle Python / scikit-learn version mismatch across local vs serverless builds
            train_intent_model()
            self._pipeline = joblib.load(self.model_path)
        return self._pipeline

    def analyze(
        self,
        raw_text: str,
        augmented_text: str,
        trace_id: str,
        language_hint: Optional[str] = None,
    ) -> Dict[str, Any]:
        lang_info = detect_language(raw_text, language_hint=language_hint)
        model = self._get_model()

        proba = model.predict_proba([augmented_text])[0]
        classes = list(model.classes_)
        ranked = sorted(zip(classes, proba), key=lambda x: x[1], reverse=True)
        top_intent, top_prob = ranked[0][0], float(ranked[0][1])

        # Apply transparent keyword booster when strong domain trigger matches
        lowered = augmented_text.lower()
        boosted_from: Optional[str] = None
        for intent_key, phrases in INTENT_KEYWORDS.items():
            if any(p in lowered for p in phrases):
                # Prefer more specific intents (handover, dispute, complaint_status) first
                if intent_key != top_intent or top_prob < 0.72:
                    boosted_from = top_intent
                    top_intent = intent_key
                    top_prob = max(top_prob, 0.78 if intent_key != "bill_inquiry" else 0.74)
                break

        # Detect greetings / general help cleanly on very short inputs
        if len(raw_text.strip().split()) <= 4 and any(
            g in raw_text.lower()
            for g in [
                "hello", "hi", "hey", "namaste", "नमस्ते", "வணக்கம்",
                "నమస్కారం", "hola", "bonjour", "ನಮಸ್ಕಾರ", "নমস্কার",
                "உதவி வேண்டும்", "मुझे मदद चाहिए", "i need help",
            ]
        ):
            top_intent = "greeting"
            top_prob = max(top_prob, 0.92)

        entities = extract_entities(raw_text)
        result = {
            "trace_id": trace_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "language": lang_info,
            "intent": top_intent,
            "intent_confidence": round(min(0.99, top_prob), 4),
            "boosted_from_ml": boosted_from,
            "top_3_intents": [
                {"intent": lbl, "score": round(float(sc), 4)} for lbl, sc in ranked[:3]
            ],
            "entities": entities,
        }
        artifact_path = write_module_output(
            "module1_voice_ai",
            f"predictions/intent_{trace_id}.json",
            result,
        )
        result["artifact_path"] = str(artifact_path)
        return result


language_intent_service = LanguageIntentService()
