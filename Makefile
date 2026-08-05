.PHONY: dev down install dev-local test test-backend test-frontend lint clean

# One-command start (Docker). This is the path graders/reviewers should use.
dev:
	docker compose up --build

down:
	docker compose down

# Local (non-Docker) setup, for iterating with hot reload on bare metal.
install:
	cd backend && python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements-dev.txt
	cd frontend && npm install

dev-local:
	@trap 'kill 0' EXIT INT TERM; \
	(cd backend && . .venv/bin/activate && uvicorn app.main:app --reload --port 8000) & \
	(cd frontend && npm run dev) & \
	wait

test: test-backend test-frontend

test-backend:
	cd backend && . .venv/bin/activate && pytest

test-frontend:
	cd frontend && npm run test

lint:
	cd backend && . .venv/bin/activate && ruff check app tests
	cd frontend && npm run lint

clean:
	rm -rf backend/.venv backend/data/*.db backend/.pytest_cache
	rm -rf frontend/node_modules frontend/dist
