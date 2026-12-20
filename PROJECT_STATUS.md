# Project Status

Last updated: 2026-12-20

## Current product

Active scope is the city/place sightseeing planner in the [charter](docs/project-charter.md) and [implementation plan](docs/implementation-plan.md). React frontend and Python HTTP adapter are supported UI. Streamlit was removed on 2026-11-30. Visitors can create a limited session-only preview before sign-in; saved tours and account-owned features require verified access. Live plans and conversations remain session-only; explicitly saved validated tours use owner-scoped storage (ADRs 0014–0016, 0021, 0025).

## Recent delivery

- 2026-12-20: The multi-city form synchronizes the trip length when the
  allocation changes. If the allocation exceeds the selected total or
  trip limit, an inline warning appears and the form cannot submit.
  The allocation editor uses numbered destination cards, compact date ranges,
  and a separate total with a warning beside the submit action.

- 2026-12-19: The remaining shared search call covers both missing-day
  cities and named stops without evidence. The source check recognizes
  verified alternative attraction names only with matching city evidence.
  The confirmed allocation and one-repair/two-search limits remain unchanged.

- 2026-12-15: Keep matching returned citations and discard unrelated returned
  links when an attraction has independent support. If no retained source
  supports hours, mark them unverified. Source-only repairs patch flagged
  stops without rewriting unaffected schedule entries.

- 2026-12-15: Route checks recognize known Vietnamese/English attraction
  aliases when trusted source text also supports the assigned city. Source URLs
  and unrelated places remain rejected.

- 2026-12-15: Three or more comma-separated destinations form an ordered route.
  Incomplete trips target the cities assigned to missing days within the
  existing shared search budget before the single repair. If any day
  still lacks a sourced stop, report those day numbers and preserve the current
  itinerary rather than printing an uncommitted draft.

- 2026-12-15: Multi-city requests now require an explicit city association for
  stops, exact coverage of entered route places, route order, and an even
  contiguous city-day distribution before commit. Returned evidence must
  mention both each stop and its city. Missing coverage enters the existing
  bounded Planner repair path; multiple sourced stops may share a day. Offline
  verification passed 391 tests with one optional PostgreSQL skip; Python
  quality checks passed. Live model and source relevance were not tested.

- 2026-12-14: Added an opt-in GitHub Actions source for production app
  configuration, separate from local development. Deployment validates the
  selected configuration before replacing the app and keeps the last healthy
  settings for rollback. Host-local deployment remains the default.

- 2026-12-14: Added an opt-in Open-Meteo daily city forecast to active
  itineraries in Vietnamese and English. The forecast loads separately from
  planning, uses local calendar dates, and shows unavailable or out-of-window
  data without blocking review or saving. Saved snapshots remain unchanged.
  Tested with fixtures; live provider behavior was not verified.

- 2026-12-11: Implemented the P0/P1 planner UI improvements and mocked
  review-to-save flow from the UI/UX plan. Schedule validation and source-link
  presence now have separate labels based on the canonical plan and its actual
  references; mobile chat collision checks include visible headings and
  controls; chat replies show returned turn status; and trip-edit examples
  cover supported operations. Frontend check/build passed, and mocked
  Playwright passed 107 checks with nine intentional mobile-project skips.
  Screenshots were reviewed at 390 and 1440 px in both themes. Live source
  quality, account ownership and deployed behavior remain unverified.

- 2026-12-11: Softened interface motion after review. Chat and guide entrance
  animations now take longer; hover lift is smaller and slower. Reduced-motion
  preference now disables transitions and animations across controls. Frontend
  check/build passed; mocked Playwright passed 99 checks with nine intentional
  mobile-project skips, including motion reversal and reduced-motion coverage.

- 2026-12-11: Added accessible bilingual light/dark theme controls across the
  public landing and planner. Theme follows system preference on first visit,
  then persists as a browser preference. Responsive screenshots were reviewed
  at 390, 768, 1024 and 1440 px. Frontend check/build passed; mocked Playwright
  passed 97 checks with nine intentional mobile-project skips. Live account,
  provider and deployed behavior were not tested.

- 2026-12-07: Added Brave Search beside Tavily behind one shared search tool
  group. Tavily stays primary; once opted in, Brave contributes distinct
  sources even if Tavily has enough URLs. Confirm saved-tour storage rights
  before enabling Brave. Results preserve search provenance.
  Daily/monthly limits and guest/account usage are tracked per provider.
  Live provider behavior remains unverified.
