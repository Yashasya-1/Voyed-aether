.PHONY: install test test-python test-db test-web e2e openapi dev-api dev-web
PY ?= python3

install:
	$(PY) -m pip install -r services/api/requirements-dev.txt && $(PY) -m pip install -e engines
	cd apps/web && npm install

test: test-python test-db test-web

test-python:
	ruff check .
	$(PY) -m pytest -q engines/tests services/scientific-engine/tests
	cd services/api && $(PY) -m pytest -q

test-db:
	./scripts/test-db.sh

test-web:
	cd apps/web && npm run lint && npm run typecheck && npm test && npm run build

e2e:
	./scripts/e2e-local.sh

openapi:
	cd services/api && $(PY) -c "import json; from app.main import create_app; json.dump(create_app().openapi(), open('../../packages/shared-types/openapi.json','w'), indent=2)"

dev-api:
	cd services/api && $(PY) -m uvicorn app.main:app --reload --port 8000

dev-web:
	cd apps/web && npm run dev
