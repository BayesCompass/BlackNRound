# Shared inventory

One stock-lot model serves Inward, Settings opening stock, the Products price grid, scheme achievement, future Billing, and future Analytics. There is no second quantity table and no per-module stock copy.

## Lots

`stock_lots` is one receipt of one product at one location.

| Column | Meaning |
| --- | --- |
| `product_id` | `products.id` |
| `location_id` | `locations.id` |
| `source` | `purchase` or `opening` |
| `purchase_line_id` | Set for a purchase. Empty for opening stock. One lot per purchase line |
| `quantity_received` | Tyres received. Never reduced |
| `quantity_unsold` | Tyres still there. Changes only by a new movement |
| `unit_cost` | Ex-GST cost per tyre, fixed when the lot is created |
| `dot` | Optional week/year, such as `38/26` |
| `received_on` | Invoice date, or the day opening stock was entered |

`quantity_unsold` starts equal to `quantity_received`. It is not a replacement for history. The receipt figures stay.

## Movements

`stock_movements` is append-only.

| Kind | When | Quantity |
| --- | --- | --- |
| `receipt` | Purchase post | Positive, equal to the line quantity |
| `opening` | Opening stock | Positive |
| `sale` | Future billing | Negative. Not written yet |
| `transfer_out` / `transfer_in` | Future transfer | Pair. Not written yet |

A movement records the lot, the location, the day, and the user. Purchase movements point at the purchase line. Sale and transfer movements will point at their own documents later. Nothing in this module updates or deletes a movement.

Unsold quantity must equal the sum of that lot’s movement quantities. Posting a purchase writes the lot and its receipt together.

## Purchase cost

The HTML stores `cost = rate × (1 − trade% / 100)` on the lot, ex-GST. GST stays on the invoice. It is not part of the tyre cost.

That figure is the Products `landing_cost` formula applied to the line:

- invoice = the line rate
- the only discount passed in = the line’s trade percent, on the bill
- incentive = 0

With only that trade percent, `landing_cost().bill` equals `rate × (1 − trade% / 100)`. Cash discount, quarterly discount, yearly discount, and SKU incentive stay on the price grid. They are not silently folded into the posted lot. The cash-discount KPI is a prompt-payment saving, not a lower lot cost.

Opening stock will store the cost the user confirms. The HTML defaults that box to `cost().bill` from the price list and lets the user change it. The same `unit_cost` column holds either figure. Source tells them apart.

## Purchase documents

`purchase_invoices` and `purchase_lines` are the supplier bill. Lines reference `products.id`, `locations.id`, and the supplier on the invoice. Each line snapshots quantity, rate, trade percent, GST rate, taxable value, unit cost, DOT, and location.

Invoice total is the form’s tax rows: taxable grouped by GST rate, tax rounded to paise, IGST when the supplier GSTIN state differs from the workshop GSTIN state. A missing workshop state code is treated as inside the state.

Due date is the invoice date plus the supplier’s credit days. The brand cash-discount percent is copied onto the invoice so a later price-list edit does not rewrite history.

The same supplier cannot have the same invoice number twice, ignoring case.

`supplier_payments` only append. Paid amount only increases, and never past the balance. `supplier_credit_notes` only append. A note applied to an invoice adds a payment of mode Credit note. A scheme note increases `schemes.received`. Neither deletes a lot.

`cash_expenses` are the header cash expense. They are not stock.

## Who can see what

Owner, manager, and accounts have the inward module. Counter does not. The API rejects counter with the usual module denial.

Every line location must be an active location the user may see (`assert_location`). A list hides an invoice unless every one of its line locations is visible. Accounts see purchase amounts. The inward payload does not include selling price or margin.

## How the other modules use the same rows

**Settings opening stock.** Not saved from the Settings screen yet. `post_opening_stock` writes a lot with `source = opening`, no purchase line, and a movement of kind `opening`. DOT uses the same week/year rule. `location_tyre_count` sums `quantity_unsold` at that location, so removal stays blocked while tyres remain. The Stores checklist stays incomplete until the Settings dialog itself records opening stock.

**Products.** The price-grid stock column is the sum of `quantity_unsold` for that `products.id`. Sold in 90 days stays 0 until billing writes sales. Valuation for a later report is Σ unsold × unit cost, by location and as a total.

**Schemes.** Achievement reads posted purchase lines, not a stored progress number. Tyres: sum of line quantity for that brand between the scheme dates. Value: sum of line taxable (rate after the line trade percent, ex-GST). A closed scheme with earned amount still to come appears under Credit notes.

**Billing.** A sale will insert a `sale` movement, reduce `quantity_unsold`, and refuse a quantity the lot does not have. It will not delete the purchase or the receipt.

**Analytics.** Stock value is unsold × unit cost. Purchases are the invoice and line tables. No second aggregate is stored.

## What is deliberately absent

- A stock quantity on `products` or `locations`.
- A separate opening-stock table.
- Sample lots.
- Deletes or silent edits of posted invoices, lines, lots, or movements.
