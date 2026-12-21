"""Point pytest at black_n_round_pytest before the application engine is created.

The suite deletes and rewrites rows. Those writes must not run against the
protected database black_n_round or the validation database black_n_round_test.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit

from sqlalchemy import create_engine, text

_BACKEND_ROOT = Path(__file__).resolve().parents[1]
_REPO_ROOT = _BACKEND_ROOT.parent
_PYTEST_DB = "black_n_round_pytest"
_FORBIDDEN_DBS = {"black_n_round", "black_n_round_test"}
_APP_DB = "black_n_round"
_TEST_DB = _PYTEST_DB


def _test_database_url_from_file() -> str:
    env_path = _REPO_ROOT / ".env"
    if not env_path.exists():
        return ""
    for line in env_path.read_text().splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        if key == "TEST_DATABASE_URL":
            return value.strip().strip('"').strip("'")
    return ""


def _database_name(url: str) -> str:
    name = urlsplit(url).path.lstrip("/")
    if not name or not name.replace("_", "").isalnum():
        raise RuntimeError("The database name in TEST_DATABASE_URL is not a plain identifier.")
    return name


def _require_pytest_database(url: str) -> str:
    name = _database_name(url)
    if name in _FORBIDDEN_DBS or name != _PYTEST_DB:
        raise RuntimeError(
            f"Pytest refused database {name!r}. TEST_DATABASE_URL must name {_PYTEST_DB}."
        )
    return name


_configured_url = os.environ.get("TEST_DATABASE_URL", "").strip() or _test_database_url_from_file()
if not _configured_url:
    raise RuntimeError(
        "TEST_DATABASE_URL is not set. Pytest will not fall back to DATABASE_URL or another database."
    )

_require_pytest_database(_configured_url)

_probe = create_engine(_configured_url)
with _probe.connect() as connection:
    _connected = connection.execute(text("SELECT current_database()")).scalar_one()
_probe.dispose()
if _connected in _FORBIDDEN_DBS or _connected != _PYTEST_DB:
    raise RuntimeError(
        f"Pytest connected to {_connected!r}. Refusing to migrate or run tests."
    )

os.environ["DATABASE_URL"] = _configured_url
os.environ["TEST_DATABASE_URL"] = _configured_url
# The suite checks signed-in role rules. Local demo mode is enabled only inside its own tests.
os.environ["LOCAL_DEMO_MODE"] = "false"
os.environ["APP_ENV"] = "test"

_migration_env = os.environ.copy()
_migration_env["DATABASE_URL"] = _configured_url
_migration = subprocess.run(
    [sys.executable, "-m", "alembic", "upgrade", "head"],
    cwd=_BACKEND_ROOT,
    env=_migration_env,
    check=False,
)
if _migration.returncode != 0:
    raise RuntimeError(
        f"pytest could not migrate the isolated database {_TEST_DB}. "
        "Create that database with the same owner as the application database and run the tests again."
    )

# Setup tests replace the workshop row. Locations are removed with it, so the
# next run would otherwise start without the Shop row the migration inserts.
_repair = create_engine(_configured_url)
with _repair.begin() as connection:
    _after = connection.execute(text("SELECT current_database()")).scalar_one()
    if _after != _PYTEST_DB:
        raise RuntimeError(f"Pytest repair connected to {_after!r}. Refusing to continue.")
    connection.execute(
        text(
            """
            INSERT INTO locations (dealer_setup_id, code, name, location_type, is_main, is_active)
            SELECT id, 'SHOP', 'Shop', 'store', true, true
            FROM dealer_setups
            WHERE NOT EXISTS (
                SELECT 1 FROM locations AS existing
                WHERE existing.dealer_setup_id = dealer_setups.id AND existing.code = 'SHOP'
            )
            """
        )
    )
_repair.dispose()


def pytest_report_header(config: object) -> str:
    return (
        f"database: {_TEST_DB} "
        f"(protected database {_APP_DB} and validation database black_n_round_test are not used)"
    )
