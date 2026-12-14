"""Baseline. No application tables yet.

Revision ID: 0001_baseline
Revises:
Create Date: 2026-12-14

"""

from collections.abc import Sequence

revision: str = "0001_baseline"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Record that Alembic is the schema path. Business tables come in later milestones."""


def downgrade() -> None:
    """Drop the baseline marker. There are no application tables to remove."""
