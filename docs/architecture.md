# Architecture

The application is three tiers: a React frontend, a FastAPI backend, and PostgreSQL. Dealer Setup and CRM Enquiries are implemented. Pipeline and Simulation are still pending. The Pipeline tab and the Simulation page are empty shells. They do not record calls or run calculations.

Reference copies of the original HTML application, the customer workbook, and both stock files are in `imports/reference/`. They are inspection copies. Customers and stock are not imported. Enquiry field rules live in `docs/crm-functional-specification.md`. Simulation formulas are not implemented.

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

Business rules live in `backend/app/services`. Routes stay thin. Repositories own queries. Pages call the API through Axios. The application does not hardcode demonstration rows.

## Repository layout

The repository root is the application root. There is no extra `black-n-round/` directory inside it.

| Path | Purpose |
| --- | --- |
| `frontend/src/components` | Shared presentation pieces. Status and empty-state only, for now. |
| `frontend/src/layouts` | The application shell and primary navigation. |
| `frontend/src/pages/Setup` | Dealer onboarding: progress, monthly expenses, and review. |
| `frontend/src/pages/CRM` | Enquiries screen, backed by `/api/v1/enquiries`. Pipeline is still an empty shell. |
| `frontend/src/pages/Simulation` | Empty shell. No calculations or charts. |
| `frontend/src/services` | Axios client and API functions. |
| `frontend/src/hooks` | React state for those API calls. |
| `frontend/src/types` | Types for API payloads. |
| `frontend/src/utils` | Shared helpers, including API error text and money formatting. |
| `frontend/src/routes` | React Router table. |
| `backend/app/api/v1` | Versioned HTTP routes. Health, dealer setup, and enquiries. Pipeline routes are not registered. |
| `backend/app/core` | Settings loaded from the environment. |
| `backend/app/db` | Engine, session, and the declarative base. |
| `backend/app/models` | SQLAlchemy models for dealer setup and CRM. |
| `backend/app/schemas` | Pydantic models for requests and responses. |
| `backend/app/services` | Business logic, added with each feature. |
| `backend/app/repositories` | Query functions, added with the models they read. |
| `backend/app/utils` | Shared helpers, including the Asia/Kolkata workshop date. |
| `backend/alembic` | The only schema migration path. |
| `database/seed` | Future import runners. No seed data yet. |
| `database/migrations` | Not used for schema changes. See the note in that folder. |
| `imports/customers` | Future home of the customer and vehicle extract. Gitignored. |
| `imports/inventory` | Future home of one stock extract, CSV or XLSX, not both. Gitignored. |
| `docs` | Architecture and later specifications. |

Alembic revisions live beside the models because they import them. A second SQL migration folder would drift. `database/` remains the place for seed runners and operational notes.

Pandas and NumPy are installed for later simulation work. No application module imports them yet.

Forms use the same plain Tailwind inputs as Dealer Setup. No component library is installed.

## Dealer setup

One workshop has one `dealer_setups` row. Onboarding is a list of steps on `onboarding_steps`. Each step is `pending`, `skipped`, or `completed`. Skip leaves it on the list. Resume sets it back to `pending`. The setup row is `completed` only when every step is `completed`. A skipped step keeps the setup in progress.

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

These tables are not built yet. They are the reason the template stores amount, due day, method, and a stable id:

- `monthly_expense_entries` — one generated row per template per month, with snapshots of name, amount, due date, and payment method, plus paid status. Profit and loss reads the month’s amount. Cash flow reads the method and the paid date. A daily reminder reads an unpaid due date.
- Generation, posting, and reminders stay out of this milestone.

## Stored tables

Dealer setup and CRM tables are migrated. There is no customer, vehicle, product, or stock table. There is no simulation table.

Enquiries, implemented:

- `enquiries` — inbound name, mobile, source, requirement, status, and follow-up date. No customer link.
- `enquiry_calls` — one row per mark-called or follow-up, oldest first in the API.

Pipeline, tables only:

- `crm_settings` — one row, weekly call target 20, created by the CRM migration. The screen that edits it is not built.
- `pipeline_accounts` and `pipeline_calls` — migrated for a later task. No pipeline API and no pipeline screen write to them.

Loading the reference customer or stock files must not insert enquiries or pipeline accounts. Simulation must not be backed by invented sales, purchase, expense, or cash rows.

## CRM Enquiries

`GET` and `POST /api/v1/enquiries`, `POST /api/v1/enquiries/{id}/mark-called`, and `POST /api/v1/enquiries/{id}/calls` are implemented. Dates use Asia/Kolkata. The Enquiries page lists the current month, with KPI cards, source counts, filters, search, a new-enquiry dialog, Mark called, and a follow-up dialog.

Pipeline stays a separate workflow. Its API, board, and weekly-target editor are not implemented.

## Simulation scope

Simulation is pending. The reference HTML has been inspected. No simulation calculations or charts are implemented. A chart page with no calculation behind it is not the target.

## Foundation order

1. Repository layout, gitignore, and environment template.
2. FastAPI application, settings, and the cross-site write guard.
3. SQLAlchemy engine and session from `DATABASE_URL`.
4. Alembic, with a baseline revision and no business tables.
5. Health endpoint that reports whether PostgreSQL accepts `SELECT 1`.
6. Vite app, Tailwind, React Router, Axios, and the navigation shell.
7. Dev-server proxy from the browser to the API.
8. Create the database, run `alembic upgrade head`, then run tests and the production build.

## Visual identity

The application shell is still the provisional near-black navigation, warm paper background, and brass ring mark. CRM pages use the HTML surface and pill colours locally. That shell is not the finished brand, and the full restyle is not done.

## What is still pending

Pipeline API, pipeline board, and weekly-target editing come after Enquiries is accepted. Simulation stays untouched until that CRM work is finished and tested. Neither one is complete.
