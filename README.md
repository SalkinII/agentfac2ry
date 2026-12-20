# agentfac2ry

A DIY long-run harness for agentic development. It combines a product loop and
per-component loops with a persistent delta ledger, executable guardrails, and
bundled human decision handoffs.

## v0.1

- Validates the workflow register with `factory_schema.py`.
- Orchestrates both loops through `factory_runtime.py`.
- Persists run state, phase history, ledger entries, handoffs, and decisions as
  small Git-tracked artifacts.
- Runs registry validation and tests through pre-commit hooks and GitHub Actions.

See [WORKFLOW.md](WORKFLOW.md) for the complete Vibe-driven run procedure.

## Design agent

[design_agent/](design_agent/README.md) holds a Mistral Agents SDK agent that
turns a UI brief into a screenshot-verified draft pull request, plus the four
design skills it uses (`design-brief`, `frontend-design`, `visual-verify`,
`ui-review`). Registered in the factory register as group G (supports E4).

## Quick start

```bash
python3 factory_schema.py factory-register.yaml --check
python3 factory_runtime.py init run-001 --impulse "Describe the goal" \
  --component component-1
python3 factory_runtime.py status run-001
```

The runtime uses only the Python standard library.

## Checks

```bash
python3 -m unittest discover -s tests -v
python3 factory_schema.py factory-register.yaml --check
```
