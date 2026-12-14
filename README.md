# Black'N'Round

Workshop application rebuilt as a React frontend and a FastAPI backend, with PostgreSQL as the database.

This repository is the three-tier workshop app: a React frontend, a FastAPI backend, and PostgreSQL. Dealer Setup and the Enquiries screen are implemented. Pipeline and Simulation are still pending. Their navigation entries open empty shells and do not store or calculate anything yet.

Dealer setup is under Setup in the navigation. It stores a monthly expense template in PostgreSQL: the five default expenses, any custom expenses, and whether each onboarding step is pending, skipped, or complete. It does not generate monthly transactions, profit and loss, cash flow, or reminders.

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

## What is in place

- Dealer Setup stores the monthly expense template through `/api/v1/setup`.
- Enquiries stores inbound calls through `/api/v1/enquiries`. The CRM Enquiries tab lists this month, records a new enquiry, marks a call, and saves a follow-up.
- The CRM field rules are in [docs/crm-functional-specification.md](docs/crm-functional-specification.md). The layout is in [docs/architecture.md](docs/architecture.md).

## What is intentionally absent

- Pipeline screen, pipeline API, and weekly-target editing. The pipeline tables exist for a later task. The Pipeline tab is still an empty shell.
- Simulation calculations and charts
- Imported customers, vehicles, or stock. Copies of the reference files are kept for inspection and are not loaded into PostgreSQL.
- Invented sales, purchase, expense, or cash history

## Reference copies

Unchanged copies of the original HTML application, the customer workbook, and both stock files are in `imports/reference/`. They are not a second import path. Stock is still imported once, later, from one of the two stock files. Customer rows are not turned into enquiries.
