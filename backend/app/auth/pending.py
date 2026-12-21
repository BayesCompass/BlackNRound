"""Every /api/v1 route is classified here. A route missing from this file fails the suite.

Public routes have no session. Session routes accept a signed-in user, including one who
still has a temporary password. Module and role routes call the permission dependencies.
"""

from app.auth.permissions import SETUP_READ_ROLES, SETUP_WRITE_ROLES, roles_with_action

PUBLIC_ROUTES: frozenset[tuple[str, str]] = frozenset(
    {
        ("GET", "/api/v1/health"),
        ("GET", "/api/v1/demo-mode"),
        ("GET", "/api/v1/auth/bootstrap-status"),
        ("POST", "/api/v1/auth/bootstrap"),
        ("POST", "/api/v1/auth/login"),
    }
)

SESSION_ROUTES: frozenset[tuple[str, str]] = frozenset(
    {
        ("POST", "/api/v1/auth/logout"),
        ("GET", "/api/v1/auth/me"),
        ("POST", "/api/v1/auth/change-password"),
    }
)

MODULE_ROUTES: dict[tuple[str, str], str] = {
    ("GET", "/api/v1/enquiries"): "crm",
    ("POST", "/api/v1/enquiries"): "crm",
    ("POST", "/api/v1/enquiries/{enquiry_id}/mark-called"): "crm",
    ("POST", "/api/v1/enquiries/{enquiry_id}/calls"): "crm",
    ("GET", "/api/v1/pipeline"): "crm",
    ("POST", "/api/v1/pipeline/accounts"): "crm",
    ("POST", "/api/v1/pipeline/accounts/{account_id}/calls"): "crm",
    ("PATCH", "/api/v1/pipeline/accounts/{account_id}"): "crm",
    ("PATCH", "/api/v1/pipeline/settings"): "crm",
    ("POST", "/api/v1/simulation/forecast"): "simulation",
    ("POST", "/api/v1/simulation/buy-ahead"): "simulation",
    ("GET", "/api/v1/products/catalogue"): "products",
    ("GET", "/api/v1/inward"): "inward",
    ("GET", "/api/v1/inward/documents/{document_id}/file"): "inward",
    ("GET", "/api/v1/orders"): "inward",
    ("GET", "/api/v1/orders/customers"): "inward",
    ("GET", "/api/v1/orders/purchase/{order_id}/receive"): "inward",
    ("POST", "/api/v1/orders/sales/{order_id}/bill"): "billing",
    ("GET", "/api/v1/dashboard"): "dashboard",
    ("GET", "/api/v1/billing"): "billing",
    ("GET", "/api/v1/billing/customer-search"): "billing",
    ("GET", "/api/v1/billing/customer-records/{customer_id}"): "billing",
    ("GET", "/api/v1/billing/customers/{customer_id}/intelligence"): "billing",
    ("GET", "/api/v1/billing/customers/{phone}"): "billing",
    ("GET", "/api/v1/billing/purchase-history"): "billing",
    ("GET", "/api/v1/billing/vehicles/{vehicle_no}"): "billing",
    ("GET", "/api/v1/billing/bills"): "billing",
    ("POST", "/api/v1/billing/bills"): "billing",
    ("GET", "/api/v1/billing/bills/{bill_id}"): "billing",
    ("POST", "/api/v1/billing/lost-sales"): "billing",
    ("GET", "/api/v1/complaints"): "complaints",
    ("GET", "/api/v1/complaints/customers"): "complaints",
    ("GET", "/api/v1/complaints/purchase-history"): "complaints",
    ("GET", "/api/v1/analytics"): "analytics",
    ("POST", "/api/v1/analytics/calls"): "analytics",
    ("GET", "/api/v1/accounts/gst"): "accounts",
    ("PUT", "/api/v1/accounts/gst"): "accounts",
    ("POST", "/api/v1/complaints"): "complaints",
    ("PATCH", "/api/v1/complaints/{complaint_id}"): "complaints",
}

