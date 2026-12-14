# Black'N'Round

Workshop application rebuilt as a React frontend and a FastAPI backend, with PostgreSQL as the database.

This repository is the project foundation, dealer setup, and the Enquiries screen. Pipeline and Simulation are still navigation shells. They do not store or calculate anything yet.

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

## What is intentionally absent

- Enquiry and pipeline records, forms, and APIs
- Simulation calculations and charts
- Imported customers, vehicles, or stock
- Invented sales, purchase, expense, or cash history

The folder layout and the draft data model are described in [docs/architecture.md](docs/architecture.md).

## Source files still required

The original HTML application and the customer and stock extracts were not available when this foundation was created. Place them in `imports/` when you have them (they are gitignored) and do not start the CRM specification until they have been inspected.
