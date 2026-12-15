# Black'N'Round implementation audit

Date: 15 December 2026. Audit only. No application code, schema, or calculation was changed. Nothing was committed.

The comparison uses `imports/reference/black-n-round 3.html` as the source of behaviour, and the locked notes in `docs/crm-functional-specification.md` and `docs/simulation-functional-specification.md` where those notes deliberately differ from the HTML demo. A feature that matches the locked note but not a demo-only HTML behaviour is marked against both.

Statuses: **PASS** implemented and verified. **PARTIAL** present, but incomplete or not fully verified. **FAIL** missing or not working. **NOT TESTED** could not be verified in this pass.

## 1. Executive Summary

CRM (Enquiries and Pipeline) and both Simulation tools are implemented as a React frontend, a FastAPI service, and, for CRM, PostgreSQL. The calculation engines and the CRM write paths were exercised. The month-by-month and buy-ahead fixtures match the published numbers on the running API. CRM persistence was exercised on the isolated test database, not by writing the workshop database.

They are not a full copy of the HTML application. Billing, Complaints, Products, Inward, Analytics, Accounts, customers, reviews, and Instagram are not built. Several HTML CRM behaviours were left out on purpose in the locked CRM note: rupee pipeline values, a 30-day auto-lost rule, a fifth “Walk-in” source, “Start a bill”, and Google reviews.

The shell change `f7a8675` did not remove CRM or Simulation controls. It did change their look. The work surface is now locked to the dark palette. The HTML default, and the CRM note, use a light work surface (`#f1f2f8`) and white cards. The sidebar, logo, and menu now follow the dark reference screenshot more closely than the light specification.

CRM and Simulation are functionally close to the locked milestone. They are not ready to be called a complete visual and behavioural match of the HTML. A manual pass in the browser, against the live API, is still required for the enquiry screens, because those screens have no frontend test file.

## 2. Reference HTML – Features and Workflows Identified

The file is one page. A dark rail switches the main view. Owner view tabs are Dashboard, Billing & Clienteling, CRM, Complaints, Products, Price & Schemes, Inward & Invoices, Analytics, Simulation, Accounts & GST, and Settings.

| Area | HTML behaviour | In this application |
| --- | --- | --- |
| Dashboard | Greeting, ask box, KPIs from generated books, reminders, scheme table, setup strip | Shell and ask box only. KPIs and schemes are not built. |
| Billing & Clienteling | Tyre bill, service bill, tax invoice, customer GSTIN, IGST vs CGST | Not built. |
| CRM | Enquiries table and Pipeline board. Reviews and Instagram functions exist but are not on the CRM tabs. | Enquiries and Pipeline only. |
| Complaints | Open and resolve complaints | Not built. |
| Products, Price & Schemes | Price grid, discounts, schemes | Not built. |
| Inward & Invoices | Suppliers, purchase invoices, stock receipt | Not built. |
| Analytics | Sales, stock, customers, service, profit | Not built. |
| Simulation | Month by month, and price-change buy-ahead | Both built. |
| Accounts & GST | GST summary, Tally export | Not built. |
| Settings | Business details, stores, suppliers, staff | Only the earlier expense-template setup, reached from Settings. |

The HTML keeps almost all figures in memory. It seeds a fictional dealer, generated bills, leads, and businesses. This application does not load that seed.

### CRM workflows in the HTML

Enquiries (`vEnq`, `leadAdd`, `leadOpen`):

- Record name, phone, source, and what they asked for.
- Sources on the dealer form: Walk-in, didn't buy; Phone call; Instagram; Customer referral. The generator also injects a fifth label, Walk-in.
- List for the current month, newest first. Columns: Date, Name and phone, Came from, Asked for, Called.
- Filters: Not called (first view), Called, All, and source. No search box.
- Mark called adds one call for today when the row has none.
- Follow-up (outcome, lost reason, next gap, note) is on a modal the HTML opens from a lead card. The enquiry table itself has no Open control.
- Not buying sets the stage to Lost. Other outcomes set Contacted and a next date.
- The generator marks an open enquiry Lost after 30 days. KPIs ignore the row filters. A lower card counts sources. Another card is the seven-day snapshot.
- “Start a bill” sends the lead into billing.

Pipeline (`vPipeline`, `bizAdd`, `bizCall`):

- Stages: Lead, Contacted, Quote, Won, Lost.
- Add a business: name, type, contact, phone, vehicles, tyres a year, current supplier. First call date is today.
- Cards show those facts, last call, and next call. Drag or arrows move the stage. Lost clears the next date in the move helper. Won has no forward arrow.
- Open logs an outcome, a stage, a next-call gap, and a note. Won and Lost outcomes force the stage.
- Weekly call target defaults to 20. A bad entry is written back as 20.
- KPIs: calls this week against the target, calls due, open pipeline in tyres and rupees, won accounts with billed rupees. The rupee figures use a generated average tyre price and the generated ledger.
- Eight-week call chart and a snapshot. No search box.
- Enquiries and pipeline accounts are separate lists. There is no shared row.

### Simulation workflows in the HTML

Month by month (`simRun`): all maths in the browser. Levels are prefilled from the generated books. Bank defaults toward ₹6,00,000 and fixed expenses toward ₹1,90,000 when unset. Service charge per vehicle is hidden. Opening customer and supplier balances come from the generated books and are divided by 1.18. Eight hundred paths, seed `20261116`, swings, supplier delay, holding cost, and month-one credit adjustment. Results: sales, profit, lowest cash, shortfall chance, cash-flow chart, optional table.

