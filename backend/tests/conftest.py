"""Point pytest at a separate database before the application engine is created.

The suite deletes CRM and dealer-setup rows in its setup. Those deletes must not
run against the application database named in .env.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from sqlalchemy import create_engine, text

_BACKEND_ROOT = Path(__file__).resolve().parents[1]
_REPO_ROOT = _BACKEND_ROOT.parent


def _database_url_from_file() -> str:
    for line in (_REPO_ROOT / ".env").read_text().splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        if key == "DATABASE_URL":
            return value.strip().strip('"').strip("'")
    raise RuntimeError("DATABASE_URL is not set in .env")


def _database_name(url: str) -> str:
    name = urlsplit(url).path.lstrip("/")
    if not name or not name.replace("_", "").isalnum():
        raise RuntimeError("The database name in DATABASE_URL is not a plain identifier.")
    return name


def _with_database(url: str, database: str) -> str:
    parts = urlsplit(url)
    return urlunsplit((parts.scheme, parts.netloc, f"/{database}", parts.query, parts.fragment))


_configured_url = os.environ.get("DATABASE_URL") or _database_url_from_file()
_configured_db = _database_name(_configured_url)
if _configured_db.endswith("_test"):
    _TEST_DB = _configured_db
    _APP_DB = _configured_db[: -len("_test")]
else:
    _APP_DB = _configured_db
    _TEST_DB = f"{_configured_db}_test"
if not _APP_DB or _TEST_DB == _APP_DB:
    raise RuntimeError("pytest refused to use the application database.")

os.environ["DATABASE_URL"] = _with_database(_configured_url, _TEST_DB)

_migration = subprocess.run(
    [sys.executable, "-m", "alembic", "upgrade", "head"],
    cwd=_BACKEND_ROOT,
    check=False,
)
if _migration.returncode != 0:
    raise RuntimeError(
        f"pytest could not migrate the isolated database {_TEST_DB}. "
        "Create that database with the same owner as the application database and run the tests again."
    )

# Setup tests replace the workshop row. Locations are removed with it, so the
# next run would otherwise start without the Shop row the migration inserts.
_repair = create_engine(os.environ["DATABASE_URL"])
with _repair.begin() as connection:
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
    return f"database: {_TEST_DB} (application database {_APP_DB} is not used)"
