import shutil
import tempfile
import unittest
from pathlib import Path

import factory_runtime as runtime


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]


class FactoryWikiTest(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.root = Path(self.tempdir.name)
        shutil.copy(REPOSITORY_ROOT / "factory-register.yaml", self.root / "factory-register.yaml")

    def tearDown(self):
        self.tempdir.cleanup()

    def write_page(self, name, title, links=()):
        pages = self.root / "factory" / "wiki" / "pages"
        pages.mkdir(parents=True, exist_ok=True)
        body = "\n".join(f"[link]({target})" for target in links)
        (pages / name).write_text(f"# {title}\n\n{body}\n", encoding="utf-8")

    def write_raw(self, name):
        raw = self.root / "factory" / "wiki" / "raw"
        raw.mkdir(parents=True, exist_ok=True)
        path = raw / name
        path.write_text(f"# {name}\n", encoding="utf-8")
        return path

    def test_init_creates_skeleton_once(self):
        result = runtime.init_wiki(self.root)
        self.assertEqual(len(result["created"]), 6)
        again = runtime.init_wiki(self.root)
        self.assertEqual(again["created"], [])

    def test_ingest_registers_numbered_sources_and_logs(self):
        runtime.init_wiki(self.root)
        self.write_raw("article.md")
        entry = runtime.ingest_wiki_source(
            self.root, "factory/wiki/raw/article.md", "Article", "agentfac2ry", ["D3"]
        )
        self.assertEqual(entry["id"], "S-001")
        self.assertEqual(entry["links"], ["D3"])
        self.write_raw("second.md")
        second = runtime.ingest_wiki_source(self.root, "factory/wiki/raw/second.md", "Second")
        self.assertEqual(second["id"], "S-002")
        log = (self.root / "factory" / "wiki" / "log.md").read_text(encoding="utf-8")
        self.assertIn("ingest | S-001 | Article", log)
        self.assertIn("ingest | S-002 | Second", log)

    def test_ingest_rejects_source_outside_raw_and_duplicates(self):
        runtime.init_wiki(self.root)
        self.write_page("x.md", "X")
        with self.assertRaises(ValueError):
            runtime.ingest_wiki_source(self.root, "factory/wiki/pages/x.md", "X")
        self.write_raw("a.md")
        runtime.ingest_wiki_source(self.root, "factory/wiki/raw/a.md", "A")
        with self.assertRaises(ValueError):
            runtime.ingest_wiki_source(self.root, "factory/wiki/raw/a.md", "A")
        with self.assertRaises(ValueError):
            runtime.ingest_wiki_source(self.root, "factory/wiki/raw/missing.md", "Missing")

    def test_log_rejects_manual_ingest_and_empty_summary(self):
        with self.assertRaises(ValueError):
            runtime.log_wiki_event(self.root, "ingest", "manual ingest")
        with self.assertRaises(ValueError):
            runtime.log_wiki_event(self.root, "query", "   ")

    def test_lint_clean_wiki_has_no_findings(self):
        runtime.init_wiki(self.root)
        result = runtime.lint_wiki(self.root)
        self.assertEqual(result["findings"], [])

    def test_lint_accepts_linked_and_indexed_pages(self):
        runtime.init_wiki(self.root)
        self.write_page("a.md", "A", links=("b.md",))
        self.write_page("b.md", "B", links=("a.md",))
        index = self.root / "factory" / "wiki" / "index.md"
        index.write_text(
            "# Wiki index\n\n- [A](pages/a.md)\n- [B](pages/b.md)\n", encoding="utf-8"
        )
        result = runtime.lint_wiki(self.root)
        self.assertEqual(result["findings"], [], result["findings"])

    def test_lint_detects_structural_problems(self):
        runtime.init_wiki(self.root)
        self.write_page("orphan.md", "Orphan")
        self.write_page("unlisted.md", "Unlisted", links=("shared.md",))
        self.write_page("shared.md", "Shared", links=("unlisted.md",))
        self.write_page("duplicate.md", "Shared")
        index = self.root / "factory" / "wiki" / "index.md"
        index.write_text("# Wiki index\n\n- [Missing](pages/missing.md)\n", encoding="utf-8")
        self.write_raw("unregistered.md")
        log = self.root / "factory" / "wiki" / "log.md"
        log.write_text("# Wiki log\n\n## [2026-12-20] weird | bad entry\n", encoding="utf-8")

        result = runtime.lint_wiki(self.root)
        kinds = {}
        for finding in result["findings"]:
            kinds.setdefault(finding["kind"], []).append(finding["detail"])
        self.assertEqual(kinds["broken-link"], ["index.md -> pages/missing.md"])
        self.assertIn("orphan.md", kinds["orphan-page"])
        self.assertIn("unlisted.md", kinds["unlisted-page"])
        self.assertIn("shared.md", kinds["unlisted-page"])
        self.assertTrue(
            any("duplicate.md" in detail for detail in kinds["duplicate-name"]),
            kinds["duplicate-name"],
        )
        self.assertIn("factory/wiki/raw/unregistered.md", kinds["unregistered-source"])
        self.assertIn("## [2026-12-20] weird | bad entry", kinds["malformed-log"])

    def test_lint_detects_missing_registered_source(self):
        runtime.init_wiki(self.root)
        self.write_raw("gone.md")
        runtime.ingest_wiki_source(self.root, "factory/wiki/raw/gone.md", "Gone")
        (self.root / "factory" / "wiki" / "raw" / "gone.md").unlink()
        result = runtime.lint_wiki(self.root)
        kinds = [finding["kind"] for finding in result["findings"]]
        self.assertIn("missing-source-file", kinds)

    def test_status_reports_counts_topics_and_recent_log(self):
        runtime.init_wiki(self.root)
        self.write_raw("a.md")
        runtime.ingest_wiki_source(self.root, "factory/wiki/raw/a.md", "A", "agentfac2ry")
        runtime.log_wiki_event(self.root, "query", "What is D3?")
        result = runtime.wiki_status(self.root)
        self.assertEqual(result["sources"], 1)
        self.assertEqual(result["pages"], 0)
        self.assertEqual(result["topics"], ["agentfac2ry"])
        self.assertEqual(len(result["recent_log"]), 2)
        self.assertEqual(result["open_findings"], 0)


if __name__ == "__main__":
    unittest.main()
