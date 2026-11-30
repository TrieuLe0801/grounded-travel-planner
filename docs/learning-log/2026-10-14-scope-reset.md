# Learning Log — 2026-10-14 Scope Reset

## 2026-11-30 — Streamlit UI removal

- The user requested removal of Streamlit from the UI. Its pages, dedicated
  tests and fixtures, launch instructions and package dependency were removed.
  Shared graph SVG and background turn modules remain because FastAPI uses them.
- The earlier decision below to retain legacy Streamlit source is superseded.
  React and the Python HTTP adapter remain the supported product UI path.
- Verification: 28 focused tests and 309 full-suite Python tests passed, with
  one optional PostgreSQL skip. isort, Black, flake8, Ruff, lock validation,
  package build, frontend check/build and diff check passed. Live and deployed
  behavior were not tested.

## 2026-11-30 — Streamlit retired from product scope

- The user confirmed Streamlit is no longer used. React and the Python HTTP
  adapter are the supported UI path. Streamlit source remains in the repository
  as legacy code; no removal or runtime change was requested.
- The past-date warning therefore applies to the supported trip selector.
  Freeform Chat date edits are a separate interaction and were not changed.

## 2026-11-30 — Warning before past-date trip requests

- The user requested a warning before creating or editing a tour with a start
  date before today. The current React selector covers initial creation and
  structured same-destination revisions; changing destination also uses it.
- The browser compares the selected date with its local calendar date at submit
  time. A localized confirmation precedes any turn request or session reset.
  Cancelling leaves the current plan and form in place. The runtime still permits
  past dates when the user continues.
- Five focused mocked Playwright cases passed on desktop and mobile (10 checks).
  The full browser suite passed 88 checks with six intentional duplicate viewport
  skips; frontend check/build and diff check passed. Freeform Chat edits and the
  retained Streamlit form were not changed. Live and deployed behavior were not
  tested.

## 2026-11-29 — Progress during itinerary revisions

- The user requested a progress bar and completion percentage while updating
  an itinerary. The background runner previously created progress only when
  there was no current plan. It now tracks every structured itinerary request,
  including a same-destination revision, without changing ordinary chat.
- The prior plan remains visible while a revision is pending. The session API
  returns completed-stage progress from 0 to at most 95 percent, then clears
  it when the turn finishes. Vietnamese and English labels now describe both
  creation and revision. The percentage does not estimate remaining time.
- Independent verification: 314 offline tests passed, one optional PostgreSQL
  skip; isort, Black, flake8, Ruff, frontend check/build and diff check passed;
  78 mocked Playwright checks passed with six intentional viewport skips.
  Live providers, Auth0 and deployed behavior were not tested.

## 2026-11-29 — Same-place itinerary revisions

- The user changed the form contract: place the trip selector before the live
  itinerary. Changing only the start date or day count for the same destination
  creates a new revision of the current trip. Changing the destination starts
  a new trip.
- For a same-destination revision, retain existing stops where possible and
  adjust only the necessary parts. Every added day still needs a grounded stop.
  The current plan remains intact if the revision fails validation.
- The runtime now routes changed structured requests to a same-trip revision
  or a new trip. Revisions retain plan identity and existing source data;
  validation preserves the current plan on failure. The UI labels each action
  separately and leaves unchanged values inactive. The mobile chat launcher
  clears the full-width save action when their visible areas intersect.
- Offline tests passed 311 with one optional PostgreSQL skip. isort, Black,
  flake8, Ruff, frontend check/build, diff check and 76 mocked Playwright
  checks passed; six duplicate viewport checks were skipped. Phone and desktop
  screenshots showed no clipping or horizontal overflow. Live provider, Auth0
  and deployed behavior were not tested. PR #48 for the preceding form change
  had already merged before this request.
- The first unconfigured pytest collection had four errors because required
  model names were absent; the rerun with synthetic CI model names passed.
  Earlier browser runs exposed chat intent routing, retained-stop normalization,
  a date locator ambiguity and mobile save width; each was fixed before the
  full passing run.

## 2026-11-29 — Keep next journey form after planning

- The user reported that "Chuyến đi tiếp theo" vanished after a tour was
  created. The React `!state.plan` guard removed the entire form.
- The form now follows the current itinerary. The current plan and save action
  remain first. A new trip requires confirmation and successful session reset
  before submission; cancellation or reset failure preserves the plan.
- Frontend check/build, diff check, and 70 mocked Playwright checks passed;
  six duplicate viewport checks were skipped. Phone and desktop screenshots
  showed no clipping or horizontal overflow. Live/deployed behavior was not
  tested. The user subsequently requested commit and PR creation.