Buy-ahead (`baCalc`, `baBest`): brand and sizes come from the generated catalogue. Pace is sales in 90 days divided by 3. A size with fewer than 3 sales is left out. Weeks use 4.333. Extra buy is capped at three months of pace. Saving and holding cost are ex-GST. Money needed adds 18% GST. The recommended week is the best net saving that leaves at least ₹1,00,000. A fall buys nothing and may show a credit claim from ₹500. Copy builds an order message. It does not create a purchase.

The two tools share only the cash and bank figures. They do not share swings, horizon, or sizes.

## 3. Architecture Verification

**PASS** for the three tiers that exist.

| Tier | What is in the repository |
| --- | --- |
| Frontend | React 19, TypeScript, Vite. Routes in `frontend/src/routes/index.tsx`. API client base `/api/v1` in `frontend/src/services/api.ts`. |
| Backend | FastAPI. Routers in `backend/app/api/v1/router.py`. Rules in `backend/app/services/`. CRM queries in `backend/app/repositories/crm.py`. |
| Database | PostgreSQL. CRM tables from Alembic revision `5b47c01cdf29`. Simulation does not use a table. |

Checked:

- Enquiry and pipeline screens call `frontend/src/services/crm.ts`, which calls the CRM routes. They do not keep a local list as the source of truth.
- Forecast calls `POST /api/v1/simulation/forecast`. Buy-ahead calls `POST /api/v1/simulation/buy-ahead`. The browser does not run the Monte Carlo or the buy-ahead quantity maths.
- Copy order is local text from the API response. That matches the specification. It is not a mock purchase.
- The HTML seed (Keane Tyres, Cochin City Cabs, ₹6,00,000 bank, ₹1,90,000 expenses) is not inserted as workshop data.
- One exception on the dashboard: the ask box shows the HTML’s example phrases (an MRF price, an Apollo scheme, a Bridgestone note). They are not saved. See section 8.

Dealer Setup remains a separate API (`/api/v1/setup`) and is not part of this CRM or Simulation score except as the optional expense hint on the forecast form.

## 4. CRM Enquiries – Feature-by-Feature Comparison

Files: `frontend/src/pages/CRM/EnquiriesPage.tsx`, `frontend/src/pages/CRM/EnquiryDialogs.tsx`, `frontend/src/services/crm.ts`, `backend/app/api/v1/endpoints/enquiries.py`, `backend/app/services/crm.py`, `backend/app/models/crm.py`. Tables: `enquiries`, `enquiry_calls`.

| Feature | Status | Evidence |
| --- | --- | --- |
| Separate from pipeline | PASS | Different tables and screens. Creating an enquiry does not create an account. API test `test_enquiry_writes_do_not_touch_crm_settings`. |
| Fields: name, mobile, source, asked for | PASS | Create dialog and `POST /enquiries`. Blank asked-for is stored empty and shown as “—”. |
| Four sources, not the demo fifth | PASS | Locked decision 4. Codes in `backend/app/models/crm.py`. |
| 10-digit mobile starting 6–9 | PASS | Dialog checks before send. API test rejects a short number and a bad prefix. HTML allows any 10-digit string. The stricter rule is the locked note. |
| List this month, newest first | PASS | API test `test_list_defaults_to_this_month_and_summary_ignores_row_filters`. Columns match the HTML: Date, Name, Came from, Asked for, Called. |
| Not called / Called / All, and source filter | PASS | On the page. Summary counts ignore them. Covered by the API test above. |
| Search | PASS against the locked note, extra vs HTML | The HTML has no search box. The page searches name, mobile, and asked-for, and sends `q` to the API. |
| Mark called, once | PASS | `POST /enquiries/{id}/mark-called`. API test checks the second call is not added. |
| Follow-up and call history | PASS at the API. PARTIAL in the browser | Name opens the dialog. Outcomes, lost reasons, next-call gaps, and notes match the locked note. API test covers Not buying and a later follow-up. No frontend test file, and this audit did not save a row in the workshop database. |
| Lost enquiry stays on the month list and refuses another follow-up | PASS at the API | Service returns “This enquiry is already closed.” |
| KPIs and the two lower cards | PASS at the API | Enquiries, Called with percent, Not called with the seven-day subtitle, source table, snapshot with a tie-break. |
| Show 15, then the rest | PASS by code review | The page slices to 15. Not covered by a frontend test. |
| Enquiry date | PARTIAL | The HTML and the form both use today. The API accepts a past date. The form does not offer one. |
| 30-day auto-lost | PASS as an intentional omission | HTML generator does this. Locked decision 9 says the product must not. |
| Start a bill, referrer, Instagram post | FAIL against the whole HTML. Out of the locked milestone | No billing module. The HTML add form does not ask for a referrer either. |
| Data after refresh | PASS at the API. NOT TESTED in the browser | API tests create a row and read it back on the isolated database. |

### Gap: enquiry screens have no frontend test, and the live browser flow was not repeated

