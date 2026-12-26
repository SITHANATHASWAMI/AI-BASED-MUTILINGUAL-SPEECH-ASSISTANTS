"""Ticket creation and management for escalated human-agent handover requests."""

from __future__ import annotations

import random
from typing import Any, Dict, List

from config.settings import write_module_output
from modules.module2_database_auth.repository import repo


def create_handover_ticket(
    session_id: str,
    customer_id: int,
    detected_language: str,
    decision: Dict[str, Any],
    recent_turns: List[Dict[str, Any]],
    latest_query: str,
) -> Dict[str, Any]:
    """Create a handover ticket in MySQL and persist a JSON copy in m07_handover/output/."""
    ticket_code = f"HO-{random.randint(10000, 99999)}"
    transcript = [
        {
            "role": t.get("role", "user"),
            "text": t.get("raw_text") or t.get("response_text") or "",
            "intent": t.get("intent"),
            "language": t.get("detected_language"),
        }
        for t in recent_turns[-8:]
    ]
    transcript.append(
        {
            "role": "user",
            "text": latest_query,
            "language": detected_language,
        }
    )

    customer = repo.get_customer(customer_id) or {}
    summary = (
        f"Escalated {detected_language} session for {customer.get('full_name', 'Customer')} "
        f"({customer.get('account_number', 'N/A')}). Trigger: {decision['reason_summary']}. "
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
    artifact_path = write_module_output(
        "module3_emergency_handover",
        f"handover_tickets/{ticket_code}.json",
        saved,
    )
    saved["artifact_path"] = str(artifact_path)
    return saved
