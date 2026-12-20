---
name: visual-verify
description: Prove UI work with real screenshots instead of claiming success. Use after implementing UI, before opening a pull request, and whenever the agent states the UI matches a design or reference.
---

# Visual verification loop

Coding agents routinely claim "it matches" without looking. This skill makes the agent prove
every visual claim with evidence from a real browser.

## The loop

1. **Serve the app** in the sandbox (install dependencies with the repo's own tooling).
   If Playwright is missing, install it: `pip install playwright && playwright install chromium`
   (or the Node equivalent the repo uses).
2. **Capture screenshots** with Playwright at desktop and mobile viewports of every changed
   view. Save them as files; do not rely on memory.
3. **Compare** each screenshot against the reference (Figma frame export, reference images from
   the brief) and against the DESIGN.md plan: layout, spacing, typography, color, hierarchy.
4. **Fix the differences** you can see, then repeat from step 2. At most 5 iterations; after
   that, stop and report the remaining differences honestly.
5. **Attach the final screenshots** to the pull request body.

## Rules

- Never state "the UI matches the design" (or similar) unless a screenshot taken after the
  last change supports the claim. If asked to confirm, take a fresh screenshot first.
- DOM inspection is not visual verification: CSS, fonts, and images only exist in rendered
  output.
- Temporal bugs (flicker, animation, loading order) need video or a frame sequence, not a
  single screenshot. Capture frames at intervals and inspect them all.
- If the app cannot be served in the sandbox, say so explicitly in the PR body and mark the
  visual claim as **unverified** — never imply it was checked.