- Reference HTML behaviour: save an enquiry, mark it called, open follow-up, and see the list change.
- Current application behaviour: the page calls the API. The API tests pass. There is no `enquiries` frontend test.
- Frontend: `frontend/src/pages/CRM/EnquiriesPage.tsx`, `frontend/src/pages/CRM/EnquiryDialogs.tsx`.
- Backend: `backend/app/api/v1/endpoints/enquiries.py`, `backend/app/services/crm.py`.
- Tables: `enquiries`, `enquiry_calls`.
- Missing verification: a browser pass that creates a row, refreshes, and sees it again.
- Corrective action: run that pass on a disposable row, or add a frontend test that mocks the service the way the pipeline tests do. Do not use a real customer.
- Priority: High for confidence. Not a known functional defect.

### Gap: “Start a bill” and the lead kanban

- Reference HTML behaviour: follow-up can start a bill. A lead board exists in helper code and is not rendered on the CRM tabs.
- Current application behaviour: no bill, no lead board. The follow-up opens from the name, which is what the locked note requires.
- Frontend: `EnquiryDialogs.tsx`.
- Backend: none for billing.
- Tables: none.
- Exact gap: billing is a later module.
- Corrective action: leave it until Billing is in scope.
- Priority: Low for this milestone. High only if the goal is the entire HTML file.

## 5. CRM Pipeline – Feature-by-Feature Comparison

Files: `frontend/src/pages/CRM/PipelinePage.tsx`, `PipelineBoard.tsx`, `PipelineDialogs.tsx`, `pipelineView.ts`, `backend/app/api/v1/endpoints/pipeline.py`, `backend/app/services/crm.py`. Tables: `pipeline_accounts`, `pipeline_calls`, `crm_settings`.

| Feature | Status | Evidence |
| --- | --- | --- |
| Five stages | PASS | Lead, Contacted, Quote, Won, Lost. Frontend test renders all five. |
| Create account | PASS | Name required. Blank contact shows “—”. Blank supplier becomes “Not known”. Next call is today. API test `test_create_requires_name_and_type_and_applies_defaults`. Frontend test adds a name-only account. |
| Six business types | PASS | Same labels as the HTML. |
| Mobile rule | PASS | Blank allowed. A filled value must be 10 digits starting 6–9. |
| Stage arrows and drag | PASS in component tests | Forward, back, drop on Lost, drag back to Lead. Lost clears the follow-up. Won has no forward move. |
| Edit details without a call | PASS | Frontend test checks the patch omits stage. API accepts a partial patch. The HTML dialog does not edit these fields. The locked note allows the correction. |
| Log a call | PASS | Outcomes include Won and Lost. Won forces Won. Lost forces Lost and clears the next date. History is newest first. API tests `test_won_forces_won_and_lost_clears_the_follow_up` and `test_calls_append_and_weekly_counts_update_immediately`. |
| Weekly target | PASS | Default 20 in the migration. Saves on blur when the value is an integer of at least 1. An empty or zero value does not reset the stored target to 20. The HTML would write 20. The locked note keeps the last valid target. |
| Calls this week / last week | PASS | Rolling seven days in Asia/Kolkata, not Monday–Sunday. Two calls on one account count as two. API test `test_week_windows_are_consecutive_and_use_kolkata_dates`. |
| Calls due, open tyres, won count, stuck stage, largest account | PASS | API test `test_summary_counts_due_overdue_open_tyres_and_ignores_search`. Won subtitle does not invent a billed amount. |
| Rupee open-pipeline and won billing | PASS as an intentional omission | HTML uses a generated average price and ledger. Locked decision 16 forbids inventing that price. |
| Search | PASS against the locked note | Filters cards only. KPIs stay. Frontend test covers this. The HTML board has no search box. |
| Four cards, then the rest | PASS | Frontend test. |
| Refresh | PASS at the API. PARTIAL in the browser | API tests read the row after the write. This audit did not click through the live board. |
| Enquiries stay independent | PASS | No shared id. A pipeline call does not create an enquiry. |

### Gap: pipeline rupees

- Reference HTML behaviour: open pipeline and won accounts show rupees from `pot * AVGT` and from generated bills.
- Current application behaviour: tyre counts and account counts only.
- Frontend: `PipelinePage.tsx`.
- Backend: `backend/app/services/crm.py` summary.
- Tables: `pipeline_accounts`. There is no invoice table.
- Exact gap: no price and no sales ledger, by decision 16.
- Corrective action: add rupees only after a real price and real bills exist.
- Priority: Low until Billing and Products exist. High if the board must show the HTML’s demo rupees now.

## 6. Month-by-Month Simulation – Feature-by-Feature Comparison

Files: `frontend/src/pages/Simulation/SimulationPage.tsx`, `forecastForm.ts`, `CashFlowChart.tsx`, `frontend/src/services/simulation.ts`, `backend/app/services/simulation.py`, `backend/app/api/v1/endpoints/simulation.py`. No simulation table.

