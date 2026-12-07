# Project Charter

Status: Active
Last updated: 2026-12-04

## Product

Grounded Travel Planner is a city/place sightseeing webapp. A user enters a
destination or place, a concrete start date and a day count from 1 to 14. The app
creates one current itinerary and lets the user chat to add constraints or make
bounded changes such as add, remove, replace, reorder, extend or shorten the
trip, change days and change times.

The UI and assistant default to Vietnamese and provide an English option. The
selected language is stored in the current session and captured when a turn is
submitted, so switching languages does not reset the plan, transcript or
pending work. New model-authored responses and itinerary prose follow that
captured language. User messages, place names, source titles and provider source
data retain their original text; internal intent codes, source evidence and
validation rules remain language-independent. App-rendered dates follow the
selected UI locale, including month and weekday labels in the trip-start date
picker; date values remain ISO in session and API data.

The itinerary also presents source-attributed place photos when available;
missing imagery leaves the text itinerary usable. The compiled LangGraph
diagram remains available to developers through the graph API, but its
inspection page is hidden from the user interface.

The current interface uses JavaScript and Tailwind on the same origin as a thin
Python HTTP adapter. The Streamlit interface has been removed. The
Coordinator/Planner/Chat runtime and validation rules remain in Python.

The itinerary page uses plain-language progress feedback while creating or
revising an itinerary. For a structured itinerary request, it also shows a
percentage based on completed processing stages; the percentage does not
estimate remaining time. The trip-start calendar offers month and year
selectors before the user chooses a day. Chat progress stays in the chat panel.
The itinerary page shows a completion notice for a committed itinerary change
or a rejected change, but not for an ordinary chat response.

The public React entry is a bilingual introduction page with a guide to
trip planning, sources, estimates, chat changes and saving. Visitors may start
a limited, session-only itinerary preview before sign-in. Preview is limited to
three days and three planning interactions; account sign-in is required to save
a tour or use other account-owned features. Account access is verified by the
server, and each signed-in live planner session belongs to one account. Public
preview state remains isolated to its browser session and is not durable.

Administrators can manage application access and view account usage. Users can
review linked sign-in methods and explicitly link an additional identity after
proving control of both accounts. Matching email alone never transfers account
ownership. The app does not store provider passwords.

Administrators also have a protected bilingual Usage & Limits view. It
separates aggregate reserved model tokens and Tavily/Brave calls by guest and
authenticated turn context, shows global daily/monthly remaining limits and
denials, and labels reservations as estimates rather than invoice cost. Active
administrators can pause guest preview and adjust bounded network/session,
turn, model-token, Tavily and Brave quotas. Changes apply server-side to later
admissions and record administrator, time and old/new values. The view and
audit storage retain no raw network address, prompt, credential or guest
identity. Category counters begin with this control rollout; prior provider
counters remain combined, and denial counts remain global.

The landing page also offers a bilingual guide to trip setup, source and
estimate labels, chat changes and explicit saving. Its five steps form a
connected flow with local illustrations and a decorative route. Guide entrance
motion respects reduced-motion preferences. Users scroll to the guide; it has
no separate start action. The guide remains public and does not request private
planner state.

Users can explicitly save a validated tour and later review its immutable,
read-only snapshot. Saving remains separate from committing an itinerary. Live
itinerary and conversation state remain session-only.

Clicking Home starts a fresh trip session and returns to the itinerary start.
It clears the live plan, conversation and trip-form draft while preserving the
selected language, account and saved-tour archive.

The trip selector appears before the live itinerary. Changing the start date
or day count while keeping the same destination creates a validated revision
of the current trip, preserving existing stops where possible. Each added day
needs a grounded stop. Changing the destination starts a new trip. A failed
revision leaves the current plan unchanged; saving remains an explicit,
separate action.

ADRs 0016 and 0021 define account-owned saved tours and require verified account
access for saved tours and other account-owned features. Guest preview does not
change account ownership or persist live itinerary or chat state. Live account
behavior and rollout require separate verification.

## Runtime Scope

The runtime has three roles:

- Coordinator: classifies the request in either supported language, reads
  bounded recent session history and produces a short handoff summary in the
  selected language for downstream roles.
- Planner: proposes every plan change and emits a typed search request when
  grounded plan recommendations need grounded search through Tavily and Brave.
- Chat: writes the final response in the selected language after deterministic
  policy nodes decide whether a candidate can be committed. When current facts
  are needed and search budget remains, Chat may request one shared search and
  cite only provider-returned sources; it never proposes or mutates the plan.
