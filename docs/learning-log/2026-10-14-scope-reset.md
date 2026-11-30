# Learning Log — Scope Reset (2026-10-14 onward)

This log summarizes durable decisions and recent delivery. The [charter](../project-charter.md), [implementation plan](../implementation-plan.md) and accepted [ADRs](../adr/README.md) define current requirements. Detailed verification is recorded in CI/browser artifacts; this file and [status](../../PROJECT_STATUS.md) are concise indexes, not proof beyond the cited results.

## Current scope and architecture

- City/place sightseeing planner; React frontend and thin Python HTTP adapter. Streamlit removed from supported product and code on 2026-11-30.
- LangGraph runtime has Coordinator, Planner and Chat. Planner proposes plan changes; Chat cannot mutate. Search runs only through shared Tavily node; max two shared calls per turn. Session state is isolated, bounded and distinct from LangSmith observability.
- User-approved validated tour snapshots persist in owner-scoped PostgreSQL/SQLite storage and remain read-only. Locale is session-scoped; switching language preserves plan and pending work.
- Product invariants: grounded recommendations, real source references, labeled estimates, schedule validation, commit only valid candidates, preserve old plan on failure, bounded processing and no secrets in traces/logs. See charter and ADRs 0004, 0009, 0011, 0012.

## Recent decisions and delivery

- **2026-11-30 — Streamlit removal:** Removed pages, dedicated tests/fixtures, launch instruction and dependency; retained shared graph diagram/background runner used by FastAPI. React is the supported UI. Verification: 309 Python tests passed, one optional PostgreSQL skip; Python quality checks, lock validation, package build and frontend check/build passed. Live/deployed behavior not tested.
- **2026-11-30 — Past-date warning:** React trip selector confirms before sending a request or resetting session for dates before browser-local today. Cancel preserves state. 88 mocked Playwright checks passed; six duplicate viewport checks skipped. Frontend check/build passed; live/deployed behavior not tested.
- **2026-11-29 — Itinerary revisions:** Same-destination date/day-count edits revise current plan and retain stops where possible; destination change starts a new trip. Candidate validation preserves current plan on failure. 311 offline tests and 76 mocked browser checks passed (six duplicate viewport skips); live provider/Auth0/deployment not tested.
- **2026-11-29 — Progress:** Structured itinerary revisions show session-owned stage progress while prior plan remains visible. 314 offline tests and 78 mocked browser checks passed (six duplicate viewport skips); live providers/Auth0/deployment not tested.
- **2026-11-26 — Ollama output handling:** User selected Ollama as final fallback and requested thinking disabled. Invalid/empty/truncated structured output fails safely and preserves prior plan; no retry beyond final fallback. Verification: 294 offline tests passed, one optional PostgreSQL skip; Python quality and diff checks passed. Synthetic probe showed `think=False`; this is not deployed-app acceptance.
- **2026-11-23 — 14-day trips:** User authorized 1–14 day support, with a grounded stop each day initially. 271 offline tests and 48 mocked browser checks passed (two duplicate viewport skips); live output/latency not verified.
- **2026-11-21 — Runtime settings:** Active admins can configure model/runtime parameters; each turn uses immutable settings snapshot. 267 offline tests passed, optional PostgreSQL archive test skipped; PostgreSQL migration, live providers, Auth0 and deployment not verified. See ADR 0024.
- **2026-11-15 to 2026-11-17 — Accounts and deployment:** www.citedtrip.app selected; Auth0 account ownership, admin access/usage, Cloudflare ingress and local Compose setup recorded in ADRs 0016, 0021–0023 and deployment records. Local checks do not prove public callback or deployed user flows.

## Ongoing risks

- Search quality/opening hours depend on provider evidence; do not claim unverified facts.
- Offline and mocked checks do not establish live model, Tavily, LangSmith, Auth0 or deployed behavior.
- App recreation clears session-only plans/chat/pending turns. Process-local quotas reset on restart and do not coordinate replicas.
- PostgreSQL settings backup/restore and deployed admin settings edits remain unverified.

## Historical material

Pre-reset POC logs are summarized in [week 00](week-00.md) and [week 01](week-01.md); they are not current acceptance criteria. Cross-machine workflow notes: [2026-11-08](2026-11-08-codex-workflow.md). Older implementation detail is superseded by accepted ADRs and the implementation plan.
