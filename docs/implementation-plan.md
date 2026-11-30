# Implementation Plan

Status: Active
Last updated: 2026-11-30

This plan tracks remaining acceptance and concise changes that affect it.
Product requirements and accepted architecture are defined in the
[project charter](project-charter.md) and [ADRs](adr/README.md).

As of 2026-11-30, React and the Python HTTP adapter are the supported product
UI path. The Streamlit UI, its dedicated tests and dependency were removed.
The shared graph diagram and background turn runner remain for FastAPI. Python
verification passed 309 tests with one optional PostgreSQL skip; all four
quality checks, lock validation, package build and frontend check/build passed.

## Implemented update: past start-date warning — 2026-11-30

The React trip selector asks for confirmation before creating or revising an
itinerary whose selected start date is earlier than the browser's current local
date. Cancelling prevents the turn request and any destination-change reset;
accepting continues the existing flow. Today and future dates proceed without
this warning. Frontend check/build and 88 mocked Playwright checks passed, with
six intentional duplicate viewport skips. Live and deployed behavior remain
unverified.

## Implemented update: same-place revisions — 2026-11-29

Place the trip selector before the live itinerary. Submitting a changed start
date or day count for the same destination creates a validated revision with
the same plan identity, retaining existing stops where possible. Added days
need grounded stops. A changed destination starts a new trip after confirmation.
The selector does not submit unchanged values. Offline tests passed 311 with
one optional PostgreSQL skip; Python quality checks, frontend check/build and
76 mocked Playwright checks passed with six intentional viewport skips. Live
provider, Auth0 and deployed behavior remain unverified.

## Implemented update: year selector and itinerary progress — 2026-11-29

The React trip-start calendar uses a localized month selector and a sliding
year selector. Choosing a day commits the ISO date; month arrows, keyboard
navigation, focus return and 44 px controls remain. The web session now
reports completed LangGraph stages for a structured itinerary request, including
revisions of the current plan. The itinerary view shows a percentage while
that turn is pending and removes it when the result arrives. The percentage
tracks stages rather than elapsed or remaining time.
Chat progress stays in the chat panel; Streamlit continues to invoke the graph
without progress streaming. Offline and browser results, plus the remaining
live verification gaps, are recorded in the current learning log and status.

## Local Ollama fallback activated — 2026-11-26

The user selected `qwen3:8b` after the benchmark. The deployment `.env` global
Ollama fallback was changed from `qwen3.5:4b-mlx`, and an app-only same-image
Compose recreation activated it. Running container inspection confirms the new
fallback and unchanged OpenAI primary roles; app health and public HTTP smoke
passed. Unsaved session state was cleared. The model still failed the synthetic
Planner schedule checks; this choice is not a Planner quality acceptance. The
LangSmith source edits remain undeployed.

## Trace visibility and local model comparison — 2026-11-26

The user authorized visible LangSmith inputs and outputs for every traced run,
including prompts and answers. Source now preserves complete ordinary content,
redacts recognized credentials, and retains thread and usage metadata. Custom
trace events now complete correctly when the SDK returns no object from
`create_run`. ADR 0024 records the policy amendment.

Independent offline verification passed 301 tests with one optional PostgreSQL
skip; all four Python quality checks passed. Synthetic LangSmith readback
passed all 13 checks for root/LLM content, credential redaction, thread/model/usage
metadata, and custom event completion. A paired synthetic M1 16 GiB
comparison favors `qwen3:8b` for a Chat-only evaluation: median chat latency
8.45 seconds versus 5.58 seconds for 4B and 9.41 seconds for 9B, with clearer
sampled bilingual prose. None passed every schedule check. The subsequent fallback activation is
recorded above. See the [experiment](experiments/2026-11-26-local-model-comparison.md) for artifacts,
limitations, and live verification evidence.

## Local model output handling — 2026-11-26

Ollama thinking is explicitly disabled through ChatOllama reasoning=False; output budgets are unchanged. A direct synthetic live probe with think=False returned valid JSON, no thinking, done_reason=stop and 5 generated tokens at a 128-token cap. This is not deployed-app acceptance.

Ollama remains the final fallback. Empty, thinking-only, truncated and invalid structured output now fail with safe classified errors; no retry or further provider is added, and the previous plan is preserved. Offline verification passed 294 tests with one optional PostgreSQL skip; all four Python quality checks passed. Live workload and deployment were not tested.

