---
description: When editing web UI (markup, styles, components, user-visible text)
scope: glob
globs:
  - "**/*.{tsx,jsx,vue,svelte,astro,html,css,scss}"
---

# UI

- Applies only when the task changes rendered markup, styles, components, or user-visible text. Otherwise ignore this rule.
- Small edit to existing UI (bug fix, one style or text change): follow the existing styles; do not load antislop.
- New screen or component, redesign, or UI review: load `antislop`, plus at most 2 sub-skills matching the task: layout/color/components → `antislop-ui`; breakpoints/overflow/tap targets → `antislop-layoutmobile`; contrast/keyboard/focus/states → `antislop-human`; user-visible text → `antislop-copywriting`; copy a UI from a screenshot/URL → `antislop-pixel`. Antislop mode is `during`; do not ask for it.
- Marketing pages (landing, company profile): `design-taste-frontend` instead of antislop. Never for app UI.
- Design source of truth: the project's `DESIGN.md`, plus the token files or design-system skill it names. If `DESIGN.md` is missing, follow the existing styles and say so in the evidence line. Do not invent a design system.
- Use the project's existing components, tokens, and utilities; no new UI library. A needed spacing, size, or state token is missing: add it to the token source named by `DESIGN.md` or already used by the project, then use it; never hardcode values in components. New brand tokens (colors, fonts): ask {{user}} first.
- After a new screen, redesign, or layout change, if the app runs locally, check widths 360, 390, 1280 px with `playwright-cli`.
