# Architecture

## Architecture overview

Pages call the API through Axios. Route functions stay thin. Business rules live in services, and database queries live in repositories. The application does not ship demonstration rows.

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

The browser uses the relative base path `/api/v1`. Values prefixed with `VITE_` are compiled into the browser bundle and must not contain secrets. `DATABASE_URL` is read only by the API.

A state-changing request that sends `Sec-Fetch-Site` with a value other than `same-origin` or `none` is refused.

## Repository layout

The repository root is the application root.

| Path | Purpose |
| --- | --- |
| `frontend/src/components` | Shared status and empty-state presentation. |
| `frontend/src/layouts` | Shell and primary navigation. |
| `frontend/src/pages/Setup` | Dealer onboarding pages. |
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
| `backend/alembic` | Schema revisions. This is the only migration path. |
| `database/seed` | Reserved for future import runners. Empty. |
| `database/migrations` | Not used for schema changes. |
| `imports/reference` | Inspection copies. Not an import path. |
| `imports/customers` | Reserved, gitignored location for a future customer load. |
| `imports/inventory` | Reserved, gitignored location for a future stock load. |
| `docs` | Project documents. |

## Dealer Setup implementation

One `dealer_setups` row represents the workshop. `onboarding_steps` holds the progress rows. A step is `pending`, `skipped`, or `completed`. Skip keeps the step on the list. Resume returns it to `pending`. The setup row becomes `completed` only when every step is `completed`.

The current steps are `recurring_expenses` and `review`. The first records the monthly amount, name, due day, and payment method. The second reads that template back. Another step can be added as a row.

`recurring_expenses` stores the template rather than a posted transaction. Seeded defaults:

| Code | Name | Due day | Method | Optional |
| --- | --- | --- | --- | --- |
| rent | Rent | 5 | bank | no |
| salaries | Salaries | 1 | bank | no |
| electricity | Electricity | 10 | bank | no |
| internet_phone | Internet and phone | 15 | upi | no |
| loan_emi | Loan EMI | 7 | bank | yes |

Amounts start empty. Currency is INR. Due day is 1–31. A shorter month uses its last day when a reminder is added later. Payment methods are `bank`, `upi`, `cash`, and `other`. Defaults use bank or UPI. Cash and other are available for a custom expense.

A default row cannot be deleted. A required default cannot be switched off. Loan EMI can. A custom row can be added or removed. `code` still identifies a default after its name changes.

Routes under `/api/v1/setup`:

- `GET /setup`
- `PATCH /setup/expenses/{id}`
- `POST /setup/expenses`
- `DELETE /setup/expenses/{id}`
- `POST /setup/steps/{step_key}/skip`
- `POST /setup/steps/{step_key}/resume`
- `POST /setup/steps/{step_key}/complete`

Completing `recurring_expenses` requires an amount on every active row. Skip does not.

## Database migration status

`0001_baseline` creates no tables. `8cb97b2651f5` creates the dealer-setup tables. `5b47c01cdf29` creates the CRM tables and inserts the settings row. The head revision contains the tables listed here.

Used by an implemented API and screen:

- `dealer_setups`
- `onboarding_steps`
- `recurring_expenses`
- `enquiries`
- `enquiry_calls`

Present in the database, with no route reading or writing them:

- `crm_settings`, with weekly call target 20
- `pipeline_accounts`
- `pipeline_calls`

Not created: `monthly_expense_entries`, customer, vehicle, product, stock, and simulation tables. `monthly_expense_entries` would later hold one generated row per expense template per month. The template already keeps the amount, due day, payment method, and stable id that row would copy.

## CRM Enquiries implementation

Enquiries are separate from customers and from pipeline accounts.

- `GET /api/v1/enquiries`
- `POST /api/v1/enquiries`
- `POST /api/v1/enquiries/{id}/mark-called`
- `POST /api/v1/enquiries/{id}/calls`

An enquiry stores the name, mobile, source, requirement, status, and follow-up date. `enquiry_calls` stores each Mark called action and each follow-up. The API returns those calls oldest first. Dates use Asia/Kolkata.

The Enquiries page shows the current workshop month: three KPI cards, four source counts, and a snapshot. The called, source, and search filters change the table and leave the summary on the month. From the page, someone can record an enquiry, mark it called, and save a follow-up. A lost enquiry remains in the month list, and another call on it is refused.

Field rules, validation text, and follow-up choices are in `docs/crm-functional-specification.md`.

## CRM Pipeline pending work

The Pipeline page has no board and no weekly-target editor.

## Simulation pending work

No calculation or chart is built. The original HTML application was inspected in `docs/reference-analysis.md`. Pandas and NumPy are installed for that work and are not imported by the application.

## Reference data and import constraints

A later customer load keeps every source row, including duplicates, and must not create enquiry or pipeline rows. A later stock load uses one of the two stock files and runs once. Sales, purchase, expense, and cash history must not be invented for Simulation. The inspection copies are not that ledger.

## Visual identity and remaining work

The shell still uses the provisional near-black navigation, warm paper background, and brass ring mark. CRM pages use the HTML surface and pill colours on their own. Inputs use the same plain Tailwind fields as Dealer Setup, and no component library is installed. The shell restyle is still outstanding.
