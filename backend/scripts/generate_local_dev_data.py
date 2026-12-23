#!/usr/bin/env python3
"""Build synthetic local-development data in black_n_round_local_dev.

The script reads DATABASE_URL from .env and refuses to run unless that URL
names exactly black_n_round_local_dev. It never edits .env, and it does not
create, drop, reset, truncate, or rebuild any database. Existing workshop
users, business settings, locations, and catalogue configuration are reused
and left unchanged. A blank or missing business GSTIN is preserved for this
local-development database and is not replaced with a placeholder.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import random
import re
import subprocess
import sys
from contextlib import contextmanager
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlparse

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = REPO_ROOT / "backend"
ENV_PATH = REPO_ROOT / ".env"
MANIFEST_PATH = Path(__file__).resolve().parent / "local_dev_generation_manifest.json"
PRODUCT_MASTER = REPO_ROOT / "imports" / "review" / "final_product_master.csv"
CUSTOMER_IMPORT = REPO_ROOT / "imports" / "review" / "final_customer_import.csv"
VEHICLE_IMPORT = REPO_ROOT / "imports" / "review" / "final_vehicle_import.csv"

LOCAL_DEV_DATABASE = "black_n_round_local_dev"
FORBIDDEN_DATABASES = frozenset(
    {"black_n_round", "black_n_round_test", "black_n_round_pytest", "black_n_round_demo"}
)
EXPECTED_REVISION = "d2f6a81c4e90"
SEED = 20241221
CUSTOMER_COUNT = 400
NO_BILL_COUNT = 50
ONE_BILL_COUNT = 140
MULTI_BILL_COUNT = 210
DATE_START = date(2024, 1, 3)
STOCK_RECEIPT_ON = date(2023, 12, 20)

BRAND_CODES = {
    "MRF": "MRF",
    "Apollo": "APL",
    "CEAT": "CEAT",
    "Bridgestone": "BS",
    "Yokohama": "YK",
    "Goodyear": "GY",
    "JK Tyre": "JK",
    "Continental": "CON",
    "Michelin": "MIC",
    "Hankook": "HK",
}
FIRST_NAMES = (
    "Asha", "Bala", "Chitra", "Devan", "Esha", "Farah", "Gopal", "Hema",
    "Irfan", "Jaya", "Kiran", "Latha", "Manoj", "Nila", "Omar", "Priya",
    "Rahul", "Sana", "Tara", "Usha", "Vikram", "Wahid", "Yamini", "Zoya",
)
LAST_NAMES = (
    "Menon", "Nair", "Pillai", "Kurup", "Varma", "Das", "Iyer", "Shah",
    "Khan", "Bose", "Rao", "Sethi", "Gill", "Dutta", "Fernandes", "Joseph",
)
MODELS = (
    "Demo Hatch", "Demo Sedan", "Demo Compact", "Demo MUV", "Demo SUV",
)
PAYMENTS = ("Cash", "UPI", "Card", "Bank transfer", "Cheque")
SEGMENTS = ("Private", "Taxi", "Fleet", "Corporate")

_DATE_ORIGINALS: list[tuple[object, object]] = []
_ORIGINAL_TODAY = None


def _fail(message: str) -> None:
    raise SystemExit(message)


def _read_env_database_url() -> str:
    if not ENV_PATH.is_file():
        _fail("The repository .env file is missing. The generator reads it and does not modify it.")
    for line in ENV_PATH.read_text().splitlines():
        if line.startswith("DATABASE_URL="):
            return line.split("=", 1)[1].strip()
    _fail("DATABASE_URL is not set in .env.")
    raise AssertionError


def _database_name(url: str) -> str:
    return urlparse(url).path.lstrip("/")


def _local_dev_url() -> str:
    source = _read_env_database_url()
    parsed = urlparse(source)
    if not parsed.scheme or not parsed.hostname or not parsed.path:
        _fail("DATABASE_URL could not be parsed.")
    source_name = _database_name(source)
    if source_name in FORBIDDEN_DATABASES or source_name != LOCAL_DEV_DATABASE:
        _fail(
            "DATABASE_URL must name exactly black_n_round_local_dev. "
            "Refusing to connect to any other database."
        )
    return source


def _migrate(target_url: str) -> None:
    if _database_name(target_url) != LOCAL_DEV_DATABASE:
        _fail("Migration refused: DATABASE_URL does not name black_n_round_local_dev.")
    env = os.environ.copy()
    env["DATABASE_URL"] = target_url
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=BACKEND_ROOT,
        env=env,
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        _fail("Local development migration failed.\n" + (result.stderr or result.stdout))


def _confirm_demo(db) -> None:
    from sqlalchemy import text

    name = db.execute(text("SELECT current_database()")).scalar_one()
    if name != LOCAL_DEV_DATABASE:
        _fail(f"Refusing to continue: connected database is {name}.")


def _table_row_count(db, table: str) -> int | None:
    from sqlalchemy import text

    exists = db.execute(
        text(
            "SELECT 1 FROM information_schema.tables "
            "WHERE table_schema = 'public' AND table_name = :table"
        ),
        {"table": table},
    ).scalar()
    if not exists:
        return None
    return int(db.execute(text(f"SELECT count(*) FROM {table}")).scalar_one())


GENERATION_TABLES = (
    "customers",
    "vehicles",
    "sales_bills",
    "sales_bill_lines",
    "sales_bill_services",
    "customer_payments",
    "products",
    "suppliers",
    "purchase_invoices",
    "purchase_lines",
    "stock_lots",
    "stock_movements",
    "price_version_lines",
    "supplier_payments",
)
REQUIRED_SERVICES = ("Alignment", "Balancing", "Rotation", "Nitrogen", "Puncture")
GSTIN_PATTERN = r"^\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]$"


def _stored_gstin(value: str | None) -> str:
    """Return the stored GSTIN text. Blank and NULL stay blank and are not replaced."""
    return (value or "").strip()


def _local_dev_gstin_ok(value: str | None) -> bool:
    """Local-dev preflight accepts a missing GSTIN. A present value must still be valid."""
    gstin = _stored_gstin(value)
    return gstin == "" or bool(re.fullmatch(GSTIN_PATTERN, gstin))


def _require_empty_generation_tables(db, *, tables_must_exist: bool) -> None:
    _confirm_demo(db)
    occupied: list[str] = []
    missing: list[str] = []
    for table in GENERATION_TABLES:
        count = _table_row_count(db, table)
        if count is None:
            missing.append(table)
            continue
        if count > 0:
            occupied.append(f"{table}={count}")
    if tables_must_exist and missing:
        _fail(
            "Generation tables are missing after migration: "
            + ", ".join(missing)
            + ". Stopping without modifying data."
        )
    if occupied:
        _fail(
            "black_n_round_local_dev already contains generated or partial records: "
            + ", ".join(occupied)
            + ". Stopping without modifying data."
        )


def _preflight(db, products: list[dict]) -> dict:
    """Refuse to generate unless the existing workshop can be reused safely."""
    from app.auth.locations import visible_location_ids
    from app.models.access import DiscountLimits, Location, User
    from app.models.products import CatalogueBrand, FreeServiceRule, GstCategory, ServicePrice
    from app.models.settings import BusinessProfile
    from app.models.setup import DealerSetup

    _confirm_demo(db)
    _require_empty_generation_tables(db, tables_must_exist=True)
    if _revision(db) != EXPECTED_REVISION:
        _fail(f"Local development revision is {_revision(db)}, expected {EXPECTED_REVISION}.")

    workshops = db.query(DealerSetup).all()
    if len(workshops) != 1:
        _fail(f"Expected one dealer setup, found {len(workshops)}.")
    workshop_id = workshops[0].id

    owners = db.query(User).filter(User.role == "owner", User.is_active.is_(True)).all()
    if len(owners) != 1:
        _fail(
            "Expected exactly one active owner to reuse. "
            f"Found {len(owners)}. Existing user credentials will not be changed."
        )
    owner = owners[0]
    if owner.dealer_setup_id != workshop_id or not owner.password_hash:
        _fail("The existing owner is not a usable workshop owner. Credentials will not be changed.")

    locations = db.query(Location).filter(Location.dealer_setup_id == workshop_id).all()
    shop = next((row for row in locations if row.code == "SHOP" and row.is_active), None)
    if shop is None:
        _fail("An active SHOP location is required and will be reused. No location will be created.")
    if shop.id not in visible_location_ids(db, owner):
        _fail("The existing owner cannot use the SHOP location. User access will not be changed.")

    profiles = db.query(BusinessProfile).filter(BusinessProfile.dealer_setup_id == workshop_id).all()
    if len(profiles) != 1:
        _fail(f"Expected one business profile to preserve, found {len(profiles)}.")
    profile = profiles[0]
    if not _local_dev_gstin_ok(profile.gstin):
        _fail("The existing business GSTIN is invalid. Business settings will not be overwritten.")
    if profile.gst_filing not in {"Monthly", "Quarterly"}:
        _fail("The existing GST filing frequency is missing or invalid. Billing settings will not be overwritten.")
    if profile.next_bill_number is None or profile.next_bill_number < 1:
        _fail("The existing next bill number is invalid. Billing settings will not be overwritten.")
    prefix = (profile.bill_prefix or "").strip()
    if not prefix:
        _fail("The existing bill prefix is blank. Billing settings will not be overwritten.")
    if len(f"{prefix}{profile.next_bill_number:04d}") > 40:
        _fail("The existing bill prefix is too long for generated invoice numbers.")

    if db.query(DiscountLimits).filter(DiscountLimits.dealer_setup_id == workshop_id).count() != 1:
        _fail("Existing discount limits are missing. Discount settings will not be created or changed.")

    brands = {
        row.code
        for row in db.query(CatalogueBrand).filter(CatalogueBrand.dealer_setup_id == workshop_id)
    }
    needed_brands = {item["brand_code"] for item in products}
    missing_brands = sorted(needed_brands - brands)
    if missing_brands:
        _fail("Catalogue brands required by the product master are missing: " + ", ".join(missing_brands))

    gst_rows = {
        row.code: row
        for row in db.query(GstCategory).filter(GstCategory.dealer_setup_id == workshop_id)
    }
    car = gst_rows.get("car")
    if car is None or car.is_service or Decimal(car.rate) != Decimal("18"):
        _fail("The existing car GST category must be present at 18%. GST settings will not be changed.")
    service_gst = gst_rows.get("svc")
    if service_gst is None or not service_gst.is_service:
        _fail("The existing service GST category is missing. GST settings will not be changed.")

    prices = {
        row.name: row
        for row in db.query(ServicePrice).filter(ServicePrice.dealer_setup_id == workshop_id)
    }
    missing_services = [name for name in REQUIRED_SERVICES if name not in prices]
    if missing_services:
        _fail("Service prices required for billing are missing: " + ", ".join(missing_services))
    for name in REQUIRED_SERVICES:
        row = prices[name]
        rate = row.sedan if row.by_class else row.flat_price
        if rate is None or Decimal(rate) <= 0:
            _fail(f"The existing {name} service price is not usable. Service prices will not be changed.")

    rule = db.query(FreeServiceRule).filter(FreeServiceRule.dealer_setup_id == workshop_id).one_or_none()
    if rule is None:
        _fail("The existing free-service rule is missing. Free-service settings will not be changed.")
    if rule.min_tyres != 4 or "Alignment" not in rule.services or "Balancing" not in rule.services:
        _fail(
            "The existing free-service rule must use exactly 4 tyres and include Alignment and Balancing. "
            "That setting will not be changed."
        )
    if rule.follow_up_days is None or rule.follow_up_days < 12:
        _fail("The existing follow-up window is shorter than the generated follow-up bills.")

    return {
        "owner_id": owner.id,
        "owner_hash": owner.password_hash,
        "owner_mobile": owner.mobile,
        "trade_name": profile.trade_name,
        "legal_name": profile.legal_name,
        "gstin": profile.gstin,
        "gstin_blank": _stored_gstin(profile.gstin) == "",
        "phone": profile.phone,
        "email": profile.email,
        "address": profile.address,
        "short_code": profile.short_code,
        "gst_filing": profile.gst_filing,
        "ca_name": profile.ca_name,
        "ca_email": profile.ca_email,
        "bill_prefix": profile.bill_prefix,
        "next_bill_number": profile.next_bill_number,
        "bill_footer": profile.bill_footer,
        "logo": profile.logo,
        "location_id": shop.id,
        "location_name": shop.name,
        "discount_owner": db.query(DiscountLimits).filter(DiscountLimits.dealer_setup_id == workshop_id).one().owner_percent,
    }


def _assert_preserved(db, snapshot: dict) -> None:
    from app.models.access import DiscountLimits, Location, User
    from app.models.billing import SalesBill
    from app.models.settings import BusinessProfile

    _confirm_demo(db)
    owner = db.get(User, snapshot["owner_id"])
    profile = db.query(BusinessProfile).one()
    location = db.get(Location, snapshot["location_id"])
    limits = db.query(DiscountLimits).one()
    if owner is None or owner.password_hash != snapshot["owner_hash"] or owner.mobile != snapshot["owner_mobile"]:
        _fail("The existing owner credentials changed during generation.")
    preserved = {
        "trade_name": profile.trade_name,
        "legal_name": profile.legal_name,
        "gstin": profile.gstin,
        "phone": profile.phone,
        "email": profile.email,
        "address": profile.address,
        "short_code": profile.short_code,
        "gst_filing": profile.gst_filing,
        "ca_name": profile.ca_name,
        "ca_email": profile.ca_email,
        "bill_prefix": profile.bill_prefix,
        "bill_footer": profile.bill_footer,
        "logo": profile.logo,
        "location_name": location.name if location is not None else None,
        "discount_owner": limits.owner_percent,
    }
    for key, value in preserved.items():
        if value != snapshot[key]:
            _fail(f"Existing workshop setting {key} changed during generation.")
    expected_next = snapshot["next_bill_number"] + db.query(SalesBill).count()
    if profile.next_bill_number != expected_next:
        _fail("The next bill number did not advance only by the bills that were posted.")


def _revision(db) -> str:
    from sqlalchemy import text

    return db.execute(text("SELECT version_num FROM alembic_version")).scalar_one()


def _install_date_override() -> None:
    global _ORIGINAL_TODAY
    if _ORIGINAL_TODAY is not None:
        return
    import app.utils.dates as dates

    _ORIGINAL_TODAY = dates.workshop_today


def _set_workshop_day(day: date) -> None:
    _install_date_override()

    def fake() -> date:
        return day

    fake._demo_override = True  # type: ignore[attr-defined]
    known = {id(module) for module, _original in _DATE_ORIGINALS}
    for module in list(sys.modules.values()):
        if module is None:
            continue
        current = getattr(module, "workshop_today", None)
        if current is _ORIGINAL_TODAY or getattr(current, "_demo_override", False):
            module.workshop_today = fake
            if id(module) not in known:
                _DATE_ORIGINALS.append((module, _ORIGINAL_TODAY))
                known.add(id(module))


def _restore_workshop_day() -> None:
    for module, original in _DATE_ORIGINALS:
        module.workshop_today = original
    if _ORIGINAL_TODAY is not None:
        import app.utils.dates as dates

        dates.workshop_today = _ORIGINAL_TODAY


@contextmanager
def workshop_day(day: date):
    _set_workshop_day(day)
    try:
        yield
    finally:
        _restore_workshop_day()


def _financial_year(day: date) -> tuple[str, str]:
    start = day.year if day.month >= 4 else day.year - 1
    label = f"{str(start)[2:]}-{str(start + 1)[2:]}"
    return label, f"INV/{label}/"


def _money(value: Decimal | float | int) -> Decimal:
    from app.services.inventory import money

    return money(value)


def _load_products() -> list[dict]:
    rows = list(csv.DictReader(PRODUCT_MASTER.open()))
    products = []
    for row in rows:
        brand = row["brand"].strip()
        if brand not in BRAND_CODES:
            _fail(f"Product master brand {brand} is not in the catalogue.")
        if not row["rsp"] or not row["basic_dealer_price"]:
            _fail(f"Product {row['sku']} is missing a reference price.")
        products.append(
            {
                "sku": row["sku"].strip(),
                "brand_code": BRAND_CODES[brand],
                "size": " ".join(row["size"].split()),
                "pattern": row["pattern"].strip(),
                "load_index": int(row["load_index"]),
                "speed_rating": row["speed_rating"].strip(),
                "extra_load": row["xl"].strip().upper() == "XL",
                "hsn": row["hsn"].strip(),
                "gst_code": row["gst_code"].strip(),
                "selling": Decimal(row["rsp"]),
                "cost": Decimal(row["basic_dealer_price"]),
                "rsp": Decimal(row["rsp"]),
                "mrp": Decimal(row["mrp"]) if row["mrp"] else None,
            }
        )
    if len(products) != 276:
        _fail(f"Expected 276 catalogue products, found {len(products)}.")
    return products


def _imported_identities() -> dict[str, set[str]]:
    names: set[str] = set()
    mobiles: set[str] = set()
    emails: set[str] = set()
    registrations: set[str] = set()
    if CUSTOMER_IMPORT.is_file():
        for row in csv.DictReader(CUSTOMER_IMPORT.open()):
            if row.get("name"):
                names.add(row["name"].strip().casefold())
            digits = "".join(ch for ch in row.get("mobile", "") if ch.isdigit())
            if digits:
                mobiles.add(digits[-10:])
            if row.get("email"):
                emails.add(row["email"].strip().casefold())
    if VEHICLE_IMPORT.is_file():
        for row in csv.DictReader(VEHICLE_IMPORT.open()):
            if row.get("registration"):
                registrations.add("".join(row["registration"].split()).upper())
    return {
        "names": names,
        "mobiles": mobiles,
        "emails": emails,
        "registrations": registrations,
    }


def _plan(products: list[dict], imported: dict[str, set[str]], today: date) -> dict:
    rng = random.Random(SEED)
    end = today if today >= DATE_START else DATE_START
    span = (end - DATE_START).days
    customers = []
    used_names: set[str] = set()
    reg_seq = 1
    for index in range(1, CUSTOMER_COUNT + 1):
        name = f"{FIRST_NAMES[(index - 1) % len(FIRST_NAMES)]} {LAST_NAMES[(index * 3) % len(LAST_NAMES)]} SYN{index:04d}"
        if name.casefold() in imported["names"] or name.casefold() in used_names:
            name = f"Demo Customer SYN{index:04d}"
        used_names.add(name.casefold())
        mobile = None if index <= 8 else f"61000{index:05d}"
        if mobile and mobile in imported["mobiles"]:
            _fail(f"Synthetic mobile for SYN{index:04d} matches imported customer data.")
        email = f"syn{index:04d}@example.test"
        if email in imported["emails"]:
            _fail(f"Synthetic email for SYN{index:04d} matches imported customer data.")
        segment = "Private"
        if index % 17 == 0:
            segment = "Taxi"
        elif index % 23 == 0:
            segment = "Fleet"
        elif index % 29 == 0:
            segment = "Corporate"
        vehicle_count = 2 if index % 10 < 7 else 1
        vehicles = []
        for _slot in range(vehicle_count):
            registration = f"KL 99 SY {reg_seq:04d}"
            key = "".join(registration.split()).upper()
            if key in imported["registrations"]:
                _fail(f"Synthetic registration {registration} matches imported vehicle data.")
            vehicles.append(
                {
                    "registration": registration,
                    "model": MODELS[reg_seq % len(MODELS)],
                    "odometer": 12000 + reg_seq * 37,
                }
            )
            reg_seq += 1
        customers.append(
            {
                "key": f"SYN{index:04d}",
                "name": name,
                "mobile": mobile,
                "email": email,
                "segment": segment,
                "vehicles": vehicles,
                "bills": [],
            }
        )

    billed = customers[NO_BILL_COUNT:]
    counts = [1] * ONE_BILL_COUNT
    for _ in range(MULTI_BILL_COUNT):
        counts.append(rng.choice((3, 4, 4, 5, 5, 6)))
    rng.shuffle(counts)
    if len(counts) != len(billed):
        _fail("Bill-count assignment does not match billed customers.")

    bill_seq = 1
    for customer, bill_count in zip(billed, counts, strict=True):
        if customer["mobile"] is None:
            _fail("A billed customer is missing a mobile number.")
        dates = sorted(DATE_START + timedelta(days=rng.randint(0, span)) for _ in range(bill_count))
        for visit, bill_date in enumerate(dates):
            vehicle = customer["vehicles"][visit % len(customer["vehicles"])]
            vehicle["odometer"] += 400 + rng.randint(0, 800)
            product = products[rng.randrange(len(products))]
            quantity = 4 if visit == 0 and bill_count > 1 and rng.random() < 0.45 else rng.choice((1, 2, 2, 4))
            services = []
            if quantity >= 4:
                services.extend(("Alignment", "Balancing"))
            elif rng.random() < 0.35:
                services.append(rng.choice(("Rotation", "Nitrogen", "Puncture")))
            if product["brand_code"] == "BS" and "Nitrogen" not in services and rng.random() < 0.4:
                services.append("Nitrogen")
            customer["bills"].append(
                {
                    "key": f"syn-bill-{bill_seq:04d}",
                    "date": bill_date.isoformat(),
                    "vehicle": vehicle["registration"],
                    "model": vehicle["model"],
                    "odometer": vehicle["odometer"],
                    "sku": product["sku"],
                    "quantity": quantity,
                    "services": services,
                    "payment_mode": PAYMENTS[bill_seq % len(PAYMENTS)],
                    "service_only": False,
                }
            )
            bill_seq += 1
            if visit == 0 and quantity >= 4 and bill_date + timedelta(days=12) <= end:
                customer["bills"].append(
                    {
                        "key": f"syn-bill-{bill_seq:04d}",
                        "date": (bill_date + timedelta(days=12)).isoformat(),
                        "vehicle": vehicle["registration"],
                        "model": vehicle["model"],
                        "odometer": vehicle["odometer"] + 180,
                        "sku": None,
                        "quantity": 0,
                        "services": ["Alignment"],
                        "payment_mode": PAYMENTS[bill_seq % len(PAYMENTS)],
                        "service_only": True,
                    }
                )
                bill_seq += 1

    bills = []
    for customer in customers:
        customer["bills"].sort(key=lambda item: (item["date"], item["key"]))
        for bill in customer["bills"]:
            bills.append({"customer": customer["key"], **bill})
    bills.sort(key=lambda item: (item["date"], item["key"]))
    demand: dict[str, int] = {}
    for bill in bills:
        if bill["sku"]:
            demand[bill["sku"]] = demand.get(bill["sku"], 0) + bill["quantity"]
    return {
        "customers": customers,
        "bills": bills,
        "demand": demand,
        "date_end": end.isoformat(),
        "vehicle_count": reg_seq - 1,
    }


def _owner(db):
    from app.models.access import User

    owner = db.query(User).filter(User.role == "owner", User.is_active.is_(True)).one()
    return owner


def _commit(db) -> None:
    _confirm_demo(db)
    db.commit()


def _setup_workshop(db, products: list[dict]) -> None:
    from app.models.access import Location
    from app.models.products import Product
    from app.schemas.products import ProductCreate
    from app.schemas.settings import SupplierWrite
    from app.services.products_admin import create_product
    from app.services.settings_admin import create_supplier

    _confirm_demo(db)
    owner = _owner(db)
    for item in products:
        owner = _owner(db)
        create_product(
            db,
            owner,
            ProductCreate(
                brand_code=item["brand_code"],
                size=item["size"],
                pattern=item["pattern"],
                load_index=item["load_index"],
                speed_rating=item["speed_rating"],
                gst_code=item["gst_code"],
                sku=item["sku"],
                hsn=item["hsn"],
                extra_load=item["extra_load"],
                basic_dealer_price=item["cost"],
                invoice=item["cost"],
                rsp=item["rsp"],
                mrp=item["mrp"],
                selling=item["selling"],
            ),
        )
        _commit(db)
    owner = _owner(db)
    create_supplier(
        db,
        owner,
        SupplierWrite(
            name="Demo Tyre Distributors",
            gstin="32DEMOS1234D1Z5",
            contact="Demo Desk",
            phone="6900000002",
            email="demo.supplier@example.test",
            credit_days=30,
            brands=[],
        ),
    )
    _commit(db)
    location = db.query(Location).filter(Location.code == "SHOP").one()
    if db.query(Product).count() != len(products):
        _fail("Catalogue product count does not match the product master.")
    if not location.is_active:
        _fail("The existing SHOP location is not active.")


def _receive_stock(db, products: list[dict], demand: dict[str, int]) -> int:
    from app.models.access import Location
    from app.models.products import Product
    from app.models.settings import Supplier
    from app.schemas.inward import PurchaseInvoiceIn, PurchaseLineIn
    from app.services.inward_admin import post_invoice

    _confirm_demo(db)
    by_sku = {item["sku"]: item for item in products}
    grouped: dict[str, list[tuple[str, int]]] = {}
    for sku, quantity in sorted(demand.items()):
        grouped.setdefault(by_sku[sku]["brand_code"], []).append((sku, quantity + 4))
    location = db.query(Location).filter(Location.code == "SHOP").one()
    supplier = db.query(Supplier).filter(Supplier.name == "Demo Tyre Distributors").one()
    posted = 0
    with workshop_day(STOCK_RECEIPT_ON):
        for brand, lines in grouped.items():
            owner = _owner(db)
            payload_lines = []
            for sku, quantity in lines:
                product = db.query(Product).filter(Product.sku == sku).one()
                payload_lines.append(
                    PurchaseLineIn(
                        product_id=product.id,
                        quantity=quantity,
                        rate=by_sku[sku]["cost"],
                        location_id=location.id,
                    )
                )
            post_invoice(
                db,
                owner,
                PurchaseInvoiceIn(
                    supplier_id=supplier.id,
                    invoice_number=f"DEMO-{brand}-20231220",
                    invoice_date=STOCK_RECEIPT_ON,
                    idempotency_key=f"syn-purchase-{brand}-20231220",
                    lines=payload_lines,
                ),
            )
            _commit(db)
            posted += 1
    return posted


def _service_total(db, bill: dict, customer_id: int | None, day: date) -> tuple[Decimal, Decimal]:
    from app.models.products import FreeServiceRule, GstCategory, Product, ServicePrice
    from app.services.billing_admin import _follow_up_free, _service_rate

    rule = db.query(FreeServiceRule).one()
    prices = {row.name: row for row in db.query(ServicePrice).all()}
    service_gst = db.query(GstCategory).filter(GstCategory.code == "svc").one()
    tyre_count = bill["quantity"]
    wheels = tyre_count or 4
    bridgestone = False
    tyre_amount = Decimal("0")
    if bill["sku"]:
        product = db.query(Product).filter(Product.sku == bill["sku"]).one()
        tyre_amount = _money(product.selling_price * bill["quantity"])
        bridgestone = product.brand.code == "BS" if hasattr(product, "brand") else False
        from app.models.products import CatalogueBrand

        brand = db.get(CatalogueBrand, product.brand_id)
        bridgestone = brand is not None and brand.code == "BS"
    service_amount = Decimal("0")
    free_value = Decimal("0")
    for name in bill["services"]:
        rate = _service_rate(prices[name], "sedan")
        quantity = wheels if name in {"Balancing", "Valve"} else 1
        value = _money(rate * quantity)
        free = False
        if tyre_count >= rule.min_tyres and name in rule.services:
            free = True
        elif bridgestone and name == "Nitrogen":
            free = True
        elif tyre_count == 0 and customer_id is not None and _follow_up_free(db, customer_id, name, rule, day):
            free = True
        if free:
            free_value += value
        else:
            service_amount += value
    taxable = _money(tyre_amount + service_amount)
    grouped: dict[Decimal, Decimal] = {}
    if tyre_amount:
        product = db.query(Product).filter(Product.sku == bill["sku"]).one()
        rate = db.query(GstCategory).filter(GstCategory.code == product.gst_code).one().rate
        grouped[rate] = grouped.get(rate, Decimal("0")) + tyre_amount
    if service_amount:
        grouped[service_gst.rate] = grouped.get(service_gst.rate, Decimal("0")) + service_amount
    gst_amount = Decimal("0")
    for rate, part in grouped.items():
        gst_amount += _money(_money(part) * rate / Decimal("100"))
    gst_amount = _money(gst_amount)
    return _money(taxable + gst_amount), free_value


def _post_bills(db, plan: dict) -> None:
    from app.models.billing import Customer
    from app.models.products import Product
    from app.schemas.billing import BillCreate, BillLineIn, BillServiceIn
    from app.services.billing_admin import create_bill

    customers = {item["key"]: item for item in plan["customers"]}
    ids: dict[str, int] = {}
    for bill in plan["bills"]:
        day = date.fromisoformat(bill["date"])
        customer = customers[bill["customer"]]
        customer_id = ids.get(customer["key"])
        with workshop_day(day):
            _confirm_demo(db)
            total, _free = _service_total(db, bill, customer_id, day)
            lines = []
            if bill["sku"]:
                product = db.query(Product).filter(Product.sku == bill["sku"]).one()
                lines.append(
                    BillLineIn(
                        product_id=product.id,
                        quantity=bill["quantity"],
                        price=product.selling_price,
                    )
                )
            owner = _owner(db)
            invoice, created = create_bill(
                db,
                owner,
                BillCreate(
                    idempotency_key=bill["key"],
                    customer_id=customer_id,
                    phone=customer["mobile"],
                    name=customer["name"],
                    segment=customer["segment"],
                    vehicle_no=bill["vehicle"],
                    model=bill["model"],
                    odometer=bill["odometer"],
                    payment_mode=bill["payment_mode"],
                    paid_amount=total,
                    email=customer["email"],
                    lines=lines,
                    services=[BillServiceIn(name=name) for name in bill["services"]],
                ),
            )
            if not created:
                _fail(f"Bill {bill['key']} already existed during a fresh generation.")
            if invoice.get("number") is None or invoice.get("date") != day.isoformat():
                _fail(f"Bill {bill['key']} was not posted on {day.isoformat()}.")
            row = db.query(Customer).filter(Customer.mobile == customer["mobile"]).one()
            if row.source_customer_id not in (None, customer["key"]):
                _fail(f"Customer {customer['key']} collided with another source id.")
            row.source_customer_id = customer["key"]
            row.email = customer["email"]
            _commit(db)
            ids[customer["key"]] = row.id
        _restore_workshop_day()


def _insert_unbilled(db, plan: dict) -> None:
    from app.models.billing import Customer, Vehicle

    _confirm_demo(db)
    owner = _owner(db)
    for customer in plan["customers"]:
        if customer["bills"]:
            row = db.query(Customer).filter(Customer.source_customer_id == customer["key"]).one()
        else:
            row = Customer(
                dealer_setup_id=owner.dealer_setup_id,
                name=customer["name"],
                mobile=customer["mobile"],
                source_customer_id=customer["key"],
                segment=customer["segment"],
                email=customer["email"],
            )
            db.add(row)
            db.flush()
        existing = {
            vehicle.reg_key
            for vehicle in db.query(Vehicle).filter(Vehicle.customer_id == row.id)
        }
        for vehicle in customer["vehicles"]:
            reg_key = "".join(vehicle["registration"].split()).upper()
            if reg_key in existing:
                continue
            db.add(
                Vehicle(
                    customer_id=row.id,
                    vehicle_no=vehicle["registration"],
                    reg_key=reg_key,
                    model=vehicle["model"],
                    odometer=vehicle["odometer"],
                )
            )
    _commit(db)


def _validate(db, plan: dict, imported: dict[str, set[str]]) -> dict:
    from sqlalchemy import func, text

    from app.models.billing import Customer, CustomerPayment, SalesBill, SalesBillLine, SalesBillService, Vehicle
    from app.models.inventory import PurchaseInvoice, StockLot, StockMovement
    from app.models.products import Product

    _confirm_demo(db)
    if _revision(db) != EXPECTED_REVISION:
        _fail(f"Demo revision is {_revision(db)}, expected {EXPECTED_REVISION}.")

    customers = db.query(Customer).all()
    vehicles = db.query(Vehicle).all()
    bills = db.query(SalesBill).order_by(SalesBill.bill_date, SalesBill.id).all()
    if len(customers) != CUSTOMER_COUNT:
        _fail(f"Customer count is {len(customers)}, expected {CUSTOMER_COUNT}.")
    if len(vehicles) != plan["vehicle_count"]:
        _fail(f"Vehicle count is {len(vehicles)}, expected {plan['vehicle_count']}.")
    if len(bills) != len(plan["bills"]):
        _fail(f"Bill count is {len(bills)}, expected {len(plan['bills'])}.")

    for customer in customers:
        if customer.source_customer_id is None or not customer.source_customer_id.startswith("SYN"):
            _fail("A customer is missing a synthetic source id.")
        if customer.name.casefold() in imported["names"]:
            _fail("A generated customer name matches imported customer data.")
        if customer.mobile and customer.mobile in imported["mobiles"]:
            _fail("A generated mobile matches imported customer data.")
        if customer.email and customer.email.casefold() in imported["emails"]:
            _fail("A generated email matches imported customer data.")
        if customer.email and not customer.email.endswith("@example.test"):
            _fail("A generated email is outside example.test.")
    for vehicle in vehicles:
        if vehicle.reg_key in imported["registrations"]:
            _fail("A generated registration matches imported vehicle data.")
        if not vehicle.reg_key.startswith("KL99SY"):
            _fail("A generated registration is outside the synthetic series.")

    numbers = [bill.number for bill in bills]
    if len(numbers) != len(set(numbers)):
        _fail("Duplicate invoice numbers were generated.")
    planned = {item["key"]: item for item in plan["bills"]}
    free_with_tyres = 0
    free_follow_up = 0
    zero_total = 0
    for bill in bills:
        plan_bill = planned.get(bill.idempotency_key)
        if plan_bill is None:
            _fail(f"Bill {bill.number} is not in the generation plan.")
        expected_day = date.fromisoformat(plan_bill["date"])
        if bill.bill_date != expected_day:
            _fail(f"Bill {bill.number} date is {bill.bill_date}, expected {expected_day}.")
        from app.models.settings import BusinessProfile

        prefix = db.query(BusinessProfile).one().bill_prefix
        if not bill.number.startswith(prefix):
            _fail(f"Bill {bill.number} does not use the existing bill prefix.")
        lines = db.query(SalesBillLine).filter(SalesBillLine.bill_id == bill.id).all()
        services = db.query(SalesBillService).filter(SalesBillService.bill_id == bill.id).all()
        payments = db.query(CustomerPayment).filter(CustomerPayment.bill_id == bill.id).all()
        if bill.total_amount > 0:
            if len(payments) != 1 or payments[0].amount != bill.total_amount or payments[0].paid_on != bill.bill_date:
                _fail(f"Payment for {bill.number} does not match the bill.")
        else:
            zero_total += 1
            if payments:
                _fail(f"Zero-total bill {bill.number} has a payment row.")
        grouped: dict[Decimal, Decimal] = {}
        for line in lines:
            share = _money(line.amount * (1 - bill.discount_percent / Decimal("100")))
            grouped[line.gst_rate] = grouped.get(line.gst_rate, Decimal("0")) + share
            if line.gst_rate != Decimal("18.00") and line.gst_rate != Decimal("18"):
                _fail(f"Tyre GST on {bill.number} is {line.gst_rate}.")
        service_amount = sum((service.amount for service in services), Decimal("0"))
        if service_amount:
            rate = services[0].gst_rate
            grouped[rate] = grouped.get(rate, Decimal("0")) + _money(service_amount * (1 - bill.discount_percent / Decimal("100")))
        gst_amount = Decimal("0")
        for rate, part in grouped.items():
            gst_amount += _money(_money(part) * rate / Decimal("100"))
        gst_amount = _money(gst_amount)
        if gst_amount != bill.gst_amount or _money(bill.taxable_amount + bill.gst_amount) != bill.total_amount:
            _fail(f"GST or total on {bill.number} does not match the stored lines.")
        sold = (
            db.query(func.coalesce(func.sum(StockMovement.quantity), 0))
            .filter(StockMovement.kind == "sale", StockMovement.note == bill.number)
            .scalar()
        )
        tyre_qty = sum(line.quantity for line in lines)
        if int(sold or 0) != tyre_qty:
            _fail(f"Stock deduction for {bill.number} is {sold}, expected {tyre_qty}.")
        movement_dates = {
            row.occurred_on
            for row in db.query(StockMovement).filter(StockMovement.kind == "sale", StockMovement.note == bill.number)
        }
        if tyre_qty and movement_dates != {bill.bill_date}:
            _fail(f"Stock movement dates for {bill.number} do not match the bill date.")
        for service in services:
            if service.free and service.free_reason == "With 4 tyres" and bill.tyre_count >= 4:
                free_with_tyres += 1
            if service.free and service.free_reason == "With 4 tyres" and bill.tyre_count == 0:
                free_follow_up += 1
            if bill.tyre_count >= 4 and service.name in {"Alignment", "Balancing"} and not service.free:
                _fail(f"{service.name} on {bill.number} should be free with 4 tyres.")

    receipt_dates = {row.received_on for row in db.query(StockLot).all()}
    if receipt_dates != {STOCK_RECEIPT_ON}:
        _fail(f"Stock receipt dates are {sorted(receipt_dates)}.")
    receipt_moves = db.query(StockMovement).filter(StockMovement.kind == "receipt").all()
    if not receipt_moves or any(row.occurred_on != STOCK_RECEIPT_ON for row in receipt_moves):
        _fail("Stock receipt movements are not dated on the purchase invoice date.")
    if db.query(PurchaseInvoice).count() == 0:
        _fail("No purchase invoices were posted.")
    unsold = db.query(func.coalesce(func.sum(StockLot.quantity_unsold), 0)).scalar()
    received = db.query(func.coalesce(func.sum(StockLot.quantity_received), 0)).scalar()
    sold = db.query(func.coalesce(func.sum(StockMovement.quantity), 0)).filter(StockMovement.kind == "sale").scalar()
    if int(received) - int(sold) != int(unsold):
        _fail("Stock received, sold, and remaining quantities do not reconcile.")
    if db.query(Product).filter(Product.selling_price.is_(None)).count():
        _fail("A catalogue product is missing a demo selling price.")

    no_bill = (
        db.query(func.count(Customer.id))
        .filter(~Customer.id.in_(db.query(SalesBill.customer_id)))
        .scalar()
    )
    if int(no_bill) != NO_BILL_COUNT:
        _fail(f"Customers without bills: {no_bill}, expected {NO_BILL_COUNT}.")
    if free_with_tyres == 0 or free_follow_up == 0:
        _fail("Free-service eligibility was not present in the generated bills.")

    years = sorted({_financial_year(bill.bill_date)[0] for bill in bills})
    return {
        "customers": len(customers),
        "vehicles": len(vehicles),
        "bills": len(bills),
        "products": db.query(Product).count(),
        "purchase_invoices": db.query(PurchaseInvoice).count(),
        "payments": db.query(CustomerPayment).count(),
        "stock_lots": db.query(StockLot).count(),
        "sale_movements": db.query(StockMovement).filter(StockMovement.kind == "sale").count(),
        "customers_without_bills": int(no_bill),
        "free_services_with_four_tyres": free_with_tyres,
        "free_follow_up_services": free_follow_up,
        "zero_total_bills": zero_total,
        "financial_years": years,
        "stock_received": int(received),
        "stock_sold": int(sold),
        "stock_unsold": int(unsold),
        "database": db.execute(text("SELECT current_database()")).scalar_one(),
        "revision": _revision(db),
    }


def _write_manifest(plan: dict, counts: dict, purchase_invoices: int) -> None:
    manifest = {
        "status": "complete",
        "database": LOCAL_DEV_DATABASE,
        "revision": EXPECTED_REVISION,
        "seed": SEED,
        "date_start": DATE_START.isoformat(),
        "date_end": plan["date_end"],
        "stock_receipt_on": STOCK_RECEIPT_ON.isoformat(),
        "selling_price_source": "Product master RSP, stored as the demo selling price because the master selling price is blank.",
        "purchase_rate_source": "Product master basic dealer price.",
        "invoice_prefixes": [f"INV/{label}/" for label in counts["financial_years"]],
        "generation": {
            "customers": CUSTOMER_COUNT,
            "customers_without_bills": NO_BILL_COUNT,
            "customers_with_one_bill": ONE_BILL_COUNT,
            "customers_with_two_to_six_bills": MULTI_BILL_COUNT,
            "stable_customer_ids": "SYN0001 through SYN0400",
            "stable_bill_keys": "syn-bill-0001 sequential",
            "historical_dates": "Process-local workshop_today override, restored after each bill and on failure.",
            "stock_and_bills": "Posted through inward receipt and create_bill.",
        },
        "counts": counts,
        "purchase_invoices_posted": purchase_invoices,
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2) + "\n")


def _planned_purchase_invoices(plan: dict, products: list[dict]) -> int:
    by_sku = {item["sku"]: item["brand_code"] for item in products}
    return len({by_sku[sku] for sku in plan["demand"]})


def _preflight_only(target_url: str) -> None:
    """Check the local-dev database and print the generation plan. Write nothing."""
    if _database_name(target_url) != LOCAL_DEV_DATABASE:
        _fail("Preflight refused: DATABASE_URL does not name black_n_round_local_dev.")

    from app.db.session import SessionLocal, engine
    from app.utils.dates import workshop_today

    if engine.url.database != LOCAL_DEV_DATABASE:
        _fail("The application engine is not bound to black_n_round_local_dev.")

    db = SessionLocal()
    try:
        _confirm_demo(db)
        database_name = LOCAL_DEV_DATABASE
        if _table_row_count(db, "alembic_version") is None:
            _fail("Alembic revision table is missing. Preflight-only mode does not run migrations.")
        revision = _revision(db)
        if revision != EXPECTED_REVISION:
            _fail(
                f"Local development revision is {revision}, expected {EXPECTED_REVISION}. "
                "Preflight-only mode does not run migrations."
            )
        products = _load_products()
        imported = _imported_identities()
        plan = _plan(products, imported, workshop_today())
        snapshot = _preflight(db, products)
        db.rollback()
    finally:
        db.close()

    print("Preflight-only report")
    print(f"Database: {database_name}")
    print(f"Migration revision: {revision}")
    print("Existing owner: reusable")
    print("Business profile: reusable")
    if snapshot["gstin_blank"]:
        print("Business GSTIN: blank or missing, preserved without a replacement")
    else:
        print("Business GSTIN: present and valid, preserved")
    print("SHOP location: reusable")
    print("Existing settings: valid and will be preserved")
    print("Generation tables: empty")
    print(f"Product count: {len(products)}")
    print(f"Planned customers: {CUSTOMER_COUNT}")
    print(f"Planned vehicles: {plan['vehicle_count']}")
    print(f"Planned bills: {len(plan['bills'])}")
    print(f"Planned purchase invoices: {_planned_purchase_invoices(plan, products)}")
    print("Validation failures: none")
    print("No manifest was written. No records, settings, or migrations were changed.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate synthetic local-development data.")
    parser.add_argument(
        "--preflight-only",
        action="store_true",
        help="Check black_n_round_local_dev and print the generation plan without writing.",
    )
    args = parser.parse_args()

    target_url = _local_dev_url()
    print(f"Target database: {LOCAL_DEV_DATABASE}")

    os.environ["DATABASE_URL"] = target_url
    sys.path.insert(0, str(BACKEND_ROOT))

    if args.preflight_only:
        try:
            _preflight_only(target_url)
        except SystemExit as error:
            print(f"Validation failures: {error}")
            raise
        return

    from app.db.session import SessionLocal, engine
    from app.utils.dates import workshop_today

    if engine.url.database != LOCAL_DEV_DATABASE:
        _fail("The application engine is not bound to black_n_round_local_dev.")

    db = SessionLocal()
    try:
        _confirm_demo(db)
        _require_empty_generation_tables(db, tables_must_exist=False)
        current_revision = None
        if _table_row_count(db, "alembic_version") is not None:
            current_revision = _revision(db)
    finally:
        db.close()

    if current_revision != EXPECTED_REVISION:
        _migrate(target_url)

    products = _load_products()
    imported = _imported_identities()
    today = workshop_today()
    plan = _plan(products, imported, today)

    db = SessionLocal()
    try:
        _confirm_demo(db)
        if _revision(db) != EXPECTED_REVISION:
            _fail(f"Local development revision is {_revision(db)}, expected {EXPECTED_REVISION}.")
        snapshot = _preflight(db, products)
        print(f"Target database: {LOCAL_DEV_DATABASE}")
        print("Generation is starting on black_n_round_local_dev.")
        print("Reusing the existing owner, business profile, SHOP location, and catalogue settings.")

        _install_date_override()
        try:
            _setup_workshop(db, products)
            purchase_invoices = _receive_stock(db, products, plan["demand"])
            _post_bills(db, plan)
            _insert_unbilled(db, plan)
        finally:
            _restore_workshop_day()

        import app.services.billing_admin as billing_admin
        import app.services.products_admin as products_admin
        import app.utils.dates as dates

        if billing_admin.workshop_today is not dates.workshop_today or products_admin.workshop_today is not dates.workshop_today:
            _fail("The workshop date provider was not restored.")
        if billing_admin.workshop_today() != today:
            _fail("The restored workshop date does not match the date captured before generation.")

        counts = _validate(db, plan, imported)
        _assert_preserved(db, snapshot)
        _write_manifest(plan, counts, purchase_invoices)
        print(json.dumps({"status": "complete", "counts": counts}, indent=2))
    finally:
        _restore_workshop_day()
        db.close()


if __name__ == "__main__":
    main()
