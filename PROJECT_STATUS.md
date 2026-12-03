# Project Status

Last updated: 2026-12-03

## Current product

Active scope is the city/place sightseeing planner in the [charter](docs/project-charter.md) and [implementation plan](docs/implementation-plan.md). React frontend and Python HTTP adapter are supported UI. Streamlit was removed on 2026-11-30. Live plans and conversations are session-only; explicitly saved validated tours use owner-scoped storage (ADRs 0014–0016, 0021).

## Recent delivery

- 2026-12-03: Planner repair now gets explicit instructions to resolve known opening-hours conflicts by moving visits inside verified daily windows. Regression verification: 315 tests passed, one optional PostgreSQL test skipped; isort, Black, flake8 and Ruff passed. Live provider behavior remains unverified.

- 2026-12-03: Replaced current-trip editor instructions with existing map/compass artwork on tablet and desktop; phones hide the artwork. Revision progress stays visible on phones without shifting the current plan. After itinerary creation, chat explains how to add or edit stops, days and times. Frontend check/build passed; mocked Playwright passed 89 checks with seven intentional viewport skips; Python suite passed 314 tests with one optional PostgreSQL skip; Python quality checks passed. Live and deployed behavior remain unverified.
- 2026-12-03 (earlier iteration): The current-trip editor briefly paired its form with bilingual guidance and enlarged the desktop create button. A later update replaced that guidance with map/compass artwork and kept phone progress visible. Earlier verification passed 88 browser checks with six intentional viewport skips and 314 tests with one optional PostgreSQL skip.
- 2026-11-30: Coordinator, Planner and Chat provider requests now allow 120 seconds with OpenAI and Ollama. Targeted adapter/fallback checks passed; full offline verification: 314 passed, one optional PostgreSQL test skipped. Live timeout behavior is unverified.
- 2026-11-30: Chat place additions and replacements now use a typed single-place Planner patch, then reconstruct and validate the full plan. Explicit day/time requests are enforced. Offline verification: 314 passed, one optional PostgreSQL skip; Python quality checks passed. Live model latency and Hà Giang behavior remain unverified.
- 2026-11-30: Chat start-date revisions now carry the requested date; in-place place replacement accepts a stable entry ID. A sourced, named rice-terrace stop can satisfy a generic Vietnamese terrace request. Offline verification: 312 passed, one optional PostgreSQL skip; Python quality checks passed. Live Hà Giang behavior remains unverified.
- 2026-11-30: Removed Streamlit pages, dedicated tests/fixtures, launch instruction and dependency. Shared graph diagram and background runner remain for FastAPI.
- 2026-11-30: React trip selector warns before past-date requests. Cancel preserves plan and sends no request.
- 2026-11-29: Same-destination date/day-count changes revise current trip; destination change starts new trip. Revisions retain stops where possible and validate before commit.
- 2026-11-29: Structured itinerary updates show session-owned stage progress; existing plan remains visible while pending.

Latest recorded verification is for the Chat place patch: 314 Python tests passed, one optional PostgreSQL test skipped; isort, Black, flake8 and Ruff passed. Live provider latency, LangSmith trace timing, and deployed behavior were not verified. Browser evidence for the past-date warning: 88 mocked checks passed, six duplicate viewport checks skipped. See [current learning log](docs/learning-log/2026-10-14-scope-reset.md).

## Snapshot and risks

- Local Ollama is final model fallback; thinking disabled. Empty, thinking-only, truncated and invalid structured output fail safely, preserving prior plan. Offline checks do not establish live workload behavior.
- Opening hours remain unverified unless supported by search results. Live model, Tavily and LangSmith behavior needs separate credentialed verification.
- Session state clears on app recreation. Process-local request limits reset on restart and do not coordinate replicas.
- Storage recovery and deployed administrator settings edits remain unverified.

## Remaining acceptance

Track live/deployed acceptance, provider behavior, account flows, recovery and administrator settings against the [implementation plan](docs/implementation-plan.md). Follow migration, backup and deployment gates before production rollout.

## Canonical records

- [Project charter](docs/project-charter.md)
- [Implementation plan](docs/implementation-plan.md)
- [Current learning log](docs/learning-log/2026-10-14-scope-reset.md)
- [Progress summary](docs/progress/roadmap-progress.json) · [Roadmap](docs/roadmap.html)
- [Accepted ADR index](docs/adr/README.md)