| Feature | Status | Evidence |
| --- | --- | --- |
| Inputs | PASS against the locked note | Tyres sold and bought, vehicles, stock, selling price, purchase cost, margin, service charge, swings, cash, bank, fixed expenses, customer balance, credit outstanding, supplier balance, supplier days, holding cost, horizon 1/3/6/12. |
| Blank start, no HTML defaults | PASS | Frontend test does not call the API while a figure is missing. A typed zero is sent as zero. API test `test_forecast_fields_have_no_server_default`. |
| Service charge visible | PASS | The HTML hides it. The locked note requires it. |
| No divide by 1.18 | PASS | Dealer amounts are used as entered. API zero-swing fixture: customer 100000 and credit 50000 produce money in 582000, which is sales 532000 plus 50000. |
| Formulas | PASS for the published fixtures | Seed `20261116`, 800 paths, margin clamp −20 to 60 inside a path, supplier delay in thirtieths of a month, holding cost `stock value × percent / 100 / 12`, month-one credit only. Live API on 15 Dec 2026 returned sales 532000, profit −26000, money in 582000, paid to suppliers 410000, closing cash 414000, month name Dec 26. That matches `test_zero_swing_matches_the_exact_rupees`. |
| Swing defaults | PASS | 12, 10, 15, 10, 4, 3, and 1.5. Reset restores them. Frontend test. |
| Results | PASS in component tests with a mocked response | Four figures, chart (money in, paid to suppliers, fixed expenses, cash at month end), table, total row without a cash total. |
| Recalculation | PASS by code review and component test | A valid draft posts again. An invalid margin does not post. |
| Edge cases | PASS at the API | Empty body rejected. Margin outside −20 to 60 rejected. Zero cash is not a shortfall. Flat season when no index is sent. Supplier-day and holding-cost bounds. |
| HTML prefill, “Yours” column, ₹6,00,000 bank, ₹1,90,000 expenses | PASS as an intentional omission | Locked decisions 1, 4, and 5. |
| Expense hint from Dealer Setup | PASS | Shown only when every required setup amount exists. The dealer must choose “Use this total”. The forecast API does not read Setup. |
| Live browser typing through to the chart | NOT TESTED | Component tests mock the service. The live API was checked with curl, not by typing in the page. |

### Gap: forecast is not driven from generated books

- Reference HTML behaviour: levels, season, and opening balances come from the generated dealer.
- Current application behaviour: the dealer types every level. Season is flat until a client sends twelve indexes. The API can accept a season. The page does not send one.
- Frontend: `forecastForm.ts`.
- Backend: `backend/app/services/simulation.py`.
- Tables: none.
- Exact gap: no sales history to build a season. The page states that.
- Corrective action: keep the flat season until Analytics has a real sales history.
- Priority: Low for this milestone. Medium once sales exist.

## 7. Buy-Ahead Simulation – Feature-by-Feature Comparison

Files: `frontend/src/pages/Simulation/BuyAheadPanel.tsx`, `buyAheadForm.ts`, `frontend/src/services/buyAhead.ts`, `backend/app/services/buy_ahead.py`, `backend/app/api/v1/endpoints/buy_ahead.py`. No table.

| Feature | Status | Evidence |
| --- | --- | --- |
| Inputs | PASS against the locked note | Brand text, price-change percent, date, holding cost per month, cash, bank, and size rows (size, pattern, sold in 90 days, stock, purchase cost). |
| No catalogue | PASS | Empty sizes return the no-order message. A row with fewer than 3 sales is excluded. |
| Pace and 4.333 | PASS | `sold_90 / 3`. Weeks of stock and the buy cap use 4.333. Three-month cap is `pace * 3`. |
| Rise maths | PASS | Live API: week 13, quantity 30, saving 12000, holding 3600, net 8400, money needed 141600 (GST 18%), cash left 358400, one size excluded. Matches `test_week_13_fixture_matches_the_published_figures`. |
| Cash floor and ₹1 tie-break | PASS | API test recommends week 9 when cash cannot fund week 13, and week 0 when opening cash is already under the floor. |
| Fall and zero | PASS | A 5% fall returns credit and no buy. Credit under ₹500 is returned but not claimable. Zero percent buys nothing and claims nothing. |
| Copy order | PASS in the component test | Clipboard text lists brand, size, pattern, quantity, and “deliver before” the date. No purchase API is called. |
| One-way cash prefill | PASS | Cash and bank copy from the month-by-month draft until the buy-ahead fields are edited. The forecast does not read buy-ahead. |
| HTML brand menu, upcoming-change chips, scheme bonus | FAIL against the HTML. Out of the locked note | No product catalogue and no schemes. |
| Date rule | PASS | The date must be after the workshop day in Asia/Kolkata. The API rejects the anchor day and a past day. |
| Boundary rounding | PASS | Half quantities round the way the HTML `Math.round` does. Quantity uses unrounded expected stock. Display weeks use the rounded stock. |

### Gap: no generated sizes

- Reference HTML behaviour: every stocked size of the chosen brand is calculated from `SOLD90` and `STK`.
- Current application behaviour: the dealer types each size.
- Frontend: `BuyAheadPanel.tsx`.
- Backend: `buy_ahead.py` reads only the request.
- Tables: none.
- Exact gap: stock and 90-day sales are not in the database.
- Corrective action: keep typed rows until stock and sales exist. Do not load the sample workbook.
- Priority: Low until Inward and Billing exist.

## 8. Visual/UI Comparison

Compared with the HTML shell and with the CRM note’s visual section. A browser check of the running app on 15 Dec 2026 looked at the dashboard, CRM, Simulation, and Settings, on a wide window and a 390px window. That check was before this audit file. This audit did not restyle anything.

