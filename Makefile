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
	@echo "CLI demo will be available in M4."

build-web:
	@echo "Web build will be available in M5."

experiments:
	@echo "Validation experiments will be available in M4."
