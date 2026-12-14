# Architecture

Stage 1 is the foundation: processes, configuration, a database connection, and navigation. Dealer setup is the first stored module. CRM and Simulation are still shells.

The original HTML application and the customer and stock extracts were not in the workspace when this document was written. Column-level tables, enquiry statuses, pipeline stages, and simulation formulas are deliberately not specified here. Those wait until the files can be read.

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

Business rules will live in `backend/app/services`. Routes stay thin. Repositories own queries. Pages call the API through Axios. The foundation does not hardcode demonstration rows.

## Repository layout

The repository root is the application root. There is no extra `black-n-round/` directory inside it.

| Path | Purpose |
| --- | --- |
| `frontend/src/components` | Shared presentation pieces. Status and empty-state only, for now. |
| `frontend/src/layouts` | The application shell and primary navigation. |
| `frontend/src/pages/Setup` | Dealer onboarding: progress, monthly expenses, and review. |
| `frontend/src/pages/CRM` | Inbound Enquiries and outbound Pipeline. Empty until those workflows are specified. |
| `frontend/src/pages/Simulation` | Simulation shell. No charts until the original calculations are read. |
| `frontend/src/services` | Axios client and API functions. |
| `frontend/src/hooks` | React state for those API calls. |
| `frontend/src/types` | Types for API payloads. |
| `frontend/src/utils` | Reserved for shared formatting helpers. |
| `frontend/src/routes` | React Router table. |
| `backend/app/api/v1` | Versioned HTTP routes. Health and dealer setup. |
| `backend/app/core` | Settings loaded from the environment. |
| `backend/app/db` | Engine, session, and the declarative base. |
| `backend/app/models` | SQLAlchemy models. Empty until the first real table. |
| `backend/app/schemas` | Pydantic models for requests and responses. |
| `backend/app/services` | Business logic, added with each feature. |
| `backend/app/repositories` | Query functions, added with the models they read. |
| `backend/app/utils` | Shared helpers. |
| `backend/alembic` | The only schema migration path. |
| `database/seed` | Future import runners. No seed data yet. |
| `database/migrations` | Not used for schema changes. See the note in that folder. |
| `imports/customers` | Future home of the customer and vehicle extract. Gitignored. |
| `imports/inventory` | Future home of one stock extract, CSV or XLSX, not both. Gitignored. |
| `docs` | Architecture and later specifications. |

Alembic revisions live beside the models because they import them. A second SQL migration folder would drift. `database/` remains the place for seed runners and operational notes.

Pandas and NumPy are installed for later simulation work. No application module imports them yet.

Shared form controls are not installed. The first CRM screen that needs inputs should introduce one component set then, after the original HTML has been seen, so the visual baseline is not invented twice.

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

## Draft data model

CRM, inventory, and simulation tables are not migrated. The sketch below is still a sketch.

Master data, used for lookup:

- `customers` — one row per source customer record, including duplicates. Duplicates are not merged.
- `vehicles` — belong to a customer when the extract says so. Original vehicle values are kept.
- `products` and `stock_locations` — shop and godown stock, imported once from a single source file.
- Stock quantity is a balance of product at a location, not a copy of the product row.

CRM, two workflows that do not share a table:

- `enquiries` — inbound. A nullable link to `customers`. An enquiry can exist before a customer match.
- `enquiry_activities` — follow-ups and history for one enquiry.
- `pipeline_accounts` — outbound prospects, including fleet or business details.
- `opportunities` — belong to a pipeline account and carry a stage.
- `pipeline_activities` — calls and follow-ups for an account or an opportunity.

Loading customers must not insert enquiries or pipeline accounts.

Simulation is a third module. Its stored inputs and outputs are unknown until the HTML is read. It must not be backed by invented sales, purchase, expense, or cash rows. The sample files are not that ledger.

Likely keys once the columns are known: primary keys on every table, foreign keys for the links above, and indexes on enquiry status, pipeline stage, customer name or phone used for lookup, and follow-up dates. Exact columns wait for the extracts.

## CRM scope for the next specification

Confirmed from the project brief, not from the HTML:

- Enquiries: incoming work, source, status, follow-ups, history, optional customer link.
- Pipeline: prospective accounts, opportunities, stages, fleet details, calls, conversion progress.
- The two areas stay independent in data and in code.

Not in scope until the HTML is read: field lists, status names, required fields, and any screen that the brief did not name.

## Simulation scope

Not identified. The HTML has to be read before a roadmap exists. The module must keep the original calculations. A chart page with no calculation behind it is not the target.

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

Colours in the shell are provisional: near-black navigation, warm paper background, a brass ring mark. They will be replaced or confirmed when the original HTML can be inspected. Do not treat them as the finished brand.

## What the next conversation should do

The CRM functional specification waits until the original HTML application and the customer and stock extracts have been read. Do not implement CRM in that step. Simulation stays untouched until CRM is finished and tested.
