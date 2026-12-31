"""Centralized configuration and per-module output folder registry for VoxTel."""

from __future__ import annotations

import json
import os
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Set
from urllib.parse import quote_plus

from dotenv import load_dotenv

# Detect if Vercel is running with rootDirectory=modules (p3) or from repo root (p4)
_p4 = Path(__file__).resolve().parents[4]
_p3 = Path(__file__).resolve().parents[3]
# p3 = modules/ when rootDirectory=modules; p4 = repo root normally
BASE_DIR = _p3 if (_p3 / "module1_voice_ai").exists() else _p4
# .env location changes based on BASE_DIR
_env1 = BASE_DIR / "config" / "env" / ".env"           # modules/config/env/.env
_env2 = BASE_DIR / "modules" / "config" / "env" / ".env"  # repo/modules/config/env/.env
load_dotenv(_env1 if _env1.exists() else (_env2 if _env2.exists() else BASE_DIR / ".env"))

IS_SERVERLESS: bool = bool(os.getenv("VERCEL") or os.getenv("AWS_LAMBDA_FUNCTION_NAME"))
# When Vercel rootDir=modules: BASE_DIR=modules/, MODULES_DIR=modules/
# When running normally: BASE_DIR=repo/, MODULES_DIR=repo/modules/
MODULES_DIR = BASE_DIR if (BASE_DIR / "module1_voice_ai").exists() else BASE_DIR / "modules"

MODULE_NAMES = [
    "module1_voice_ai",
    "module2_database_auth",
    "module3_emergency_handover",
    "module4_document_translation",
]

REPO_MODULE_OUTPUT_DIRS: Dict[str, Path] = {
    name: MODULES_DIR / name / "output" for name in MODULE_NAMES
}

if IS_SERVERLESS:
    _WRITABLE_ROOT = Path("/tmp/voxtel_output")
    MODULE_OUTPUT_DIRS: Dict[str, Path] = {
        name: _WRITABLE_ROOT / name / "output" for name in MODULE_NAMES
    }
    CONFIG_OUTPUT_DIR = _WRITABLE_ROOT / "config" / "output"
else:
    MODULE_OUTPUT_DIRS = REPO_MODULE_OUTPUT_DIRS
    CONFIG_OUTPUT_DIR = Path(__file__).resolve().parent / "output"

_SEEDED_MODULES: Set[str] = set()

SUPPORTED_LANGUAGES: Dict[str, Dict[str, str]] = {
    "en-IN": {
        "name": "English (India)",
        "native_name": "English (India)",
        "short": "en",
        "accent": "Indian English",
        "edge_voice": "en-IN-NeerjaNeural",
        "gtts_lang": "en",
        "speech_recognition_lang": "en-IN",
    },
    "en-US": {
        "name": "English (US)",
        "native_name": "English (US)",
        "short": "en",
        "accent": "American English",
        "edge_voice": "en-US-AriaNeural",
        "gtts_lang": "en",
        "speech_recognition_lang": "en-US",
    },
    "hi-IN": {
        "name": "Hindi",
        "native_name": "हिन्दी",
        "short": "hi",
        "accent": "Indian Hindi",
        "edge_voice": "hi-IN-SwaraNeural",
        "gtts_lang": "hi",
        "speech_recognition_lang": "hi-IN",
    },
    "ta-IN": {
        "name": "Tamil",
        "native_name": "தமிழ்",
        "short": "ta",
        "accent": "Indian Tamil",
        "edge_voice": "ta-IN-PallaviNeural",
        "gtts_lang": "ta",
        "speech_recognition_lang": "ta-IN",
    },
    "te-IN": {
        "name": "Telugu",
        "native_name": "తెలుగు",
        "short": "te",
        "accent": "Indian Telugu",
        "edge_voice": "te-IN-ShrutiNeural",
        "gtts_lang": "te",
        "speech_recognition_lang": "te-IN",
    },
    "kn-IN": {
        "name": "Kannada",
        "native_name": "ಕನ್ನಡ",
        "short": "kn",
        "accent": "Indian Kannada",
        "edge_voice": "kn-IN-SapnaNeural",
        "gtts_lang": "kn",
        "speech_recognition_lang": "kn-IN",
    },
    "bn-IN": {
        "name": "Bengali",
        "native_name": "বাংলা",
        "short": "bn",
        "accent": "Indian Bengali",
        "edge_voice": "bn-IN-TanishaaNeural",
        "gtts_lang": "bn",
        "speech_recognition_lang": "bn-IN",
    },
    "es-ES": {
        "name": "Spanish",
        "native_name": "Español",
        "short": "es",
        "accent": "Castilian Spanish",
        "edge_voice": "es-ES-ElviraNeural",
        "gtts_lang": "es",
        "speech_recognition_lang": "es-ES",
    },
    "fr-FR": {
        "name": "French",
        "native_name": "Français",
        "short": "fr",
        "accent": "Standard French",
        "edge_voice": "fr-FR-DeniseNeural",
        "gtts_lang": "fr",
        "speech_recognition_lang": "fr-FR",
    },
}


