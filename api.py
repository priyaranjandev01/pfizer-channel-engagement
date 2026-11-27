"""Repository-root ASGI entrypoint for Render; preserves evidence bundle paths."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / 'backend'))
from backend.app import app  # noqa: E402,F401
