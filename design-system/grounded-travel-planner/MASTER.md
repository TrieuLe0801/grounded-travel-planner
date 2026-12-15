# Grounded Travel Planner Design System

Product UI uses an approachable, source-first travel-planning style. Follow
existing React/Tailwind components and tokens in `frontend/src/index.css`.

## Visual language

- Use blue `#2563eb` as the primary action color, light blue surfaces, white
  cards, and slate text.
- Use Lexend for headings and Source Sans 3 for body text.
- Use Lucide icons already provided by the app. Do not use emoji as icons.
- Keep gradients and shadows subtle. Do not add stock travel photography or
  imagery without source and license evidence.
- Keep one dominant action per view. Use the app's existing focus rings and
  reduced-motion behavior.

## Interaction

- Use semantic buttons and links with visible keyboard focus and clear labels.
- Keep pointer targets at least 44px high, with clear loading and error states.
- Design mobile-first. Avoid horizontal overflow and hover-only actions.
- Preserve the distinction between estimates, verified facts, and provider
  source data. Never imply booking, guaranteed hours, or unsupported routing.
- Keep the current itinerary and chat session-only. A saved tour is a separate,
  explicit, read-only snapshot.

## Travel journal composition

The interface uses an editorial travel-journal composition: a deep blue cover,
large destination headings, numbered day chapters and chronological stop markers.
Primary actions remain blue `#2563eb`; paper surfaces remain white/light blue
with slate text. The cover's `#172f56` background is a supporting blue tone, not
an alternative action color. Existing fonts and Lucide icons remain unchanged.

Use named component classes for the cover, departure form, day chapters and
saved-tour index. Abstract mountain/compass artwork is local decorative SVG,
hidden from assistive technology; it does not depict an actual destination or
route. It has no animation. Actual destination imagery still requires provider
source, creator and license credit. Never replace missing photos with this art.

The destination and date lead the itinerary cover. Revision is secondary;
explicit save stays adjacent. Day chapters retain full-width layouts and
chronological times; source and estimate labels stay with each stop. Saved
snapshots reuse this journal layout without editing or save controls.

## Day-by-day wayfinding

Keep the day links visible while scrolling a multi-day itinerary. Keep the
link row horizontally scrollable on narrow screens, and offset anchor jumps
below the navigation and desktop masthead. Show each day's local calendar date
and stop count in its heading area; use the stored start date without applying
the browser's timezone.

Keep sources beside the stop they support, grouped under a visible label with
touch-friendly link targets. Unverified opening hours use a subdued amber
treatment as well as an explicit text label. Reserve a second column for a
licensed photo only when one is available. When unavailable, use the existing
compact text state rather than a decorative image.

### Revision workspace illustration
Beside the active trip form, use an abstract folded-map SVG without a backdrop.
Use the workspace's blues for the terrain and compass, with a cream dashed path
and an amber destination pin. Fit the complete illustration within its column,
or below the form on tablets, without cropping. Hide it below 640 px so
the itinerary follows the form without an empty illustration slot. It is
decoration, not a real map, route, or destination photo.
On desktop, show the full-width revision progress card after the chat/save
tip and before the existing itinerary. Use the same card as initial creation
and keep the map unobstructed. On tablets, show progress over the illustration;
on phones, use a full-width progress card aligned with both edges of the form.
Place it between the form and the chat/save tip, and move the floating chat
button out of its way when they would overlap. Keep form-specific guidance next
to the form action and the chat/save tip directly after the turn result (or
above the itinerary when no result is shown). Do not include the UI tip in
generated reply text.