class Settings:
    """Application settings loaded from environment variables."""

    mysql_host: str = os.getenv("MYSQL_HOST", "localhost")
    mysql_port: int = int(os.getenv("MYSQL_PORT", "3306"))
    mysql_user: str = os.getenv("MYSQL_USER", "root")
    mysql_password: str = os.getenv("MYSQL_PASSWORD", "")
    mysql_database: str = os.getenv("MYSQL_DATABASE", "voxtel_telecom")
    mysql_ssl: bool = os.getenv("MYSQL_SSL", "").strip().lower() in {"1", "true", "yes"} or any(
        h in os.getenv("MYSQL_HOST", "").lower() for h in ("tidbcloud.com", "aivencloud.com")
    )
    allow_unconnected_demo: bool = os.getenv("ALLOW_UNCONNECTED_DEMO", "true").lower() == "true"

    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "").strip()
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite").strip()
    gemini_chat_model: str = os.getenv("GEMINI_CHAT_MODEL", "gemini-3.1-flash-lite").strip()
    gemini_translation_enabled: bool = (
        os.getenv("GEMINI_TRANSLATION_ENABLED", "true").strip().lower() == "true"
    )

    openai_api_key: str = os.getenv("OPENAI_API_KEY", "").strip()
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip()
    openai_whisper_model: str = os.getenv("OPENAI_WHISPER_MODEL", "whisper-1").strip()
    openai_base_url: str = os.getenv("OPENAI_BASE_URL", "").strip()

    tts_provider: str = os.getenv("TTS_PROVIDER", "edge").strip().lower()
    tts_enabled: bool = os.getenv("TTS_ENABLED", "true").lower() == "true"

    handover_intent_threshold: float = float(os.getenv("HANDOVER_INTENT_THRESHOLD", "0.45"))
    handover_rag_threshold: float = float(os.getenv("HANDOVER_RAG_THRESHOLD", "0.18"))
    handover_score_trigger: float = float(os.getenv("HANDOVER_SCORE_TRIGGER", "0.60"))
    handover_max_low_conf_turns: int = int(os.getenv("HANDOVER_MAX_LOW_CONF_TURNS", "2"))

    api_host: str = os.getenv("API_HOST", "127.0.0.1")
    api_port: int = int(os.getenv("API_PORT", "8000"))
    base_url: str = os.getenv("BASE_URL", "").strip()

    google_client_id: str = os.getenv("GOOGLE_CLIENT_ID", "").strip()
    google_client_secret: str = os.getenv("GOOGLE_CLIENT_SECRET", "").strip()
    google_redirect_uri: str = os.getenv(
        "GOOGLE_REDIRECT_URI", "http://127.0.0.1:8000/api/auth/google/callback"
    ).strip()
    auth_secret_key: str = os.getenv(
        "AUTH_SECRET_KEY", "voxtel-local-session-secret-change-me"
    ).strip()

    @property
    def google_oauth_configured(self) -> bool:
        return bool(self.google_client_id and self.google_client_secret)

    @property
    def mysql_url(self) -> str:
        pwd = quote_plus(self.mysql_password)
        return (
            f"mysql+pymysql://{self.mysql_user}:{pwd}"
            f"@{self.mysql_host}:{self.mysql_port}/{self.mysql_database}?charset=utf8mb4"
        )

    @property
    def mysql_server_url(self) -> str:
        pwd = quote_plus(self.mysql_password)
        return (
            f"mysql+pymysql://{self.mysql_user}:{pwd}"
            f"@{self.mysql_host}:{self.mysql_port}/?charset=utf8mb4"
        )

    @property
    def gemini_configured(self) -> bool:
        return bool(self.gemini_api_key)

    @property
    def llm_configured(self) -> bool:
        return bool(self.gemini_api_key or self.openai_api_key)

    @property
    def llm_provider_label(self) -> str:
        if self.gemini_configured:
            return f"gemini:{self.gemini_chat_model}"
        if self.openai_api_key:
            return f"openai:{self.openai_model}"
        return "grounded_native_nlg"

    @property
    def translation_engine_label(self) -> str:
        if self.gemini_configured and self.gemini_translation_enabled:
            return f"gemini:{self.gemini_model}"
        return "phrasebook_or_google_gtx"

    def snapshot(self) -> dict:
        return {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "mysql_host": self.mysql_host,
            "mysql_port": self.mysql_port,
            "mysql_user": self.mysql_user,
            "mysql_password_set": bool(self.mysql_password),
            "mysql_database": self.mysql_database,
            "allow_unconnected_demo": self.allow_unconnected_demo,
            "llm_configured": self.llm_configured,
            "gemini_configured": self.gemini_configured,
            "gemini_model": self.gemini_model,
            "gemini_chat_model": self.gemini_chat_model,
            "gemini_translation_enabled": self.gemini_translation_enabled,
            "llm_provider": self.llm_provider_label,
            "translation_engine": self.translation_engine_label,
            "openai_model": self.openai_model,
            "tts_provider": self.tts_provider,
            "tts_enabled": self.tts_enabled,
            "supported_languages": list(SUPPORTED_LANGUAGES.keys()),
            "module_output_dirs": {k: str(v) for k, v in MODULE_OUTPUT_DIRS.items()},
        }


