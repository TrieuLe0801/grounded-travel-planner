# Grounded Travel Planner

Grounded Travel Planner is a city/place sightseeing webapp. A user provides a
destination, concrete start date and a 1–7 day duration; the app builds one
source-backed itinerary and supports bounded chat edits.

## Current scope

- JavaScript/Tailwind UI with a same-origin FastAPI adapter.
- LangGraph runtime with `Coordinator`, `Planner`, `Chat` and one shared
  `tavily_tool` node. Planner owns plan changes; Chat explains results and can
  search for current facts without mutating the plan.
- Deterministic validation for input, schedule, overlaps, opening hours and
  source provenance. Failed candidates preserve the current plan.
- Session-only live plan and chat, bounded background turns, Vietnamese by
  default and an English option. Explicitly saved tours persist separately.
- Optional source-attributed place photos and a read-only compiled graph view.

See [PROJECT_STATUS.md](PROJECT_STATUS.md) for current progress and known
risks. The active requirements are in the
[project charter](docs/project-charter.md) and
[implementation plan](docs/implementation-plan.md).

## Quick start

Requirements: Python 3.10+, [uv](https://docs.astral.sh/uv/), Node.js/npm for
the frontend, and Docker Desktop for the container workflow.

```bash
uv sync
```

Start the API using the project's local runtime configuration:

```bash
uv run uvicorn grounded_travel_planner.web.api:app \
  --host 127.0.0.1 --port 8000
```

Install and start the frontend in a second terminal:

```bash
cd frontend
npm ci
npm run dev
```

Open the Vite URL shown in the terminal.

The runtime supports hosted model providers and an optional local Ollama
fallback. Provider availability depends on the local runtime environment.

Start the optional Ollama profile with Docker Compose:

```bash
docker compose --profile ollama up --wait ollama ollama-init
docker compose --profile ollama up -d app
```

## Saved tours

After a plan passes validation, choose **Lưu tour / Save tour** to store an
immutable snapshot with its source references. The saved-tour view can list,
inspect and delete snapshots without restoring or changing the live plan.
Opening a snapshot does not recheck current facts.

## Verification

Offline tests use mocked providers and do not call live services:

```bash
uv run pytest
uv run isort --check-only . .codex/hooks/format_python.py
uv run black --check . .codex/hooks/format_python.py
uv run flake8 . .codex/hooks/format_python.py
uv run ruff check . .codex/hooks/format_python.py
```

Frontend checks:

```bash
cd frontend
npm ci
npm run check
npm run build
```

Build and run the local container:

```bash
docker build --target test -t grounded-travel-planner:test .
docker compose up -d --wait
```

The Compose app is served at `http://127.0.0.1:8503` by default. Live
OpenAI/Tavily/LangSmith verification is separate from the offline suite and is
recorded under `docs/experiments/` when run.

## Main-branch deployment

The `main` workflow uses GitHub Actions settings for production and keeps local
`.env` for development. It validates a protected candidate environment before
deployment and retains the prior environment if health checks fail. Host paths
and the deploy gate remain host-local. See [ADR 0019](docs/adr/0019-macos-ci-cd.md).

### Owner setup

Open repository **Settings > Secrets and variables > Actions**. Enter values
there yourself; never send secret values to the bot, chat, or PR.

- Set repository variable `CITEDTRIP_DEPLOY_SOURCE` to `github`.
- Set repository variable `CITEDTRIP_PROD_CONFIG` to a JSON object with
  `settings` (non-secret key/value pairs) and `secrets` (list of secret key
  names without the prefix).
- Create each listed GitHub Secret as `CITEDTRIP_PROD_<KEY>`. Include only
  secrets you configure in the JSON `secrets` list.
- Keep `GTP_WEATHER_MODE` as a separate repository variable. Existing value
  `noncommercial` is used; missing or blank value falls back to that mode.

**Variables inside `CITEDTRIP_PROD_CONFIG.settings`**

`BRAVE_SEARCH_ENDPOINT`, `GTP_AUTH0_CLIENT_ID`, `GTP_AUTH0_ISSUER`,
`GTP_AUTH0_M2M_CLIENT_ID`, `GTP_AUTH0_MGMT_API_AUDIENCE`,
`GTP_AUTH0_PASSWORD_CONNECTION`, `GTP_AUTH_PUBLIC_ORIGIN`,
`GTP_BRAVE_REQUEST_LIMIT_DAILY`, `GTP_BRAVE_REQUEST_LIMIT_MONTHLY`,
`GTP_BRAVE_SEARCH_ALLOW_PERSISTENCE`, `GTP_CHAT_MAX_OUTPUT_TOKENS`,
`GTP_CHAT_MODEL`, `GTP_CHAT_OLLAMA_FALLBACK_MODEL`, `GTP_CHAT_PROVIDER`,
`GTP_COMPOSE_OLLAMA_BASE_URL`, `GTP_COORDINATOR_MAX_OUTPUT_TOKENS`,
`GTP_COORDINATOR_MODEL`, `GTP_COORDINATOR_OLLAMA_FALLBACK_MODEL`,
`GTP_COORDINATOR_PROVIDER`, `GTP_MODEL_PROVIDER`, `GTP_OLLAMA_FALLBACK_MODEL`,
`GTP_OPENAI_JSON_SCHEMA_MODELS`, `GTP_PLANNER_MAX_OUTPUT_TOKENS`,
`GTP_PLANNER_MODEL`, `GTP_PLANNER_OLLAMA_FALLBACK_MODEL`,
`GTP_PLANNER_PROVIDER`, `GTP_PORT`,
`GTP_PROVIDER_OUTPUT_TOKEN_LIMIT_DAILY`,
`GTP_PROVIDER_OUTPUT_TOKEN_LIMIT_MONTHLY`, `GTP_PROVIDER_TOKEN_LIMIT_DAILY`,
`GTP_PROVIDER_TOKEN_LIMIT_MONTHLY`, `GTP_TAVILY_REQUEST_LIMIT_DAILY`,
`GTP_TAVILY_REQUEST_LIMIT_MONTHLY`, `GTP_TRUSTED_PROXY_CIDRS`,
`GTP_TURN_GLOBAL_LIMIT_PER_HOUR`, `GTP_TURN_LIMIT_PER_HOUR`,
`LANGCHAIN_PROJECT`, `LANGCHAIN_TRACING_V2`, `LANGSMITH_ENDPOINT`,
`LANGSMITH_PROJECT`, `LANGSMITH_TRACING`, `LANGSMITH_WORKSPACE_ID`,
`OLLAMA_BASE_URL`, `OLLAMA_PULL_MODELS`,
`VISUAL_ENRICHMENT_TIMEOUT_SECONDS`, `VISUAL_ENRICHMENT_USER_AGENT`.

Required settings: `GTP_COORDINATOR_MODEL`, `GTP_PLANNER_MODEL`,
`GTP_CHAT_MODEL`, `GTP_AUTH_PUBLIC_ORIGIN`, and `GTP_OLLAMA_FALLBACK_MODEL`.
`GTP_WEATHER_MODE` is supplied separately, not in this settings list.

**Secrets (base key names; add `CITEDTRIP_PROD_` in GitHub)**

`OPENAI_API_KEY`, `TAVILY_API_KEY`, `BRAVE_SEARCH_API_KEY`,
`LANGSMITH_API_KEY`, `LANGCHAIN_API_KEY`, `GTP_OPEN_METEO_API_KEY`,
`GTP_SAVED_TOURS_POSTGRES_PASSWORD`, `GTP_AUTH0_CLIENT_SECRET`,
`GTP_AUTH0_M2M_CLIENT_SECRET`, `GTP_AUTH_SESSION_SECRET`.

Required secrets: `GTP_SAVED_TOURS_POSTGRES_PASSWORD`,
`GTP_AUTH_SESSION_SECRET`, and `TAVILY_API_KEY`. Also configure `OPENAI_API_KEY`
when any role uses OpenAI, `GTP_AUTH0_CLIENT_SECRET` when Auth0 client ID is set,
`GTP_AUTH0_M2M_CLIENT_SECRET` when M2M client ID is set, and
`GTP_OPEN_METEO_API_KEY` for commercial weather mode. Optional secrets can stay
out of the JSON list when unused.

Host-managed or derived keys are not entered in GitHub settings:
`GTP_DATA_DIR`, `GTP_DEPLOY_ENABLED`, `GTP_DEPLOY_ENV_FILE`,
`GTP_AUTH_DB_PATH`, `GTP_FRONTEND_DIST`, `GTP_PROVIDER_BUDGET_DB_PATH`,
`GTP_SAVED_TOURS_BACKEND`, `GTP_SAVED_TOURS_COOKIE_SECURE`,
`GTP_SAVED_TOURS_DB_PATH`, `GTP_SAVED_TOURS_POSTGRES_DATABASE`,
`GTP_SAVED_TOURS_POSTGRES_HOST`, `GTP_SAVED_TOURS_POSTGRES_PORT`,
`GTP_SAVED_TOURS_POSTGRES_USER`.

## Repository map

```text
frontend/                         React/Tailwind application
src/grounded_travel_planner/      runtime, graph, policies and web/UI adapters
src/utils/                        reusable helpers
tests/                            offline tests
docs/project-charter.md           active product requirements
docs/implementation-plan.md       delivery plan and evidence
docs/adr/                         accepted architecture decisions
PROJECT_STATUS.md                 current status, risks and next steps
```

## Further reading

- [Project charter](docs/project-charter.md)
- [Implementation plan](docs/implementation-plan.md)
- [Current status](PROJECT_STATUS.md)
- [Scope-reset learning log](docs/learning-log/2026-10-14-scope-reset.md)
- [Architecture decisions](docs/adr/)
- [Baseline environment](docs/experiments/baseline-environment.md)
- [Portable Codex workflow](docs/codex-workflow.md)

### Itinerary weather

An optional, read-only daily forecast appears on the active city itinerary
after planning finishes. It shows conditions, daily low/high and the maximum
chance of rain for up to 14 local calendar days (including today), when
available. The label names the city resolved by the provider. Ambiguous
destinations need a city plus country or region; the app does not guess a city,
forecast past dates, or extrapolate beyond the provider window. This is a city
forecast, not a stop-by-stop forecast or a safety advisory.

Weather defaults to Open-Meteo noncommercial mode when no mode is configured.
An explicitly empty value or off mode disables it. For commercial use, select
the commercial mode with a licensed key.
[Open-Meteo plans](https://open-meteo.com/en/pricing) distinguish these uses.
An enabled installation sends the destination city label for geocoding and
coordinates for weather, not the trip prompt, account, or list of stops.
Forecast failure does not block itinerary generation or saving. Saved
snapshots remain immutable and do not make forecast calls.
