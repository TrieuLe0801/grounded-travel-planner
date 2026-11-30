# ADR 0016 - Account-Owned Saved Tours

Status: Accepted for implementation; deployment pending
Date: 2026-11-03

## Context

Users need to access saved tours from their account while live itinerary and
conversation state remain session-only.

## Decision

- Associate saved tours with a verified internal account identity.
- Resolve verified external identities to a stable internal account ID. Email
  is profile data and cannot establish ownership by itself.
- Keep authentication credentials outside the planner runtime.
- Require account ownership for saved-tour operations. Preserve explicit saves
  and keep saved snapshots read-only.
- Keep live itinerary, transcript, language and pending work session-only.
- Migrate existing saved tours through an explicit, recoverable process. Preserve
  snapshot IDs, ownership and content; do not claim a tour from email alone.
- Use a server-owned account session and protect state-changing archive actions.
  Revoke access on sign-out or account deactivation.
- Keep local offline tests isolated from live identity services. Verify actual
  account behavior in its target environment before claiming deployment.

## Consequences

Account access does not restore a live itinerary. Migration and account flows
require separate verification before they can be reported as live.

## Supersedes

This decision supersedes earlier browser-only saved-tour ownership where account
ownership is available. Snapshot, explicit-save and session-only live-state
decisions remain accepted.
