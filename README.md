# Black'N'Round

## Project overview

Black'N'Round is a tyre-workshop application with a React browser, a FastAPI API, and PostgreSQL.

## Current implementation status

- Dealer Setup: implemented.
- CRM Enquiries: implemented.
- Pipeline: implemented.
- Simulation: month-by-month forecast and buy-ahead are implemented. Copying a buy-ahead order does not create a purchase.
- Analytics: Profitability, Sales, Customers, Stock, and Service read saved bills, stock, purchases, complaints, and schemes.
- Inward: a supplier invoice PDF or photo is stored, read when an extractor is configured, reviewed, and posted only after confirmation. `INVOICE_EXTRACTOR=none` keeps manual entry. Files stay under `var/invoice-documents` unless `INVOICE_STORE_DIR` is set.

## Reference data and import constraints

Sample customers, stock, sales, purchases, and financial history are not loaded into the workshop database.

## Synthetic demo database

`black_n_round_demo` is an isolated database of fictional customers, vehicles, stock, and bills. The generator reads `.env` to build the demo connection and never writes `.env`. It refuses to run unless the connected database is exactly `black_n_round_demo`. It does not open `black_n_round`, `black_n_round_test`, or `black_n_round_pytest`.

```bash
backend/.venv/bin/python backend/scripts/generate_demo_data.py
```

If the demo database already holds a finished dataset, the same command checks it and leaves the rows unchanged. To drop and recreate only `black_n_round_demo`, then generate again:

```bash
backend/.venv/bin/python backend/scripts/generate_demo_data.py --rebuild
```

The generation manifest is `backend/scripts/demo_generation_manifest.json`. To point a local API at the demo data, set `DATABASE_URL` for that process only. Do not change `.env`.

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

The API listens on port 8091. The web app listens on port 4178. Open the overview page and confirm that the API and the database are connected. Interactive API documentation is at `/docs` on the API port.

For a local demonstration without sign-in, set `LOCAL_DEMO_MODE=true` and keep `APP_ENV=development` and `COOKIE_SECURE=false`. The API refuses to start if local demo mode is requested for production.

## Tests

```bash
make test
```

That runs the API tests, the frontend tests, the TypeScript production build, and the frontend linter. Pytest reads `TEST_DATABASE_URL` and runs only against `black_n_round_pytest`. It does not use `black_n_round` or `black_n_round_test`. Apply migrations to the pytest database before the tests. The health test expects a reachable database.

## Documentation references

- [docs/architecture.md](docs/architecture.md)
- [docs/crm-functional-specification.md](docs/crm-functional-specification.md)
- [docs/reference-analysis.md](docs/reference-analysis.md)
