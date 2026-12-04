# ADR 0026 - Administrator Guest Usage Controls

Status: Accepted
Date: 2026-12-04

## Context

Guest preview and provider admission require operational controls without
exposing anonymous identity, prompt content, credentials or provider billing
configuration. Administrators need aggregate reservations, rejection counts and
bounded controls.

## Decision

- Add a protected administrator Usage & Limits view and server endpoints.
- Allow active administrators to pause or resume guest preview and adjust
  bounded per-network session/turn quotas, per-session turn quota, and
  aggregate daily/monthly model-token reservation and Tavily-call quotas.
- Persist settings and audit actor, UTC time, and old/new threshold values in
  the same host-shared SQLite store as provider admission counters. Apply new
  controls to later admissions across workers on that host.
- Count conservative model-token reservations and Tavily calls by guest or
  authenticated turn context, without storing account identifiers. Keep
  aggregate denials un-attributed.
- Describe reservations as estimates, not invoice cost. Do not expose raw
  addresses, prompts, credentials or guest identity.
- Validate administrator access and CSRF on every change endpoint. Bound every
  accepted setting server-side and fail closed when controls cannot load.

## Consequences

Existing provider counters remain aggregate across guest and authenticated
traffic; new category counts are additive and apply after this change. Denials
remain global because the existing admission path records only aggregate
rejection scope. Host-local SQLite coordinates workers on one host, not
separate hosts. Current settings and audit records follow the provider-counter
database's persistence and recovery boundary.

## Alternatives

- Store client addresses or session identities for attribution: rejected
  because aggregate categories suffice and sensitive guest identity must not
  be retained.
- Use model trace usage as the admission measure: rejected because admission
  must occur before a provider call and must not depend on trace availability.

## Review Triggers

- Add app hosts or change the shared transactional store.
- Change reservation accounting, retention, or guest preview policy.
- Add per-account quota attribution or billing display.
