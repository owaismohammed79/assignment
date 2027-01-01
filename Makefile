PYTHON ?= .venv/bin/python
UVICORN ?= .venv/bin/uvicorn

.PHONY: venv install import backend frontend test

venv:
	uv venv .venv

install: venv
	uv pip install --python .venv/bin/python -r requirements.txt
	cd frontend && npm install

import:
	$(PYTHON) scripts/import_data.py

backend:
	$(UVICORN) backend.api.app:app --reload --host 127.0.0.1 --port 8000

frontend:
	cd frontend && npm run dev

test:
	$(PYTHON) -m pytest -q
