"""FastAPI entry point. Run with: uv run uvicorn app.main:app --reload"""

from fastapi import FastAPI

from app.api import auth, health
from app.config import get_settings


def create_app() -> FastAPI:
    """App factory: building the app in a function keeps tests isolated and setup explicit."""
    app = FastAPI(title=get_settings().app_name)
    app.include_router(health.router)
    app.include_router(auth.router)
    return app


app = create_app()
