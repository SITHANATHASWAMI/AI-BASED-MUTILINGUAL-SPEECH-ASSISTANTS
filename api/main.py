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
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

# Import routes directly (they're lightweight)
from api.routes import router as api_router

# Defer heavy imports until actually needed
from config.settings import BASE_DIR, IS_SERVERLESS

FRONTEND_DIR = BASE_DIR / "frontend"


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize application on startup (minimal for serverless)."""
    print("VoxTel app starting...")
    
    # Only do minimal initialization on serverless
    if not IS_SERVERLESS:
        try:
            # Import heavy modules only for local development
            from config.settings import ensure_output_dirs
            from modules.module2_database_auth.connection import test_mysql_connection
            from modules.module2_database_auth.repository import repo
            from modules.module1_voice_ai.intent_classifier import MODEL_FILENAME, train_intent_model
            from modules.module1_voice_ai.retriever import rag_service
            from modules.module1_voice_ai.world_languages import world_languages
            from config.settings import get_module_output_dir
            
            ensure_output_dirs()
            test_mysql_connection(include_db=True)
            m03_out = get_module_output_dir("module1_voice_ai")
            if not (m03_out / MODEL_FILENAME).exists():
                train_intent_model()
            if not rag_service.index_path.exists():
                rag_service.build_index()
            m10_out = get_module_output_dir("module1_voice_ai")
            if not (m10_out / "world_languages_7923.json").exists():
                world_languages.export_catalog()
            repo.export_snapshot_to_output()
        except Exception as e:
            print(f"Local initialization warning: {e}")
    
    print("VoxTel app ready")
    yield
    print("VoxTel app shutting down")


app = FastAPI(
    title="VoxTel Multilingual Telecom Speech Assistant",
    version="2.3.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API routes
app.include_router(api_router)

# Lazy-load document routes only when needed
try:
    from modules.module4_document_translation.routes import router as document_router
    app.include_router(document_router)
except Exception as e:
    print(f"Document translation routes not loaded: {e}")

# Serve static frontend assets
try:
    from config.settings import get_module_output_dir
    tts_audio_dir = get_module_output_dir("module1_voice_ai") / "audio"
    tts_audio_dir.mkdir(parents=True, exist_ok=True)
    app.mount("/outputs/tts", StaticFiles(directory=str(tts_audio_dir)), name="tts_audio")
except Exception as e:
    print(f"TTS audio dir not mounted: {e}")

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
