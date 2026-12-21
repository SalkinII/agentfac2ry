#!/usr/bin/env python3
"""Persistent two-loop workflow harness for Vibe.

The registry is the source of truth for the workflow definition. Runtime state,
ledger entries, handoffs, and decisions are small Git-tracked artifacts so a
later run can load only the information it needs.

The LLM wiki under factory/wiki/ is a personal cross-project knowledge hub:
immutable raw sources, LLM-maintained pages, a single entry point (index.md),
and an append-only log.md. Wiki commands persist registrations and log entries
and run structural health checks; conventions live in factory/wiki/SCHEMA.md.
"""

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import factory_schema


ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]*$")
PRODUCT_PHASES = ("A1", "A2", "A3", "A4", "A5", "A6")
COMPONENT_PHASES = ("B1", "B2", "B3", "B4", "B5", "B6")
OPEN_STATUSES = {"open", "fix_requested", "escalated", "deprioritised"}
DECISION_STATUSES = {
    "fix": "fix_requested",
    "deprioritize": "deprioritised",
    "escalate": "escalated",
    "close": "closed",
}
WIKI_LOG_KINDS = ("ingest", "query", "lint", "note")
WIKI_LOG_PATTERN = re.compile(r"^## \[\d{4}-\d{2}-\d{2}\] (ingest|query|lint|note) \| .+$")
WIKI_LINK_PATTERN = re.compile(r"\[[^\]]*\]\(([^)]+\.md)\)")
WIKI_COMMENT_PATTERN = re.compile(r"<!--.*?-->", re.DOTALL)
WIKI_INDEX_FALLBACK = "# Wiki index\n\nSingle entry point of the wiki; see SCHEMA.md.\n"
WIKI_LOG_FALLBACK = "# Wiki log\n\nAppend-only chronological log; see SCHEMA.md.\n"
WIKI_SCHEMA_FALLBACK = "# Wiki schema\n\nConventions for the LLM wiki maintainer.\n"


def utc_now():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def validate_id(value, label="id"):
    if not ID_PATTERN.fullmatch(value or ""):
        raise ValueError(f"{label} must contain only letters, digits, '_' or '-'")
    return value


def ensure_dirs(root):
    for directory in ("decisions", "handoffs", "runs"):
        (root / "factory" / directory).mkdir(parents=True, exist_ok=True)


def read_json(path, default):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def load_registry(root):
    path = root / "factory-register.yaml"
    try:
        registry = factory_schema.load(path)
    except SystemExit as error:
        raise ValueError(str(error)) from error
    errors = factory_schema.check(registry)
    if errors:
        raise ValueError("invalid registry:\n" + "\n".join(errors))
    return registry


def ledger_path(root):
    return root / "factory" / "ledger.json"


def load_ledger(root):
    return read_json(ledger_path(root), {"version": 1, "entries": []})


def save_ledger(root, ledger):
    write_json(ledger_path(root), ledger)


def run_path(root, run_id):
    validate_id(run_id, "run id")
    return root / "factory" / "runs" / f"{run_id}.json"


def history_path(root, run_id):
    validate_id(run_id, "run id")
    return root / "factory" / "runs" / f"{run_id}.history.jsonl"


def load_run(root, run_id):
    path = run_path(root, run_id)
    if not path.exists():
        raise ValueError(f"unknown run: {run_id}")
    return read_json(path, {})


def save_run(root, run):
    write_json(run_path(root, run["run_id"]), run)


def append_history(root, run_id, entry):
    path = history_path(root, run_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False) + "\n")


def is_open(entry):
    return entry.get("status") in OPEN_STATUSES


def relevant_open_entries(ledger, run_id):
    return [
        entry
        for entry in ledger["entries"]
        if is_open(entry)
        and (
            entry.get("run_id") == run_id
            or entry.get("severity") in {"structural", "security"}
        )
    ]


