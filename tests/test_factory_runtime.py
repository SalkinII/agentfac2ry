import shutil
import tempfile
import unittest
from pathlib import Path

import factory_runtime as runtime


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]


class FactoryRuntimeTest(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.root = Path(self.tempdir.name)
        shutil.copy(REPOSITORY_ROOT / "factory-register.yaml", self.root / "factory-register.yaml")

    def tearDown(self):
        self.tempdir.cleanup()

    def advance_until_status(self, run_id, expected):
        for _ in range(40):
            run = runtime.load_run(self.root, run_id)
            if run["status"] == expected:
                return run
            runtime.advance_run(self.root, run_id)
        self.fail(f"run {run_id} did not reach {expected}")

    def test_component_loop_runs_for_every_component(self):
        runtime.init_run(self.root, "run-components", "Test", ["one", "two"])
        runtime.advance_run(self.root, "run-components")
        runtime.advance_run(self.root, "run-components")
        run = runtime.advance_run(self.root, "run-components")
        self.assertEqual((run["phase"], run["component"]), ("B1", "one"))

        for phase in runtime.COMPONENT_PHASES[1:]:
            run = runtime.advance_run(self.root, "run-components")
            self.assertEqual(run["phase"], phase)
        run = runtime.advance_run(self.root, "run-components")
        self.assertEqual((run["phase"], run["component"]), ("B1", "two"))

    def test_handoff_decision_is_persisted_and_resumes_product_loop(self):
        runtime.init_run(self.root, "run-decision", "Test", ["one"])
        runtime.add_ledger_entry(self.root, "run-decision", "A5", "Plan deviation")
        self.advance_until_status("run-decision", "handoff_ready")

        handoff = runtime.create_handoff(self.root, "run-decision")
        self.assertEqual(handoff["decisions"][0]["id"], "DEC-001")
        decision_path = runtime.record_decision(
            self.root,
            "run-decision",
            "DEC-001",
            "deprioritize",
            "Not needed for this component yet",
        )
        self.assertTrue(decision_path.exists())
        self.assertIn("Not needed for this component yet", decision_path.read_text(encoding="utf-8"))
        ledger = runtime.load_ledger(self.root)
        self.assertEqual(ledger["entries"][0]["status"], "deprioritised")
        self.assertEqual(ledger["entries"][0]["decision_id"], "DEC-001")

        run = runtime.resume_run(self.root, "run-decision")
        self.assertEqual(run["status"], "running")
        self.assertEqual(run["phase"], "A2")
        self.assertEqual(run["iteration"], 2)

    def test_multiple_decisions_can_be_persisted_before_resume(self):
        runtime.init_run(self.root, "run-multiple", "Test", ["one"])
        runtime.add_ledger_entry(self.root, "run-multiple", "A5", "First deviation")
        runtime.add_ledger_entry(self.root, "run-multiple", "B5", "Second deviation", severity="structural")
        self.advance_until_status("run-multiple", "handoff_ready")
        handoff = runtime.create_handoff(self.root, "run-multiple")
        self.assertEqual(len(handoff["decisions"]), 2)

        runtime.record_decision(self.root, "run-multiple", "DEC-001", "fix", "Fix the first issue")
        self.assertEqual(runtime.load_run(self.root, "run-multiple")["status"], "handoff")
        runtime.record_decision(self.root, "run-multiple", "DEC-002", "escalate", "Escalate the structural issue")
        self.assertEqual(runtime.load_run(self.root, "run-multiple")["status"], "ready_to_resume")

        runtime.resolve_entry(self.root, "run-multiple", "L-001", "fixed")
        runtime.resolve_entry(self.root, "run-multiple", "L-002", "closed")
        run = runtime.resume_run(self.root, "run-multiple")
        self.assertEqual(run["status"], "completed")

    def test_status_excludes_unrelated_local_entries(self):
        runtime.init_run(self.root, "run-a", "Test", ["one"])
        runtime.init_run(self.root, "run-b", "Test", ["two"])
        runtime.add_ledger_entry(self.root, "run-a", "A5", "Current local entry")
        runtime.add_ledger_entry(self.root, "run-b", "B5", "Other local entry")
        runtime.add_ledger_entry(self.root, "run-b", "B5", "Global structural entry", severity="structural")

        result = runtime.status(self.root, "run-a")
        self.assertEqual(
            [entry["id"] for entry in result["open_ledger_entries"]],
            ["L-001", "L-003"],
        )

    def test_run_completes_without_open_ledger_entries(self):
        runtime.init_run(self.root, "run-clean", "Test", ["one"])
        run = self.advance_until_status("run-clean", "completed")
        self.assertEqual(run["phase"], "A6")
        self.assertFalse((self.root / "factory" / "handoffs" / "run-clean.md").exists())
        history = (self.root / "factory" / "runs" / "run-clean.history.jsonl").read_text(encoding="utf-8")
        self.assertEqual(len(history.splitlines()), 12)


if __name__ == "__main__":
    unittest.main()
