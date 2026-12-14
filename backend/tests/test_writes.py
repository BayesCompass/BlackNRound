from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_cross_site_write_is_refused() -> None:
    response = client.post("/api/v1/health", headers={"Sec-Fetch-Site": "cross-site"})
    assert response.status_code == 403
    assert response.json()["detail"] == "Cross-site requests are not allowed."


def test_write_without_sec_fetch_site_is_not_blocked() -> None:
    response = client.post("/api/v1/health")
    assert response.status_code != 403


def test_same_origin_write_is_not_blocked() -> None:
    response = client.post("/api/v1/health", headers={"Sec-Fetch-Site": "same-origin"})
    assert response.status_code != 403
