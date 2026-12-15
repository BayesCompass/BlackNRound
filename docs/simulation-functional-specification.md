# Simulation functional specification

Date: 15 December 2026. This document specifies Simulation and the order in which it should be built. It does not implement Simulation.

The calculation reference is `imports/reference/black-n-round 3.html`, functions `simRun` and `baCalc`. The HTML dealer is generated. Its unit sales, purchases, stock, cash, and the assumed bank balance of ₹6,00,000 are not this workshop’s figures. They are not starting values, and they are not “Yours” hints.

The screen has two independent sections on the existing route `/simulation`:

1. Month by month.
2. Price change: buy ahead?

Neither section writes a bill, a stock movement, a cash entry, a Dealer Setup row, or a CRM row. Results are before GST. The page says so.

## Decisions locked before Task 1

1. Expected levels start blank. The dealer must enter them. The server rejects a missing value. It does not substitute zero, and it does not substitute a figure from the HTML.
2. Swing defaults are the HTML slider defaults. They are visible in the form. The request still has to send each swing. A missing swing is rejected.
3. Opening customer balance and opening supplier balance are separate fields from average credit outstanding. All three start blank and are required. Zero is a valid entry. The dealer types the two opening balances ex-GST, and the engine uses those numbers directly. It does not divide them by 1.18. The HTML divides its own GST-inclusive demo balances; that step does not apply to amounts the dealer has already entered ex-GST.
4. Cash in hand and bank balance are separate required fields. Both start blank. The engine adds the two numbers the dealer sent. It does not use ₹6,00,000 or a generated cash balance.
5. Fixed expenses start blank. When every required Dealer Setup amount is present, the page may offer their sum through a control the dealer chooses to apply. The field stays editable. ₹1,90,000 is never shown as this workshop’s expense. The forecast endpoint does not read Dealer Setup and does not fill the amount.
6. Service charge per vehicle is a required expected level. It starts blank. The HTML hides this input and uses a generated average. This specification shows it, because a silent zero would invent the assumption.
7. The brand on buy-ahead is text the dealer types. Nothing is loaded from the HTML catalogue. With no size rows, the response explains that a scenario was accepted and an order quantity cannot be calculated.
8. Both calculations run in FastAPI. Neither endpoint reads or writes the database. Seasonal indexes, when the client does not send them, are 1 for every month, and the response says the season is flat because no sales history is available. That is a stated method, not a substituted sales figure.
9. A typed margin outside −20 to 60 is rejected. Inside a drawn path, a random swing that would leave the margin outside that range is clamped, which is what `simRun` does. A typed quantity below zero is rejected. A drawn quantity that would be negative is held at zero, which is also what `simRun` does.
10. The HTML slider caps of ₹50,000–₹5,00,000 for expenses and ₹0–₹30,00,000 for credit outstanding are demo controls. This workshop may fall outside them. The server requires a number greater than or equal to zero and does not apply those caps. Supplier days remain 0–90. The annual holding cost remains 0–30. Each swing remains inside the HTML slider range.
11. The forecast begins on the current workshop month in Asia/Kolkata and names that month. A one-month horizon is that month, not the HTML’s mismatched “this month” / next-month label.
12. Assumptions stay on the page. No simulation table is created in Tasks 1–4.
13. The order action copies text. It does not create a purchase.

## Month by month

### Fields

Expected levels. Each starts blank. The forecast does not run until every one has an explicit value.

| Field | Request name | Rule |
| --- | --- | --- |
| Tyres sold | `tyres_sold` | Number ≥ 0 |
| Tyres bought | `tyres_bought` | Number ≥ 0 |
| Vehicles serviced | `vehicles_serviced` | Number ≥ 0 |
| Average stock held (tyres) | `stock_quantity` | Number ≥ 0 |
| Average selling price per tyre | `selling_price` | Number ≥ 0, rupees |
| Average purchase cost per tyre | `purchase_cost` | Number ≥ 0, rupees, ex-GST |
| True margin | `margin_percent` | Number from −20 to 60 |
| Service charge per vehicle | `service_charge` | Number ≥ 0, rupees |

Swings. The form shows these defaults. The request must include the value the form is showing.

