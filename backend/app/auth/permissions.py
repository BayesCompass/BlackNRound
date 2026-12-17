"""The only permission map. /auth/me copies these values. The browser does not keep a second map."""

from decimal import Decimal

DEFAULT_DISCOUNTS = {
    "owner_percent": Decimal("15.00"),
    "manager_percent": Decimal("10.00"),
    "counter_percent": Decimal("5.00"),
    "accounts_percent": Decimal("0.00"),
}

_MODULES: dict[str, tuple[str, ...]] = {
    "owner": (
        "dashboard",
        "billing",
        "crm",
        "complaints",
        "products",
        "inward",
        "analytics",
        "simulation",
        "accounts",
        "settings",
    ),
    "manager": (
        "dashboard",
        "billing",
        "crm",
        "complaints",
        "products",
        "inward",
        "analytics",
        "simulation",
        "settings",
    ),
    "counter": ("billing", "crm", "complaints", "analytics"),
    "accounts": ("products", "inward", "analytics", "accounts", "settings"),
}

_ACTIONS: dict[str, tuple[str, ...]] = {
    "owner": ("staff", "business", "locations", "suppliers", "discount_caps", "activity"),
    "manager": ("suppliers",),
    "counter": (),
    "accounts": ("suppliers",),
}

_CAPABILITIES: dict[str, dict[str, object]] = {
    "owner": {
        "analytics_scope": "full",
        "see_cost": True,
        "see_margin": True,
        "see_supplier_bills": True,
        "change_prices": True,
        "give_discount": True,
        "manage_staff": True,
        "manage_business": True,
        "manage_locations": True,
        "manage_suppliers": True,
    },
    "manager": {
        "analytics_scope": "full",
        "see_cost": True,
        "see_margin": True,
        "see_supplier_bills": True,
        "change_prices": True,
        "give_discount": True,
        "manage_staff": False,
        "manage_business": False,
        "manage_locations": False,
        "manage_suppliers": True,
    },
    "counter": {
        "analytics_scope": "stock",
        "see_cost": False,
        "see_margin": False,
        "see_supplier_bills": False,
        "change_prices": False,
        "give_discount": True,
        "manage_staff": False,
        "manage_business": False,
        "manage_locations": False,
        "manage_suppliers": False,
    },
    "accounts": {
        "analytics_scope": "stock",
        "see_cost": False,
        "see_margin": False,
        "see_supplier_bills": True,
        "change_prices": False,
        "give_discount": False,
        "manage_staff": False,
        "manage_business": False,
        "manage_locations": False,
        "manage_suppliers": True,
    },
}


# Setup is not its own module. Reads serve the dashboard and the forecast hint.
# Writes stay with the owner. Accounts has Settings for suppliers and still cannot read setup.
SETUP_READ_ROLES = ("owner", "manager")
SETUP_WRITE_ROLES = ("owner",)


def modules_for(role: str) -> list[str]:
    return list(_MODULES[role])


def actions_for(role: str) -> list[str]:
    return list(_ACTIONS[role])


def capabilities_for(role: str) -> dict[str, object]:
    return dict(_CAPABILITIES[role])


def roles_with_action(action: str) -> tuple[str, ...]:
    """Roles whose action list includes this settings action. Order follows the map."""
    return tuple(role for role, actions in _ACTIONS.items() if action in actions)


def access_payload(role: str, *, must_change_password: bool) -> dict[str, object]:
    """Modules stay empty until a temporary password has been replaced."""
    if must_change_password:
        return {
            "modules": [],
            "actions": [],
            "capabilities": {
                "analytics_scope": "none",
                "see_cost": False,
                "see_margin": False,
                "see_supplier_bills": False,
                "change_prices": False,
                "give_discount": False,
                "manage_staff": False,
                "manage_business": False,
                "manage_locations": False,
                "manage_suppliers": False,
                "password_change": True,
            },
        }
    capabilities = capabilities_for(role)
    capabilities["password_change"] = True
    return {
        "modules": modules_for(role),
        "actions": actions_for(role),
        "capabilities": capabilities,
    }
