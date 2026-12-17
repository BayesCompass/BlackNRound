# Canonical product specification

Date: 16 December 2026. This document records the product. It does not change the application.

## 1. The reference

`imports/reference/black-n-round 3.html` is the single source of truth for Black'N'Round.

It specifies functionality, workflows, interactions, calculations, navigation, visual design, dashboards, forms, tables, charts, roles, validation, and feedback. It is not an optional visual sketch.

The application is a conversion of that file into three tiers:

- Frontend: React and TypeScript.
- Backend: Python and FastAPI.
- Database: PostgreSQL.

Where the HTML keeps data in memory, the application keeps real workshop records in PostgreSQL and calculates on the server. The HTML’s generated dealer, bills, stock, leads, and businesses are not workshop records. They are not imported.

Where an earlier note in `docs/crm-functional-specification.md` or `docs/simulation-functional-specification.md` disagrees with the HTML, the HTML wins. Those notes still hold on two points this conversion keeps: do not load the sample workbook as live data, and do not discard CRM or Simulation tables that already work.

Agentic AI is out of scope until a later decision.

## 2. What “the same” means

A screen is aligned when a person who knows the HTML can find the same actions, in the same order, with the same rules and the same look.

Same look means the HTML’s default theme, described in the stylesheet comment as a dark rail and a bright work surface. The HTML also defines a dark work surface, used only when the system asks for dark colour or when `data-theme` is `dark`. That dark palette is an alternate theme. It is not the default, and it is not a reason to lock every screen to navy.

Sample numbers in the HTML are examples of the rules. They are not seed data.

## 3. Visual system

Default tokens, from `:root` in the HTML:

| Token | Value | Use |
| --- | --- | --- |
| Page | `#f1f2f8` | Work surface |
| Card | `#ffffff` | Cards, inputs, tables |
| Secondary surface | `#f4f5fa` | Inset areas |
| Line | `#e6e8f1` | Borders and row dividers |
| Text | `#23253a` | Body text |
| Muted | `#6c7088` | Hints, table headers |
| Rail | `#050506` | Sidebar, with an orange glow at the lower left |
| Rail text | `#b9bdd4` | Inactive navigation |
| Brand | `#f26a1b` to `#ff8f3f` | Primary button, active navigation, accents |
| Brand soft | `#ffeadd` | Counts on subtabs |
| Hero | `#0d0d10` | Dark greeting and emphasis panels on the light page |
| Accent | `#2563eb` | Blue pills and links |
| Purple | `#8b4ccf` | Selected KPI and referral pills |
| Amber | `#d48806` | Warnings |
| Red | `#d9365a` | Overdue and destructive states |
| Shadow | `0 1px 2px rgba(22, 26, 52, 0.05), 0 6px 20px rgba(22, 26, 52, 0.05)` | Cards |
| Radius | 14px | Cards |

Type: Figtree for text at 14px, Poppins for the page title (23px), KPI figures (23px), and card titles (15px). Numbers in tables and KPIs are tabular.

Shell:

- Grid: 244px sidebar and a fluid main column. The sidebar is sticky and full height.
- Logo, wordmark, tagline, and “by Bayes Compass” sit at the top of the rail.
- Navigation items are 13.5px, radius 10px. Hover is a faint white wash. The active item is the orange gradient with the orange shadow. Focus uses a 2px orange outline.
- Page header is sticky. It holds the title, optional controls, and the dealer chip: short-name tile, trade name, signed-in person, and role.
- Subtabs are pills. The active pill has a surface background, a line border, and the card shadow. A count chip uses brand-soft and brand.
- Period control is a segmented group. The active segment is dark text colour on the page background colour.
- KPI tiles use an icon, a label, a Poppins figure, a subtitle, and a sparkline where the HTML draws one. Tiles that navigate do so by the same target as the HTML.
- Cards are white, radius 14px, with the shadow above. Section headings are 17px Poppins with a muted aside.
- Tables scroll inside the card. Status is a coloured pill, not a second colour system.
- Forms use a label above the control. Inputs inherit the body font.
- Modals sit over a dim page. Toasts confirm a save in one line.
- Charts use the HTML series colours: accent, amber, slate, and purple. Negative cash is red. There is no green success colour. The stylesheet says Monday-style pills and no green.
- Below a narrow width the rail becomes a horizontal scroller and the main padding shrinks. Tables keep a horizontal scroll.

