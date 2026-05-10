"""FastAPI surface for external integrations.

Run: uvicorn criticalcare.api.app:app --host 0.0.0.0 --port 8000
"""

from criticalcare.api.app import create_app

__all__ = ["create_app"]