## 2026-11-29 — Landing route and save action spacing

The user removed the repeated planning link below the public five-step guide.
Four curved, dashed decorative segments now connect its numbered steps like a
map route, without depicting a real journey. The sign-in card heading and its
direct account actions remain. The live itinerary cover keeps destination,
date and explicit save in order. Its larger save button fills the action width
on phones; on wider screens the button and description share a row to reduce
unused space. Saved-tour details remain read-only.

Frontend check/build and `git diff --check` passed. Focused mocked Playwright
cover verification passed one check; the full suite passed 66 checks with six
intentional duplicate viewport skips. Vietnamese and English landing and live
cover screenshots at 390, 768, 1024 and 1440 px showed no clipping or
horizontal overflow. The initial concurrent Playwright attempt failed while
writing artifacts, and a following attempt found a leftover Vite port; after
stopping that server, the independent full run passed. No matching pre-change
baseline image was available, so the visual comparison used screenshots from
before and after the save-action adjustment in this session. Python checks,
live Auth0/providers and deployment were not run for this frontend-only change.

## 2026-11-29 — Connected landing guide flow

The user requested graph or flow imagery to make the web guide livelier. The
public landing's five-step guide now uses a connected flow diagram with numbered
nodes and all five existing local SVG scenes. Phones show a left spine; wider
screens alternate cards around a central spine. Vietnamese and English copy,
direct sign-in actions, the guide return link and reduced-motion behavior remain.

Frontend check/build and `git diff --check` passed. The full mocked Playwright
suite passed 66 checks with six intentional duplicate viewport skips. Browser
checks covered flow order and connectors, English copy, guide link focus and
navigation, direct sign-in actions, motion, and 390/768/1024/1440 px layouts.
Before/after Vietnamese screenshots and English screenshots showed no clipping
or horizontal overflow. Live Auth0, model/search providers and deployment were not checked.
Python checks were not applicable to this frontend-only change.

## 2026-11-29 — Live itinerary save action layout

The user clarified that the two-column problem was the live itinerary cover
containing the Save tour button, not the saved-tour archive. The cover now places
the explicit save action below the destination and date at every width. The
archive retains its prior list/detail layout; saved snapshots remain read-only.

The focused mocked Playwright cover check passed at 390, 768, 1024 and 1440 px
in Vietnamese and English. It checks the save action's position, the saved
cover's lack of a save action and horizontal overflow. The full mocked browser
suite passed 65 checks with five duplicate viewport checks skipped. Frontend
check/build and diff checks passed. Screenshots showed no clipping or obscured
controls. Live Auth0, database flows and deployment were not tested.

## 2026-11-29 — Year selector and itinerary creation progress

The user requested a year selector instead of typed entry in the start-date
calendar and a visible percentage while creating a tour. React now offers a
sliding, localized year list. Selecting a month or year only changes the viewed
calendar; choosing a day commits the ISO date. Month arrows, day keyboard
navigation, Escape/focus return and 44 px targets remain.

The web API exposes a session-owned progress snapshot for a new itinerary turn.
The background runner updates it after completed LangGraph nodes and keeps it
below 100 while pending; the UI displays the stage and percentage in Vietnamese
or English. This is stage progress, not an estimate of remaining minutes. Chat
progress remains in its panel, and Streamlit retains the existing graph invoke
path through an explicit web-only opt-in. Result collection clears progress.

Focused Python and browser tests passed. Final verification passed 306 offline
tests with one optional PostgreSQL skip; frontend check/build, isort, Black,
flake8, Ruff and diff checks passed. The mocked Playwright suite passed 65
checks with five intentional duplicate viewport skips. Tester reviewed calendar
and progress screenshots at 390, 768 and 1440 px in Vietnamese and English;
all 12 cases had viewport-sized scroll width and no observed clipping. A first
pytest collection needed the four CI model environment variables. A concurrent
pytest/build rerun briefly raced while Vite rewrote `frontend/dist`; the
sequential rerun passed. Live providers, Auth0 and deployed behavior were not
tested; no deployment ran.

## 2026-11-28 — Validated itinerary and saved-tour cover layout

The user reported an unreasonable text layout in the cover above the validated
itinerary and saved tour. A shared `PlanView` flex row separated the date from
the destination: on desktop the date floated beside the save action, while a
saved tour pushed it to the far right. The cover now groups status, destination,
revision, and date in reading order. The live save action is a separate column
on wide screens and stacks below on smaller screens; saved snapshots remain
read-only. A long mobile destination initially overlapped the fixed chat
launcher, so the identity column now reserves room on phones.

