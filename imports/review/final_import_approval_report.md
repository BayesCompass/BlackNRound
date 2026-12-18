# Final import approval report

Date: 18 December 2026.

This package is ready for review. Nothing was imported. No database was opened. No migration was run. Application code and the original source files were not changed.

## Decision

Stop here until the business approves this package. Database population has not started.

## Pricing decision applied

Every product and current supplier price row keeps three separate fields:

- `basic_dealer_price`
- `rsp`
- `mrp`

`selling_price` is blank on all 276 products and all 276 current price rows. RSP and MRP were not copied into a selling price. Missing invoice prices and GST amounts were left blank. No missing price was calculated.

## Yokohama verification

The original scan `05_Yokohama_Scanned_Copy.jpg` was reopened at 1736 × 1704 and read again in enlarged bands, including row 2 and row 25.

All 27 rows were readable. For every row, size, pattern, LI/SI, basic/dealer price, RSP, and MRP were confirmed on the scan. GST amount is printed. Item code and invoice price are not printed.

The answer key was used only as a secondary check. All 27 verified rows agree with it. No Yokohama value was guessed. No row remains unresolved.

The verified rows are in `imports/review/yokohama_verification.xlsx`.

## Bridgestone valuation correction

Stock is dated 30-Nov-2026. The Bridgestone circular says old basic prices apply through that date, and revised prices apply from 01-Dec-2026.

The source stock file valued Bridgestone rows at the revised basic. The import file keeps that source value and adds a corrected value using the old basic.

| Item | Value |
| --- | --- |
| Bridgestone stock rows | 48 |
| Bridgestone quantity | 291 |
| Source Bridgestone value, at revised basic | 2,068,085.91 |
| Corrected Bridgestone value, at old basic | 1,998,150.50 |
| Reduction | 69,935.41 |
| Source stock value, all brands | 19,867,851.81 |
| Corrected stock value, all brands | 19,797,916.40 |

Example: `BS-B290-1558013` source purchase basic 3,531.61, valuation basic 3,412.18.

Both price versions are preserved:

- Historical file: 28 old basics, effective through 30-Nov-2026. The circular does not print the date those old prices started, so effective-from is blank. RSP and MRP are blank on the historical rows because the circular prints them once and does not label them as old prices.
- Current file: 28 revised basics, effective from 01-Dec-2026, with the printed RSP and MRP.

## Accepted records

| File | Accepted rows |
| --- | ---: |
| Products | 276 |
| Current supplier prices | 276 |
| Historical Bridgestone prices | 28 |
| Stock rows | 471 |
| Customers | 1,976 |
| Vehicles linked to accepted customers | 2,581 |

Stock quantities after using the workbook once:

- Shop: 1,215
- Godown: 1,871
- Total: 3,086

The CSV was not counted a second time.

Of the accepted customers, 1,972 are ready and 4 are included with a review flag because the last visit is in February 2027. Of the accepted vehicles, 8 keep their original registration or tyre-size text and are flagged for review.

## Quarantined or held records

| Record | Count | Reason |
| --- | ---: | --- |
| Customers | 34 | 8 missing mobiles, 6 mobiles that are not 10 digits, 20 rows in 10 duplicate-mobile groups |
| Vehicles | 35 | Linked to a quarantined customer |

Duplicate-mobile groups were not merged. Missing mobiles were not invented. The current customer table requires a mobile, so missing-mobile customers cannot be imported until that rule changes or a mobile is supplied.

One held vehicle, `V01240`, also has a tyre size written as `205/55R16`.

## Missing or unresolved values

- Selling price: blank on all 276 products and all current price rows.
- Product-master invoice price: blank. The master does not print prices.
- Current invoice price not printed: 166 rows.
- Current GST amount not printed: 139 rows.
- Source item code not printed: 112 rows, for Apollo, Yokohama, JK Tyre, and Hankook. The matched master SKU is stored separately as `product_sku`.
- Historical Bridgestone effective-from date: not printed.
- Historical Bridgestone RSP and MRP: not stored, because the circular does not say those printed consumer prices are the old prices.
- Four master products have no stock row: `APL-ALNA-2156016`, `CEAT-MILA-1558013`, `JK-VECT-1458013`, `MIC-ENER-2056515`. No quantity was invented.

## Manual verification decisions

- Yokohama: all 27 rows verified by reading the scan. Status is verified.
- Other supplier lists: accepted from the audited extraction, with printed prices only.
- Bridgestone stock valuation: corrected to the old basic for 30-Nov-2026.
- Customer segment mapping is proposed, not approved: Retail to Private, Fleet to Fleet, Corporate to Fleet. Source type is preserved on every customer row.
- Registration and tyre-size originals were preserved. They were not rewritten.

## Proposed database changes

The products table has no SKU column. See `docs/schema_change_proposal.md`.

The proposal adds a unique SKU, Michelin and Hankook brand rows, nullable basic/dealer price and MRP, preservation of HSN, and no copy of RSP or MRP into selling price. It keeps existing product IDs and foreign keys. Customer mobile would need to become nullable before missing-mobile rows can be stored as NULL.

## Decisions still requiring approval

1. Approve Retail to Private and Corporate to Fleet, or name a different segment mapping.
2. Approve the Bridgestone stock valuation correction.
3. Approve adding a SKU column and Michelin and Hankook brands.
4. Decide whether products may be stored before invoice price and selling price exist.
5. Decide whether customer mobile may be NULL, and whether source customer IDs should be stored.
6. Decide whether the 4 future last-visit customers and 8 flagged vehicles may be imported as review records.
7. Confirm that Price Lists will receive selling prices later, separately from this supplier package.

## Package files

Under `imports/review/`:

- `final_product_master.xlsx` and `.csv`
- `final_supplier_prices.xlsx` and `.csv`
- `bridgestone_historical_prices.xlsx` and `.csv`
- `final_stock_import.xlsx` and `.csv`
- `final_customer_import.xlsx` and `.csv`
- `final_vehicle_import.xlsx` and `.csv`
- `quarantine_report.xlsx`
- `yokohama_verification.xlsx`
- `reconciliation_report.md`
- `schema_change_proposal.md`
- `final_import_approval_report.md`
