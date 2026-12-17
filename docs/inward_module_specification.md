# Inward & Invoices — specification from the reference HTML

Source: the supplied `black-n-round` HTML, functions `vInward`, `vNewInward`, `postInward`, `invStatus`, `taxRows`, `interState`, `vCN`, `cnExpected`, `cnSaveSup`, `rpSave`, `exOpen`, and the opening-stock save `lsSave`. This file records that behaviour. It does not import the HTML’s sample invoices, suppliers, or stock.

The screen is one page with a header action and three subtabs.

## Header

- Title: Inward & Invoices.
- Button: `+ Cash expense`. Opens a dialog: Head, Amount, Note, Add expense.
- Heads: Staff tea & food, Fuel & conveyance, Loading & freight, Shop upkeep, Staff advance, Other.
- Amount must be greater than 0. Toast: `Expense added · ₹{amount} from cash`.
- The expense is cash. It does not change stock.

## Purchase invoices

Filters: Open, Overdue, Due, Paid, All. Default is Open.

Status, from `invStatus`:

- Paid when paid is within ₹1 of the invoice amount.
- Otherwise Overdue when the due date is before today.
- Otherwise Due.

Open means not Paid. Open, Due, and Overdue sort by due date, earliest first. The list shows 50 rows and a note when more exist.

KPIs:

- Open balance: unpaid invoice balances, and the count.
- Overdue: balances whose status is Overdue.
- Due in 7 days: status Due and due date on or before today + 7.
- Cash discount if paid now: for unpaid invoices still inside 7 days of the invoice date, `(amount / 1.18) × brand cash-discount fraction`.

Columns: Supplier, Invoice, Date, Received at, Tyres, Amount, Due, Paid, Balance, Status, and Record payment when not Paid. A paid row shows the paid-on date instead of the button.

Due cell: when the invoice is unpaid, still inside 7 days, and the brand cash discount is not zero, show `Pay by {invoice date + 7}: save ₹{that discount}`.

Record payment dialog (`rpOpen` / `rpSave`):

- Amount, defaulting to the balance.
- Mode: Cash, UPI, Card, Bank transfer, Cheque. Supplier default is Bank transfer.
- Date is today and is not editable.
- Reference (UTR / cheque no.) is optional.
- Amount must be greater than 0. The applied amount is capped at the balance.
- Toast: `Payment recorded: ₹{amount} to {supplier}`.
- The invoice row is kept. Paid only increases.

## Credit notes

KPIs: To come, Late, Received, Kept on account.

Expected rows come from `cnExpected`:

- A posted invoice does not create a cash-discount credit note. `postInward` sets `cnPending` to 0.
- A scheme that has closed with an unpaid earned amount is expected, reason Scheme payout, expected by the scheme end + 30 days.
- Columns: Brand, For, Amount, Expected by, Received.
- Late when expected-by is before today.

Received table: Date, Brand note no., Supplier, Reason, Against, Taxable, GST, Amount, Used as.

Record a credit note:

- Supplier, brand note number, reason, against invoice (or None), amount including GST if any, use as Against invoice or On account.
- Amount must be greater than 0.
- Against invoice requires an invoice. Otherwise: `Pick the invoice, or use it “On account”.`
- Reasons that reverse GST (Rate difference, Billing error, Goods returned, Short supply, Damaged in transit, Wrong item supplied) split the amount at 18%: GST = amount − amount / 1.18. Other reasons store no GST. The HTML uses 18% here, not the product’s GST category.
- Applied to an invoice: paid increases by the lesser of the note and the balance, as a payment of mode Credit note. Any remainder is kept On account.
- A scheme note increases that scheme’s received amount.
- The note is appended. It does not delete the invoice and, in the HTML, it does not change stock lots.

Reason groups: Discounts and schemes; Price; Goods; Claims and support. The full reason list is in the HTML `CNGRP`.

## New inward

Empty state: upload a PDF or photo, or Use sample invoice.

- Choosing a file does not parse it. The handler replaces the draft with `sampleDraft()` (MRF/KCH/88214 and four MRF lines, including one unmapped line) and toasts `Invoice read. Check the highlighted lines.`
- Use sample invoice loads that same draft.
- Those lines are demo data. This application must not store them.

Check and post, once a draft exists:

