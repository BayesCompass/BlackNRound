# Complete HTML reference parity audit

Date: 18 December 2026. Documentation only. No application source, migration, or database record was changed.

The single visual and workflow source of truth is `imports/reference/black-n-round 3.html` (10,369 lines). This audit reads that file’s CSS, static shell, and every live `v*` view, then compares it with the current React routes, pages, FastAPI endpoints, and PostgreSQL models.

Status words used below:

- **Exact match** — the live HTML surface and the React screen agree on structure, labels, columns, and the intended action. Sample HTML figures are not expected to appear as workshop data.
- **Partial match** — the page or tab exists and follows the reference, with named gaps.
- **Missing** — the route is a placeholder, or the section is absent.
- **Conversion rule** — a deliberate difference. Real authentication replaces the HTML demo switcher. HTML sample dealer, leads, stock, and bills are not inserted into PostgreSQL.

Older notes (`docs/html_to_application_gap_analysis.md`, dated 16 December) are out of date. Since then the work surface is light, Settings, Products, Inward, and real login exist, and four modules remain placeholders.

---

## 1. Counting rules

Live reference surfaces are the ones `VIEWS` actually renders for a signed-in role. Functions that exist in the HTML but are not mounted on the current navigation are listed in section 14. They are not counted as live pages.

| Set | Count | Items |
| --- | --- | --- |
| Reference main pages | 10 | Dashboard; Billing & Clienteling; CRM; Complaints; Products, Price & Schemes; Inward & Invoices; Analytics; Simulation; Accounts & GST; Settings |
| Reference live subtabs | 25 | Billing 2; CRM 2; Products 5; Inward 3; Analytics 5; Simulation 2; Accounts 2; owner Settings 4 |
| Reference pages with no subtabs | 2 | Dashboard; Complaints |
| Application main routes for those pages | 10 | All ten sidebar destinations exist |
| Application pages with real content | 6 | Dashboard shell; CRM; Products; Inward; Simulation; Settings |
| Application placeholder pages | 4 | Billing; Complaints; Analytics; Accounts & GST |
| Application subtabs that exist | 16 | CRM 2; Products 5; Inward 3; Simulation 2; Settings 4 |
| Application subtabs missing | 9 | Billing 2; Analytics 5; Accounts 2 |

Exact match on a **page**: 0 of 10. The shell, navigation labels, and several tabs are close; no main page is complete against the HTML.

Partial match: Dashboard (shell only), CRM (both tabs), Products (five tabs), Inward (three tabs), Simulation (two tabs), Settings (four owner tabs). That is 6 pages and 16 tabs.

Missing: Billing, Complaints, Analytics, Accounts & GST, and their 9 tabs, plus Dashboard KPIs, reminders, GST strip, and scheme targets.

The application also has screens the HTML does not show as pages: `/login`, `/change-password`, `/setup`, `/forbidden`. Login is required. The `/setup` expense wizard is an addition; the HTML setup path is the Settings strip and the `Run setup wizard` modal.

---

## 2. Overall completion

| Area | Status | Completion against the live HTML |
| --- | --- | --- |
| Shell, sidebar, light tokens, role-filtered nav | Partial match | Labels, order, dark rail, orange brand, and module gating match. Header title for Billing differs. Ask FAB is absent. Greeting does not include the signed-in name. |
| Authentication and profile | Conversion rule, mostly complete | HTML has no login. The app has bootstrap, password login, session cookie, and an account menu. The HTML chip opens a demo user switcher; the app correctly does not. |
| Dashboard | Partial match | Ask stub, hero copy, and a setup strip exist. Ten KPI cards, reminders, GST strip, and scheme-target table are missing. A health card is not in the HTML. |
| CRM | Partial match | Both tabs, columns, and most dialogs exist and read PostgreSQL. Tab counts, `Start a bill`, rupee pipeline values, and a few rule details differ. |
| Products, Price & Schemes | Partial match | Five tabs and most tables exist. File upload is a toast. Car fitment is empty. Price-list version comparison is incomplete. Sold-in-90-days stays 0 until billing. |
| Inward & Invoices | Partial match | Three tabs, KPIs, payment, credit notes, cash expense, and post-inward exist. Invoice file is not read. Sample invoice is correctly omitted. `Received by reason` is missing. Location stock columns in Settings are still zeroed in the UI. |
| Simulation | Partial match | Both tabs and the calculation engines match. The HTML prefills sample books; the app requires typed figures. Buy-ahead does not yet build rows from catalogue and stock. |
| Settings | Partial match | Owner tabs, suppliers, staff, business, and wizard exist. Opening stock does not save. Stores stock and value are hardcoded 0. Discount limits are not editable. Password reset API is unused by the UI. |
| Billing, Complaints, Analytics, Accounts & GST | Missing | Sidebar links open “not in this build yet”. |

