# Architecture

## Architecture overview

The browser, the API, and PostgreSQL are separate processes. Pages call Axios. Routes stay thin. Business rules live in `backend/app/services`, and queries live in `backend/app/repositories`. The application does not hardcode demonstration rows.

## How the three tiers communicate

```text
Browser (Vite, port 4178)
    |  /api/v1/...  proxied in development
    v
FastAPI (port 8091)
    |  DATABASE_URL
    v
PostgreSQL
```

The default API base path is the relative `/api/v1`. `VITE_` variables are inlined into the JavaScript bundle, so they must not hold secrets. The database URL stays on the API.

A state-changing request that sends `Sec-Fetch-Site` with a value other than `same-origin` or `none` is refused.

## Repository layout

The repository root is the application root. There is no extra `black-n-round/` directory inside it.

| Path | Purpose |
| --- | --- |
| `frontend/src/components` | Shared presentation pieces: status and empty state. |
| `frontend/src/layouts` | Application shell and primary navigation. |
| `frontend/src/pages/Setup` | Dealer onboarding pages. |
| `frontend/src/pages/CRM` | CRM pages. |
| `frontend/src/pages/Simulation` | Simulation page. |
| `frontend/src/services` | Axios client and API functions. |
| `frontend/src/hooks` | React state for those API calls. |
| `frontend/src/types` | Types for API payloads. |
| `frontend/src/utils` | Shared helpers, including API error text and money formatting. |
| `frontend/src/routes` | React Router table. |
| `backend/app/api/v1` | Versioned HTTP routes. |
| `backend/app/core` | Settings loaded from the environment. |
| `backend/app/db` | Engine, session, and the declarative base. |
| `backend/app/models` | SQLAlchemy models. |
| `backend/app/schemas` | Pydantic request and response models. |
| `backend/app/services` | Business rules. |
| `backend/app/repositories` | Queries. |
| `backend/app/utils` | Shared helpers, including the Asia/Kolkata workshop date. |
| `backend/alembic` | Alembic revisions. |
| `database/seed` | Reserved for future import runners. Empty. |
| `database/migrations` | Not a schema path. See the note in that folder. |
| `imports/reference` | Inspection copies. |
| `imports/customers` | Reserved for a future customer import. Gitignored. |
| `imports/inventory` | Reserved for a future stock import. Gitignored. |
| `docs` | Project documents. |

## Dealer Setup implementation

Implemented. One workshop has one `dealer_setups` row. Onboarding steps live on `onboarding_steps`. Each step is `pending`, `skipped`, or `completed`. Skip leaves the step on the list. Resume sets it back to `pending`. The setup row is `completed` only when every step is `completed`. A skipped step keeps the setup in progress.

Two steps are in use:

1. `recurring_expenses` — the dealer enters the monthly amount and can edit the name, due day, and payment method.
2. `review` — a read-back of the saved template.

Further steps can be added as rows. They do not need a new table.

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

Routes under `/api/v1/setup`:

- `GET /setup` — progress, steps, and expenses
- `PATCH /setup/expenses/{id}` — edit one row
- `POST /setup/expenses` — add a custom row
- `DELETE /setup/expenses/{id}` — remove a custom row
- `POST /setup/steps/{step_key}/skip`
- `POST /setup/steps/{step_key}/resume`
- `POST /setup/steps/{step_key}/complete`

Completing the expenses step requires an amount on every active row. Skip does not.

## Database migration status

Alembic under `backend/alembic` is the only schema path. Revisions import the SQLAlchemy models. `database/migrations` is not a second migration system.

`0001_baseline` is the empty starting revision. `8cb97b2651f5` adds dealer setup. `5b47c01cdf29` adds CRM. The head revision includes the business tables below.

Migrated, with an API and a screen:

| Table | Role |
| --- | --- |
| `dealer_setups` | One workshop row. |
| `onboarding_steps` | Setup progress. |
| `recurring_expenses` | Monthly expense template. |
| `enquiries` | Inbound name, mobile, source, requirement, status, and follow-up date. No customer link. |
| `enquiry_calls` | One row per Mark called or follow-up. The API returns calls oldest first. |

Migrated, with no API and no screen:

| Table | Role |
| --- | --- |
| `crm_settings` | One row. Weekly call target 20, inserted by `5b47c01cdf29`. |
| `pipeline_accounts` | Outbound prospects. |
| `pipeline_calls` | Calls for those accounts. |

Not migrated:

- `monthly_expense_entries` — one generated row per expense template per month, for later profit and loss, cash flow, and reminders. The template already stores amount, due day, method, and a stable id for that table.
- Customer, vehicle, product, and stock tables.
- Simulation tables.

## CRM Enquiries implementation

Implemented. Enquiries stay separate from Pipeline and from customers.

Registered routes:

- `GET /api/v1/enquiries`
- `POST /api/v1/enquiries`
- `POST /api/v1/enquiries/{id}/mark-called`
- `POST /api/v1/enquiries/{id}/calls`

Dates use Asia/Kolkata. The Enquiries page lists the current workshop month. It shows three KPI cards, the four source counts, and a snapshot. Called, source, and search filters change the table. The summary stays on the month. The page records a new enquiry, marks a call, and saves a follow-up. A lost enquiry stays in the month list, and a further call is refused.

The completed field rules, validation text, and follow-up choices are in `docs/crm-functional-specification.md`.

## CRM Pipeline pending work

`crm_settings`, `pipeline_accounts`, and `pipeline_calls` are already migrated. No pipeline routes are registered. The Pipeline page is an empty shell. The board and weekly-target editing are not implemented.

## Simulation pending work

The original HTML application has been inspected. That inspection is in `docs/reference-analysis.md`. Calculations and charts are not implemented, and the Simulation page is an empty shell. Pandas and NumPy are installed for this later work. No application module imports them. A chart page with no calculation behind it is not the target.

## Reference data and import constraints

`imports/reference/` holds unchanged copies of the HTML application, the customer workbook, and both stock files. It is not an import path. `imports/customers` and `imports/inventory` are the reserved, gitignored locations for a later load.

A customer load keeps every source row, including duplicates, and does not merge them. It must not insert enquiries or pipeline accounts. A stock load uses one file, the CSV or the XLSX, and imports it once. Simulation must not be backed by invented sales, purchase, expense, or cash rows. The sample files are not that ledger.

## Visual identity and remaining work

The application shell is still the provisional near-black navigation, warm paper background, and brass ring mark. CRM pages use the HTML surface and pill colours locally. Forms use the same plain Tailwind inputs as Dealer Setup. No component library is installed. The full shell restyle is not done.

Monthly expense generation, posting, and reminders are not implemented. Pipeline and Simulation remain the pending work described above.
