"""Stdlib-only helpers for the design agent: brief parsing and document templates.

Keep this module free of SDK imports so the repository's stdlib-only test suite
can exercise it in CI.
"""

import re
from dataclasses import dataclass, field

import figma_client

REPO_PATTERN = re.compile(r"^repo:\s*`?([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)`?\s*$", re.MULTILINE)
URL_PATTERN = re.compile(r"https://\S+")


@dataclass
class Brief:
    goal: str
    repo: str
    figma_links: list[str] = field(default_factory=list)


def parse_brief(text: str) -> Brief:
    """Parse a run brief.

    Expected shape: a `repo: owner/name` line, the goal as free text, and any
    number of Figma frame URLs. Raises ValueError when the repo or the goal is
    missing or a Figma URL is invalid.
    """
    match = REPO_PATTERN.search(text)
    if not match:
        raise ValueError("brief must name a target repository as 'repo: owner/name'")
    repo = match.group(1)

    figma_links = []
    goal_lines = []
    for line in text.splitlines():
        if REPO_PATTERN.match(line):
            continue
        urls = URL_PATTERN.findall(line)
        if urls and not line.replace("".join(urls), "").strip():
            for url in urls:
                if "figma.com" in url:
                    figma_client.parse_figma_url(url)  # validates; raises on bad URLs
                    figma_links.append(url)
            continue
        goal_lines.append(line)

    goal = "\n".join(goal_lines).strip()
    if not goal:
        raise ValueError("brief must contain a goal")
    return Brief(goal=goal, repo=repo, figma_links=figma_links)


def render_design_md(brief: Brief) -> str:
    """Render the DESIGN.md skeleton the design-brief skill fills in."""
    return f"""# DESIGN.md — {brief.goal.splitlines()[0]}

Target repository: {brief.repo}

## Color
<!-- 4-6 named hex values with roles: base, surface, text, accent, ... -->

## Type
<!-- Typefaces and their roles, the type scale, line lengths under 80 characters -->

## Layout
<!-- One-sentence concept, an ASCII wireframe per view, alignment guidance -->

## Principles
<!-- What makes this design specific to this brief, not generic -->

## Plan review
<!-- What was revised after checking each choice against the brief, and why -->
"""


def render_pr_body(brief: Brief, screenshots: list[str], review_verdict: str) -> str:
    """Render the draft pull request body for a finished design run."""
    shots = "\n".join(f"- `{name}`" for name in screenshots) or "- none attached"
    return f"""## Summary
- {brief.goal.splitlines()[0]}
- Target repository: {brief.repo}

## Design verification
- ui-review verdict: {review_verdict}
- Screenshots (captured after the last change):
{shots}

## Notes
- Opened as a **draft** by design-agent; human review is required before merge.
- The DESIGN.md plan and any remaining visual differences are linked below.
"""
