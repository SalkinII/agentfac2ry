# Two-loop run workflow

This workflow is intended to be driven by Vibe. Vibe performs the work for the
current phase; the CLI persists the state transitions and the human handoff.
No human confirmation is required between ordinary phases.

## Start a run

From the repository root:

```bash
python3 factory_runtime.py init run-001 \
  --impulse "Describe the narrative impulse" \
  --component component-1 \
  --component component-2
```

The command validates `factory-register.yaml` and creates a small run-state
file. The component list may contain one or more components. Omit `--component`
to use `component-1`.

## Execute the loops

For the current phase reported by `status`, perform that phase's work in the
repository, then call `advance`:

```bash
python3 factory_runtime.py status run-001
python3 factory_runtime.py advance run-001
```

The v0.1 orchestration is:

1. Product phases `A1`, `A2`, and `A3`.
2. For every component, in order, component phases `B1` through `B6`.
3. Product phases `A4`, `A5`, and `A6`.
4. If the ledger has open entries, the run becomes `handoff_ready`; otherwise
   it becomes `completed`.

Each completed phase is appended to `factory/runs/<run-id>.history.jsonl`.
The run-state file itself contains only the current position and run metadata,
so loading it does not load the full phase history.

The `review: human` markers in the registry identify reviewable artifacts. In
v0.1 they are batched into the handoff rather than causing a stop at every
marked phase.

## Record deviations

Whenever an agent shortcut leaves an open end, record it with the registry ID
it deviates from:

```bash
python3 factory_runtime.py ledger-add run-001 A5 \
  "The prototype deviates from the enumerated plan" \
  --severity local
```

Use `--component <name>` for a component-level entry and `--severity
structural` or `--severity security` when the issue crosses component
boundaries or affects security. After actually fixing an entry, mark it:

```bash
python3 factory_runtime.py resolve run-001 L-001 \
  --status fixed --note "Updated the prototype and verified the checks"
```

A deprioritized entry remains open for a later closure check; it is not closed.

## Handoff and decisions

When the run is `handoff_ready`, create one bundled handoff:

```bash
python3 factory_runtime.py handoff run-001
```

This writes both a human-readable Markdown handoff and its JSON source under
`factory/handoffs/`. Each open ledger entry receives a stable decision ID.
Safety, guardrail, and structural issues should be handed off immediately
rather than waiting for the end of a run.

The human answers the bundled handoff in one interaction. Persist each answer
separately so it remains individually addressable:

```bash
python3 factory_runtime.py decide run-001 DEC-001 deprioritize \
  --rationale "The component does not depend on this change yet" \
  --author chris
```

The decision is written to `factory/decisions/DEC-001.md`, the handoff JSON
records the response, and the ledger entry links to the decision. Available
choices are `fix`, `deprioritize`, `escalate`, and `close`.

After all required decisions have been persisted, resume the next iteration:

```bash
python3 factory_runtime.py resume run-001
```

If relevant open entries remain, the run returns to `A2` with an incremented
iteration number. If every relevant entry is fixed or closed, the run completes.

## Context and guardrails

Load the registry, current run state, the current run's open ledger entries
plus global structural/security entries, and only the referenced decision
records. Do not load the complete phase history, all handoffs, all decisions,
or unrelated local entries from other runs into the model context.

Pre-commit hooks and GitHub Actions run the registry check and test suite.
These are executable guardrails; prompting constraints are only supplementary.

## Wiki

The LLM wiki under `factory/wiki/` is the personal cross-project knowledge hub
(register item D3). Its conventions live in `factory/wiki/SCHEMA.md`. The
runtime persists source registrations and log entries (`wiki-ingest`,
`wiki-log`) and runs structural health checks (`wiki-lint`, with `--strict`
for a non-zero exit on findings). Closure checks (A6, B6) can query the wiki
via `index.md` instead of loading full run history into the model context.