ROLE_ROUTES: dict[tuple[str, str], tuple[str, ...]] = {
    ("GET", "/api/v1/setup"): SETUP_READ_ROLES,
    ("PATCH", "/api/v1/setup/expenses/{expense_id}"): SETUP_WRITE_ROLES,
    ("POST", "/api/v1/setup/expenses"): SETUP_WRITE_ROLES,
    ("DELETE", "/api/v1/setup/expenses/{expense_id}"): SETUP_WRITE_ROLES,
    ("POST", "/api/v1/setup/steps/{step_key}/skip"): SETUP_WRITE_ROLES,
    ("POST", "/api/v1/setup/steps/{step_key}/resume"): SETUP_WRITE_ROLES,
    ("POST", "/api/v1/setup/steps/{step_key}/complete"): SETUP_WRITE_ROLES,
    ("GET", "/api/v1/users"): SETUP_WRITE_ROLES,
    ("POST", "/api/v1/users"): SETUP_WRITE_ROLES,
    ("PATCH", "/api/v1/users/{user_id}"): SETUP_WRITE_ROLES,
    ("POST", "/api/v1/users/{user_id}/reset-password"): SETUP_WRITE_ROLES,
    ("GET", "/api/v1/locations"): SETUP_WRITE_ROLES,
    ("POST", "/api/v1/locations"): SETUP_WRITE_ROLES,
    ("PATCH", "/api/v1/locations/{location_id}"): SETUP_WRITE_ROLES,
    ("GET", "/api/v1/settings/discount-limits"): SETUP_WRITE_ROLES,
    ("PUT", "/api/v1/settings/discount-limits"): SETUP_WRITE_ROLES,
    ("GET", "/api/v1/settings/billing-rules"): SETUP_WRITE_ROLES,
    ("PUT", "/api/v1/settings/billing-rules"): SETUP_WRITE_ROLES,
    ("GET", "/api/v1/activity"): SETUP_WRITE_ROLES,
    ("DELETE", "/api/v1/locations/{location_id}"): SETUP_WRITE_ROLES,
    ("GET", "/api/v1/settings/business"): SETUP_WRITE_ROLES,
    ("PUT", "/api/v1/settings/business"): SETUP_WRITE_ROLES,
    ("PUT", "/api/v1/settings/gst"): SETUP_WRITE_ROLES,
    ("PUT", "/api/v1/settings/logo"): SETUP_WRITE_ROLES,
    ("DELETE", "/api/v1/settings/logo"): SETUP_WRITE_ROLES,
    ("POST", "/api/v1/settings/wizard"): SETUP_WRITE_ROLES,
    ("GET", "/api/v1/suppliers"): roles_with_action("suppliers"),
    ("POST", "/api/v1/suppliers"): roles_with_action("suppliers"),
    ("PATCH", "/api/v1/suppliers/{supplier_id}"): roles_with_action("suppliers"),
    ("POST", "/api/v1/products"): ("owner", "manager"),
    ("POST", "/api/v1/products/import/preview"): ("owner", "manager"),
    ("POST", "/api/v1/products/import"): ("owner", "manager"),
    ("PATCH", "/api/v1/products/{product_id}/prices"): ("owner", "manager"),
    ("PUT", "/api/v1/products/brands/{brand_code}/discounts"): ("owner", "manager"),
    ("POST", "/api/v1/products/brands/{brand_code}/price-lists"): ("owner", "manager"),
    ("POST", "/api/v1/products/discounts"): ("owner", "manager"),
    ("PATCH", "/api/v1/products/discounts/{discount_id}"): ("owner", "manager"),
    ("DELETE", "/api/v1/products/discounts/{discount_id}"): ("owner", "manager"),
    ("POST", "/api/v1/products/schemes"): ("owner", "manager"),
    ("PATCH", "/api/v1/products/gst/{code}"): ("owner", "accounts"),
    ("PUT", "/api/v1/products/services"): ("owner", "manager"),
    ("POST", "/api/v1/inward/documents"): ("owner", "manager", "accounts"),
    ("POST", "/api/v1/inward/invoices"): ("owner", "manager", "accounts"),
    ("POST", "/api/v1/inward/invoices/{invoice_id}/payments"): ("owner", "manager", "accounts"),
    ("POST", "/api/v1/inward/credit-notes"): ("owner", "manager", "accounts"),
    ("POST", "/api/v1/inward/expenses"): ("owner", "manager", "accounts"),
    ("GET", "/api/v1/locations/{location_id}/opening-stock"): SETUP_WRITE_ROLES,
    ("POST", "/api/v1/locations/{location_id}/opening-stock"): SETUP_WRITE_ROLES,
    ("POST", "/api/v1/orders/purchase"): ("owner", "manager", "accounts"),
    ("PATCH", "/api/v1/orders/purchase/{order_id}"): ("owner", "manager", "accounts"),
    ("POST", "/api/v1/orders/purchase/{order_id}/status"): ("owner", "manager", "accounts"),
    ("POST", "/api/v1/orders/purchase/{order_id}/payments"): ("owner", "manager", "accounts"),
    ("POST", "/api/v1/orders/sales"): ("owner", "manager", "accounts"),
    ("PATCH", "/api/v1/orders/sales/{order_id}"): ("owner", "manager", "accounts"),
    ("POST", "/api/v1/orders/sales/{order_id}/status"): ("owner", "manager", "accounts"),
    ("POST", "/api/v1/orders/sales/{order_id}/payments"): ("owner", "manager", "accounts"),
    ("POST", "/api/v1/orders/sales/{order_id}/email"): ("owner", "manager", "accounts"),
}


