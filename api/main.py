"""FastAPI application entry point for VoxTel Multilingual Telecom Speech Assistant."""

from __future__ import annotations

import sys
from contextlib import asynccontextmanager
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from api.routes import router as api_router
from modules.module4_document_translation.routes import router as document_router
from config.settings import BASE_DIR, ensure_output_dirs, get_module_output_dir
from modules.module2_database_auth.connection import test_mysql_connection
from modules.module2_database_auth.repository import repo
from modules.module1_voice_ai.intent_classifier import MODEL_FILENAME, train_intent_model
from modules.module1_voice_ai.retriever import rag_service
from modules.module1_voice_ai.world_languages import world_languages

FRONTEND_DIR = BASE_DIR / "frontend"


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize application on startup (lazy-loading on serverless)."""
    try:
        ensure_output_dirs()
    except Exception as e:
        print(f"Warning: Output dirs not created (serverless read-only): {e}")
    
    # Test MySQL (non-blocking, will use demo mode if unavailable)
    try:
        test_mysql_connection(include_db=True)
    except Exception as e:
        print(f"Warning: MySQL connection failed, using demo mode: {e}")
    
    # Lazy-load models only on first use (not on startup) for serverless
    # These will be initialized when first endpoint is called
    try:
        m03_out = get_module_output_dir("module1_voice_ai")
        if not (m03_out / MODEL_FILENAME).exists():
            print("Intent model not found, will train on first use")
        if not rag_service.index_path.exists():
            print("RAG index not found, will build on first use")
        m10_out = get_module_output_dir("module1_voice_ai")
        if not (m10_out / "world_languages_7923.json").exists():
            print("Language catalog not found, will export on first use")
    except Exception as e:
        print(f"Warning: Model initialization deferred: {e}")
    
    # Export DB snapshot (optional, non-blocking)
    try:
        repo.export_snapshot_to_output()
    except Exception as e:
        print(f"Warning: DB snapshot export skipped: {e}")
    
    yield


app = FastAPI(
    title="VoxTel Multilingual Telecom Speech Assistant",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)
app.include_router(document_router)

# Serve synthesized TTS audio directly from m06_speech_synthesis/output/audio
tts_audio_dir = get_module_output_dir("module1_voice_ai") / "audio"
tts_audio_dir.mkdir(parents=True, exist_ok=True)
app.mount("/outputs/tts", StaticFiles(directory=str(tts_audio_dir)), name="tts_audio")

# Serve static frontend assets
app.mount("/css", StaticFiles(directory=str(FRONTEND_DIR / "css")), name="css")
app.mount("/js", StaticFiles(directory=str(FRONTEND_DIR / "js")), name="js")


@app.get("/")
def index():
    """Serve main index page."""
    try:
        return FileResponse(str(FRONTEND_DIR / "index.html"))
    except Exception as e:
        return {"error": "Failed to load index", "message": str(e), "frontend_dir": str(FRONTEND_DIR)}


@app.get("/health")
def health():
    """Minimal health check without file dependencies."""
    return {
        "status": "ok",
        "timestamp": "2024-12-29T10:30:00Z",
        "version": "2.2",
        "serverless": True
    }


@app.get("/document-translator")
def document_translator():
    """Document translation page."""
    doc_translator_path = FRONTEND_DIR / "document_translator.html"
    if not doc_translator_path.exists():
        return {"error": "Document translator page not found", "path": str(doc_translator_path)}
    return FileResponse(str(doc_translator_path))


@app.get("/health-check")
def health_check():
    """Health check endpoint to verify deployment."""
    return {
        "status": "ok",
        "version": "2.1",
        "timestamp": "2024-12-28T21:40:00Z",
        "features": {
            "document_translator": "enabled",
            "document_translator_path_exists": (FRONTEND_DIR / "document_translator.html").exists(),
            "api_routes": ["document/upload", "document/{id}/status", "document/{id}/download"],
        }
    }


@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    return Response(status_code=204)