| Field | Request name | Default shown | Allowed |
| --- | --- | --- | --- |
| Tyres sold | `tyres_sold_swing` | 12 | 0–40 percent |
| Tyres bought | `tyres_bought_swing` | 10 | 0–40 percent |
| Vehicles serviced | `vehicles_serviced_swing` | 15 | 0–40 percent |
| Average stock held | `stock_quantity_swing` | 10 | 0–40 percent |
| Average selling price | `selling_price_swing` | 4 | 0–40 percent |
| Average purchase cost | `purchase_cost_swing` | 3 | 0–40 percent |
| True margin | `margin_swing` | 1.5 | 0–5 percentage points, step 0.5 |

Money and balances. Each starts blank.

| Field | Request name | Purpose |
| --- | --- | --- |
| Cash in hand | `cash_in_hand` | Rupees in the drawer today. Number ≥ 0. |
| Bank balance | `bank_balance` | Rupees in the bank today. Number ≥ 0. The opening cash of the draw is the sum of this and cash in hand. |
| Fixed expenses a month | `fixed_expenses` | Number ≥ 0. Optional suggestion from Dealer Setup, applied only if the dealer uses it. |
| Opening customer balance (ex-GST) | `customer_balance` | What customers owe today, before GST. Used once, in month one. |
| Average credit outstanding (ex-GST) | `credit_outstanding` | The ongoing credit level the dealer wants to carry. Month-one cash changes by `customer_balance − credit_outstanding`. Collecting the book down to a lower average brings cash in. Planning to extend more credit takes cash out. Later months do not repeat this adjustment. |
| Opening supplier balance (ex-GST) | `supplier_balance` | What is owed to suppliers today, before GST. It is paid across the supplier-day delay. It is not the cost of tyres bought during the forecast. |
| We pay suppliers in | `supplier_days` | Integer 0–90. New purchases and the opening supplier balance both wait this long. |
| Cost of holding stock | `holding_cost_percent` | Number 0–30, percent a year. |
| Forecast horizon | `horizon_months` | One of 1, 3, 6, 12. |

The form text beside the two opening balances and the average credit field uses the purposes in the table above.

There is no “Yours” column.

### Draw

Seed `20261116`. Eight hundred paths. The generator is the HTML generator, implemented with 32-bit unsigned arithmetic:

```text
x = 20261116
x = (x * 1664525 + 1013904223) mod 4294967296
uniform = x / 4294967296
```

Each normal sample is the HTML Box–Muller step, in this order, and no other sample is taken:

```text
u = max(1e-9, next uniform)
v = next uniform
normal = sqrt(-2 * ln(u)) * cos(2 * π * v)
```

`ln` is the natural logarithm. Python uses `math.log`, `math.sqrt`, `math.cos`, and `math.pi`. It does not use `random`, NumPy’s generator, or a seeded NumPy normal. The same request returns the same floats.

For each path, one level is drawn for the whole horizon:

- A quantity or price level is `1 + (swing / 100) * normal`.
- The margin level is `swing * normal`, in percentage points.

Each month then multiplies quantities and prices by `1 + (swing / 300) * normal`. Margin is not given that second wobble. The swing is a standard deviation, not a cap.

Month `j` uses seasonal index `j mod 12`. With no history, every index is 1, and the response says `season_source` is `flat`. A client may send twelve positive indexes; a missing list is the flat rule. A list of any other length is rejected.

For each month, after the draw:

- Tyres, price, vehicles, and the purchase quantity are held at zero or above.
- Margin is held inside −20% to 60%.
- Sales = tyres × selling price + vehicles × service charge.
- Stock value = stock quantity × its level × purchase cost × its level.
- Holding cost = stock value × annual percent / 100 / 12. It is constant for the path.
- Profit = tyre sales × margin + service charges − fixed expenses − holding cost.
- Money in = sales. In month 0 only, add `customer_balance − credit_outstanding`.
- Supplier delay: `L = supplier_days / 30`, `whole = floor(L)`, `fraction = L − whole`. The opening supplier balance is split across `min(horizon, max(1, ceil(L)))` months at the start of the payment schedule. A purchase in month `j` pays `(1 − fraction)` in month `j + whole` and `fraction` in the following month.
- Cash becomes cash + money in − supplier payment − fixed expenses − holding cost.

Percentiles use the HTML quantile. For a sorted sample and probability `q`, index `i = (n − 1) * q`, and the value is the linear blend of the floors on either side of `i`. The reported probabilities are 0.1, 0.5, and 0.9. With 800 paths those indexes are 79.9, 399.5, and 719.1.

