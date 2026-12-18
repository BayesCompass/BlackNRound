# Reconciliation report

Date: 18 December 2026.

## Products and prices

| Check | Result |
| --- | --- |
| Master products | 276 |
| Final product rows | 276 |
| Current supplier price rows | 276 |
| Historical Bridgestone rows | 28 |
| Products with blank selling price | 276 |
| Current rows with blank invoice price | 166 |
| Current rows with blank GST amount | 139 |
| Current rows with no printed item code | 112 |
| Yokohama rows visually verified | 27 |
| Yokohama rows unresolved | 0 |

Each product SKU matches one current supplier price row. Basic/dealer price, RSP, and MRP are stored separately. Selling price was not filled from RSP or MRP.

## Stock

The Excel workbook was used once. The CSV represents the same 471 rows and was not added again.

| Check | Result |
| --- | --- |
| Stock rows | 471 |
| Shop quantity | 1,215 |
| Godown quantity | 1,871 |
| Total quantity | 3,086 |
| Source stock value at basic | 19,867,851.81 |
| Corrected stock value | 19,797,916.40 |
| Bridgestone quantity | 291 |
| Bridgestone source value | 2,068,085.91 |
| Bridgestone corrected value | 1,998,150.50 |
| Valuation reduction | 69,935.41 |
| Master products with no stock row | 4 |

Quantity is unchanged. Only Bridgestone valuation changed, from the revised basic to the old basic applicable on 30-Nov-2026.

## Customers and vehicles

| Check | Result |
| --- | --- |
| Source customers | 2,010 |
| Accepted customers | 1,976 |
| Accepted customers flagged for future last visit | 4 |
| Quarantined customers | 34 |
| Source vehicles | 2,616 |
| Accepted vehicles | 2,581 |
| Accepted vehicles flagged for format review | 8 |
| Quarantined vehicles | 35 |

1,976 + 34 = 2,010. 2,581 + 35 = 2,616.

Quarantine reasons: 8 missing mobiles, 6 invalid mobiles, 20 customers in duplicate-mobile groups. Duplicate groups were not merged.
