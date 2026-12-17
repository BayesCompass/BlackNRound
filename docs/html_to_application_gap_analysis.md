# HTML to application gap analysis

Date: 16 December 2026. Documentation only. No application code, schema, formula, or record was changed.

The canonical behaviour is `imports/reference/black-n-round 3.html`, as recorded in `docs/canonical_product_specification.md`. Status words:

- **Aligned** — the HTML behaviour is present and should be kept.
- **Correct as a conversion rule** — it differs from the HTML demo on purpose, because sample data must not become workshop records, or because the work now lives in PostgreSQL.
- **Needs correction** — the built screen should change to match the HTML.
- **Not built** — the module or action does not exist.

## 1. What exists today

| Layer | State |
| --- | --- |
| Frontend | React, TypeScript, Vite. Routes for all ten modules. Six of them render a “not in this build” card. |
| Backend | FastAPI. Health, dealer-setup expenses, enquiries, pipeline, forecast, buy-ahead. |
| Database | PostgreSQL. Eight tables: dealer setup, steps, expense templates, CRM settings, enquiries, enquiry calls, pipeline accounts, pipeline calls. |
| Roles | None. Every route is open. |
| Theme | The shell locks the HTML’s dark tokens on every screen. The HTML default is a light work surface. |

CRM and Simulation write and calculate through the API. Their automated tests passing does not mean they match the HTML. The differences are listed below. Working tables and the forecast and buy-ahead engines should stay.

## 2. CRM

### Enquiries

| HTML | Application | Status |
| --- | --- | --- |
| Month list, four sources, mark called, follow-up, lost reason, KPIs, source card, snapshot | Same, stored in PostgreSQL | Aligned |
| Separate from pipeline | Separate tables | Aligned |
| Name, phone, source, asked for | Same. Phone must be 10 digits starting 6–9. The HTML accepts any 10 digits | Needs a decision. The billing screen in the HTML says “10-digit mobile”. The stricter prefix is not in the enquiry check |
| Not called, Called, All, and source | Same, plus a search box the HTML does not have | Search is an addition. It does not replace a HTML control |
| Follow-up opens from the name | The HTML opens it from a lead card that the CRM page no longer shows | Correct as a conversion rule. Without it, follow-up cannot be recorded |
| Start a bill | No billing module | Not built. Depends on Billing |
| Open enquiry becomes Lost after 30 days | Stays open until “Not buying” | Needs correction if that HTML rule is kept. It changes data, so it should be a scheduled or on-read rule, not a silent edit of old rows without a visible reason |
| Fifth source “Walk-in” | Not offered | Correct. The HTML injects it only while generating demo leads |
| Demo leads | Not inserted | Correct as a conversion rule |
| Light cards, pills, orange primary button | Drawn on the locked dark surface | Needs correction |

There is no edit of an enquiry’s name, phone, source, or request after save. The HTML add form is also the only place those facts are typed. Keep that.

### Pipeline

| HTML | Application | Status |
| --- | --- | --- |
| Five stages, add business, drag and arrows, call log, weekly target, eight-week chart, snapshot | Same, stored in PostgreSQL | Aligned |
| Tyre counts, due and overdue, stuck stage, largest open account | Same | Aligned |
| Rupee value on the card, open pipeline in rupees, won accounts in rupees billed | Tyre and account counts only | Needs correction once a real average price and real bills exist. Do not invent the HTML’s average |
| Empty weekly target snaps back to 20 | The last valid target is kept | Needs correction. The HTML writes 20 |
| Lost from a drag clears the next date | Same | Aligned |
| Saving a call with outcome Lost still takes the next-date dropdown | The application clears the next date | Needs correction to match the HTML save, unless the clearer rule is explicitly kept |
| Account details can be corrected after create | The HTML has no edit form | Keep the edit. A typo would otherwise be stuck. It does not remove a HTML action |
| Search | The HTML board has no search box | Addition, same as enquiries |
| Demo businesses | Not inserted | Correct as a conversion rule |
| Light board | Dark surface | Needs correction |

Call counts are computed from `pipeline_calls`. That is the right place. Do not add a stored counter.