def route_permissions() -> dict[tuple[str, str], tuple[str, ...]]:
    """The classification the inventory test compares with the live FastAPI routes."""
    declared: dict[tuple[str, str], tuple[str, ...]] = {}
    for key in PUBLIC_ROUTES:
        declared[key] = ("public",)
    for key in SESSION_ROUTES:
        declared[key] = ("session",)
    for key, module in MODULE_ROUTES.items():
        declared[key] = ("module", module)
    for key, roles in ROLE_ROUTES.items():
        declared[key] = ("roles", *roles)
    return declared


def observed_permission(dependant: object) -> tuple[str, ...]:
    """Read the marker the route dependency declares. Unmarked session routes stay session."""
    found: list[tuple[str, ...]] = []

    def walk(dep: object) -> None:
        call = getattr(dep, "call", None)
        marker = getattr(call, "permission_marker", None)
        if marker is not None:
            found.append(tuple(marker))
        for child in getattr(dep, "dependencies", []) or []:
            walk(child)

    walk(dependant)
    unique = list(dict.fromkeys(found))
    if len(unique) > 1:
        return ("conflict", *unique[0])
    if unique:
        return unique[0]
    names: set[str] = set()

    def names_of(dep: object) -> None:
        call = getattr(dep, "call", None)
        if call is not None:
            names.add(getattr(call, "__name__", ""))
        for child in getattr(dep, "dependencies", []) or []:
            names_of(child)

    names_of(dependant)
    if "get_current_user" in names:
        return ("session",)
    return ("public",)


def assert_route_inventory(observed: dict[tuple[str, str], tuple[str, ...]]) -> None:
    """Fail when a live route is missing, extra, or marked differently from this file."""
    declared = route_permissions()
    extra = sorted(set(observed) - set(declared))
    missing = sorted(set(declared) - set(observed))
    if extra or missing:
        raise AssertionError(f"unclassified or stale routes: extra={extra} missing={missing}")
    mismatches = [
        (key, observed[key], declared[key]) for key in sorted(observed) if observed[key] != declared[key]
    ]
    if mismatches:
        raise AssertionError(f"permission mismatch: {mismatches}")
