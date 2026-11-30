# Project Status

Last updated: 2026-11-30

## Current product

Active scope is the city/place sightseeing planner in the [charter](docs/project-charter.md) and [implementation plan](docs/implementation-plan.md). React frontend and Python HTTP adapter are supported UI. Streamlit was removed on 2026-11-30. Live plans and conversations are session-only; explicitly saved validated tours use owner-scoped storage (ADRs 0014–0016, 0021).

## Recent delivery

- 2026-11-30: Removed Streamlit pages, dedicated tests/fixtures, launch instruction and dependency. Shared graph diagram and background runner remain for FastAPI.
- 2026-11-30: React trip selector warns before past-date requests. Cancel preserves plan and sends no request.
- 2026-11-29: Same-destination date/day-count changes revise current trip; destination change starts new trip. Revisions retain stops where possible and validate before commit.
- 2026-11-29: Structured itinerary updates show session-owned stage progress; existing plan remains visible while pending.

Latest recorded verification is for the Streamlit removal: 309 Python tests passed, one optional PostgreSQL test skipped; Python quality checks, lock validation, package build and frontend check/build passed. Live providers, Auth0 and deployed behavior were not tested. Browser evidence for the past-date warning: 88 mocked checks passed, six duplicate viewport checks skipped. See [current learning log](docs/learning-log/2026-10-14-scope-reset.md).

## Snapshot and risks

- Local Ollama is final model fallback; thinking disabled. Empty, thinking-only, truncated and invalid structured output fail safely, preserving prior plan. Offline checks do not establish live workload behavior.
- Opening hours remain unverified unless supported by search results. Live model, Tavily and LangSmith behavior needs separate credentialed verification.
- Session state clears on app recreation. Process-local request limits reset on restart and do not coordinate replicas.
- PostgreSQL settings backup/restore and deployed administrator settings edits remain unverified.

## Remaining acceptance

Track live/deployed acceptance, provider behavior, Auth0 flows, backup/restore and administrator settings against the [implementation plan](docs/implementation-plan.md). Follow migration, backup and deployment gates before production rollout.

## Canonical records

- [Project charter](docs/project-charter.md)
- [Implementation plan](docs/implementation-plan.md)
- [Current learning log](docs/learning-log/2026-10-14-scope-reset.md)
- [Progress summary](docs/progress/roadmap-progress.json) · [Roadmap](docs/roadmap.html)
- [Accepted ADR index](docs/adr/README.md)
