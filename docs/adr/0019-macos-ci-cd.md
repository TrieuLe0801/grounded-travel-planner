# ADR 0019 - CI And Mac Deployment

Status: Accepted
Date: 2026-11-05

## Context

The application runs through Docker Compose on a Mac. Live plans and chat remain
in application memory; explicitly saved tours use durable storage.

## Decision

- Run automated checks for pull requests and updates to the active deployment
  branch. Pull requests targeting `main` and pushes to `main` receive hosted
  verification.
- Deploy the application from `main` only after the corresponding push
  workflow passes and the target environment's deployment gate is enabled.
  Pull-request checks never deploy the application.
- Keep deployment credentials and environment-specific values outside source
  control and project documentation.
- Replace only the application service, confirm health, and restore the prior
  application image if the new image fails its health check.
- Keep data migrations explicit. Do not run them automatically during deploy.
- Treat application restarts as clearing live session state.

## Consequences

Source or CI evidence alone does not establish deployed behavior. Deployment
requires target-environment health checks and reporting of the observed result.
The deployment process runs on the local Mac when its deployment service is
available. It serializes application updates and does not recreate durable
storage.

## Review Triggers

- Change the deployment host or application runtime.
- Change deployment gates, data migration or recovery requirements.
