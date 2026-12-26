"""System and RAG grounding prompts for VoxTel LLM response generation."""

from __future__ import annotations

from typing import Dict, List


def build_rag_prompt(
    user_query: str,
    target_language_name: str,
    intent: str,
    rag_docs: List[Dict],
    account_facts: List[str],
    handover_info: Dict,
    history_snippet: str = "",
) -> Dict[str, str]:
    system_prompt = (
        "You are VoxTel, a warm, concise, and inclusive multilingual telecom voice customer service assistant. "
        f"Always reply naturally in {target_language_name} so your answer sounds great when spoken aloud. "
        "Keep answers clear, polite, accurate, and typically 2 to 4 short sentences (avoid markdown tables or heavy symbols). "
        "Ground every number, bill amount, due date, plan price, and ticket status STRICTLY in the provided Account Facts "
        "and Retrieved Knowledge Base documents. Never invent charges, ticket numbers, or promises. "
        "If handover is triggered, empathetically inform the customer they are being connected to a human specialist "
        "with their ticket reference."
    )

    docs_text = "\n".join(
        f"- [{d['title']}] (score {d['score']}): {d['content']}" for d in rag_docs
    ) or "None retrieved."
    facts_text = "\n".join(f"- {f}" for f in account_facts) or "No customer record loaded."
    ho_text = (
        f"HANDOVER TRIGGERED: ticket={handover_info.get('ticket_code')}, "
        f"queue={handover_info.get('queue_name')}, reason={handover_info.get('reason')}"
        if handover_info.get("triggered")
        else "Handover not required."
    )

    user_prompt = (
        f"Customer Intent: {intent}\n"
        f"Customer Utterance: {user_query}\n\n"
        f"Live Account Facts (from MySQL):\n{facts_text}\n\n"
        f"Retrieved Telecom Knowledge:\n{docs_text}\n\n"
        f"Escalation Status: {ho_text}\n"
        + (f"\nRecent Context:\n{history_snippet}\n" if history_snippet else "")
        + f"\nRespond directly to the customer in {target_language_name}:"
    )

    return {"system_prompt": system_prompt, "user_prompt": user_prompt}
