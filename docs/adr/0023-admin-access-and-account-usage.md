# ADR 0023 - Administrator Access And Account Usage

Status: Accepted; browser QA pending
Date: 2026-11-14

## Context

Administrators need to manage application access and review model usage by
account without making the frontend an authorization boundary.

## Decision

- Keep account access status and administrator roles in application-owned
  records. New verified accounts follow the accepted access policy.
- Check active access for each private planner and archive operation. Blocking
  access ends the account's active application sessions; regrant preserves the
  account identity and saved tours.
- Audit access changes. Require an active administrator for account management.
- Do not allow administrators to block themselves or remove the final active
  administrator. Preserve an audit history when an account is deactivated or
  removed.
- Allow an administrator to remove another account only after explicit
  confirmation. Keep the operation retryable if cleanup is incomplete, and do
  not change local account data when the external identity operation fails.
- Link or reconcile identities only after ownership is established. Matching
  email alone does not prove ownership or grant a role.
- Attach a stable, non-reversible account reference to usage traces. Do not send
  raw account identifiers, email addresses or credentials as usage metadata.
- Report model input/output token usage and recorded cost by account. Label the
  source of the figures and leave missing usage or cost unknown.
- Report unavailable usage as unavailable. Missing usage or pricing data must
  not appear as zero.

## Consequences

Provider retention and usage data can be incomplete. Account access remains
available when usage reporting is unavailable. Live account, provider and
browser behavior require separate verification.