## 3. Simulation

| HTML | Application | Status |
| --- | --- | --- |
| `simRun`: 800 paths, seed `20261116`, swings, supplier delay, holding cost, month-one credit, quantiles, shortfall | Same, in FastAPI. The zero-swing fixture matches | Aligned. Do not change the formula |
| `baCalc` / `baBest`: 4.333, three-month cap, GST on money needed, ₹1,00,000 floor, ₹500 claim, copy text | Same, in FastAPI. The week-13 fixture matches | Aligned. Do not change the formula |
| Levels prefilled from the generated books, including a hidden service charge | The dealer types every level, including service charge. Nothing is prefilled | Correct until real sales exist. Then offer the real averages. Do not copy ₹6,00,000 or ₹1,90,000 |
| Opening balances taken from the books and divided by 1.18 | The dealer enters ex-GST balances and they are not divided | Correct for typed ex-GST amounts. When balances come from real bills, apply the HTML’s GST split once |
| Buy-ahead sizes from the catalogue and last-90-day sales | The dealer types size rows. A row under three sales is excluded | Correct until stock and sales exist. Then build the rows from those tables |
| Brand menu and upcoming price-change chips | Typed brand | Not built. Depends on Products |
| Scheme bonus line on the summary | Absent | Not built. Depends on Schemes |
| Cash and bank shared from the forecast tab into buy-ahead until edited | Same | Aligned |
| Nothing is written to the books | Nothing is written | Aligned |
| Light form and chart | Dark surface | Needs correction |

The forecast does not read CRM. Buy-ahead does not read the forecast’s swings. Keep that split.

## 4. Visual differences to correct

The sidebar, logo, menu labels, and icons already follow the HTML. The work surface does not.

| HTML default | Current application |
| --- | --- |
| Page `#f1f2f8` | Locked to `#12131f` |
| Cards white | Locked to `#1c1e2e` |
| Text `#23253a`, muted `#6c7088` | Light-on-dark text |
| Brand `#f26a1b` | Same orange, which is the light-theme brand, not the dark-theme `#ff7d33` |
| Hero `#0d0d10` on a light page | Hero on an already dark page, so the hero no longer stands out |
| Blue accent `#2563eb` | Dark-theme blue `#5b8fff` |
| Soft pill backgrounds | Dark-theme soft colours |
| White inputs and tables | Remapped dark surfaces |
| Dealer chip shows the signed-in person and role | Shows “Workshop”. There is no user |
| Dashboard KPIs, sparklines, reminders, schemes | Ask box and greeting only. The ask chips are the HTML’s example sentences |

The correction is to restore the light tokens as the default on every screen, including CRM, Simulation, and the expense setup. The dark palette can remain available only as the HTML’s optional theme. Do not restyle CRM or Simulation a second time with a new palette.

CRM and Simulation controls themselves were not removed. The gap is colour, surface, and the missing dealer identity, not missing buttons.

## 5. Modules still to build

| Module | HTML entry | Subtabs and main work | Status |
| --- | --- | --- | --- |
| Dashboard | `vDashboard` | Ask, hero, setup, ten KPIs, reminders, schemes | Shell only. KPIs are not built |
| Billing & Clienteling | `vBilling` | New bill, Bill history. Customer, vehicle, tyres, service, payment, GST, lost-sale enquiry | Not built |
| CRM | `vCRM` | Enquiries, Pipeline | Built, with the gaps in section 2 |
| Complaints | `vComplaints` | Register, status, per-100-tyres by brand | Not built |
| Products, Price & Schemes | `vPrices` | Price grid, price lists, schemes, products, GST rates, service rates | Not built |
| Inward & Invoices | `vInward` | Purchase invoices, credit notes, new inward, cash expense | Not built |
| Analytics | `vAnalytics` | Profitability, Sales, Customers, Stock, Service. Stock only for counter and accounts | Not built |
| Simulation | `vSim` | Month by month, buy ahead | Built, with the gaps in section 3 |
| Accounts & GST | `vTally` | GST summary, Tally export | Not built |
| Settings | `vSettings` | Business details, stores and godowns, suppliers, staff and roles. Non-owners see suppliers only | Only the expense-template wizard exists |

