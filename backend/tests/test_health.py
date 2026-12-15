from fastapi.testclient import TestClient

from app.api import health
from app.config import Settings, get_settings
from app.main import create_app


def make_client(settings: Settings | None = None) -> TestClient:
    app = create_app()
    if settings is not None:
        app.dependency_overrides[get_settings] = lambda: settings
    return TestClient(app)


def test_liveness_is_ok_without_dependencies():
    response = make_client().get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readiness_reports_down_when_dependencies_unreachable():
    # Port 1 on localhost: nothing listens there, so both checks fail fast.
    unreachable = Settings(
        database_url="postgresql+psycopg://x:x@127.0.0.1:1/x",
        redis_url="redis://127.0.0.1:1/0",
        dependency_timeout_seconds=1,
    )
    response = make_client(unreachable).get("/health/ready")
    assert response.status_code == 503
    assert response.json() == {
        "status": "unavailable",
        "checks": {"database": "down", "redis": "down"},
    }


def test_readiness_ok_when_all_checks_pass(monkeypatch):
    monkeypatch.setattr(health, "check_database", lambda s: True)
    monkeypatch.setattr(health, "check_redis", lambda s: True)
    response = make_client().get("/health/ready")
    assert response.status_code == 200
    assert response.json()["checks"] == {"database": "ok", "redis": "ok"}


def test_readiness_names_the_failing_dependency(monkeypatch):
    monkeypatch.setattr(health, "check_database", lambda s: True)
    monkeypatch.setattr(health, "check_redis", lambda s: False)
    response = make_client().get("/health/ready")
    assert response.status_code == 503
    assert response.json()["checks"] == {"database": "ok", "redis": "down"}
