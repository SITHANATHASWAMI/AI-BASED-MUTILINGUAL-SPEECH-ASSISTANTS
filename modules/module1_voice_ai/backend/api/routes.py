"""FastAPI REST routes for VoxTel Multilingual Telecom Speech Assistant."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, File, Form, Header, HTTPException, Query, UploadFile
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field

from modules.module1_voice_ai.backend.config.settings import (
    MODULE_OUTPUT_DIRS,
    SUPPORTED_LANGUAGES,
    get_module_output_dir,
    settings,
)
from modules.module2_database_auth.backend.connection import test_mysql_connection
from modules.module2_database_auth.backend.init_db import init_mysql_database
from modules.module2_database_auth.backend.repository import repo
from modules.module1_voice_ai.backend.stt_service import stt_service
from modules.module1_voice_ai.backend.intent_classifier import train_intent_model
from modules.module1_voice_ai.backend.retriever import rag_service
from modules.module1_voice_ai.backend.tts_service import tts_service
from modules.module1_voice_ai.backend.pipeline import run_voice_pipeline
from modules.module2_database_auth.backend.auth_service import auth_service
from modules.module1_voice_ai.backend.world_languages import world_languages
from modules.module3_emergency_handover.backend.emergency_service import emergency_service
from modules.module4_document_translation.routes import router as document_router

router = APIRouter(prefix="/api")


class ChatRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=1200)
    customer_id: int = 1
    session_id: Optional[str] = None
    language_hint: Optional[str] = None
    source: str = "web_speech_api"
    stt_confidence: float = 0.92
    skip_tts: bool = False
    user_name: Optional[str] = None


class HandoverUpdateRequest(BaseModel):
    status: str = Field(..., pattern="^(pending|in_progress|rejected|resolved)$")
    assigned_agent: Optional[str] = None
    agent_note: Optional[str] = None


class HandoverDirectRequest(BaseModel):
    customer_id: int = 1
    session_id: str
    reason: str = "Customer clicked Request Human Support"
    detected_language: str = "en-IN"
    user_name: Optional[str] = None
    detected_intent: str = "human_handover"


class HandoverReplyRequest(BaseModel):
    agent_name: str = "Agent Meera"
    message: str = Field(..., min_length=1, max_length=1200)
    status: str = Field(default="in_progress", pattern="^(in_progress|resolved|rejected)$")


class AgentAvailabilityRequest(BaseModel):
    status: str = Field(..., pattern="^(available|busy|offline)$")
    agent_name: Optional[str] = None


class ComplaintCreateRequest(BaseModel):
    customer_id: int = 1
    category: str = "Network"
    subject: str = Field(..., min_length=3, max_length=160)
    description: str = Field(..., min_length=5, max_length=1500)
    priority: str = "medium"


@router.get("/health")
def health():
    db_status = test_mysql_connection(include_db=True)
    return {
        "status": "ok",
        "service": "VoxTel Multilingual Speech Assistant",
        "database": db_status,
        "llm_configured": settings.llm_configured,
        "gemini_configured": settings.gemini_configured,
        "google_oauth_configured": settings.google_oauth_configured,
        "world_languages_count": world_languages.stats()["total_languages"],
        "llm_mode": settings.llm_provider_label,
        "translation_engine": settings.translation_engine_label,
        "tts_provider": settings.tts_provider,
        "languages": SUPPORTED_LANGUAGES,
        "modules": {
            "voice_ai": "active",
            "database_auth": "active",
            "emergency_handover": "active",
            "document_translation": "active",
        },
    }


# --- Authentication & Google OAuth 2.0 (Module 9) ---
class SignupRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=5, max_length=160)
    password: str = Field(..., min_length=6, max_length=128)
    preferred_language: str = "en-IN"
    phone_number: Optional[str] = None


class LoginRequest(BaseModel):
    email: str
    password: str
    full_name: Optional[str] = None


class DemoLoginRequest(BaseModel):
    full_name: Optional[str] = None
    preferred_language: Optional[str] = "en-IN"


@router.post("/auth/signup")
def auth_signup(req: SignupRequest):
    try:
        return auth_service.signup(
            full_name=req.full_name,
            email=req.email,
            password=req.password,
            preferred_language=req.preferred_language,
            phone_number=req.phone_number,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/auth/login")
def auth_login(req: LoginRequest):
    try:
        return auth_service.login(email=req.email, password=req.password, display_name=req.full_name)
    except ValueError as exc:
        raise HTTPException(status_code=401, detail=str(exc))


@router.post("/auth/demo")
def auth_demo(req: Optional[DemoLoginRequest] = None):
    return auth_service.login_demo_guest(
        full_name=req.full_name if req else None,
        preferred_language=req.preferred_language if req else "en-IN",
    )


@router.get("/auth/me")
def auth_me(authorization: Optional[str] = Header(default=None)):
    token = None
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1].strip()
    user = auth_service.get_user_from_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return {"user": user}


@router.post("/auth/logout")
def auth_logout(authorization: Optional[str] = Header(default=None)):
    token = None
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1].strip()
    auth_service.logout(token)
    return {"ok": True}


@router.get("/auth/google/url")
def auth_google_url():
    return auth_service.get_google_auth_url()


@router.get("/auth/google/callback")
async def auth_google_callback(code: str = "", state: str = "", error: str = ""):
    if error:
        return RedirectResponse(url=f"/?auth_error={error}")
    try:
        result = await auth_service.handle_google_callback(code=code, state=state)
        return RedirectResponse(url=f"/?oauth_token={result['token']}")
    except Exception as exc:
        from urllib.parse import quote_plus

        return RedirectResponse(url=f"/?auth_error={quote_plus(str(exc))}")


# --- 7,900+ World Languages Catalog (Module 1) ---
class LanguageDetectRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=600)
    language_hint: Optional[str] = None


class UITranslateRequest(BaseModel):
    target_code: str = Field(..., min_length=2, max_length=24)
    strings: dict = Field(default_factory=dict)
    force_refresh: bool = False


@router.get("/languages/detect-browser")
def languages_detect_browser(accept_language: Optional[str] = Header(default=None)):
    """Auto-detect preferred language from HTTP Accept-Language header (pattern from NiceGUI discussion #5840)."""
    candidates = []
    if accept_language:
        for raw_item in accept_language.split(","):
            parts = raw_item.strip().split(";")
            tag = parts[0].strip()
            if not tag or tag == "*":
                continue
            q = 1.0
            for p in parts[1:]:
                p = p.strip()
                if p.startswith("q="):
                    try:
                        q = float(p[2:])
                    except ValueError:
                        q = 0.5
            candidates.append((q, tag))
        candidates.sort(key=lambda x: x[0], reverse=True)

    for _, tag in candidates:
        # Exact locale match in Tier-1 supported languages first
        for loc, meta in SUPPORTED_LANGUAGES.items():
            if loc.lower() == tag.lower():
                return {
                    "language_code": loc,
                    "language_name": meta["name"],
                    "source_tag": tag,
                    "method": "accept_language_header",
                }
        # Short prefix match against Tier-1, then 7,923 ISO 639-3 catalog
        short = tag.split("-")[0].lower()
        for loc, meta in SUPPORTED_LANGUAGES.items():
            if meta["short"].lower() == short:
                return {
                    "language_code": loc,
                    "language_name": meta["name"],
                    "source_tag": tag,
                    "method": "accept_language_header",
                }
        wl = world_languages.find_by_code(short)
        if wl:
            return {
                "language_code": wl["code"],
                "language_name": wl["name"],
                "alpha_3": wl.get("alpha_3", ""),
                "source_tag": tag,
                "method": "accept_language_header",
            }

    return {
        "language_code": "en-IN",
        "language_name": SUPPORTED_LANGUAGES["en-IN"]["name"],
        "source_tag": "",
        "method": "default_fallback",
    }


@router.get("/languages/locales")
def languages_cached_locales():
    """List persistent UI locale JSON bundles cached on disk."""
    from modules.module1_voice_ai.backend.translator import list_cached_locales

    return {"locales": list_cached_locales()}


@router.post("/languages/detect")
def languages_detect(req: LanguageDetectRequest):
    from modules.module1_voice_ai.backend.language_detector import detect_language

    raw = req.text.strip()
    # Check if the user typed an exact language name or ISO code (e.g. "Tamil", "Hindi", "Swahili", "tam", "swh")
    wl_direct = world_languages.find_by_code(raw)
    if not wl_direct and len(raw.split()) <= 2:
        search_res = world_languages.search(query=raw, limit=5)
        for item in search_res["items"]:
            if item["name"].lower() == raw.lower():
                wl_direct = item
                break
    if wl_direct:
        return {
            "language_code": wl_direct["code"],
            "language_name": wl_direct["name"],
            "confidence": 0.99,
            "method": "direct_7923_catalog_match",
            "tier": wl_direct["tier"],
            "is_code_mixed": False,
        }

    detected = detect_language(raw, language_hint=req.language_hint if req.language_hint != "auto" else None)
    wl = world_languages.find_by_code(detected["language_code"])
    if wl:
        detected["tier"] = wl["tier"]
        detected["alpha_3"] = wl["alpha_3"]
    return detected


class LiveTranslateRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=1200)
    target_code: str = Field(..., min_length=2, max_length=24)
    source_code: str = "auto"
    speak: bool = True


