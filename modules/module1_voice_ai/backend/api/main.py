"""FastAPI application entry point for VoxTel Multilingual Telecom Speech Assistant."""

from __future__ import annotations

import sys
from contextlib import asynccontextmanager
from pathlib import Path

_p4 = Path(__file__).resolve().parents[4]
_p3 = Path(__file__).resolve().parents[3]
ROOT_DIR = _p3 if (_p3 / "module1_voice_ai").exists() and not (_p4 / "modules").exists() else _p4
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from modules.module1_voice_ai.backend.api.routes import router as api_router
from modules.module1_voice_ai.backend.config.settings import BASE_DIR, IS_SERVERLESS

MODULES_DIR   = BASE_DIR / "modules"
FRONTEND_DIR  = MODULES_DIR / "module1_voice_ai"            / "frontend"
MOD2_FRONTEND = MODULES_DIR / "module2_database_auth"        / "frontend"
MOD3_FRONTEND = MODULES_DIR / "module3_emergency_handover"   / "frontend"
MOD4_FRONTEND = MODULES_DIR / "module4_document_translation" / "frontend"


@asynccontextmanager
async def lifespan(app: FastAPI):
    print("VoxTel starting...")
    if not IS_SERVERLESS:
        try:
            from modules.module1_voice_ai.backend.config.settings import ensure_output_dirs, get_module_output_dir
            from modules.module2_database_auth.backend.connection import test_mysql_connection
            from modules.module2_database_auth.backend.repository import repo
            from modules.module1_voice_ai.backend.intent_classifier import MODEL_FILENAME, train_intent_model
            from modules.module1_voice_ai.backend.retriever import rag_service
            from modules.module1_voice_ai.backend.world_languages import world_languages
            ensure_output_dirs()
            test_mysql_connection(include_db=True)
            m_out = get_module_output_dir("module1_voice_ai")
            if not (m_out / MODEL_FILENAME).exists():
                train_intent_model()
            if not rag_service.index_path.exists():
                rag_service.build_index()
            if not (m_out / "world_languages_7923.json").exists():
                world_languages.export_catalog()
            repo.export_snapshot_to_output()
        except Exception as e:
            print(f"Init warning: {e}")
    print("VoxTel ready")
    yield


app = FastAPI(
    title="VoxTel Multilingual Telecom Speech Assistant",
    version="2.4.0",
    lifespan=lifespan,
)

# GZip compression for speed
app.add_middleware(GZipMiddleware, minimum_size=1000)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# API routes
app.include_router(api_router)

# Document translation routes
try:
    from modules.module4_document_translation.routes import router as document_router
    app.include_router(document_router)
except Exception as e:
    print(f"Document routes not loaded: {e}")

# Static files - CSS and JS from module1 frontend
app.mount("/css", StaticFiles(directory=str(FRONTEND_DIR / "css")), name="css")
app.mount("/js",  StaticFiles(directory=str(FRONTEND_DIR / "js")),  name="js")

# TTS audio output
try:
    from modules.module1_voice_ai.backend.config.settings import get_module_output_dir
    _tts = get_module_output_dir("module1_voice_ai") / "audio"
    _tts.mkdir(parents=True, exist_ok=True)
    app.mount("/outputs/tts", StaticFiles(directory=str(_tts)), name="tts_audio")
except Exception as e:
    print(f"TTS mount warning: {e}")

# Per-module static assets
for _mdir, _slug in [(FRONTEND_DIR, "module1"), (MOD2_FRONTEND, "module2"),
                     (MOD3_FRONTEND, "module3"), (MOD4_FRONTEND, "module4")]:
    try:
        if (_mdir / "css").exists():
            app.mount(f"/{_slug}/css", StaticFiles(directory=str(_mdir / "css")), name=f"{_slug}_css")
        if (_mdir / "js").exists():
            app.mount(f"/{_slug}/js",  StaticFiles(directory=str(_mdir / "js")),  name=f"{_slug}_js")
    except Exception as _e:
        print(f"Static mount warning {_slug}: {_e}")


@app.get("/")
def index():
    return FileResponse(str(FRONTEND_DIR / "index.html"),
                        headers={"Cache-Control": "no-cache, no-store, must-revalidate"})


@app.get("/document-translator")
def document_translator():
    for path in [MOD4_FRONTEND / "document_translator.html",
                 FRONTEND_DIR  / "document_translator.html"]:
        if path.exists():
            return FileResponse(str(path),
                                headers={"Cache-Control": "no-cache, no-store, must-revalidate"})
    return JSONResponse({"error": "Document translator page not found"}, status_code=404)


@app.get("/health")
def health():
    return {"status": "ok", "version": "2.4", "serverless": IS_SERVERLESS}


@app.get("/health-check")
def health_check():
    return {
        "status": "ok", "version": "2.4",
        "document_translator_exists": (MOD4_FRONTEND / "document_translator.html").exists(),
        "frontend_dir": str(FRONTEND_DIR),
        "mod4_frontend": str(MOD4_FRONTEND),
    }


@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    return Response(status_code=204)
