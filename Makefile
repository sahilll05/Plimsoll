.PHONY: setup format format-check lint typecheck test demo build-web experiments

PYTHON ?= python

setup:
	$(PYTHON) -m pip install --upgrade pip
	$(PYTHON) -m pip install -e ".[cli,dev]"
	pre-commit install

format:
	ruff format src tests

format-check:
	ruff format --check src tests

lint:
	ruff check src tests

typecheck:
	mypy --strict src/releasegate/core

test:
	pytest

demo:
	releasegate demo --out-dir ./demo

build-web:
	$(PYTHON) -m pip wheel --no-deps --wheel-dir web/public/wheels .
	npm --prefix web run build

experiments:
	$(PYTHON) -m experiments.run_all