| Item | Status | What differs |
| --- | --- | --- |
| Sidebar width and black rail | PASS | 244px, `#050506`, orange glow at the lower left, orange active item. |
| Logo | PASS | Same tyre-and-flame image, “Reimagining Tyre Retailing”, “by Bayes Compass”. |
| Menu labels and icons | PASS | Same ten items. Six of them open a “not in this build” card. |
| Fonts | PASS | Figtree and Poppins are loaded. |
| Work surface | PARTIAL | HTML default and the CRM note use `#f1f2f8` and white cards. `f7a8675` locks the dark tokens (`#12131f` page, `#1c1e2e` cards) for every screen, including CRM and Simulation. The HTML dark look appears only when the browser asks for dark. |
| Cards, radius, shadow | PARTIAL | Radius 14px remains. Card colour is the dark surface, not white. |
| Dashboard | PARTIAL | Ask box, greeting, and setup bar match the dark screenshot. KPI tiles, reminders, and scheme table are absent. The ask chips are the HTML example sentences. Go does not answer them. |
| Corner identity | PARTIAL | HTML shows the dealer short name and the signed-in person. The app shows “BN / Black'N'Round / Workshop”. There is no login, by decision. |
| CRM tabs | PARTIAL | They are pills. The HTML subtabs are pills too. Active CRM tab is a dark chip, not the orange fill the CRM note first described. |
| Enquiry and pipeline controls | PASS for presence | Table, filters, board, dialogs, and simulation tabs are still on the page after `f7a8675`. |
| Simulation form | PARTIAL | Fields and tabs remain. Cards sit on the dark surface. |
| Settings contrast | PARTIAL | Step chips and “Skip for now” were readable on the later check. “Mark complete” is white on `#f26a1b`, about 3:1. The HTML primary button is the same orange. |
| Mobile | PARTIAL | The rail becomes a horizontal scroller, as in the HTML. The ask placeholder truncates. The logo’s black box is blended out. |
| Empty, loading, error | PASS by code and component tests | “Nothing here.”, “Drop a card here”, “Loading CRM…”, and “Try again” exist. Forecast and buy-ahead show API errors. |

### Gap: dark work surface on CRM and Simulation

- Reference HTML behaviour: light work surface unless the system asks for dark. CRM note, visual style: `#f1f2f8` and white cards.
- Current application behaviour: `frontend/src/index.css` sets the dark tokens on `:root` and remaps `.bg-white` to the dark surface.
- Frontend: `index.css`, `AppLayout.tsx`.
- Backend: none.
- Tables: none.
- Exact difference: CRM and Simulation no longer use the light card system the milestone specified.
- Corrective action: decide whether the locked look is the light CRM note or the dark screenshot. Apply that choice to the work surface without removing the logo or the rail.
- Priority: High if the light specification still stands. Medium if the dark screenshot is now the target.

### Gap: dashboard example phrases

- Reference HTML behaviour: the chips are sample prompts for the in-page assistant, which parses them against generated books.
- Current application behaviour: the same sentences are visible. Nothing is saved. The assistant is not implemented.
- Frontend: `frontend/src/pages/OverviewPage.tsx`.
- Backend: none.
- Tables: none.
- Exact gap: the phrases read as workshop facts (a price change, a scheme, a visit) even though they are not stored.
- Corrective action: remove them, or label them as examples and keep Go from implying a result, until an assistant is in scope.
- Priority: Medium.

`f7a8675` did not remove the CRM routes, the Enquiries and Pipeline tabs, the forecast form, the buy-ahead tab, or their API calls. That was confirmed by reading the current page files, not only the commit message.

## 9. Backend API Verification

All of these are mounted under `/api/v1`.

| Method and path | Role | Status |
| --- | --- | --- |
| `GET /enquiries` | Month list, filters, summary | PASS |
| `POST /enquiries` | Create | PASS |
| `POST /enquiries/{id}/mark-called` | One call if none | PASS |
| `POST /enquiries/{id}/calls` | Follow-up | PASS |
| `GET /pipeline` | Board, summary, eight weeks | PASS |
| `POST /pipeline/accounts` | Create | PASS |
| `PATCH /pipeline/accounts/{id}` | Stage or details | PASS |
| `POST /pipeline/accounts/{id}/calls` | Call | PASS |
| `PATCH /pipeline/settings` | Weekly target | PASS |
| `POST /simulation/forecast` | Month-by-month | PASS |
| `POST /simulation/buy-ahead` | Buy-ahead | PASS |
| `GET /health` | API and database | PASS |
| `GET/PATCH/POST/DELETE /setup/...` | Expense template | Present. Not part of CRM or Simulation completeness. |

No second forecast or CRM router was found. Forecast and buy-ahead handlers do not open a database session. Tests assert that.

Validation: Pydantic and service checks return 422 for bad CRM and Simulation bodies. Unknown ids return 404. A missing `crm_settings` row returns 503. A state-changing request with `Sec-Fetch-Site` other than `same-origin` or `none` is refused.

Pipeline search on the server (`q`) exists and is unused. The page filters the loaded list. That is harmless. Enquiry search does use the server.

There is no delete API. The HTML has no delete control. The locked note leaves delete out.

### HTML behaviour with no API

Billing, service jobs, complaints, price lists, schemes, suppliers, stock receipts, analytics, GST summaries, Tally export, business details, stores, and staff. Priority for those is outside this milestone. They are High only for a full-product claim.

## 10. Database Verification

