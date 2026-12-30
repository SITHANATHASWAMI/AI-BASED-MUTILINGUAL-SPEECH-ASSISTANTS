"""End-to-end verification tests for all 8 VoxTel modules and their output/ folders."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from modules.module1_voice_ai.backend.config.settings import MODULE_OUTPUT_DIRS, ensure_output_dirs
from modules.module2_database_auth.backend.repository import repo
from modules.module1_voice_ai.backend.accent_normalizer import normalize_utterance
from modules.module1_voice_ai.backend.intent_classifier import language_intent_service, train_intent_model
from modules.module1_voice_ai.backend.language_detector import detect_language
from modules.module1_voice_ai.backend.retriever import rag_service
from modules.module3_emergency_handover.backend.escalation_engine import evaluate_escalation
from modules.module1_voice_ai.backend.pipeline import run_voice_pipeline


def test_module_output_dirs_created():
    ensure_output_dirs()
    assert len(MODULE_OUTPUT_DIRS) == 4
    for name, path in MODULE_OUTPUT_DIRS.items():
        assert path.exists() and path.is_dir(), f"Missing output folder for {name}"


def test_accent_normalization_and_code_mix():
    res = normalize_utterance("Walk Tell mera bill kitna hai for post paid?")
    assert "voxtel" in res["normalized_text"].lower()
    assert "postpaid" in res["normalized_text"].lower()
    assert any("my bill" in h for h in res["semantic_hints"])


def test_language_detection_multilingual():
    assert detect_language("मेरा बकाया बिल कितना है?")["language_code"] == "hi-IN"
    assert detect_language("எனது புகார் நிலை என்ன?")["language_code"] == "ta-IN"
    assert detect_language("నా బిల్లు ఎంత ఉంది?")["language_code"] == "te-IN"
    assert detect_language("¿Cuál es mi factura pendiente?")["language_code"] == "es-ES"
    assert detect_language("mera bill kitna hai")["language_code"] == "hi-IN"
    # Single-word romanized greetings transcribed by Web Speech API
    assert detect_language("Vanakkam", language_hint="en-US")["language_code"] == "ta-IN"
    assert detect_language("vanakam")["language_code"] == "ta-IN"
    assert detect_language("Namaste", language_hint="en-US")["language_code"] == "hi-IN"
    assert detect_language("Namaskaram")["language_code"] == "te-IN"
    assert detect_language("Namaskara")["language_code"] == "kn-IN"
    assert detect_language("Nomoshkar")["language_code"] == "bn-IN"


def test_intent_training_and_predictions():
    metrics = train_intent_model()
    assert metrics["cv_accuracy_mean"] >= 0.55
    assert (MODULE_OUTPUT_DIRS["module1_voice_ai"] / "intent_model.joblib").exists()
    assert (MODULE_OUTPUT_DIRS["module1_voice_ai"] / "evaluation_metrics.json").exists()

    out = language_intent_service.analyze(
        raw_text="What is my outstanding bill and due date?",
        augmented_text="What is my outstanding bill and due date?",
        trace_id="test-intent-1",
    )
    assert out["intent"] == "bill_inquiry"
    assert Path(out["artifact_path"]).exists()


def test_rag_index_and_retrieval():
    info = rag_service.build_index()
    assert info["chunk_count"] >= 10
    assert (MODULE_OUTPUT_DIRS["module1_voice_ai"] / "rag_index.joblib").exists()

    res = rag_service.retrieve(
        augmented_query="international roaming pack charges",
        intent="roaming_info",
        customer_id=1,
        trace_id="test-rag-1",
    )
    assert res["top_score"] > 0.1
    assert any("roam" in d["title"].lower() for d in res["documents"])
    assert Path(res["artifact_path"]).exists()


def test_handover_escalation_triggers():
    decision = evaluate_escalation(
        trace_id="test-ho-1",
        raw_text="I was overcharged on my bill, connect me to a human agent!",
        intent="human_handover",
        intent_confidence=0.9,
        rag_top_score=0.5,
        previous_turns=[],
    )
    assert decision["triggered"] is True
    assert decision["escalation_score"] >= 0.6
    assert Path(decision["artifact_path"]).exists()


def test_end_to_end_pipeline_creates_all_module_outputs():
    trace = run_voice_pipeline(
        raw_text="What is my outstanding bill amount?",
        customer_id=1,
        session_id="pytest-sess-1",
        source="text_input",
        skip_tts=True,
    )
    assert trace["intent"] == "bill_inquiry"
    assert trace["response"]["text"]
    assert Path(trace["trace_artifact_path"]).exists()

    # Handover flow creates ticket & JSON artifact
    ho_trace = run_voice_pipeline(
        raw_text="Please transfer me to a human agent, I was overcharged!",
        customer_id=1,
        session_id="pytest-sess-1",
        source="text_input",
        skip_tts=True,
    )
    assert ho_trace["handover"]["triggered"] is True
    assert ho_trace["handover"]["ticket_code"].startswith("HO-")
    assert any(t["ticket_code"] == ho_trace["handover"]["ticket_code"] for t in repo.list_handover_tickets())


def test_auth_world_languages_and_emergency_modules():
    from modules.module2_database_auth.backend.auth_service import auth_service
    from modules.module1_voice_ai.backend.world_languages import world_languages
    from modules.module3_emergency_handover.backend.emergency_service import detect_emergency, emergency_service

    # Auth signup, login & Google OAuth URL (idempotent unique email per test run)
    import uuid
    test_email = f"student.{uuid.uuid4().hex[:8]}@example.com"
    signup_res = auth_service.signup("Test Student", test_email, "pass1234", "hi-IN")
    assert signup_res["token"] and signup_res["user"]["email"] == test_email
    login_res = auth_service.login(test_email, "pass1234")
    assert login_res["user"]["full_name"] == "Test Student"
    google_url = auth_service.get_google_auth_url()
    assert google_url["configured"] is True and "accounts.google.com" in google_url["url"]

    # 7,000+ ISO 639-3 World Languages catalog
    stats = world_languages.stats()
    assert stats["total_languages"] >= 7000
    exp = world_languages.export_catalog()
    assert Path(exp["artifact_path"]).exists()
    found = world_languages.search("swahili")
    assert found["total_matches"] >= 1

    # Emergency SOS detection & alert creation
    assert detect_emergency("Emergency help me ambulance!")["is_emergency"] is True
    sos = emergency_service.trigger_sos("ambulance", "Need urgent medical help", "hi-IN", "Test Student")
    assert sos["alert_code"].startswith("SOS-")
    assert Path(sos["artifact_path"]).exists()
    emg_trace = run_voice_pipeline(
        raw_text="Emergency help me, I need an ambulance!",
        customer_id=1,
        session_id="pytest-sos-1",
        skip_tts=True,
    )
    assert emg_trace["emergency"]["detected"] is True


def test_emergency_routing_and_location_tracking():
    from modules.module3_emergency_handover.backend.routing_service import compute_emergency_route, log_location_ping

    ping = log_location_ping(12.9716, 77.5946, accuracy_m=12.5, user_name="Surya")
    assert Path(ping["artifact_path"]).exists()

    res = compute_emergency_route(12.9716, 77.5946, category="ambulance", travel_mode="driving")
    assert res["destination"]["name"]
    assert len(res["routes"]) >= 1
    assert res["shortest_route_id"] in {r["id"] for r in res["routes"]}
    assert res["safest_route_id"] in {r["id"] for r in res["routes"]}
    assert Path(res["artifact_path"]).exists()


def test_pipeline_timings_and_i18n_browser_detection():
    from fastapi.testclient import TestClient
    from modules.module1_voice_ai.backend.api.main import app
    from modules.module1_voice_ai.backend.world_languages import world_languages

    trace = run_voice_pipeline(
        raw_text="What is my outstanding bill?",
        customer_id=1,
        session_id="pytest-timings-1",
        skip_tts=True,
    )
    timings = trace["module_timings_ms"]
    for key in (
        "m02_speech_recognition",
        "m03_language_intent",
        "m04_rag_knowledge",
        "m07_handover",
        "m05_response_generator",
        "m06_speech_synthesis",
    ):
        assert key in timings

    # World languages catalog labels reflect universal Gemini LLM translation
    que = world_languages.find_by_code("que")
    assert que is not None and "Gemini LLM" in que["tier_label"]

    client = TestClient(app)
    r_ta = client.get("/api/languages/detect-browser", headers={"Accept-Language": "ta-IN,ta;q=0.9,en;q=0.8"})
    assert r_ta.status_code == 200
    assert r_ta.json()["language_code"] == "ta-IN"

    r_sw = client.get("/api/languages/detect-browser", headers={"Accept-Language": "sw-KE,sw;q=0.9"})
    assert r_sw.status_code == 200
    assert r_sw.json()["language_code"] == "sw"

    r_health = client.get("/api/health")
    assert r_health.status_code == 200
    h = r_health.json()
    assert "translation_engine" in h and "gemini_configured" in h

