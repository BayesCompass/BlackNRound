from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.db.session import engine
from app.main import app

client = TestClient(app)


def test_health_reports_a_live_database() -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body == {
        "status": "ok",
        "service": "black-n-round-api",
        "database": "ok",
    }
    assert "postgresql" not in response.text


def test_suite_is_not_connected_to_the_application_database() -> None:
    from tests.conftest import _APP_DB, _TEST_DB

    with engine.connect() as connection:
        current = connection.execute(text("SELECT current_database()")).scalar_one()
    assert current == _TEST_DB
    assert current == "black_n_round_pytest"
    assert current != _APP_DB
    assert current != "black_n_round_test"


def test_database_is_at_alembic_head() -> None:
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    head = ScriptDirectory.from_config(config).get_current_head()
    with engine.connect() as connection:
        current = connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
    assert current == head


def test_application_source_has_no_database_url() -> None:
    app_dir = Path(__file__).resolve().parents[1] / "app"
    for path in app_dir.rglob("*.py"):
        text_contents = path.read_text()
        assert "postgresql+psycopg://" not in text_contents
        assert "POSTGRES_PASSWORD" not in text_contents