The response contains:

- Sales, profit, and lowest month-end cash, each as low, likely, and high.
- `shortfall_probability`: the share of paths whose worst month-end cash is below zero. The displayed percent is that share rounded to a whole number.
- One row per month: name, sales, profit, money in, paid to suppliers, fixed expenses, and closing cash. Sales, profit, and closing cash include low, likely, and high. Money in and supplier payments include the same three, so the table can show the likely value and keep the band for a later display. Fixed expenses repeat the input.
- `season_source`.
- The month names, starting at the workshop month used for the run.

The total row sums likely values. It does not sum lows or highs. Closing cash is not totalled.

`as_of` is an optional `YYYY-MM-DD` workshop date. The production page omits it. Tests send it so the month names stay fixed.

### Reference results

These inputs are test fixtures. They are not workshop defaults.

**Zero swing.** Horizon 1, season flat, supplier days 0.

| Input | Value |
| --- | --- |
| Tyres sold / bought / vehicles / stock | 100 / 90 / 40 / 200 |
| Selling price / purchase cost / margin / service charge | 5000 / 4000 / 20 / 800 |
| All swings | 0 |
| Fixed expenses / customer balance / credit outstanding / supplier balance | 150000 / 100000 / 50000 / 50000 |
| Holding cost / cash in hand / bank | 12 / 200000 / 200000 |

The month-one credit adjustment is `100000 − 50000 = 50000`. Opening supplier payment is `50000`. Purchase payment in the same month is `90 × 4000 = 360000`. Every percentile is exactly:

| Measure | Value |
| --- | --- |
| Sales | 532000 |
| Profit | −26000 |
| Money in | 582000 |
| Paid to suppliers | 410000 |
| Closing cash, and lowest cash | 414000 |
| Shortfall probability | 0 |

Holding cost is `200 × 4000 × 0.12 / 12 = 8000`. Profit is `100 × 5000 × 0.20 + 40 × 800 − 150000 − 8000 = −26000`. Cash is `400000 + 582000 − 410000 − 150000 − 8000 = 414000`. The HTML function reaches these same floats when it is given GST-inclusive balances of 118000 and 59000 and then divides each by 1.18. This request sends the ex-GST results, 100000 and 50000, and does not divide again.

**Seeded path.** Same seed, 800 paths, horizon 3, supplier days 45, holding cost 12, service charge 500, fixed expenses 120000, customer balance 50000, credit outstanding 20000, supplier balance 200000, cash in hand 100000, bank 150000. Levels: tyres sold 80 swing 12, tyres bought 70 swing 10, vehicles 30 swing 15, stock 150 swing 10, price 4500 swing 4, purchase cost 3600 swing 3, margin 18 swing 1.5. Season indexes, from month 0: `0.8, 1.2, 1, 1, 1, 1, 1, 1, 1, 1, 1.1, 0.9`.

Totals across the three months, low / likely / high:

| Measure | Low | Likely | High |
| --- | --- | --- | --- |
| Sales | 942789.8244195407 | 1121203.1795370753 | 1305669.2233680629 |
| Profit | −176353.52683760272 | −139223.09880008863 | −99630.8513044577 |
| Lowest cash | 290242.0901660462 | 353663.1854671877 | 405937.7343202779 |

Shortfall probability is 0. Month rows, in order:

| Month | Sales low / likely / high | Profit low / likely / high | Money in low / likely / high | Paid low / likely / high | Cash low / likely / high |
| --- | --- | --- | --- | --- | --- |
| 0 | 250718.5926518164 / 299199.5350909133 / 351250.80252487306 | −72021.96197376594 / −62065.77048245598 / −50393.88562392558 | 280718.59265181643 / 329199.5350909133 / 381250.80252487306 | 100000 / 100000 / 100000 | 305739.385042956 / 353663.1854671877 / 405937.7343202779 |
| 1 | 375214.97934681113 / 449995.6305488883 / 527099.2449569608 | −45403.77953868896 / −30568.398560694535 / −14666.327435961313 | same as sales | 186977.97732938355 / 201087.74711813012 / 216135.43824078908 | 356007.42761717737 / 475805.7269089125 / 602131.4312825797 |
| 2 | 313291.727306237 / 371987.7517945012 / 438084.4690686295 | −58909.46746133462 / −46527.34473882019 / −32578.066774382725 | same as sales | 216207.4347921638 / 251531.67426312633 / 288058.6184073861 | 292319.2786392438 / 470331.09666816855 / 661626.758088936 |

