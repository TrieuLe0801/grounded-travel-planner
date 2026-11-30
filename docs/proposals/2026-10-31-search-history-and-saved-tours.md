# Search History And Saved Tours Proposal

Status: Historical proposal. Search-history persistence remains out of scope;
explicit saved tours are governed by ADRs 0014–0016.

## Summary

The proposal distinguished search history from user-approved saved tours. It
recommended keeping the live itinerary and conversation session-only, saving
immutable snapshots only after an explicit user action, and limiting archive
operations to their owner. Reopening a snapshot does not refresh current facts.

## Decision boundary

Search history, restore/edit behavior, export and retention need separate
product decisions. This proposal omits operational security configuration.