The focused browser regression first reproduced the chat overlap, then passed
after the fix. Frontend check/build, `git diff --check`, and the full mocked
Playwright suite passed: 61 checks, five intentional duplicate skips. Tester
reviewed live and saved covers at 390, 768, and 1440 px in Vietnamese and
English, including a long destination. Live Auth0, deployed behavior, and
provider flows were not checked.

## 2026-11-28 — Quick departure date selection

The user asked to choose the departure day, month, and year without stepping
through months using arrows. The React calendar now offers a localized month
selector and four-digit year entry. A valid year changes the viewed month
immediately; the trip date changes only after selecting a day. Existing arrows,
day-grid keyboard navigation, Escape/focus behavior, and ISO API values remain.

Focused Playwright initially reproduced two races: typing a year then choosing
a month lost the year, and typing a year then clicking a day lost the selection.
Immediate valid-year navigation fixed both; the same regressions passed on
retest. Five focused Chromium checks passed. Frontend check/build and the full
mocked browser suite passed: 60 checks, four intentional duplicate skips.
Tester inspected open-calendar screenshots at 390 and 1440 px without observed
clipping. Live Auth0, deployed behavior, and provider flows were not tested.
No deployment ran during this change.

## 2026-11-28 — Landing and five-step guide polish

The user requested a livelier landing page and clearer, more engaging usage
guide based on the project-owned motion guidance. The React landing retains
direct sign-in, language selection, all five local SVG guide scenes, source and
estimate labels, unverified opening-hour explanation, and explicit read-only
save behavior. Vietnamese and English guide copy was simplified. Chapter
numbers and accents now establish progression; guide cards enter briefly on
view and respond to hover, while reduced motion keeps content static and
visible. The hero artwork remains static under the local design system.

`npm run check`, `npm run build`, and `git diff --check` passed. The focused
landing Playwright run passed 12 checks with two intentional duplicate mobile
skips; the full mocked browser suite passed 53 with three such skips. Tester
reviewed Vietnamese screenshots at 390, 768, and 1440 px and English desktop:
no clipping or overflow observed. Live Auth0, deployed behavior, and provider
flows were not checked. No deployment ran during this change.

## 2026-11-28 — Motion skill and agent guidance review

The user requested a read-only review of external animation skills, then an
update to project-owned skills and development agents without using the external
skills directly. Reviewed LottieFiles motion-design, SvaraNova web-motion, and
mblode ui-animation against the current React CSS, design system, UI skill,
browser skill, and five development roles. Their sources are:

- https://github.com/LottieFiles/motion-design-skill/blob/main/skills/motion-design/SKILL.md
- https://github.com/SvaraNova/skills/blob/main/frontend/web-motion/SKILL.md
- https://github.com/mblode/agent-skills/blob/main/skills/ui-animation/SKILL.md

The project-owned UI skill now asks for a motion purpose, trigger, end state,
and reduced-motion result per affected state. It favors interruptible CSS,
preserves immediate focus and visible content, and avoids layout shifts.
Browser guidance covers reversal, reduced motion, and content visibility.
Researcher, Planner, Coordinator, and Tester instructions now carry those
responsibilities. No third-party bundle, frontend dependency, application
animation, or runtime agent was changed. This is guidance only; browser and
live application behavior were not tested.

## 2026-11-27 — LangSmith deprecated endpoint inventory and SDK upgrade

The user approved a four-phase migration. Read-only inventory found no
deprecated LangSmith SDK calls or direct HTTP paths in current executable
source. Three Python run queries already use the SmithDB-backed API. The
running app container has LangSmith 0.14.8 and the newer usage query, so the
origin of the recorded deprecated calls is still unverified.

The user approved upgrading the SDK, retaining the synchronous administrator
handler with a separate client per request, and moving live search smoke retries
onto one event loop. LangSmith 0.16.2 requires Python 3.11; Python 3.10 remains
in the project contract, so the lockfile selects 0.14.17 there and 0.16.2 on
Python 3.11 or later. Focused tests passed on both versions. Independent
verification passed 302 tests with one optional PostgreSQL skip; isort, Black,
flake8, Ruff, lock validation, package build, and deprecated-call search passed.
No live LangSmith request, deployment, push, or pull request ran. Real concurrent
administrator reads and disappearance of recorded deprecated traffic remain
unverified.

## 2026-11-26 — User-selected Ollama replacement