Approximate live-surface coverage: 6 of 10 pages have a working screen, and none of those six is finished. Of 35 live page-and-tab units (10 pages + 25 tabs), 16 tabs exist as working screens, 9 tabs are absent, and 4 whole pages are placeholders. Dashboard and Complaints have no tabs; Dashboard is a partial page and Complaints is absent.

---

## 3. Shared shell

### 3.1 What the HTML contains

Sticky header `header(title, right)` with `h1`, spacer, optional right actions, and `button.dealer` (`title="Signed in user"`). The chip shows dealer short code, trade name, and `{name} · {role}`. Clicking it opens `whoModal`: name, role, demo copy, and `Sign in as {name}` for Zidane, Anoop, Rahul, and Divya.

Sidebar: logo, `Reimagining Tyre Retailing`, `by Bayes Compass`, ten nav buttons in this order:

| Key | Label | Roles |
| --- | --- | --- |
| dashboard | Dashboard | owner, manager |
| billing | Billing & Clienteling | owner, manager, counter |
| crm | CRM | owner, manager, counter |
| compl | Complaints | owner, manager, counter |
| prices | Products, Price & Schemes | owner, manager, accounts |
| inward | Inward & Invoices | owner, manager, accounts |
| analytics | Analytics | owner, manager, counter, accounts |
| sim | Simulation | owner, manager |
| tally | Accounts & GST | owner, accounts |
| settings | Settings | owner, manager, accounts |

Light tokens: page `#f1f2f8`, white cards, text `#23253a`, brand `#f26a1b`, accent `#2563eb`, hero `#0d0d10`. Fonts Figtree and Poppins. Dark tokens exist in CSS. No script sets `data-theme` and no toggle is rendered.

Ask: dashboard embeds the ask panel. Other tabs show `#askfab` labelled `Ask`. Placeholder `Ask a question or make an update`. Six example chips. Toast lasts 3200 ms. Escape and backdrop close modals.

Header titles used by the HTML: `Dashboard`, `Billing` (nav label is `Billing & Clienteling`), `CRM`, `Complaints`, `Products, Price & Schemes`, `Inward & Invoices`, `Analytics`, `Simulation`, `Accounts & GST`, `Settings`.

Subtab counts in the HTML: CRM shows uncalled enquiries from the last 7 days and pipeline calls due. Products shows running schemes and product count. Inward shows `{n} open` invoices and late expected credit notes. Settings shows location, supplier, and active-user counts.

### 3.2 What the application contains

`AppLayout` renders the same sidebar copy, the ten labels, and role filtering from `GET /auth/me` modules. The work surface in `frontend/src/index.css` uses the light tokens. The header title comes from the nav label, so Billing is titled `Billing & Clienteling`. The chip loads business profile only when the user has action `business`; otherwise it falls back to `Black'N'Round` and initials `BN`. The menu is `My Profile`, `Change Password`, `User Management` (staff action only), and `Sign Out`. Profile is a read-only dialog, not the HTML demo switcher.

Ask FAB is absent on every page. Dashboard has an Ask card that always answers `This assistant is not connected yet, so nothing was saved.`

### 3.3 Match, gaps, APIs

Matches: ten labels and order; role visibility; dark sidebar; light page; logo and tagline; orange accent; sticky header; dealer chip structure; signed-in name and role.

Missing or different:

- Billing header title is the nav label, not `Billing`.
- Greeting on the dashboard is `Good morning` with no name. The HTML is `Good morning, Zidane`.
- Managers and accounts do not receive the business profile, so the chip cannot show the workshop trade name unless that read is allowed for those roles without granting business writes.
- CRM, Settings, Products, and Inward count badges are incomplete on CRM (no `.ct` badges).
- Ask FAB and a working Ask panel are missing. A later Ask task can add them. This audit records the gap only.
- No dark-theme toggle. The HTML also renders none. Do not add one unless approved.
- Demo `Sign in as` must stay absent.

Backend: `GET /api/v1/auth/me`, `GET /api/v1/settings/business` (owner action `business`), `POST /api/v1/auth/logout`.

Needs implementation: Billing page title `Billing`; greeting with the signed-in name; workshop name on the chip for every role that can see the shell, from a safe read; CRM tab counts; Ask FAB only when Ask is approved.

---

## 4. Authentication and first run

### 4.1 HTML

No login route. Startup signs in as Zidane. Comment: login will be mobile and a one-time code. Demo users are listed in `whoModal`. First-run copy is the setup line and `Run setup wizard`.

### 4.2 Application

`/login` shows `Create owner account` when `GET /auth/bootstrap-status` says registration is available, otherwise `Sign in` with mobile and password. Bootstrap collects name, mobile, and a password of at least 12 characters. Session restores with `GET /auth/me`. Temporary passwords force `/change-password`. Unauthenticated routes redirect to login. Staff creation shows a one-time password.

### 4.3 Assessment

