# Reference file analysis

Read on 14 December 2026. The four files opened, and byte-for-byte copies sit in `imports/reference/`. The originals in the upload folder were not edited. Nothing was imported into PostgreSQL. CRM and Simulation were not implemented.

The HTML application and the spreadsheets are separate. The HTML builds a fictional dealer in the browser with a fixed random generator. The workbook and stock files are a separate import-test pack. Figures in the HTML are not this workshop’s books, and they are not the rows in the spreadsheets.

## Files read

| Copy in `imports/reference/` | Size | What opened |
| --- | --- | --- |
| `black-n-round 3.html` | 669,825 bytes | One HTML document, 10,369 lines. Title: Black'N'Round. |
| `BlackNRound_Sample_Customers_2000.xlsx` | 348,788 bytes | Four sheets. |
| `BlackNRound_Stock_Shop_Godown.xlsx` | 47,824 bytes | Three sheets. |
| `BlackNRound_Stock_Shop_Godown.csv` | 74,848 bytes | UTF-8 with BOM. One table, same columns as the workbook’s Stock sheet. |

The stock CSV and the workbook’s Stock sheet are the same 471 rows, same columns, same values after rounding money to two decimals. They are one stock dataset. A later import must load one of them, not both. Use the workbook when the Summary and Read me sheets should travel with the stock. Use the CSV only if the workbook is not used.

## Visual identity in the HTML

The shell is a near-black side rail (`#050506`) and a light work surface (`#f1f2f8`). The brand colour is orange (`#f26a1b`, and `#ff7d33` on the dark hero). Type is Figtree for text and Poppins for display numbers. The logo is embedded in the file. The current React shell still uses the provisional brass mark. Matching this orange identity is a later visual pass, not part of this note.

Roles in the HTML: Owner, Manager, Counter, Accounts. Each nav item is limited to some of those roles.

## Pages in the HTML

Main navigation, in order:

| Key | Label | Who sees it |
| --- | --- | --- |
| dashboard | Dashboard | Owner, Manager |
| billing | Billing & Clienteling | Owner, Manager, Counter |
| crm | CRM | Owner, Manager, Counter |
| compl | Complaints | Owner, Manager, Counter |
| prices | Products, Price & Schemes | Owner, Manager, Accounts |
| inward | Inward & Invoices | Owner, Manager, Accounts |
| analytics | Analytics | Owner, Manager, Counter, Accounts |
| sim | Simulation | Owner, Manager |
| tally | Accounts & GST | Owner, Accounts |
| settings | Settings | Owner, Manager, Accounts |

Older names are redirected. `customers` opens CRM. `growth` opens Pipeline, or reviews. `service` complaints open the Complaints page. `money` opens Dashboard or Inward. `inventory` is a stock view reached from Analytics.

Billing subtabs: New bill, Bill history.

Products, Price & Schemes: Price grid, Price lists, Schemes, Products, GST rates.

Inward: Purchase invoices, Credit notes, New inward.

Accounts & GST: GST, Tally Export.

Settings, for the owner: Business details, Stores & godowns, Suppliers, Staff & roles. A progress strip says “Setup N of 4 done” for business details, stores and godowns, suppliers, and staff. Those steps are required. The HTML does not skip them. Managers and accounts only see Suppliers.

That Settings wizard is not the monthly-expense screen already built in this project. In the HTML, each location has optional monthly running costs: rent, electricity and water, staff posted there, and other. Those amounts have no due day and no payment method. The React setup module stores named monthly expenses with a due day and Bank or UPI. Both ideas exist. They should not be collapsed without a decision.

Dashboard “Today’s focus” ranks actions by money: slow stock, overdue customers, supplier payments, scheme targets, brand payouts, lost sales from stock-outs, and customers to call. Those tiles jump to Analytics, Inward, Products, or CRM. The dashboard is a consumer of the other modules.

## CRM in the HTML

The CRM page has two subtabs only: **Enquiries** and **Pipeline**. They do not share a board.

