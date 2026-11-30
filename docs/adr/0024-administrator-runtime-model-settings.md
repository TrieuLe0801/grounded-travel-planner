# ADR 0024 - Administrator Runtime Model Settings

Status: Accepted
Date: 2026-11-21

## Context

Administrators need to adjust supported model settings without allowing an
in-flight turn to observe a partial update.

## Decision

- Let an active administrator update provider, model identifier, supplementary
  role guidance, temperature, top-p and output-token settings for Coordinator,
  Planner and Chat through the protected admin interface.
- Validate accepted fields and value bounds. Do not expose provider credentials,
  endpoints or arbitrary model options through the interface.
- Keep credentials and environment-specific provider values in protected
  deployment systems, outside source control and project documentation.
- Apply one immutable settings snapshot per new turn. A running turn retains
  its existing snapshot; later turns read the latest saved settings.
- Record successful changes without storing prompt text or credentials in the
  audit event.
- Preserve deterministic product rules, plan validation, source checks and
  graph bounds regardless of administrator guidance.
- Keep trace metadata free of credentials and private account identifiers.

## Consequences

A valid model setting may still be unavailable from its provider. A settings
save does not establish live provider behavior. Deployment and provider checks
remain separate acceptance evidence.

## Review Triggers

- Add a model provider or expose additional model settings.
- Change trace privacy or account usage reporting.
