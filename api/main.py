"""Vercel serverless entrypoint shim.

Re-exports the FastAPI `app` from the reorganized 4-module layout under
`modules/module1_voice_ai/backend/api/main.py`.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from modules.module1_voice_ai.backend.api.main import app  # noqa: E402, F401