def init_run(root, run_id, impulse, components=None):
    validate_id(run_id, "run id")
    load_registry(root)
    if run_path(root, run_id).exists():
        raise ValueError(f"run already exists: {run_id}")
    components = list(components or ["component-1"])
    if not components or any(not component.strip() for component in components):
        raise ValueError("at least one non-empty component name is required")
    ensure_dirs(root)
    if not ledger_path(root).exists():
        save_ledger(root, {"version": 1, "entries": []})
    timestamp = utc_now()
    run = {
        "version": 1,
        "run_id": run_id,
        "status": "running",
        "phase": "A1",
        "component": None,
        "components": components,
        "component_index": 0,
        "iteration": 1,
        "impulse": impulse,
        "created_at": timestamp,
        "updated_at": timestamp,
    }
    save_run(root, run)
    history_path(root, run_id).write_text("", encoding="utf-8")
    return run


def advance_run(root, run_id):
    run = load_run(root, run_id)
    if run["status"] != "running":
        raise ValueError(f"run {run_id} is {run['status']}; resume or decide first")
    phase = run["phase"]
    append_history(
        root,
        run_id,
        {"phase": phase, "component": run.get("component"), "at": utc_now()},
    )

    if phase in ("A1", "A2"):
        run["phase"] = PRODUCT_PHASES[PRODUCT_PHASES.index(phase) + 1]
    elif phase == "A3":
        if run["components"]:
            run["component_index"] = 0
            run["component"] = run["components"][0]
            run["phase"] = "B1"
        else:
            run["phase"] = "A4"
    elif phase in COMPONENT_PHASES[:-1]:
        run["phase"] = COMPONENT_PHASES[COMPONENT_PHASES.index(phase) + 1]
    elif phase == "B6":
        next_index = run.get("component_index", 0) + 1
        if next_index < len(run["components"]):
            run["component_index"] = next_index
            run["component"] = run["components"][next_index]
            run["phase"] = "B1"
        else:
            run["component"] = None
            run["phase"] = "A4"
    elif phase in ("A4", "A5"):
        run["phase"] = PRODUCT_PHASES[PRODUCT_PHASES.index(phase) + 1]
    elif phase == "A6":
        ledger = load_ledger(root)
        run["status"] = "handoff_ready" if relevant_open_entries(ledger, run_id) else "completed"
    else:
        raise ValueError(f"unknown phase: {phase}")

    run["updated_at"] = utc_now()
    save_run(root, run)
    return run


def add_ledger_entry(root, run_id, source, summary, component=None, severity="local"):
    load_run(root, run_id)
    registry = load_registry(root)
    known_ids = {group["id"] for group in registry["groups"]}
    known_ids.update(item["id"] for item in registry["items"])
    if source not in known_ids:
        raise ValueError(f"unknown registry source: {source}")
    if severity not in {"local", "structural", "security"}:
        raise ValueError("severity must be local, structural, or security")
    if not summary.strip():
        raise ValueError("ledger summary must not be empty")

    ledger = load_ledger(root)
    numbers = []
    for entry in ledger["entries"]:
        match = re.fullmatch(r"L-(\d+)", entry.get("id", ""))
        if match:
            numbers.append(int(match.group(1)))
    entry = {
        "id": f"L-{max(numbers, default=0) + 1:03d}",
        "run_id": run_id,
        "source": source,
        "component": component,
        "summary": summary,
        "severity": severity,
        "status": "open",
        "created_at": utc_now(),
    }
    ledger["entries"].append(entry)
    save_ledger(root, ledger)
    return entry


def resolve_entry(root, run_id, ledger_id, status, note=""):
    load_run(root, run_id)
    validate_id(ledger_id, "ledger id")
    if status not in {"fixed", "closed"}:
        raise ValueError("status must be fixed or closed")
    ledger = load_ledger(root)
    for entry in ledger["entries"]:
        if entry["id"] == ledger_id:
            entry["status"] = status
            entry["resolution_note"] = note
            entry["resolved_at"] = utc_now()
            save_ledger(root, ledger)
            return entry
    raise ValueError(f"unknown ledger entry: {ledger_id}")


