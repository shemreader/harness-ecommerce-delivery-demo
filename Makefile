PYTHON ?= python3
VENV ?= .venv
BIN := $(VENV)/bin
IMAGE ?= ecommerce-api
TAG ?= local

.PHONY: install lint test coverage security-local docker-build manifests-validate smoke clean

install:
	$(PYTHON) -m venv $(VENV)
	$(BIN)/python -m pip install --upgrade pip
	$(BIN)/python -m pip install -r requirements.txt

lint:
	$(BIN)/ruff check .
	$(BIN)/ruff format --check .

test:
	$(BIN)/pytest

coverage:
	$(BIN)/pytest --cov=app --cov-report=term-missing --cov-report=xml:coverage.xml

security-local:
	@if command -v semgrep >/dev/null 2>&1; then \
		semgrep --config security/semgrep-demo-rules.yml --error --sarif --output semgrep.sarif app; \
	else \
		echo "semgrep not installed locally; the Harness STO scan is the authoritative gate"; \
	fi

docker-build:
	docker build -t $(IMAGE):$(TAG) .

manifests-validate:
	./scripts/validate-manifests.sh

smoke:
	./scripts/run-smoke-tests.sh

clean:
	rm -rf $(VENV) .pytest_cache .ruff_cache coverage.xml semgrep.sarif htmlcov
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
