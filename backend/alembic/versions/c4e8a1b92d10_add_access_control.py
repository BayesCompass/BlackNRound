"""add access control tables

Revision ID: c4e8a1b92d10
Revises: 5b47c01cdf29
Create Date: 2026-12-16 08:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c4e8a1b92d10"
down_revision: Union[str, Sequence[str], None] = "5b47c01cdf29"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


_KEEP_OWNER_ON_WRITE = """
CREATE FUNCTION users_keep_active_owner_on_write() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    -- Same row the future bootstrap locks. Concurrent owner changes queue here.
    PERFORM id FROM dealer_setups WHERE singleton_key IS TRUE FOR UPDATE;
    IF EXISTS (
        SELECT 1 FROM old_rows WHERE role = 'owner' AND is_active IS TRUE
    ) AND (
        SELECT count(*) FROM users WHERE role = 'owner' AND is_active IS TRUE
    ) < 1 THEN
        RAISE EXCEPTION 'The workshop must keep one active owner'
            USING ERRCODE = '23514';
    END IF;
    RETURN NULL;
END;
$$;
"""

_KEEP_OWNER_ON_INSERT = """
CREATE FUNCTION users_keep_active_owner_on_insert() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    PERFORM id FROM dealer_setups WHERE singleton_key IS TRUE FOR UPDATE;
    IF (
        SELECT count(*) FROM users WHERE role = 'owner' AND is_active IS TRUE
    ) < 1 THEN
        RAISE EXCEPTION 'The workshop must keep one active owner'
            USING ERRCODE = '23514';
    END IF;
    RETURN NULL;
