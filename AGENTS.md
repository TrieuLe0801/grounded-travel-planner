# Grounded Travel Planner — Codex Instructions

Use installed `caveman` skill at full level in Codex replies. Keep Vietnamese when user writes Vietnamese. Follow requests for normal style or caveman off.

## Source of truth

- Active scope: city/place sightseeing webapp. See [charter](docs/project-charter.md) and [implementation plan](docs/implementation-plan.md).
- Read in order: [status](PROJECT_STATUS.md), charter, implementation plan, [current learning log](docs/learning-log/2026-10-14-scope-reset.md), relevant accepted ADRs. ADRs 0004, 0009, 0011, 0012 govern core runtime; consult 0008, 0014–0016, 0021–0024 as relevant.
- Old POC material is archived. Historical logs provide context, not active requirements. Record explicit new decisions in durable docs.
- Use only project-authored `.codex/skills`. Use delivery-orchestrator for development, travel-planner-ui for UI, travel-planner-security-review for security review, browser-evaluation for browser work, requirement-clarification for blocking decisions/deep interviews.

## Product and architecture invariants

- LangChain integrates models/tools/structured output; LangGraph controls state, routing and bounded processing. Runtime roles: Coordinator, Planner, Chat. Planner alone proposes plan changes; Chat cannot mutate. Search goes only through shared `tavily_tool`; Planner and Chat share max two calls per turn. Coordinator defaults `gpt-5.5`, Planner `gpt-6.1-terra`, Chat `gpt-4.1`.
- One canonical plan, bounded transcript and rolling summary per isolated session. Coordinator gets at most eight recent messages (600 chars each) plus prior summary; downstream summary max 1,200 chars. At most one in-flight turn per session; workers do not mutate session state. Trace turns/agents/tools/validation with shared session `thread_id`.
- React/JavaScript/Tailwind frontend plus thin Python HTTP adapter are supported UI (ADR 0008). Streamlit is removed from supported scope. Frontend does not duplicate domain logic; adapter alone accesses saved-tour storage.
- Live trip/conversation state is session-only. Explicitly approved validated snapshots use owner-scoped PostgreSQL in Compose (ADR 0015), SQLite local fallback (0014). Saved snapshots are read-only; reads do not search or mutate live plan. LangSmith is observability, not app state.
- Language defaults Vietnamese, supports English. Capture locale on submission; switching language must not reset plan/history/pending turn. Preserve user/place/provider language; new model text follows captured locale.
- Accept destination/place, concrete start date, user-selected day count. Search before sourced recommendations. Never invent URLs, hours or tool results. Sources originate in actual results. `source_place_mismatch` overlap gate stays disabled until a better strategy and new decision.
- Label estimates/unverified information. Validate schedule overlap, range and known opening conflicts. Commit only valid candidates; on failure preserve old plan and explain unmet request. Chat supports schedule/day changes and place additions/removals/replacements/reordering; added days need grounded stops. Ordinary chat must not mutate plan or trigger needless search.
- Bound search, repairs and graph steps. Keep secrets out of model inputs, traces, logs and tracked files.

## Delivery and verification

- Trace code path and callers before edits. Make smallest complete change; preserve validation, data-loss handling, security, accessibility and acceptance. Do not add speculative abstractions.
- For implementation, use roles in order: researcher Goal Card, planner ordered plan, coordinator implementation, tester independent verification; deployer only for requested PR/release. Keep ownership clear, preserve unrelated edits, skip roles only when stage does not apply. UI brief belongs to Planner; Coordinator implements; Tester reviews behavior and visuals.
- Keep Python >=3.10, uv, pytest, isort, Black, flake8, Ruff. Inspect package/lock before changes. Tests mock providers; never call live services. Derive expectations independently; never weaken tests to clear failures.
- Report checks passed/failed/skipped/not run, with reasons for non-pass. Verify live model/Tavily/LangSmith separately only when credentials and executable flow exist. Never claim unverified code, tests, traces or metrics.
- Use ignored env files; `.env.example` placeholders only. Preserve local secrets. Update status, current log, progress JSON and roadmap summary when recorded state changes. Update ADR for accepted architecture changes.
- Project documentation must not disclose security setup procedures, sensitive configuration values or names, secret storage locations, exact authentication endpoints, cookie/session/token settings, or their expiry and renewal windows. Describe user-visible behavior and security goals at a high level. Keep required operational values in protected deployment systems; never copy secrets into tracked files.
- Do not push to main or merge unless explicitly asked. Preserve CI, branch protection, migration, backup and deployment gates. No direct deployment absent authorization.
- Run narrow checks, then applicable suite: `uv run pytest`; `uv run isort --check-only . .codex/hooks/format_python.py`; `uv run black --check . .codex/hooks/format_python.py`; `uv run flake8 . .codex/hooks/format_python.py`; `uv run ruff check . .codex/hooks/format_python.py`.
- Completion evidence must point to durable artifact and actual verification. Planning progress, browser state, and hook tests do not prove working app. Product/live acceptance is in charter and implementation plan.

@RTK.md
