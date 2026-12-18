"""Catalogue, prices, discounts, schemes, and service rates.

Stock is not stored on these rows. Shared lots in inventory.py reference products.id.
"""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, ForeignKey, Integer, Numeric, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

BRANDS = (
    ("MRF", "MRF", "#579bfc"),
    ("APL", "Apollo", "#a25ddc"),
    ("CEAT", "CEAT", "#fdab3d"),
    ("BS", "Bridgestone", "#225091"),
    ("YK", "Yokohama", "#ff5ac4"),
    ("GY", "Goodyear", "#ffcb00"),
    ("JK", "JK Tyre", "#bb3354"),
    ("CON", "Continental", "#7f5347"),
    ("MIC", "Michelin", "#27509b"),
    ("HK", "Hankook", "#e31c23"),
)
SPEED_RATINGS = ("Q", "R", "S", "T", "H", "V", "W")
GST_CATEGORIES = (
    ("car", "Car / SUV tyres", "40111010", Decimal("18"), False),
    ("2w", "Two-wheeler tyres", "4011 40", Decimal("18"), False),
    ("truck", "Bus / truck tyres", "4011 20", Decimal("18"), False),
    ("tractor", "Tractor tyres", "4011 70", Decimal("5"), False),
    ("cycle", "Bicycle tyres", "4011 50", Decimal("5"), False),
    ("tubetr", "Tractor tubes", "4013 90 49", Decimal("5"), False),
    ("tube", "Other tubes and flaps", "4013", Decimal("18"), False),
    ("retread", "Retreaded tyres", "4012", Decimal("18"), False),
    ("retreadtr", "Retreaded tractor tyres", "4012", Decimal("5"), False),
    ("svc", "Services: alignment, balancing, fitment, repair", "998714", Decimal("18"), True),
)