### Enquiries (inbound)

A table, not a kanban, for the selected period.

Columns: Date, Name, Came from, Asked for, Called.

Filters: Not called, Called, All. Source filter. Empty state: “Nothing here.”

Sources:

- Walk-in, didn’t buy
- Phone call
- Instagram
- Customer referral

New enquiry form: name, phone (at least 10 digits), came from, asked for. An Instagram enquiry can be tagged to a post. Saving does not create a customer. If the phone already matches a customer, the enquiry keeps that link.

A row can be marked called. Opening an enquiry shows call history and can record what happened (`Will come in` and other outcomes), why they are not buying, and when to call again.

Lost reasons on the enquiry card: Price too high, Size out of stock, Brand not stocked, Bought elsewhere, Not now, No answer.

Follow-up choices: Tomorrow, In 3 days, In a week, In 2 weeks, In a month, No follow-up.

The generated demo also uses stage names New, Contacted, Visit booked, Won, and Lost. The screen the dealer uses for enquiries is the call list above, not those stage names. Do not treat the generator’s stage list as the form the dealer fills in.

KPIs: enquiry count, how many were called, how many are not called yet (with a 7-day count). A second card counts enquiries, calls, and misses by source.

### Pipeline (outbound)

Business accounts: taxi operators, fleets, school buses, corporates, car rentals, transporters.

Add-business form: business name, type, contact person, phone, vehicles, tyres a year (called an estimate on the form), and who they buy tyres from now. The first call is set for today.

Stages on the board: Lead, Contacted, Quote, Won. Lost sits off the open board. Cards can be dragged, or moved with the arrows. A card shows contact, vehicle count, tyres a year, last call, and next call.

KPIs:

- Calls this week against a weekly target (default 20), compared with last week.
- Calls due today and overdue.
- Open pipeline in tyres a year, and an estimated yearly value using the average tyre price.
- Won accounts, and what they have billed in the period.

Won accounts are described as billing later as Fleet customers, with their own price and credit days. That is a later link to customers and billing, not something the sample workbook already contains.

A bar chart shows calls for each of the last eight weeks. The snapshot names the stage with missed calls and the largest open account.

Call outcomes on a business card include stage, next call, and a note.

### What the CRM demo data is

Enquiries and pipeline rows in the HTML are generated. They are not the 2,010 customers in the workbook. Loading that workbook must not create enquiries or pipeline accounts. A phone match is the HTML’s own idea of a link, and it is optional.

## Simulation in the HTML

Two subtabs. Both say they do not change the books.

### Month by month

The baseline is computed from the demo’s own history, not typed in as the truth:

- Tyres sold per month, from unit sales, with the current month scaled up to a full month.
- Average selling price and true margin (selling price minus tyre cost, over sales).
- Vehicles serviced per month, and average service charge.
- Tyres bought per month and average purchase cost, from purchase invoices.
- Stock quantity and value.
- Share of sales on credit, supplier payment days, customer outstanding, supplier outstanding, and average credit outstanding.
- A seasonal index: each calendar month’s unit sales divided by the average month.

The dealer can replace the expected level and the swing:

| Input | Swing control |
| --- | --- |
| Tyres sold | ± percent, default 12 |
| Tyres bought | ± percent, default 10 |
| Vehicles serviced | ± percent, default 15 |
| Average stock held (tyres) | ± percent, default 10 |
| Average selling price per tyre | ± percent, default 4 |
| Average purchase cost per tyre | ± percent, default 3 |
| True margin | ± percentage points, default 1.5 |

Money inputs:

- Fixed expenses a month. The control runs from ₹50,000 to ₹5,00,000. The starting value is ₹1,90,000 until the dealer changes it.
- Average credit outstanding.
- Days until suppliers are paid (0–90).
- Cost of holding stock, percent a year (0–30). Starting value 12. Applied monthly to stock quantity times purchase cost.
- Cash in hand and bank balance. If the dealer has not set them, bank starts at ₹6,00,000 and cash is the demo cash balance.
- Horizon: this month, 3 months, 6 months, or 1 year.

