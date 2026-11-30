# ADR 0020 - Runtime Work Bounds And Usage Telemetry

Status: Accepted
Date: 2026-11-06

## Context

Model work and public requests need bounded resource use. Operators also need
usage evidence without exposing private account or prompt content.

## Decision

- Bound model output and concurrent background work before processing requests.
- Enforce request quotas in the application and provide appropriate overload
  responses before mutating session state.
- Keep operational thresholds in protected runtime configuration. Do not
  document exact values, setting names, time windows or ingress rules here.
- Record model usage only when tracing is enabled. Exclude prompts, completions,
  raw account identifiers, cookies and credentials from usage events.
- Keep usage telemetry failures from changing planning behavior.

## Consequences

Process-local request controls do not coordinate across replicas. A deployment
that adds replicas needs shared or centralized controls. Usage events do not
establish a monetary spend ceiling or provider invoice.

## Review Triggers

- Add multiple application replicas.
- Change the usage telemetry or provider-cost reporting contract.
