# MamaCare interface direction

## Product and audience
MamaCare is a maternal-care coordination prototype for mothers and families, healthcare providers, and facility administrators. The interface should feel calm, clear, capable, and human. It must not imply clinical verification, emergency monitoring, or real-time medical care that the prototype does not provide.

## Visual concept: Care, clearly connected
- **Palette:** deep plum `#573247` for primary actions and navigation; berry `#75475f` for secondary emphasis; muted rose `#c47a78` for accents; warm ivory `#fffbf8` for reading surfaces; blush `#f4e8e8` and soft lilac `#efebf1` for supporting sections. A restrained sage `#7e8b7d` balances the warmer palette. Pink is an accent, not the whole identity.
- **Typography:** Manrope for display and section headings; DM Sans for interface and reading text.
- **Composition:** editorial, asymmetric section layouts; authentic maternal-care photography only where it adds context; a clear care-pathway section on the home page; compact functional data layouts inside dashboards.
- **Shapes:** mostly square/softly rounded corners with a few larger asymmetric corners; no glass, neon, decorative gradients, fake profile photography, or decorative clutter. Avoid generic stock photos on every card.
- **Spacing:** consistent 8px rhythm; comfortable page gutters; 48px primary touch targets.
- **Motion:** short state feedback for menus, buttons, and focus only. No looping decoration or scroll-jacking. Respect reduced-motion preferences.

## Photography and image credits
- The homepage hero uses a single maternal-care photograph by Iwaria Inc., available under the Unsplash License: https://unsplash.com/photos/a-woman-in-a-pink-shirt-and-a-woman-in-a-green-and-yellow-dress-e_4u1tobpbg.
- Images should represent real maternal-care contexts respectfully, with descriptive alt text. Do not use patient images in dashboards or imply that a pictured person is a MamaCare user.
- Facility cards should use verified facility-provided images only when available; otherwise retain the designed icon treatment rather than inventing facility photography.

## Interaction requirements
- Navigation exposes its expanded state and can be opened/closed with keyboard and touch.
- All links and controls have visible keyboard focus.
- Forms have readable labels, input sizing, and clear validation affordances.
- Statuses remain truthful and use existing backend state; no fabricated live availability.
- Tables remain horizontally scrollable when their data cannot fit narrow screens.
- Notification and dashboard actions retain their existing API behavior.

## Safety and trust
This remains a demonstration prototype. Use fictional data only. Do not represent medicine stock as verified, and do not present educational content as diagnosis or treatment advice.