class GstCategory(Base):
    __tablename__ = "gst_categories"
    __table_args__ = (
        UniqueConstraint("dealer_setup_id", "code", name="uq_gst_categories_dealer_code"),
        CheckConstraint("rate >= 0 AND rate <= 40", name="rate"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    dealer_setup_id: Mapped[int] = mapped_column(ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False)
    code: Mapped[str] = mapped_column(String(16), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    hsn: Mapped[str] = mapped_column(String(32), nullable=False)
    rate: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    effective_from: Mapped[str] = mapped_column(String(80), nullable=False, server_default="22 Sep 2025")
    is_service: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")


class GstRateHistory(Base):
    __tablename__ = "gst_rate_history"

    id: Mapped[int] = mapped_column(primary_key=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("gst_categories.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    hsn: Mapped[str] = mapped_column(String(32), nullable=False)
    rate: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    effective_from: Mapped[str] = mapped_column(String(80), nullable=False)
    replaced_on: Mapped[date] = mapped_column(Date, nullable=False)


class CatalogueBrand(Base):
    __tablename__ = "catalogue_brands"
    __table_args__ = (UniqueConstraint("dealer_setup_id", "code", name="uq_catalogue_brands_dealer_code"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    dealer_setup_id: Mapped[int] = mapped_column(ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False)
    code: Mapped[str] = mapped_column(String(8), nullable=False)
    name: Mapped[str] = mapped_column(String(40), nullable=False)
    color: Mapped[str] = mapped_column(String(16), nullable=False)
    tread: Mapped[str] = mapped_column(String(80), nullable=False, server_default="")
    warranty_years: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    claimed_km: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    line_name: Mapped[str] = mapped_column(String(80), nullable=False, server_default="")


class TyreSize(Base):
    __tablename__ = "tyre_sizes"
    __table_args__ = (UniqueConstraint("dealer_setup_id", "label", name="uq_tyre_sizes_dealer_label"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    dealer_setup_id: Mapped[int] = mapped_column(ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False)
    label: Mapped[str] = mapped_column(String(32), nullable=False)
    required_load: Mapped[int] = mapped_column(Integer, nullable=False)
    required_speed: Mapped[str] = mapped_column(String(2), nullable=False)


class Product(Base):
    __tablename__ = "products"
    __table_args__ = (
        UniqueConstraint("dealer_setup_id", "brand_id", "size_id", "pattern_key", name="uq_products_identity"),
        UniqueConstraint("dealer_setup_id", "sku", name="uq_products_dealer_sku"),
        CheckConstraint("load_index > 0", name="load_index"),
        CheckConstraint(
            "(invoice_price IS NULL OR invoice_price >= 0) AND (rsp_price IS NULL OR rsp_price >= 0) "
            "AND (selling_price IS NULL OR selling_price >= 0) AND (basic_dealer_price IS NULL OR basic_dealer_price >= 0) "
            "AND (mrp IS NULL OR mrp >= 0)",
            name="prices",
        ),
        CheckConstraint("incentive >= 0", name="incentive"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    dealer_setup_id: Mapped[int] = mapped_column(ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False)
    brand_id: Mapped[int] = mapped_column(ForeignKey("catalogue_brands.id", ondelete="RESTRICT"), nullable=False)
    size_id: Mapped[int] = mapped_column(ForeignKey("tyre_sizes.id", ondelete="RESTRICT"), nullable=False)
    pattern: Mapped[str] = mapped_column(String(40), nullable=False)
    pattern_key: Mapped[str] = mapped_column(String(40), nullable=False)
    load_index: Mapped[int] = mapped_column(Integer, nullable=False)
    speed_rating: Mapped[str] = mapped_column(String(2), nullable=False)
    gst_code: Mapped[str] = mapped_column(String(16), nullable=False)
    sku: Mapped[str | None] = mapped_column(String(32))
    hsn: Mapped[str | None] = mapped_column(String(32))
    extra_load: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    basic_dealer_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    invoice_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    rsp_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    mrp: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    selling_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    incentive: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, server_default="0")
    incentive_on_bill: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    added_by_shop: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
    unit_of_measure: Mapped[str] = mapped_column(String(12), nullable=False, server_default="NOS")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class BrandDiscount(Base):
    """A general or product discount. Value 0 means the row is unused."""

    __tablename__ = "brand_discounts"
    __table_args__ = (CheckConstraint("value >= 0", name="value"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    dealer_setup_id: Mapped[int] = mapped_column(ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False)
    brand_id: Mapped[int] = mapped_column(ForeignKey("catalogue_brands.id", ondelete="CASCADE"), nullable=False)
    kind: Mapped[str] = mapped_column(String(8), nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    mode: Mapped[str] = mapped_column(String(8), nullable=False)
    value: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, server_default="0")
    unit: Mapped[str] = mapped_column(String(16), nullable=False)
    applies_to: Mapped[str] = mapped_column(String(80), nullable=False, server_default="All SKUs")
    condition: Mapped[str] = mapped_column(String(160), nullable=False, server_default="")
    get_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    starts_on: Mapped[date | None] = mapped_column(Date)
    ends_on: Mapped[date | None] = mapped_column(Date)


class PriceVersion(Base):
    __tablename__ = "price_versions"
    __table_args__ = (UniqueConstraint("brand_id", "version", name="uq_price_versions_brand_version"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    dealer_setup_id: Mapped[int] = mapped_column(ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False)
    brand_id: Mapped[int] = mapped_column(ForeignKey("catalogue_brands.id", ondelete="CASCADE"), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    effective_on: Mapped[date] = mapped_column(Date, nullable=False)
    file_name: Mapped[str] = mapped_column(String(160), nullable=False, server_default="Entered in the shop")
    approved_by: Mapped[str] = mapped_column(String(120), nullable=False, server_default="")


class PriceVersionLine(Base):
    """Supplier reference prices and the selling price stored with one price-list version."""

    __tablename__ = "price_version_lines"
    __table_args__ = (
        UniqueConstraint("version_id", "product_id", name="uq_price_version_lines_version_product"),
        CheckConstraint(
            "(invoice_price IS NULL OR invoice_price >= 0) AND (rsp_price IS NULL OR rsp_price >= 0) "
            "AND (selling_price IS NULL OR selling_price >= 0) AND (basic_dealer_price IS NULL OR basic_dealer_price >= 0) "
            "AND (mrp IS NULL OR mrp >= 0)",
            name="prices",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    version_id: Mapped[int] = mapped_column(ForeignKey("price_versions.id", ondelete="CASCADE"), nullable=False)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    basic_dealer_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    invoice_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    rsp_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    mrp: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    selling_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))


class Scheme(Base):
    __tablename__ = "schemes"
    __table_args__ = (CheckConstraint("target >= 0 AND benefit_value >= 0 AND received >= 0", name="amounts"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    dealer_setup_id: Mapped[int] = mapped_column(ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False)
    brand_id: Mapped[int] = mapped_column(ForeignKey("catalogue_brands.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    starts_on: Mapped[date] = mapped_column(Date, nullable=False)
    ends_on: Mapped[date] = mapped_column(Date, nullable=False)
    target_type: Mapped[str] = mapped_column(String(16), nullable=False)
    target: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    benefit_type: Mapped[str] = mapped_column(String(16), nullable=False)
    benefit_value: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, server_default="0")
    gift: Mapped[str] = mapped_column(String(80), nullable=False, server_default="")
    last_year_achieved: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, server_default="0")
    received: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class ServicePrice(Base):
    __tablename__ = "service_prices"
    __table_args__ = (UniqueConstraint("dealer_setup_id", "name", name="uq_service_prices_dealer_name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    dealer_setup_id: Mapped[int] = mapped_column(ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(String(40), nullable=False)
    unit: Mapped[str] = mapped_column(String(20), nullable=False)
    by_class: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    flat_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, server_default="0")
    hatch: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, server_default="0")
    sedan: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, server_default="0")
    muv: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, server_default="0")
    suv: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, server_default="0")


class FreeServiceRule(Base):
    __tablename__ = "free_service_rules"
    __table_args__ = (UniqueConstraint("dealer_setup_id", name="uq_free_service_rules_dealer"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    dealer_setup_id: Mapped[int] = mapped_column(ForeignKey("dealer_setups.id", ondelete="CASCADE"), nullable=False)
    min_tyres: Mapped[int] = mapped_column(Integer, nullable=False, server_default="4")
    follow_up_days: Mapped[int] = mapped_column(Integer, nullable=False, server_default="30")
    services: Mapped[list[str]] = mapped_column(ARRAY(String(40)), nullable=False, server_default="{}")