After reviewing the local benchmark and its limitations, the user explicitly
selected `qwen3:8b` to replace the current Ollama model. Apply this to existing
Ollama model selections without changing provider routing, generation budgets,
or plan validation. This is a user-selected runtime configuration change, not
a claim that the model passed the Planner quality gate. The deployment
`.env` now selects `qwen3:8b`. The app-only container
recreation used the same image and passed Compose health and HTTP checks; the
running environment confirms the new fallback and unchanged primary role
settings. Session-only unsaved state was cleared by app recreation.

## 2026-11-26 — Trace visibility and balanced local model selection

The user explicitly selected LangSmith input/output visibility for every traced
run, including prompts and answers. This supersedes ADR 0024's blanket hiding
policy; credentials remain prohibited in model inputs and recognized secrets
must be redacted. Source implementation and independent offline verification
are complete: 301 tests passed, one optional PostgreSQL test skipped, and all
four Python quality checks passed. Synthetic LangSmith readback passed all
13 checks; evidence is recorded in the experiment.

The user prioritizes both speed and Vietnamese/English response quality on the
local Apple M1 with 16 GiB RAM. Compare the current 4B model, installed Qwen3 8B,
and Qwen3.5 9B using paired synthetic tasks before changing runtime settings.
The comparison favors Qwen3 8B for Chat-only evaluation; all three failed at
least one schedule check, so no Planner replacement is supported. The user
subsequently selected 8B as the fallback despite that limitation. See the [experiment](../experiments/2026-11-26-local-model-comparison.md).
No deployment, commit, or push was requested.

This log keeps recent user decisions and operational events that help explain
current status. The [charter](../project-charter.md) and accepted ADRs are the
source of truth for product and architecture. Historical test output belongs
with its CI run or experiment artifact.

## 2026-11-24 — PostgreSQL remember-login repair

- The new app queried `auth_sessions.remember_login` before the live database
  had that column. Public `/api/auth/me` returned HTTP 503 for an invalid
  cookie, although the root health check passed. The deployment path lacked a
  schema gate before replacing the app container.
- The poller was paused and the app stopped. A 13 MB owner-only `pg_dump` was
  restored to a temporary database; counts matched 9 users, 55 sessions and
  19 saved tours. The idempotent migration was applied twice. The new boolean
  column is `NOT NULL DEFAULT false`; all 55 existing sessions are false.
- The restarted app is healthy, and public `/api/auth/me` with an invalid
  cookie now returns HTTP 200 with `authenticated: false`. The temporary
  database was removed and the poller lock released. No real authenticated
  browser flow was checked. A source-level pre-deploy schema gate now checks
  the new app's required column before container replacement; deployment of
  that gate itself remains unverified. The source and Docker test stages passed
  282 tests with one optional PostgreSQL skip; Python quality, Bash syntax,
  diff and runtime/frontend image builds passed.

## 2026-11-24 — Remember login without a fixed deadline

- The user changed the opt-in policy to no fixed server deadline and accepted
  cookie renewal on app use. Browser limits or deletion can still require a
  new sign-in; Chrome caps each persistent cookie to 400 days. Existing
  remembered sessions retain their recorded 30-day expiry, and ordinary
  sessions retain the 30-minute idle limit. ADR 0016 records the amendment.
- The additional change uses existing SQLite and PostgreSQL expiry columns;
  the pending remember-login schema migration remains required before rollout.
  Logout, administrator revocation and session-only trip/chat state remain.
- Offline verification passed 281 tests with one optional PostgreSQL skip,
  frontend check/build, four Python quality checks and 52 mocked Playwright
  checks with two duplicate mobile skips. The browser heartbeat was checked
  with a fake 24-hour clock. PostgreSQL migration, live Auth0, real elapsed
  browser persistence and deployment were not checked.

## 2026-11-24 — Remember login

- The user selected an unchecked “Remember login” option. Without it, the
  account session expires after 30 minutes idle; with it, the server and cookie
  enforce a 30-day absolute limit. The choice applies to direct Google,
  password, email-code and signup flows. ADR 0016 records the decision.
- Source implementation covers signed login state, SQLite and PostgreSQL
  session records, the bilingual landing card and an explicit schema migration.
  Existing databases need a backup and write pause before migration and rollout.
- Offline tests passed 276 with one optional PostgreSQL skip. Python quality,
  frontend check/build and 50 mocked Playwright checks passed; two duplicate
  mobile sweeps skipped. SQLite migration was tested offline. PostgreSQL
  migration, live Auth0 and deployment were not checked.

## 2026-11-21 — CI/CD review and main branch protection

- The user clarified that a successful merge into `main` must trigger Mac app
  deployment. ADR 0019 now selects `main` as the poller's source. Deployment
  still requires a successful push workflow for the exact commit; missing,
  pending or failed CI does not deploy. Migrations remain explicit.
