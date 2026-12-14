# Architecture

The application has three tiers. The browser is React on Vite. The API is FastAPI. PostgreSQL stores the data.

Dealer Setup and CRM Enquiries are implemented. Pipeline tables are migrated. The pipeline API and workflow are not. Simulation has been inspected in the original HTML and is not implemented. The Pipeline and Simulation routes are empty shells.

## How the processes fit

```text
Browser (Vite, port 4178)
    |  /api/v1/...  proxied in development
    v
FastAPI (port 8091)
    |  DATABASE_URL
    v
PostgreSQL
```

The browser never receives the database URL. `VITE_` variables are inlined into the JavaScript bundle, so they must not hold secrets. The default API base path is the relative `/api/v1`.

Business rules live in `backend/app/services`. Routes stay thin. Repositories own queries. Pages call the API through Axios. A state-changing request that sends `Sec-Fetch-Site` with a value other than `same-origin` or `none` is refused. The application does not hardcode demonstration rows.

Alembic, under `backend/alembic`, is the only schema path. `database/migrations` is not used for schema changes.

## Repository layout

The repository root is the application root. There is no extra `black-n-round/` directory inside it.

| Path | Purpose |
| --- | --- |
| `frontend/src/components` | Shared presentation pieces. Status and empty-state only. |
| `frontend/src/layouts` | The application shell and primary navigation. |
| `frontend/src/pages/Setup` | Dealer onboarding: progress, monthly expenses, and review. |
| `frontend/src/pages/CRM` | Enquiries screen. The Pipeline route is an empty shell. |
| `frontend/src/pages/Simulation` | Empty shell. |
| `frontend/src/services` | Axios client and API functions. |
| `frontend/src/hooks` | React state for those API calls. |
| `frontend/src/types` | Types for API payloads. |
| `frontend/src/utils` | Shared helpers, including API error text and money formatting. |
| `frontend/src/routes` | React Router table. |
| `backend/app/api/v1` | Versioned HTTP routes: health, dealer setup, and enquiries. |
| `backend/app/core` | Settings loaded from the environment. |
| `backend/app/db` | Engine, session, and the declarative base. |
| `backend/app/models` | SQLAlchemy models for dealer setup and CRM. |
| `backend/app/schemas` | Pydantic models for requests and responses. |
| `backend/app/services` | Business rules. |
| `backend/app/repositories` | Queries for those rules. |
| `backend/app/utils` | Shared helpers, including the Asia/Kolkata workshop date. |
| `backend/alembic` | The only schema migration path. |
| `database/seed` | Future import runners. No seed data yet. |
| `database/migrations` | Pointer only. Schema changes go through Alembic. |
| `imports/reference` | Unchanged inspection copies of the HTML application, the customer workbook, and both stock files. |
| `imports/customers` | Future home of the customer and vehicle extract. Gitignored. |
| `imports/inventory` | Future home of one stock extract, CSV or XLSX. Gitignored. |
| `docs` | This architecture note, the CRM functional specification, and the reference-file inspection. |

Alembic revisions live beside the models because they import them. A second SQL migration folder would drift. `database/` remains the place for seed runners and operational notes.

Pandas and NumPy are installed for later simulation work. No application module imports them yet.

Forms use the same plain Tailwind inputs as Dealer Setup. No component library is installed.

## Dealer setup

Implemented. One workshop has one `dealer_setups` row. Onboarding is a list of steps on `onboarding_steps`. Each step is `pending`, `skipped`, or `completed`. Skip leaves it on the list. Resume sets it back to `pending`. The setup row is `completed` only when every step is `completed`. A skipped step keeps the setup in progress.

This milestone has two steps:

1. `recurring_expenses` — the dealer enters the monthly amount and can edit the name, due day, and payment method.
2. `review` — a read-back of the saved template.

More steps can be added as rows later. They do not need a new table.

`recurring_expenses` is the template, not a posted transaction. Seeded defaults:

