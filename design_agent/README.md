# design-agent

A [Mistral Agents SDK](https://docs.mistral.ai/studio/agents) agent that turns a
UI brief into an implemented, screenshot-verified **draft pull request** in a
repository named in the brief. Built for the Vibe-driven factory in this repo;
registered in `factory-register.yaml` as group G.

## Layout

- `main.py` — the agent: model `mistral-large-4`, `github_app` connector,
  `MistralSandbox`, permission policy, secret declaration.
- `instructions.md` — the agent's standing instructions (workflow + hard rules).
- `skills/` — the four design skills (`design-brief`, `frontend-design`,
  `visual-verify`, `ui-review`), shipped with the deploy and mirrored here for
  any coding agent. To reuse them through the Studio AI Registry, share each
  skill with the workspace and use **Publish to Vibe** on its Studio details page.
- `tools.py` — the `get_figma_context` tool (Figma REST, read-only).
- `brief.py`, `figma_client.py` — stdlib-only parsing/client helpers, covered by
  `tests/test_design_agent.py`.
- `Dockerfile`, `pyproject.toml`, `.python-version` — managed-deploy packaging.

## Brief format

```
repo: owner/name
Build a settings page for shift planners, mobile first.
https://www.figma.com/design/<key>/<name>?node-id=1-23   (optional)
```

## Identity and safety

- The agent acts as the user who starts the session; the `github_app`
  connector uses that user's credential. No schedules or triggers (those would
  run as the deployment and cannot use a personal credential).
- Permission policy: GitHub merge calls are denied; read-only lookups are
  allowed; every other GitHub call (branch, push, PR) asks for approval.
  Tool-ID globs are best-effort — verify them on the first run.
- Instructions additionally forbid merges, protected-branch pushes, and
  unverified visual claims. Draft PRs only.

## Run locally

```bash
cd design_agent
uv sync
FIGMA_TOKEN=... uv run python main.py "repo: SalkinII/agentfac2ry" $'\n' "Build a test page."
```

## Deploy (managed) — after the prerequisites below

```bash
cd design_agent
mistral agents deploy --secret-binding FIGMA_TOKEN=secret:workspace:FIGMA_TOKEN
mistral agents chat design-agent
```

Prerequisites (set up by the workspace owner in Mistral Studio):

1. Mistral GitHub App installed on `SalkinII/agentfac2ry` (repository in its
   **Repository access** list) and GitHub connected in Studio.
2. A plan with managed deployments (pay-as-you-go or Enterprise).
3. The deployer holds a role with Workflows access plus `cloud_user` (sandbox).
4. Workspace secret `FIGMA_TOKEN` (a Figma personal access token) if Figma
   input is used. Without the binding the agent still runs; Figma reads fail
   with a clear message.

## Limits

- Managed Agents and the Agents SDK are in public preview; APIs may change.
- Visual verification is model-judged screenshot comparison, not pixel diff.
- The sandbox needs to install Playwright at run time (the visual-verify skill
  does this); runs without a servable app are marked **unverified**.