## PostgreSQL remember-login repair — 2026-11-24

The deployed app attempted to read `auth_sessions.remember_login` before the
PostgreSQL migration. Public `/api/auth/me` returned HTTP 503 for an invalid
cookie while root health remained green. The poller was paused, the app stopped,
and a 13 MB owner-only backup was restored to a temporary database. Counts
matched 9 users, 55 sessions and 19 saved tours. The idempotent migration was
applied twice; the column is `NOT NULL DEFAULT false`, and all older sessions
are false. After restart, the app was healthy and the same public request
returned HTTP 200 with `authenticated: false`. No authenticated browser flow
ran. A source-level pre-deploy schema gate now checks the required column from
the new image before replacing the app; live gate execution remains pending.
Local and Docker test stages passed 282 tests with one optional PostgreSQL
skip. Python quality, Bash syntax, diff and runtime/frontend image builds
passed. The gate has not been deployed.

## Initial remember-login policy — 2026-11-24

The public sign-in card offers an unchecked remember option for Google,
password, email code and signup. Ordinary account sessions use a browser-session
cookie and expire after 30 minutes idle. Opted-in sessions use a persistent
cookie and originally expired 30 days after the callback. The policy for new
remembered sessions was amended later the same day, as recorded below. The
choice crosses Auth0 in signed, short-lived login state; server session records
enforce expiry. Logout, account revocation, CSRF and owner checks remain active.
Live itineraries and chat remain session-only.

Existing SQLite or PostgreSQL account databases need the explicit
`scripts/migrate_remember_login.py` migration after backup and a write pause,
before the new app image starts. Offline tests passed 276 with one optional
PostgreSQL skip. Python quality checks, frontend check/build and 50 mocked
Playwright checks passed; two duplicate mobile sweeps skipped. The PostgreSQL
migration, live Auth0 flow and deployment have not been verified.

## Implemented update: remembered sessions without a fixed deadline — 2026-11-24

The user changed the opt-in remember policy. New remembered account sessions
have no fixed server deadline, while ordinary sessions retain their 30-minute
idle limit. Existing remembered sessions retain their recorded 30-day expiry.
The app renews the persistent account cookie for up to 400 days on each
successful account check, including app entry, focus and a 24-hour heartbeat
while the authenticated tab is visible. A browser may still delete or limit
the cookie, so a later sign-in can be required. Logout,
administrator revocation, CSRF, owner checks and recent-authentication rules
remain active. This change uses the existing account schema and does not
replace the pending explicit remember-login migration. Live trip/chat state
remains session-only.

Offline verification passed 281 tests with one optional PostgreSQL skip.
Frontend check/build, four Python quality checks and 52 mocked Playwright
checks passed; two duplicate mobile sweeps skipped. The PostgreSQL migration,
live Auth0, real elapsed browser persistence and deployment remain unverified.

## Implemented update: two-week itineraries — 2026-11-23

New trips and Chat duration changes accept 1–14 days across the shared
contracts, runtime checks, React and Streamlit. The first itinerary needs at
least one grounded stop on each selected day; an extension needs one on every
added day. Source, schedule and validate-before-commit rules remain active.
The structured plan cap is 56 entries, retaining room for four stops per day.
Search calls, graph steps and model output-token limits are unchanged.

Offline tests passed 271 with one optional PostgreSQL skip. Python quality
checks and frontend check/build passed. Mocked Playwright passed 48 checks,
including 14-day submission and day navigation at desktop and phone widths;
two duplicate viewport sweeps skipped. The first pytest collection attempt
failed because test model environment variables were unset; the configured
rerun passed. Live 14-day generation, source quality, output-token capacity,
latency, Auth0 and deployed behavior remain unverified.

## Implemented update: administrator model settings — 2026-11-21

The authenticated administrator page now configures provider, model identifier,
supplementary role guidance, temperature, top-p and output-token limit for the
three existing runtime roles. Settings persist in SQLite or PostgreSQL and
record an audit event without prompt contents. Each new turn reads one
immutable snapshot; an in-flight turn keeps its original settings. Provider
credentials, endpoints and fallback model names remain deployment-owned.
LangSmith model inputs/outputs are hidden when tracing is enabled.

