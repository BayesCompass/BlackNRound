# Phase 1 import preflight: products and supplier prices

Date: 18 December 2026.

This is a documentation and design refinement only. No database was opened. No migration was created or run. No record was inserted, updated, or deleted. Application code, original HTML, source files, and the approved import package were not changed. Stock, customers, and vehicles are outside this phase.

The application is at the import-readiness revision `a1c4e82b91d7`. That revision was not re-checked in a database during this refinement, because this task forbids opening `black_n_round` and `black_n_round_test`.

## Decision

The approved product and supplier-price files are internally consistent and match each other.

They are not ready for a complete Phase 1 import yet. Supplier reference prices must be stored only in `supplier_price_records`. They must not be written onto the live `products` price columns. The table defined below must be approved and added before any import write.

`apply_due_prices` copies the latest effective Price Lists line onto the live product, including Basic/Dealer Price, invoice, RSP, MRP, and selling price. `save_price_list` and `_remember_price` read those same live product columns back into Price Lists. A supplier price stored on the product row would later be overwritten when the shop saves or applies its own Price Lists.

Do not use the shop product CSV importer for this package.

## 1. Import architecture

### Product CSV import

`POST /api/v1/products/import/preview` and `POST /api/v1/products/import` accept a shop CSV. Required columns are `brand_code`, `size`, `pattern`, `load_index`, `speed_rating`, and `gst_code`. Optional columns include SKU, Basic/Dealer Price, RSP, MRP, invoice, selling, HSN, GST rate, and XL.

The approved review files do not use that header. The product master uses `sku`, `brand`, `size`, `pattern`, and separate price columns. The supplier-price files use `product_sku` and `supplier_brand`.

The shop importer also:

- creates a product through `create_product`
- marks the product `added_by_shop`
- creates price-list version 1 for a brand that has none
- writes a `price_version_lines` row for the new product

That path would mix this supplier package with application Price Lists history. It is not the Phase 1 import path.

A later controlled import, after approval, should read the approved CSV files directly, match products, and write only the tables named in this plan. The XLSX and CSV copies of each approved file contain the same headers and the same cell values. Import one copy of each file, not both.

### Product storage

`products.id` remains the application key. Billing, stock, orders, and price-version lines keep using that id. Discount targets stay `sku:{product.id}`.

Phase 1 writes product identity only:

| Source field | Product column |
| --- | --- |
| Master SKU | `products.sku` |
| Brand name | `catalogue_brands`, then `products.brand_id` |
| Size | `tyre_sizes`, then `products.size_id` |
| Pattern | `products.pattern` and `products.pattern_key` |
| Load index and speed letter | `products.load_index`, `products.speed_rating` |
| XL | `products.extra_load` |
| HSN `40111010` | `products.hsn` |
| GST category `car` | `products.gst_code` |

Phase 1 leaves these live product price columns NULL:

- `products.basic_dealer_price`
- `products.invoice_price`
- `products.rsp_price`
- `products.mrp`
- `products.selling_price`

The product master and the current supplier-price file both contain Basic/Dealer Price, RSP, and MRP. Those values are supplier reference prices. The master notes say so. They are stored on `supplier_price_records`. They are not copied onto the product row.

`products.selling_price` stays NULL until the shop configures its actual selling prices in Price Lists.

Identity remains unique on dealer, brand, size, and pattern. Source SKU is unique per dealer.

Brand names in the files map to existing catalogue codes:

| File brand | Code |
| --- | --- |
| MRF | MRF |
| Apollo | APL |
| CEAT | CEAT |
| Bridgestone | BS |
| Yokohama | YK |
| Goodyear | GY |
| JK Tyre | JK |
| Continental | CON |
| Michelin | MIC |
| Hankook | HK |

### Supplier identity

The price files name the manufacturer in `supplier_brand`. They do not name a supplier company.

Evidence from the approved files, read without changing them:

- `supplier_brand` has the same ten values as the product-master `brand`: Apollo, Bridgestone, CEAT, Continental, Goodyear, Hankook, JK Tyre, MRF, Michelin, Yokohama.
- On all 276 current rows, `supplier_brand` equals the matched product `brand`.
- All 28 historical rows have `supplier_brand = Bridgestone`.
- Each price file comes from one manufacturer list: MRF, Apollo, CEAT, Bridgestone, Yokohama, Goodyear, JK Tyre, Continental, Michelin, or Hankook.
- No row carries a supplier-company name, GSTIN, contact, phone, or credit terms.

The application `suppliers` table stores a company the workshop buys from. A supplier row has a company name, GSTIN, contact, phone, email, credit days, and a list of brand codes. That is a different identity from the tyre manufacturer.

`supplier_price_records` therefore stores `manufacturer_brand`, copied from `supplier_brand`, and `brand_id`, pointing at `catalogue_brands`. It has no `supplier_id`. Phase 1 does not insert, update, or invent `suppliers` rows from manufacturer names.

If a later file names an actual supplier company, that company belongs on `suppliers` and needs its own approved design. Manufacturer name alone is not enough to create that company.

### Application pricing stays independent

`price_versions` and `price_version_lines` are the shop's Price Lists history. A version has `effective_on` and no end date. A line stores the shop's Basic/Dealer Price, invoice, RSP, MRP, and selling price together.

`save_price_list` writes a new application version. Before that, it copies the live product prices onto the current version through `_remember_price`. `apply_due_prices` copies the latest effective version line back onto the live product.

Phase 1 keeps that application path separate:

- Supplier circular history is stored only in `supplier_price_records`.
- `price_versions` and `price_version_lines` receive no supplier circular rows.
- Supplier price import creates no Price Lists version.
- `apply_due_prices` does not read, rewrite, or delete `supplier_price_records`.
- A later Price Lists save may write the shop's own prices onto `products`. Those product columns remain application prices. They are not the supplier reference store.
- Billing continues to read `products.selling_price`. That column stays NULL until the shop sets selling prices. A missing selling price is not filled from RSP, MRP, or the supplier basic.

## 2. `supplier_price_records` design

Do not implement this until it is approved.

### Why a nullable unique key is not enough

PostgreSQL treats NULL values as distinct in a unique constraint. A unique key on dealer, product, role, `effective_from`, and `effective_to` would not stop duplicates when a date is NULL.

That matters here:

- Every historical Bridgestone row has `effective_from` NULL, because the source does not give that date.
- Every current row has `effective_to` NULL.

A second import of those rows could insert another copy without violating that unique constraint. The table therefore uses partial unique indexes whose indexed columns are required and not NULL for the rows they cover. It does not use one unique constraint across nullable dates.

`source_filename` plus `source_ref` is also not a unique key. Several current MRF rows share `01_MRF_Standard_Table.pdf` and `page 1`.

`import_batch` is not part of any unique key. If it were, a second batch could insert the same product price again.

### Columns

| Column | Rule |
| --- | --- |
| `id` | Primary key |
| `dealer_setup_id` | Required |
| `product_id` | Required, references `products.id` |
| `brand_id` | Required, references `catalogue_brands.id`. This is the manufacturer brand, not a supplier company |
| `manufacturer_brand` | Required text, copied from source `supplier_brand` |
| `price_role` | Required. `current` or `historical` |
| `effective_from` | Date, nullable only for historical rows |
| `effective_to` | Date, nullable only for current rows |
| `basic_dealer_price` | Nullable numeric, never negative |
| `rsp_price` | Nullable numeric, never negative |
| `mrp` | Nullable numeric, never negative |
| `invoice_price` | Nullable numeric, never negative. Store the printed invoice only |
| `gst_amount` | Nullable numeric, never negative. Store only a printed GST amount |
| `source_item_code` | Nullable |
| `source_filename` | Required |
| `source_ref` | Nullable source reference |
| `verification_status` | Required |
| `import_batch` | Required text key for the Phase 1 load that last wrote the row |

There is no selling-price column and no `supplier_id` column. Missing source values stay NULL. Do not fill a blank invoice, GST amount, source item code, source reference, RSP, MRP, or historical effective-from.

### Check constraints

