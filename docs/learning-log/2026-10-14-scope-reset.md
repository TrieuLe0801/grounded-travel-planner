# Learning Log — Scope Reset (2026-10-14 onward)

This log summarizes durable decisions and recent delivery. The [charter](../project-charter.md), [implementation plan](../implementation-plan.md) and accepted [ADRs](../adr/README.md) define current requirements. Detailed verification is recorded in CI/browser artifacts; this file and [status](../../PROJECT_STATUS.md) are concise indexes, not proof beyond the cited results.

## Current scope and architecture

- City/place sightseeing planner; React frontend and thin Python HTTP adapter. Streamlit removed from supported product and code on 2026-11-30.
- LangGraph runtime has Coordinator, Planner and Chat. Planner proposes plan changes; Chat cannot mutate. Search runs only through shared Tavily node; max two shared calls per turn. Session state is isolated, bounded and distinct from LangSmith observability.
- User-approved validated tour snapshots persist in owner-scoped PostgreSQL/SQLite storage and remain read-only. Locale is session-scoped; switching language preserves plan and pending work.
- Product invariants: grounded recommendations, real source references, labeled estimates, schedule validation, commit only valid candidates, preserve old plan on failure, bounded processing and no secrets in traces/logs. See charter and ADRs 0004, 0009, 0011, 0012.

## Recent decisions and delivery

- **2026-12-15 — Targeted evidence repair:** Only returned citations with
  matching venue and city survive when at least one supports a stop. Unknown
  URLs still block commit. Use the existing bounded repair for source-only
  issues, ignore edits outside flagged stops, and report unresolved stop/day
  pairs without showing an uncommitted draft.

- **2026-12-15 — Bilingual route evidence:** Trusted excerpts for Hanoi Train
  Street, Hoa Lu Ancient Capital, and Mua Cave now match their Vietnamese labels
  in the corresponding city. Do not treat district names, untrusted
  descriptions, or a different city as proof. Replay the seven-day case in tests.

- **2026-12-15 — Incomplete itinerary recovery:** Use remaining search capacity
  for route destinations assigned to missing days or absent from evidence.
  A generic mention does not rule out searching a city with missing days.
  Three or more comma-separated labels are treated as an ordered route. Keep the same
  provenance, route, and day checks after repair. If the candidate still fails
  day coverage, show the missing day numbers and do not generate draft text that
  could be mistaken for a committed plan.

- **2026-12-15 — Multi-city itinerary validation:** Schedule stops now carry
  an optional explicit city. Route requests with explicit separators require
  exact coverage of entered city/place labels, route order, and an even ordered
  distribution of city day blocks. Multiple stops can share a day. Each
  returned source must mention both its stop and assigned city; missing or
  mismatched evidence blocks commit. Coverage failures use the existing bounded
  Planner repair. Offline verification passed 391 tests with one optional
  PostgreSQL skip; Python quality checks passed. Live model output and source
  relevance were not tested.

- **2026-12-11 — Planner UI improvements:** The mobile chat launcher checks
  visible headings and controls as well as form/save actions, and chat close
  restores focus. The itinerary cover distinguishes schedule validation from
  source-link presence using the current plan's actual references; it does not
  claim source coverage or accuracy. Chat examples cover supported trip edits,
  and replies show returned committed/rejected/unchanged/provider-error status.
  The mocked create/edit/review/explicit-save path verifies a read-only saved
  snapshot retains its sources. Frontend check/build passed; mocked Playwright
  passed 107 checks with nine intentional mobile-project skips. Layout checks
  covered 390, 768, 1024 and 1440 px; screenshots were reviewed at 390 and
  1440 px in light and dark themes. Live source quality, account ownership and
  deployed behavior remain unverified.

- **2026-12-11 — Softer interface motion:** Slowed chat and guide entrances,
  reduced the guide-card hover lift, and disabled transitions and animations
  when reduced motion is requested. Frontend check/build passed; 99 Playwright
  checks passed with nine intentional mobile-project skips. Coverage checked
  motion reversal, focus retention and reduced-motion behavior.

- **2026-12-11 — Light and dark themes:** Added bilingual theme toggles to the
  public landing and planner. First visit follows the operating-system theme;
  the selected theme persists in browser storage. Mocked screenshots were
  inspected at 390, 768, 1024 and 1440 px. Frontend check/build passed; 97
  Playwright checks passed with nine intentional mobile-project skips. Live
  account, provider and deployed behavior were not tested.