- 2026-12-04: Added guest itinerary preview before sign-in. Server bounds guest sessions and turns by trial session and normalized network identity, applies body and queue bounds, and atomically reserves conservative input plus maximum output tokens before every model call. Shared daily/monthly aggregates cover all roles, fallbacks and repairs; separate aggregates cap Tavily calls. Durable host-shared SQLite counters coordinate worker processes and restarts on one host. Saved-tour routes remain account-owned. Multi-host admission, trusted proxy ranges and live provider behavior remain unverified.
- 2026-12-04: Added protected bilingual Usage & Limits administration on PR #70. It shows reserved model tokens and Tavily calls by guest/account context, global used/remaining and denials, and offers bounded guest pause, network/session/turn and aggregate provider quotas. SQLite settings/audit record actor, time and old/new values; changes apply on later admissions across workers sharing the host store. Old counters remain combined; denial counts remain global. Verification: 329 offline tests passed with one optional PostgreSQL skip; isort, Black, flake8 and Ruff passed; frontend check/build passed; Playwright passed 95 checks with seven intentional mobile viewport skips. Live account, provider and deployed behavior remain unverified.

- 2026-12-04: The current-trip editor shows a decorative folded map with a dashed trail and destination pin. The bilingual chat/save tip now sits below the AI result (or above the itinerary when there is no result); pending progress still does not move the itinerary.

- 2026-12-04: Main-branch deployment now runs as a GitHub Actions job after hosted verification, on a designated self-hosted Apple Silicon Mac. The deploy script requires the host gate, verifies the workflow checkout matches the tested commit, and refuses dirty checkouts. Activation and live deployment remain pending; see ADR 0019.
- 2026-12-04: Fixed the runtime image startup failure exposed by main deploy run 47326659935. The provider-admission SQLite file now uses an app-owned path backed by a persistent Compose volume. The old image reproduced a `PermissionError` creating `/app/.local` as the non-root app user; the fixed image reached Docker `healthy` and returned HTTP 200 with safe local SQLite test settings. Offline suite: 330 passed, one optional PostgreSQL test skipped; Python quality checks passed. No production deployment was performed.
- 2026-12-03: The current-trip editor now pairs its form with bilingual guidance on desktop and stacks on smaller screens. Revision progress uses the guidance area, keeping the itinerary in place while pending. The desktop create button is larger. Mocked browser verification passed 88 checks with six intentional viewport skips; frontend check/build and Python quality checks passed. The offline suite passed 314 tests with one optional PostgreSQL skip. Live and deployed behavior remain unverified.
- 2026-11-30: Coordinator, Planner and Chat provider requests now allow 120 seconds with OpenAI and Ollama. Targeted adapter/fallback checks passed; full offline verification: 314 passed, one optional PostgreSQL test skipped. Live timeout behavior is unverified.
- 2026-11-30: Chat place additions and replacements now use a typed single-place Planner patch, then reconstruct and validate the full plan. Explicit day/time requests are enforced. Offline verification: 314 passed, one optional PostgreSQL skip; Python quality checks passed. Live model latency and Hà Giang behavior remain unverified.
- 2026-11-30: Chat start-date revisions now carry the requested date; in-place place replacement accepts a stable entry ID. A sourced, named rice-terrace stop can satisfy a generic Vietnamese terrace request. Offline verification: 312 passed, one optional PostgreSQL skip; Python quality checks passed. Live Hà Giang behavior remains unverified.
- 2026-11-30: Removed Streamlit pages, dedicated tests/fixtures, launch instruction and dependency. Shared graph diagram and background runner remain for FastAPI.
- 2026-11-30: React trip selector warns before past-date requests. Cancel preserves plan and sends no request.
- 2026-11-29: Same-destination date/day-count changes revise current trip; destination change starts new trip. Revisions retain stops where possible and validate before commit.
- 2026-11-29: Structured itinerary updates show session-owned stage progress; existing plan remains visible while pending.

Latest verification: the most recent recorded Python suite passed 324 tests with one optional PostgreSQL test skipped; isort, Black, flake8 and Ruff passed. The 2026-12-11 frontend check/build passed, and mocked Playwright passed 107 checks with nine intentional mobile-project skips. Live provider calls, source quality, account ownership, trusted proxy handling, multi-host admission and deployed behavior remain unverified. See [current learning log](docs/learning-log/2026-10-14-scope-reset.md).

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
