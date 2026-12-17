# Settings depends on Products and Stock

Opening stock is part of the Settings location screen in the reference HTML. It is not implemented. Do not add a temporary stock table, a duplicate location list, or sample HTML stock.

When Products and Stock are built, they plug into the existing location rows. They do not replace `locations` or rewrite a location's name, address, or running cost.

## What Settings already stores

- Location identity: name, type, main-store flag, address.
- A godown's distance and the store it supplies.
- Monthly running cost: rent, power, staff, and other, in whole rupees.
- Removal of a location only when `location_tyre_count` is zero. The main store cannot be removed.

`location_tyre_count` sums unsold tyres on the shared `stock_lots` rows. See `docs/inventory_architecture.md`. The Stores setup step stays incomplete until the opening-stock dialog itself saves, which it does not yet.

## What Products and Stock must supply

- Product catalogue: brand, size, and pattern, so the opening-stock dialog can list sizes. The catalogue lives in `products`, `tyre_sizes`, and `catalogue_brands`.
- Stock lots, including source `opening` or `purchase`, and optional DOT (week/year, such as 38/26). Purchases already write these lots. Opening stock will call `post_opening_stock` on the same table. The Settings dialog does not call it yet.
- Opening quantity added to one existing location.
- Landing cost per tyre, taken from the price list and editable on that row.
- Stock valuation: unsold quantity times landing cost, per location and as a total.
- Per-tyre holding cost: that location's monthly running cost divided by tyres held. It stays blank when either figure is zero.
- Location removal stays blocked while any lot at that location still has unsold tyres.
- The Stores checklist item is complete only when opening stock has been entered or a real lot exists. It is not complete merely because a location row exists.

The opening-stock dialog stays on the location that was clicked. Saving it writes lots for that location id. Later purchases, sales, and transfers are the only other ways those quantities change.
