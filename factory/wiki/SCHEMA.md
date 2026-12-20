# Wiki schema

Conventions for the LLM maintainer of this wiki. The wiki is a personal
cross-project knowledge hub: a single entry point (`index.md`) over compiled,
interlinked pages, backed by immutable raw sources. Agent Factory is one topic
among many. Co-evolve this file with the human as the wiki grows.

## Layers

- `raw/` — immutable sources. Read them; never modify them. Every file here
  must be registered with `wiki-ingest`, which numbers it (S-001, S-002, ...)
  per register rule F3.
- `pages/` — LLM-owned markdown pages. The LLM creates and maintains these;
  the human reads them.
- `index.md` — the content catalog and single entry point. Read it first on
  every query, then drill into the linked pages. Update it on every ingest.
- `log.md` — append-only chronological log. Never rewrite history.
- `sources.json` — source registry written by `wiki-ingest`; do not edit by
  hand.

## Page conventions

- One topic per page; the file name matches the page title (kebab-case).
- YAML frontmatter on every page:
  - `topic`: hub topic (e.g. `agentfac2ry`)
  - `sources`: list of S-ids the page draws on
  - `status`: `draft`, `stable`, or `superseded`
  - `supersedes`: file name of the page this one replaces, when applicable
  - `updated`: ISO date of the last content change
- Link pages with relative markdown links so `wiki-lint` can check them:
  `[Title](other-page.md)` between pages, `[Title](pages/other-page.md)` from
  `index.md`.
- Cite sources inline as `S-001` and link factory register items (A1..F3)
  where relevant (rule F3: every source is numbered and linked to the items it
  supports).

## Anti-decoherence rules

- Update before create: before writing a new page, list the existing pages on
  the topic (`wiki-status`, grep `pages/`) and extend the best match instead of
  creating a near-duplicate.
- Two-source rule: create a new concept page only when two independent sources
  support it; otherwise extend an existing page or leave a note in `log.md`.
- Record contradictions, never smooth them: note both sources with dates, mark
  which one is current, and set `status` accordingly. Flag the contradiction
  in `log.md` instead of silently picking a side.
- Provenance beats plausibility: every claim traces to an S-id. If a source
  cannot be verified, say so on the page instead of inventing a reference.

## Workflows

- Ingest: drop the source into `raw/`, run `wiki-ingest`, discuss key takeaways
  with the human, write or update pages (one source may touch many pages), and
  update `index.md`. Prefer one source at a time with the human involved.
- Query: read `index.md` first, drill into pages, and answer with citations.
  File valuable answers back into the wiki as new pages, then record the query
  with `wiki-log query`.
- Lint: run `wiki-lint` regularly and after bulk edits. Fix structural
  findings; surface contradictions and stale claims to the human instead of
  silently rewriting them. Record the pass with `wiki-log lint`.
