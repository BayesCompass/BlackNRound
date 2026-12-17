# Inward & Invoices — gap against the application before this module

Compared with `docs/inward_module_specification.md`, the Products, Settings, supplier, location, and auth code, and the test database at revision `c3f8a91e4b20`.

## What the application already had

- Suppliers: name, GSTIN, contact, phone, email, credit days, brands. Settings already says new inward picks from this list.
- Locations: store and godown rows, including the main Shop. `visible_location_ids` and `assert_location` exist and were waiting for stock and purchases.
- Products: `products.id`, brand, size, pattern, GST category, HSN, invoice price. `landing_cost` in `product_cost.py` is the HTML `cost()` formula.
- Brand discounts, including a trade row and a cash-discount row, stored at value 0 until the workshop edits them.
- Schemes: definition, target, benefit, and `received`. Achievement was fixed at 0. The screen already said progress waits for inward.
- Price grid stock and sold-in-90-days were fixed at 0.
- `location_tyre_count` returned 0, so a location with no real stock could be removed. The opening-stock dialog explained that lots did not exist yet and did not save.
- Roles: owner, manager, and accounts include the `inward` module. Counter does not. Accounts can see supplier bills and cannot see selling cost or margin on the products API.
- Activity log, with a database check list that did not yet include inward actions.
- Navigation showed Inward & Invoices to every role and routed it to the pending page.
- No purchase invoice, purchase line, credit note, cash expense, stock lot, or stock movement table. No `/api/v1/inward` routes.

## What was missing

| HTML behaviour | Before this module |
| --- | --- |
| Purchase invoice list, status, filters, KPIs | Pending page |
| Record payment | No table |
| Credit notes, expected scheme payouts | No table. Scheme `received` never increased from a note |
| New inward check-and-post | No form, no API |
| Lots per product, location, DOT, cost | No stock table. Grid stock stayed 0 |
| Opening stock into the same lots | Dialog did not save. Documented as waiting |
| Scheme achievement from purchases | Always 0 |
| Cash expense | No table |
| Location restriction on stock | Helpers existed, nothing called them |
| Activity on post, payment, note, expense | Actions not allowed by the check constraint |

## What must stay untouched

- CRM enquiry and pipeline calculations and workflows.
- Simulation and buy-ahead calculations.
- Dealer setup rows, settings business profile, and existing supplier and location rows. New tables reference them. They are not rewritten.
- The workshop database `black_n_round`. Migrations run only on `black_n_round_test`.
- Sample HTML invoices and opening quantities. They are not inserted.

## Necessary differences from the demo

Documented in the specification. Short form:

- No sample invoice and no fake “file was read” draft.
- Entered invoice date is stored. The demo used today.
- Saved GST is the rounded tax-row total the form shows.
- One brand per invoice, from the products.
- Trade % can be edited. Lines can be added.
- DOT on a purchase line uses the opening-stock week/year rule.
- Paid now writes a payment. Posted rows are not deleted or rewritten.
- Duplicate supplier invoice numbers are rejected.
- Users only post and list stock at locations they can see.
- A supplier with brands set can only be billed for those brands.
- Goods-return credit notes stay financial, as in the HTML. They do not remove tyres. A later return movement can do that when billing defines it.

## Closed by the inward implementation

The inspection above is the state before this module. The implementation now posts supplier invoices into `purchase_invoices` and `purchase_lines`, creates `stock_lots` and `stock_movements`, records payments, credit notes, and cash expenses, and reads those lots for the price-grid quantity, scheme achievement, and location tyre count. Tests cover that path on `black_n_round_test` at revision `e5c1a8d34f62`.

## Still not this module

- The Settings opening-stock dialog still does not save. The shared lot writer is ready for it.
- PDF and photo invoices are not parsed. The HTML does not parse them either.
- Billing does not sell stock yet. Sale movements are reserved, not written.
- Sold in 90 days stays 0 until sales exist.
- Analytics stock and purchase reports are not a screen yet. Valuation is a query on the same lots.
- Tally export is not built.
- Agentic AI is not built.
