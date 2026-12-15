# Architecture

## Architecture overview

HTTP handlers do not contain business rules or queries, and the browser bundle does not contain demonstration rows.

## How the three tiers communicate

```text
Browser
    |  /api proxied in development
    v
API
    |  DATABASE_URL
    v
Database
```

A `VITE_` value is compiled into the browser bundle and must not be a secret. A state-changing request that sends `Sec-Fetch-Site` with a value other than `same-origin` or `none` is refused.

## Repository layout

The repository root is the application root.

| Path | Purpose |
| --- | --- |
| `frontend/src/components` | Shared status and empty-state presentation. |
| `frontend/src/layouts` | Shell and primary navigation. |
| `frontend/src/pages/Setup` | Setup pages. |
| `frontend/src/pages/CRM` | CRM pages. |
| `frontend/src/pages/Simulation` | Simulation page. |
| `frontend/src/services` | Axios client and API functions. |
| `frontend/src/hooks` | React state for API calls. |
| `frontend/src/types` | API payload types. |
| `frontend/src/utils` | API error text and money formatting. |
| `frontend/src/routes` | React Router table. |
| `backend/app/api/v1` | Versioned HTTP routes. |
| `backend/app/core` | Environment settings. |
| `backend/app/db` | Engine, session, and declarative base. |
| `backend/app/models` | SQLAlchemy models. |
| `backend/app/schemas` | Pydantic request and response models. |
| `backend/app/services` | Business rules. |
| `backend/app/repositories` | Database queries. |
| `backend/app/utils` | Asia/Kolkata workshop date. |
| `backend/alembic` | Schema revisions, and the only migration path. |
| `database/seed` | Reserved for future import runners. Empty. |
| `database/migrations` | Not used for schema changes. |
| `imports/reference` | HTML application, customer workbook, and both stock files. |
| `imports/customers` | Reserved, gitignored location for a future customer load. |
| `imports/inventory` | Reserved, gitignored location for a future stock load. |
| `docs` | Project documents. |

## Dealer Setup implementation

One workshop row is stored in `dealer_setups`. Progress rows are stored in `onboarding_steps`. A step is `pending`, `skipped`, or `completed`. Skip leaves the step on the list and does not require amounts. Resume returns a step to `pending`. The workshop row is `completed` only when every step is `completed`.

The steps in use are `recurring_expenses` and `review`. `recurring_expenses` is a template, not a posted transaction. `review` reads that template back. Another step can be added as a row. Completing `recurring_expenses` requires an amount on every active row.

Seeded template rows:

| Code | Name | Due day | Method | Optional |
| --- | --- | --- | --- | --- |
| rent | Rent | 5 | bank | no |
| salaries | Salaries | 1 | bank | no |
| electricity | Electricity | 10 | bank | no |
| internet_phone | Internet and phone | 15 | upi | no |
| loan_emi | Loan EMI | 7 | bank | yes |

Amounts start empty. Currency is INR. Due day is 1–31, and a shorter month uses its last day. Payment methods are `bank`, `upi`, `cash`, and `other`. The seeded rows use bank or UPI. A default row cannot be deleted, and a required default cannot be switched off. Loan EMI can be switched off. A custom row can be added or removed. `code` still identifies a default after its name changes.

Routes under `/api/v1/setup`:

- `GET /setup`
- `PATCH /setup/expenses/{id}`
- `POST /setup/expenses`
- `DELETE /setup/expenses/{id}`
- `POST /setup/steps/{step_key}/skip`
- `POST /setup/steps/{step_key}/resume`
- `POST /setup/steps/{step_key}/complete`

## Database migration status

`0001_baseline` creates no tables. `8cb97b2651f5` creates the dealer-setup tables. `5b47c01cdf29` creates the CRM tables and inserts the settings row.

Used by an API and a screen:

- `dealer_setups`
- `onboarding_steps`
- `recurring_expenses`
- `enquiries`
- `enquiry_calls`
- `crm_settings`, weekly call target 20
- `pipeline_accounts`
- `pipeline_calls`

Not created:

- `monthly_expense_entries`, which would later hold one generated row per expense template per month
- customer, vehicle, product, and stock tables
- simulation tables

## CRM Enquiries implementation

These routes are registered:

- `GET /api/v1/enquiries`
- `POST /api/v1/enquiries`
- `POST /api/v1/enquiries/{id}/mark-called`
- `POST /api/v1/enquiries/{id}/calls`

An enquiry has a name, mobile, source, requirement, status, and follow-up date, and it is not linked to a customer. Each Mark called action and each follow-up is an `enquiry_calls` row. The API returns those rows oldest first. Dates use Asia/Kolkata.

The page lists the current workshop month, with three KPI cards, four source counts, and a snapshot. Called, source, and search change the table only. A lost enquiry stays in the month list, and a further call on it is refused. Field rules are in `docs/crm-functional-specification.md`.

## CRM Pipeline implementation

These routes are registered:

- `GET /api/v1/pipeline`
- `POST /api/v1/pipeline/accounts`
- `PATCH /api/v1/pipeline/accounts/{id}`
- `POST /api/v1/pipeline/accounts/{id}/calls`
- `PATCH /api/v1/pipeline/settings`

The Pipeline page is a five-column board. It shows the weekly call target, four KPI tiles, an eight-week chart, and a snapshot. Search changes the cards only. A Won card shows the account and its calls, and it does not claim that an order was placed. Field rules are in `docs/crm-functional-specification.md`.

## Simulation forecast

`POST /api/v1/simulation/forecast` runs the month-by-month draw. The handler has no database session. It does not read Dealer Setup, CRM, or any sample workbook. The request supplies every expected level, swing, balance, and cash figure. An omitted season is flat and the response labels it `flat`. Rules and fixtures are in `docs/simulation-functional-specification.md`. The Simulation page posts the figures on screen to that endpoint. Expected levels, balances, cash, and fixed expenses start blank. A Dealer Setup total is offered only as a suggestion. Pandas and NumPy are installed and are not imported.

`POST /api/v1/simulation/buy-ahead` runs the price-change calculation. The handler has no database session. It does not read a catalogue, Dealer Setup, CRM, stock, or the books. The request supplies the brand, the price change, the date, the monthly holding cost, cash in hand, the bank balance, and any size rows. No size rows returns the explanation that an order quantity cannot be calculated. A row that sold fewer than 3 tyres in 90 days is counted and left out. Week 0 buys nothing and is the recommendation when no week leaves at least ₹1,00,000. A requested week is calculated even when its cash left is below that floor. Each kept size reports unrounded expected stock for the money calculation, plus display-only weeks of stock now and weeks covered after the change. The Simulation page posts this tab to that endpoint. Cash and bank typed on the month-by-month tab appear here only while those boxes are still empty. The page does not calculate the order, and copying the suggested message does not create a purchase.

## Reference data and import constraints

A later customer load keeps every source row, including duplicates, and must not create enquiry or pipeline rows. A later stock load uses one stock file and runs once.

## Visual identity and remaining work

The shell uses the HTML rail `#050506`, the work surface `#f1f2f8`, Figtree for text, and Poppins for the wordmark, page titles, and KPI figures. CRM pages use the HTML surface and pill colours. Setup primary buttons stay near-black. Inputs are plain Tailwind fields, and no component library is installed.