- **2026-12-07 — Brave Search provider:** Added Brave alongside Tavily under
  one shared `search_tools` graph node. When enabled after confirming storage
  rights, Brave complements Tavily with results from different sites even
  when Tavily fills the result slots. Provider limits and usage counts are
  independent. Live provider behavior remains unverified.

- **2026-12-04 — Runtime image health failure:** Main deploy run 47326659935
  built but its new app container exited during startup, and the deploy script
  restored the prior image. Reproducing the image with safe local settings
  identified a `PermissionError`: provider admission defaulted to
  `/app/.local/provider_admission.sqlite`, which the non-root app user could
  not create. The runtime image now owns a dedicated writable data directory,
  and Compose persists it in a named volume. The fixed image reached Docker
  `healthy` and returned HTTP 200 with local SQLite settings. Offline suite:
  330 passed, one optional PostgreSQL test skipped; Python quality checks
  passed. Production was not redeployed.

- **2026-12-04 — Administrator guest usage controls:** PR #70 adds a bilingual
  Usage & Limits view, protected admin endpoints, server-bounded guest and
  aggregate provider quotas, durable host-shared settings/audit, and immediate
  per-admission reload across workers on one host. New model-token and Tavily
  reservations separate guest from authenticated turns without retaining
  account IDs; global quota denials stay un-attributed. Reserved amounts are
  estimates, not provider invoice cost. Older admission rows remain combined.
  Verification: 329 offline tests passed with one optional PostgreSQL skip;
  isort, Black, flake8, Ruff and frontend check/build passed; mocked Playwright
  passed 95 checks with seven intentional mobile-project skips. Live account,
  provider, proxy and deployed behavior remain unverified.

- **2026-12-04 — Provider budget audit:** Replaced per-turn output-only
  reservation with per-call admission. Model requests reserve conservative
  input plus maximum output tokens; each Tavily request reserves one unit.
  SQLite transactions make daily/monthly aggregate reservations atomic across
  workers on one host and preserve totals across restart. Over-budget model and
  Tavily tests confirm provider calls stay at zero. Full offline verification:
  324 passed, one optional PostgreSQL skip; isort, Black, flake8 and Ruff
  passed. Separate hosts still need a shared transactional store.

- **2026-12-04 — Guest preview and provider admission:** Visitors can create
  and chat about a session-only preview before sign-in. Preview is limited to
  three days and three planning interactions; saved tours and account-owned
  features still require verified access. The server applies session and
  network quotas, bounded request bodies and queue capacity, per-call timeouts,
  and atomic provider admission. Each model call reserves a conservative input
  bound and maximum output tokens; one durable host-shared daily/monthly
  aggregate covers all roles, fallback attempts and repairs. Tavily calls have
  a separate aggregate cap. Network keys use normalized IPv4/IPv6 prefixes and
  an ephemeral keyed digest. Forwarded address chains are accepted only from
  explicitly trusted proxies. Full offline verification passed 324 tests with
  one optional PostgreSQL skip; Python quality checks passed. Frontend check
  and build passed; mocked Playwright passed 93 checks with seven intentional
  mobile-project skips. Live provider calls, proxy configuration, multi-host
  budget sharing and deployment were not tested. Host-local counters cannot
  coordinate separate hosts. Shared proxies can group visitors unless trusted
  client addresses are available.

- **2026-12-04 — Trip revision illustration:** Use an abstract folded map with
  a dashed trail and pin, not a geographic route. Put the bilingual chat/save
  tip under the turn result and keep contextual guidance by the form action.
  The pending overlay still leaves the existing itinerary in place. Verified
  with mocked Chromium on desktop and mobile; deployed behavior was not checked.