- `search_tools`: one shared LangGraph node executes typed search requests from
  Planner or Chat through cooperating Tavily and Brave providers. It is the
  only runtime node that calls search providers,
  and returns sources only to the requesting role.

The Coordinator, Planner and Chat roles use supported model providers. Their
default model assignments are `gpt-5.5`, `gpt-6.1-terra` and `gpt-4.1`,
respectively. Provider selection and model availability are deployment-owned
concerns. A failed model request preserves the prior plan. The webapp keeps the
live itinerary and conversation in session-local state. Only user-approved
saved tour snapshots use durable storage. It does not use LangSmith traces as
state storage.

An active administrator may adjust the provider, model identifier,
supplementary system guidance, temperature, top-p and output-token limit for
Coordinator, Planner and Chat. Settings are global, validated and audited.
Changes apply to new turns; each in-flight turn keeps its starting snapshot.
Administrator guidance cannot replace code-owned runtime guards, deterministic
product validation or graph/search bounds. Tracing may record model inputs and
outputs; credentials and private account data must not be supplied as model
inputs or trace metadata.

The webapp keeps the canonical plan, at most 12 conversation messages and a
rolling summary of at most 1,200 characters in session-only state. Coordinator
prompts receive at most eight recent messages of 600 characters each plus the
summary. Planner and Chat receive the summary and task-specific plan context,
not the raw transcript. Reloading the JavaScript page rehydrates the transcript
from the same in-memory session; reset creates a new isolated session. The app
does not use LangSmith traces as state storage.

Model/search turns run as bounded background jobs so they can continue while a
user navigates between app pages. Each session owns at most one pending turn and
integrates its result exactly once when the chat page polls or is reopened.

## Invariants

- Accept destination/place, a concrete start date and a selected day count.
- Search for actual information before sourced recommendations are claimed.
- When creating a new itinerary, schedule at least one grounded stop on every
  selected day.
- Never fabricate source URLs, opening hours or tool results.
- Source references must originate from normalized search results. The
  `source_place_mismatch` token-overlap rule is temporarily disabled because it
  rejected valid sources; source relevance remains an evaluation metric.
- Label estimated visit/travel times and unverified opening hours.
- Validate input, schedule range, overlaps and known opening-hour conflicts
  before committing a candidate.
- Preserve the previous current plan when validation fails.
- Chat can change trip length in either direction within the 1–14 day bound.
  Each added day needs a grounded stop. Shortening keeps stops on retained days
  and removes or reschedules stops from days beyond the new duration before
  committing the updated itinerary.
- Do not mutate the canonical plan from a background worker. Integrate a
  completed result only in its originating UI session.
- Changing language changes UI labels and the locale for future turns; it does
  not translate stored user messages, existing plan text, place names or source
  metadata, and it does not change an already-running turn's captured locale.
- Format app-rendered dates in the selected UI locale while keeping date values
  language-independent in session and API data.
- Ordinary chat should not mutate the plan or perform unnecessary search.
- Bound every turn to 8 graph steps, 2 shared Planner/Chat search calls and 1
  repair attempt. Chat skips search when the remaining graph steps cannot fit
  the tool node and its final response.
- Keep provider secrets out of model prompts, traces, logs and tracked files.
- Keep editable administrator guidance free of credentials and secrets. Admin
  model settings cannot change provider credentials, endpoints, deterministic
  validation, graph bounds, or search quotas.
- Visual enrichment never changes or blocks the validated current plan. Do not
  invent photos; show image creator, license and source-page credit.
- Only an explicit save action on a validated canonical plan creates a saved
  tour. Archive reads do not run agents/search or mutate the live plan. Every
  archive operation is scoped to a verified owner.
- Guest previews use an isolated anonymous session and cannot access saved
  tours or other account-owned features. Signed-in FastAPI sessions require
  verified ownership on every session-backed operation; a missing or
  mismatched account cannot read or change an account's state.
- Private planner and saved-tour routes require active account access. Only an
  active administrator can manage account access or read account usage; changes
  require CSRF and leave an audit event. Missing LangSmith cost must not show
  zero; trace token/cost totals are observed figures, not provider invoices.

## Non-Goals

- Search-history storage and restoration of archived tours into an editable
  session. Account-owned saved tours are in scope under ADR 0016; their live
  rollout is pending. PostgreSQL snapshot storage remains under ADR 0015.
- More runtime travel-specialist agents before this three-role vertical slice is
  executable and verified.
- Offline fixture claims represented as live sourced recommendations.
- Production booking, payments or reservation workflow.
