"""FastAPI entry point. Run with: uv run uvicorn app.main:app --reload"""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DataError

from app.api import (
    admin_contests,
    admin_problems,
    admin_test_cases,
    auth,
    contests,
    health,
    problems,
    runs,
    submissions,
    users,
)
from app.body_limit import BodyLimitMiddleware
from app.config import get_settings


def invalid_data(request: Request, error: DataError) -> JSONResponse:
    """Postgres can't store some values that Python accepts, such as a NUL character or a
    huge number. That is bad input (422), not a server fault (500)."""
    return JSONResponse({"detail": "Request contains a value that can't be stored"}, 422)


def create_app() -> FastAPI:
    """App factory: building the app in a function keeps tests isolated and setup explicit."""
    app = FastAPI(title=get_settings().app_name)
    app.add_middleware(BodyLimitMiddleware)
    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(problems.router)
    app.include_router(submissions.router)
    app.include_router(runs.router)
    app.include_router(contests.router)
    app.include_router(users.router)
    app.include_router(admin_problems.router)
    app.include_router(admin_test_cases.router)
    app.include_router(admin_contests.router)
    app.add_exception_handler(DataError, invalid_data)
    return app


app = create_app()