- The CI workflow already verified pull requests targeting `main` and the
  feature branch, but push verification covered only
  `feature/travel-ground-planner`. The workflow change also targets pushes
  to `main` and uses the repository-wide flake8 command. Until it reaches
  `main`, no push CI run for that branch exists.
- The `main` ruleset now requires the GitHub Actions `verify` check. The Mac
  LaunchAgent now polls `main` with its local deploy gate enabled. The current
  `main` SHA has no push CI run, so the poller waited and did not deploy. The
  checkout, app image and healthy PostgreSQL container stayed unchanged.
  No database migration ran during the branch switch. The runtime settings
  tables already exist; a pre-migration archive parsed successfully, while a
  full restore and write-pause evidence remain unverified.
- Local verification passed: `uv sync --frozen`, 267 offline tests, isort,
  Black, flake8, Ruff, frontend install/check/build, 46 mocked Playwright
  checks, Compose configuration, Mac deployment preflight and diff check.
  One optional PostgreSQL test and two duplicate viewport sweeps skipped.

## 2026-11-20 — Travel and exploration redesign request

- The user requested research and implementation of a travel and exploration
  interface. The selected brief uses an editorial travel-guide composition,
  preserving the existing palette, typography, local guide illustrations and
  product interactions. Scope is frontend presentation; no deployment requested.
- Research, preservation criteria and baseline evidence are recorded in the
  [redesign record](../experiments/2026-11-20-travel-exploration-redesign.md).
  Baseline Playwright passed 32 checks with two duplicate viewport sweeps skipped.
  The redesign is implemented in React/CSS/i18n and the local design system.
  Frontend check/build and 34 mocked browser checks passed; two duplicate
  viewport sweeps skipped. Source/credit labels, saved-detail read-only behavior,
  chat focus/Escape and pending locale preservation are covered. Tester reached
  its usage limit after initial checks and added coverage; the primary session
  completed the final run and screenshot review. No Python, live provider,
  deployed/Auth0 checks or deployment ran for this frontend-only change.

## 2026-11-20 — Development skill and agent refresh

- The user requested a project reread, skill cleanup and selective adaptation
  from Hallmark without copying its skill. Four project skills and five roles
  remain. Transfer guidance moved into `docs/codex-workflow.md`; its duplicate
  skill and manifest were removed. No usage telemetry was available.
- UI guidance now defines audit/polish/redesign scope, a brief and interaction
  inventory, preservation checks and independent review. Existing tokens,
  components, SVG guide, accessibility and Playwright remain authoritative.
  Removed obsolete formatter exclusions for the previously deleted UI bundle.
- Four skill manifests, seven TOML files, remaining YAML manifest and progress
  JSON passed validation. Active-reference review and `git diff --check` passed.
  `uv run isort --check-only . .codex/hooks/format_python.py`,
  `uv run black --check . .codex/hooks/format_python.py`,
  `uv run flake8 . .codex/hooks/format_python.py` and
  `uv run ruff check . .codex/hooks/format_python.py` passed.
- The initial parser check was blocked by sandbox access to the uv cache;
  its authorized rerun exposed `ModuleNotFoundError: No module named 'tomllib'`
  under Python 3.10. Using installed `tomli` passed without adding dependencies.
  The Tester agent hit its usage limit; the primary session performed verification.
- Application tests, frontend builds, browser/live-provider checks and deployment
  were not run because this changes guidance and lint configuration only.
  Fresh-session agent discovery was not tested. Personal/plugin skills and
  product acceptance are unchanged.

## 2026-11-20 — Implemented UI trend proposal priorities

- Based on the review, moved landing sign-in above the introduction on mobile,
  grouped itinerary identity and explicit snapshot save, added accessible day
  links for longer plans, compacted missing-photo feedback, corrected English
  day singular/plural, and raised language/calendar targets to 44px.
- Kept all five guide steps, session and pending-turn language behavior, reset
  confirmation, saved-tour read-only behavior, source links, photo credits,
  estimates and unverified-hours labels. No new image, package or API/runtime
  behavior was added.
- Frontend check/build and diff check passed. Playwright passed 17 mocked
  Chromium checks, including phone/tablet/desktop widths, keyboard day jump,
  missing photo, touch targets and pending language switch. Screenshots were
  generated at 390/768/1024/1440px; landing and itinerary were inspected at
  390/1440px. Live Auth0, providers and deployed flows were not checked.

## 2026-11-20 — UI trend research and proposed next steps

- The user requested current UI design research, comparison with the project,
  and a modification proposal. This request covers research and planning;
  application changes and publishing are not part of this research pass.
