# Implementation Plan

Status: Active
Last updated: 2026-12-11

## Proposed UI/UX improvements — 2026-12-11

These proposals come from reviewing the current React UI, its design system,
the 2026-11-20 UI research, and mocked browser screenshots at 390, 768, 1024
and 1440 px. The current UI already keeps the trip form before the itinerary,
shows per-stop sources and estimate labels, offers chat editing examples, and
keeps the five-step public guide. The review also found the floating chat
launcher beside the trip form heading at 390 px; it avoids the form controls,
but competes with the heading. `npm run test:browser -- --reporter=dot` passed
99 checks with nine intentional mobile-project skips. These checks use mocked
API responses and do not establish source quality or live account behavior.

Treat this list as proposed work, not an accepted product or architecture
change. Keep the current blue/slate palette, Lexend and Source Sans 3, Lucide
icons, travel-journal composition, and existing components and tokens. Do not
add map routing, booking, fabricated source data, new provider calls, or new UI
dependencies to address these proposals.

### P0 — Keep mobile controls clear of trip content

At 390 px, review the floating chat launcher against the trip-form heading,
fields and primary action, then review it against the current-trip cover, save
action and day navigation. Adjust its placement or collision bounds so it does
not cover text or controls. Keep the launcher reachable without making the
form, save action or itinerary jump when the launcher moves.

**Validation:** At 390 px, exercise the empty setup, populated form, current
trip, save notice, chat open/close, and pending-turn states. Check Vietnamese
and English. Assert no horizontal overflow, no launcher overlap with visible
headings or controls, 44 px minimum interactive targets, and preserved focus
after chat closes. Repeat layout review at 768, 1024 and 1440 px; check reduced
motion and dark theme. Do not treat a screenshot alone as proof that actions
still work.

### P0 — Separate schedule validation from source evidence

The itinerary cover currently labels the plan “checked,” while each stop shows
source links, estimated visit/travel time, and verified or unverified opening
hours. Make the badge's meaning specific to the validation actually performed
(for example, schedule checks). Present source evidence as a separate status,
derived only from the current itinerary's actual `source_references`; make an
empty source list visible as “no source available.” Keep provider source links
beside the stop they support, and keep estimate and unverified-hours labels
distinct. Do not imply that schedule validation confirms source accuracy,
opening hours, route feasibility, or every detail in a stop description. Do
not invent sources or infer a claim-to-source relationship the API does not
provide.

**Validation:** Review one-stop and multi-stop trips with sources, without
sources, with missing photos, and with unverified hours in both languages and
themes. A reader must be able to identify schedule status, each available
source, estimated durations, and unknown opening hours without opening a
tooltip. Independently compare any source-quality claim with actual provider
results; mocked browser fixtures can verify presentation only.

### P1 — Make chat edits easy to request and review

The open chat currently offers a few example requests. Ensure its help covers
the supported trip-edit tasks: add, remove, replace or reorder a stop; change a
day or time; and extend or shorten a trip. Keep examples concise and localized.
After a request, show the returned committed, rejected, unchanged, or provider
error status beside a plain-language explanation of the result. Keep the
previous itinerary visible during pending work and after a rejected edit.
Ordinary questions remain conversation-only and must not trigger needless
search or plan mutation. Saving remains a separate, explicit action.

**Validation:** Use mocked browser flows for each edit category, an ordinary
question, a rejected candidate, a provider error, and a pending turn. Confirm
the prior plan remains unchanged until a valid edit commits, status matches the
observed result, changing language preserves the pending turn, and an accepted
result integrates once after navigation. Check keyboard focus, composer use
with Vietnamese input, and usable itinerary review at phone and desktop widths.

### P1 — Preserve trip-first wayfinding on narrow screens

Keep destination, start date, day count, and the create/revise action grouped
before the itinerary. Keep the current plan and explicit save action easy to
find after creation. For multi-day plans, keep day links touch-friendly and
visibly identify their destination section; one-day plans need no day-link row.
Keep the five public guide steps and direct guest/sign-in actions, while
checking that mobile spacing does not bury the first trip action beneath
decorative material.

**Validation:** At 390×844, confirm guest preview and sign-in actions are easy
to reach on the public landing, then confirm the trip-start action is easy to
reach in the planner. Exercise a one-day trip and a 14-day trip, including
keyboard navigation to the final day. Confirm the chosen day heading is not
hidden by sticky headers, the current trip remains on screen during pending
revision, and no content or source credit clips at 390, 768, 1024, or 1440 px.

