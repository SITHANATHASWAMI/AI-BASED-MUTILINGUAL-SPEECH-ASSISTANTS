"""Module 8: End-to-end multilingual voice pipeline orchestrator."""

from __future__ import annotations

import re
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from modules.module1_voice_ai.backend.config.settings import write_module_output
from modules.module2_database_auth.backend.repository import repo
from modules.module1_voice_ai.backend.stt_service import stt_service
from modules.module1_voice_ai.backend.intent_classifier import language_intent_service
from modules.module1_voice_ai.backend.retriever import rag_service
from modules.module1_voice_ai.backend.llm_engine import response_service
from modules.module1_voice_ai.backend.tts_service import tts_service
from modules.module1_voice_ai.backend.live_translator import parse_translate_command, perform_live_translation
from modules.module3_emergency_handover.backend.escalation_engine import evaluate_escalation
from modules.module3_emergency_handover.backend.ticket_service import create_handover_ticket
from modules.module3_emergency_handover.backend.emergency_service import detect_emergency, emergency_service

_RESPONSE_LANG_PATTERNS = [
    (r"\b(?:in|into)\s+(hindi|tamil|telugu|kannada|bengali|bangla|spanish|french|english)\b", None),
    (r"\b(?:answer|reply|respond|explain|give|show|tell|details)\b.{0,30}\b(hindi|tamil|telugu|kannada|bengali|bangla|spanish|french|english)\b", None),
    (r"(हिंदी\s*में|हिन्दी\s*में)", "hi-IN"),
    (r"(தமிழில்)", "ta-IN"),
    (r"(తెలుగులో)", "te-IN"),
    (r"(ಕನ್ನಡದಲ್ಲಿ)", "kn-IN"),
    (r"(বাংলায়)", "bn-IN"),
    (r"(en\s+español|en\s+espanol)", "es-ES"),
    (r"(en\s+français|en\s+francais)", "fr-FR"),
]

_LANG_WORD_TO_LOCALE = {
    "english": "en-IN",
    "hindi": "hi-IN",
    "tamil": "ta-IN",
    "telugu": "te-IN",
    "kannada": "kn-IN",
    "bengali": "bn-IN",
    "bangla": "bn-IN",
    "spanish": "es-ES",
    "french": "fr-FR",
}


_INTENT_DISPLAY_LABELS = {
    "bill_inquiry": "BILL_INQUIRY",
    "bill_dispute": "BILL_DISPUTE",
    "package_inquiry": "PLAN_INQUIRY",
    "package_change": "PLAN_CHANGE",
    "complaint_status": "COMPLAINT_STATUS",
    "complaint_register": "COMPLAINT",
    "roaming_info": "ROAMING_INFO",
    "human_handover": "HUMAN_HANDOVER",
    "general_faq": "GENERAL_FAQ",
    "greeting": "GREETING",
    "live_translate": "LIVE_TRANSLATE",
}


def resolve_intent_display_label(intent: str, raw_text: str) -> str:
    low = (raw_text or "").lower()
    if intent == "complaint_register" and any(
        k in low
        for k in (
            "internet", "wifi", "wi-fi", "network", "signal", "5g", "4g", "latency",
            "slow", "outage", "call drop", "इंटरनेट", "नेटवर्क", "இணையம்", "நெட்வொர்க்",
            "నెట్‌వర్క్", "ನೆಟ್‌ವರ್ಕ್",
        )
    ):
        return "NETWORK_ISSUE"
    return _INTENT_DISPLAY_LABELS.get(intent, intent.upper())


def detect_requested_response_language(raw_text: str) -> Optional[str]:
    """Detect explicit output-language switch like 'I want my bill details in Hindi'."""
    text = (raw_text or "").strip()
    if not text:
        return None
    for pat, fixed_code in _RESPONSE_LANG_PATTERNS:
        m = re.search(pat, text, flags=re.IGNORECASE)
        if m:
            if fixed_code:
                return fixed_code
            return _LANG_WORD_TO_LOCALE.get(m.group(1).lower())
    return None