- The [review and proposal](../experiments/2026-11-20-ui-trends-review.md)
  compares external design references with source and mocked browser evidence
  at `bdf3e35`. It prioritizes earlier landing actions, trip-header hierarchy,
  day navigation and compact missing-photo states while retaining the existing
  design system and source attribution. These remain proposals.
- A fresh Chromium run passed 10 mocked checks. Landing and itinerary
  screenshots were inspected at phone and desktop sizes. No application code,
  product acceptance count, deployment state or live-provider evidence changed.

## 2026-11-20 — Plan-first interface layout

- The user requested another interface analysis and layout improvement, with
  imagery and effects where useful. Screenshot review showed the trip form
  delaying the current itinerary, narrow desktop day cards and a large gap
  before the illustrated public guide. The current plan now leads the workspace;
  New Trip remains the confirmed reset path. Day cards use full width with
  credited photos beside place details on desktop. Landing guide cards are
  wider and appear sooner.
- Existing local SVG guide illustrations and source-attributed place photos
  meet the visual need. No additional image or motion was added.
- Frontend check/build, diff check, 18 mocked Playwright checks, 246 offline
  tests, and Python quality checks passed. Two duplicate browser sweeps and
  one optional PostgreSQL test were skipped. Live flows remain pending.

## 2026-11-20 — React interface refresh

- The user asked to run an interface update using the revised project UI skill.
  The landing, planner, chat, saved-tour, profile and administrator surfaces now
  use clearer bilingual copy and a consistent visual hierarchy. Ordinary chat
  remains available before an itinerary exists.
- Screenshot review found the floating chat button obscuring actions at phone
  and tablet widths. The phone create action now leaves room for that button;
  tablet and desktop use a sticky-header chat control instead. The admin view
  does not offer chat.
- Frontend check/build and diff check passed. Playwright passed 16 mocked
  browser checks with two intentional duplicate-sweep skips. Screenshots at
  390, 768, 1024 and 1440 px were reviewed. Live Auth0, providers, owner
  isolation and deployed flows were not run.

## 2026-11-19 — Playwright browser evaluation workflow

- The user directed test and evaluation skills and agents to use Playwright.
  Tester now follows a project-authored browser evaluation skill. Frontend
  browser tests cover the public landing in desktop and mobile Chromium with
  mocked authentication. Live Auth0, saved-tour and source-quality acceptance
  remain separate and must be observed on the actual target.
- `npm run check`, `npm run build` and `npm run test:browser` passed. Playwright
  ran four checks across desktop and mobile Chromium. The first sandboxed
  browser run could not bind localhost (`EPERM`); the permitted rerun passed.

## 2026-11-19 — Frontend and UI skill guidance