```sql
ALTER TABLE supplier_price_records
  ADD CONSTRAINT ck_supplier_price_role
  CHECK (price_role IN ('current', 'historical'));

ALTER TABLE supplier_price_records
  ADD CONSTRAINT ck_supplier_price_current_dates
  CHECK (
    price_role <> 'current'
    OR (effective_from IS NOT NULL AND effective_to IS NULL)
  );

ALTER TABLE supplier_price_records
  ADD CONSTRAINT ck_supplier_price_historical_dates
  CHECK (
    price_role <> 'historical'
    OR effective_to IS NOT NULL
  );

ALTER TABLE supplier_price_records
  ADD CONSTRAINT ck_supplier_price_amounts
  CHECK (
    (basic_dealer_price IS NULL OR basic_dealer_price >= 0)
    AND (rsp_price IS NULL OR rsp_price >= 0)
    AND (mrp IS NULL OR mrp >= 0)
    AND (invoice_price IS NULL OR invoice_price >= 0)
    AND (gst_amount IS NULL OR gst_amount >= 0)
  );
```

A historical row may keep `effective_from` NULL. A current row must have `effective_from` and must have `effective_to` NULL.

For this package, every current row uses `effective_from = 2026-12-01`, and every historical Bridgestone row uses `effective_to = 2026-11-30` with `effective_from` NULL.

### Unique indexes

1. One current record per dealer and product for the relevant import period:

```sql
CREATE UNIQUE INDEX uq_supplier_price_current_period
ON supplier_price_records (dealer_setup_id, product_id, effective_from)
WHERE price_role = 'current';
```

`effective_from` is required on every current row, so this index cannot be bypassed by a NULL date. For Phase 1, that period starts on 01-Dec-2026. A second current row for the same dealer, product, and start date is rejected.

2. At most one open current record per dealer and product:

```sql
CREATE UNIQUE INDEX uq_supplier_price_one_open_current
ON supplier_price_records (dealer_setup_id, product_id)
WHERE price_role = 'current' AND effective_to IS NULL;
```

Phase 1 current rows have no end date, and the current-row check requires `effective_to` to stay NULL. This index therefore allows only one current record per dealer and product. A later import period cannot insert a second current row while that open current row remains. Any later period change needs a separate approved design.

3. Historical records cannot be duplicated, including when effective-from is NULL:

```sql
CREATE UNIQUE INDEX uq_supplier_price_historical_period
ON supplier_price_records (dealer_setup_id, product_id, effective_to)
WHERE price_role = 'historical';
```

`effective_to` is required on every historical row. The 28 Bridgestone rows end on 2026-11-30, so each dealer and product can have only one historical row for that end date. A NULL `effective_from` does not create a second allowed row.

### How the indexes stop a repeated import

A repeated import looks up the existing row first, then updates that same id.

- Current lookup: dealer, product, role `current`, and `effective_from = 2026-12-01`.
- Historical lookup: dealer, product, role `historical`, and `effective_to = 2026-11-30`.

If the lookup finds one row, the import updates it. If the lookup is skipped and the import tries to insert, the partial unique index rejects the second row. A NULL historical `effective_from` or a NULL current `effective_to` cannot open a second slot, because those NULL dates are not part of the unique index.

The same indexes also stop two current rows for one dealer and product in the Phase 1 period, and two historical Bridgestone rows ending on 2026-11-30.

### What this table does not do

- It does not store selling price.
- It does not store a supplier company.
- It does not write supplier prices onto `products`.
- Price Lists, Billing, and `apply_due_prices` do not read or write it.
- Historical Basic/Dealer Price is not copied onto `products.basic_dealer_price`.

## 3. File validation

Files checked, without modifying them:

- `imports/review/final_product_master.csv` and `.xlsx`
- `imports/review/final_supplier_prices.csv` and `.xlsx`
- `imports/review/bridgestone_historical_prices.csv` and `.xlsx`

Each XLSX matches its CSV: same header, same row count, same cell values.

### Counts