Hover, focus, and active states above are part of the design. A control that only changes colour on click is not enough.

The alternate dark tokens (`#12131f` page, `#1c1e2e` cards, `#ff7d33` brand) may be offered later as a theme switch that follows the HTML. They are not the default build.

## 4. Roles

The HTML names four roles. Navigation is filtered by role. A direct jump to a forbidden module does nothing.

| Role | Modules | Discount cap | Can | Cannot |
| --- | --- | --- | --- | --- |
| Owner | All ten | 15% | Settings, users, business details, every cost and margin | Nothing in the role table |
| Manager | All except Accounts & GST is limited to owner and accounts. Manager sees Dashboard, Billing, CRM, Complaints, Products, Inward, Analytics, Simulation, Settings (suppliers only) | 10% | Billing, stock, prices, purchases, reports, approvals | Users and business settings |
| Counter | Billing, CRM, Complaints, Analytics (Stock only) | 5% | Billing, customers, enquiries, complaints | Cost price, margins, supplier bills |
| Accounts | Products, Inward, Analytics (Stock only), Accounts & GST, Settings (suppliers only) | 0% | Purchases, supplier payments, GST, Tally export | Changing prices or giving discounts |

A discount above the role cap needs the owner. The owner can change the three caps. Accounts has no discount.

Owner and manager see cost, margin, and the full analytics set: Profitability, Sales, Customers, Stock, Service. Counter and accounts see only the Stock analytics tab.

Settings for a non-owner is the supplier list only. Business details, stores, staff, the setup wizard, and the activity log are owner-only.

Login in the HTML is a demonstration switch. The production rule is the same permissions, backed by real users. The HTML’s named people and the sample dealer “Keane Tyres” are not seed users.

Location limits exist: a user works in all locations or a chosen set. Stock and billing later respect that.

There is always one active owner. Switching a user off keeps their historical bills.

## 5. Navigation

Owner order:

1. Dashboard
2. Billing & Clienteling
3. CRM
4. Complaints
5. Products, Price & Schemes
6. Inward & Invoices
7. Analytics
8. Simulation
9. Accounts & GST
10. Settings

Older names in the file redirect: Customers and Growth fold into CRM, Service jobs fold into Analytics, Inventory and Profit fold into Analytics, and a cash view folds into Dashboard or Inward. The visible product is the ten items above.

CRM’s visible subtabs are Enquiries and Pipeline. The file still contains review and Instagram helpers. The CRM view forces any other subtab back to Enquiries, and an Instagram jump is rewritten to Enquiries. Those helpers are not separate CRM destinations.

## 6. Modules

### 6.1 Dashboard

Header, ask box, dark hero with the date and a greeting, setup progress, then “At a glance”.

KPIs, each with a comparison and a destination:

- Sales this month, against the same days last month, and tyre count. Opens Sales analytics.
- Sales this financial year, against last year.
- Received this month.
- Due to us, with the overdue part.
- Due by us, with the overdue part. Opens purchase invoices.
- Service revenue.
- Stock value at landing cost, and tyre count. Opens Stock.
- Customers this month.
- Open complaints, with the age of the oldest.

Below that: reminders (enquiries not called, pipeline calls due, schemes, stock), a scheme strip, and the setup card when setup is unfinished.

The ask box in the HTML answers from the generated books. This conversion does not add an assistant yet. The box is not a place to show fictional prices or visits as if they were this workshop’s.

Figures come from real bills, receipts, stock, and complaints once those modules exist. Until then the tiles show an empty state, not the HTML’s generated totals.

### 6.2 Billing & Clienteling

Subtabs: New bill, Bill history.

New bill:

1. Customer and vehicle: phone, name, segment (Private, Taxi, Fleet, Two-wheeler), registration, model, odometer. A known phone fills the customer and shows the last bill.
2. Tyre lines: size, brand, quantity, list price, discount within the role cap, GST.
3. Service lines, including the free-service rule.
4. Payment: cash, UPI, bank, credit. Credit sets a due date.
5. A walk-in who does not buy can be written to Enquiries with source “Walk-in, didn’t buy”.

Bill history lists bills for the period, opens a bill, and shows balance and payment state.

A bill is a PostgreSQL document. It creates stock movement, a receivable when credit is used, and the enquiry hand-off. GST uses the customer GSTIN and the dealer’s home state: same state is CGST and SGST, another state is IGST.

### 6.3 CRM

