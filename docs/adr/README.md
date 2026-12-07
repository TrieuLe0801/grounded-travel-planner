# Architecture Decision Records

The active product/runtime scope is defined by ADR 0004 and the current
[charter](../project-charter.md). Preserve superseded records as history.

| Record | Status |
|---|---|
| [0001 — Python development tooling](0001-python-development-tooling.md) | Accepted for tooling; runtime references updated by 0004 |
| [0002 — Three-week POC](0002-three-week-poc-scope.md) | Superseded by 0004 |
| [0003 — Previous POC UI](0003-streamlit-poc-ui.md) | Superseded by 0004 |
| [0004 — City sightseeing runtime](0004-city-sightseeing-two-agent-runtime.md) | Accepted; partial updates in ADR 0009 |
| [0022 — Managed public ingress](0022-managed-public-ingress.md) | Accepted |
| [0024 — Administrator runtime model settings](0024-administrator-runtime-model-settings.md) | Accepted; explicit settings migration pending |
| [0025 — Guest preview and provider admission](0025-guest-preview-and-provider-admission.md) | Accepted |
| [0026 — Administrator guest usage controls](0026-administrator-guest-usage-controls.md) | Accepted |

Use sequential filenames. Include status, context, decision, alternatives,
consequences and review triggers in each new record.

Current runtime decisions: ADR 0009 defines Coordinator-routed chat and trip
extension; ADR 0010 defines model-provider configuration; ADR 0011 defines
bounded session context and optional Chat search; ADR 0012 defines the shared
Tavily and Brave graph search group; ADR 0013 defines the session-scoped bilingual UI locale.
ADR 0014 permits only explicitly saved, validated tour snapshots. ADR 0015
moves that archive from embedded SQLite to a PostgreSQL Compose container;
live plan and conversation state remain session-only.
ADR 0019 defines CI and event-triggered, gated application deployment. Data migrations remain
explicit. ADR 0020 bounds model output and request work and records redacted
usage telemetry. ADR 0021 requires verified account access for private planner
features. ADR 0022 records the managed public-ingress decision. ADR 0023 adds
administrator access management and account-scoped usage reporting. ADR 0024
adds durable, audited runtime settings for the three roles.
ADR 0025 allows bounded guest itinerary previews and adds server-side provider
admission controls while preserving account ownership for saved tours.
ADR 0026 adds audited guest-preview controls and provider reservation summaries.

