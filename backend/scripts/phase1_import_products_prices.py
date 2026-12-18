"""Import approved Phase 1 product identities and supplier prices into black_n_round_test.

This script refuses every database except black_n_round_test. It does not import
stock, customers, vehicles, or supplier companies, and it does not write Price Lists.
"""

from __future__ import annotations

import csv
import json
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from sqlalchemy import create_engine, text

REPO_ROOT = Path(__file__).resolve().parents[2]
REVIEW = REPO_ROOT / "imports" / "review"
SNAPSHOT = REPO_ROOT / "var" / "phase1_preimport_snapshot.json"
TARGET_DB = "black_n_round_test"
IMPORT_BATCH = "phase1-products-prices-2026-12-18"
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
BRAND_ROWS = (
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
GST_ROWS = (
    ("car", "Car / SUV tyres", "40111010", "18", False, "22 Sep 2025"),
    ("2w", "Two-wheeler tyres", "4011 40", "18", False, "22 Sep 2025"),
    ("truck", "Bus / truck tyres", "4011 20", "18", False, "22 Sep 2025"),
    ("tractor", "Tractor tyres", "4011 70", "5", False, "22 Sep 2025"),
    ("cycle", "Bicycle tyres", "4011 50", "5", False, "22 Sep 2025"),
    ("tubetr", "Tractor tubes", "4013 90 49", "5", False, "22 Sep 2025"),
    ("tube", "Other tubes and flaps", "4013", "18", False, "22 Sep 2025"),
    ("retread", "Retreaded tyres", "4012", "18", False, "22 Sep 2025"),
    ("retreadtr", "Retreaded tractor tyres", "4012", "5", False, "2026 notification (confirm date with CA)"),
    ("svc", "Services: alignment, balancing, fitment, repair", "998714", "18", True, "22 Sep 2025"),
)


def _env_url() -> str:
    for line in (REPO_ROOT / ".env").read_text().splitlines():
        stripped = line.strip()
        if stripped.startswith("DATABASE_URL="):
            return stripped.split("=", 1)[1].strip().strip('"').strip("'")
    raise SystemExit("DATABASE_URL is not set in .env")


def validation_url() -> str:
    parts = urlsplit(_env_url())
    return urlunsplit((parts.scheme, parts.netloc, f"/{TARGET_DB}", parts.query, parts.fragment))


def blank_to_none(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


def money(value: str | None) -> Decimal | None:
    raw = blank_to_none(value)
    if raw is None:
        return None
    try:
        amount = Decimal(raw)
    except InvalidOperation as exc:
        raise SystemExit(f"Invalid money value {value!r}") from exc
    if amount < 0:
        raise SystemExit(f"Negative money value {value!r}")
    return amount


def read_csv(name: str) -> list[dict[str, str]]:
    path = REVIEW / name
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def load_and_validate() -> tuple[list[dict], list[dict], list[dict]]:
    products = read_csv("final_product_master.csv")
    current = read_csv("final_supplier_prices.csv")
    historical = read_csv("bridgestone_historical_prices.csv")
    if len(products) != 276 or len(current) != 276 or len(historical) != 28:
        raise SystemExit(
            f"Unexpected file counts: products {len(products)}, current {len(current)}, historical {len(historical)}"
        )

    skus = [row["sku"].strip() for row in products]
    identities = [(row["brand"].strip(), row["size"].strip(), row["pattern"].strip()) for row in products]
    if len(set(skus)) != 276 or len(set(identities)) != 276:
        raise SystemExit("Product file repeats a SKU or a brand, size, and pattern.")
    if any(row["selling_price"].strip() for row in products + current + historical):
        raise SystemExit("A source selling price is filled. Import stopped.")

    by_sku = {row["sku"].strip(): row for row in products}
    current_skus = [row["product_sku"].strip() for row in current]
    historical_skus = [row["product_sku"].strip() for row in historical]
    if len(set(current_skus)) != 276 or set(current_skus) != set(skus):
        raise SystemExit("Current supplier-price SKUs do not match the product master.")
    if len(set(historical_skus)) != 28 or not set(historical_skus) <= set(skus):
        raise SystemExit("Historical supplier-price SKUs are missing or repeated.")

    size_specs: dict[str, set[tuple[str, str]]] = {}
    for row in products:
        brand = row["brand"].strip()
        if brand not in BRAND_CODES:
            raise SystemExit(f"Unknown brand {brand}")
        if row["gst_code"].strip() != "car" or row["hsn"].strip() != "40111010":
            raise SystemExit(f"Unexpected GST or HSN on {row['sku']}")
        if row["verification_status"].strip() != "accepted":
            raise SystemExit(f"Product {row['sku']} is not accepted")
        size_specs.setdefault(row["size"].strip(), set()).add((row["load_index"].strip(), row["speed_rating"].strip()))
    if any(len(values) != 1 for values in size_specs.values()):
        raise SystemExit("A size has more than one load index or speed rating.")

    for row in current:
        product = by_sku[row["product_sku"].strip()]
        if row["supplier_brand"].strip() != product["brand"].strip():
            raise SystemExit(f"Current supplier brand does not match product brand for {row['product_sku']}")
        if row["price_role"].strip() != "current" or row["effective_from"].strip() != "2026-12-01" or row["effective_to"].strip():
            raise SystemExit(f"Current price dates are wrong for {row['product_sku']}")
        if row["verification_status"].strip() != "verified":
            raise SystemExit(f"Current price {row['product_sku']} is not verified")
        for field in ("basic_dealer_price", "rsp", "mrp"):
            if money(row[field]) != money(product[{"basic_dealer_price": "basic_dealer_price", "rsp": "rsp", "mrp": "mrp"}[field]]):
                raise SystemExit(f"Current {field} does not match the product master for {row['product_sku']}")

    for row in historical:
        product = by_sku[row["product_sku"].strip()]
        if row["supplier_brand"].strip() != "Bridgestone" or product["brand"].strip() != "Bridgestone":
            raise SystemExit(f"Historical row {row['product_sku']} is not Bridgestone")
        if row["price_role"].strip() != "historical" or row["effective_to"].strip() != "2026-11-30" or row["effective_from"].strip():
            raise SystemExit(f"Historical price dates are wrong for {row['product_sku']}")
        if row["verification_status"].strip() != "verified":
            raise SystemExit(f"Historical price {row['product_sku']} is not verified")
        if any(blank_to_none(row[field]) for field in ("rsp", "mrp", "invoice_price", "gst_amount", "selling_price")):
            raise SystemExit(f"Historical row {row['product_sku']} has a value that must stay blank")

    return products, current, historical


def snapshot(connection) -> dict:
    def rows(sql: str) -> list[dict]:
        return [dict(row._mapping) for row in connection.execute(text(sql))]

    payload = {
        "captured_at": datetime.now(timezone.utc).isoformat(),
        "database": connection.execute(text("SELECT current_database()")).scalar_one(),
        "revision": connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one(),
        "products": rows("SELECT * FROM products ORDER BY id"),
        "tyre_sizes": rows("SELECT * FROM tyre_sizes ORDER BY id"),
        "supplier_price_records": rows("SELECT * FROM supplier_price_records ORDER BY id"),
        "catalogue_brands": rows("SELECT id, code, name FROM catalogue_brands ORDER BY id"),
        "gst_categories": rows("SELECT id, code, hsn, rate FROM gst_categories ORDER BY id"),
        "counts": {
            table: connection.execute(text(f"SELECT count(*) FROM {table}")).scalar_one()
            for table in (
                "products",
                "tyre_sizes",
                "supplier_price_records",
                "catalogue_brands",
                "gst_categories",
                "price_versions",
                "price_version_lines",
                "suppliers",
                "stock_lots",
                "customers",
                "vehicles",
            )
        },
    }
    SNAPSHOT.parent.mkdir(parents=True, exist_ok=True)
    SNAPSHOT.write_text(json.dumps(payload, default=str, indent=2))
    return payload


def ensure_reference_rows(connection, dealer_id: int) -> None:
    existing_brands = {
        row.code
        for row in connection.execute(
            text("SELECT code FROM catalogue_brands WHERE dealer_setup_id = :dealer_id"),
            {"dealer_id": dealer_id},
        )
    }
    for code, name, color in BRAND_ROWS:
        if code in existing_brands:
            continue
        connection.execute(
            text(
                """
                INSERT INTO catalogue_brands (dealer_setup_id, code, name, color)
                VALUES (:dealer_id, :code, :name, :color)
                """
            ),
            {"dealer_id": dealer_id, "code": code, "name": name, "color": color},
        )
    existing_gst = {
        row.code
        for row in connection.execute(
            text("SELECT code FROM gst_categories WHERE dealer_setup_id = :dealer_id"),
            {"dealer_id": dealer_id},
        )
    }
    for code, name, hsn, rate, is_service, effective_from in GST_ROWS:
        if code in existing_gst:
            continue
        connection.execute(
            text(
                """
                INSERT INTO gst_categories (dealer_setup_id, code, name, hsn, rate, effective_from, is_service)
                VALUES (:dealer_id, :code, :name, :hsn, :rate, :effective_from, :is_service)
                """
            ),
            {
                "dealer_id": dealer_id,
                "code": code,
                "name": name,
                "hsn": hsn,
                "rate": rate,
                "effective_from": effective_from,
                "is_service": is_service,
            },
        )


def import_rows(connection, products: list[dict], current: list[dict], historical: list[dict]) -> dict:
    dealer_id = connection.execute(text("SELECT id FROM dealer_setups ORDER BY id")).scalar_one()
    ensure_reference_rows(connection, dealer_id)
    brands = {
        row.name: row.id
        for row in connection.execute(
            text("SELECT id, name FROM catalogue_brands WHERE dealer_setup_id = :dealer_id"),
            {"dealer_id": dealer_id},
        )
    }
    missing_brands = sorted({row["brand"].strip() for row in products} - set(brands))
    if missing_brands:
        raise RuntimeError(f"Catalogue brands missing: {missing_brands}")

    created_sizes = 0
    created_products = 0
    updated_products = 0
    product_ids: dict[str, int] = {}

    for row in products:
        brand_name = row["brand"].strip()
        brand_id = brands[brand_name]
        size_label = row["size"].strip()
        size_id = connection.execute(
            text("SELECT id FROM tyre_sizes WHERE dealer_setup_id = :dealer_id AND label = :label"),
            {"dealer_id": dealer_id, "label": size_label},
        ).scalar_one_or_none()
        if size_id is None:
            size_id = connection.execute(
                text(
                    """
                    INSERT INTO tyre_sizes (dealer_setup_id, label, required_load, required_speed)
                    VALUES (:dealer_id, :label, :required_load, :required_speed)
                    RETURNING id
                    """
                ),
                {
                    "dealer_id": dealer_id,
                    "label": size_label,
                    "required_load": int(row["load_index"]),
                    "required_speed": row["speed_rating"].strip(),
                },
            ).scalar_one()
            created_sizes += 1

        sku = row["sku"].strip()
        pattern = row["pattern"].strip()
        pattern_key = pattern.casefold()
        sku_matches = connection.execute(
            text("SELECT id, brand_id, size_id, pattern, pattern_key, sku FROM products WHERE dealer_setup_id = :dealer_id AND sku = :sku"),
            {"dealer_id": dealer_id, "sku": sku},
        ).all()
        if len(sku_matches) > 1:
            raise RuntimeError(f"SKU {sku} matches more than one product")
        product_id = None
        if len(sku_matches) == 1:
            match = sku_matches[0]
            if match.brand_id != brand_id or match.size_id != size_id or match.pattern_key != pattern_key:
                raise RuntimeError(f"SKU {sku} conflicts with the stored brand, size, or pattern")
            product_id = match.id
        else:
            fallback = connection.execute(
                text(
                    """
                    SELECT id, sku FROM products
                    WHERE dealer_setup_id = :dealer_id AND brand_id = :brand_id
                      AND size_id = :size_id AND pattern_key = :pattern_key
                    """
                ),
                {"dealer_id": dealer_id, "brand_id": brand_id, "size_id": size_id, "pattern_key": pattern_key},
            ).all()
            if len(fallback) > 1:
                raise RuntimeError(f"Ambiguous brand, size, and pattern match for {sku}")
            if len(fallback) == 1:
                stored_sku = fallback[0].sku
                if stored_sku not in (None, "", sku):
                    raise RuntimeError(f"Fallback match for {sku} already has SKU {stored_sku}")
                product_id = fallback[0].id

        values = {
            "dealer_id": dealer_id,
            "brand_id": brand_id,
            "size_id": size_id,
            "pattern": pattern,
            "pattern_key": pattern_key,
            "load_index": int(row["load_index"]),
            "speed_rating": row["speed_rating"].strip(),
            "gst_code": "car",
            "sku": sku,
            "hsn": "40111010",
            "extra_load": row["xl"].strip() == "XL",
            "unit": row["unit"].strip() or "Nos",
        }
        if product_id is None:
            product_id = connection.execute(
                text(
                    """
                    INSERT INTO products (
                        dealer_setup_id, brand_id, size_id, pattern, pattern_key, load_index, speed_rating,
                        gst_code, sku, hsn, extra_load, unit_of_measure, added_by_shop,
                        basic_dealer_price, invoice_price, rsp_price, mrp, selling_price
                    ) VALUES (
                        :dealer_id, :brand_id, :size_id, :pattern, :pattern_key, :load_index, :speed_rating,
                        :gst_code, :sku, :hsn, :extra_load, :unit, false,
                        NULL, NULL, NULL, NULL, NULL
                    )
                    RETURNING id
                    """
                ),
                values,
            ).scalar_one()
            created_products += 1
        else:
            connection.execute(
                text(
                    """
                    UPDATE products
                    SET sku = :sku, hsn = :hsn, extra_load = :extra_load, load_index = :load_index,
                        speed_rating = :speed_rating, gst_code = :gst_code, unit_of_measure = :unit,
                        pattern = :pattern, pattern_key = :pattern_key
                    WHERE id = :product_id
                    """
                ),
                {**values, "product_id": product_id},
            )
            updated_products += 1
        product_ids[sku] = product_id

    inserted_prices = 0
    updated_prices = 0

    def upsert_price(row: dict, role: str) -> None:
        nonlocal inserted_prices, updated_prices
        sku = row["product_sku"].strip()
        product_id = product_ids[sku]
        brand_id = brands[row["supplier_brand"].strip()]
        if role == "current":
            existing = connection.execute(
                text(
                    """
                    SELECT id FROM supplier_price_records
                    WHERE dealer_setup_id = :dealer_id AND product_id = :product_id
                      AND price_role = 'current' AND effective_from = DATE '2026-12-01'
                    """
                ),
                {"dealer_id": dealer_id, "product_id": product_id},
            ).all()
        else:
            existing = connection.execute(
                text(
                    """
                    SELECT id FROM supplier_price_records
                    WHERE dealer_setup_id = :dealer_id AND product_id = :product_id
                      AND price_role = 'historical' AND effective_to = DATE '2026-11-30'
                    """
                ),
                {"dealer_id": dealer_id, "product_id": product_id},
            ).all()
        if len(existing) > 1:
            raise RuntimeError(f"More than one {role} supplier-price row exists for {sku}")
        payload = {
            "dealer_id": dealer_id,
            "product_id": product_id,
            "brand_id": brand_id,
            "manufacturer_brand": row["supplier_brand"].strip(),
            "price_role": role,
            "effective_from": blank_to_none(row["effective_from"]),
            "effective_to": blank_to_none(row["effective_to"]),
            "basic_dealer_price": money(row["basic_dealer_price"]),
            "rsp_price": money(row["rsp"]),
            "mrp": money(row["mrp"]),
            "invoice_price": money(row["invoice_price"]),
            "gst_amount": money(row["gst_amount"]),
            "source_item_code": blank_to_none(row["source_item_code"]),
            "source_filename": row["source_filename"].strip(),
            "source_ref": blank_to_none(row["source_ref"]),
            "verification_status": row["verification_status"].strip(),
            "import_batch": IMPORT_BATCH,
        }
        if not payload["source_filename"]:
            raise RuntimeError(f"Missing source filename for {sku}")
        if existing:
            connection.execute(
                text(
                    """
                    UPDATE supplier_price_records
                    SET brand_id = :brand_id, manufacturer_brand = :manufacturer_brand,
                        effective_from = :effective_from, effective_to = :effective_to,
                        basic_dealer_price = :basic_dealer_price, rsp_price = :rsp_price, mrp = :mrp,
                        invoice_price = :invoice_price, gst_amount = :gst_amount,
                        source_item_code = :source_item_code, source_filename = :source_filename,
                        source_ref = :source_ref, verification_status = :verification_status,
                        import_batch = :import_batch
                    WHERE id = :id
                    """
                ),
                {**payload, "id": existing[0].id},
            )
            updated_prices += 1
        else:
            connection.execute(
                text(
                    """
                    INSERT INTO supplier_price_records (
                        dealer_setup_id, product_id, brand_id, manufacturer_brand, price_role,
                        effective_from, effective_to, basic_dealer_price, rsp_price, mrp, invoice_price, gst_amount,
                        source_item_code, source_filename, source_ref, verification_status, import_batch
                    ) VALUES (
                        :dealer_id, :product_id, :brand_id, :manufacturer_brand, :price_role,
                        :effective_from, :effective_to, :basic_dealer_price, :rsp_price, :mrp, :invoice_price, :gst_amount,
                        :source_item_code, :source_filename, :source_ref, :verification_status, :import_batch
                    )
                    """
                ),
                payload,
            )
            inserted_prices += 1

    for row in current:
        upsert_price(row, "current")
    for row in historical:
        upsert_price(row, "historical")

    return {
        "created_sizes": created_sizes,
        "created_products": created_products,
        "updated_products": updated_products,
        "inserted_prices": inserted_prices,
        "updated_prices": updated_prices,
        "product_ids": product_ids,
    }


def main() -> None:
    products, current, historical = load_and_validate()
    engine = create_engine(validation_url())
    with engine.connect() as connection:
        current_db = connection.execute(text("SELECT current_database()")).scalar_one()
        revision = connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
        print("current_database", current_db)
        print("revision", revision)
        if current_db != TARGET_DB:
            raise SystemExit("STOP: connected database is not black_n_round_test")
        if revision != "c9e4b17a60d2":
            raise SystemExit("STOP: revision is not c9e4b17a60d2")
        before = snapshot(connection)
        print("snapshot", SNAPSHOT)
        print("snapshot_counts", before["counts"])

    with engine.begin() as connection:
        current_db = connection.execute(text("SELECT current_database()")).scalar_one()
        if current_db != TARGET_DB:
            raise SystemExit("STOP: write transaction is not on black_n_round_test")
        result = import_rows(connection, products, current, historical)
        print("import_result", {key: value for key, value in result.items() if key != "product_ids"})
    engine.dispose()


if __name__ == "__main__":
    main()
