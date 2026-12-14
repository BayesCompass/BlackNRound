# Black'N'Round

## Project overview

Black'N'Round is the workshop application for a tyre business. It has three tiers: a React browser on Vite, a FastAPI API, and PostgreSQL.

## Current implementation status

Dealer Setup is implemented. It stores the monthly expense template and onboarding progress. It does not post transactions or produce profit and loss, cash flow, or reminders.

CRM Enquiries is implemented through `/api/v1/enquiries`. The CRM functional specification is complete.

The pipeline tables are migrated. The pipeline API and workflow are not.

Simulation is not implemented.

## Reference data and import constraints

Inspection copies of the original HTML application, the customer workbook, and both stock files are in `imports/reference/`. Sample customers, stock, sales, purchases, and financial history have not been imported. The rules for any later load are in the architecture note.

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

- [docs/architecture.md](docs/architecture.md) — process layout, routes, and migrations
- [docs/crm-functional-specification.md](docs/crm-functional-specification.md) — completed CRM field rules
- [docs/reference-analysis.md](docs/reference-analysis.md) — inspection of the HTML application, the customer workbook, and both stock files
