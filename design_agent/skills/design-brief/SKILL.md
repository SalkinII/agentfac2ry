---
name: design-brief
description: Turn a UI implementation brief into a DESIGN.md plan before any code is written. Use when starting a new UI task, when a brief names a target repo and a goal, or when Figma links or reference screenshots are attached.
---

# Design brief -> DESIGN.md

Produce a compact design plan **before writing any implementation code**. The plan is the
contract the rest of the run is verified against.

## Inputs

The brief names:
- `repo: owner/name` — the target repository (required).
- The goal — what to build and for whom.
- Optional Figma frame links and reference screenshots.

If the repo or the goal is missing or ambiguous, **ask the user before proceeding**. Never
guess a target repository.

## Steps

1. **Understand the subject.** Identify the product, its audience, and the page's primary job.
   If a Figma link is present, pull the frame context with the Figma tool first and base the
   plan on the real design, not on assumptions.
2. **Draft the plan** in `DESIGN.md` at the target repo root (or the location the repo's
   conventions specify):
   - **Color**: 4-6 named hex values with roles (base, surface, text, accent, ...).
   - **Type**: the typefaces and their roles; a clear type scale; line lengths under 80
     characters for body text.
   - **Layout**: one-sentence concept plus an ASCII wireframe per view; alignment guidance.
   - **Principles**: what makes this design specific to this brief.
3. **Review the plan against the brief.** For each choice ask: "would I produce this same
   choice for any similar brief?" If yes, it is a generic default — revise it and record what
   changed and why. Common defaults to reject unless the brief asks for them: Inter as the
   only family, purple-to-blue gradients, identical rounded cards with one shadow, ALL-CAPS
   eyebrow labels, `01/02/03` markers on non-sequential content, cream + terracotta palettes.
4. **Stop and show the plan** when the brief says so or when choices are ambiguous. Otherwise
   proceed to implementation with the `frontend-design` skill.

## Rules

- The brief's own words always win, including when they ask for one of the "default" looks.
- Real content beats lorem ipsum; write subject-specific copy.
- Do not start coding before the plan exists and has been reviewed against the brief.
