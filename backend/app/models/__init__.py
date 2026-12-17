"""SQLAlchemy models registered for Alembic autogenerate."""

from app.models.access import ActivityLog, DiscountLimits, Location, User, UserLocation, UserSession
from app.models.inventory import (
    CashExpense,
    PurchaseInvoice,
    PurchaseLine,
    StockLot,
    StockMovement,
    SupplierCreditNote,
    SupplierPayment,
)
from app.models.crm import CrmSettings, Enquiry, EnquiryCall, PipelineAccount, PipelineCall
from app.models.products import (
    BrandDiscount,
    CatalogueBrand,
    FreeServiceRule,
    GstCategory,
    GstRateHistory,
    PriceVersion,
    Product,
    Scheme,
    ServicePrice,
    TyreSize,
)
from app.models.settings import BusinessProfile, Supplier
from app.models.setup import DealerSetup, OnboardingStep, RecurringExpense

__all__ = [
    "ActivityLog",
    "CashExpense",
    "PurchaseInvoice",
    "PurchaseLine",
    "StockLot",
    "StockMovement",
    "SupplierCreditNote",
    "SupplierPayment",
    "BrandDiscount",
    "BusinessProfile",
    "CatalogueBrand",
    "FreeServiceRule",
    "GstCategory",
    "GstRateHistory",
    "PriceVersion",
    "Product",
    "Scheme",
    "ServicePrice",
    "TyreSize",
    "CrmSettings",
    "DealerSetup",
    "DiscountLimits",
    "Enquiry",
    "EnquiryCall",
    "Location",
    "OnboardingStep",
    "PipelineAccount",
    "PipelineCall",
    "RecurringExpense",
    "Supplier",
    "User",
    "UserLocation",
    "UserSession",
]
