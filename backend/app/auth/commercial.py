"""Discount and field rules from the single capability map.

No product, stock, or purchase route exists yet. Billing will call assert_discount
again when a bill is saved. Product responses will call redact_commercial_fields
so a counter payload has no cost or margin and an accounts payload keeps the
supplier amount.
"""

from decimal import Decimal

from sqlalchemy.orm import Session

from app.auth.errors import AuthFailure
from app.auth.permissions import capabilities_for
from app.models.access import DiscountLimits, User
from app.services.auth import reject_temporary_password

_COST_FIELDS = frozenset({"cost", "landing_cost", "gmroi", "stock_value"})
_MARGIN_FIELDS = frozenset({"margin", "selling_cost"})
_SUPPLIER_FIELDS = frozenset({"supplier_amount", "supplier_invoice"})


def assert_discount(db: Session, user: User, percent: Decimal) -> None:
    """Compare percent with the cap stored for this workshop, not a hardcoded default."""
    reject_temporary_password(user)
    limits = (
        db.query(DiscountLimits).filter(DiscountLimits.dealer_setup_id == user.dealer_setup_id).one_or_none()
    )
    if limits is None:
        raise AuthFailure(503, "Discount limits are not in the database.")
    cap = getattr(limits, f"{user.role}_percent")
    if percent < 0 or percent > cap:
        raise AuthFailure(403, "That discount is above your limit.")


def redact_commercial_fields(role: str, payload: dict[str, object]) -> dict[str, object]:
    """Drop fields the role's capabilities do not allow. Other keys stay."""
    capabilities = capabilities_for(role)
    hidden: set[str] = set()
    if not capabilities["see_cost"]:
        hidden.update(_COST_FIELDS)
    if not capabilities["see_margin"]:
        hidden.update(_MARGIN_FIELDS)
    if not capabilities["see_supplier_bills"]:
        hidden.update(_SUPPLIER_FIELDS)
    return {key: value for key, value in payload.items() if key not in hidden}
