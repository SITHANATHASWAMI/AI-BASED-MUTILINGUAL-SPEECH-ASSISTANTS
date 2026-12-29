"""Ticket creation and management for escalated human-agent handover requests."""

from __future__ import annotations

import random
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from modules.module1_voice_ai.backend.config.settings import write_module_output
from modules.module2_database_auth.backend.repository import repo

# Track live agent availability status (in-memory for demo/serverless simplicity)
_AGENT_STATUS: Dict[str, Any] = {
    "status": "available",  # available | busy | offline
    "agent_name": "Agent Meera (Multilingual Desk)",
    "languages": ["en-IN", "hi-IN", "ta-IN", "te-IN", "kn-IN", "bn-IN", "es-ES", "fr-FR"],
    "updated_at": datetime.now(timezone.utc).isoformat(),
}


def get_agent_availability() -> Dict[str, Any]:
    return dict(_AGENT_STATUS)


def set_agent_availability(status: str, agent_name: Optional[str] = None) -> Dict[str, Any]:
    _AGENT_STATUS["status"] = status
    if agent_name and agent_name.strip():
        _AGENT_STATUS["agent_name"] = agent_name.strip()
    _AGENT_STATUS["updated_at"] = datetime.now(timezone.utc).isoformat()
    return dict(_AGENT_STATUS)


def enrich_ticket_metadata(ticket: Dict[str, Any]) -> Dict[str, Any]:
    """Attach customer name/phone, intent, and reasons cleanly for UI display."""
    out = dict(ticket)
    cust = repo.get_customer(int(out.get("customer_id") or 1)) or {}
    meta_entry = None
    for item in (out.get("transcript_json") or []):
        if isinstance(item, dict) and item.get("role") == "system_meta":
            meta_entry = item
            break
    out["customer_name"] = (meta_entry or {}).get("customer_name") or cust.get("full_name", "Customer")
    out["customer_phone"] = (meta_entry or {}).get("customer_phone") or cust.get("phone_number", "N/A")
    out["account_number"] = cust.get("account_number", "N/A")
    out["detected_intent"] = (meta_entry or {}).get("detected_intent", "general")
    out["intent_confidence"] = (meta_entry or {}).get("intent_confidence", 0.0)
    out["agent_messages"] = [
        m for m in (out.get("transcript_json") or []) if isinstance(m, dict) and m.get("role") == "agent"
    ]
    return out


def create_handover_ticket(
    session_id: str,
    customer_id: int,
    detected_language: str,
    decision: Dict[str, Any],
    recent_turns: List[Dict[str, Any]],
    latest_query: str,
    detected_intent: str = "human_handover",
    intent_confidence: float = 0.0,
    customer_name_override: Optional[str] = None,
) -> Dict[str, Any]:
    """Create a handover ticket in MySQL/demo store and persist a JSON copy in output/."""
    ticket_code = f"HO-{random.randint(10000, 99999)}"
    customer = repo.get_customer(customer_id) or {}
    cust_name = (customer_name_override or customer.get("full_name") or "Customer").strip()
    cust_phone = customer.get("phone_number") or "N/A"

    transcript: List[Dict[str, Any]] = [
        {
            "role": "system_meta",
            "text": f"Customer: {cust_name} ({cust_phone}) · Intent: {detected_intent} ({round(intent_confidence * 100)}%)",
            "customer_name": cust_name,
            "customer_phone": cust_phone,
            "detected_intent": detected_intent,
            "intent_confidence": round(float(intent_confidence), 4),
            "reason": decision.get("reason_summary", ""),
        }
    ]
    for t in recent_turns[-8:]:
        transcript.append(
            {
                "role": t.get("role", "user"),
                "text": t.get("raw_text") or t.get("response_text") or "",
                "intent": t.get("intent"),
                "language": t.get("detected_language"),
            }
        )
    transcript.append(
        {
            "role": "user",
            "text": latest_query,
            "intent": detected_intent,
            "language": detected_language,
        }
    )

    summary = (
        f"Escalated {detected_language} session for {cust_name} ({cust_phone}, "
        f"Acct {customer.get('account_number', 'N/A')}). Trigger: {decision['reason_summary']}. "
        f"Latest query: \"{latest_query[:220]}\""
    )

    payload = {
        "ticket_code": ticket_code,
        "session_id": session_id,
        "customer_id": customer_id,
        "reason": decision["reason_summary"][:255],
        "escalation_score": decision["escalation_score"],
        "priority": decision["priority"],
        "queue_name": decision["queue_name"],
        "detected_language": detected_language,
        "conversation_summary": summary,
        "transcript_json": transcript,
        "status": "pending",
        "assigned_agent": None,
        "agent_note": None,
    }
    saved = repo.create_handover_ticket(payload)
    enriched = enrich_ticket_metadata(saved)
    artifact_path = write_module_output(
        "module3_emergency_handover",
        f"handover_tickets/{ticket_code}.json",
        enriched,
    )
    enriched["artifact_path"] = str(artifact_path)
    return enriched
