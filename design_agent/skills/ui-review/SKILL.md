---
name: ui-review
description: Audit a UI diff before the pull request is opened. Use when implementation and visual verification are done, when asked to review UI code, or to check accessibility and design quality.
---

# UI review audit

Review the changed files against the checks below. Report findings in terse `file:line`
format, ordered by severity. Fix what you can yourself; list the rest in the PR body under
"Known issues".

## Accessibility (WCAG 2.2 AA)

- Every input has a label; every image has meaningful alt text (or empty alt when decorative).
- Keyboard: all interactive elements reachable and operable; visible focus styles.
- Color contrast at least 4.5:1 for body text, 3:1 for large text and UI components.
- No interaction that relies on hover alone; touch targets at least 24x24 px.
- Headings form a logical hierarchy; landmarks and roles used correctly.

## Responsive and robust

- Layout works at mobile (~360px) and desktop (~1440px) widths; no horizontal overflow.
- Long/translated text does not break the layout; empty and error states handled.

## Design quality

- The result matches the DESIGN.md plan (or the deviations are listed and justified).
- No generic AI-design tells: single accented headline word, ALL-CAPS eyebrows, decorative
  numbered markers on non-sequences, one radius + one shadow on every card, gradient washes
  as decoration, Inter-everywhere without a deliberate choice.
- Existing repo components and tokens reused; no parallel one-off styles where a component
  exists.

## Performance basics

- No unoptimized large images introduced; no render-blocking additions without need.

## Verdict

End with one line: `ui-review: PASS` (no critical findings), `ui-review: PASS WITH NOTES`
(minor findings listed), or `ui-review: FAIL` (critical findings — do not open the PR; fix
first or ask the user).
