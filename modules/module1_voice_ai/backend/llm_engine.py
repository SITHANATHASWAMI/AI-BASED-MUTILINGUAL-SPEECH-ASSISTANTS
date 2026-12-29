"""Module 5: LLM-based conversational response generator with grounded multilingual fallback."""

from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from modules.module1_voice_ai.backend.config.settings import SUPPORTED_LANGUAGES, settings, write_module_output
from modules.module2_database_auth.backend.repository import repo
from modules.module1_voice_ai.backend.native_templates import render_native_reply
from modules.module1_voice_ai.backend.prompts import build_rag_prompt
from modules.module1_voice_ai.backend.translator import translate_text


class ResponseGeneratorService:
    """Generates natural spoken-ready telecom replies in the customer's detected language."""

    def _generate_grounded_english(
        self,
        intent: str,
        raw_text: str,
        entities: Dict[str, Any],
        account_ctx: Dict[str, Any],
        rag_docs: List[Dict[str, Any]],
        handover_info: Dict[str, Any],
        customer_id: int,
        user_name: Optional[str] = None,
        pre_created_complaint: Optional[Dict[str, Any]] = None,
    ) -> str:
        customer = account_ctx.get("customer", {})
        resolved_name = (user_name or customer.get("full_name") or "Valued Customer").strip()
        name = resolved_name.split()[0]
        bills = account_ctx.get("bills", [])
        complaints = account_ctx.get("complaints", [])
        sub = account_ctx.get("subscription")

        if handover_info.get("triggered"):
            ticket_code = handover_info.get("ticket_code", "ESC-PENDING")
            queue = handover_info.get("queue_name", "Customer Care")
            return (
                f"I understand this needs personal attention, {name}. "
                f"I have created priority handover ticket {ticket_code} and routed your conversation "
                f"to our {queue} team. A live specialist will join you shortly with your full transcript."
            )

        if intent == "greeting":
            plan_part = ""
            if sub and sub.get("package"):
                plan_part = f" I see your {sub['package']['name']} plan is active."
            return (
                f"Hello {name}! Welcome to VoxTel Voice Care.{plan_part} "
                "You can ask me about your outstanding bills, available 5G or broadband packages, "
                "roaming packs, or any complaint status in your preferred language."
            )

        if intent == "bill_inquiry":
            unpaid = [b for b in bills if b["status"] in {"unpaid", "overdue"}]
            if unpaid:
                b = unpaid[0]
                balance = float(b["amount_due"]) - float(b["amount_paid"])
                status_word = "overdue" if b["status"] == "overdue" else "outstanding"
                return (
                    f"{name}, your {status_word} bill for {b['billing_period']} ({b['bill_number']}) "
                    f"is {b['currency']} {balance:.2f}, due on {b['due_date']}. "
                    "You can pay easily via UPI, card, or the VoxTel app without any convenience fee. "
                    "Would you like a breakdown or help with payment?"
                )
            if bills:
                b = bills[0]
                return (
                    f"Good news, {name}! You have no outstanding balance. "
                    f"Your latest bill {b['bill_number']} for {b['billing_period']} of "
                    f"{b['currency']} {float(b['amount_paid']):.2f} is already paid."
                )
            return f"I could not find any bills on your account yet, {name}."

        if intent == "package_inquiry":
            low_q = raw_text.lower()
            if any(w in low_q for w in ("validity", "expire", "expiry", "valid till", "renew", "वैधता", "வேலிடிட்டி")) and sub and sub.get("package"):
                pkg = sub["package"]
                remaining = max(0.0, float(pkg["data_gb"]) - float(sub["data_used_gb"]))
                return (
                    f"{name}, your active plan is {pkg['name']} ({pkg['currency']} {float(pkg['monthly_price']):.0f}). "
                    f"It has a {pkg['validity_days']}-day validity cycle and renews on {sub['renewal_date']}. "
                    f"You have {remaining:.1f} GB of {float(pkg['data_gb']):.0f} GB remaining."
                )
            pkgs = repo.list_packages()
            top = pkgs[:4]
            summary = "; ".join(
                f"{p['name']} at {p['currency']} {float(p['monthly_price']):.0f} ({float(p['data_gb']):.0f} GB, {p['validity_days']}d validity)"
                for p in top
            )
            current = (
                f" Your current active plan is {sub['package']['name']} (renews {sub['renewal_date']})."
                if sub and sub.get("package")
                else ""
            )
            return (
                f"Here are our popular VoxTel packages: {summary}.{current} "
                "Would you like details on a specific plan or help upgrading?"
            )

        if intent == "package_change":
            mention = entities.get("package_mention") or "your chosen VoxTel plan"
            return (
                f"I would be happy to help you switch to {mention}, {name}. "
                "Postpaid upgrades activate the next day with pro-rated billing, and up to 200 GB rollover data stays safe. "
                "Please confirm if you want me to connect a specialist to finalize the change."
            )

        if intent == "complaint_status":
            target_ticket = entities.get("ticket_number")
            match = None
            if target_ticket:
                match = next((c for c in complaints if c["ticket_number"].upper() == target_ticket), None)
            if not match and complaints:
                match = complaints[0]
            if match:
                note = match.get("resolution_note") or "Our team is actively working on it."
                return (
                    f"{name}, your complaint {match['ticket_number']} regarding '{match['subject']}' "
                    f"is currently {match['status'].replace('_', ' ')}, assigned to {match['assigned_team']}. "
                    f"Latest update: {note}"
                )
            return f"You currently have no active complaints on your account, {name}. Let me know if you want to report an issue."

        if intent == "complaint_register":
            category = "Network"
            low = raw_text.lower()
            if "bill" in low or "charge" in low:
                category = "Billing"
            elif "fiber" in low or "wifi" in low or "broadband" in low or "latency" in low:
                category = "Broadband"
            elif "roam" in low or "otp" in low:
                category = "Roaming"
            created = pre_created_complaint or repo.create_complaint(
                customer_id=customer_id,
                category=category,
                subject=raw_text[:110],
                description=f"Registered via VoxTel voice assistant: {raw_text}",
                priority="high" if category in {"Network", "Broadband"} else "medium",
            )
            troubleshoot = ""
            if category in {"Network", "Broadband"}:
                troubleshoot = (
                    " Quick troubleshooting steps: 1) Toggle Airplane Mode ON for 15 seconds then OFF, "
                    "2) Check mobile data/5G setting and APN 'voxtel.net' (or reboot your Wi-Fi router for 30s)."
                )
            return (
                f"I have registered a new {category} complaint for you, {name}. "
                f"Your ticket number is {created['ticket_number']}, assigned to {created['assigned_team']} (24-hour SLA).{troubleshoot}"
            )

        if intent == "roaming_info":
            return (
                f"{name}, our Global Roam 10D pack costs INR 1499 and gives you 10 GB high-speed data "
                "plus 250 roaming minutes across 110+ countries including the USA, UK, EU, UAE, and Singapore. "
                "Activate it at least 2 hours before departure and keep Data Roaming turned on."
            )

        if rag_docs and rag_docs[0]["score"] >= 0.12:
            top = rag_docs[0]
            return f"Based on our {top['title']}: {top['content']}"

        return (
            f"I want to make sure I answer that accurately, {name}. "
            "Could you clarify if your question is about a bill, a service package, roaming, or a complaint? "
            "I can also connect you directly to a human agent anytime."
        )

    def generate(
        self,
        trace_id: str,
        raw_text: str,
        language_code: str,
        intent: str,
        entities: Dict[str, Any],
        rag_result: Dict[str, Any],
        handover_info: Dict[str, Any],
        customer_id: int,
        history_snippet: str = "",
        user_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        start = time.perf_counter()
        from modules.module1_voice_ai.backend.world_languages import world_languages

        lang_meta = SUPPORTED_LANGUAGES.get(language_code)
        if lang_meta:
            target_lang_name = lang_meta["name"]
        else:
            wl = world_languages.find_by_code(language_code)
            target_lang_name = wl["name"] if wl else language_code
        rag_docs = rag_result.get("documents", [])
        account_facts = list(rag_result.get("account_facts", []))
        account_ctx = rag_result.get("account_context_raw", {})

        # Actually create a new complaint ticket BEFORE calling LLM when user explicitly registers a complaint
        created_complaint: Optional[Dict[str, Any]] = None
        if intent == "complaint_register" and any(
            k in raw_text.lower()
            for k in (
                "register", "log a ticket", "file a complaint", "new complaint",
                "raise a complaint", "create a ticket", "दर्ज", "பதிவு", "నమోదు",
                "ದಾಖಲಿಸಿ", "দায়ের", "registrar", "déposer",
            )
        ):
            category = "Network"
            low_raw = raw_text.lower()
            if "bill" in low_raw or "charge" in low_raw:
                category = "Billing"
            elif "fiber" in low_raw or "wifi" in low_raw or "broadband" in low_raw or "latency" in low_raw:
                category = "Broadband"
            elif "roam" in low_raw or "otp" in low_raw:
                category = "Roaming"
            created_complaint = repo.create_complaint(
                customer_id=customer_id,
                category=category,
                subject=raw_text[:110],
                description=f"Registered via VoxTel voice assistant: {raw_text}",
                priority="high" if category in {"Network", "Broadband"} else "medium",
            )
            entities["ticket_number"] = created_complaint["ticket_number"]
            account_facts.append(
                f"NEW COMPLAINT JUST CREATED: ticket_number={created_complaint['ticket_number']}, "
                f"category={created_complaint['category']}, assigned_team={created_complaint['assigned_team']}, "
                f"priority={created_complaint['priority']}, SLA=24 hours. Quote this NEW ticket number clearly."
            )

        prompts = build_rag_prompt(
            user_query=raw_text,
            target_language_name=target_lang_name,
            intent=intent,
            rag_docs=rag_docs,
            account_facts=account_facts,
            handover_info=handover_info,
            history_snippet=history_snippet,
        )

        provider = "grounded_nlg_local"
        english_draft = ""
        final_text = ""
        translated_flag = False

        if settings.gemini_configured:
            try:
                from modules.module1_voice_ai.backend.gemini_client import generate_text

                model_name = settings.gemini_chat_model
                thinking = "minimal" if ("helium" in model_name or "gemini-4" in model_name) else None
                final_text = generate_text(
                    prompts["user_prompt"],
                    system_instruction=prompts["system_prompt"],
                    model=model_name,
                    temperature=0.35,
                    max_output_tokens=320,
                    thinking_level=thinking,
                    timeout=20.0,
                )
                if final_text:
                    english_draft = final_text
                    translated_flag = True
                    provider = f"gemini:{model_name}"
            except Exception as exc:
                provider = f"grounded_nlg_fallback (gemini:{type(exc).__name__})"

        if not final_text and settings.openai_api_key:
            try:
                from openai import OpenAI

                kwargs: Dict[str, Any] = {"api_key": settings.openai_api_key}
                if settings.openai_base_url:
                    kwargs["base_url"] = settings.openai_base_url
                client = OpenAI(**kwargs)
                completion = client.chat.completions.create(
                    model=settings.openai_model,
                    messages=[
                        {"role": "system", "content": prompts["system_prompt"]},
                        {"role": "user", "content": prompts["user_prompt"]},
                    ],
                    temperature=0.35,
                    max_tokens=260,
                )
                final_text = (completion.choices[0].message.content or "").strip()
                if final_text:
                    english_draft = final_text
                    translated_flag = True
                    provider = f"openai:{settings.openai_model}"
            except Exception as exc:
                provider = f"grounded_nlg_fallback ({type(exc).__name__})"

        if not final_text:
            english_draft = self._generate_grounded_english(
                intent=intent,
                raw_text=raw_text,
                entities=entities,
                account_ctx=account_ctx,
                rag_docs=rag_docs,
                handover_info=handover_info,
                customer_id=customer_id,
                user_name=user_name,
                pre_created_complaint=created_complaint,
            )
            # Use native-script grounded templates first for instant, accurate regional replies
            cust_name = ((user_name or (account_ctx.get("customer") or {}).get("full_name") or "Customer").strip()).split()[0]
            bills = account_ctx.get("bills") or []
            unpaid = [b for b in bills if b["status"] in {"unpaid", "overdue"}]
            complaints = account_ctx.get("complaints") or []
            sub = account_ctx.get("subscription") or {}
            pkgs = repo.list_packages()[:3]
            pkg_summary = ", ".join(
                f"{p['name']} ({p['currency']} {float(p['monthly_price']):.0f})" for p in pkgs
            )
            tpl_key = "handover" if handover_info.get("triggered") else intent
            if tpl_key == "bill_inquiry" and not unpaid and bills:
                tpl_key = "bill_paid"
            latest_cmp = complaints[0] if complaints else {}
            tpl_ctx = {
                "name": cust_name,
                "bill_number": unpaid[0]["bill_number"] if unpaid else (bills[0]["bill_number"] if bills else ""),
                "billing_period": unpaid[0]["billing_period"] if unpaid else "",
                "currency": unpaid[0]["currency"] if unpaid else "INR",
                "balance": f"{float(unpaid[0]['amount_due']) - float(unpaid[0]['amount_paid']):.2f}" if unpaid else "0.00",
                "due_date": unpaid[0]["due_date"] if unpaid else "",
                "ticket_number": latest_cmp.get("ticket_number", ""),
                "complaint_status": latest_cmp.get("status", "open").replace("_", " "),
                "handover_ticket": handover_info.get("ticket_code") or "HO-PENDING",
                "handover_queue": handover_info.get("queue_name") or "Customer Care",
                "plan_name": (sub.get("package") or {}).get("name", "VoxTel"),
                "pkg_summary": pkg_summary,
            }
            native_reply = render_native_reply(language_code, tpl_key, tpl_ctx)
            if native_reply:
                final_text = native_reply
                translated_flag = True
                if provider == "grounded_nlg_local":
                    provider = "grounded_native_nlg_local"
            else:
                final_text, translated_flag = translate_text(english_draft, language_code)

        elapsed_ms = int((time.perf_counter() - start) * 1000)
        result = {
            "trace_id": trace_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "provider": provider,
            "language_code": language_code,
            "language_name": target_lang_name,
            "translated_to_native": translated_flag,
            "intent": intent,
            "english_draft": english_draft,
            "response_text": final_text,
            "rag_sources": [
                {"chunk_id": d["chunk_id"], "title": d["title"], "score": d["score"]}
                for d in rag_docs
            ],
            "prompts": prompts,
            "latency_ms": elapsed_ms,
        }
        artifact_path = write_module_output(
            "module1_voice_ai",
            f"responses/resp_{trace_id}.json",
            result,
        )
        result["artifact_path"] = str(artifact_path)
        return result


response_service = ResponseGeneratorService()
