"""FastAPI application entry point for VoxTel Multilingual Telecom Speech Assistant."""

from __future__ import annotations

import sys
from contextlib import asynccontextmanager
from pathlib import Path

_p4 = Path(__file__).resolve().parents[4]  # repo root locally, parent of /var/task on Vercel
_p3 = Path(__file__).resolve().parents[3]  # modules/ locally, /var/task when rootDirectory=modules
ROOT_DIR = _p4 if (_p4 / "modules").is_dir() else _p3
for _cand in (_p4, _p3):
    if str(_cand) not in sys.path:
        sys.path.insert(0, str(_cand))
# When Vercel builds with Root Directory = "modules", there is no outer "modules/" directory.
# Register a lightweight package alias so all `from modules.moduleX...` imports succeed verbatim.
if "modules" not in sys.modules and not (_p4 / "modules").is_dir():
    import types as _types
    _modules_alias = _types.ModuleType("modules")
    _modules_alias.__path__ = [str(_p3)]
    sys.modules["modules"] = _modules_alias

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from modules.module1_voice_ai.backend.api.routes import router as api_router
from modules.module1_voice_ai.backend.config.settings import BASE_DIR, IS_SERVERLESS

MODULES_DIR   = BASE_DIR if (BASE_DIR / "module1_voice_ai").exists() else BASE_DIR / "modules"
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
    version="2.5.0",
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


@app.get("/shared/{share_code}")
def view_shared_document(share_code: str):
    """Branded public page for viewing and downloading a shared translated document."""
    import html as _html
    from fastapi.responses import HTMLResponse
    from modules.module4_document_translation.backend.sharing_service import sharing_service
    from modules.module4_document_translation.backend.translation_engine import translation_engine

    share_info = sharing_service.get_share_info(share_code, increment_access=True)
    if not share_info:
        return HTMLResponse("<h2>Share link not found</h2><p><a href='/document-translator'>Back to VoxTel Translator</a></p>", status_code=404)
    if share_info.get("status") in {"expired", "revoked"}:
        return HTMLResponse(f"<h2>Share link { _html.escape(share_info['status']) }</h2><p><a href='/document-translator'>Translate a new document</a></p>", status_code=410)

    doc_id = share_info["document_id"]
    tr_data = translation_engine.get_translation_result(doc_id) or {}
    cards = []
    for tr in tr_data.get("translations", []):
        if not tr.get("success"):
            continue
        lang = _html.escape(str(tr.get("language", "")))
        txt = _html.escape(str(tr.get("translated_text", "")))
        links = "".join(
            f'<a class="btn" href="/api/document/{_html.escape(doc_id)}/download/{_html.escape(f["filename"])}" download>⬇ {_html.escape(str(f.get("format","file")).upper())}</a>'
            for f in tr.get("files", [])
        )
        cards.append(f'<div class="card"><h3>🌐 {lang}</h3><pre>{txt}</pre><div class="btns">{links}</div></div>')

    body = "".join(cards) or "<p>No translated files found for this document.</p>"
    page = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Shared Document — VoxTel Global</title>
<style>body{{margin:0;padding:28px 18px;font-family:"Plus Jakarta Sans",Segoe UI,sans-serif;background:#f3f6ff;color:#111834}}
.wrap{{max-width:860px;margin:0 auto}}.hero{{background:linear-gradient(125deg,#312e81,#4f46e5,#0d9488);color:#fff;padding:22px 26px;border-radius:18px;margin-bottom:20px}}
.card{{background:#fff;border:1px solid #dfe5f5;border-radius:16px;padding:22px;margin-bottom:16px;box-shadow:0 4px 14px rgba(17,24,52,.06)}}
pre{{white-space:pre-wrap;background:#f8faff;border:1px solid #dfe5f5;border-radius:10px;padding:14px;font-family:inherit;line-height:1.6}}
.btns{{display:flex;gap:10px;flex-wrap:wrap;margin-top:12px}}
.btn{{background:#eef2ff;color:#312e81;border:1px solid #a5b4fc;border-radius:9px;padding:8px 14px;text-decoration:none;font-weight:700;font-size:13px}}
.btn-home{{display:inline-block;margin-top:8px;color:#fff;text-decoration:underline;font-size:13px}}</style></head>
<body><div class="wrap"><div class="hero"><h1 style="margin:0 0 4px;font-size:22px">VoxTel Global · Shared Translation</h1>
<div>Expires: {_html.escape(str(share_info.get("expires_at","")))} · Views: {int(share_info.get("access_count",0))}</div>
<a class="btn-home" href="/document-translator">Translate another document →</a></div>{body}</div></body></html>"""
    return HTMLResponse(page)


@app.get("/health")
def health():
    return {"status": "ok", "version": "2.5", "serverless": IS_SERVERLESS}


@app.get("/health-check")
def health_check():
    return {
        "status": "ok", "version": "2.5",
        "document_translator_exists": (MOD4_FRONTEND / "document_translator.html").exists(),
        "frontend_dir": str(FRONTEND_DIR),
        "mod4_frontend": str(MOD4_FRONTEND),
    }


@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    return Response(status_code=204)
