# syntax=docker/dockerfile:1
# Python 3.12 as required by the demo plan. Pin this base by digest in the
# organisation registry once the approved digest is known.
ARG PYTHON_IMAGE=python:3.12-slim-bookworm

# ---- base: runtime dependencies only --------------------------------------
FROM ${PYTHON_IMAGE} AS base
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app
COPY requirements-runtime.txt ./
RUN pip install --no-cache-dir -r requirements-runtime.txt

# ---- test: runs the test suite on the same Python version as runtime ------
FROM base AS test
# The AI autofix tests build a real git workspace; git stays out of the runtime image.
RUN apt-get update \
 && apt-get install -y --no-install-recommends git \
 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY pyproject.toml ./
COPY app ./app
COPY tests ./tests
COPY scripts ./scripts
RUN pytest --cov=app --cov-fail-under=80

# ---- runtime: non-root, minimal -------------------------------------------
FROM base AS runtime
RUN groupadd --system --gid 10001 app \
 && useradd --system --uid 10001 --gid app --home /nonexistent --shell /usr/sbin/nologin app
COPY app ./app
USER 10001:10001
ENV APP_PORT=8000 \
    LOG_LEVEL=INFO
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2).status == 200 else 1)"
# --no-access-log: the app writes JSON access logs itself, so stdout stays JSON only.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${APP_PORT} --no-access-log"]
