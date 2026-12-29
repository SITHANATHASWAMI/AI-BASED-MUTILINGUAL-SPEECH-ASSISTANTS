"""Single-command launcher for VoxTel Multilingual Telecom Speech Assistant."""

from __future__ import annotations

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