Calculation, in `simRun`: 800 draws. A seeded normal distribution sets a level for the run, and each month wobbles again. Seasonality multiplies tyres sold, vehicles serviced, and tyres bought. Margin is clamped between −20% and 60%.

For each month:

- Sales = tyres × selling price + vehicles × service charge.
- Profit = tyre sales × margin + service charges − fixed expenses − monthly holding cost.
- Money in = sales, and in month one the gap between today’s credit outstanding and the average the dealer set.
- Supplier payments = purchases delayed by the payment-day setting, plus today’s supplier balance spread over that delay.
- Cash moves by money in, minus supplier payments, fixed expenses, and holding cost.

Outputs are the 10th, 50th, and 90th percentiles, not a single invented history:

- Sales, likely, with low and high.
- Profit, likely, with low and high.
- Lowest cash + bank.
- Chance that cash goes negative.

A cash-flow chart shows money in, paid to suppliers, fixed expenses, and cash + bank at month end. An optional table repeats those columns. The note on the screen says each month’s low and high are separate, so they do not add up to the total. “Before GST; nothing here changes your books.”

Reset restores the numbers derived from the demo history.

### Price change: buy ahead?

Inputs: brand, price-change percent, date the change starts, holding cost per month (default 2%). The date must be after today.

Selling pace is the last 90 days. Sizes that sell less than once a month are left out.

If the price rises, the screen asks how many extra weeks to cover (0–13). It buys that extra stock in the week before the change. Net saving is the price saving minus holding cost. It warns if cash and bank would fall below ₹1,00,000. The suggested week count is the best net saving that stays above that cash floor. The dealer can turn the result into an order message. That does not post a purchase invoice.

If the price falls, the advice is not to buy ahead. Stock expected to remain on the change date can be a credit to ask from the brand.

## Customer workbook

Sheet `Read me` says the file is fictional import-test data. Do not message the numbers. Emails use example.com.

### Customers (2,010 rows)

| Column | Empty cells | Notes |
| --- | --- | --- |
| Customer ID | 0 | Unique. Pattern `C` plus digits. 2,010 distinct ids. |
| Customer name | 0 | Names repeat often (1,272 rows share a name with someone else). Name plus mobile does not repeat. A repeated name is not a duplicate customer. |
| Mobile | 8 | Stored as a number. 1,996 values are 10 digits. 6 are 9 digits. 10 mobiles appear on two different customer ids. |
| Email | 1,116 | |
| Area | 0 | 13 areas. |
| District, State | 0 | Every row is Ernakulam, Kerala. |
| Customer type | 0 | Retail 1,934, Fleet 44, Corporate 32. |
| Vehicles | 0 | Count of vehicles. Matches the Vehicles sheet. |
| First visit | 0 | 2 Jan 2019 through 30 Jun 2026. |
| Last visit | 0 | 1 Jan 2023 through 20 Feb 2027. Four dates are after 14 Dec 2026. |
| Total visits | 0 | 1 to 37. |
| Lifetime spend (₹) | 0 | 5,724 to 7,64,201. This is a summary on the customer, not a bill ledger. |
| WhatsApp consent | 0 | Yes 1,445, No 565. |
| Credit customer | 0 | Yes 155, No 1,855. |
| Credit limit (₹) | 0 | 0 when the customer is not on credit. When yes: 25,000, and up to 3,00,000. |

Customer ids are unique, including the planted duplicates. Those duplicates are extra rows (`C02001`–`C02010`) with the same mobile as an earlier customer and a different name. They have no vehicles. The Planted issues sheet names them. They must be kept as separate customers.

### Vehicles (2,616 rows)

Every vehicle has a Customer ID that exists on Customers. Vehicle IDs are unique. Registration numbers are unique as written, including five that are stored in lower case with a space (`kl 17HW5549` and four others). Four tyre sizes omit the usual spacing (`205/55R16`).

