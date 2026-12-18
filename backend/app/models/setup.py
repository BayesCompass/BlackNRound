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
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class DealerSetup(Base):
    """One workshop setup. Later monthly books hang off this row."""

    __tablename__ = "dealer_setups"
    __table_args__ = (
        CheckConstraint("singleton_key IS TRUE", name="one_workshop"),
        CheckConstraint("status IN ('in_progress', 'completed')", name="status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    singleton_key: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true", unique=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="in_progress")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    steps: Mapped[list["OnboardingStep"]] = relationship(back_populates="dealer_setup")
    expenses: Mapped[list["RecurringExpense"]] = relationship(back_populates="dealer_setup")


class OnboardingStep(Base):
    """A setup step the dealer can leave and return to."""

    __tablename__ = "onboarding_steps"
    __table_args__ = (
        UniqueConstraint("dealer_setup_id", "step_key", name="uq_onboarding_steps_dealer_setup_id_step_key"),
        CheckConstraint("status IN ('pending', 'skipped', 'completed')", name="status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    dealer_setup_id: Mapped[int] = mapped_column(ForeignKey("dealer_setups.id", ondelete="CASCADE"), index=True)
    step_key: Mapped[str] = mapped_column(String(40), nullable=False)
    title: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[str] = mapped_column(String(240), nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="pending")
    skipped_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    dealer_setup: Mapped[DealerSetup] = relationship(back_populates="steps")


class RecurringExpense(Base):
    """Monthly expense template. It is not a posted transaction."""

    __tablename__ = "recurring_expenses"
    __table_args__ = (
        CheckConstraint("due_day >= 1 AND due_day <= 31", name="due_day_range"),
        CheckConstraint("payment_method IN ('bank', 'upi', 'cash', 'other')", name="payment_method"),
        CheckConstraint("amount IS NULL OR amount >= 0", name="amount_non_negative"),
        CheckConstraint("char_length(currency_code) = 3", name="currency_code"),
        Index("uq_recurring_expenses_dealer_lower_name", "dealer_setup_id", text("lower(name)"), unique=True),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    dealer_setup_id: Mapped[int] = mapped_column(ForeignKey("dealer_setups.id", ondelete="CASCADE"), index=True)
    code: Mapped[str | None] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    due_day: Mapped[int] = mapped_column(Integer, nullable=False)
    payment_method: Mapped[str] = mapped_column(String(20), nullable=False)
    currency_code: Mapped[str] = mapped_column(String(3), nullable=False, server_default="INR")
    is_optional: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    is_system: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    dealer_setup: Mapped[DealerSetup] = relationship(back_populates="expenses")