This is a conversion rule, not a parity failure. Do not restore demo switching. Visual parity still requires the login card, fields, and buttons to use the same card, form, and primary-button language as the HTML. Needs implementation later: match login layout to the HTML card language if it still looks separate; keep password auth.

APIs already present: `GET /auth/bootstrap-status`, `POST /auth/bootstrap`, `POST /auth/login`, `POST /auth/logout`, `GET /auth/me`, `POST /auth/change-password`.

---

## 5. Dashboard

### 5.1 HTML (`vDashboard`)

Order on the page:

1. Ask panel.
2. Hero: dealer date, greeting with name, `Sales, collection, schemes and stock, as of now.`
3. Setup line for the owner: `Setup N of 4 done` and `Finish in Settings →`.
4. Section `At a glance` with subtitle `this month so far vs the same days last month · money and stock as of now.`
5. Ten KPI cards:

| Card | HTML subtitle pattern |
| --- | --- |
| Sales this month | change vs last month and tyre count |
| Sales this FY | change vs last year |
| Received this month | change vs same days last month |
| Due to us | overdue amount and credit-bill count |
| Due by us | overdue amount and supplier-invoice count |
| Service revenue | change and `this month` |
| Stock value | tyres at landing cost |
| Customers this month | change, tyre and service |
| Vehicles serviced | change and free count |
| Open complaints | oldest age in days |

6. `Reminders`, then GST strip `GST due` with GSTR-1 and GSTR-3B dates and `Summary for CA →`.
7. Reminder groups: `Overstock`, `Scheme completion`, `Payments`, `Out of stock`, `Price change coming`, `Customers to call`, with the jump buttons named in the reference (`All schemes →`, `Record`, `All customers who owe →`, `All supplier invoices →`, `Plan purchase →`, `Call list →`).
8. `Scheme targets` table: `Target`, `Progress`, `To go`, `Days left`, `Buy a week`, `₹ at stake`, `At this pace`. `Show all` / `Show fewer`. Empty: `Every running target is already reached.`

Sample values such as `₹12.2 L` and `Zidane` are generated dealer data. They must not be copied into the workshop database. Empty workshop states should use the same card labels with zeros or “nothing yet”.

### 5.2 Application (`OverviewPage`)

Ask card with the same six chips and a disconnected notice. Hero date in Asia/Kolkata, greeting without a name, and the same subtitle. Setup strip reads `GET /setup` and links to `/setup`, with copy `Finish in Settings →` even though the link is the expense wizard. Then a `Connection` card for API and database health, which the HTML does not have.

No `At a glance` KPIs, reminders, GST strip, or scheme table.

### 5.3 Assessment: partial match

Matches: Ask placeholder and chips; hero subtitle; greeting by hour; setup-line wording in part.

Missing: named greeting; Settings-bound setup strip; all ten KPIs; reminders; GST strip; scheme targets; owner-only vs manager dashboard content where the HTML differs.

Backend today: no dashboard aggregate API. Inward invoices, stock lots, schemes, and enquiries exist, so Due by us, stock value, and scheme targets can be computed from current tables. Sales, receipts, customers, vehicles, service revenue, and complaints need billing and complaint tables that do not exist.

Needs implementation: after billing and complaints, or earlier with honest empty states for figures that have no documents yet. Do not hardcode HTML sample amounts. Remove or relocate the Connection card so the page order matches the HTML. Point `Finish in Settings →` at `/settings`.

---

## 6. Billing & Clienteling

### 6.1 HTML (`vBilling`)

Header `Billing`. Tabs `New bill` and `Bill history`.

New bill steps:

1. `Customer & vehicle`: Phone (`10-digit mobile`), Name, Segment (`Private`, `Taxi`, `Fleet`, `Two-wheeler`), Vehicle no. (`KL 07 AB 1234`), Model, Odometer (`e.g. 42000`). Unknown phone: `New customer. Details save with the bill.`
2. `Requirement`: Tyre size, Quantity 1/2/4/5, Current tyre, Condition (`Worn`, `Damaged`, `Uneven wear`, `Good`), Usage chips, Wants chips.
3. `Bill` / `tyres and service on one bill`: picker `Add tyre · {size}`, line table `Tyre`, `Qty`, `List price`, `Price charged`, `Discount`, `Amount`. Services: Alignment, Balancing, Rotation, Puncture repair, Nitrogen, Valve, Alloy repair, each free or charged. Discount % capped by role, reason list. Totals include GST split and free-service value.
4. `Payment` / `Cash, UPI or card`: Paid by, Email bill to, Customer GSTIN. Buttons `Clear`, `Customer didn’t buy`, `Generate bill` / `Generate and email bill`.

Right card `Suggested tyres`, filters, compare table, owner margin boxes.

Lost-sale reasons: Price too high, Size out of stock, Brand not stocked, Will come back, Bought elsewhere, Just enquiring. Saving writes a CRM enquiry with source `Walk-in, didn’t buy`.