def decision_ids_in_use(root, ledger):
    ids = set()
    for entry in ledger["entries"]:
        if entry.get("decision_id"):
            ids.add(entry["decision_id"])
    for path in (root / "factory" / "decisions").glob("DEC-*.md"):
        ids.add(path.stem)
    for path in (root / "factory" / "handoffs").glob("*.json"):
        handoff = read_json(path, {})
        for decision in handoff.get("decisions", []):
            ids.add(decision["id"])
    return ids


def allocate_decision_id(used_ids):
    numbers = []
    for value in used_ids:
        match = re.fullmatch(r"DEC-(\d+)", value)
        if match:
            numbers.append(int(match.group(1)))
    number = max(numbers, default=0) + 1
    while f"DEC-{number:03d}" in used_ids:
        number += 1
    value = f"DEC-{number:03d}"
    used_ids.add(value)
    return value


def decision_options():
    return [
        {"id": "fix", "label": "Fix now"},
        {"id": "deprioritize", "label": "Deprioritize until the next closure check"},
        {"id": "escalate", "label": "Escalate to the product loop"},
        {"id": "close", "label": "Close with a recorded decision"},
    ]


def render_handoff(handoff):
    lines = [
        f"# Handoff {handoff['run_id']}",
        "",
        f"Created: {handoff['created_at']}",
        "",
        "Decide each entry below. The response will be persisted as individual decision records.",
        "",
    ]
    for decision in handoff["decisions"]:
        lines.extend(
            [
                f"## {decision['id']} — {decision['title']}",
                "",
                f"- Ledger: {decision['ledger_id']}",
                f"- Registry source: {decision['source']}",
                f"- Severity: {decision['severity']}",
                f"- Component: {decision.get('component') or 'product loop'}",
                "",
                decision["question"],
                "",
                "Options:",
            ]
        )
        for option in decision["options"]:
            lines.append(f"- **{option['id']}** — {option['label']}")
        lines.extend(["", f"Recommendation: **{decision['recommendation']}**", ""])
    return "\n".join(lines)


def create_handoff(root, run_id):
    run = load_run(root, run_id)
    if run["status"] not in {"handoff_ready", "handoff"}:
        raise ValueError(f"run {run_id} is not ready for a handoff")
    ledger = load_ledger(root)
    entries = relevant_open_entries(ledger, run_id)
    if not entries:
        raise ValueError("there are no open ledger entries for a handoff")

    handoff_path = root / "factory" / "handoffs" / f"{run_id}.json"
    existing = read_json(handoff_path, {})
    existing_ids = {
        decision["ledger_id"]: decision["id"] for decision in existing.get("decisions", [])
    }
    used_ids = decision_ids_in_use(root, ledger)
    decisions = []
    for entry in entries:
        decision_id = existing_ids.get(entry["id"]) or allocate_decision_id(used_ids)
        entry["decision_id"] = decision_id
        decisions.append(
            {
                "id": decision_id,
                "ledger_id": entry["id"],
                "title": f"Resolve {entry['id']}",
                "question": entry["summary"],
                "source": entry["source"],
                "component": entry.get("component"),
                "severity": entry["severity"],
                "options": decision_options(),
                "recommendation": "fix" if entry["severity"] == "local" else "escalate",
            }
        )
    save_ledger(root, ledger)
    handoff = {
        "version": 1,
        "run_id": run_id,
        "created_at": utc_now(),
        "decisions": decisions,
        "responses": existing.get("responses", []),
    }
    write_json(handoff_path, handoff)
    (root / "factory" / "handoffs" / f"{run_id}.md").write_text(
        render_handoff(handoff), encoding="utf-8"
    )
    run["status"] = "handoff"
    run["handoff"] = f"factory/handoffs/{run_id}.md"
    run["updated_at"] = utc_now()
    save_run(root, run)
    return handoff