Offline verification passed 267 tests; one optional PostgreSQL saved-tour test
was skipped because its opt-in settings were unset. Frontend check/build and
42 mocked Chromium checks passed; two duplicate viewport sweeps were skipped.
Screenshots at 390 and 1440 px were reviewed. Python formatting/lint checks and
diff checks passed. No Auth0, live model, PostgreSQL migration, or deployment
check ran. Admin changes require the explicit backed-up settings migration;
the application continues to use environment settings before migration.

## Implemented update: landing route and live save action — 2026-11-29

The public guide keeps five illustrated bilingual steps, with curved dashed
decorative connectors through the numbered nodes. Its repeated planning link
is removed; the sign-in card keeps its heading and direct account actions.
The live itinerary cover keeps destination, date and explicit save in order.
Its save button and description now use larger type and more width. Saved
snapshots remain read-only. Verification is recorded in the current learning
log and project status.

## Implemented update: travel-guide redesign — 2026-11-20

The user requested a travel and exploration interface. The landing now uses a
deep blue editorial cover and local abstract landscape/compass SVG; setup,
itinerary, saved-tour index and chat follow a travel-journal composition.
Existing actions, source/photo credits, estimates, locale and session behavior
remain intact. Frontend check/build and 34 mocked browser checks passed; two
duplicate viewport sweeps skipped. Live acceptance and deployment remain
separate. See the [redesign evidence](experiments/2026-11-20-travel-exploration-redesign.md).

## Implemented update: UI trend proposal — 2026-11-20

Implemented the proposal's high-priority landing and itinerary changes. On
phone, sign-in actions now precede the introduction and fit in the first
390×844 viewport. The itinerary header places destination, date, day count and
explicit snapshot-save action together. Multi-day itineraries provide
keyboard-accessible links to each day; one-day plans omit that navigation.
Missing photos use a compact message while actual source links, photo credits,
estimated durations and unverified-hours labels remain visible. English day
counts use singular/plural forms, and language/calendar controls meet the
project's 44px target.

`npm run check`, `npm run build`, `git diff --check` and 17 mocked Chromium
checks passed. Screenshots were generated at 390, 768, 1024 and 1440 px; the
landing and itinerary were inspected at phone and desktop sizes. The suite
checked reduced motion, page overflow, reset confirmation, pending-turn
language switching and existing source/photo/chat behavior. Live Auth0,
provider, saved-tour ownership and deployed flows were not exercised.

## Implemented update: plan-first React layout — 2026-11-20

Update on 2026-11-29: the user requested that "Chuyến đi tiếp theo" remain
available after creating an itinerary. The current itinerary and save action
still lead the workspace; the setup form now follows the itinerary. Starting
another trip from that form requires confirmation and a successful session
reset before the new request is submitted. Cancelled confirmation or failed
reset keeps the current plan. Frontend check/build and 70 mocked Playwright
checks passed, with six intentional duplicate viewport skips. Live deployment
was not checked.

At that stage, when a current plan existed, the itinerary and explicit save
action appeared without the trip setup form above them. The existing New Trip action still
confirms before resetting the session. Day cards now span the content width;
on desktop, place details sit beside the sourced photo and its credit. The
public landing guide begins sooner and uses wider illustrated cards. Existing
guide SVGs and provider-attributed place photos supply the imagery; no new
unsourced image or decorative animation was needed.

Frontend check/build, `git diff --check`, and 18 mocked Playwright checks
passed; two duplicate mobile viewport sweeps were skipped. Screenshots at
390, 768, 1024 and 1440 px were inspected. The offline suite passed 246
tests with one optional PostgreSQL skip using test-only model names. Python
quality checks passed. No live Auth0, provider, owner-isolation or deployed
flow was exercised.

## Implemented update: React interface refresh — 2026-11-20

The public landing and authenticated planner now use clearer bilingual task
copy and a consistent visual hierarchy. Itinerary cards, chat, saved tours,
profile and administrator views reuse the existing blue palette, typography
and controls. Chat before a plan still accepts ordinary questions and explains
that a plan is needed to edit specific stops. On tablet and desktop, chat opens
from the sticky authenticated header; the phone keeps its floating control.
Source links, estimated durations and photo credits remain visible.

`npm run check`, `npm run build`, `git diff --check` and 16 Playwright checks
passed. Two duplicate mobile-project screenshot sweeps were intentionally
skipped. Mocked browser screenshots were reviewed at 390, 768, 1024 and 1440
px for overflow, obscured actions and reduced motion. Live Auth0, provider,
saved-tour ownership and deployed behavior were not exercised.

