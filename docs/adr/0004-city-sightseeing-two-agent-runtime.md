# ADR 0004 - City Sightseeing Two-Agent Runtime

Status: Accepted
Date: 2026-10-14

Partial supersession, 2026-10-17: ADR 0009 adds a Chat role and limits
Coordinator to classification and routing. Planner ownership and the remaining
decisions in this ADR stay active. ADR 0009 also assigns role-specific model
defaults; the historical `gpt-5.5` default in this ADR is retained only for
Coordinator and historical evidence.

## Context

The active product is now a city/place sightseeing planner. The previous POC
roadmap is historical. The runtime needs grounded recommendations, bounded
graph execution, a canonical current plan and explicit validation before state
mutation.

## Decision

Use LangGraph for the application runtime with exactly two initial runtime
agents:

- Coordinator classifies user turns, delegates when a plan mutation is needed
  and explains the result.
- Planner searches Tavily and proposes all candidate plans or edits.

Use LangChain for the model boundary and structured output. Both roles use the
requested default model name `gpt-5.5` through injectable provider interfaces.
Use typed search and trace interfaces so Tavily, OpenAI and LangSmith details do
not leak into UI or policy code.

Commit a candidate plan only after deterministic input, schedule and source
validation pass. Preserve the previous plan when validation fails.

Temporary amendment, 2026-10-16: disable the `source_place_mismatch` token-
overlap gate at the user's request because it repeatedly rejected valid source
text. URL provenance, valid HTTP(S), required references and supported opening-
hours checks remain active. Reintroducing place-to-source relevance as a commit
gate requires a better matching strategy and a new decision.

## Consequences

- More runtime specialist roles are out of scope until the two-agent vertical
  slice is executable and tested.
- Missing provider credentials return safe failures rather than fabricated
  recommendations.
- Opening hours are marked unverified unless a provider result explicitly
  supports them.
- Tests can mock providers without live model, search or tracing services.

## Review Triggers

- The product adds persistence or cross-session memory.
- The team adds a runtime role beyond Coordinator and Planner.
- The model name or provider changes.
- Live search evidence requires richer source provenance than Tavily results
  provide.

## User Amendment — 2026-11-30 — Bounded Place Edit Proposals

For Chat `add_place` and `replace_place`, Planner returns one typed place patch
instead of regenerating the full itinerary. Planner reconstructs a complete
candidate from the canonical current plan: additions receive a new entry ID;
replacements retain the target entry ID and schedule; untouched entries remain
unchanged. An explicitly requested addition day/time is applied and validated.
The complete candidate still passes existing source and schedule
validation before commit. A failed proposal preserves the prior plan. Other
plan changes keep the full-plan proposal contract. This bounds generated output
for common place edits without changing Planner ownership, search quotas, graph
limits, or repair limits.
