# Authenticated Planner Entry And Account Management

Status: Accepted product direction; see ADRs 0021 and 0023 for current decisions.

## Summary

Private planner features require a verified account. The public landing page
explains the product before account entry. Server-side checks own access to
planner sessions and saved tours. Account linking requires proof of ownership;
email equality alone does not transfer data. Administrators can manage access
and inspect account usage.

## Verification boundary

Mocked checks do not establish live account flows, deployment behavior or
provider integration.