- **2026-12-04 — Event-triggered Mac deployment:** A `main` push deploys only after the same workflow's hosted verification succeeds, using a designated self-hosted Apple Silicon runner. The deploy script requires the local gate and refuses dirty or commit-mismatched GitHub workspaces; it retains the existing app-only health-check/rollback and database/schema gates. Activation remains pending runner registration, protected host configuration and disabling the legacy poller. No live deployment was run.
- **2026-12-03 — Trip editor layout and progress:** The current-trip form now has concise bilingual guidance beside it on desktop and stacks on smaller screens. Revision progress occupies the guidance area without moving the itinerary; the desktop create button is larger. A browser probe found a 154.4 px plan shift before the change, and the reduced-motion geometry regression passed afterward on desktop and mobile. Mocked Playwright passed 88 checks with six intentional viewport skips; frontend check/build, 314 offline tests with one optional PostgreSQL skip, and Python quality checks passed. Live account, provider and deployed behavior were not tested.
- **2026-11-30 — Model request timeout:** Each Coordinator, Planner and Chat request allows up to 120 seconds through OpenAI or Ollama. This is per provider request, not a total turn deadline; output limits, retries, fallback and graph bounds stay unchanged. Offline verification: 314 passed, one optional PostgreSQL skip; adapter/fallback checks and Python quality checks passed. Live timeout behavior remains unverified.
- **2026-11-30 — Chat place patch proposals:** Add and replace now ask Planner for a typed single-place patch, then reconstruct a full candidate while preserving unaffected entries; replacement keeps target ID and schedule. Explicit day/time requests are enforced. Existing grounding, validation, search and repair limits remain. Verification: 314 tests passed, one optional PostgreSQL test skipped; isort, Black, flake8 and Ruff passed. LangSmith trace timing and live provider latency remain unverified.
- **2026-11-30 — Chat itinerary edits:** Chat start-date changes now reach Planner as a revised trip request. Replacement validation distinguishes a retained entry ID from the old place name. A sourced terrace location with a more specific name can satisfy the request “ruộng bậc thang”. The three regression seams passed; the full offline suite passed 312 tests with one optional PostgreSQL skip, and Python quality checks passed. The reported live Hà Giang failure and provider behavior remain unverified.
- **2026-11-30 — Streamlit removal:** Removed pages, dedicated tests/fixtures, launch instruction and dependency; retained shared graph diagram/background runner used by FastAPI. React is the supported UI. Verification: 309 Python tests passed, one optional PostgreSQL skip; Python quality checks, lock validation, package build and frontend check/build passed. Live/deployed behavior not tested.
- **2026-11-30 — Past-date warning:** React trip selector confirms before sending a request or resetting session for dates before browser-local today. Cancel preserves state. 88 mocked Playwright checks passed; six duplicate viewport checks skipped. Frontend check/build passed; live/deployed behavior not tested.
- **2026-11-29 — Itinerary revisions:** Same-destination date/day-count edits revise current plan and retain stops where possible; destination change starts a new trip. Candidate validation preserves current plan on failure. 311 offline tests and 76 mocked browser checks passed (six duplicate viewport skips); live provider/account/deployment behavior not tested.
- **2026-11-29 — Progress:** Structured itinerary revisions show session-owned stage progress while prior plan remains visible. 314 offline tests and 78 mocked browser checks passed (six duplicate viewport skips); live providers/account/deployment behavior not tested.
- **2026-11-26 — Ollama output handling:** User selected Ollama as final fallback and requested thinking disabled. Invalid/empty/truncated structured output fails safely and preserves prior plan; no retry beyond final fallback. Verification: 294 offline tests passed, one optional PostgreSQL skip; Python quality and diff checks passed. Synthetic probe showed `think=False`; this is not deployed-app acceptance.
- **2026-11-23 — 14-day trips:** User authorized 1–14 day support, with a grounded stop each day initially. 271 offline tests and 48 mocked browser checks passed (two duplicate viewport skips); live output/latency not verified.
- **2026-11-21 — Runtime settings:** Active admins can configure model/runtime parameters; each turn uses immutable settings snapshot. 267 offline tests passed, optional PostgreSQL archive test skipped; storage migration, live providers, account flows and deployment not verified. See ADR 0024.
- **2026-11-15 to 2026-11-17 — Accounts and deployment:** Public ingress, account ownership and administrator access decisions are recorded in the accepted ADRs. Local checks do not prove deployed account flows.

## Ongoing risks

- Search quality/opening hours depend on provider evidence; do not claim unverified facts.
- Offline and mocked checks do not establish live model, Tavily, LangSmith, account flows or deployed behavior.
- App recreation clears session-only plans/chat/pending turns. Process-local quotas reset on restart and do not coordinate replicas.
- Storage recovery and deployed admin settings edits remain unverified.

## Historical material

Pre-reset POC logs are summarized in [week 00](week-00.md) and [week 01](week-01.md); they are not current acceptance criteria. Cross-machine workflow notes: [2026-11-08](2026-11-08-codex-workflow.md). Older implementation detail is superseded by accepted ADRs and the implementation plan.