settings = Settings()


def _seed_serverless_output(module_name: str) -> None:
    """Copy read-only pre-trained artifacts into /tmp once per serverless cold start."""
    if not IS_SERVERLESS or module_name in _SEEDED_MODULES:
        return
    _SEEDED_MODULES.add(module_name)
    src = REPO_MODULE_OUTPUT_DIRS[module_name]
    dst = MODULE_OUTPUT_DIRS[module_name]
    dst.mkdir(parents=True, exist_ok=True)
    if not src.exists():
        return
    for item in src.iterdir():
        if item.is_file() and item.suffix.lower() in {".joblib", ".json", ".sql"}:
            target = dst / item.name
            if not target.exists():
                shutil.copy2(item, target)
    src_locales = src / "locales"
    if src_locales.exists():
        dst_locales = dst / "locales"
        dst_locales.mkdir(parents=True, exist_ok=True)
        for item in src_locales.glob("*.json"):
            target = dst_locales / item.name
            if not target.exists():
                shutil.copy2(item, target)


def ensure_output_dirs() -> None:
    """Create all module output folders and write an active config snapshot."""
    CONFIG_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    for name, out_dir in MODULE_OUTPUT_DIRS.items():
        out_dir.mkdir(parents=True, exist_ok=True)
        _seed_serverless_output(name)
    snapshot_path = CONFIG_OUTPUT_DIR / "runtime_config.json"
    snapshot_path.write_text(
        json.dumps(settings.snapshot(), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def write_module_output(module_name: str, relative_path: str, payload: dict) -> Path:
    """Persist a structured JSON artifact inside the specified module's output folder."""
    base = get_module_output_dir(module_name)
    target = base / relative_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False, default=str),
        encoding="utf-8",
    )
    return target


def get_module_output_dir(module_name: str) -> Path:
    out_dir = MODULE_OUTPUT_DIRS[module_name]
    out_dir.mkdir(parents=True, exist_ok=True)
    _seed_serverless_output(module_name)
    return out_dir