Columns: Vehicle ID, Customer ID, Registration no., Make, Model, Vehicle class, Tyre size, Last tyre brand, Last tyre purchase, Tyres fitted last time, Odometer at last visit (km). No empty cells.

Vehicle class: Hatchback 846, Sedan 773, SUV 580, SUV (large) 371, Performance 46.

Last tyre brand, highest first: MRF, Apollo, CEAT, Bridgestone, Goodyear, Yokohama, JK Tyre, Michelin, Hankook, Continental. Ten makes, 26 models, 15 sizes.

Tyres fitted last time is 1, 2, 4, or 5.

The 10 customers with zero vehicles are exactly `C02001`–`C02010`.

### Planted issues (37 rows)

The import must report these, not repair them by deleting or merging:

- 10 duplicate customers, same mobile, different name (`C02001`–`C02010`).
- 8 missing mobiles.
- 6 mobiles with only 9 digits.
- 5 registration numbers in a bad format.
- 4 tyre sizes without the usual spacing.
- 4 last-visit dates in the future (`C00072`, `C00326`, `C00988`, `C01965`).

### What this workbook is not

It is not an enquiry list, a pipeline, or a sales ledger. Lifetime spend and visit counts are columns on the customer. There are no invoice lines, payments, expenses, or cash movements. Do not invent those from this file.

## Stock files

`Read me` on the workbook: stock as on 30 Nov 2026, fictional. One row per SKU per location. Only items with stock are listed. Further godowns would be new Location values. Purchase price basic is before GST. Invoice price is basic plus 18% GST. Stock value uses the basic price. DOT `WWYY` is manufacture week and year. A few 2025 tyres are there for ageing tests. Totals in the read-me match the rows: Shop 1,215 tyres, Godown 1,871, together 3,086.

### Stock sheet and the CSV (471 rows, identical)

| Column | Notes |
| --- | --- |
| Location | Shop 240 rows, Godown 231 rows. |
| SKU code | 272 distinct codes. 199 codes appear in both locations. No duplicate of location + SKU + DOT. |
| Brand | MRF, Apollo, JK Tyre, Goodyear, Bridgestone, CEAT, Yokohama, Hankook, Continental, Michelin. |
| Size, Pattern, Load/Speed, Description | No empty cells. |
| Segment | Sedan 160, SUV 104, Hatchback 87, SUV (large) 80, Performance 40. |
| HSN | `40111010` on every row. |
| DOT (WWYY) | 427 rows end in 26, 44 end in 25. |
| Quantity | No zeros or negatives. Shop quantity sums to 1,215. Godown sums to 1,871. |
| Purchase price - basic (₹) | Invoice price equals this × 1.18, within 5 paise, on every row. |
| Invoice price incl. GST (₹) | |
| RSP (₹), MRP (₹) | RSP is never above MRP. |
| Stock value at basic (₹) | Equals quantity × basic price on every row. |

### Summary sheet (workbook only)

One row per brand plus a total. Columns: Brand, Shop qty, Godown qty, Total qty, Stock value at basic (₹). The total row is 1,215 / 1,871 / 3,086 tyres and ₹1,98,67,851.81 at basic. This sheet is a total of the Stock sheet, not a second stock list.

## Implications for later work

- Keep every customer row, including `C02001`–`C02010`.
- Link vehicles by Customer ID. Do not drop the 10 customers who have no vehicle.
- Flag the planted issues. Do not silently fix mobiles, dates, registrations, or sizes.
- Import stock once. The CSV and the workbook Stock sheet are the same extract.
- Do not create enquiries from customers.
- Do not create sales, purchase, expense, or cash history from these files. The HTML’s cockpit is a generated demo, and its simulation says it does not post to the books.
- CRM, when it is specified, follows the two HTML workflows: an enquiry call list, and a separate business pipeline with stages Lead, Contacted, Quote, Won, and Lost.
- Simulation, when it is specified, keeps both subtabs and the percentile maths above. It is not a chart of made-up monthly accounts.