def decision_markdown(decision, choice, rationale, author, run_id, created_at):
    option = next(option for option in decision["options"] if option["id"] == choice)
    front_matter = {
        "id": decision["id"],
        "status": "accepted",
        "created": created_at,
        "author": author,
        "run": run_id,
        "ledger": decision["ledger_id"],
        "choice": choice,
    }
    lines = ["---"]
    lines.extend(f"{key}: {json.dumps(str(value), ensure_ascii=False)}" for key, value in front_matter.items())
    lines.extend(
        [
            "---",
            "",
            f"# {decision['id']} — {decision['title']}",
            "",
            "## Decision",
            "",
            f"**{choice}** — {option['label']}",
            "",
            "## Context",
            "",
            f"- Ledger: {decision['ledger_id']}",
            f"- Registry source: {decision['source']}",
            f"- Severity: {decision['severity']}",
            f"- Component: {decision.get('component') or 'product loop'}",
            "",
            "## Rationale",
            "",
            rationale,
            "",
            "## Persisted interaction",
            "",
            f"`../handoffs/{run_id}.md`",
            "",
        ]
    )
    return "\n".join(lines)


def record_decision(root, run_id, decision_id, choice, rationale, author="chris"):
    validate_id(decision_id, "decision id")
    if choice not in DECISION_STATUSES:
        raise ValueError(f"choice must be one of: {', '.join(DECISION_STATUSES)}")
    if not rationale.strip():
        raise ValueError("decision rationale must not be empty")
    run = load_run(root, run_id)
    if run["status"] != "handoff":
        raise ValueError(f"run {run_id} is not waiting for a handoff response")
    handoff_path = root / "factory" / "handoffs" / f"{run_id}.json"
    handoff = read_json(handoff_path, {})
    decision = next((item for item in handoff.get("decisions", []) if item["id"] == decision_id), None)
    if decision is None:
        raise ValueError(f"unknown decision: {decision_id}")
    decision_path = root / "factory" / "decisions" / f"{decision_id}.md"
    if decision_path.exists():
        raise ValueError(f"decision already exists: {decision_id}")

    created_at = utc_now()
    decision_path.write_text(
        decision_markdown(decision, choice, rationale, author, run_id, created_at),
        encoding="utf-8",
    )
    handoff.setdefault("responses", []).append(
        {
            "decision_id": decision_id,
            "choice": choice,
            "rationale": rationale,
            "author": author,
            "created_at": created_at,
        }
    )
    write_json(handoff_path, handoff)

    ledger = load_ledger(root)
    entry = next((item for item in ledger["entries"] if item["id"] == decision["ledger_id"]), None)
    if entry is None:
        raise ValueError(f"unknown ledger entry: {decision['ledger_id']}")
    entry["status"] = DECISION_STATUSES[choice]
    entry["decision_id"] = decision_id
    entry["decision_created_at"] = created_at
    entry["resolution_note"] = rationale
    save_ledger(root, ledger)

    answered = {response["decision_id"] for response in handoff.get("responses", [])}
    if all(item["id"] in answered for item in handoff["decisions"]):
        run["status"] = "ready_to_resume"
    run["updated_at"] = created_at
    save_run(root, run)
    return decision_path


def resume_run(root, run_id):
    run = load_run(root, run_id)
    if run["status"] != "ready_to_resume":
        raise ValueError(f"run {run_id} is not ready to resume")
    ledger = load_ledger(root)
    if relevant_open_entries(ledger, run_id):
        run["status"] = "running"
        run["phase"] = "A2"
        run["component"] = None
        run["component_index"] = 0
        run["iteration"] = run.get("iteration", 1) + 1
        run["last_handoff"] = run.get("handoff")
        run.pop("handoff", None)
    else:
        run["status"] = "completed"
        run["phase"] = "A6"
    run["updated_at"] = utc_now()
    save_run(root, run)
    return run


