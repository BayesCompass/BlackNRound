# Database

PostgreSQL is the system of record. The API connects with `DATABASE_URL` from the environment.

## Schema changes

Alembic owns the schema. Revisions live in `backend/alembic/versions` because they import the SQLAlchemy models.

`database/migrations/` is not a second migration system. See the note in that folder.

Apply the current revision from the repository root:

```bash
make migrate
```

`0001_baseline` creates no tables. The dealer setup revision adds one workshop row, onboarding steps, and the recurring expense template. Customer, vehicle, enquiry, pipeline, and stock tables wait until the source files have been inspected.

## Seed data

`database/seed/` is reserved for import scripts written after that inspection.

Do not load the sample customer file as enquiries. Do not invent sales, purchase, expense, or cash history. Do not delete or merge duplicate customers when a later import runs.
