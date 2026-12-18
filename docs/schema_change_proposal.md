# Schema-change proposal

Date: 18 December 2026.

This is a proposal only. No migration was written or run. No database was opened. Existing product IDs and relationships stay as they are.

## What the code actually stores

The products table has no SKU column. This was checked in:

- `backend/app/models/products.py`
- `backend/alembic/versions/c3f8a91e4b20_products_catalogue.py`
- later product migrations, which add `unit_of_measure` and `is_active` only
- `backend/app/schemas/products.py`
- `backend/app/api/v1/endpoints/products.py`

"SKU" in the application currently means the internal product id, as in discount target `sku:{product.id}`. It is not the supplier or master item code.

Current product identity is unique on dealer, brand, size, and pattern. Current stored prices are `invoice_price`, `rsp_price`, and `selling_price`. All three are required.

`price_version_lines` stores the same three prices. It does not store basic/dealer price or MRP.

The catalogue API returns `mrp_incl` as RSP × 1.18, rounded. That computed figure is not the MRP printed on the supplier lists.

Seeded brands are MRF, Apollo, CEAT, Bridgestone, Yokohama, Goodyear, JK Tyre, and Continental. Michelin and Hankook are absent from `BRANDS` and from the catalogue seed path in `products_admin.ensure_catalogue`.

`customers.mobile` is `String(10)`, required, and unique per dealer. The billing migration `b7e4c19a02d8` creates it that way. A missing mobile cannot be stored as NULL today.

`customers` has no source customer id, area, district, consent, credit, or visit fields.

## Proposed changes

These changes add columns and catalogue rows. They do not replace product ids, and they do not create a second product table.

### 1. Unique source SKU

Add `products.sku` as `String(32)`, nullable at first so existing rows are not rewritten blindly, then unique per dealer once every imported product has its master SKU.

Keep `products.id` as the key used by Billing, Inward, Opening Stock, Orders, Analytics, stock lots, and price-version lines.

Do not change discount targets that already use `sku:{product.id}`.

### 2. Ten brands

Add catalogue brands for Michelin and Hankook. Proposed codes, subject to approval: `MIC` and `HNK`. Brand code length is 8, so both fit.

Existing eight brands stay unchanged.

### 3. Separate supplier prices

Add nullable columns:

- `products.basic_dealer_price`
- `products.mrp`

Keep `products.rsp_price` for the printed RSP.

Keep `products.selling_price` as the application's actual selling price. Do not copy RSP or MRP into `selling_price`. The Price Lists module remains the source of truth for selling price.

Add the same nullable `basic_dealer_price` and `mrp` columns to `price_version_lines`, so a price version can keep basic, RSP, and MRP without changing the selling price stored on that version.

Make `invoice_price` nullable on `products` and `price_version_lines` if a product may be stored before an invoice price is known. 166 current supplier rows do not print an invoice price. Do not calculate those missing invoice prices during import.

Until selling prices are entered in Price Lists, import must not invent `selling_price`. The current create schema requires invoice, RSP, and selling. That API rule has to be relaxed, or import has to wait, before these products can be created through the existing endpoint.

### 4. HSN and GST

Keep `products.gst_code = car` and the existing GST category rate of 18%.

The source HSN is `40111010`. The GST category currently stores `4011 10`. Store the source HSN on the product, or extend the category HSN, so the 8-digit code is preserved. Do not create a second GST category for the same 18% car-tyre class.

### 5. XL

Keep `speed_rating` as the letter only. Add a nullable or boolean XL flag if extra-load marking must be stored. Nine master products print XL. Speed rating length is 2, and the allowed values are Q, R, S, T, H, V, and W.

### 6. Customers

To keep a missing mobile as NULL, change `customers.mobile` to nullable and keep uniqueness only for non-null mobiles. Until that change is approved, the 8 customers with no mobile stay in quarantine.

Add `customers.source_customer_id` if the source Customer ID must be preserved. The current table has no place for `C00001`.

Segment values remain Private, Taxi, Fleet, and Two-wheeler. The import file keeps the source type and a proposed segment. It does not write that mapping until it is approved.

### 7. What must not change

- Do not drop or renumber `products.id`.
- Do not change stock-lot, bill-line, purchase-line, or price-version foreign keys.
- Do not load RSP or MRP into Price Lists as selling prices.
- Do not create duplicate products for the same brand, size, and pattern.
- Do not import quarantined customers or their vehicles until the hold is resolved.

## Modules affected by a later implementation

| Module | Why the proposal touches it |
| --- | --- |
| Products and Price Lists | SKU, basic price, MRP, nullable invoice price, Michelin and Hankook |
| Billing | Customer mobile nullability and source customer id |
| Inward | Product lookup can keep using product id; SKU is an extra identifier |
| Opening Stock | Unit cost should use basic/dealer price after the Bridgestone date correction |
| Orders and Analytics | Continue to use product id; SKU can be displayed once the column exists |

No application code was changed in this preparation task.
