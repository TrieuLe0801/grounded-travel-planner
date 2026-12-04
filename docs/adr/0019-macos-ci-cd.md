# ADR 0019 - CI And Mac Deployment

Status: Accepted
Date: 2026-11-05; amended 2026-12-04

## Context

The application runs through Docker Compose on a Mac. Live plans and chat remain
in application memory; explicitly saved tours use durable storage.

## Decision

- Run automated checks for pull requests and updates to the active deployment
  branch. Pull requests targeting `main` and pushes to `main` receive hosted
  verification.
- Deploy the application from `main` in a job that depends on the successful
  hosted verification job. The job runs on a designated, self-hosted Apple
  Silicon Mac runner and the host deployment gate must be enabled. Pull-request
  checks never deploy the application.
- Run the deployment against the exact commit checked out by the workflow and
  reject a mismatched or dirty GitHub workspace. Do not reset or clean a
  deployment workspace to force it into a desired state.
- Do not run the polling LaunchAgent alongside the event-triggered runner;
  disable the old poller before activating the runner to prevent concurrent
  deployments.
- Keep deployment credentials and environment-specific values outside source
  control and project documentation.
- Replace only the application service, confirm health, and restore the prior
  application image if the new image fails its health check.
- Keep data migrations explicit. Do not run them automatically during deploy.
- Treat application restarts as clearing live session state.

## Consequences

Source or CI evidence alone does not establish deployed behavior. Deployment
requires target-environment health checks and reporting of the observed result.
The GitHub push event schedules deployment only after hosted checks pass. If
the designated runner is unavailable, the job remains queued and does not
change the app. GitHub workflow concurrency permits one update run per branch
at a time. The deployment script checks the existing database and schema and
does not recreate durable storage.

## Review Triggers

- Change the deployment host or application runtime.
- Change deployment gates, data migration or recovery requirements.