def status(root, run_id):
    run = load_run(root, run_id)
    ledger = load_ledger(root)
    return {
        "run": run,
        "open_ledger_entries": relevant_open_entries(ledger, run_id),
    }


def wiki_root(root):
    return root / "factory" / "wiki"


def wiki_sources_path(root):
    return wiki_root(root) / "sources.json"


def load_wiki_sources(root):
    return read_json(wiki_sources_path(root), {"version": 1, "sources": []})


def save_wiki_sources(root, sources):
    write_json(wiki_sources_path(root), sources)


def init_wiki(root):
    root = root.resolve()
    created = []
    wiki = wiki_root(root)
    for directory in ("raw", "pages"):
        path = wiki / directory
        if not path.exists():
            path.mkdir(parents=True)
            created.append(str(path.relative_to(root)))
    defaults = {
        "index.md": WIKI_INDEX_FALLBACK,
        "log.md": WIKI_LOG_FALLBACK,
        "SCHEMA.md": WIKI_SCHEMA_FALLBACK,
    }
    for name, content in defaults.items():
        path = wiki / name
        if not path.exists():
            path.write_text(content, encoding="utf-8")
            created.append(str(path.relative_to(root)))
    if not wiki_sources_path(root).exists():
        save_wiki_sources(root, {"version": 1, "sources": []})
        created.append(str(wiki_sources_path(root).relative_to(root)))
    return {"wiki": str(wiki.relative_to(root)), "created": created}


def append_wiki_log(root, kind, summary):
    if kind not in WIKI_LOG_KINDS:
        raise ValueError(f"log kind must be one of: {', '.join(WIKI_LOG_KINDS)}")
    if not summary.strip():
        raise ValueError("log summary must not be empty")
    init_wiki(root)
    line = f"## [{utc_now()[:10]}] {kind} | {summary.strip()}"
    with (wiki_root(root) / "log.md").open("a", encoding="utf-8") as handle:
        handle.write(line + "\n\n")
    return line


def log_wiki_event(root, kind, summary):
    if kind == "ingest":
        raise ValueError("ingest entries are created by wiki-ingest")
    return append_wiki_log(root, kind, summary)


def ingest_wiki_source(root, source, title, topic=None, links=None):
    root = root.resolve()
    init_wiki(root)
    raw_dir = (wiki_root(root) / "raw").resolve()
    path = (root / source).resolve()
    try:
        path.relative_to(raw_dir)
    except ValueError:
        raise ValueError("source must be a file inside factory/wiki/raw/") from None
    if not path.is_file():
        raise ValueError(f"source not found: {source}")
    if not title.strip():
        raise ValueError("source title must not be empty")
    for link in links or []:
        validate_id(link, "link")

    sources = load_wiki_sources(root)
    key = str(path.relative_to(root))
    if any(item["path"] == key for item in sources["sources"]):
        raise ValueError(f"source already registered: {key}")
    numbers = []
    for item in sources["sources"]:
        match = re.fullmatch(r"S-(\d+)", item.get("id", ""))
        if match:
            numbers.append(int(match.group(1)))
    entry = {
        "id": f"S-{max(numbers, default=0) + 1:03d}",
        "title": title.strip(),
        "path": key,
        "topic": topic,
        "links": list(links or []),
        "ingested_at": utc_now(),
    }
    sources["sources"].append(entry)
    save_wiki_sources(root, sources)
    append_wiki_log(root, "ingest", f"{entry['id']} | {entry['title']}")
    return entry


def wiki_markdown_links(path):
    text = WIKI_COMMENT_PATTERN.sub("", path.read_text(encoding="utf-8"))
    return WIKI_LINK_PATTERN.findall(text)


def wiki_normalize(value):
    return re.sub(r"[^a-z0-9]", "", value.lower())


