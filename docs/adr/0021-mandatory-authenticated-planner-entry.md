# ADR 0021 - Authenticated Planner Access

Status: Accepted
Date: 2026-11-08

## Context

The planner handles private itinerary and account data. Public visitors need a
clear introduction before entering private planner features.

## Decision

- Require a verified account for private planner and saved-tour operations.
- Keep authentication provider details and operational configuration outside
  these product records.
- Enforce account ownership on the server for session and saved-tour data.
- Let users explicitly link identities only after they prove control of them.
  Email equality alone does not establish ownership or transfer data.
- Allow an operator-approved reconciliation of duplicate accounts only after
  confirming ownership of both identities. Preserve saved tours, audit history
  and historical usage references; do not silently merge by email.
- Keep administrator access separate from ordinary account access. Audit access
  changes and preserve saved tours and history when access changes.
- Let active administrators block, regrant or remove other accounts. Do not
  allow self-removal or removal of the final active administrator. Preserve an
  audit record and make incomplete cleanup recoverable.
- Keep linked identities within the same internal account. Account linking must
  not grant administrator privileges or transfer ownership based only on email.
- Show verified account information and linked sign-in methods in account
  settings. Keep provider credentials outside the application.
- Keep live trip and conversation state session-only. Sign-out ends access to
  the current live session.
- Keep the public landing page and public assets available without an account.

## Amendment — 2026-12-04 — Guest preview

Allow visitors to create and interact with a bounded, session-only itinerary
preview before sign-in. A verified account remains required for saved tours and
other account-owned features. The server enforces preview bounds, abuse limits,
request size, bounded background capacity and aggregate provider admission
before each model or search request. Guest sessions cannot read or mutate
account-owned data.
See ADR 0025 for the implementation limits and operational consequences.

## Consequences

The landing page explains the product and offers account entry. Account flows,
identity linking and deployed access require separate verification.

## Review Triggers

- Change the account ownership or access model.
- Add account export, self-service deletion or persistent live conversations.