### P2 — Test the full review-to-save loop

Review one complete task path across setup, itinerary, chat, and explicit
snapshot save. Keep live trip state session-only, preserve the original source
references in saved read-only snapshots, and distinguish saving from applying
a chat edit. Use the current product UI and real API contract; do not add a
mock itinerary preview to the public guide.

**Validation:** With mocked responses, create a trip, inspect a stop's source
and estimate labels, request a bounded edit, review its result, and save only
after the validated plan is visible. Confirm the saved snapshot is read-only
and has the original sources, while a rejected edit cannot change or
implicitly save the previous plan. Live source relevance and account ownership
need separate authorized checks.

### Oil UI reference boundary

Use the public [Oil UI repository](https://github.com/oil-oil/oil-ui) as a
reference for task-first screens, real desktop/mobile screenshot review,
lightweight walkthroughs of primary flows, and removing decoration that does
not support the task. Its README marks renovation of an existing codebase,
multi-page design-system governance, and deeper polish loops as Pro features;
these proposals are this project's own review, not a claim to use those
features. Do not copy Oil UI assets, example pages, code, or Pro-only material.
Keep the project's accepted design system and product contracts as the source
of truth.

## Implemented UI/UX update — 2026-12-11

The mobile chat launcher now checks visible headings and controls as well as
the trip form and save action before moving its fixed position; closing chat
returns focus to a visible launcher. The itinerary cover separately labels
schedule validation and the presence or absence of source links. The source
indicator reflects only the current plan's actual references and makes no
claim about source coverage or accuracy; stops without references say so
beside their other evidence labels.

Chat examples now cover adding, removing, replacing, reordering, rescheduling,
and extending or shortening trips in Vietnamese and English. The latest
assistant reply carries the returned committed, rejected, unchanged, or
provider-error status and validation explanation. Multi-day links remain
touch-friendly anchors to named day sections; one-day plans have no link row.
The mocked create, edit, review and explicit-save path verifies that saved
snapshots retain their source references and stay read-only.

Frontend type-check and production build passed. Mocked Playwright passed 107
checks with nine intentional mobile-project viewport skips. Layout behavior was
checked at 390, 768, 1024 and 1440 px; screenshots were reviewed at 390 px in
Vietnamese light/dark themes and 1440 px in English light/dark themes. Live
source relevance, account ownership and deployed behavior remain unverified.

## Implemented update: responsive light and dark themes — 2026-12-11

The public landing and planner offer accessible bilingual theme controls. The
first visit follows the operating-system preference; later visits use the
browser-persisted choice. Dark colors cover landing, planner, itinerary, chat,
saved-tour and administration surfaces while preserving their behavior.
Frontend check/build passed. Mocked Playwright passed 97 checks with nine
intentional mobile-project viewport skips; theme screenshots were reviewed at
390, 768, 1024 and 1440 px. Live account, provider and deployed behavior were
not tested.

Follow-up on 2026-12-11 softened chat and guide motion, reduced hover lift, and
disabled transitions and animations for reduced-motion users. Frontend
check/build passed; mocked Playwright passed 99 checks with nine intentional
mobile-project viewport skips, including motion reversal and reduced-motion
coverage.

## Implemented update: runtime image health failure — 2026-12-04

Main deploy run 47326659935 built successfully but its new app container exited
during startup. Reproduction with the runtime image and safe local settings
showed `ProviderCallBudget.from_environment()` trying to create
`/app/.local/provider_admission.sqlite` as the non-root app user, which raised
`PermissionError`. The image now provisions an app-owned runtime data directory;
Compose stores provider admission data there in a persistent named volume. A
safe local runtime image reached Docker `healthy` and returned HTTP 200. The
offline suite passed 330 tests with one optional PostgreSQL test skipped;
isort, Black, flake8 and Ruff passed. The failed production rollout restored
the prior image; this fix has not been deployed.

This plan tracks remaining acceptance and concise changes that affect it.
Product requirements and accepted architecture are defined in the
[project charter](project-charter.md) and [ADRs](adr/README.md).

## Implemented update: guest preview and provider admission — 2026-12-04

Visitors can create and interact with a session-only preview before sign-in.
Guest trips are limited to three days and three planning interactions; signing
in remains required to save a tour or use account-owned features. The server
limits session issuance and turns by coarse normalized network identity and
opaque trial session, requires guest CSRF for state changes, caps request body
size, retains bounded worker/queue capacity, and atomically reserves a
conservative input-token bound plus each role's maximum output before every
model request. One daily/monthly aggregate covers all model roles, fallback
attempts and repairs. Separate daily/monthly aggregates limit Tavily and Brave
calls and retain provider-specific usage attribution. Durable
host-shared counters coordinate worker processes and restarts on one host.
Provider requests retain their existing per-call timeouts. Saved-tour routes
remain owner-scoped. Offline verification passed 324 tests with one optional
PostgreSQL test skipped, including atomic cross-worker reservations, persisted
daily/monthly aggregate usage, and model/search-provider denial before provider
calls.
Isort, Black, flake8, Ruff and diff checks passed. Frontend type-check and build
passed; mocked Playwright passed 93 checks with seven intentional mobile-project
skips. Live provider, proxy, multi-host and deployed behavior remain unverified;
a multi-host deployment still needs a shared transactional budget store.

## Implemented update: model request timeout — 2026-11-30

Each Coordinator, Planner and Chat provider request now allows up to 120
seconds through OpenAI or Ollama. This is a per-request timeout, not a total
turn deadline; generation limits, retries, fallback order and graph bounds are
unchanged. Targeted adapter/fallback checks passed; full offline verification
passed 314 tests with one optional PostgreSQL skip. Python quality checks
passed. Live provider timeout behavior remains unverified.

## Implemented update: Chat place patch proposals — 2026-11-30

For `add_place` and `replace_place`, Planner now returns a typed patch for one
place. The Planner reconstructs the full candidate from the current itinerary,
preserving unaffected entries and the target entry's ID and schedule on a
replacement. Existing grounding, schedule validation, bounded repair and
validate-before-commit behavior remain. Explicit day/time requests are enforced.
Verification passed 314 tests with one
optional PostgreSQL skip; isort, Black, flake8 and Ruff passed. Live model
latency, the supplied LangSmith trace timing and deployed behavior remain
unverified.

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
provider, account and deployed behavior remain unverified.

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

## Account-session update — 2026-11-24

Account-session behavior was updated to support an optional remembered sign-in
while preserving explicit sign-out, revocation, and owner checks. Live itinerary
and conversation state remain session-only. Offline checks passed; live account
flows and deployed behavior were not verified.

Offline verification passed 281 tests with one optional storage test skipped.
Frontend check/build, Python quality checks and 52 mocked browser checks passed;
two duplicate viewport sweeps were skipped. Storage migration and live account
flows were not verified.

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
latency, account and deployed behavior remain unverified.

## Implemented update: administrator model settings — 2026-11-21

The authenticated administrator page now configures provider, model identifier,
supplementary role guidance, temperature, top-p and output-token limit for the
three existing runtime roles. Settings persist in SQLite or PostgreSQL and
record an audit event without prompt contents. Each new turn reads one
immutable snapshot; an in-flight turn keeps its original settings. Provider
Provider-specific operational values remain deployment-owned.
LangSmith model inputs/outputs are hidden when tracing is enabled.

Offline verification passed 267 tests; one optional PostgreSQL saved-tour test
was skipped because its opt-in settings were unset. Frontend check/build and
42 mocked Chromium checks passed; two duplicate viewport sweeps were skipped.
Screenshots at 390 and 1440 px were reviewed. Python formatting/lint checks and
diff checks passed. No live account flow, live model, storage migration or deployment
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
language switching and existing source/photo/chat behavior. Live account,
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
quality checks passed. No live account, provider, owner-isolation or deployed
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
px for overflow, obscured actions and reduced motion. Live account, provider,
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

Historical local runtime checks confirmed app health and a successful public
health response. Recreating the app cleared session-only state. A source-level
pre-deploy schema check was added, but it does not establish browser acceptance
or live account behavior.

## Remaining work

### 1. Account-flow acceptance

- Verify account entry, private planner access, sign-out and identity linking
  in the target browser and deployment.
- Verify account status controls and administrator access flows. Do not claim
  live account changes without an authorized operation and post-check.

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
2026-11-17 Compose update; no live account request or browser flow ran.

See [project status](../PROJECT_STATUS.md) for the concise evidence snapshot,
the [learning log](learning-log/2026-10-14-scope-reset.md) for recent
operational decisions, and CI/experiment artifacts for historical check output.