## Implemented update: public usage guide — 2026-11-19

The unauthenticated React landing page offers a bilingual five-step usage
guide before sign-in. It covers account entry, trip input, cited and estimated
information, chat changes and explicit tour saving. The guide stays within the
public landing view, with direct sign-in actions retained. Each step has a local
SVG illustration and restrained motion. Guide cards appear when they enter
the viewport. Users scroll to the guide without a guide jump button. Animation
respects reduced-motion settings.

The illustrated update passed `npm run check`, `npm run build`,
`git diff --check`, isort, Black, flake8 and Ruff. The offline suite passed 246
tests; one optional PostgreSQL test was skipped. Browser visual, mobile and
reduced-motion checks did not run because browser access was unavailable.

`npm run check`, `npm run build`, `git diff --check`, isort, Black, flake8 and
Ruff passed. The offline suite passed 246 tests; one optional PostgreSQL test
was skipped. Browser and live authentication checks did not run.

## Implemented update: itinerary and chat feedback — 2026-11-19

The React itinerary page uses plain Vietnamese and English progress text for
itinerary creation. Chat progress and submission errors stay in the chat
panel. Ordinary chat responses do not create an itinerary-page notice. A
committed or rejected chat itinerary change shows a short localized status on
the itinerary page without repeating the chat response.

`npm ci --offline`, `npm run check`, `npm run build` and `git diff --check`
passed. Browser QA did not run.

## Implemented update: authenticated view refresh — 2026-11-17

React stores saved-tour, profile and administrator views in the `view` query
parameter; itinerary remains at `/`. During the account check, the UI shows a
neutral loading state, then restores the view for an authenticated account.
Unauthenticated visitors see the public landing page, and non-admin accounts
cannot restore the administrator view. The plan and conversation rehydrate
from the same server session; trip data is not stored in the URL. Graph
inspection remains hidden and is not a product view.

`npm run check`, `npm run build` and `git diff --check` passed for PR #20.
Browser refresh QA and deployment remain pending; the active app uses another
checkout.

## Current environment

On 2026-11-17, local main fast-forwarded to commit 34e20ba. The local Compose
app was rebuilt as image
sha256:286a871aff073cd2a37586c14a557f96aadc0ac96a588c1f8277a1a3a79c3138.
The app and PostgreSQL were healthy, the local root returned HTTP 200, and the
configured Auth0 password-connection setting was present in the container.
PostgreSQL was not recreated. App recreation cleared session-only itinerary,
conversation and pending-turn state.

This is local Compose evidence. It does not establish browser acceptance or
completion of a live Auth0 flow.

## Remaining work

### 1. Auth0 and account-flow acceptance

- Confirm the Auth0 application and database connection are enabled for the
  configured public host, www.citedtrip.app.
- In a browser, verify password sign-in, signup, email verification, email-code
  sign-in, callback, planner access and logout.
- Verify existing-account identity linking, account status controls and the
  administrator usage/deletion flows. Do not claim live deletion acceptance
  without an actual authorized Auth0 flow and post-check.

### 2. Saved tours and UI acceptance

- In a browser, verify explicit save, list, detail and delete for the signed-in
  owner, including isolation from another account.
- Review the React interface at phone and desktop widths. Check Home reset,
  account actions and navigation between chat and graph while a turn is pending.

### 3. Live quality evaluation

- Label representative live sources and measure relevance, place coverage and
  host diversity.
- Evaluate Chat accuracy across multiple factual questions.
- Exercise live reorder and replace intents separately from offline tests.

### 4. Release readiness

Any production rollout remains a separate decision. Preserve the existing
backup, migration, CI, branch-protection and deployment gates.

## Verification baseline

The latest integrated source verification was recorded on 2026-11-16:
246 offline tests passed and one optional PostgreSQL test was skipped because
its opt-in settings were unset. Python quality checks and frontend check/build
also passed before the Compose rebuild. No test suite ran during the
2026-11-17 Compose update; no live Auth0 request or browser flow ran.

See [project status](../PROJECT_STATUS.md) for the concise evidence snapshot,
the [learning log](learning-log/2026-10-14-scope-reset.md) for recent
operational decisions, and CI/experiment artifacts for historical check output.
