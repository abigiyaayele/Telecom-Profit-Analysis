.PHONY: setup lint test demo pipeline dashboard audit
PYTHON ?= python3
BIN = .venv/bin
DATA ?= data/tellco.csv

setup:  ## Create .venv with the exact versions this was tested on
	$(PYTHON) -m venv .venv
	$(BIN)/pip install --quiet -r requirements.lock
	$(BIN)/pip install --quiet --no-deps -e .

lint:
	$(BIN)/ruff check .
	$(BIN)/ruff format --check .
	$(BIN)/mypy

test:
	OMP_NUM_THREADS=1 $(BIN)/pytest -n auto --cov=tellco --cov-report=term-missing:skip-covered

demo:  ## Whole workflow on made-up data
	$(BIN)/tellco demo

pipeline:  ## Whole workflow on the real file: make pipeline DATA=path/to/file.csv
	$(BIN)/tellco run $(DATA)

audit:  ## Redraw the evidence from the statistics saved in the original notebooks
	$(BIN)/python -m tellco.original_run

dashboard:
	$(BIN)/streamlit run app/dashboard.py
