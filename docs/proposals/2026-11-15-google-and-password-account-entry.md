# Account Entry And Identity Linking

Status: Historical product proposal. Current account requirements are in the
project charter and ADRs 0021–0023.

## Summary

Users can access their application account through supported sign-in methods
and explicitly link another identity after proving control of both accounts.
The application does not transfer ownership based on matching email alone.
Provider credentials remain outside the application.

## Verification boundary

Offline tests do not establish live account, provider or deployed behavior.