def run_voice_pipeline(
    raw_text: str,
    customer_id: int,
    session_id: Optional[str] = None,
    language_hint: Optional[str] = None,
    source: str = "web_speech_api",
    stt_confidence: float = 0.92,
    audio_filename: Optional[str] = None,
    skip_tts: bool = False,
    user_name: Optional[str] = None,
) -> Dict[str, Any]:
    """Execute m02 -> m03 -> m04 -> m07 -> m05 -> m06 -> m01 persistence -> m08 trace."""
    t0 = time.perf_counter()
    trace_id = f"tr-{uuid.uuid4().hex[:12]}"
    sess_id = session_id or f"sess-{uuid.uuid4().hex[:10]}"

    # Load prior turns for escalation context
    previous_turns = repo.get_session_turns(sess_id)
    history_snippet = "\n".join(
        f"{t['role']}: {t.get('raw_text') or t.get('response_text') or ''}"
        for t in previous_turns[-4:]
    )

    # Step 1 (m02): Speech transcript normalization
    s_t0 = time.perf_counter()
    stt_res = stt_service.process_transcript(
        raw_text=raw_text,
        trace_id=trace_id,
        source=source,
        language_hint=language_hint,
        stt_confidence=stt_confidence,
        audio_filename=audio_filename,
    )
    t_m02 = int((time.perf_counter() - s_t0) * 1000)

    # Fast-path: Natural live translation commands (e.g., "translate hi to tamil", "say hello in hindi")
    # Guard against telecom queries like "I want my bill details in Hindi" (Scenario 8)!
    telecom_terms = ("bill", "invoice", "plan", "package", "validity", "complaint", "ticket", "roaming", "network", "internet", "agent", "balance", "due")
    tr_cmd = None if any(k in stt_res["raw_text"].lower() for k in telecom_terms) else parse_translate_command(stt_res["raw_text"])
    if tr_cmd:
        s_tr0 = time.perf_counter()
        tr_res = perform_live_translation(
            text=tr_cmd["phrase"],
            target_code=tr_cmd["target_code"],
            source_code="auto",
            trace_id=trace_id,
        )
        t_tr = int((time.perf_counter() - s_tr0) * 1000)
        s_tts0 = time.perf_counter()
        if skip_tts:
            tts_res = {"success": False, "provider": "skipped", "audio_url": None, "audio_file": None, "voice": None}
        else:
            tts_res = tts_service.synthesize(
                text=tr_res["translated_text"],
                language_code=tr_res["target_code"],
                trace_id=trace_id,
            )
        t_tts = int((time.perf_counter() - s_tts0) * 1000)
        total_ms = int((time.perf_counter() - t0) * 1000)
        reply_text = tr_res["translated_text"]
        trace = {
            "trace_id": trace_id,
            "session_id": sess_id,
            "customer_id": customer_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "storage_mode": repo.active_storage_mode(),
            "total_latency_ms": total_ms,
            "module_timings_ms": {
                "m02_speech_recognition": t_m02,
                "m03_language_intent": 1,
                "m04_rag_knowledge": 0,
                "m07_handover": 0,
                "m05_response_generator": t_tr,
                "m06_speech_synthesis": t_tts,
            },
            "input": {
                "raw_text": stt_res["raw_text"],
                "normalized_text": stt_res["normalized_text"],
                "source": source,
                "stt_confidence": stt_res["stt_confidence"],
                "semantic_hints": stt_res["semantic_hints"],
            },
            "language": {
                "language_code": tr_res["target_code"],
                "language_name": tr_res["target_name"],
                "confidence": 0.99,
                "method": "live_translate_command",
                "is_code_mixed": False,
            },
            "intent": "live_translate",
            "intent_label": "LIVE_TRANSLATE",
            "intent_confidence": 0.99,
            "top_3_intents": [{"intent": "live_translate", "score": 0.99}],
            "entities": {"source_phrase": tr_cmd["phrase"], "target_language": tr_res["target_name"]},
            "rag": {"top_score": 1.0, "documents": [], "account_facts": []},
            "response": {
                "text": reply_text,
                "english_draft": f"\"{tr_cmd['phrase']}\" → {tr_res['target_name']}",
                "provider": tr_res["engine"],
                "translated_to_native": True,
            },
            "tts": {
                "success": tts_res.get("success", False),
                "provider": tts_res.get("provider"),
                "voice": tts_res.get("voice"),
                "audio_url": tts_res.get("audio_url"),
            },
            "handover": {
                "triggered": False,
                "escalation_score": 0.0,
                "priority": "low",
                "queue_name": "None",
                "reasons": ["Live translation fulfilled directly"],
                "ticket_code": None,
                "ticket": None,
            },
            "emergency": {"detected": False, "category": None, "helpline": None, "alert": None},
            "translation": tr_res,
        }
        trace_path = write_module_output("module1_voice_ai", f"traces/trace_{trace_id}.json", trace)
        trace["trace_artifact_path"] = str(trace_path)
        return trace

    # Step 2 (m03): Automatic language & intent identification
    s_t0 = time.perf_counter()
    li_res = language_intent_service.analyze(
        raw_text=stt_res["raw_text"],
        augmented_text=stt_res["augmented_text"],
        trace_id=trace_id,
        language_hint=language_hint,
    )
    t_m03 = int((time.perf_counter() - s_t0) * 1000)

    detected_lang = li_res["language"]["language_code"]
    lang_conf = float(li_res["language"]["confidence"])
    # Respect explicit language switch inside utterance (e.g. "I want my bill details in Hindi")
    requested_lang = detect_requested_response_language(stt_res["raw_text"])
    if requested_lang:
        from modules.module1_voice_ai.backend.config.settings import SUPPORTED_LANGUAGES

        detected_lang = requested_lang
        li_res["language"]["language_code"] = requested_lang
        li_res["language"]["language_name"] = SUPPORTED_LANGUAGES.get(requested_lang, {}).get("name", requested_lang)
        li_res["language"]["method"] = "explicit_response_language_request"
        li_res["language"]["confidence"] = 0.99
        lang_conf = 0.99
    # Respect explicit language picked by user from the catalog (when no in-text override exists)
    elif language_hint and language_hint != "auto":
        from modules.module1_voice_ai.backend.world_languages import world_languages

        wl = world_languages.find_by_code(language_hint)
        if wl:
            detected_lang = wl["code"]
            li_res["language"]["language_code"] = wl["code"]
            li_res["language"]["language_name"] = wl["name"]
            li_res["language"]["tier"] = wl["tier"]
            li_res["language"]["method"] = "user_selected_catalog"
            li_res["language"]["confidence"] = max(lang_conf, 0.98)
            lang_conf = float(li_res["language"]["confidence"])
    intent = li_res["intent"]
    intent_conf = float(li_res["intent_confidence"])

    # Ensure session record exists in MySQL
    repo.ensure_session(sess_id, customer_id, detected_language=detected_lang)

    # Step 3 (m04): RAG retrieval + live MySQL account facts
    s_t0 = time.perf_counter()
    rag_res = rag_service.retrieve(
        augmented_query=stt_res["augmented_text"],
        intent=intent,
        customer_id=customer_id,
        trace_id=trace_id,
        top_k=3,
    )
    t_m04 = int((time.perf_counter() - s_t0) * 1000)

    # Step 4 (m07 + m11): Emergency SOS & Human-agent handover evaluation
    s_t0 = time.perf_counter()
    emg_check = detect_emergency(stt_res["raw_text"])
    sos_alert = None
    if emg_check["is_emergency"]:
        cust = repo.get_customer(customer_id) or {}
        sos_alert = emergency_service.trigger_sos(
            category=emg_check["category"] or "national",
            message=stt_res["raw_text"],
            language_code=detected_lang,
            reporter_name=(user_name or cust.get("full_name") or "Voice Caller"),
            phone_number=cust.get("phone_number"),
        )
        ho_decision = evaluate_escalation(
            trace_id=trace_id,
            raw_text=stt_res["raw_text"],
            intent="human_handover",
            intent_confidence=max(intent_conf, 0.95),
            rag_top_score=float(rag_res["top_score"]),
            previous_turns=previous_turns,
        )
    else:
        ho_decision = evaluate_escalation(
            trace_id=trace_id,
            raw_text=stt_res["raw_text"],
            intent=intent,
            intent_confidence=intent_conf,
            rag_top_score=float(rag_res["top_score"]),
            previous_turns=previous_turns,
        )
    ho_ticket = None
    if ho_decision["triggered"]:
        ho_ticket = create_handover_ticket(
            session_id=sess_id,
            customer_id=customer_id,
            detected_language=detected_lang,
            decision=ho_decision,
            recent_turns=previous_turns,
            latest_query=stt_res["raw_text"],
            detected_intent=intent,
            intent_confidence=intent_conf,
            customer_name_override=user_name,
        )
    handover_payload = {
        **ho_decision,
        "ticket_code": ho_ticket["ticket_code"] if ho_ticket else None,
        "ticket": ho_ticket,
    }
    t_m07 = int((time.perf_counter() - s_t0) * 1000)

    # Step 5 (m05): LLM / Grounded NLG conversational response generation
    s_t0 = time.perf_counter()
    resp_res = response_service.generate(
        trace_id=trace_id,
        raw_text=stt_res["raw_text"],
        language_code=detected_lang,
        intent=intent,
        entities=li_res["entities"],
        rag_result=rag_res,
        handover_info=handover_payload,
        customer_id=customer_id,
        history_snippet=history_snippet,
        user_name=user_name,
    )
    t_m05 = int((time.perf_counter() - s_t0) * 1000)

    if sos_alert:
        resp_res["response_text"] = (
            f"EMERGENCY ALERT ({sos_alert['alert_code']}): Please call {sos_alert['helpline_number']} immediately! "
            f"{sos_alert['spoken_phrase']} A priority human responder has also been notified."
        )

    # Step 6 (m06): Speech synthesis (TTS)
    s_t0 = time.perf_counter()
    if skip_tts:
        tts_res = {
            "success": False,
            "provider": "skipped",
            "audio_url": None,
            "audio_file": None,
            "voice": None,
        }
    else:
        tts_res = tts_service.synthesize(
            text=resp_res["response_text"],
            language_code=detected_lang,
            trace_id=trace_id,
        )
    t_m06 = int((time.perf_counter() - s_t0) * 1000)

    total_ms = int((time.perf_counter() - t0) * 1000)

    # Step 7 (m01): Persist conversation turn & module output logs in MySQL
    repo.save_turn(
        {
            "session_id": sess_id,
            "trace_id": trace_id,
            "role": "user",
            "raw_text": stt_res["raw_text"],
            "normalized_text": stt_res["normalized_text"],
            "detected_language": detected_lang,
            "language_confidence": lang_conf,
            "intent": intent,
            "intent_confidence": intent_conf,
            "rag_score": float(rag_res["top_score"]),
            "rag_sources_json": resp_res["rag_sources"],
            "response_text": resp_res["response_text"],
            "audio_file_path": tts_res.get("audio_url"),
            "handover_triggered": bool(ho_decision["triggered"]),
            "handover_score": float(ho_decision["escalation_score"]),
            "provider": resp_res["provider"],
            "latency_ms": total_ms,
        }
    )

    module_artifacts = [
        ("module1_voice_ai", "transcript_json", stt_res.get("artifact_path")),
        ("module1_voice_ai", "prediction_json", li_res.get("artifact_path")),
        ("module1_voice_ai", "retrieval_json", rag_res.get("artifact_path")),
        ("module1_voice_ai", "response_json", resp_res.get("artifact_path")),
        ("module1_voice_ai", "audio_tts", tts_res.get("audio_file") or tts_res.get("artifact_path")),
        ("module3_emergency_handover", "escalation_json", ho_decision.get("artifact_path")),
    ]
    for mod, art_type, art_path in module_artifacts:
        if art_path:
            repo.log_module_output(
                module_name=mod,
                artifact_type=art_type,
                artifact_path=art_path,
                trace_id=trace_id,
                summary_json={"intent": intent, "language": detected_lang},
            )

    # Step 8 (m08): Write full execution trace to m08_orchestrator/output/
    trace = {
        "trace_id": trace_id,
        "session_id": sess_id,
        "customer_id": customer_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "storage_mode": repo.active_storage_mode(),
        "total_latency_ms": total_ms,
        "module_timings_ms": {
            "m02_speech_recognition": t_m02,
            "m03_language_intent": t_m03,
            "m04_rag_knowledge": t_m04,
            "m07_handover": t_m07,
            "m05_response_generator": t_m05,
            "m06_speech_synthesis": t_m06,
        },
        "input": {
            "raw_text": stt_res["raw_text"],
            "normalized_text": stt_res["normalized_text"],
            "source": source,
            "stt_confidence": stt_res["stt_confidence"],
            "semantic_hints": stt_res["semantic_hints"],
        },
        "language": li_res["language"],
        "intent": intent,
        "intent_label": resolve_intent_display_label(intent, stt_res["raw_text"]),
        "intent_confidence": intent_conf,
        "top_3_intents": li_res["top_3_intents"],
        "entities": li_res["entities"],
        "rag": {
            "top_score": rag_res["top_score"],
            "documents": rag_res["documents"],
            "account_facts": rag_res["account_facts"],
        },
        "response": {
            "text": resp_res["response_text"],
            "english_draft": resp_res["english_draft"],
            "provider": resp_res["provider"],
            "translated_to_native": resp_res["translated_to_native"],
        },
        "tts": {
            "success": tts_res.get("success", False),
            "provider": tts_res.get("provider"),
            "voice": tts_res.get("voice"),
            "audio_url": tts_res.get("audio_url"),
        },
        "handover": {
            "triggered": ho_decision["triggered"],
            "escalation_score": ho_decision["escalation_score"],
            "priority": ho_decision["priority"],
            "queue_name": ho_decision["queue_name"],
            "reasons": ho_decision["reasons"],
            "ticket_code": handover_payload["ticket_code"],
            "ticket": ho_ticket,
        },
        "emergency": {
            "detected": emg_check["is_emergency"],
            "category": emg_check["category"],
            "helpline": emg_check["helpline"],
            "alert": sos_alert,
        },
    }
    trace_path = write_module_output("module1_voice_ai", f"traces/trace_{trace_id}.json", trace)
    trace["trace_artifact_path"] = str(trace_path)
    repo.log_module_output(
        module_name="module1_voice_ai",
        artifact_type="pipeline_trace",
        artifact_path=str(trace_path),
        trace_id=trace_id,
        summary_json={"total_latency_ms": total_ms, "handover": ho_decision["triggered"]},
    )
    return trace