Invoice modal `TAX INVOICE` with HSN, GST, round off, amount in words, email and download.

Bill history table: `Bill no`, `Date`, `Customer`, `Vehicle`, `Tyres`, `Amount`, `Payment`, `Tally`, `View bill`. Pills `Service`, `New`, `Pending`, `Synced`.

The HTML prefills a returning customer from its generated books. That prefill must not become workshop seed data.

### 6.2 Application

`/billing` renders `SectionPendingPage`: heading `Billing & Clienteling` and `This section is not in this build yet. Dashboard, CRM, Simulation, and Settings are available.` No tabs, forms, or invoice.

### 6.3 Assessment: missing

No billing API and no customer, vehicle, bill, or payment tables.

Needs implementation: customers and vehicles keyed by phone; bill and payment writes that consume stock lots oldest-first; GST from the existing GST categories and business home state; discount cap from existing discount limits; lost sale creating an enquiry; invoice modal; history list. Service prices and the free-service rule already exist on the products catalogue and should be read, not duplicated. Do not insert the HTML’s prefilled bill.

---

## 7. CRM

### 7.1 Enquiries

HTML title `CRM`. Tabs `Enquiries` and `Pipeline`, each with a count badge. Period is this month.

KPIs: `Enquiries`, `Called`, `Not called yet`. Filters `Not called`, `Called`, `All`, source select including `Walk-in, didn’t buy`, `Phone call`, `Instagram`, `Customer referral`. Note `Note down anyone who asks…`. Button `+ Enquiry`. Table: `Date`, `Name`, `Came from`, `Asked for`, `Called`. `Mark called`. Empty `Nothing here.` `Show all` / `Show fewer`. Cards `Where they came from` and `Enquiry snapshot`.

New enquiry: Name, Phone, Came from, Asked for (`e.g. 4 tyres, 205/55 R16`), `Save enquiry`. Follow-up: What happened, lost reason, Call again, Note, `Save`, `Start a bill`. Phone rule in the HTML is at least 10 digits.

Application `/crm/enquiries` has the KPIs, filters, note, button, table columns, mark-called, show-all, source card, and snapshot, all from `GET /api/v1/enquiries`. Differences:

- Tab labels have no count badges.
- A search box `Search name, mobile, or what they asked for` is an addition. It does not replace a HTML control.
- Source heading is `Where they came from this month`.
- Follow-up has `Save` and `Cancel`. `Start a bill` is absent because billing is absent.
- Phone must be 10 digits starting 6–9. The HTML accepts any 10 digits. Billing copy in the HTML says `10-digit mobile`. Decide before changing stored validation.
- Open enquiries do not auto-close after 30 days.
- No HTML sample leads are stored. That is correct.

Status: partial match. APIs: list, create, mark called, record call.

### 7.2 Pipeline

HTML KPIs: `Calls this week` `{n} / 20`, `Calls due`, `Open pipeline` in tyres, `Won accounts`. Note about fleets and drag or arrows. `Weekly call target`. `+ Business`. Columns `Lead`, `Contacted`, `Quote`, `Won`, `Lost`. Empty `Drop a card here`. Chart `Calls each week`. `Pipeline snapshot` including stuck and biggest open account. Add business fields and call outcomes match the reference wording. HTML cards also show rupee value once an average price exists; the rendered HTML sample uses its books.

Application `/crm/pipeline` has the same KPI labels, board columns, drag and arrows, weekly target, add business, call dialog, weekly chart, and snapshot, from `GET /api/v1/pipeline`. Differences:

- No tab count badge.
- Search `Search business, contact, or mobile` is an addition.
- Open pipeline and won accounts are counts, not rupees. Do not invent the HTML average price. Add rupees only from real selling prices and bills.
- Empty weekly target keeps the last valid value. The HTML writes 20.
- Saving a call with outcome Lost clears the next date. The HTML save still accepts the next-date control.
- Account details can be edited after create. The HTML has no edit form. Keep the edit; it does not remove a HTML action.
- Add-business note is `No call is recorded yet. The follow-up date is today.` The HTML says `First call is set for today.`

Status: partial match. Do not change the CRM calculation services while closing these UI gaps. APIs: `GET/POST /pipeline`, account patch, calls, `PATCH /pipeline/settings`.

---

## 8. Complaints

### 8.1 HTML (`vComplaints`)

No subtabs. KPIs `Open` (`not yet sent to the brand`), `Sent to brand` (`waiting for the brand`), `Resolved` (`closed`).

`Register a complaint` / `takes 20 seconds`: Customer phone (`Fills name and vehicle`), Brand, Size, Reason chips (`Cut or bulge`, `Early wear`, `Uneven wear`, `Puncture`, `Vibration`, `Noise`, `Defect`, `Other`), Note (`e.g. bulge on outer sidewall`), `Save complaint`.

`Complaints per 100 tyres sold` / `Last 12 months`, one bar per brand.