@router.post("/translate")
def live_translate(req: LiveTranslateRequest):
    from modules.module1_voice_ai.backend.live_translator import perform_live_translation

    res = perform_live_translation(
        text=req.text,
        target_code=req.target_code,
        source_code=req.source_code,
    )
    if req.speak and res.get("translated_text"):
        tts = tts_service.synthesize(
            text=res["translated_text"],
            language_code=res["target_code"],
            trace_id=res["translation_id"],
        )
        res["tts"] = tts
    else:
        res["tts"] = None
    return res


@router.post("/languages/translate-ui")
def languages_translate_ui(req: UITranslateRequest):
    from modules.module1_voice_ai.backend.translator import translate_ui_bundle

    return translate_ui_bundle(
        strings=req.strings,
        target_code=req.target_code.strip(),
        force_refresh=req.force_refresh,
    )


@router.get("/languages/catalog")
def languages_catalog(
    q: str = Query(default=""),
    tier: int = Query(default=0),
    limit: int = Query(default=60, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
):
    return world_languages.search(query=q, tier=tier, limit=limit, offset=offset)


@router.get("/languages/stats")
def languages_stats():
    return world_languages.stats()


# --- Emergency SOS & Humanitarian Help Hub (Module 11) ---
class EmergencySOSRequest(BaseModel):
    category: str = "national"
    message: str = ""
    language_code: str = "en-IN"
    reporter_name: str = "Community Member"
    phone_number: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    user_id: Optional[int] = None


class EmergencySpeakRequest(BaseModel):
    phrase_text: str
    language_code: str = "en-IN"


@router.get("/emergency/directory")
def emergency_directory():
    return emergency_service.get_directory()


@router.post("/emergency/sos")
def emergency_sos(req: EmergencySOSRequest):
    alert = emergency_service.trigger_sos(
        category=req.category,
        message=req.message,
        language_code=req.language_code,
        reporter_name=req.reporter_name,
        phone_number=req.phone_number,
        latitude=req.latitude,
        longitude=req.longitude,
        user_id=req.user_id,
    )
    return alert


@router.post("/emergency/speak")
def emergency_speak(req: EmergencySpeakRequest):
    import uuid

    tid = f"sos-{uuid.uuid4().hex[:8]}"
    return tts_service.synthesize(text=req.phrase_text, language_code=req.language_code, trace_id=tid)


# --- Live Location Tracking & Shortest Safe Emergency Route (Module 3) ---
class EmergencyRouteRequest(BaseModel):
    lat: float = Field(..., ge=-90, le=90)
    lon: float = Field(..., ge=-180, le=180)
    category: str = "ambulance"
    travel_mode: str = "driving"
    dest_lat: Optional[float] = None
    dest_lon: Optional[float] = None
    dest_name: Optional[str] = None
    language_code: str = "en-IN"


class LocationTrackRequest(BaseModel):
    lat: float = Field(..., ge=-90, le=90)
    lon: float = Field(..., ge=-180, le=180)
    accuracy_m: Optional[float] = None
    user_name: str = "User"
    note: str = "Live GPS tracking update"


@router.get("/emergency/presets")
def emergency_city_presets():
    from modules.module3_emergency_handover.backend.routing_service import CITY_PRESETS

    return {"cities": CITY_PRESETS}


@router.post("/emergency/route")
def emergency_route(req: EmergencyRouteRequest):
    from modules.module3_emergency_handover.backend.routing_service import compute_emergency_route

    return compute_emergency_route(
        lat=req.lat,
        lon=req.lon,
        category=req.category,
        travel_mode=req.travel_mode,
        dest_lat=req.dest_lat,
        dest_lon=req.dest_lon,
        dest_name=req.dest_name,
        language_code=req.language_code,
    )


@router.post("/emergency/track")
def emergency_track(req: LocationTrackRequest):
    from modules.module3_emergency_handover.backend.routing_service import log_location_ping

    return log_location_ping(
        lat=req.lat,
        lon=req.lon,
        accuracy_m=req.accuracy_m,
        user_name=req.user_name,
        note=req.note,
    )


@router.post("/db/init")
def trigger_db_init():
    report = init_mysql_database()
    if report.get("success"):
        rag_service.build_index()
        repo.export_snapshot_to_output()
    return report


@router.get("/languages")
def list_languages():
    return {"languages": SUPPORTED_LANGUAGES}


@router.get("/customers")
def list_customers():
    return {
        "storage_mode": repo.active_storage_mode(),
        "customers": repo.list_customers(),
    }


@router.get("/customers/{customer_id}/overview")
def customer_overview(customer_id: int):
    ctx = repo.get_customer_context(customer_id)
    if not ctx:
        raise HTTPException(status_code=404, detail="Customer not found")
    return ctx


@router.get("/packages")
def list_packages(category: Optional[str] = None):
    return {
        "storage_mode": repo.active_storage_mode(),
        "packages": repo.list_packages(category=category),
    }


@router.post("/complaints")
def create_complaint(req: ComplaintCreateRequest):
    return repo.create_complaint(
        customer_id=req.customer_id,
        category=req.category,
        subject=req.subject,
        description=req.description,
        priority=req.priority,
    )


@router.post("/chat")
def process_chat(req: ChatRequest):
    if not req.text.strip():
        raise HTTPException(status_code=400, detail="Utterance text cannot be empty.")
    return run_voice_pipeline(
        raw_text=req.text,
        customer_id=req.customer_id,
        session_id=req.session_id,
        language_hint=req.language_hint if req.language_hint != "auto" else None,
        source=req.source,
        stt_confidence=req.stt_confidence,
        skip_tts=req.skip_tts,
        user_name=req.user_name,
    )


@router.post("/voice/upload")
async def upload_voice_audio(
    file: UploadFile = File(...),
    customer_id: int = Form(1),
    session_id: Optional[str] = Form(None),
    language_hint: Optional[str] = Form(None),
):
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Empty audio upload.")
    stt_res = stt_service.transcribe_audio_bytes(
        audio_bytes=data,
        original_filename=file.filename or "recording.webm",
        language_hint=language_hint,
    )
    if not stt_res.get("success") or not stt_res.get("transcript"):
        return {
            "transcribed": False,
            "stt": stt_res,
            "pipeline": None,
        }
    pipeline_res = run_voice_pipeline(
        raw_text=stt_res["transcript"],
        customer_id=customer_id,
        session_id=session_id,
        language_hint=language_hint if language_hint != "auto" else None,
        source="openai_whisper",
        stt_confidence=stt_res.get("stt_confidence", 0.92),
        audio_filename=stt_res.get("audio_file"),
    )
    return {"transcribed": True, "stt": stt_res, "pipeline": pipeline_res}


@router.get("/sessions/{session_id}/turns")
def session_turns(session_id: str):
    return {"session_id": session_id, "turns": repo.get_session_turns(session_id)}


@router.get("/handovers")
def list_handovers():
    from modules.module3_emergency_handover.backend.ticket_service import enrich_ticket_metadata, get_agent_availability

    raw_tickets = repo.list_handover_tickets()
    return {
        "storage_mode": repo.active_storage_mode(),
        "agent_availability": get_agent_availability(),
        "tickets": [enrich_ticket_metadata(t) for t in raw_tickets],
    }


@router.get("/handovers/agent-status")
def get_agent_status():
    from modules.module3_emergency_handover.backend.ticket_service import get_agent_availability

    return get_agent_availability()


@router.post("/handovers/agent-status")
def update_agent_status(req: AgentAvailabilityRequest):
    from modules.module3_emergency_handover.backend.ticket_service import set_agent_availability

    return set_agent_availability(req.status, req.agent_name)


@router.post("/handovers/request")
def request_human_handover(req: HandoverDirectRequest):
    from modules.module3_emergency_handover.backend.ticket_service import create_handover_ticket

    repo.ensure_session(req.session_id, req.customer_id, detected_language=req.detected_language)
    turns = repo.get_session_turns(req.session_id)
    decision = {
        "triggered": True,
        "escalation_score": 0.95,
        "threshold": settings.handover_score_trigger,
        "reasons": [req.reason],
        "reason_summary": req.reason,
        "queue_name": "General Multilingual Care",
        "priority": "high",
    }
    ticket = create_handover_ticket(
        session_id=req.session_id,
        customer_id=req.customer_id,
        detected_language=req.detected_language,
        decision=decision,
        recent_turns=turns,
        latest_query=req.reason,
        detected_intent=req.detected_intent,
        intent_confidence=1.0,
        customer_name_override=req.user_name,
    )
    return ticket


@router.post("/handovers/{ticket_code}/reply")
def reply_to_handover(ticket_code: str, req: HandoverReplyRequest):
    """Send a live human-agent reply into the exact same customer conversation session."""
    import uuid
    from datetime import datetime, timezone
    from modules.module3_emergency_handover.backend.ticket_service import enrich_ticket_metadata

    tickets = repo.list_handover_tickets()
    ticket = next((t for t in tickets if t["ticket_code"] == ticket_code), None)
    if not ticket:
        raise HTTPException(status_code=404, detail="Handover ticket not found")

    reply_entry = {
        "role": "agent",
        "agent_name": req.agent_name,
        "text": req.message.strip(),
        "language": ticket.get("detected_language", "en-IN"),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    transcript = list(ticket.get("transcript_json") or [])
    transcript.append(reply_entry)

    # Persist reply into the conversation_turns table/store so the customer chat displays it!
    repo.save_turn(
        {
            "session_id": ticket["session_id"],
            "trace_id": f"ag-{uuid.uuid4().hex[:10]}",
            "role": "agent",
            "raw_text": req.message.strip(),
            "normalized_text": req.message.strip(),
            "detected_language": ticket.get("detected_language", "en-IN"),
            "language_confidence": 1.0,
            "intent": "agent_reply",
            "intent_confidence": 1.0,
            "rag_score": 0.0,
            "rag_sources_json": [],
            "response_text": f"[{req.agent_name}] {req.message.strip()}",
            "audio_file_path": None,
            "handover_triggered": True,
            "handover_score": float(ticket.get("escalation_score") or 0.95),
            "provider": f"human_agent:{req.agent_name}",
            "latency_ms": 0,
        }
    )

    updated = repo.update_handover_ticket(
        ticket_code=ticket_code,
        status=req.status,
        assigned_agent=req.agent_name,
        agent_note=f"Agent reply: {req.message.strip()[:180]}",
        transcript_json=transcript,
    )
    return enrich_ticket_metadata(updated)


@router.patch("/handovers/{ticket_code}")
def update_handover(ticket_code: str, req: HandoverUpdateRequest):
    from modules.module3_emergency_handover.backend.ticket_service import enrich_ticket_metadata

    updated = repo.update_handover_ticket(
        ticket_code=ticket_code,
        status=req.status,
        assigned_agent=req.assigned_agent,
        agent_note=req.agent_note,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Handover ticket not found")
    return enrich_ticket_metadata(updated)


@router.get("/kb")
def list_kb():
    return {"documents": repo.list_kb_documents()}


@router.post("/modules/retrain")
def retrain_modules():
    intent_metrics = train_intent_model()
    rag_metrics = rag_service.build_index()
    snapshot_path = repo.export_snapshot_to_output()
    return {
        "intent_model": intent_metrics,
        "rag_index": rag_metrics,
        "db_snapshot": snapshot_path,
    }


@router.get("/modules/outputs")
def list_all_module_outputs():
    """Return a structured manifest of every module's output/ folder contents."""
    summary = []
    for mod_name, out_dir in MODULE_OUTPUT_DIRS.items():
        out_dir.mkdir(parents=True, exist_ok=True)
        files = []
        for p in sorted(out_dir.rglob("*"), key=lambda x: x.stat().st_mtime if x.exists() else 0, reverse=True):
            if p.is_file():
                rel = p.relative_to(out_dir).as_posix()
                files.append(
                    {
                        "name": p.name,
                        "relative_path": rel,
                        "size_bytes": p.stat().st_size,
                        "ext": p.suffix.lower(),
                    }
                )
        summary.append(
            {
                "module": mod_name,
                "output_dir": str(out_dir),
                "file_count": len(files),
                "files": files[:25],
            }
        )
    return {"modules": summary}


@router.get("/modules/outputs/{module_name}/file")
def read_module_output_file(module_name: str, path: str):
    """Safely inspect a JSON/SQL/text artifact inside a module's output/ folder."""
    if module_name not in MODULE_OUTPUT_DIRS:
        raise HTTPException(status_code=404, detail="Unknown module")
    base = get_module_output_dir(module_name).resolve()
    target = (base / path).resolve()
    if not str(target).startswith(str(base)) or not target.is_file():
        raise HTTPException(status_code=404, detail="Artifact not found")
    if target.suffix.lower() in {".json", ".sql", ".txt", ".log", ".md"}:
        content = target.read_text(encoding="utf-8", errors="replace")
        parsed = None
        if target.suffix.lower() == ".json":
            try:
                parsed = json.loads(content)
            except Exception:
                parsed = None
        return {
            "module": module_name,
            "relative_path": path,
            "content": content[:20000],
            "json": parsed,
        }
    return {
        "module": module_name,
        "relative_path": path,
        "binary": True,
        "size_bytes": target.stat().st_size,
        "message": "Binary artifact (audio/model file).",
    }