END;
$$;
"""


def upgrade() -> None:
    """Add users, locations, sessions, discount caps, and the audit log."""
    op.create_table(
        "locations",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("dealer_setup_id", sa.Integer(), nullable=False),
        sa.Column("code", sa.String(length=40), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("location_type", sa.String(length=20), nullable=False),
        sa.Column("is_main", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("location_type IN ('store', 'godown')", name=op.f("ck_locations_location_type")),
        sa.CheckConstraint("char_length(name) >= 1", name=op.f("ck_locations_name_present")),
        sa.ForeignKeyConstraint(
            ["dealer_setup_id"],
            ["dealer_setups.id"],
            name=op.f("fk_locations_dealer_setup_id_dealer_setups"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_locations")),
        sa.UniqueConstraint("dealer_setup_id", "code", name="uq_locations_dealer_setup_id_code"),
    )
    op.create_index(op.f("ix_locations_dealer_setup_id"), "locations", ["dealer_setup_id"], unique=False)
    op.create_index(
        "uq_locations_one_main",
        "locations",
        ["dealer_setup_id"],
        unique=True,
        postgresql_where=sa.text("is_main"),
    )
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("dealer_setup_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("mobile", sa.String(length=10), nullable=False),
        sa.Column("email", sa.String(length=254), nullable=True),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("password_set_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("must_change_password", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("all_locations", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default="true", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("deactivated_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("role IN ('owner', 'manager', 'counter', 'accounts')", name=op.f("ck_users_role")),
        sa.CheckConstraint("mobile ~ '^[6-9][0-9]{9}$'", name=op.f("ck_users_mobile")),
        sa.CheckConstraint("char_length(name) BETWEEN 1 AND 120", name=op.f("ck_users_name_length")),
        sa.CheckConstraint("char_length(password_hash) > 0", name=op.f("ck_users_password_hash_present")),
        sa.CheckConstraint(
            "email IS NULL OR char_length(email) BETWEEN 3 AND 254",
            name=op.f("ck_users_email_length"),
        ),
        sa.ForeignKeyConstraint(
            ["dealer_setup_id"],
            ["dealer_setups.id"],
            name=op.f("fk_users_dealer_setup_id_dealer_setups"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
        sa.UniqueConstraint("mobile", name=op.f("uq_users_mobile")),
        sa.UniqueConstraint("email", name=op.f("uq_users_email")),
    )
    op.create_index(op.f("ix_users_dealer_setup_id"), "users", ["dealer_setup_id"], unique=False)
    op.create_table(
        "user_locations",
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("location_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["location_id"],
            ["locations.id"],
            name=op.f("fk_user_locations_location_id_locations"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_user_locations_user_id_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("user_id", "location_id", name=op.f("pk_user_locations")),
    )
    op.create_table(
        "user_sessions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("user_agent", sa.String(length=300), nullable=True),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_user_sessions_user_id_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_user_sessions")),
        sa.UniqueConstraint("token_hash", name=op.f("uq_user_sessions_token_hash")),
    )
    op.create_index(op.f("ix_user_sessions_user_id"), "user_sessions", ["user_id"], unique=False)
    op.create_table(
        "discount_limits",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("dealer_setup_id", sa.Integer(), nullable=False),
        sa.Column("owner_percent", sa.Numeric(precision=5, scale=2), server_default="15", nullable=False),
        sa.Column("manager_percent", sa.Numeric(precision=5, scale=2), server_default="10", nullable=False),
        sa.Column("counter_percent", sa.Numeric(precision=5, scale=2), server_default="5", nullable=False),
        sa.Column("accounts_percent", sa.Numeric(precision=5, scale=2), server_default="0", nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "owner_percent >= 0 AND owner_percent <= 100",
            name=op.f("ck_discount_limits_owner_percent_range"),
        ),
        sa.CheckConstraint(
            "manager_percent >= 0 AND manager_percent <= 100 AND manager_percent <= owner_percent",
            name=op.f("ck_discount_limits_manager_percent_range"),
        ),
        sa.CheckConstraint(
            "counter_percent >= 0 AND counter_percent <= 100 AND counter_percent <= owner_percent",
            name=op.f("ck_discount_limits_counter_percent_range"),
        ),
        sa.CheckConstraint("accounts_percent = 0", name=op.f("ck_discount_limits_accounts_percent_fixed")),
        sa.ForeignKeyConstraint(
            ["dealer_setup_id"],
            ["dealer_setups.id"],
            name=op.f("fk_discount_limits_dealer_setup_id_dealer_setups"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_discount_limits")),
        sa.UniqueConstraint("dealer_setup_id", name=op.f("uq_discount_limits_dealer_setup_id")),
    )
    op.create_table(
        "activity_log",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("dealer_setup_id", sa.Integer(), nullable=False),
        sa.Column("actor_user_id", sa.Integer(), nullable=True),
        sa.Column("action", sa.String(length=40), nullable=False),
        sa.Column("subject_user_id", sa.Integer(), nullable=True),
        sa.Column("detail", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "action IN ("
            "'user.created', 'user.updated', 'user.deactivated', 'user.reactivated', "
            "'user.role_changed', 'user.locations_changed', 'user.password_reset', "
            "'discount.updated', 'auth.login', 'auth.logout', 'auth.login_failed'"
            ")",
            name=op.f("ck_activity_log_action"),
        ),
        sa.ForeignKeyConstraint(
            ["actor_user_id"],
            ["users.id"],
            name=op.f("fk_activity_log_actor_user_id_users"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["dealer_setup_id"],
            ["dealer_setups.id"],
            name=op.f("fk_activity_log_dealer_setup_id_dealer_setups"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["subject_user_id"],
            ["users.id"],
            name=op.f("fk_activity_log_subject_user_id_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_activity_log")),
    )
    op.create_index(op.f("ix_activity_log_dealer_setup_id"), "activity_log", ["dealer_setup_id"], unique=False)
    op.create_index(op.f("ix_activity_log_actor_user_id"), "activity_log", ["actor_user_id"], unique=False)
    op.create_index(op.f("ix_activity_log_subject_user_id"), "activity_log", ["subject_user_id"], unique=False)
    op.create_index(op.f("ix_activity_log_created_at"), "activity_log", ["created_at"], unique=False)
    op.execute(_KEEP_OWNER_ON_WRITE)
    op.execute(_KEEP_OWNER_ON_INSERT)
    # PostgreSQL allows a transition table on one event only, so update and delete
    # each get a statement trigger. Both call the same function and take the same lock.
    op.execute(
        """
        CREATE TRIGGER users_one_active_owner_update
        AFTER UPDATE ON users
        REFERENCING OLD TABLE AS old_rows
        FOR EACH STATEMENT
        EXECUTE FUNCTION users_keep_active_owner_on_write()
        """
    )
    op.execute(
        """
        CREATE TRIGGER users_one_active_owner_delete
        AFTER DELETE ON users
        REFERENCING OLD TABLE AS old_rows
        FOR EACH STATEMENT
        EXECUTE FUNCTION users_keep_active_owner_on_write()
        """
    )
    op.execute(
        """
        CREATE TRIGGER users_one_active_owner_insert
        AFTER INSERT ON users
        FOR EACH STATEMENT
        EXECUTE FUNCTION users_keep_active_owner_on_insert()
        """
    )
    op.execute(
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


def downgrade() -> None:
    """Remove the access-control tables. Existing workshop data stays."""
    op.execute("DROP TRIGGER IF EXISTS users_one_active_owner_insert ON users")
    op.execute("DROP TRIGGER IF EXISTS users_one_active_owner_update ON users")
    op.execute("DROP TRIGGER IF EXISTS users_one_active_owner_delete ON users")
    op.execute("DROP TRIGGER IF EXISTS users_one_active_owner_write ON users")
    op.execute("DROP FUNCTION IF EXISTS users_keep_active_owner_on_insert()")
    op.execute("DROP FUNCTION IF EXISTS users_keep_active_owner_on_write()")
    op.drop_index(op.f("ix_activity_log_created_at"), table_name="activity_log")
    op.drop_index(op.f("ix_activity_log_subject_user_id"), table_name="activity_log")
    op.drop_index(op.f("ix_activity_log_actor_user_id"), table_name="activity_log")
    op.drop_index(op.f("ix_activity_log_dealer_setup_id"), table_name="activity_log")
    op.drop_table("activity_log")
    op.drop_table("discount_limits")
    op.drop_index(op.f("ix_user_sessions_user_id"), table_name="user_sessions")
    op.drop_table("user_sessions")
    op.drop_table("user_locations")
    op.drop_index(op.f("ix_users_dealer_setup_id"), table_name="users")
    op.drop_table("users")
    op.drop_index("uq_locations_one_main", table_name="locations")
    op.drop_index(op.f("ix_locations_dealer_setup_id"), table_name="locations")
    op.drop_table("locations")
