"""Multi-factor escalation engine deciding when to hand over to a human telecom agent."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List

from modules.module1_voice_ai.backend.config.settings import settings, write_module_output

FRUSTRATION_KEYWORDS = [
    "angry", "frustrated", "worst", "terrible", "useless", "scam", "fraud",
    "legal", "lawyer", "consumer court", "sue", "complaint again", "still not fixed",
    "horrible", "pathetic", "cancel my account", "disconnect my connection",
    "गुस्सा", "धोखा", "बंद कर दो", "மோசமான", "చెత్త", "estafa", "fraude", "arnaque",
]

COMPLEX_KEYWORDS = [
    "overcharge", "dispute", "refund", "duplicate deduction", "stolen phone",
    "lost sim", "sim swap", "unauthorized", "billing error", "two issues",
    "corporate plan", "bulk connection", "legal notice",
]


def evaluate_escalation(
    trace_id: str,
    raw_text: str,
    intent: str,
    intent_confidence: float,
    rag_top_score: float,
    previous_turns: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Compute a transparent escalation score and human-agent routing decision."""
    low = raw_text.lower()
    reasons: List[str] = []
    score = 0.0

    # 1. Explicit human-agent request
    if intent == "human_handover":
        score = max(score, 0.95)
        reasons.append("Customer explicitly requested a human agent")

    # 2. Billing dispute / high-risk account action
    if intent == "bill_dispute":
        score += 0.65
        reasons.append("Billing dispute requires specialist verification")

    # 3. Low intent confidence
    if intent_confidence < settings.handover_intent_threshold:
        score += 0.42
        reasons.append(f"Low intent confidence ({intent_confidence:.2f})")

    # 4. Weak RAG grounding (skip for greetings & simple complaint creation)
    if intent not in {"greeting", "complaint_register", "human_handover"} and rag_top_score < settings.handover_rag_threshold:
        score += 0.28
        reasons.append(f"Low knowledge-base match ({rag_top_score:.2f})")

    # 5. Frustration / negative sentiment signals
    if any(k in low for k in FRUSTRATION_KEYWORDS):
        score += 0.40
        reasons.append("Customer frustration or urgent risk sentiment detected")

    # 6. Complex multi-factor domain keywords
    matched_complex = [k for k in COMPLEX_KEYWORDS if k in low]
    if matched_complex and intent != "bill_dispute":
        score += 0.30
        reasons.append(f"Complex request keywords: {', '.join(matched_complex[:3])}")

    # 7. Repeated low-confidence turns in session
    prior_low = sum(
        1
        for t in previous_turns
        if t.get("role") == "user" and float(t.get("intent_confidence", 1.0)) < settings.handover_intent_threshold
    )
    if prior_low >= settings.handover_max_low_conf_turns:
        score += 0.35
        reasons.append(f"Repeated unresolved turns ({prior_low})")

    score = round(min(1.0, score), 4)
    triggered = score >= settings.handover_score_trigger

    # Route to specialist queue
    queue_name = "General Multilingual Care"
    priority = "medium"
    if intent == "bill_dispute" or "refund" in low or "overcharge" in low:
        queue_name = "Billing & Disputes Desk"
        priority = "high"
    elif "sim" in low or "stolen" in low or "fraud" in low or "legal" in low:
        queue_name = "Urgent Security & Retention"
        priority = "urgent"
    elif intent in {"complaint_register", "complaint_status"}:
        queue_name = "Technical & NOC Escalations"
        priority = "high"
    elif triggered:
        priority = "high"

    decision = {
        "trace_id": trace_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "triggered": triggered,
        "escalation_score": score,
        "threshold": settings.handover_score_trigger,
        "reasons": reasons or ["Handled confidently by AI assistant"],
        "reason_summary": "; ".join(reasons) if reasons else "No escalation required",
        "queue_name": queue_name,
        "priority": priority,
    }
    artifact_path = write_module_output(
        "module3_emergency_handover",
        f"escalation_decisions/esc_{trace_id}.json",
        decision,
    )
    decision["artifact_path"] = str(artifact_path)
    return decision