`Complaint register` columns: `Date`, `Customer`, `Phone`, `Vehicle`, `Brand`, `Size`, `Reason`, `Note`, `Status` with `Open` / `Sent to brand` / `Resolved`.

### 8.2 Application

`/complaints` is the pending card. No complaint table or API.

### 8.3 Assessment: missing

Needs a complaints table and endpoints, phone lookup against customers once billing creates them, brand and size from the catalogue, and a rate that divides complaints by real tyre sales. Until billing exists, the register and status workflow can be built, and the per-100-tyres card should say sales are not recorded yet rather than show HTML sample rates such as JK Tyre `2.34`.

---

## 9. Products, Price & Schemes

### 9.1 HTML (`vPrices`)

Tabs: `Price grid`, `Price lists`, `Schemes` (count), `Products` (count), `GST rates`.

Price grid: size select, chips `175/65 R14`, `185/65 R15`, `195/65 R15`, `205/55 R16`, `215/60 R16`. KPIs `Brands in {size}`, `Selling price range`, `Highest earning`, `Most stock`. Table columns `Brand`, `Invoice`, `On bill`, `NLC on bill`, `Off bill`, `True NLC`, `Selling price`, `Margin today`, `True margin`, `Stock`, plus `{n} sold 90 d`. Heatmap `True margin across all sizes`. Cost and margin columns hidden when the role cannot see them.

Price lists: brand version tiles, upload drop zone, versions table, editable prices, `What changed` between versions, service price list (`Service`, `Charged`, `Hatchback`, `Sedan`, `MUV`, `SUV`) and free-service rule (minimum tyres 2/4/5, which services are free, follow-up days).

Schemes: one brand at a time. KPIs for on-bill, after-bill, quarterly and yearly targets. General discounts and product discounts. Running and completed scheme cards. `+ Add scheme` fields match the reference.

Products: catalogue filters Brand, Size, Fits car. Columns `Product`, `Fits`, `Load · speed`, `Tread`, `Warranty`, `Claimed life`, `MRP`. Read-only catalogue dialog. `+ Add product`.

GST rates: category, HSN/SAC, GST, on a bill, effective from, products, Change for owner or accounts, earlier rates.

Customer offers (`vOffers`) are not on the current Schemes tab. They are listed in section 14.

### 9.2 Application (`ProductsPage`)

All five tabs exist and load `GET /api/v1/products/catalogue`. Tab counts for schemes and products are present. Price grid columns follow cost and margin capabilities. Stock comes from unsold lots. `sold_90` is always 0, and the page says so.

Gaps:

- `Choose file` shows `In the live app the list is read into a table for review. This demo shows the last change instead.` The HTML drop zone is also a demonstration, but the app should not keep demo wording.
- Version comparison stops at `Only one version so far…`. A real `What changed` table is missing when two versions exist. Confirm the renderer when implementing; the empty-state sentence is present.
- Fits car offers only `Any car`. `Fits` is `—` because no car list is stored.
- Catalogue dialog notes that brand claims and the car list are not on file.
- Sample scheme percentages from the HTML are not loaded. Correct. Empty discount rows should still use the HTML discount names where the catalogue seeds those names.

### 9.3 Assessment: partial match

APIs: catalogue, create product, patch prices, brand discounts, product discounts, schemes, GST patch, service prices. Landing cost uses the existing cost function.

Needs implementation: stop the demo upload toast and either review a real file or state that prices are edited in the table; version diff; fitment data only when a real car list exists, not HTML sample fitment; sold-in-90-days after billing. Do not hardcode HTML invoice prices.

---

## 10. Inward & Invoices

### 10.1 HTML (`vInward`)

Header action `+ Cash expense`. Tabs `Purchase invoices` with `{n} open`, `Credit notes` with late count, `New inward`.

Invoice KPIs: `Open balance`, `Overdue`, `Due in 7 days`, `Cash discount if paid now`. Filters `Open`, `Overdue`, `Due`, `Paid`, `All`. Columns: `Supplier`, `Invoice`, `Date`, `Received at`, `Tyres`, `Amount`, `Due`, `Paid`, `Balance`, `Status`, `Record payment`. Cash-discount hint `Pay by {date}: save {amount}`.

Payment modal: amount, mode, date, reference, `Record payment`.

Credit notes: intro about Debit Notes, `+ Credit note`, KPIs `To come`, `Late`, `Received`, `Kept on account`, `Expected from brands`, `Received by reason` with three questions, `Credit notes received` columns `Date`, `Brand note no.`, `Supplier`, `Reason`, `Against`, `Taxable`, `GST`, `Amount`, `Used as`.

New inward: upload copy, `Upload invoice`, `Use sample invoice`. The sample draft `MRF/KCH/88214` is demo data and must not be offered as a live shortcut. Check form and line columns `As on invoice`, `Our SKU`, `Qty`, `Rate`, `Trade %`, `DOT`, `Put stock in`, `Check`. `Post inward`.