| Code | Name | Due day | Method | Optional |
| --- | --- | --- | --- | --- |
| rent | Rent | 5 | bank | no |
| salaries | Salaries | 1 | bank | no |
| electricity | Electricity | 10 | bank | no |
| internet_phone | Internet and phone | 15 | upi | no |
| loan_emi | Loan EMI | 7 | bank | yes |

Amounts start empty. The dealer types them. Currency is INR. Due day is 1–31. A later reminder uses the last day of a shorter month. Payment methods are `bank`, `upi`, `cash`, and `other`. The defaults use bank and UPI. Cash and other exist so a custom expense is not forced into those two.

Default rows cannot be deleted. Required defaults cannot be switched off. Loan EMI can. Custom rows can be added and removed. `code` identifies a default after the name is edited.

API, all under `/api/v1/setup`:

- `GET /setup` — progress, steps, and expenses
- `PATCH /setup/expenses/{id}` — edit one row
- `POST /setup/expenses` — add a custom row
- `DELETE /setup/expenses/{id}` — remove a custom row
- `POST /setup/steps/{step_key}/skip`
- `POST /setup/steps/{step_key}/resume`
- `POST /setup/steps/{step_key}/complete`

Completing the expenses step requires an amount on every active row. Skip does not.

`monthly_expense_entries` is not migrated. It is the later table that would hold one generated row per template per month, with snapshots of name, amount, due date, and payment method, plus paid status. Profit and loss would read the month’s amount. Cash flow would read the method and the paid date. A daily reminder would read an unpaid due date. Generation, posting, and reminders are not implemented. The template stores amount, due day, method, and a stable id so that table can be added later.

## Migrated tables in use

Dealer setup uses `dealer_setups`, `onboarding_steps`, and `recurring_expenses`. The setup API and screens above read and write them.

Enquiries uses:

- `enquiries` — inbound name, mobile, source, requirement, status, and follow-up date. There is no customer link.
- `enquiry_calls` — one row per Mark called or follow-up. The API returns calls oldest first.

## Migrated tables without an API or screen

- `crm_settings` — one row. The weekly call target is 20, created by the CRM migration.
- `pipeline_accounts` — outbound prospects.
- `pipeline_calls` — calls for those accounts.

No route writes these tables. The Pipeline tab does not read them.

## CRM Enquiries

Implemented, and separate from Pipeline.

`GET` and `POST /api/v1/enquiries`, `POST /api/v1/enquiries/{id}/mark-called`, and `POST /api/v1/enquiries/{id}/calls` are registered. Dates use Asia/Kolkata. The Enquiries page lists the current workshop month. It shows three KPI cards, the four source counts, and a snapshot. Called, source, and search filters change the table. The summary stays on the month. The page can record a new enquiry, mark a call, and save a follow-up. A lost enquiry stays in the month list, and a further call is refused.

Field rules, validation text, and the follow-up choices are in `docs/crm-functional-specification.md`.

## Pipeline

Pending. The three tables above are migrated. The pipeline API, the board, and weekly-target editing are not implemented. The Pipeline route remains the empty shell.

## Simulation

Pending. The original HTML application has been inspected, and that inspection is in `docs/reference-analysis.md`. No simulation calculations or charts are implemented. Pandas and NumPy are installed for that later work and are unused. A chart page with no calculation behind it is not the target.

## Data that is not loaded

There is no customer, vehicle, product, or stock table.

`imports/reference/` holds the inspection copies. It is not an import path. A later customer load keeps every source row, including duplicates, and does not merge them. That load must not insert enquiries or pipeline accounts. A later stock load uses one file, the CSV or the XLSX, and imports it once. Simulation must not be backed by invented sales, purchase, expense, or cash rows. The sample files are not that ledger.

## Visual identity

The application shell is still the provisional near-black navigation, warm paper background, and brass ring mark. CRM pages use the HTML surface and pill colours locally. The full shell restyle is not done.
