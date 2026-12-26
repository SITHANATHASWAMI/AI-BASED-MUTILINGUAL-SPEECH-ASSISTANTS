"""Centralized configuration and per-module output folder registry for VoxTel."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict
from urllib.parse import quote_plus

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

MODULES_DIR = BASE_DIR / "modules"

MODULE_NAMES = [
    "module1_voice_ai",
    "module2_database_auth",
    "module3_emergency_handover",
]

MODULE_OUTPUT_DIRS: Dict[str, Path] = {
    name: MODULES_DIR / name / "output" for name in MODULE_NAMES
}
CONFIG_OUTPUT_DIR = BASE_DIR / "config" / "output"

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
    allow_unconnected_demo: bool = os.getenv("ALLOW_UNCONNECTED_DEMO", "true").lower() == "true"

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
    def llm_configured(self) -> bool:
        return bool(self.openai_api_key)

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
            "openai_model": self.openai_model,
            "tts_provider": self.tts_provider,
            "tts_enabled": self.tts_enabled,
            "supported_languages": list(SUPPORTED_LANGUAGES.keys()),
            "module_output_dirs": {k: str(v) for k, v in MODULE_OUTPUT_DIRS.items()},
        }


settings = Settings()


def ensure_output_dirs() -> None:
    """Create all module output folders and write an active config snapshot."""
    CONFIG_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    for out_dir in MODULE_OUTPUT_DIRS.values():
        out_dir.mkdir(parents=True, exist_ok=True)
    snapshot_path = CONFIG_OUTPUT_DIR / "runtime_config.json"
    snapshot_path.write_text(
        json.dumps(settings.snapshot(), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def write_module_output(module_name: str, relative_path: str, payload: dict) -> Path:
    """Persist a structured JSON artifact inside the specified module's output folder."""
    base = MODULE_OUTPUT_DIRS[module_name]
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
    return out_dir
