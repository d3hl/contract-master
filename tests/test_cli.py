import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from contract_master.contracts import ROOT
from contract_master.store import Store
from contract_master.turns import TurnLease


class CliTests(unittest.TestCase):
    def run_cli(self, registry, *args):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "registry.json"
            path.write_text(json.dumps(registry))
            database = Path(temp) / "state.sqlite3"
            if args[0] == "flush":
                lease = TurnLease(Store(database)).start()["lease"]
                args = (*args, "--lease", lease)
            return subprocess.run([sys.executable, "-m", "contract_master", "--registry", str(path),
                                   "--database", str(database), *args],
                                  cwd=str(ROOT), capture_output=True, text=True, timeout=60)

    def test_failed_git_call_returns_json_error(self):
        missing = "f" * 40  # allowlisted but absent from Git, so `git rev-parse` fails
        run = self.run_cli({"reviewed_master_commits": [missing], "repositories": {}}, "bundle", missing)
        self.assertEqual(run.returncode, 1)
        self.assertFalse(json.loads(run.stderr)["ok"])
        self.assertNotIn("Traceback", run.stderr)

    def test_flush_on_empty_outbox_returns_empty_summary(self):
        run = self.run_cli({"linear_workspace": "ws", "repositories": {}}, "flush")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(json.loads(run.stdout)["result"], {"delivered": 0, "status": "empty"})

    def test_antigravity_verify_refuses_a_temp_checkout_as_json(self):
        checkout = tempfile.gettempdir() + "/verify-x"
        run = self.run_cli({"repositories": {}}, "antigravity-verify", checkout, "p.md", "s.json", "o.json")
        self.assertEqual(run.returncode, 1)
        error = json.loads(run.stderr)
        self.assertFalse(error["ok"])
        self.assertIn("outside the temp directory", json.dumps(error))

    def test_codex_verify_refuses_a_temp_checkout_as_json(self):
        checkout = tempfile.gettempdir() + "/verify-x"
        run = self.run_cli({"repositories": {}}, "codex-verify", checkout, "p.md",
                           "contracts/v1/verification-result.schema.json", "o.json")
        self.assertEqual(run.returncode, 1)
        error = json.loads(run.stderr)
        self.assertFalse(error["ok"])
        self.assertIn("outside the temp directory", json.dumps(error))


if __name__ == "__main__":
    unittest.main()