| Table | Status | Notes |
| --- | --- | --- |
| `enquiries` | PASS | Name, mobile, source, requirement, status, lost reason, next follow-up, dates. |
| `enquiry_calls` | PASS | Cascades with the enquiry. Outcome, note, follow-up. |
| `pipeline_accounts` | PASS | Stage check includes lost. A lost row cannot keep a follow-up. Schema test covers that. |
| `pipeline_calls` | PASS | Cascades with the account. |
| `crm_settings` | PASS | One row, weekly target 20. A second row is rejected. |
| `dealer_setups`, `onboarding_steps`, `recurring_expenses` | PASS | Unchanged by CRM. Forecast does not write them. |
| Simulation tables | PASS as absence | None were added. |

Pytest points `DATABASE_URL` at a database whose name ends in `_test` and refuses to run if that is the application database. The suite reported 151 passed. This audit did not print or edit workshop CRM rows.

Transactions: each CRM write commits through the request session. A failed validation test asserts that nothing was inserted.

## 11. Automated Test Results

Run on 15 Dec 2026. No test file was edited.

| Suite | Result |
| --- | --- |
| Backend `pytest` | 151 passed, 1 deprecation warning from Starlette’s test client. Isolated database. |
| Frontend `vitest` | 38 passed across 3 files. |

Backend coverage that was actually run:

- Enquiries: create, validation, duplicate mobiles, month filter, percent rounding, mark called, follow-up, lost, unknown id, cross-site refusal.
- Pipeline: empty board, create, stage moves, target, summary, calls, week windows, stuck stage, cross-site refusal.
- Schema: one settings row, lost enquiry needs a reason, lost account cannot keep a follow-up.
- Forecast: zero-swing exact rupees, seeded paths, shortfall, season, bounds, no database session.
- Buy-ahead: week 13 fixture, cash floor, fall, zero change, rounding, empty sizes, no database session.
- Health: live database, suite is not on the application database, Alembic head.

Frontend coverage:

- Pipeline board, dialogs, drag, target, and error retry. The service is mocked.
- Forecast form: blank start, zeros, setup hint, chart from a mocked response, API error.
- Buy-ahead: blank start, rise, fall, zero, copy, one-way cash prefill. The service is mocked.

Not covered by a frontend test:

- `EnquiriesPage.tsx` and `EnquiryDialogs.tsx`.
- A real browser posting to the live API. The live API was checked with two stateless fixture requests only.

Passing these tests does not by itself prove the enquiry screen, the pipeline drag, and the forecast chart work together in the browser. The pipeline and simulation component tests plus the API tests make those two areas strong. Enquiries are strong at the API and unverified as a page.

## 12. Manual Testing Required

Do these on a disposable name, not a real customer. Refresh after each save.

1. Enquiries: create, see it after refresh, mark called, open the name, save a follow-up, save “Not buying”, confirm the closed row cannot take another follow-up.
2. Pipeline: add a business, drag it to Quote and then Lost, drag it back, log a call, change the weekly target, refresh, and confirm the target and the call count.
3. Forecast: type the zero-swing fixture and confirm the page shows sales ₹5,32,000, profit −₹26,000, and closing cash ₹4,14,000 for Dec 26. The API already returns those numbers.
4. Buy-ahead: type the week-13 fixture and confirm quantity 30, net saving ₹8,400, and that copy does not create a purchase.
5. After `f7a8675`: confirm CRM and Simulation text is readable on the dark cards at desktop and at 390px, including the enquiry “Mark called” button and the pipeline dialog.

Items 3 and 4 can be checked against the numbers already returned by the live API. Items 1, 2, and 5 were not clicked in this audit.

## 13. Missing or Incomplete Functionality

| Gap | Status | Priority |
| --- | --- | --- |
| Billing, complaints, products, inward, analytics, accounts, GST | FAIL against the whole HTML | Out of this milestone |
| Business details, stores, suppliers, staff | FAIL | Next settings work, not this audit’s fix list |
| Dashboard KPIs, reminders, schemes | FAIL | Needs sales, stock, and schemes |
| Ask assistant | FAIL | Explicitly out of scope |
| Enquiry page browser proof | NOT TESTED | High |
| Light versus dark work surface | PARTIAL | High if the CRM note still governs colour |
| Dashboard example phrases | PARTIAL | Medium |
| Pipeline and forecast rupees from a ledger | FAIL against HTML, intentional | Low until the ledger exists |
| Buy-ahead catalogue and scheme bonus | FAIL against HTML, intentional | Low until products exist |
| Enquiry backdating in the form | PARTIAL | Low |
| Server-side pipeline search unused | Not a defect | Low |

## 14. Bugs and Regression Risks

No calculation defect was found in the fixtures that were rechecked. No CRM API test failed.

| Risk | Why it matters | Priority |
| --- | --- | --- |
| Dark remapping of `.bg-white` and stone colours | CRM and Simulation were built for white cards. A later utility can become unreadable without a test noticing, because tests do not assert colour. | High for visual quality |
| “Mark complete” white on orange at about 3:1 | Readable, below the usual 4.5:1 guide. Same orange as the HTML primary button. | Low |
| Dashboard chips | Can be read as real prices and visits. | Medium |
| Enquiry UI without a component test | A broken dialog would not fail `vitest`. | High |
| Forecast and buy-ahead auto-post on each valid edit | Correct, but a slow API would refetch often. Not observed as a failure. | Low |
| Pipeline `q` unused | Two search implementations could drift. The page filter is the one the tests cover. | Low |

