"""Local demo mode opens the workshop APIs without a session and refuses production use."""

from fastapi.testclient import TestClient

from app.core.config import assert_demo_mode_allowed, demo_mode_enabled, settings
from app.main import app
from tests.owner_session import ensure_owner_session


def test_demo_mode_is_off_by_default() -> None:
    assert settings.local_demo_mode is False
    assert demo_mode_enabled() is False
    client = TestClient(app)
    response = client.get("/api/v1/demo-mode")
    assert response.status_code == 200
    assert response.json() == {"enabled": False}


def test_demo_mode_cannot_be_enabled_in_production(monkeypatch) -> None:
    monkeypatch.setattr(settings, "local_demo_mode", True)
    monkeypatch.setattr(settings, "app_env", "production")
    monkeypatch.setattr(settings, "cookie_secure", False)
    assert demo_mode_enabled() is False
    try:
        assert_demo_mode_allowed()
    except RuntimeError as exc:
        assert "production" in str(exc)
    else:
        raise AssertionError("Production accepted local demo mode.")


def test_demo_mode_apis_work_without_credentials(monkeypatch) -> None:
    monkeypatch.setattr(settings, "local_demo_mode", True)
    monkeypatch.setattr(settings, "app_env", "development")
    monkeypatch.setattr(settings, "cookie_secure", False)
    assert demo_mode_enabled() is True
    client = TestClient(app)
    ensure_owner_session(client)
    client.cookies.clear()
    assert client.get("/api/v1/demo-mode").json() == {"enabled": True}
    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["role"] == "owner"
    assert me.json()["must_change_password"] is False
    for path in (
        "/api/v1/dashboard",
        "/api/v1/enquiries",
        "/api/v1/pipeline",
        "/api/v1/products/catalogue",
        "/api/v1/inward",
        "/api/v1/billing",
        "/api/v1/complaints",
        "/api/v1/analytics",
        "/api/v1/setup",
        "/api/v1/settings/business",
    ):
        response = client.get(path)
        assert response.status_code == 200, (path, response.status_code, response.text)
    forecast = client.post("/api/v1/simulation/forecast", json={})
    assert forecast.status_code != 401
    assert forecast.status_code != 403