def lint_wiki(root):
    root = root.resolve()
    init_wiki(root)
    wiki = wiki_root(root).resolve()
    findings = []

    def resolve_link(base, target):
        candidate = (base.parent / target).resolve()
        try:
            candidate.relative_to(wiki)
        except ValueError:
            return None
        return candidate

    pages = sorted(path for path in (wiki / "pages").glob("*.md") if path.is_file())
    index_path = wiki / "index.md"
    indexed = set()
    for target in wiki_markdown_links(index_path):
        resolved = resolve_link(index_path, target)
        if resolved is None or not resolved.exists():
            findings.append({"kind": "broken-link", "detail": f"index.md -> {target}"})
        else:
            indexed.add(resolved)

    inbound = {page: 0 for page in pages}
    for page in pages:
        for target in wiki_markdown_links(page):
            resolved = resolve_link(page, target)
            if resolved is None or not resolved.exists():
                findings.append({"kind": "broken-link", "detail": f"{page.name} -> {target}"})
            elif resolved in inbound and resolved != page:
                inbound[resolved] += 1
    for page in pages:
        if page not in indexed and inbound[page] == 0:
            findings.append({"kind": "orphan-page", "detail": page.name})
        elif page not in indexed:
            findings.append({"kind": "unlisted-page", "detail": page.name})

    seen_stems = {}
    seen_titles = {}
    for page in pages:
        stem = wiki_normalize(page.stem)
        if stem in seen_stems:
            findings.append(
                {"kind": "duplicate-name", "detail": f"{seen_stems[stem]} vs {page.name}"}
            )
        else:
            seen_stems[stem] = page.name
        heading = next(
            (
                line[2:].strip()
                for line in page.read_text(encoding="utf-8").splitlines()
                if line.startswith("# ")
            ),
            page.stem,
        )
        title = wiki_normalize(heading)
        if title in seen_titles:
            findings.append(
                {
                    "kind": "duplicate-name",
                    "detail": f"title '{heading}' in {seen_titles[title]} and {page.name}",
                }
            )
        else:
            seen_titles[title] = page.name

    sources = load_wiki_sources(root)
    registered = set()
    for item in sources["sources"]:
        registered.add(item["path"])
        if not (root / item["path"]).is_file():
            findings.append(
                {"kind": "missing-source-file", "detail": f"{item['id']} {item['path']}"}
            )
    for path in sorted((wiki / "raw").glob("**/*")):
        if path.is_file() and path.name != ".gitkeep":
            key = str(path.resolve().relative_to(root))
            if key not in registered:
                findings.append({"kind": "unregistered-source", "detail": key})

    for line in (wiki / "log.md").read_text(encoding="utf-8").splitlines():
        if line.startswith("## [") and not WIKI_LOG_PATTERN.match(line):
            findings.append({"kind": "malformed-log", "detail": line})

    return {
        "findings": findings,
        "counts": {
            "pages": len(pages),
            "sources": len(sources["sources"]),
            "findings": len(findings),
        },
    }