Subtabs: Enquiries, Pipeline. Counts on the pills are the not-called enquiries from the last seven days, and pipeline calls due today or earlier, excluding Lost.

Enquiries is a month list, not a kanban.

- Create: name, phone, source, what they asked for. Sources: Walk-in, didn’t buy; Phone call; Instagram; Customer referral. The generated fifth label “Walk-in” is demo data, not a fifth product source.
- Columns: Date, Name and phone, Came from, Asked for, Called.
- Filters: Not called first, Called, All, and source.
- Mark called once.
- Follow-up: what happened, lost reason, next gap, note. Not buying closes the enquiry.
- KPIs ignore the row filters. Lower cards: source counts, and the seven-day snapshot.
- The HTML follow-up also offers “Start a bill”, which opens Billing with the lead filled in.
- The HTML generator marks an open enquiry Lost after 30 days. That rule is in the reference and is not implemented. It is a product gap, not demo text, because it changes stored stage.

Pipeline is a five-column board: Lead, Contacted, Quote, Won, Lost.

- Add business: name, type, contact, phone, vehicles, tyres a year, current supplier. First call date is today.
- Cards show those facts, a rupee value from tyres times the workshop’s average tyre price, last call, and next call. Won shows the first-order line.
- Drag or arrows move stage. Dropping on Lost clears the next date in the move helper.
- Open logs outcome, stage, next gap, and note. Outcome Won or Lost forces the stage.
- Weekly call target, default 20. The HTML writes 20 back if the typed value is empty or not a number.
- KPIs: calls this week against the target, calls due, open pipeline in tyres and rupees, won accounts and what they have billed.
- Eight-week call chart and a snapshot.

Enquiries and pipeline accounts stay separate records. A phone match to a customer master waits until that master exists. The HTML’s named sample businesses are not inserted.

The current application already stores both workflows. Section 4 of the gap analysis lists what still differs.

### 6.4 Complaints

No subtabs. Three KPIs: Open, Sent to brand, Resolved.

Register: phone, brand, size, reason chips, optional note. The phone fills name and vehicle once customers exist.

Register columns: date, customer, phone, vehicle, brand, size, reason, note, status. Status is a control on the row: Open, Sent to brand, Resolved.

A side card shows complaints per 100 tyres sold by brand over the last 12 months. That ratio needs sales. It stays empty until sales exist. It does not use the HTML’s generated complaint list.

### 6.5 Products, Price & Schemes

Subtabs: Price grid, Price lists, Schemes, Products, GST rates.

- Price grid: size by brand, list price, cost where the role may see it, margin, stock.
- Price lists: named lists, customer or segment assignment, service rates by car type, and the free-service rule.
- Schemes: brand targets, progress, payout expected and received, end date. The dashboard and the buy-ahead bonus line read this.
- Products: the SKU catalogue, brand, size, pattern, HSN.
- GST rates: rate by HSN. Owner and accounts can edit. Manager can see prices. Counter cannot see cost.

Counter does not get this module. Accounts can open it but cannot change prices, per the role table.

### 6.6 Inward & Invoices

Subtabs: Purchase invoices, Credit notes, New inward. The header can add a cash expense.

- Purchase invoices: supplier, number, date, due date, lines, GST, paid and balance. Status is open or paid.
- Credit notes: expected and received, tied to a supplier and a scheme or return.
- New inward: receive stock into a location, at a cost, and raise the supplier balance.
- Suppliers live under Settings and are chosen here.

Stock quantity and landing cost change only through inward, sales, and transfers. The HTML’s stock file is not the opening stock unless the owner enters opening stock on a location.

### 6.7 Analytics

Owner and manager: Profitability, Sales, Customers, Stock, Service. Counter and accounts: Stock only.

Each tab has the period control: this month, last month, this financial year, this quarter, last 12 months, and individual months.

- Profitability: sales, cost, margin, expenses, by brand and by period. Hidden from counter and accounts.
- Sales: tyres, revenue, average price, comparison with the previous period.
- Customers: who bought, who has not returned, credit, and the call list for sizes back in stock.
- Stock: on hand, value, ageing, location, out of stock.
- Service: jobs, free jobs, revenue, vehicles.

Margins and costs are omitted for counter and accounts even if a shared API returns them. The server enforces that. Hiding a column only in React is not enough.

### 6.8 Simulation

Subtabs: Month by month, Price change: buy ahead?

