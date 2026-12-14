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

The `main` push workflow deploys the app service only after hosted verification
passes. The deploy job requires an online Apple Silicon Mac runner registered
with the `grounded-travel-planner-deploy` label. That host must have Docker
Desktop available, its protected deployment configuration and persistent data
ready, and the local deployment gate enabled. PostgreSQL must already be
healthy; deployments do not start or recreate the database or run migrations.
The deploy job uses the exact verified commit and refuses a dirty or mismatched
workflow checkout. If the runner is unavailable, the job remains queued.

Before enabling the runner, stop and remove the legacy polling LaunchAgent so
it cannot race the event-triggered deployment. Keep all host configuration out
of GitHub Actions and the repository. App recreation clears session-only trip
and conversation state. See [ADR 0019](docs/adr/0019-macos-ci-cd.md).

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

Weather is off when `GTP_WEATHER_MODE` is blank. The deployed Mac update
command defaults to `noncommercial`; use it only where noncommercial access is
eligible. For commercial use, provide a licensed Open-Meteo key.
[Open-Meteo plans](https://open-meteo.com/en/pricing) distinguish these uses.
An enabled installation sends the destination city label for geocoding and
coordinates for weather, not the trip prompt, account, or list of stops.
Forecast failure does not block itinerary generation or saving. Saved
snapshots remain immutable and do not make forecast calls.

On the deployed Apple Silicon Mac, run without an argument to select
`noncommercial`:

```bash
bash scripts/set_weather_mode_macos.sh
```

Pass a mode to override that default:

```bash
bash scripts/set_weather_mode_macos.sh off
bash scripts/set_weather_mode_macos.sh noncommercial
bash scripts/set_weather_mode_macos.sh commercial
```

The script reads existing host-local deploy config (or `GTP_DEPLOY_CONFIG`),
updates the protected deployment environment file, and recreates only the
Compose app service using its current image; it does not build or deploy a new
image. `off` stores a blank value. `commercial` requires a licensed Open-Meteo
API key already present in the host environment. The host needs Docker Desktop
and a running PostgreSQL data directory. App recreation clears live trip and
conversation sessions. The script does not display the selected mode or
environment file contents.