def wiki_status(root):
    root = root.resolve()
    init_wiki(root)
    wiki = wiki_root(root)
    sources = load_wiki_sources(root)
    pages = sorted((wiki / "pages").glob("*.md"))
    log_lines = [
        line
        for line in (wiki / "log.md").read_text(encoding="utf-8").splitlines()
        if line.startswith("## [")
    ]
    topics = sorted({item["topic"] for item in sources["sources"] if item.get("topic")})
    return {
        "sources": len(sources["sources"]),
        "pages": len(pages),
        "topics": topics,
        "recent_log": log_lines[-5:],
        "open_findings": len(lint_wiki(root)["findings"]),
    }


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="repository root")
    commands = parser.add_subparsers(dest="command", required=True)

    init = commands.add_parser("init", help="initialize a run")
    init.add_argument("run_id")
    init.add_argument("--impulse", required=True)
    init.add_argument("--component", action="append", dest="components")

    advance = commands.add_parser("advance", help="complete the current phase")
    advance.add_argument("run_id")

    add = commands.add_parser("ledger-add", help="add a delta ledger entry")
    add.add_argument("run_id")
    add.add_argument("source")
    add.add_argument("summary")
    add.add_argument("--component")
    add.add_argument("--severity", choices=("local", "structural", "security"), default="local")

    resolve = commands.add_parser("resolve", help="mark a ledger entry fixed or closed")
    resolve.add_argument("run_id")
    resolve.add_argument("ledger_id")
    resolve.add_argument("--status", choices=("fixed", "closed"), required=True)
    resolve.add_argument("--note", default="")

    handoff = commands.add_parser("handoff", help="create a bundled decision handoff")
    handoff.add_argument("run_id")

    decide = commands.add_parser("decide", help="persist a human decision")
    decide.add_argument("run_id")
    decide.add_argument("decision_id")
    decide.add_argument("choice", choices=tuple(DECISION_STATUSES))
    decide.add_argument("--rationale", required=True)
    decide.add_argument("--author", default="chris")

    resume = commands.add_parser("resume", help="resume after persisted decisions")
    resume.add_argument("run_id")

    show = commands.add_parser("status", help="show run state and open ledger entries")
    show.add_argument("run_id")

    commands.add_parser("wiki-init", help="create the wiki skeleton if missing")

    ingest = commands.add_parser("wiki-ingest", help="register a raw source in the wiki")
    ingest.add_argument("source", help="path of the source file inside factory/wiki/raw/")
    ingest.add_argument("--title", required=True)
    ingest.add_argument("--topic")
    ingest.add_argument(
        "--link",
        action="append",
        dest="links",
        help="registry id the source supports (rule F3); repeatable",
    )

    log = commands.add_parser("wiki-log", help="append a query, lint, or note entry to the wiki log")
    log.add_argument("kind", choices=("query", "lint", "note"))
    log.add_argument("summary")

    lint = commands.add_parser("wiki-lint", help="structural health check of the wiki")
    lint.add_argument("--strict", action="store_true", help="exit 1 when findings exist")

    commands.add_parser("wiki-status", help="show wiki counts and recent log entries")
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    root = args.root.resolve()
    try:
        if args.command == "init":
            result = init_run(root, args.run_id, args.impulse, args.components)
        elif args.command == "advance":
            result = advance_run(root, args.run_id)
        elif args.command == "ledger-add":
            result = add_ledger_entry(
                root, args.run_id, args.source, args.summary, args.component, args.severity
            )
        elif args.command == "resolve":
            result = resolve_entry(root, args.run_id, args.ledger_id, args.status, args.note)
        elif args.command == "handoff":
            result = create_handoff(root, args.run_id)
        elif args.command == "decide":
            result = record_decision(
                root, args.run_id, args.decision_id, args.choice, args.rationale, args.author
            )
            result = str(result.relative_to(root))
        elif args.command == "resume":
            result = resume_run(root, args.run_id)
        elif args.command == "status":
            result = status(root, args.run_id)
        elif args.command == "wiki-init":
            result = init_wiki(root)
        elif args.command == "wiki-ingest":
            result = ingest_wiki_source(root, args.source, args.title, args.topic, args.links)
        elif args.command == "wiki-log":
            result = {"entry": log_wiki_event(root, args.kind, args.summary)}
        elif args.command == "wiki-lint":
            result = lint_wiki(root)
        elif args.command == "wiki-status":
            result = wiki_status(root)
        else:
            parser.error(f"unknown command: {args.command}")
    except (ValueError, FileNotFoundError, json.JSONDecodeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    if isinstance(result, Path):
        result = str(result)
    print(json.dumps(result, indent=2, ensure_ascii=False, default=str))
    if args.command == "wiki-lint" and args.strict and result["findings"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
