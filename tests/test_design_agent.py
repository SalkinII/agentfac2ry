import sys
import unittest
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPOSITORY_ROOT / "design_agent"))

import brief
import figma_client


class BriefTest(unittest.TestCase):
    def test_parse_brief_extracts_repo_goal_and_figma_links(self):
        text = (
            "repo: SalkinII/agentfac2ry\n"
            "Build a settings page for shift planners.\n"
            "https://www.figma.com/design/abc123/Shift-App?node-id=1-23\n"
        )
        parsed = brief.parse_brief(text)
        self.assertEqual(parsed.repo, "SalkinII/agentfac2ry")
        self.assertIn("settings page", parsed.goal)
        self.assertEqual(parsed.figma_links, ["https://www.figma.com/design/abc123/Shift-App?node-id=1-23"])

    def test_parse_brief_requires_repo(self):
        with self.assertRaises(ValueError):
            brief.parse_brief("Build a settings page.")

    def test_parse_brief_requires_goal(self):
        with self.assertRaises(ValueError):
            brief.parse_brief("repo: SalkinII/agentfac2ry\n")

    def test_parse_brief_rejects_invalid_figma_url(self):
        with self.assertRaises(ValueError):
            brief.parse_brief(
                "repo: a/b\nBuild a page.\nhttps://www.figma.com/unknown/abc\n"
            )

    def test_render_design_md_contains_plan_sections(self):
        parsed = brief.parse_brief("repo: a/b\nBuild a dashboard.\n")
        doc = brief.render_design_md(parsed)
        for section in ("Color", "Type", "Layout", "Principles"):
            self.assertIn(section, doc)
        self.assertIn("Build a dashboard.", doc)
        self.assertIn("a/b", doc)

    def test_render_pr_body_marks_draft_and_carries_evidence(self):
        parsed = brief.parse_brief("repo: a/b\nBuild a dashboard.\n")
        body = brief.render_pr_body(parsed, ["shot-desktop.png"], "PASS")
        self.assertIn("a/b", body)
        self.assertIn("shot-desktop.png", body)
        self.assertIn("PASS", body)
        self.assertIn("draft", body.lower())


class FigmaUrlTest(unittest.TestCase):
    def test_parse_design_url_with_node_id(self):
        file_key, node_id = figma_client.parse_figma_url(
            "https://www.figma.com/design/abc123/Shift-App?node-id=1-23"
        )
        self.assertEqual(file_key, "abc123")
        self.assertEqual(node_id, "1:23")

    def test_parse_file_url_without_node_id(self):
        file_key, node_id = figma_client.parse_figma_url("https://www.figma.com/file/xyz789")
        self.assertEqual(file_key, "xyz789")
        self.assertIsNone(node_id)

    def test_rejects_non_figma_url(self):
        with self.assertRaises(ValueError):
            figma_client.parse_figma_url("https://example.com/design/abc")

    def test_rejects_unknown_figma_path(self):
        with self.assertRaises(ValueError):
            figma_client.parse_figma_url("https://www.figma.com/community/file/abc")


class FigmaClientTest(unittest.TestCase):
    def test_get_token_missing_raises_actionable_error(self):
        with self.assertRaises(figma_client.FigmaError) as ctx:
            figma_client.get_token({})
        self.assertIn("FIGMA_TOKEN", str(ctx.exception))

    def test_get_token_reads_environ(self):
        self.assertEqual(figma_client.get_token({"FIGMA_TOKEN": "secret"}), "secret")

    def test_summarize_node_flattens_text_color_and_font(self):
        node = {
            "type": "FRAME",
            "name": "Header",
            "children": [
                {
                    "type": "TEXT",
                    "name": "Title",
                    "characters": "ShiftAware",
                    "style": {"fontFamily": "Inter", "fontSize": 24},
                    "fills": [{"color": {"r": 1.0, "g": 0.0, "b": 0.0}}],
                }
            ],
        }
        text = "\n".join(figma_client.summarize_node(node))
        self.assertIn("Header", text)
        self.assertIn("ShiftAware", text)
        self.assertIn("Inter", text)
        self.assertIn("#ff0000", text)

    def test_summarize_nodes_caps_output(self):
        node = {"document": {"type": "TEXT", "name": "T", "characters": "x" * 20000}}
        summary = figma_client.summarize_nodes({"1:1": node})
        self.assertLess(len(summary), 13000)
        self.assertIn("truncated", summary)


if __name__ == "__main__":
    unittest.main()