Cash expense heads: Staff tea & food, Fuel & conveyance, Loading & freight, Shop upkeep, Staff advance, Other.

### 10.2 Application (`InwardPage`)

Tabs, counts, invoice KPIs, filters, columns, payment modal, credit-note KPIs, expected table, received table, cash expense, and manual post all exist against `GET/POST /api/v1/inward…`. Stock lots are written on post. Sample invoice button is absent, which is correct. File selection says `The file is not read into the form. Enter the supplier invoice below.`

Gaps:

- Credit-note intro omits `cash discounts, scheme payouts, price drops, rate differences, claims`.
- `Received by reason` card and its three questions are missing.
- Invoice list is capped at 50 rows on the client.
- `+ Add new supplier` tells the user to add the supplier in Settings rather than opening the HTML supplier path directly. Acceptable if the wording stays clear.
- Settings location tyre counts are not shown even after purchases exist. That is a Settings gap fed by these lots.

### 10.3 Assessment: partial match

APIs already support invoices, payments, credit notes, and expenses. Needs: restore the full credit-note sentence; add `Received by reason` from recorded notes; show location stock from lots; do not add `Use sample invoice` with the HTML sample rows. File reading can stay manual, matching the fact that the HTML’s parsed draft is a demo, provided the screen still asks the user to check every line.

---

## 11. Analytics

### 11.1 HTML (`vAnalytics`)

Owner and manager tabs: `Profitability`, `Sales`, `Customers`, `Stock`, `Service`. Counter and accounts see `Stock` only. Period bar: This month, Last month, This quarter, This FY, Last 12 months, Custom. Default period in the HTML is This FY. Brand, and on Sales also size and day of week.

Profitability: lead sentence, monthly chart and table (`Month`, `Tyres`, `Sales`, `Bill margin`, `+ After-bill`, `+ Schemes`, `− Free service`, `True margin`, `Margin %`), margin-times-turns quadrants, brand and size tables.

Sales: KPIs, month/quarter table, day of week, lost sales, by size, by brand.

Customers: new vs returning, type table, spend bands, `Customers to call` with outcomes.

Stock (`vInventory`): value, GMROI, turns, ageing, lost sales, hold cost. Counter sees quantity and ageing only. Filters and SKU columns include Shop, Godown A, Godown B, oldest DOT, age, sold 90 days, days of cover, value, status.

Service: revenue, paid and free jobs, free service by reason and brand, paid vs free by service.

### 11.2 Application

`/analytics` is the pending card. `analytics_scope` is returned by `/auth/me` and unused. Stock lots and purchases exist, so a Stock tab can be computed. Profitability, sales, customers, and service need bills.

### 11.3 Assessment: missing

Needs the five tabs, the period bar, role reduction to Stock for counter and accounts, and server-side hiding of cost, margin, and stock value. Do not paste HTML sample margins.

---

## 12. Simulation

### 12.1 HTML (`vSim`)

Intro `Plan month by month, or test a price change before you buy`. Tabs `Month by month` and `Price change: buy ahead?`.

Month by month prefills generated levels, including service charge inside the sample margin, cash and bank, horizon, sliders, and output KPIs `Sales, likely`, `Profit, likely`, `Lowest cash + bank`, `Chance cash runs short`, plus the cash-flow chart and table. Button label `Reset to my numbers`.

Buy ahead: brand, percent, date, holding cost, upcoming price-change chips from price lists, size rows from catalogue and last-90-day sales, order copy. Nothing is written to the books.

### 12.2 Application

Both tabs exist. Forecast and buy-ahead call `POST /api/v1/simulation/forecast` and `POST /api/v1/simulation/buy-ahead`. Formulas are the existing engines and must stay unchanged. The dealer types every level. Copy says figures are not assumed from past bills. Reset is labelled `Reset`. Buy-ahead rows are typed. No catalogue chips. `Make order` copies text only.

### 12.3 Assessment: partial match

Matches: tab names, intro, KPI labels, cash-flow table columns, buy-ahead decision structure, no book writes.

Differences that are conversion rules until real sales exist: no prefilled HTML sample levels; typed buy-ahead rows.

Needs implementation later, without formula changes: optional prefill from real aggregates; buy-ahead size rows from catalogue, stock lots, and 90-day sales; brand chips from upcoming price-list dates; button text `Reset to my numbers` if that is the reference label. Do not copy `₹6,00,000` or other sample levels into the form.

---

## 13. Accounts & GST

### 13.1 HTML (`vTally`)

Tabs `GST` and `Tally Export`.

GST: filing frequency, month or quarter, CA name and email, `Download Excel`, `Send to CA`. Tiles `GSTR-1` and `GSTR-3B`. Quarterly filing adds `PMT-06`. Detail tables: B2B bills, B2C by rate, bills issued, HSN summary, purchases with claimable GST, net GST payable.

