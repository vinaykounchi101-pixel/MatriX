"""ASGI entrypoint for MatriX FastAPI backend."""

from pathlib import Path
import sys

# Ensure both apps/api and repo root (for backend.*) are importable.
API_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[3]
for path in (str(REPO_ROOT), str(API_ROOT)):
    if path not in sys.path:
        sys.path.insert(0, path)

from src.entrypoint.app_factory import create_app  # noqa: E402

app = create_app()

