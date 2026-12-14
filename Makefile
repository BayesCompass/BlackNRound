.PHONY: install api web test lint migrate

install:
	python3 -m venv backend/.venv
	backend/.venv/bin/pip install -r backend/requirements.txt
	npm install --prefix frontend

migrate:
	cd backend && .venv/bin/alembic upgrade head

api:
	cd backend && .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8091 --reload

web:
	npm run dev --prefix frontend

lint:
	cd backend && .venv/bin/pytest
	npm run lint --prefix frontend

test:
	cd backend && .venv/bin/pytest
	npm test --prefix frontend
	npm run build --prefix frontend
	npm run lint --prefix frontend