Tally Export: from/to, quick ranges, include already exported, voucher KPIs, checks, masters/vouchers/summary downloads, ledger mapping, file preview.

### 13.2 Application

`/accounts` is the pending card. GST rates live under Products. GST filing and CA fields live under Settings. No return summary and no Tally files.

### 13.3 Assessment: missing

Needs read models over bills, purchases, credit notes, and payments. Inward already stores supplier GST and tax. Billing must exist before GSTR-1 can be real. Until then the page should still use the HTML layout and empty tables, not the HTML’s October sample totals.

---

## 14. Settings and setup

### 14.1 HTML (`vSettings`)

Owner header button `Run setup wizard`. Strip `Setup N of 4 done`. Tabs `Business details`, `Stores & godowns`, `Suppliers`, `Staff & roles`, with counts. Manager and accounts see only `Suppliers`.

Business details fields: trade name, legal name, GSTIN, phone, email, address, logo, `Save business details`, home state. GST card: monthly or quarterly, CA name, CA email, `Save`.

Stores table: `Name`, `Type`, `Tyres in stock`, `Stock value`, `Running cost a month`, `Per tyre held`. Actions `Opening stock`, `Edit`, `Remove`. Opening-stock modal: brand, `Size`, `Pattern`, `Here now`, `Add qty`, `Cost per tyre (ex-GST)`, `DOT`, `Save to {location}`.

Suppliers table and form match the usual HTML labels, including brands supplied and credit days default 30.

Staff: users table, add/edit, switch off/on, role matrix, activity log. HTML add button says `Add user and send login link` and describes one-time-code login.

Wizard steps: Business, Owner, Stores & godowns, GST filing.

`stBill` billing rules are defined and not shown on the current Settings tabs. See section 14.3.

### 14.2 Application (`SettingsPage`)

Owner tabs, counts, wizard, business fields, GST card, location form, suppliers, staff, role matrix, and activity log exist and persist through the settings and access APIs. Manager and accounts see suppliers when they have that action. Staff creation shows a one-time password instead of a login link. That matches the current password login.

Gaps:

- Opening-stock dialog repeats the HTML instruction, then says `This dialog does not save them yet.` No size table, no save. `post_opening_stock` exists in `backend/app/services/inventory.py` and has no HTTP route.
- Stores table prints `countLabel(0)` and `stockValue(0)`. Per tyre held is always `—`. `LocationRead` does not return tyre count or stock value, although `location_tyre_count` is used when removing a location.
- Setup strip keeps Stores incomplete because `openingStockReady` always returns false.
- Discount limits are displayed. `PUT /settings/discount-limits` is not called by the page.
- `POST /users/{id}/reset-password` is not exposed in the staff table.
- Add-user wording differs from the HTML login-link sentence because login is a password.

### 14.3 Setup screens outside the HTML

`/setup`, `/setup/expenses`, and `/setup/review` store monthly expense templates with due day and payment method. The HTML stores location running costs (rent, power, staff, other) and has no such wizard. Keep both. The dashboard setup link currently opens `/setup`. The HTML link is Settings. Expense templates should remain available from Settings or a clearly named link, without replacing the HTML setup strip.

### 14.4 Assessment: partial match

Needs: an opening-stock API that calls the existing lot writer; the HTML size table; location list fields for tyres and stock value; per-tyre holding cost; setup completion only after real lots or an explicit opening entry. Do not load the HTML’s sample shop quantities.

---

## 15. HTML functions that are not on the live navigation

These are in the source and must not be forgotten, but they are not current pages:

| Function | What it is | Current nav |
| --- | --- | --- |
| `vFocus`, `dayCard` | Today’s focus tiles and a today/yesterday table | Not mounted |
| `vCustomers`, `vCustList`, `custProfile` | Customer search and profile | Redirects into CRM enquiries |
| `vService`, `vSvcBill` | Service jobs and a service-only bill | Service complaints go to Complaints; other service goes to Analytics Service. Service-only billing is inside Billing when a bill has no tyres |
| `vOffers` | Customer offers editor | Not on the Schemes tab. Offers still apply inside the HTML billing engine |
| `vDisc`, `vSchAll` | Older discount and all-brand scheme tables | Redirect to Schemes |
| `vDue`, `vDue2`, `vMoneyDash`, `vCashDash` | Customers who owe, payments, cash | Opened from dashboard reminder buttons in the HTML |
| `gRev`, `gIg` | Google reviews and Instagram | Not on the nav |
| `vComplA` | Complaints analytics | Not a current Analytics tab |
| `stBill` | Billing rules: prefix, next number, discount caps, foot note | Not shown on Settings tabs |
| `vInvA` | Older inventory analytics | Replaced by Analytics Stock |

