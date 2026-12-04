# Public Landing Page

This page introduces the planner and offers a bounded guest preview before
sign-in. Account-owned features stay behind verified sign-in.

## Layout

- Keep the first screen short and calm: brand, language control, a concise
  description of the sightseeing app and its purpose, product benefits, a
  guest-preview action, and separate sign-in and registration actions.
- Offer a bilingual usage guide from the landing view before sign-in. Explain
  trip setup, source and estimate labels, chat changes, and explicit saving.
  Users scroll below the introduction to see the guide; do not add a guide jump
  button. Use local, decorative SVG illustrations for the five steps. Keep
  direct sign-in and registration actions easy to reach.
- Keep authentication mechanics out of the app description. Do not collect
  account credentials or profile fields in the app.
- Use the existing blue palette, Lexend headings, Source Sans 3 body, and Lucide
  icons. Do not add scroll-triggered storytelling or unsourced travel photos.
- Use restrained entrance animation when guide cards enter the viewport, only
  when reduced motion is not requested.
- Keep Vietnamese default and English selectable. Preserve the selected locale
  when account entry returns to the planner.

## Access and feedback

- Check `/api/auth/me` before loading account-owned planner state. Start an
  anonymous session only after the visitor chooses guest preview.
- Show a clear loading state while checking sign-in and a retryable error if
  the account endpoint fails.
- After sign-in, display the verified email, saved tours, and sign-out in the
  account menu.
- Give sign-in the primary visual treatment and registration a clear secondary
  treatment. Keep visible focus, keyboard access, and a responsive layout
  without horizontal overflow.

## Exploration redesign

Use a deep blue editorial cover with a concise exploration heading, factual
product description, source/chat benefits and local decorative landscape and
compass artwork. The artwork is abstract, not a representation of a real place.
The account-entry card remains a separate white surface. On phones it comes
first, preserving account access in the initial viewport.

The guide reads as a connected five-step flow. Use a curved, dashed route
through the numbered nodes on phones and between alternating paper cards on
wider screens. The route is decorative and does not represent a real journey.
Keep all five local SVG illustrations and bilingual explanations. Do not place
a second "Start planning" action after the guide; the direct sign-in actions
remain in the introduction. Avoid fabricated itinerary previews or destination
recommendations. Existing reduced-motion-aware guide entry behavior remains.

## Travel illustrations in the guide

Use the open half of each desktop guide row for an original decorative SVG
related to travel: packing, navigation, sightseeing, local experiences, and
keeping memories. Keep the existing numbered path, cards, and copy in place.
The artwork is static, hidden from accessibility tools, and never depicts an
actual destination. Below 768px, hide the opposite-side illustration and keep
quiet contours in the existing step graphics so the guide does not grow.
