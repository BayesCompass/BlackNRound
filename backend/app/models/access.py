from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

USER_ROLES = ("owner", "manager", "counter", "accounts")
LOCATION_TYPES = ("store", "godown")
ACTIVITY_ACTIONS = (
    "user.created",
    "user.updated",
    "user.deactivated",
    "user.reactivated",
    "user.role_changed",
    "user.locations_changed",
    "user.password_reset",
    "discount.updated",
    "auth.login",
    "auth.logout",
    "auth.login_failed",
    "business.updated",
    "business.logo_added",
    "business.logo_removed",
    "gst.updated",
    "location.created",
    "location.updated",
    "location.removed",
    "supplier.created",
    "supplier.updated",
    "setup.completed",
    "product.created",
    "product.prices_updated",
    "product.discounts_updated",
    "product.scheme_created",
    "product.gst_updated",
    "product.services_updated",
    "inward.posted",
    "inward.payment_recorded",
    "inward.credit_note_recorded",
    "inward.expense_added",
    "billing.posted",
    "billing.lost_sale",
    "complaint.created",
    "complaint.updated",
    "opening.posted",
    "purchase_order.created",
    "purchase_order.updated",
    "purchase_order.payment",
    "sales_order.created",
    "sales_order.updated",
    "sales_order.payment",
    "sales_order.emailed",
    "sales_order.billed",
    "billing.rules_updated",
)


def _sql_in(column: str, values: tuple[str, ...]) -> str:
    quoted = ", ".join(f"'{value}'" for value in values)
    return f"{column} IN ({quoted})"


class Location(Base):
    """A store or godown belonging to the one workshop."""

    __tablename__ = "locations"
    __table_args__ = (
        UniqueConstraint("dealer_setup_id", "code", name="uq_locations_dealer_setup_id_code"),
        CheckConstraint(_sql_in("location_type", LOCATION_TYPES), name="location_type"),
        CheckConstraint("char_length(name) >= 1", name="name_present"),
        Index(
            "uq_locations_one_main",
            "dealer_setup_id",
            unique=True,
            postgresql_where=text("is_main"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    dealer_setup_id: Mapped[int] = mapped_column(
        ForeignKey("dealer_setups.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    code: Mapped[str] = mapped_column(String(40), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    location_type: Mapped[str] = mapped_column(String(20), nullable=False)
    is_main: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
    address: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    distance_km: Mapped[Decimal | None] = mapped_column(Numeric(8, 2))
    supplies_location_id: Mapped[int | None] = mapped_column(ForeignKey("locations.id", ondelete="SET NULL"))
    rent_amount: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    power_amount: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    staff_amount: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    other_amount: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class User(Base):
    """A person who can sign in. Rows are deactivated, not deleted, once an owner exists."""

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(_sql_in("role", USER_ROLES), name="role"),
        CheckConstraint("mobile ~ '^[6-9][0-9]{9}$'", name="mobile"),
        CheckConstraint("char_length(name) BETWEEN 1 AND 120", name="name_length"),
        CheckConstraint("char_length(password_hash) > 0", name="password_hash_present"),
        CheckConstraint("email IS NULL OR char_length(email) BETWEEN 3 AND 254", name="email_length"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    dealer_setup_id: Mapped[int] = mapped_column(
        ForeignKey("dealer_setups.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    mobile: Mapped[str] = mapped_column(String(10), nullable=False, unique=True)
    email: Mapped[str | None] = mapped_column(String(254), unique=True)
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    password_set_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    must_change_password: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    all_locations: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    deactivated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class UserLocation(Base):
    """Locations a user may work in when they are not assigned to all of them."""

    __tablename__ = "user_locations"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), primary_key=True)
    location_id: Mapped[int] = mapped_column(ForeignKey("locations.id", ondelete="RESTRICT"), primary_key=True)


class UserSession(Base):
    """A hashed sign-in token. The raw token is never stored."""

    __tablename__ = "user_sessions"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    user_agent: Mapped[str | None] = mapped_column(String(300))


class DiscountLimits(Base):
    """One row of discount caps for the workshop. Accounts stays at zero."""

    __tablename__ = "discount_limits"
    __table_args__ = (
        CheckConstraint("owner_percent >= 0 AND owner_percent <= 100", name="owner_percent_range"),
        CheckConstraint(
            "manager_percent >= 0 AND manager_percent <= 100 AND manager_percent <= owner_percent",
            name="manager_percent_range",
        ),
        CheckConstraint(
            "counter_percent >= 0 AND counter_percent <= 100 AND counter_percent <= owner_percent",
            name="counter_percent_range",
        ),
        CheckConstraint("accounts_percent = 0", name="accounts_percent_fixed"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    dealer_setup_id: Mapped[int] = mapped_column(
        ForeignKey("dealer_setups.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    owner_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, server_default="15")
    manager_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, server_default="10")
    counter_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, server_default="5")
    accounts_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, server_default="0")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class ActivityLog(Base):
    """Append-only record of staff and sign-in changes. It does not store secrets."""

    __tablename__ = "activity_log"
    __table_args__ = (CheckConstraint(_sql_in("action", ACTIVITY_ACTIONS), name="action"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    dealer_setup_id: Mapped[int] = mapped_column(
        ForeignKey("dealer_setups.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    actor_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    action: Mapped[str] = mapped_column(String(40), nullable=False)
    subject_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    detail: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        index=True,
    )
