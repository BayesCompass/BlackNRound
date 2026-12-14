# Not a migration path

Do not add schema changes in this folder.

Alembic revisions belong in `backend/alembic/versions`. A second set of SQL files would drift from the SQLAlchemy models.

This directory exists so the project layout still has an obvious place for a one-off operational script that is not a schema revision. None are needed yet.
