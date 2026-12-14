# Black'N'Round

## Project overview

Black'N'Round is a tyre-workshop application in three tiers. The browser is React on Vite. The API is FastAPI. PostgreSQL stores the data. The browser calls the relative path `/api/v1`. The database URL stays on the API.

## Current implementation status

Dealer Setup is implemented. It stores one monthly expense template: the five default expenses, custom expenses, and whether each onboarding step is pending, skipped, or complete. It does not generate monthly transactions, profit and loss, cash flow, or reminders.

CRM Enquiries is implemented. The Enquiries tab lists the current month, records a new enquiry, marks a call, and saves a follow-up through `/api/v1/enquiries`. The CRM functional specification is complete.

Pipeline is pending. `crm_settings`, `pipeline_accounts`, and `pipeline_calls` are migrated. The pipeline API is not implemented. The Pipeline tab is an empty shell.

Simulation is pending. The original HTML has been inspected. Calculations and charts are not implemented. The Simulation page is an empty shell.

## Reference data and import constraints

Unchanged copies of the original HTML application, the customer workbook, and both stock files are in `imports/reference/`. They are inspection copies, not an import path.

Customers and stock are not loaded into PostgreSQL. A later customer load keeps every source row, including duplicates, and does not merge them. That load must not insert enquiries or pipeline accounts. A later stock load uses one file, the CSV or the XLSX, and imports it once. The application does not invent sales, purchase, expense, or cash history.

## Run locally

1. Copy the environment template and set a database password.

   ```bash
   cp .env.example .env
   ```

   Put the same password in `POSTGRES_PASSWORD` and in `DATABASE_URL`. Do not commit `.env`.

2. Create the PostgreSQL role and database with that password, or start PostgreSQL with Docker Compose:

   ```bash
   docker compose up -d
   ```

   Docker Compose reads `POSTGRES_PASSWORD` from `.env`.

3. Install dependencies, apply migrations, and start the two processes.

   ```bash
   make install
   make migrate
   make api
   make web
   ```

   The API listens on port 8091. The web app listens on port 4178 and proxies `/api` to the API. Open the overview page and confirm both the API and the database show as connected.

Interactive API documentation is served by FastAPI at `/docs` on the API port.

## Tests

```bash
make test
```

That runs the API tests, the TypeScript production build, and the frontend linter. Apply migrations before the tests. The health test expects a reachable database.

## Documentation references

- [docs/architecture.md](docs/architecture.md) — tiers, layout, routes, and migration status
- [docs/crm-functional-specification.md](docs/crm-functional-specification.md) — completed CRM field rules
- [docs/reference-analysis.md](docs/reference-analysis.md) — inspection of the HTML application, the customer workbook, and both stock files