| Check | Result |
| --- | --- |
| Product rows | 276 |
| Unique product SKUs | 276 |
| Duplicate product SKUs | 0 |
| Unique brand + size + pattern | 276 |
| Current supplier price rows | 276 |
| Unique current price SKUs | 276 |
| Historical Bridgestone rows | 28 |
| Unique historical SKUs | 28 |
| Product SKU missing a current price | 0 |
| Current price SKU missing a product | 0 |
| Historical SKU missing a product or current Bridgestone price | 0 |
| Current Bridgestone SKU missing a historical price | 0 |

Brand counts match on the product file and the current price file: MRF 29, Apollo 30, CEAT 28, Bridgestone 28, Yokohama 27, Goodyear 29, JK Tyre 28, Continental 26, Michelin 24, Hankook 27. `supplier_brand` matches the product brand on every current row.

### Matching

For all 276 SKUs, brand, size, pattern, Basic/Dealer Price, RSP, and MRP are the same on the product master and the current supplier-price file.

All 28 historical rows match the product size, pattern, and load/speed. Each historical basic differs from the current Bridgestone basic.

Every historical row ends on `2026-11-30`. Every current Bridgestone row begins on `2026-12-01`. Every other current price row also begins on `2026-12-01`. No current row has an end date. Every historical effective-from is blank.

All 276 products are `accepted`. All 276 current prices and all 28 historical prices are `verified`.

SKU length, pattern length, and size length all fit the current columns. Every size uses the catalogue form, such as `145/80 R13`. There are 30 sizes. Within each size, load index and speed letter do not vary. Speed letters are H, T, V, and W. Nine products are XL. Their `load_speed` text includes `XL`, while `speed_rating` stays the letter and `xl` stays `XL`. That is a format split, not a mismatch.

Every product HSN is `40111010`. Every product GST code is `car` and every product GST rate is 18. Where the current price file prints an HSN, it is `4011 10 10`, the same code with spaces. 219 current price rows leave HSN blank. All 28 historical rows leave HSN blank. The product import stores the product-master HSN `40111010`. Supplier HSN stays on the source file and is not written onto the product.

### Prices kept separate

| Field | Product master | Current supplier prices | Historical Bridgestone |
| --- | ---: | ---: | ---: |
| Basic/Dealer Price present | 276 | 276 | 28 |
| RSP present | 276 | 276 | 0 |
| MRP present | 276 | 276 | 0 |
| Invoice price present | 0 | 110 | 0 |
| Invoice price blank | 276 | 166 | 28 |
| Selling price blank | 276 | 276 | 28 |
| GST amount blank | not on master | 139 | 28 |
| Source item code blank | not on master | 112 | 0 |

No selling price is filled. No selling price equals RSP or MRP, because every selling price is blank.

The product master leaves invoice price blank on all 276 rows. The current supplier-price file prints an invoice price on 110 rows: MRF 29, Goodyear 29, CEAT 28, Michelin 24. The other 166 current invoice prices are blank: Apollo 30, Bridgestone 28, JK Tyre 28, Yokohama 27, Hankook 27, Continental 26. Where invoice, basic, and GST amount are all printed, printed invoice equals basic plus GST amount. The import stores the printed invoice on `supplier_price_records`. It does not calculate a missing invoice, and it does not write the printed invoice onto `products.invoice_price`.

GST amount is blank on 139 current rows: Apollo 30, Bridgestone 28, JK Tyre 28, Hankook 27, Continental 26. Source item code is blank on 112 current rows: Apollo 30, JK Tyre 28, Yokohama 27, Hankook 27. Those blanks stay blank.

Historical RSP, MRP, invoice, GST amount, and selling price are blank on all 28 rows. The approval report says the circular does not label the printed consumer prices as old prices. Those missing values stay NULL. They are not stored as a selling price, because `supplier_price_records` has no selling-price field.

### Mismatches

No identity mismatch and no Basic/Dealer Price, RSP, or MRP mismatch was found.

Reported differences that are not identity failures:

- Product-master invoice price is blank on all 276 rows. Current supplier invoice price is printed on 110 rows and blank on 166. The printed invoice is stored only on the current supplier-price record, and stays NULL when that file is blank.
- Product-master HSN is `40111010`. Current supplier HSN is blank or `4011 10 10`.
- `supplier_brand` is the manufacturer name. It matches the product brand. It is not a supplier-company name.
- Historical effective-from is blank on all 28 rows.
- Historical RSP and MRP are blank on all 28 rows.
- Selling price is blank on every product, current price, and historical price row.
- Product-master Basic/Dealer Price, RSP, and MRP match the current supplier file. Those matching values are still supplier reference prices, so they are stored in `supplier_price_records` and left NULL on the product row.

## 4. Database import plan

This plan is not executed by this refinement.

### Tables and expected rows

After `supplier_price_records` exists, and only against `black_n_round_test`:

| Table | Expected Phase 1 rows | Notes |
| --- | ---: | --- |
| `products` | 276 | Insert identity, or update an existing match without changing `products.id`. Leave all five product price columns NULL |
| `tyre_sizes` | up to 30 new labels | Insert a size only when that label is absent. Required load and speed come from the products of that size |
| `supplier_price_records` | 304 | 276 current rows effective from 01-Dec-2026, and 28 historical Bridgestone rows effective through 30-Nov-2026 |
| `products` price columns | 0 supplier prices written | Basic, invoice, RSP, MRP, and selling stay NULL |
| `price_versions` | 0 new or changed rows | Do not create application Price Lists versions |
| `price_version_lines` | 0 new or changed rows | Do not write supplier circular history here |
| `suppliers` | 0 new or changed rows | Do not create supplier companies from manufacturer names |
| `catalogue_brands` | 0 new rows if MIC and HK already exist | Do not invent brands |
| `gst_categories` | 0 new rows | Use existing `car` |
| Stock, customers, vehicles | 0 | Out of scope |

Current supplier-price records store the current file values, including a NULL invoice, GST amount, source item code, or source reference where the file is blank. Historical records store the old Bridgestone basic, `effective_to = 2026-11-30`, and NULL `effective_from`, RSP, MRP, invoice, and GST amount.

### Product matching

Match in this order. Do not guess.

1. Look up the product by dealer and source SKU.
2. If that SKU matches exactly one product, keep that `products.id`.
3. If the SKU match and the file identity disagree, stop and report the conflict. Do not move the SKU onto another product and do not create a second product.
4. Use brand, size, and pattern only when the source SKU is not already stored.
5. The fallback is allowed only when exactly one product has that dealer, brand, size, and pattern, and that product has no SKU or the same SKU.
6. If the fallback finds more than one product, report an ambiguous match and stop the batch.
7. If the fallback finds one product whose SKU is a different non-blank SKU, report the conflict and stop the batch.
8. If neither the SKU nor the controlled fallback finds a product, insert a new product and use the new id.
9. Never change an existing `products.id`.
10. Confirm `supplier_brand` equals the matched product brand. If it does not, stop and report the conflict.

Also reject the batch before writing if the file itself repeats a SKU or a brand, size, and pattern.

Existing unique constraints `uq_products_dealer_sku` and `uq_products_identity` remain the database guard.

A product update may fill a missing SKU or identity field. It must not write supplier Basic/Dealer Price, RSP, MRP, invoice, or selling price onto the product. If an existing product already has application prices, leave those product price columns unchanged.

### Idempotent supplier-price writes

For each current row, look up `dealer_setup_id`, `product_id`, `price_role = current`, and `effective_from = 2026-12-01`.

For each historical row, look up `dealer_setup_id`, `product_id`, `price_role = historical`, and `effective_to = 2026-11-30`.

- If one row exists, update that same record id. Do not insert.
- If no row exists, insert one row.
- If more than one row exists, stop. Do not choose one.

A repeated import of the same approved files therefore updates the same 304 supplier-price records and the same product ids. The partial unique indexes reject a duplicate insert if the lookup is skipped. Product price columns stay NULL on products created by this batch. A repeated import does not copy supplier prices onto those product columns.

### Current and historical prices

