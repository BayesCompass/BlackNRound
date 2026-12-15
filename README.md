# Black'N'Round

## Project overview

Black'N'Round is a tyre-workshop application with a React browser, a FastAPI API, and PostgreSQL.

## Current implementation status

- Dealer Setup: implemented.
- CRM Enquiries: implemented.
- Pipeline: implemented.
- Simulation: month-by-month forecast and buy-ahead are implemented. Copying a buy-ahead order does not create a purchase.

## Reference data and import constraints

Sample customers, stock, sales, purchases, and financial history are not in the database.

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

## Tests

```bash
make test
```

That runs the API tests, the frontend tests, the TypeScript production build, and the frontend linter. Apply migrations before the tests. The health test expects a reachable database.

## Documentation references

- [docs/architecture.md](docs/architecture.md)
- [docs/crm-functional-specification.md](docs/crm-functional-specification.md)
- [docs/reference-analysis.md](docs/reference-analysis.md)
