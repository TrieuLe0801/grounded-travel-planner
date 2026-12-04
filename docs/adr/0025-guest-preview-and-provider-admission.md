# ADR 0025 - Guest Preview And Provider Admission

Status: Accepted
Date: 2026-12-04

## Context

Visitors need to try itinerary generation before account entry. Public provider
work also needs server-side bounds that survive cookie resets and reject work
before it reaches model providers.

## Decision

- Allow anonymous visitors to create and interact with a session-only preview.
  Limit preview itineraries to three days and three planning interactions.
- Keep saved tours, account history and other account-owned features behind
  verified account access. Signing in binds the current browser session to the
  verified owner; it does not make a guest preview durable.
- Enforce guest session issuance and turn quotas by coarse network group and
  opaque session trial identity. Persist the trial identity across session
  reset. Derive network groups from the transport peer, normalize IPv4 and IPv6
  prefixes, and retain only an ephemeral keyed digest. Read a forwarded chain
  only when its peer belongs to an explicitly configured trusted proxy range;
  walk the chain from the nearest peer outward. Do not trust unverified
  forwarding headers or log raw addresses, session IDs or request content.
- Require a session-bound CSRF token for guest state changes. Bound request
  bodies before FastAPI parses them. Keep worker and queued turn capacity
  bounded, retain provider request timeouts, and reject overload with safe
  `429` or `503` responses before session mutation or provider work.
- Before every model request, atomically reserve a conservative input-token
  bound plus that role's maximum output tokens. Apply one shared daily and
  monthly aggregate across Coordinator, Planner, Chat, configured models,
  fallback attempts and repairs. Before every Tavily request, reserve one call
  from a separate shared daily and monthly aggregate. Apply both guards to
  guest and signed-in work, and log only aggregate rejection scope.
- Store admission counters durably in a host-shared SQLite database so worker
  processes and restarts on that host use the same counters. A deployment
  spanning hosts must provide a shared transactional store before adding those
  hosts.
- Keep exact operational thresholds and configuration in protected runtime
  systems, not project documentation. Do not change provider billing or
  external security configuration as part of this decision.

## Consequences

Network quotas can group unrelated visitors who share an address, including
visitors behind a proxy or carrier network. Session quotas provide a separate
identity, but cookie clearing cannot defeat coarse network controls. Guest
abuse quotas remain process-local and reset on restart. Provider counters
persist and coordinate workers on one host, but do not coordinate separate
hosts. If ingress does not expose the visitor address to a trusted proxy chain,
all visitors may share one network bucket. Model admission counts a
conservative input bound and maximum output,
not provider invoice cost. Tavily admission counts calls, not variable search
cost. A host-local SQLite store coordinates workers on one host but cannot
coordinate separate hosts. Live provider, proxy, multi-host and deployment
behavior require separate verification.

## Alternatives

- Require sign-in before all planning: rejected because product scope explicitly
  allows visitors to try a limited itinerary first.
- Trust arbitrary forwarded IP headers: rejected because callers could spoof
  them and bypass or manipulate quotas.
- Use an IP-only quota: rejected because shared networks can group unrelated
  visitors and a network bucket does not bound work in one session.
- Treat LangSmith usage as an admission counter: rejected because trace
  reporting may be delayed or unavailable and does not enforce a pre-call cap.

## Review Triggers

- Add multiple app replicas or change public proxy trust.
- Change guest preview scope, provider budgets or admission accounting.
- Add persistent guest state or guest access to saved tours.