Store the 276 current rows, including the 28 revised Bridgestone rows, with role `current` and `effective_from = 2026-12-01`. Store the 28 historical rows with role `historical`, `effective_to = 2026-11-30`, and `effective_from` NULL.

Do not copy either set onto `products`. Do not copy either set into `price_version_lines`. Do not let `apply_due_prices` read `supplier_price_records`. A later Price Lists save may create application selling-price history from the shop's own prices. That save must not update or delete `supplier_price_records`.

### Rollback

Run the approved import in one transaction. If any row fails validation, or any match is ambiguous, roll the transaction back and write nothing.

Before the first write, save a snapshot of the products, tyre sizes, and supplier-price records that the batch may touch. This refinement did not take that snapshot, because it did not open the database.

After a successful import, rollback is safe only while no stock lot, bill line, order line, or application price-version line points at a product inserted by this batch. In that case:

1. Delete `supplier_price_records` inserted by this `import_batch`.
2. Restore supplier-price records that existed before the batch from the snapshot.
3. Delete products inserted by this batch, identified by the approved SKUs and the snapshot.
4. Restore products that already existed, including their previous ids and any application price columns, from the snapshot.
5. Delete a `tyre_sizes` row created by this batch only if no remaining product uses it.
6. Do not delete catalogue brands, GST categories, suppliers, `price_versions`, or `price_version_lines`.

If stock, bills, or Price Lists already reference a product inserted by this batch, do not delete that product. Stop and report the dependency.

## 5. Proposed import sequence

Do none of these writes until explicit approval.

1. Approve the `supplier_price_records` table, manufacturer columns, check constraints, and partial unique indexes. Do not implement them before that approval.
2. After approval, add that migration and apply it only to `black_n_round_test`.
3. Re-read the approved CSV files and repeat the counts in this report.
4. Open `black_n_round_test` read-only. Confirm the database name, revision, brand rows, GST category `car`, existing products, existing price versions, existing suppliers, and existing supplier-price rows. Do not open `black_n_round`.
5. Save the pre-import snapshot.
6. In one transaction, insert missing sizes, insert or update the 276 product identities, and insert or update the 304 supplier-price records.
7. Store Basic/Dealer Price, RSP, MRP, printed invoice price, GST amount, effective dates, manufacturer brand, source filename, source reference, and verification status on `supplier_price_records` only. Leave missing source values NULL. Do not calculate missing prices.
8. Leave `products.basic_dealer_price`, `products.invoice_price`, `products.rsp_price`, `products.mrp`, and `products.selling_price` NULL on every product created by this batch. Do not overwrite application prices already stored on a matched product.
9. Do not write or update `price_versions`, `price_version_lines`, or `suppliers`.
10. Verify 276 products, 276 current supplier-price records, 28 historical supplier-price records, 0 supplier prices on product rows, 0 product selling prices, 0 new Price Lists versions, 0 new supplier companies, no selling-price column on supplier-price records, and unchanged product ids for any product that already existed.
11. Do not import stock, customers, or vehicles in this phase.

## 6. Readiness

| Item | Status |
| --- | --- |
| 276 products | File-ready as catalogue identity |
| 276 current supplier prices | File-ready for `supplier_price_records` |
| 28 historical Bridgestone prices | File-ready, schema not ready |
| Product price columns | Remain application prices, and stay NULL in Phase 1 |
| Selling prices | Correctly blank until the shop configures Price Lists |
| Missing invoice prices | Correctly blank. 166 current rows stay NULL on the supplier-price record |
| `supplier_brand` | Manufacturer brand. Not a supplier company |
| Shop product CSV importer | Not suitable for this package |
| Complete Phase 1 database import | Not ready until `supplier_price_records` and its unique indexes are approved |

## Safety confirmation

- No database was opened.
- `black_n_round` was not connected, migrated, or modified.
- `black_n_round_test` was not connected or modified.
- No migration was created or run.
- Application code and original source files were not changed.
- The approved import package was not modified.
- Stock, customers, and vehicles were not imported.
- Nothing was committed or pushed.

Stop here until the `supplier_price_records` design and the Phase 1 import writes are explicitly approved.
