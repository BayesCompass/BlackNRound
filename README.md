# Black'N'Round

Workshop application for a tyre workshop. The browser is React on Vite, the API is FastAPI, and PostgreSQL stores the data. The browser calls the relative path `/api/v1` and does not receive the database URL.

Dealer Setup is implemented, under Setup in the navigation. It stores one monthly expense template: the five default expenses, any custom expenses, and whether each onboarding step is pending, skipped, or complete. It does not generate monthly transactions, profit and loss, cash flow, or reminders.

CRM Enquiries is implemented. The Enquiries tab lists the current month from `/api/v1/enquiries`, records a new enquiry, marks a call, and saves a follow-up. The field rules are in [docs/crm-functional-specification.md](docs/crm-functional-specification.md).

Pipeline is pending. The tables `crm_settings`, `pipeline_accounts`, and `pipeline_calls` are migrated. There is no pipeline API, and the Pipeline tab is an empty shell.

Simulation is pending. The original HTML application has been inspected. The Simulation page does not calculate or chart anything.

Unchanged copies of that HTML application, the customer workbook, and both stock files are in `imports/reference/`. They are inspection copies. Customers and stock are not loaded into PostgreSQL. A later stock import uses one of the two stock files. Customer rows are kept as customers and are not turned into enquiries. The application does not invent sales, purchase, expense, or cash history.

The folder layout is in [docs/architecture.md](docs/architecture.md).

## Run it locally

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

## Checks

```bash
make test
```

That runs the API tests, the TypeScript production build, and the frontend linter. Apply migrations before the tests. The health test expects a reachable database.
