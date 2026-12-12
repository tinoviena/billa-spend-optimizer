from datetime import date
from decimal import Decimal
from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.db.deps import get_repository
from app.db.repository import SqlAlchemyRepository
from app.domain.models import Receipt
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


def test_receipt_api_reads_from_durable_repository(monkeypatch) -> None:
    monkeypatch.setenv("DEV_AUTH_BYPASS", "true")
    monkeypatch.setenv("DEV_AUTH_EMAIL", "dev@example.invalid")
    get_settings.cache_clear()
    repository = SqlAlchemyRepository("sqlite:///:memory:")
    receipt = Receipt(
        id=uuid4(),
        owner_id="dev:dev@example.invalid",
        source_filename="receipt.pdf",
        file_sha256="api-test-hash",
        receipt_date=date(2026, 11, 1),
        total_amount=Decimal("4.20"),
    )
    repository.add_receipt(receipt)
    app.dependency_overrides[get_repository] = lambda: repository
    try:
        response = TestClient(app).get("/api/v1/receipts")
    finally:
        app.dependency_overrides.clear()
        get_settings.cache_clear()
    assert response.status_code == 200
    assert response.json()[0]["total_amount"] == "4.20"