Service jobs are not a tenth sidebar item. They are the Analytics Service tab, and a complaint jump from the old service view lands on Complaints.

## 6. Database and API requirements

Existing tables stay. New work adds tables. None of these rows are copied from the HTML seed.

| Area | Records to persist | Server duties |
| --- | --- | --- |
| Identity | Dealer, locations, users, roles, discount caps, activity log | Enforce the role matrix. Owner-only writes for business details and users |
| Catalogue | Brands, sizes, SKUs, GST rates, price lists, schemes | Hide cost and margin from counter and accounts |
| Parties | Customers, vehicles, suppliers | Phone match used by billing, complaints, and enquiries |
| Trade | Bills, bill lines, payments, credit notes, purchase invoices, stock lots, transfers, opening stock | GST split from the two GSTINs. Stock moves only through these documents |
| Service and complaints | Jobs, complaints | Complaint rate uses real unit sales |
| CRM | Already stored | Add the bill hand-off and, if kept, the 30-day rule. Add rupees only from real price and real bills |
| Simulation | Do not store runs | Keep the current endpoints. Later, optional prefill reads real aggregates and still submits explicit numbers |
| Expenses | Templates already stored | Running cost by location feeds analytics. It does not replace the templates |
| Accounts | No second copy of bills | GST and Tally read the trade tables |

Every saved action is a FastAPI route that commits. The browser does not keep the ledger.

Reads that depend on role return only the fields that role may see. A counter request for landing cost fails even if the screen is bypassed.

## 7. Shared pieces and dependencies

Build these once, from the HTML, and use them on every module:

- App shell, sidebar, sticky header, dealer chip.
- Subtabs, period control, KPI tile, card, pill, data table, form field, dialog, toast.
- Chart primitives: KPI sparkline, horizontal bars, cash-flow chart, week columns.
- Money and date formatting in Asia/Kolkata.
- An API client and a single error presentation.

Dependencies, in the order they block each other:

```text
Settings: business, locations, suppliers, users
    → Products, GST rates, price lists
        → Inward and opening stock
            → Billing
                → Complaints, credit, dashboard receipts
                    → Analytics and Accounts
CRM enquiries  →  Billing hand-off ("Start a bill", walk-in who did not buy)
CRM pipeline rupees  →  price and bills
Simulation prefill and buy-ahead rows  →  sales and stock
Dashboard KPIs  →  bills, stock, complaints, schemes
```

CRM and Simulation do not wait on that chain for the visual correction or for the small rule gaps in sections 2 and 3.

## 8. What is already aligned and should be kept

- Three tiers, and PostgreSQL as the only database.
- Enquiry and pipeline records, call history, follow-up dates, and the weekly target.
- Expense templates, step status, and the review screen reading those rows.
- Forecast and buy-ahead formulas, validation, and the decision not to persist a run.
- Refusal to import the HTML dealer, leads, or stock as live data.
- The ten navigation labels, the logo, and the rail width.
- Enquiries and pipeline remaining separate.
- Copy order as text, not a purchase.

## 9. Recommended sequence

1. Restore the light work surface, type, pills, cards, and focus states on the shell and on the screens that already exist. Leave the engines and the tables alone.
2. Add users and the role matrix before any module that shows cost, margin, or supplier debt. Until then, do not build those screens half-open.
3. Settings: business details, locations, suppliers. Keep the expense templates.
4. Products, GST rates, and price lists.
5. Inward, stock, and opening stock entered by the owner.
6. Customers and vehicles, then Billing, including the enquiry hand-off.
7. Complaints.
8. Dashboard KPIs from the real documents. Empty states until the documents exist.
9. Analytics, with costs hidden from counter and accounts on the server.
10. Accounts and GST, then Tally export.
11. CRM rupees, the weekly-target reset, the Lost-call next date, and the 30-day rule, after the data they need exists.
12. Simulation prefill and buy-ahead size rows from real history. Do not change `simRun` or `baCalc`.

No step loads the HTML sample as workshop data. No step adds an assistant.

Implementation waits for approval. This file does not authorise a code change.
