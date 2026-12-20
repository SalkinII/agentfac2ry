---
name: frontend-design
description: Implement distinctive, intentional visual design that does not read as templated AI output. Use when writing or reshaping UI code after a DESIGN.md plan exists.
---

# Frontend design

Adapted from the public Anthropic `frontend-design` skill (anthropics/skills), condensed for
this agent. Approach each build as the design lead at a studio whose clients reject templated
work: make deliberate, opinionated choices grounded in this brief's subject matter.

## Ground the design in the subject

The subject's industry, materials, and vernacular are where distinctive choices come from. A
toy for children and a dashboard for financial analysts must not look alike. Build with the
brief's real content throughout.

## Typography carries the personality

- One family, or two clearly distinct ones; chosen deliberately, not the default families you
  would reach for on any project.
- A clear type scale with intentional weights, widths, and spacing.
- Line lengths under ~80 characters; serif body text gets slightly more line-height.
- Avoid the commonest tells of a generated page: accenting a single word in a headline,
  all-caps labels, decorative eyebrow labels above content.

## Visual structure is information

Borders, numbering, dividers, and labels must encode something about the content. Numbered
markers (`01 / 02 / 03`) only when the content really is a sequence. One border-radius and one
soft shadow applied to every card regardless of hierarchy is a tell, not a system.

## Motion

- Non-triggered motion sparingly: one orchestrated moment beats scattered fade-and-slide
  entrances on every section.
- Motion that answers a person's action (opening, expanding, confirming) is welcome when it
  shows what changed.

## Implementation hygiene

- Watch CSS selector specificity: generated classes (`.section`) and element selectors (`.cta`)
  easily cancel each other out. Inspect the rendered result, not just the code.
- Reuse the target repo's existing components and tokens; do not introduce a parallel design
  system.
- Keep changes inside the brief's scope.

## Process

Plan (design-brief skill) -> build -> verify (visual-verify skill) -> audit (ui-review skill).
Never skip the verify and audit steps.
