from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, Text, func, text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

GST_FILING = ("Monthly", "Quarterly")
BRAND_IDS = ("MRF", "APL", "CEAT", "BS", "YK", "GY", "JK", "CON")


class BusinessProfile(Base):
    """The bill header and GST filing choice for the one workshop."""

    __tablename__ = "business_profiles"
    __table_args__ = (
        CheckConstraint("gst_filing IN ('Monthly', 'Quarterly')", name="gst_filing"),
        CheckConstraint("next_bill_number >= 1", name="next_bill_number"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    dealer_setup_id: Mapped[int] = mapped_column(
        ForeignKey("dealer_setups.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    trade_name: Mapped[str] = mapped_column(String(160), nullable=False, server_default="")
    legal_name: Mapped[str] = mapped_column(String(160), nullable=False, server_default="")
    gstin: Mapped[str] = mapped_column(String(15), nullable=False, server_default="")
    phone: Mapped[str] = mapped_column(String(80), nullable=False, server_default="")
    email: Mapped[str] = mapped_column(String(160), nullable=False, server_default="")
    address: Mapped[str] = mapped_column(Text, nullable=False, server_default="")
    logo: Mapped[str | None] = mapped_column(Text)
    short_code: Mapped[str] = mapped_column(String(8), nullable=False, server_default="")
    gst_filing: Mapped[str] = mapped_column(String(12), nullable=False, server_default="Monthly")
    ca_name: Mapped[str] = mapped_column(String(120), nullable=False, server_default="")
    ca_email: Mapped[str] = mapped_column(String(160), nullable=False, server_default="")
    bill_prefix: Mapped[str] = mapped_column(String(24), nullable=False, server_default="INV/")
    next_bill_number: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    bill_footer: Mapped[str] = mapped_column(String(240), nullable=False, server_default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class Supplier(Base):
    """A company the workshop buys from. Inward uses this list once that module exists."""

    __tablename__ = "suppliers"

    id: Mapped[int] = mapped_column(primary_key=True)
    dealer_setup_id: Mapped[int] = mapped_column(
        ForeignKey("dealer_setups.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    gstin: Mapped[str] = mapped_column(String(15), nullable=False, server_default="")
    contact: Mapped[str] = mapped_column(String(120), nullable=False, server_default="")
    phone: Mapped[str] = mapped_column(String(40), nullable=False, server_default="")
    email: Mapped[str] = mapped_column(String(160), nullable=False, server_default="")
    credit_days: Mapped[int] = mapped_column(Integer, nullable=False, server_default="30")
    brands: Mapped[list[str]] = mapped_column(ARRAY(String(16)), nullable=False, server_default=text("'{}'"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