Month 0 supplier payment is exactly 100000 on every path: `supplier_days / 30 = 1.5`, so the opening balance is split over two months and the first purchase is not paid until month 1. That equality is part of the test. A passing test matches these floats within `1e-6`. Matching the seed constant without these values does not pass.

**Shortfall.** Horizon 1, season flat, all swings 0 except tyres-sold swing 12. Tyres sold 10, tyres bought 100, vehicles 0, stock 0, price 1000, purchase cost 5000, margin 10, service charge 0, fixed expenses 200000, all three balances 0, supplier days 0, holding cost 0, cash 0, bank 0. All 800 paths finish below zero. Shortfall probability is 1. Lowest cash low / likely / high is `−691651.2370493643 / −690100.9311161714 / −688522.5632849332`.

## Price change: buy ahead?

### Fields

| Field | Request name | Rule |
| --- | --- | --- |
| Brand | `brand` | Text the dealer types. Trimmed, 1 to 80 characters. No catalogue lookup. |
| Price change (%) | `price_change_percent` | Required number. Positive is a rise. Zero or negative is a fall. A missing value is rejected. |
| From | `effective_on` | Workshop date, strictly after `as_of` or, when `as_of` is omitted, strictly after today. |
| Holding cost a month (%) | `holding_cost_percent` | Required number ≥ 0.5. A missing value is rejected. The form does not start at 2. |
| Cash in hand | `cash_in_hand` | Required number ≥ 0. |
| Bank balance | `bank_balance` | Required number ≥ 0. |
| Weeks | `weeks` | Optional. Omitted means use the recommended week. A sent value is an integer 0–13. |
| Sizes | `sizes` | Optional. Omitted or empty is a valid scenario with no order. |

Each size row, when sent, requires `size` (trimmed, 1 to 40 characters), `pattern` (trimmed, may be empty, at most 40 characters), `sold_90` (integer ≥ 0), `stock` (number ≥ 0), and `purchase_cost` (number ≥ 0, ex-GST). A row with `sold_90` below 3 is excluded. The response lists the excluded count.

### Result when no sizes are available

HTTP 200. `order_possible` is false. The message is: a scenario can be entered, and a reliable order quantity cannot be calculated until stock and the last 90 days of sales are available. Quantity, money, saving, and the week chart are absent. The endpoint does not invent rows.

### Result when sizes are present

A date that is not after the anchor date is HTTP 422.

For each remaining size:

- Monthly pace = `sold_90 / 3`.
- Days until the change are counted in workshop dates.
- Expected stock on the change date = stock − pace × days / 30, and not below zero.
- A rise buys `round(min(pace × weeks / 4.333, pace × 3) − expected stock)`, and not below zero. The constant `4.333` is the HTML’s weeks-per-month figure.
- Saving = quantity × purchase cost × rise. This is ex-GST.
- Holding cost = quantity × purchase cost × monthly percent × (quantity / pace) / 2.
- A fall or a zero change buys nothing. Credit to claim = expected stock × purchase cost × the size of the drop. A claim below 500 is reported as nothing to claim.

Money needed = quantity × purchase cost × 1.18. Net saving = saving − holding cost. Cash left = cash in hand + bank − money needed.

The recommended week is the week from 0 to 13 with the highest net saving that still leaves at least ₹1,00,000, replacing the previous week only when the net saving is more than ₹1 higher. Week 0 buys nothing. The response includes the net saving of all 14 weeks, the recommended week, and the figures for the week that was requested or recommended.

The copy text lists brand, size, pattern, and quantity, and asks for delivery before the change date. It is built in the browser from that response. It is not stored.

### Reference results

One size, `195/65 R15`, 30 sold in 90 days, stock 5, purchase cost 4000. A second size sold 2 in 90 days and must be excluded. Price change +10%, holding cost 2% a month, 30 days ahead.

With cash 300000 and bank 200000, every week stays above the floor. The recommendation is week 13: quantity 30, saving 12000, holding cost 3600, net 8400, money needed 141600, cash left 358400. The fourteen net savings are `0, 784, 1900, 2604, 3276, 4224, 4816, 5376, 5904, 6636, 7084, 7500, 8064, 8400`.

