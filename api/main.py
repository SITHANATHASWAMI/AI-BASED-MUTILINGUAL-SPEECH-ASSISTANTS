"""Vercel entrypoint — imports the real app from modules/."""
import sys
from pathlib import Path

# Add repo root to path
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Import the real FastAPI app
from modules.module1_voice_ai.backend.api.main import app  # noqa: F401

__all__ = ["app"]