The two tools share cash and bank only. Neither writes a bill, a stock movement, a cash entry, or a CRM row. The page says the figures are before GST and do not change the books.

Month by month, as `simRun`:

- Levels: tyres sold, tyres bought, vehicles, stock held, selling price, purchase cost, true margin. Swings default to 12, 10, 15, 10, 4, 3, and 1.5 points.
- Service charge per vehicle is used in the formula. The HTML does not show the field. It uses the average from the books.
- Money: cash, bank, fixed expenses, credit outstanding, supplier days, annual holding cost, horizon of 1, 3, 6, or 12 months.
- Opening customer and supplier balances come from the books. The HTML divides its GST-inclusive demo balances by 1.18. Amounts the dealer enters as ex-GST are not divided again.
- Eight hundred paths, seed `20261116`, the same draw and clamps as the HTML.
- Results: sales, profit, lowest cash, chance cash runs short, the cash-flow chart, and the month table.

Buy-ahead, as `baCalc` and `baBest`:

- Brand, percent, date, monthly holding cost, and one row per size that sold at least three times in 90 days.
- Pace is 90-day sales divided by 3. Weeks use 4.333. Extra buy is capped at three months of pace.
- Saving and holding cost are ex-GST. Money needed adds 18% GST.
- The recommended week is the best net saving that leaves at least ₹1,00,000, and it must beat the previous week by more than ₹1.
- A fall buys nothing. A credit of at least ₹500 is claimable.
- Copy builds an order message. It does not create a purchase.

Until stock and sales exist, the dealer types the levels and the size rows. The HTML’s ₹6,00,000 bank, ₹1,90,000 expenses, and catalogue are not defaults. When real history exists, the form may offer those real figures. It still must not invent them.

The current engines match the published fixtures. That alignment stays.

### 6.9 Accounts & GST

Owner and accounts only.

Subtabs: GST, Tally Export.

- GST: outward tax, inward credit, net payable, by rate and by HSN, for the period.
- Tally Export: vouchers built from bills, receipts, purchases, credit notes, and expenses, with a download. The export uses the location names and the dealer GSTIN.

This module reads Billing, Inward, and expenses. It does not retype them.

### 6.10 Settings

Owner: Business details, Stores & godowns, Suppliers, Staff & roles, plus the setup wizard and the activity log.

Business details print on every bill: trade name, legal name, GSTIN, phone, email, address, optional logo. The GSTIN sets the home state.

Stores and godowns: name, type, address, distance for a godown, monthly running cost, opening stock. A location with stock cannot be removed. The main store cannot be removed.

Suppliers: the list used by inward, schemes, and purchase bills. Manager and accounts see this tab only.

Staff: name, mobile, email, role, locations, active flag. The owner adds and switches users off. The role table and discount caps are on this screen.

The current expense-template setup is a predecessor of the running-cost and fixed-expense figures. It stays. It is not a substitute for business details, locations, suppliers, or staff.

## 7. Persistence

Saved operations go through FastAPI to PostgreSQL.

| Already stored | Not stored, on purpose |
| --- | --- |
| Dealer setup status, steps, expense templates | Simulation inputs and results |
| Enquiries and enquiry calls | HTML sample leads |
| Pipeline accounts, calls, weekly target | HTML sample businesses and the generated ledger |

Later modules add their own tables: dealer identity, locations, users, customers, vehicles, products, prices, schemes, bills, payments, stock, suppliers, purchases, credit notes, complaints, and the activity log. They do not overload the eight tables that exist.

Calculations that the HTML runs in the browser move to FastAPI: bill totals and GST, stock value, analytics, the forecast, and buy-ahead. The browser renders the response.

Validation failures return a clear message. The HTML’s toasts are the model for success: one line, naming the person or the document.

## 8. Shared behaviour

- One workshop calendar, Asia/Kolkata, for “today” and “this month”.
- Money is rupees. Tyre purchase maths that the HTML marks ex-GST stay ex-GST. Bill GST is separate.
- Period control is shared by Billing history, Complaints ratios, Inward, and Analytics.
- Pills, KPI tiles, cards, tables, dialogs, and toasts are one set, using the tokens in section 3.
- A module does not invent a price, a stock figure, or a customer to fill a gap.

## 9. Out of scope until a later decision

- An assistant that answers the ask box.
- Importing the customer workbook or the stock files as live rows.
- Multi-workshop tenancy. The HTML is one dealer.
