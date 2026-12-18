"""Call outcomes recorded from Analytics → Customers."""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

CALL_OUTCOMES = ("Booked visit", "Interested", "Not now", "No answer")


class AnalyticsCallLog(Base):
    __tablename__ = "analytics_call_logs"
    __table_args__ = (UniqueConstraint("dealer_setup_id", "call_key", name="uq_analytics_call_logs_dealer_key"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    dealer_setup_id: Mapped[int] = mapped_column(ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False)
    call_key: Mapped[str] = mapped_column(String(80), nullable=False)
    outcome: Mapped[str] = mapped_column(String(20), nullable=False)
    actor_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    logged_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