Parity work should implement the live pages first. Dashboard reminder buttons in the HTML open some of these hidden views (`All customers who owe`). Those targets need a decision when Dashboard is built: either mount the HTML destination or land on the live page the redirect table already names. Do not invent a new Customers sidebar item unless the live HTML nav is being followed; the live nav has no Customers item.

---

## 16. Backend already available

Present and reusable:

- Auth and sessions; role modules, actions, and capabilities in `backend/app/auth/permissions.py`.
- Settings business, GST, logo, wizard, suppliers, locations, users, discount limits, activity.
- Products catalogue, prices, discounts, schemes, GST rates, service prices, free-service rule, landing cost.
- Inward invoices, lines, payments, credit notes, cash expenses, stock lots and movements.
- CRM enquiries and pipeline.
- Simulation forecast and buy-ahead.
- Setup expense templates.

Absent:

- Dashboard aggregates.
- Customers, vehicles, bills, bill lines, customer payments, lost sales.
- Complaints.
- Analytics read APIs.
- GST summary and Tally export.
- Opening-stock HTTP route.
- Ask.

Do not add a second stock table. Opening stock and purchases already share `stock_lots`.

---

## 17. Visual differences that remain

The light work surface, dark sidebar, orange brand, Figtree, and Poppins now match the HTML default. Remaining visual gaps:

- Placeholder pages use a short card, not the HTML page structure.
- CRM still uses some one-off Tailwind classes rather than the shared HTML card and pill classes. The layout is readable and light; a later pass can align class names without changing CRM behaviour.
- Dashboard includes a Connection card the HTML does not have.
- Pending and not-found copy still says the build is only Dashboard, CRM, Simulation, and Settings.
- Login and change-password are new screens and should keep the same card and button language.

No redesign. Corrections copy the HTML structure, labels, and order.

---

## 18. Ordered implementation plan

Wait for approval before any of these steps. Each step keeps CRM and Simulation calculations, auth, and existing records unchanged.

1. **Settings stock display and opening stock.** Add a locations read of tyre count and stock value from existing lots. Build the HTML opening-stock dialog and one route that calls `post_opening_stock`. Mark the stores checklist from real lots. Do not insert sample quantities.
2. **Settings leftovers that the HTML already shows.** Editable discount limits using the existing PUT. Owner password reset using the existing route. Staff and setup copy aligned with password login.
3. **Products gaps that do not need billing.** Remove demo upload wording. Show the price-list version comparison when two versions exist. Leave fitment empty until a real car list exists.
4. **Inward credit-note section.** Restore the full intro sentence and `Received by reason` from stored notes.
5. **Billing & Clienteling.** Customers, vehicles, new bill, suggestions, services, payment, invoice, history, lost sale into enquiries. Read prices, stock, GST, service rates, and discount caps from existing tables.
6. **Complaints.** Register, status, and per-100-tyres from real sales. Until sales exist, show the register and an honest empty rate.
7. **CRM hand-off.** `Start a bill` from the enquiry dialog. Rupee pipeline figures only from real prices and bills. Tab count badges. Rule gaps (weekly target reset, lost-call next date, 30-day close) only after an explicit decision, because they change behaviour.
8. **Dashboard.** Replace the health card with the HTML order. KPIs, reminders, GST strip, and scheme targets from real documents, with empty states. Greeting includes the signed-in name. Setup link goes to Settings.
9. **Analytics.** Five tabs, period bar, stock-only view for counter and accounts, costs hidden on the server.
10. **Accounts & GST.** GST summary and Tally export from bills, purchases, and payments. Empty until those documents exist.
11. **Simulation prefill.** After sales and stock exist, offer real averages and buy-ahead rows. Do not change `simRun` or `baCalc`.
12. **Shell polish.** Billing header title `Billing`. Workshop name on the chip for every signed-in role. Stale pending and not-found copy.
13. **Ask and dark theme.** Both are in the HTML source. Ask is disconnected in the app. Dark tokens exist without a rendered toggle. Implement only if a later task approves them.

No step loads the HTML dealer, users, leads, stock, or bills into PostgreSQL.

---

## 19. Summary for approval

| Measure | Result |
| --- | --- |
| Reference main pages | 10 |
| Reference live subtabs | 25 |
| Application main routes for those pages | 10 |
| Application pages with real screens | 6 partial |
| Application placeholder pages | 4 |
| Application subtabs present | 16 |
| Application subtabs missing | 9 |
| Exact page matches | 0 |
| Partial page matches | Dashboard, CRM, Products, Inward, Simulation, Settings |
| Missing pages | Billing & Clienteling, Complaints, Analytics, Accounts & GST |
| Missing live sections inside partial pages | Dashboard KPIs, reminders, GST strip, scheme targets; opening stock save; credit-note reason chart; price-list file review; CRM bill hand-off |
| Priority | Opening stock and store totals; billing; complaints; dashboard; analytics; accounts; then simulation prefill and CRM hand-off |

Implementation has not started. Approval is required before any source change.
