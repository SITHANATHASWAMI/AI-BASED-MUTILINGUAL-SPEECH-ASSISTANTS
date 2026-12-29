"""Single-command launcher for VoxTel Multilingual Telecom Speech Assistant."""

from __future__ import annotations

import sys
from pathlib import Path

# Ensure repo root is on sys.path so all module imports resolve
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import uvicorn
from modules.module1_voice_ai.backend.config.settings import ensure_output_dirs, settings

if __name__ == "__main__":
    ensure_output_dirs()
    uvicorn.run(
        "modules.module1_voice_ai.backend.api.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=False,
    )