`f7a8675` is not a functional regression of CRM or Simulation on the evidence of the current source and the still-passing tests. It is a visual change that conflicts with the written light-surface rule.

## 15. Final Readiness Assessment

| Question | Assessment |
| --- | --- |
| Is the whole HTML application complete? | No. |
| Are Enquiries and Pipeline complete against the locked CRM note? | Functionally yes, with the enquiry screen still needing a browser pass. |
| Are both Simulation tools complete against the locked Simulation note? | The engines match the published fixtures, including on the running API. The page behaviour is covered by component tests with a mocked service, not by a typed browser run. |
| Do they match the HTML pixel for pixel and feature for feature? | No. Demo prefill, rupee pipeline values, billing hand-off, and the light work surface differ. Several of those differences are written decisions. The dark shell is a later visual change. |
| Ready to call CRM and Simulation complete? | Not yet. They are ready for an acceptance pass, not for a claim that nothing differs from the HTML. |

Do not start Billing or the other empty modules, and do not change formulas, until that acceptance pass and the light-versus-dark choice are decided.

## PostgreSQL Database Integrity and Persistence Audit

Date: 15 December 2026. This section was added without changing application code, schema, or data. Queries ran against the isolated database `black_n_round_test`. The workshop database was not queried, updated, or truncated. A write check inserted, updated, and deleted rows inside a transaction and then rolled it back. Row counts after that transaction matched the counts before it. No password or connection string is recorded here.

`alembic check` against that database reported no model drift. The applied revision is `5b47c01cdf29`, which is the head of the chain `0001_baseline` → `8cb97b2651f5` → `5b47c01cdf29`.

### 1. Tables

Eight application tables, plus Alembic’s `alembic_version`. Every primary key is an integer sequence. There is no SQLite file and no second database engine. `backend/app/core/config.py` requires `DATABASE_URL`. `backend/app/db/session.py` creates one PostgreSQL engine.

| Table | Purpose | Module | Rows found in the test database |
| --- | --- | --- | --- |
| `dealer_setups` | One workshop setup row. Status `in_progress` or `completed`. | Dealer Setup | 1, status `in_progress`, not completed |
| `onboarding_steps` | Steps the dealer can skip, resume, or complete | Dealer Setup | 2, both `pending`: `recurring_expenses`, `review` |
| `recurring_expenses` | Monthly expense templates. Not posted payments | Dealer Setup | 5 seeded templates. Every `amount` is still null |
| `crm_settings` | One weekly call target for the workshop | CRM | 1, target 20 |
| `enquiries` | Inbound enquiries. Not customers | CRM Enquiries | 0 |
| `enquiry_calls` | One row per mark-called or follow-up | CRM Enquiries | 0 |
| `pipeline_accounts` | Outbound businesses. Not enquiries | CRM Pipeline | 1, stage `lead`, type `taxi_operator`, follow-up date set, no call rows. Left by an earlier test. Not deleted in this audit |
| `pipeline_calls` | One row per pipeline call | CRM Pipeline | 0 |

No simulation table exists. That matches decision 12 in `docs/simulation-functional-specification.md`.

### 2. Relationships

| From | To | Rule |
| --- | --- | --- |
| `onboarding_steps.dealer_setup_id` | `dealer_setups.id` | `ON DELETE CASCADE`. Unique `(dealer_setup_id, step_key)` |
| `recurring_expenses.dealer_setup_id` | `dealer_setups.id` | `ON DELETE CASCADE`. `code` unique when present |
| `enquiry_calls.enquiry_id` | `enquiries.id` | `ON DELETE CASCADE` |
| `pipeline_calls.pipeline_account_id` | `pipeline_accounts.id` | `ON DELETE CASCADE` |

Enquiries and pipeline accounts have no foreign key to each other, and neither points at dealer setup. That is the intended split.

Orphan checks on the test database all returned 0: calls without a parent, steps or expenses without a setup, a lost enquiry without a reason, an open enquiry with a lost reason, a lost enquiry or lost account that still has a follow-up, a negative amount, and a due day outside 1–31. No duplicate step keys. One settings row. One setup row.

### 3. What writes, and what reads