- The user asked to read [Taste Skill](https://github.com/Leonxlnx/taste-skill)
  and update related frontend/UI skills and agents. The project-authored UI
  skill now asks for task-first copy, real product states, one coherent layout,
  purposeful motion and rendered browser review at phone, tablet and desktop
  widths. Planner, Coordinator and Tester carry the matching responsibilities.
  Project photo attribution, grounded claims, reduced motion and the existing
  design system remain authoritative. No external skill bundle was installed.

## 2026-11-19 — Itinerary and chat feedback

- The React itinerary page uses plain progress text while creating an
  itinerary. Chat progress and submission errors stay in the chat panel.
- Ordinary chat responses do not show a page-level notice. Committed or
  rejected itinerary changes from chat show a short localized status, without
  repeating the assistant's chat response.
- `npm ci --offline`, `npm run check`, `npm run build` and `git diff --check`
  passed. Browser QA did not run.

## 2026-11-19 — Landing usage guide

- The user requested usage guidance before entering the app, with animation
  on the landing page. The public landing now contains a bilingual five-step
  guide and reduced-motion-aware entrance animation. Authentication and
  private planner access remain unchanged.
- The user then requested images and animation for the guide and removal of
  the guide jump button. Users reach the illustrated guide by scrolling; its
  cards animate on entering the viewport, and decorative SVG motion is disabled
  when reduced motion is preferred.
- The illustrated update passed frontend check/build, diff check, isort, Black,
  flake8 and Ruff. The offline suite passed 246 tests; one optional PostgreSQL
  test was skipped. Browser visual, mobile and reduced-motion checks did not run
  because browser access was unavailable.
- Frontend type check, build, diff check, isort, Black, flake8 and Ruff passed.
  The offline suite passed 246 tests with one optional PostgreSQL test skipped.
  Browser and live Auth0 flows did not run.

## 2026-11-17 — Authenticated view refresh

- PR #20 keeps the current React workspace view across refresh. Saved tours,
  profile and administrator views use the `view` query parameter; itinerary
  remains at `/`. The app restores private views only after checking the
  account, and non-admin accounts cannot restore the administrator view.
- The plan and conversation rehydrate from the same server session. Trip data
  is not stored in the URL, and graph inspection remains hidden.
- `npm run check`, `npm run build` and `git diff --check` passed. Browser QA,
  container recreation and deployment were not run; the active app uses another
  checkout.

## 2026-11-17 — Local Compose refresh

- Local Compose rebuilt the app from commit 34e20ba. The app and PostgreSQL
  were healthy; the local root returned HTTP 200. The Auth0 connection setting
  was present in the container, and its value was not recorded here.
- PostgreSQL was not recreated. Recreating the app cleared session-only
  itinerary, conversation and pending-turn state.
- The latest offline suite and Python/frontend checks predate this rebuild:
  246 tests passed, one optional PostgreSQL test was skipped. No tests,
  browser flow or live Auth0 request ran during the refresh.

## 2026-11-17 — Merged-account tombstone cleanup

- The user requested cleanup of a merged, non-administrator tombstone. Before
  the change, a database backup was verified and a guarded transaction was
  dry-run. The tombstone was then marked deleted and its email cleared; the
  merge mapping and audit history were retained.
- Post-check found no identities, sessions or tours on the target. The active
  administrator and their tours remained unchanged. No Auth0 request ran
  because the tombstone had no Auth0 identity.

## 2026-11-16 — Account-flow integration

- PR #16 and PR #17 were integrated with three-method identity linking,
  duplicate-account reconciliation and administrator deletion. Merged,
  deleting and deleted accounts cannot authenticate or be reactivated;
  account-owned tours and audit history are protected.
- The integrated offline suite passed 246 tests; one optional PostgreSQL test
  was skipped because its opt-in settings were unset. Python quality checks
  and frontend check/build passed. Browser account flows and live Auth0
  deletion were not exercised.

## 2026-11-15 — Account and host decisions

- The user confirmed www.citedtrip.app as the public host. ADR 0022 and the
  deployment record are authoritative for ingress and callback configuration;
  browser callback, OTP, planner and logout checks remain open.
- A user-confirmed duplicate application account was reconciled after backup
  validation and a rollback dry-run. The chosen existing account retained its
  tours; identities and access history were transferred under the guarded
  operator procedure. Runtime linking by email alone remains prohibited.
- Historical LangSmith usage is included through a persistent account alias;
  existing trace tags are not rewritten. See ADR 0023 and the implementation
  record for the account-usage behavior.

## 2026-11-21 — Development guidance review

- The user requested a project-authored requirements-question skill for the
  development agents, based on the interview pattern in mattpocock/skills.
  Focused clarification applies to blocking decisions; a deep interview needs
  an explicit request. Researcher and Planner identify questions, while the
  primary session asks and records the answers. Five project skills now exist.
- Reviewed mattpocock/skills against the existing project workflow. Adapted
  focused defect reproduction and separate goal/contract review into the
  project-authored delivery skill and development-agent instructions.
- Kept the four project skills and five roles. No external skill files, runtime
  agents, application behavior, or issue-tracker process were added.

## Durable decisions

| Decision | Canonical record |
|---|---|
| City/place sightseeing scope and product invariants | [Project charter](../project-charter.md) |
| Coordinator, Planner and Chat responsibilities | [ADR 0004](../adr/0004-city-sightseeing-two-agent-runtime.md), [ADR 0009](../adr/0009-coordinator-routed-chat-agent-and-trip-extension.md) |
| Bounded session context and shared Tavily node | [ADR 0011](../adr/0011-bounded-session-context-and-chat-search.md), [ADR 0012](../adr/0012-shared-tavily-tool-node.md) |
| Saved-tour storage and account ownership | ADRs 0014–0016 and 0021 |
| Administrator access, usage and deletion | [ADR 0023](../adr/0023-admin-access-and-account-usage.md) |
| Cloudflare public ingress | [ADR 0022](../adr/0022-cloudflare-tunnel-public-ingress.md) |

The old POC remains archived. Do not treat roadmap or planning progress as
evidence that the application, a browser flow or a live provider was verified.
## 2026-11-21 — Administrator runtime model settings

- Added active-admin configuration for provider, model, additive role
  instructions, temperature, top-p, and output-token limits across Coordinator,
  Planner, and Chat. Credentials, endpoints, and fallback models remain in the
  deployment environment.
- Settings and field-name audit records persist in the existing SQLite or
  PostgreSQL account database. An immutable per-turn snapshot keeps in-flight
  work stable. Admin prompt text is excluded from audit records; LangSmith
  inputs and outputs are hidden while tracing is enabled.
- Offline tests (267 passed, one optional PostgreSQL archive test skipped),
  frontend checks/build, 42 mocked browser checks, formatting and lint passed.
  PostgreSQL settings migration, live providers, Auth0, and deployment remain
  unverified. See ADR 0024.

## 2026-11-23 — Latency and 14-day trip proposal

- The user requested research and a proposal for lower suggestion latency and
  trips of up to 14 days. The current implementation and charter still cap trips
  at seven days; no runtime change has been made.
- In the requirements interview, the user selected at least one grounded stop
  per day in the initial 14-day itinerary, with further detail added through
  chat. Source quality and correctness take priority; a latency improvement
  must be demonstrated by measurement before it is claimed.
- Researcher and Planner proposed measuring per-stage and end-to-end latency,
  token usage, repair frequency, and source coverage before adjusting model or
  Tavily budgets. The proposal calls for coordinated 14-day bounds across
  contracts, graph, validation, both UIs, and tests. Implementation and live
  measurements remain pending.
- After the user identified the omitted interview handoff, the project-owned
  requirement and delivery skills and Researcher/Planner instructions were
  updated. Proposal work now asks unresolved product questions before Planner
  finalizes a dependent recommendation. This is a development workflow change;
  application behavior is unchanged.

## 2026-11-23 — Implemented two-week trip bound

- The user requested implementation of the previously selected 14-day option.
  New and edited trips now accept 1–14 days in runtime, React and Streamlit.
  An initial 14-day itinerary needs a grounded stop on every day; Chat can add
  detail. Extension and shortening retain the existing commit gates.
- Offline tests passed 271 with one optional PostgreSQL skip. Python quality
  checks, frontend check/build, 48 mocked Playwright checks and diff check
  passed; two duplicate browser viewport sweeps skipped. The first pytest
  collection attempt lacked configured test model names; rerun passed.
- Live 14-day model output, source quality, latency, Auth0 and deployment were
  not checked. Search/graph and model output-token budgets were not changed.

## 2026-11-26 — Local empty-output investigation and fallback preference

- The user requested investigation and a proposal, not implementation or deployment.
- The user permits switching to an explicitly configured fallback model when the
  local model returns empty output. The fallback destination has not yet been
  selected; the existing OpenAI-to-Ollama configuration does not define a reverse
  destination. This is a proposal input, not implemented runtime behavior.
- An offline probe reproduced validation failure when the Ollama adapter receives
  `None`. A synthetic native `qwen3.5:4b-mlx` request capped at 128 output tokens
  returned empty content, nonempty thinking, `done_reason=length`, and 128 evaluated
  tokens. This demonstrates a possible cause, not the cause of the reported app
  request at its actual token budget. The existing fallback tests passed (19).
- Proposed implementation must amend ADR 0010, preserve schema and plan validation,
  bound failover, prevent cycles, and retain the previous plan on final failure.
  No runtime code, deployment, or live acceptance status changed.

### Implementation decision — final Ollama fallback

The user authorized implementation and clarified that Ollama is the final
fallback, with no further destination. This supersedes the unresolved fallback
destination in the investigation above. Implementation retains one local attempt,
existing token budgets, and safe failure preserving the previous plan.

Implementation completed: Ollama remains the final fallback. Empty, thinking-only, truncated and invalid structured output now fail with safe classified errors; no retry or further provider is added, and the previous plan is preserved. Offline verification passed 294 tests with one optional PostgreSQL skip; all four Python quality checks passed. Live workload and deployment were not tested.

The first full pytest collection failed because required model environment names
were absent. Rerunning with the four synthetic CI model names passed. The optional
PostgreSQL test was skipped because its opt-in settings were absent. Narrow
regression checks passed 93 tests. No frontend/browser checks, commit, push or
deployment were performed. This handles unusable output; it does not establish
that the live model will stop producing empty responses.

### Disable Ollama thinking

The user explicitly requested disabling thinking. Ollama thinking is explicitly disabled through ChatOllama reasoning=False; output budgets are unchanged. A direct synthetic live probe with think=False returned valid JSON, no thinking, done_reason=stop and 5 generated tokens at a 128-token cap. This is not deployed-app acceptance.
The focused regression suite passed 93 tests. No commit, push or deployment ran.
Final verification after disabling thinking: 294 tests passed and one optional
PostgreSQL test skipped without opt-in settings. isort, Black, flake8, Ruff and
diff checks passed. An offline installed-LangChain probe confirmed the request
contains `think=False`.
