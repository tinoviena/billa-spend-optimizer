from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import app


def test_healthz() -> None:
    response = TestClient(app).get("/healthz")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_auth_bypass_is_explicit(monkeypatch) -> None:
    monkeypatch.setenv("DEV_AUTH_BYPASS", "true")
    monkeypatch.setenv("DEV_AUTH_EMAIL", "dev@example.invalid")
    get_settings.cache_clear()
    response = TestClient(app).get("/api/v1/auth/me")
    assert response.status_code == 200
    get_settings.cache_clear()
