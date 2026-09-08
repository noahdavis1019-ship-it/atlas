.PHONY: install test smoke status reconcile front
PY ?= python3

install:
	$(PY) -m pip install -e ".[dev]"

test:
	$(PY) -m pytest

status:
	$(PY) -m atlas.cli status

smoke:
	$(PY) -m atlas.cli smoke SPY 10

reconcile:
	$(PY) -m atlas.cli reconcile

front:
	$(PY) -m atlas.cli front
