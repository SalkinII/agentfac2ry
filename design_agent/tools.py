"""Agent tools for the design agent. Requires the mistralai-agents SDK."""

from mistralai import agents

import figma_client


@agents.tool(annotations=agents.ToolAnnotations(read_only_hint=True))
def get_figma_context(file_url: str) -> str:
    """Read the design context of a Figma frame: names, text, colors, fonts.

    file_url must be a Figma frame link from the brief, containing a
    node-id parameter (for example
    https://www.figma.com/design/<key>/<name>?node-id=1-23).
    """
    try:
        file_key, node_id = figma_client.parse_figma_url(file_url)
        if node_id is None:
            raise agents.ToolError(
                "This Figma URL has no node-id. Ask the user for a frame link "
                "that contains node-id=... so a single frame can be read."
            )
        nodes = figma_client.fetch_nodes(file_key, [node_id], figma_client.get_token())
        summary = figma_client.summarize_nodes(nodes)
    except figma_client.FigmaError as error:
        raise agents.ToolError(str(error)) from error
    except ValueError as error:
        raise agents.ToolError(str(error)) from error
    if not summary.strip():
        raise agents.ToolError("Figma returned no readable content for this frame.")
    return summary
