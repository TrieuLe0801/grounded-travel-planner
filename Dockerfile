# syntax=docker/dockerfile:1.7

ARG UV_VERSION=0.13.1
ARG PYTHON_VERSION=3.10

FROM ghcr.io/astral-sh/uv:${UV_VERSION} AS uv
FROM node:24-bookworm-slim AS frontend

WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend ./
RUN npm run build

FROM python:${PYTHON_VERSION}-slim-bookworm AS base

COPY --from=uv /uv /uvx /bin/

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PATH="/opt/venv/bin:${PATH}"

WORKDIR /app

COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-install-project

COPY src ./src
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-editable


FROM base AS test

ENV GTP_COORDINATOR_MODEL=offline-coordinator \
    GTP_PLANNER_MODEL=offline-planner \
    GTP_CHAT_MODEL=offline-chat \
    GTP_OLLAMA_FALLBACK_MODEL=offline-fallback

COPY tests ./tests
COPY Dockerfile compose.yaml ./
COPY data/eval ./data/eval
COPY scripts/live_smoke.py ./scripts/live_smoke.py
COPY scripts/migrate_saved_tours_index.py ./scripts/migrate_saved_tours_index.py
COPY scripts/migrate_saved_tours_to_postgres.py ./scripts/migrate_saved_tours_to_postgres.py
COPY scripts/migrate_saved_tours_account_ownership.py ./scripts/migrate_saved_tours_account_ownership.py
COPY scripts/migrate_admin_accounts.py ./scripts/migrate_admin_accounts.py
COPY scripts/check_deploy_schema.py ./scripts/check_deploy_schema.py
COPY scripts/deploy_macos.sh ./scripts/deploy_macos.sh
COPY scripts/production_env.py ./scripts/production_env.py
COPY .codex/hooks/format_python.py ./.codex/hooks/format_python.py
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-editable
RUN uv run --no-sync pytest


FROM base AS runtime

COPY --from=frontend /frontend/dist /app/frontend/dist
COPY scripts/check_deploy_schema.py /app/scripts/check_deploy_schema.py
COPY scripts/migrate_saved_tours_index.py /app/scripts/migrate_saved_tours_index.py
COPY scripts/migrate_saved_tours_to_postgres.py /app/scripts/migrate_saved_tours_to_postgres.py
COPY scripts/migrate_saved_tours_account_ownership.py /app/scripts/migrate_saved_tours_account_ownership.py

RUN groupadd --gid 10001 app \
    && useradd --create-home --uid 10001 --gid app app \
    && mkdir -p /var/lib/grounded-travel-planner \
    && chown app:app /var/lib/grounded-travel-planner

ENV HOME=/home/app \
    GTP_FRONTEND_DIST=/app/frontend/dist \
    GTP_PROVIDER_BUDGET_DB_PATH=/var/lib/grounded-travel-planner/provider_admission.sqlite

USER app

EXPOSE 8000

HEALTHCHECK --interval=10s --timeout=3s --start-period=20s --retries=5 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=2).read()"]

CMD ["uvicorn", "grounded_travel_planner.web.api:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
