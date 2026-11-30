# ADR 0022 - Managed Public Ingress

Status: Accepted
Date: 2026-11-12

## Context

The application needs a managed public ingress while keeping private planner
access behind the application's account checks.

## Decision

- Use the existing managed ingress for public application traffic.
- Keep ingress configuration and secret material in deployment systems, not
  project documentation or application source.
- Keep application access checks authoritative for private routes.
- Do not expose internal services directly through public ingress.
- Verify the deployed route and account flow in the target environment before
  claiming live acceptance.

## Consequences

Ingress changes require a deployment review and live verification. Source edits
alone do not establish deployed behavior.

## Review Triggers

- Change the public ingress provider or application routing model.
- Change how private application access is enforced.
