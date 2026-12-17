"""business profile, supplier list, and location running costs

Revision ID: a91c4e2b7d33
Revises: c4e8a1b92d10
Create Date: 2026-12-16 10:40:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "a91c4e2b7d33"
down_revision: Union[str, Sequence[str], None] = "c4e8a1b92d10"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_ACTIONS = (
    "'user.created', 'user.updated', 'user.deactivated', 'user.reactivated', "
    "'user.role_changed', 'user.locations_changed', 'user.password_reset', "
    "'discount.updated', 'auth.login', 'auth.logout', 'auth.login_failed', "
    "'business.updated', 'business.logo_added', 'business.logo_removed', "
    "'gst.updated', 'location.created', 'location.updated', 'location.removed', "
    "'supplier.created', 'supplier.updated', 'setup.completed'"
)


def upgrade() -> None:
    op.add_column("locations", sa.Column("address", sa.Text(), server_default="", nullable=False))
    op.add_column("locations", sa.Column("distance_km", sa.Numeric(8, 2), nullable=True))
    op.add_column("locations", sa.Column("supplies_location_id", sa.Integer(), nullable=True))
    op.add_column("locations", sa.Column("rent_amount", sa.Integer(), server_default="0", nullable=False))
    op.add_column("locations", sa.Column("power_amount", sa.Integer(), server_default="0", nullable=False))
    op.add_column("locations", sa.Column("staff_amount", sa.Integer(), server_default="0", nullable=False))
    op.add_column("locations", sa.Column("other_amount", sa.Integer(), server_default="0", nullable=False))
    op.create_foreign_key(
        op.f("fk_locations_supplies_location_id_locations"),
        "locations",
        "locations",
        ["supplies_location_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_check_constraint("locations_rent_non_negative", "locations", "rent_amount >= 0")
    op.create_check_constraint("locations_power_non_negative", "locations", "power_amount >= 0")
    op.create_check_constraint("locations_staff_non_negative", "locations", "staff_amount >= 0")
    op.create_check_constraint("locations_other_non_negative", "locations", "other_amount >= 0")
    op.create_check_constraint(
        "locations_distance_non_negative",
        "locations",
        "distance_km IS NULL OR distance_km >= 0",
    )

    op.create_table(
        "business_profiles",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("dealer_setup_id", sa.Integer(), nullable=False),
        sa.Column("trade_name", sa.String(length=160), server_default="", nullable=False),
        sa.Column("legal_name", sa.String(length=160), server_default="", nullable=False),
        sa.Column("gstin", sa.String(length=15), server_default="", nullable=False),
        sa.Column("phone", sa.String(length=80), server_default="", nullable=False),
        sa.Column("email", sa.String(length=160), server_default="", nullable=False),
        sa.Column("address", sa.Text(), server_default="", nullable=False),
        sa.Column("logo", sa.Text(), nullable=True),
        sa.Column("short_code", sa.String(length=8), server_default="", nullable=False),
        sa.Column("gst_filing", sa.String(length=12), server_default="Monthly", nullable=False),
        sa.Column("ca_name", sa.String(length=120), server_default="", nullable=False),
        sa.Column("ca_email", sa.String(length=160), server_default="", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("gst_filing IN ('Monthly', 'Quarterly')", name=op.f("ck_business_profiles_gst_filing")),
        sa.ForeignKeyConstraint(
            ["dealer_setup_id"],
            ["dealer_setups.id"],
            name=op.f("fk_business_profiles_dealer_setup_id_dealer_setups"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_business_profiles")),
        sa.UniqueConstraint("dealer_setup_id", name=op.f("uq_business_profiles_dealer_setup_id")),
    )
    op.create_table(
        "suppliers",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("dealer_setup_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("gstin", sa.String(length=15), server_default="", nullable=False),
        sa.Column("contact", sa.String(length=120), server_default="", nullable=False),
        sa.Column("phone", sa.String(length=40), server_default="", nullable=False),
        sa.Column("email", sa.String(length=160), server_default="", nullable=False),
        sa.Column("credit_days", sa.Integer(), server_default="30", nullable=False),
        sa.Column("brands", postgresql.ARRAY(sa.String(length=16)), server_default=sa.text("'{}'"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("credit_days >= 0", name=op.f("ck_suppliers_credit_days_non_negative")),
        sa.CheckConstraint("char_length(name) >= 1", name=op.f("ck_suppliers_name_present")),
        sa.ForeignKeyConstraint(
            ["dealer_setup_id"],
            ["dealer_setups.id"],
            name=op.f("fk_suppliers_dealer_setup_id_dealer_setups"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_suppliers")),
    )
    op.create_index(op.f("ix_suppliers_dealer_setup_id"), "suppliers", ["dealer_setup_id"])
    op.execute(
        "CREATE UNIQUE INDEX uq_suppliers_dealer_name ON suppliers (dealer_setup_id, lower(name))"
    )
    op.execute("ALTER TABLE activity_log DROP CONSTRAINT IF EXISTS ck_activity_log_action")
    op.execute(
        "ALTER TABLE activity_log ADD CONSTRAINT ck_activity_log_action "
        f"CHECK (action IN ({_ACTIONS}))"
    )


def downgrade() -> None:
    # The previous check cannot store the settings events, and the access-control
    # downgrade drops this table. Remove those rows before restoring the old check.
    op.execute(
        "DELETE FROM activity_log WHERE action IN ("
        "'business.updated', 'business.logo_added', 'business.logo_removed', 'gst.updated', "
        "'location.created', 'location.updated', 'location.removed', "
        "'supplier.created', 'supplier.updated', 'setup.completed'"
        ")"
    )
    op.execute("ALTER TABLE activity_log DROP CONSTRAINT IF EXISTS ck_activity_log_action")
    op.execute(
        "ALTER TABLE activity_log ADD CONSTRAINT ck_activity_log_action CHECK (action IN ("
        "'user.created', 'user.updated', 'user.deactivated', 'user.reactivated', "
        "'user.role_changed', 'user.locations_changed', 'user.password_reset', "
        "'discount.updated', 'auth.login', 'auth.logout', 'auth.login_failed'"
        "))"
    )
    op.execute("DROP INDEX IF EXISTS uq_suppliers_dealer_name")
    op.drop_index(op.f("ix_suppliers_dealer_setup_id"), table_name="suppliers")
    op.drop_table("suppliers")
    op.drop_table("business_profiles")
    op.drop_constraint("locations_distance_non_negative", "locations", type_="check")
    op.drop_constraint("locations_other_non_negative", "locations", type_="check")
    op.drop_constraint("locations_staff_non_negative", "locations", type_="check")
    op.drop_constraint("locations_power_non_negative", "locations", type_="check")
    op.drop_constraint("locations_rent_non_negative", "locations", type_="check")
    op.drop_constraint(op.f("fk_locations_supplies_location_id_locations"), "locations", type_="foreignkey")
    op.drop_column("locations", "other_amount")
    op.drop_column("locations", "staff_amount")
    op.drop_column("locations", "power_amount")
    op.drop_column("locations", "rent_amount")
    op.drop_column("locations", "supplies_location_id")
    op.drop_column("locations", "distance_km")
    op.drop_column("locations", "address")
