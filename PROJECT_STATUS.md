# Project Status

Last updated: 2026-12-04

## Current product

Active scope is the city/place sightseeing planner in the [charter](docs/project-charter.md) and [implementation plan](docs/implementation-plan.md). React frontend and Python HTTP adapter are supported UI. Streamlit was removed on 2026-11-30. Visitors can create a limited anonymous preview; saved tours and other account-owned features still require verified account access. Live plans and conversations remain session-only (ADRs 0014–0016, 0021, 0025).

## Recent delivery

- 2026-12-04: Added guest itinerary preview before sign-in. Server bounds guest sessions and turns by trial session and normalized network identity, applies body and queue bounds, and atomically reserves conservative input plus maximum output tokens before every model call. Shared daily/monthly aggregates cover all roles, fallbacks and repairs; separate aggregates cap Tavily calls. Durable host-shared SQLite counters coordinate workers and restarts on one host. Saved-tour routes remain account-owned. Multi-host admission, trusted proxy ranges and live provider behavior remain unverified.

- 2026-12-04: Main-branch deployment now runs as a GitHub Actions job after hosted verification, on a designated self-hosted Apple Silicon Mac. The deploy script requires the host gate, verifies the workflow checkout matches the tested commit, and refuses dirty checkouts. Activation and live deployment remain pending; see ADR 0019.
- 2026-12-03: The current-trip editor now pairs its form with bilingual guidance on desktop and stacks on smaller screens. Revision progress uses the guidance area, keeping the itinerary in place while pending. The desktop create button is larger. Mocked browser verification passed 88 checks with six intentional viewport skips; frontend check/build and Python quality checks passed. The offline suite passed 314 tests with one optional PostgreSQL skip. Live and deployed behavior remain unverified.
- 2026-11-30: Coordinator, Planner and Chat provider requests now allow 120 seconds with OpenAI and Ollama. Targeted adapter/fallback checks passed; full offline verification: 314 passed, one optional PostgreSQL test skipped. Live timeout behavior is unverified.
- 2026-11-30: Chat place additions and replacements now use a typed single-place Planner patch, then reconstruct and validate the full plan. Explicit day/time requests are enforced. Offline verification: 314 passed, one optional PostgreSQL skip; Python quality checks passed. Live model latency and Hà Giang behavior remain unverified.
- 2026-11-30: Chat start-date revisions now carry the requested date; in-place place replacement accepts a stable entry ID. A sourced, named rice-terrace stop can satisfy a generic Vietnamese terrace request. Offline verification: 312 passed, one optional PostgreSQL skip; Python quality checks passed. Live Hà Giang behavior remains unverified.
- 2026-11-30: Removed Streamlit pages, dedicated tests/fixtures, launch instruction and dependency. Shared graph diagram and background runner remain for FastAPI.
- 2026-11-30: React trip selector warns before past-date requests. Cancel preserves plan and sends no request.
- 2026-11-29: Same-destination date/day-count changes revise current trip; destination change starts new trip. Revisions retain stops where possible and validate before commit.
- 2026-11-29: Structured itinerary updates show session-owned stage progress; existing plan remains visible while pending.

Latest recorded verification: 324 Python tests passed, one optional PostgreSQL test skipped; isort, Black, flake8, Ruff and diff checks passed. Frontend check/build passed; mocked Playwright passed 93 checks with seven intentional mobile-project skips. Live provider behavior, trusted proxy handling, multi-host admission and deployed behavior remain unverified. See [current learning log](docs/learning-log/2026-10-14-scope-reset.md).

## Snapshot and risks

- Local Ollama is final model fallback; thinking disabled. Empty, thinking-only, truncated and invalid structured output fail safely, preserving prior plan. Offline checks do not establish live workload behavior.
- Opening hours remain unverified unless supported by search results. Live model, Tavily and LangSmith behavior needs separate credentialed verification.
- Session state clears on app recreation. Process-local request limits reset on restart and do not coordinate replicas.
- Guest network limits use a process-local keyed digest. Configure only trusted proxy ranges in protected runtime settings; without trusted client-IP forwarding, a shared proxy address groups visitors together.
- Storage recovery and deployed administrator settings edits remain unverified.

## Remaining acceptance

Track live/deployed acceptance, provider behavior, account flows, recovery and administrator settings against the [implementation plan](docs/implementation-plan.md). Follow migration, backup and deployment gates before production rollout.

## Canonical records

- [Project charter](docs/project-charter.md)
- [Implementation plan](docs/implementation-plan.md)
- [Current learning log](docs/learning-log/2026-10-14-scope-reset.md)
- [Progress summary](docs/progress/roadmap-progress.json) · [Roadmap](docs/roadmap.html)
- [Accepted ADR index](docs/adr/README.md)