- Supplier (or + Add new supplier, which opens Settings → Suppliers).
- Invoice no., Date, Supplier GSTIN (read-only), Credit days (read-only, from the supplier, default 30).
- Paid to supplier: Not paid, or Paid.
- Lines: text as on the invoice, SKU, Qty, Rate, Trade %, DOT, Put stock in, Check.
- The HTML SKU list is MRF only because the sample invoice is MRF. `+ New SKU` does not create a product. Toast: `New products come from the tyre company’s catalogue. Ask the brand rep or Black’N’Round support to add it.`
- Trade % is shown as text from the price-list trade discount. It is not an input.
- Check: no SKU → `Map to a SKU` (post disabled). Rate differs from the price-list invoice → `Rate ₹x vs price list ₹y`. Otherwise `OK`.
- Totals: taxable = Σ qty × rate × (1 − trade% / 100). GST is `taxRows`: group that taxable by the product GST rate, tax = round(taxable × rate) / 100. Same state shows GST; another state (`interState`, supplier GSTIN state code ≠ home state from the dealer GSTIN) shows IGST. Total = taxable + GST.
- Due date shown as today + credit days.
- Post stays disabled until every line has a SKU.
- Discard clears the draft.

`postInward` then:

- Skips a line with no SKU.
- Lot cost = rate × (1 − trade% / 100), ex-GST. The lot stores the invoice rate as `invU` and that cost as `cost`.
- Lot quantity and unsold start equal. DOT is stored as typed. Location is the line’s location.
- The purchase bill brand is hardcoded MRF. Invoice day and lot day are today, not the date field. Due is today + credit days. Amount is taxable + an unrounded GST sum (`qty × cost × gst% / 100`), which can differ from the rounded `taxRows` total on the form.
- Paid now sets paid to the full amount and paid-on to today, with an empty payment list.
- `cnPending` is 0.
- Toast: `{qty} tyres posted to stock · invoice added, due {date}`.
- The draft is dropped and the Purchase invoices tab is shown.
- There is no edit or delete of a posted invoice.

## GST

- Product GST rate and HSN come from the product’s GST category.
- Home state is the first two digits of the workshop GSTIN.
- Supplier state is the first two digits of the supplier GSTIN. A missing or non-numeric prefix is not interstate.

## Opening stock (Settings, same lots)

Not an Inward subtab. `lsSave` writes the same lot list:

- Per location, per size: quantity added, cost per tyre ex-GST (default `cost().bill` from the price list, editable), optional DOT.
- DOT, when present, must be week/year (`38/26`), week 1–53, and not a future week. Otherwise: `DOT should be week/year, e.g. 38/26`.
- The lot is marked `opening: true`. Cost is the entered cost. There is no supplier invoice.
- Later purchases, sales, and transfers are the only other quantity changes the HTML describes.

## Scheme achievement

`achieved` sums purchase bills for the brand between the scheme start and end. Tyres use quantity. Value uses invoice value minus discount. A closed scheme with earned amount still to come becomes an expected credit note.

## What this application must not copy

- The sample draft MRF/KCH/88214 and its lines.
- Generated demo invoices, credit notes, or opening lots from the HTML data block.
- A second stock array beside the shared lots.

## Additions required for a real workshop

These are not silent. They are recorded in `docs/inventory_architecture.md` and `docs/inward_module_gap_analysis.md`.

- The date the user enters is the invoice date. The demo ignores that field and always uses today.
- The amount saved is the `taxRows` total shown on the form, not the unrounded sum inside `postInward`.
- An invoice is one brand, taken from the products on the lines, not hardcoded MRF.
- The SKU list follows the supplier’s brands when the supplier has brands. Otherwise it lists the catalogue.
- Trade % defaults from the brand trade discount and can be edited, because a bill can differ from the price list. The HTML only displays it.
- The user can add and remove lines. The demo only has the lines inside the sample draft.
- A posted line quantity must be at least 1.
- DOT, when typed on an inward line, uses the same week/year rule as opening stock.
- Paid now writes a payment row so the paid amount has a history. The demo only flips the paid flag.
- There is no Use sample invoice action, and choosing a file does not load the demo draft.
- Posted invoices, lines, lots, and movements are not updated or deleted. Payments and credit notes only append.
- A repeated supplier invoice number is rejected.
- Stock and invoices are limited to the locations the signed-in user may see.
