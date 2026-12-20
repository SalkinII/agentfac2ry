"""Minimal Figma REST client (stdlib only) used by the design agent's tools.

Reads the FIGMA_TOKEN environment variable, which a deployed agent receives
from the workspace secret of the same name. Never logs the token.
"""

import json
import os
from urllib.parse import parse_qs, urlparse
from urllib.request import Request, urlopen

API_BASE = "https://api.figma.com/v1"
FIGMA_HOSTS = {"figma.com", "www.figma.com"}
MAX_SUMMARY_CHARS = 12000


class FigmaError(Exception):
    """An expected, user-actionable Figma failure."""


def get_token(environ=None) -> str:
    env = os.environ if environ is None else environ
    token = env.get("FIGMA_TOKEN")
    if not token:
        raise FigmaError(
            "FIGMA_TOKEN is not set. Ask the user to create the workspace secret "
            "FIGMA_TOKEN in Mistral Studio and bind it at deploy time."
        )
    return token


def parse_figma_url(url: str) -> tuple[str, str | None]:
    """Return (file_key, node_id) for a Figma file/design URL.

    node_id is None when the URL has no node-id parameter; node ids are
    returned in Figma's colon form ('1:23' for '1-23').
    """
    parsed = urlparse(url)
    if parsed.netloc not in FIGMA_HOSTS:
        raise ValueError(f"not a Figma URL: {url}")
    parts = [part for part in parsed.path.split("/") if part]
    if len(parts) < 2 or parts[0] not in ("file", "design"):
        raise ValueError(f"unsupported Figma URL path: {parsed.path}")
    node_id = None
    query = parse_qs(parsed.query)
    if "node-id" in query:
        node_id = query["node-id"][0].replace("-", ":")
    return parts[1], node_id


def fetch_nodes(file_key: str, node_ids: list[str], token: str, open_url=urlopen) -> dict:
    """GET /v1/files/{key}/nodes and return the decoded 'nodes' mapping."""
    ids = ",".join(node_ids)
    request = Request(
        f"{API_BASE}/files/{file_key}/nodes?ids={ids}",
        headers={"X-Figma-Token": token},
    )
    try:
        with open_url(request) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except Exception as error:
        raise FigmaError(f"Figma request failed: {error}") from error
    if "nodes" not in payload:
        raise FigmaError(f"unexpected Figma response keys: {sorted(payload)}")
    return payload["nodes"]


def _color_hex(color: dict) -> str:
    def channel(value: float) -> str:
        return f"{round(value * 255):02x}"

    return "#" + "".join(channel(color.get(key, 0.0)) for key in ("r", "g", "b"))


def summarize_node(node: dict) -> list[str]:
    """Flatten a node tree into readable lines: names, text, colors, fonts."""
    lines: list[str] = []

    def walk(current: dict, depth: int) -> None:
        indent = "  " * depth
        name = current.get("name", "")
        if name:
            lines.append(f"{indent}{current.get('type', 'NODE')} {name}")
        if current.get("characters"):
            lines.append(f"{indent}  text: {current['characters']}")
        for fill in current.get("fills", []):
            color = fill.get("color")
            if color:
                lines.append(f"{indent}  fill: {_color_hex(color)}")
        style = current.get("style", {})
        if style.get("fontFamily"):
            lines.append(
                f"{indent}  font: {style['fontFamily']} "
                f"{style.get('fontSize', '?')}px {style.get('fontWeight', '')}".rstrip()
            )
        for child in current.get("children", []):
            walk(child, depth + 1)

    walk(node, 0)
    return lines


def summarize_nodes(nodes: dict) -> str:
    """Summarize a fetch_nodes response, capped to protect the model context."""
    lines: list[str] = []
    for node_id, entry in nodes.items():
        document = entry.get("document")
        if document:
            lines.append(f"== node {node_id} ==")
            lines.extend(summarize_node(document))
    text = "\n".join(lines)
    if len(text) > MAX_SUMMARY_CHARS:
        return text[:MAX_SUMMARY_CHARS] + "\n... [truncated]"
    return text