With cash 100000 and bank 100000, week 9 is the recommendation: quantity 21, net 6636, money needed 99120, cash left 100880. Week 10 leaves 91440 and is not recommended.

A fall of 5% on one size, 30 sold in 90 days, stock 40, purchase cost 4000, 30 days ahead: quantity 0, expected stock 30, credit 6000.

## Tasks

### Task 1. Month-by-month engine

Objective. Implement `POST /api/v1/simulation/forecast` as a pure function. No page, no migration, no database session.

Files. A simulation service, Pydantic request and response models, the route, and `backend/tests/test_simulation.py`.

API. Every field in the month-by-month tables is required. Missing, null, or out-of-range values return 422 and do not run the draw. `as_of` and `season` follow the rules above.

Database. None. The test asserts the route does not open a write, by using a handler with no session. The existing suite still points pytest at `black_n_round_test`.

Calculation. The draw and the accounting rules in this document.

Tests. The zero-swing fixture matches the exact rupee values. The seeded fixture matches within `1e-6`, including the month-0 payment of 100000. The shortfall fixture has probability 1 and the published lowest-cash band. A missing tyres-sold value, a missing bank balance, and a margin of 61 are rejected. Two calls with the same body return the same JSON.

Acceptance. No application table changes. `black_n_round` is untouched.

Depends on. Nothing.

### Task 2. Month-by-month screen

Objective. Replace the empty state on `/simulation` with the two subtabs and the first form. The second tab says it is not available yet.

Files. `frontend/src/pages/Simulation/` and the forecast client. No shell file. No Setup page file. The page may call the existing setup read to decide whether a suggestion can be offered.

API. The Task 1 endpoint. The page sends exactly what the dealer is looking at, including the swing defaults.

Database. None.

Calculation. None in the browser.

Tests. Blank required fields do not call the API. Zero is sent when the dealer enters zero. The setup suggestion appears only when every required expense amount exists, and choosing it fills an editable field. The four KPIs and the chart render from a stubbed response. The help text for the two opening balances and the average credit field is present. Reset clears typed levels and leaves the swing defaults in place.

Acceptance. No fictional starting rupee is visible. CRM and Setup behaviour are unchanged. The page remains in the centred column.

Depends on. Task 1.

### Task 3. Buy-ahead engine

Objective. Implement `POST /api/v1/simulation/buy-ahead`. No page.

Files. The same service module, new models, the route, and tests in `backend/tests/test_simulation.py`.

API. Required: brand, price-change percent, effective date, monthly holding cost, cash in hand, bank balance. `weeks`, `sizes`, and `as_of` follow the rules above. An empty size list returns 200 with `order_possible: false` and the stated message. A date that is not in the future returns 422.

Database. None.

Calculation. The buy-ahead rules in this document.

Tests. The week-13 fixture, the cash-floor week-9 fixture, the 5% fall fixture, exclusion of a size with two sales, and a missing holding cost.

Acceptance. No catalogue is read. No row is written.

Depends on. Nothing in Task 2. It can be reviewed beside Task 1.

### Task 4. Buy-ahead screen

Objective. Build the second subtab.

Files. The Simulation page and its tests.

API. The Task 3 endpoint. Cash and bank typed on the first tab are reused as the initial visible values and can be edited here. They are still sent explicitly.

Database. None.

Calculation. None in the browser. Copy uses the response.

Tests. A typed brand is sent. An empty size list shows the “cannot be calculated” explanation and no quantity. A stubbed size result shows the recommended week, the cash warning, and the copy text. A date that is not after today is not submitted as a success.

Acceptance. The HTML brand list is absent. No purchase is created.

Depends on. Task 3.

### Task 5. History baselines

Not part of this phase. It starts only when real bills, purchases, stock, and receipts exist. It may then prefill “from your books” and a seasonal index. The dealer can still replace every prefilled level. The sample workbook and the stock file are not that history.

## Remaining assumptions

These are settled by this document unless a later decision changes them.

- Service charge is a visible required field, starting blank.
- Expense and credit amounts have no HTML slider cap. Swings, supplier days, and holding-cost percent keep the HTML ranges.
- A typed margin outside −20 to 60 is a validation error. A random swing inside a path is still clamped.
- Flat seasonality is the engine rule until a history endpoint exists. The response labels it.
- The setup expense total is offered by a control on the page. It is never inserted by the forecast service.
- Brand text is limited to 80 characters, and a size label to 40.