| Workflow | Writes | Reads | Status |
| --- | --- | --- | --- |
| New enquiry | `POST /api/v1/enquiries` inserts `enquiries`. Commit is in `get_db` after the service flushes | `GET /api/v1/enquiries` | PASS. The API suite inserts and reads back. A rolled-back SQL insert also succeeded |
| Change name, mobile, source, or what they asked for | No route | — | Not a missing save. The CRM note forbids editing those fields after save. A mistake is a new enquiry |
| Mark called | Inserts `enquiry_calls` with outcome `called`. Does not add a second row | List shows the first call date | PASS in the API suite |
| Follow-up | Inserts `enquiry_calls`. Updates `enquiries.status`, `lost_reason`, and `next_follow_up` on that same id | Follow-up dialog reads the enquiry payload | PASS. SQL updated one enquiry to `lost` / `not_now` and joined its call, then rolled back |
| New pipeline account | Inserts `pipeline_accounts` at stage `lead` with next follow-up today | `GET /api/v1/pipeline` | PASS in the API suite |
| Stage change and account edit | `PATCH` updates that account row, including clearing follow-up on Lost | Board reloads from the API | PASS. SQL moved one account to `quote` with a follow-up seven days ahead, then rolled back |
| Pipeline call | Inserts `pipeline_calls` and updates stage and next follow-up on the account | History is returned with the account | PASS in the API suite. SQL inserted a call and read it back before rollback |
| Weekly target and weekly counts | Target updates `crm_settings`. Counts are not stored. They are counted from `pipeline_calls.call_date` | Pipeline page | PASS. The target row is 20. Counts cannot drift from a separate counter |
| Expense add, edit, delete | Insert, update, or delete `recurring_expenses`. System rows cannot be deleted | `GET /api/v1/setup` | PASS. SQL inserted amount 1234.50, due day 12, method `cash`, updated it to 2000 / day 20 / `upi`, deleted it, and rolled back. The API suite covers the same rules |
| Skip, resume, complete | Updates `onboarding_steps.status` and `dealer_setups.status` | Setup layout and review page call `fetchSetup` | PASS in the API suite. The test database is still the untouched seed, so a browser review of typed amounts was not repeated here |
| Month-by-month and buy-ahead | Nothing | Nothing from PostgreSQL, except the optional expense total from `recurring_expenses` when the dealer chooses it | PASS. The specification says not to store the calculation |

`get_db` commits when the request finishes and rolls back when it raises. Check constraints are active: a source of `walk_in` was rejected, and a Lost account with a follow-up date was rejected. Both errors were `CheckViolation`. The transaction was rolled back.

### 4. Data that is not in PostgreSQL

| Data | Where it lives | Why |
| --- | --- | --- |
| Forecast inputs and the 800-path result | Request body and response only | The specification says not to store scenarios |
| Buy-ahead inputs, the recommended week, and the copy text | Request, response, and the clipboard | Same rule. Copy does not create a purchase |
| Typed CRM and setup form values before Save | React state | They are written on save |
| Enquiry search text, pipeline search text, “show all”, the selected buy-ahead week | React state | Display state, not a business record |
| Dashboard example phrases | Hardcoded in `OverviewPage.tsx` | Not workshop data. Called out in section 8 |
| Vitest stand-ins | Test files only | They are not used by the running app |

No `localStorage`, `sessionStorage`, or `indexedDB` usage was found under `frontend/src`. No in-memory Python list is the source of CRM or setup records. Services add SQLAlchemy objects and flush them.

### 5. What should persist, and does

The locked notes require these to persist: enquiries, enquiry calls, pipeline accounts, pipeline calls, the weekly target, the setup row, steps, and expense templates. Each has a table, and the write path above commits it.

They do not require a saved simulation, a customer master, or a bill. Those tables are absent on purpose.

Enquiry identity is not updated in place. That is the CRM note, not a failed update.

### 6. Constraints and gaps

| Item | Status | Priority |
| --- | --- | --- |
| Models match the live test schema | PASS. `alembic check` found nothing to generate | — |
| Foreign keys, cascades, and checks | PASS. Parent delete removed the enquiry call inside the rolled-back transaction | — |
| Duplicate mobiles | Allowed, by the CRM note. The mobile index is not unique | — |
| Null amounts on the five templates | Expected until the dealer types an amount. The column is nullable for that reason | — |
| `updated_at` | The database default is `now()` on insert. Later changes set the column in the service. There is no database trigger | Low. A future raw update could forget it. The API paths set it |
| Concurrent edits | NOT TESTED. There is no version column. Two overlapping saves would keep the last commit | Low for one workshop user |
| Rows created from the browser in the workshop database | NOT TESTED. This pass did not read that database | High only as a remaining manual check. The API and SQL proofs are on the test database |
| Restart | PASS for storage. Rows live in PostgreSQL, not in the API process. This pass did not stop and start the servers | — |
| Ready for later modules | PASS as a base. New modules can add tables through Alembic without rewriting these eight. The setup and CRM settings rows are singletons (`singleton_key` must be true), so the schema is one workshop, not many | — |

### 7. Answers

1. PostgreSQL is the only database. The engine is created from `DATABASE_URL`. There is no SQLite fallback.
2. CRM records that the application saves are stored in PostgreSQL. The test database currently has no enquiry rows and one pipeline account. The workshop database was not inspected.
3. Call history is a child table, not a field packed into the parent. Follow-up date and status are columns on the parent and are updated with the call. The relationship is a cascading foreign key. The rolled-back check confirmed the join and the cascade.
4. Dealer setup and the expense templates are in PostgreSQL. Add, edit, and delete of a custom expense were confirmed in SQL and then undone. Amounts in the test database are still null because that database holds the migration seed, not a completed workshop entry.
5. Simulation inputs and results are not stored. The specification says not to store them. The only setup figure the forecast can show is the expense total the dealer chooses to copy into the form.
6. No CRM, setup, or required simulation record is kept only in the browser or in process memory. Unsaved form text and the simulation response are temporary, which is what the specification asks for.
7. The relationships and checks match the models. `alembic check` reported no drift. Orphan and constraint queries returned no bad rows.
8. Saved rows remain after the API process is restarted, because they are committed in PostgreSQL. This audit did not bounce the processes.
9. The schema is a sound base for later modules. It is one workshop, with no customer, stock, or bill tables yet. Those should be new migrations, not columns stuffed into these tables.

No fix was applied.
