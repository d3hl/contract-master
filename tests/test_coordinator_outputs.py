"""Bounded, read-only coordinator outputs (docs/plans/coordinator-token-reduction.md, Phase 2)."""
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

from contract_master import __main__ as cli
from contract_master.adapters import latest_handoff
from contract_master.contracts import ProviderError, ROOT
from contract_master.store import Store


def comment(cid, created, body):
    return {"id": cid, "createdAt": created, "body": body}


class LatestHandoffTests(unittest.TestCase):
    def full(self, comments):
        return {"issue": {"identifier": "D3S-1"}, "comments": comments}

    def test_returns_the_newest_handoff_even_behind_newer_comments(self):
        result = latest_handoff(self.full([
            comment("c1", "2026-12-01T00:00:00Z", "HANDOFF\n{\"old\": true}"),
            comment("c2", "2026-12-03T00:00:00Z", "## HANDOFF\nnewest"),
            comment("c3", "2026-12-04T00:00:00Z", "TRIAGE: eligible"),
            comment("c4", "2026-12-05T00:00:00Z", "CodeRabbit review"),
            comment("c5", "2026-12-02T00:00:00Z", "HANDOFF\nmiddle"),
        ]))
        self.assertEqual(result["issue"], "D3S-1")
        self.assertEqual(result["comment_count"], 5)
        self.assertEqual(result["handoff"]["id"], "c2")
        self.assertEqual(result["handoff"]["body"], "## HANDOFF\nnewest")

    def test_reports_verified_absence(self):
        result = latest_handoff(self.full([comment("c1", "2026-12-01T00:00:00Z", "a note about the HANDOFF")]))
        self.assertIsNone(result["handoff"])
        self.assertEqual(result["comment_count"], 1)

    def test_fails_closed_on_unreadable_comments(self):
        for comments in (None, [{"id": "c1", "body": "HANDOFF\nx"}], [{"id": "c1", "createdAt": "x"}]):
            with self.subTest(comments=comments):
                with self.assertRaises(ProviderError):
                    latest_handoff(self.full(comments))


class ReadOnlyCliTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.dir = Path(self.temp.name)
        self.registry = self.dir / "registry.json"
        self.registry.write_text(json.dumps({"linear_workspace": "ws", "repositories": {}}))
        self.database = self.dir / "state.sqlite3"
        store = Store(self.database)
        task = {"id": "task-1", "issue": {"identifier": "D3S-9", "issue_id": "i9"}, "phase": "verifying",
                "attempt": 1, "blocked": None, "needs_replan": False, "output_commit": "a" * 40,
                "workspace": "/w", "branch": "task/1", "policy": {"checks": {"unit": {"argv": ["big"]}}}}
        with store.transaction() as db:
            db.execute("INSERT INTO tasks VALUES(?,?,?,?,?)", ("task-1", "i9", "r1", 1, json.dumps(task)))
            db.execute("INSERT INTO ownership VALUES(?,?,?,?)", ("/w", "task-1", "secret-token", "orca"))
            Store.enqueue(db, "k1", "D3S-9", {"kind": "comment", "body": "HANDOFF\n" + "x" * 2000})
            Store.enqueue(db, "k2", "D3S-9", {"kind": "status", "state": "In Review"})
            db.execute("UPDATE outbox SET status='delivered' WHERE key='k2'")

    def tearDown(self):
        self.temp.cleanup()

    def run_cli(self, *args):
        return subprocess.run([sys.executable, "-m", "contract_master", "--registry", str(self.registry),
                               "--database", str(self.database), *args],
                              cwd=str(ROOT), capture_output=True, text=True, timeout=60)

    def test_tasks_lists_compact_rows_without_tokens_or_policy(self):
        run = self.run_cli("tasks")
        self.assertEqual(run.returncode, 0, run.stderr)
        rows = json.loads(run.stdout)["result"]
        self.assertEqual(rows, [{"id": "task-1", "issue": "D3S-9", "active": True, "phase": "verifying",
                                 "attempt": 1, "blocked": None, "needs_replan": False,
                                 "output_commit": "a" * 40, "workspace": "/w", "branch": "task/1"}])
        self.assertNotIn("secret-token", run.stdout)
        self.assertNotIn("argv", run.stdout)
        self.assertEqual(json.loads(self.run_cli("tasks", "--issue", "D3S-8").stdout)["result"], [])

    def test_outbox_list_shows_undelivered_entries_with_short_bodies(self):
        run = self.run_cli("outbox-list")
        self.assertEqual(run.returncode, 0, run.stderr)
        rows = json.loads(run.stdout)["result"]
        self.assertEqual([row["key"] for row in rows], ["k1"])
        self.assertEqual(rows[0]["status"], "pending")
        self.assertEqual(rows[0]["kind"], "comment")
        self.assertLessEqual(len(rows[0]["body"]), 200)

    def test_read_only_commands_take_no_lease(self):
        for name in ("tasks", "outbox-list", "latest-handoff"):
            self.assertIn(name, cli.COMMANDS)
            self.assertNotIn(name, cli.LEASE_COMMANDS)


class SyntaxSheetTests(unittest.TestCase):
    def test_every_sheet_line_parses_with_its_options(self):
        lines = cli.syntax_sheet().splitlines()
        self.assertEqual(len(lines), len(cli.COMMANDS))
        for line in lines:
            words = line.strip("- `").replace("[", "").replace("]", "").split()
            with self.subTest(line=line):
                args = cli.parser().parse_args(["5" if word == "N" else word for word in words])
                self.assertEqual(args.command, words[0])


class ReconcileSummaryTests(unittest.TestCase):
    OUTCOMES = [
        {"queued": True, "task_id": "task-1"},
        {"queued": False, "issue": "D3S-2", "reason": "Awaiting approval: remove the needs-approval label"},
        {"queued": False, "issue": "D3S-3", "reason": "Awaiting approval: remove the needs-approval label"},
        {"queued": False, "issue": "D3S-4", "reason": "Provider read failed: x", "retry": True},
        {"queued": False, "task_id": "task-5", "reason": "Existing execution"},
        {"queued": False, "reason": "Settled in Linear: y"},
    ]

    def test_summary_keeps_every_outcome_and_writes_the_full_output_privately(self):
        summary = cli.summarize_reconcile(self.OUTCOMES)
        try:
            path = Path(summary["full_output"])
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            self.assertEqual(json.loads(path.read_text()), self.OUTCOMES)
            self.assertTrue(str(path).startswith(tempfile.gettempdir()))
        finally:
            os.unlink(summary["full_output"])
        self.assertEqual(summary["total"], 6)
        self.assertEqual(summary["queued"], ["task-1"])
        self.assertEqual(summary["retry"], ["D3S-4"])
        self.assertEqual(summary["unqueued"]["Awaiting approval: remove the needs-approval label"],
                         ["D3S-2", "D3S-3"])
        self.assertEqual(summary["unqueued"]["Existing execution"], ["task-5"])
        self.assertEqual(summary["unqueued"]["Settled in Linear: y"], ["(unnamed)"])
        listed = len(summary["queued"]) + sum(len(v) for v in summary["unqueued"].values())
        self.assertEqual(listed, summary["total"])

    def test_a_failed_summary_file_still_returns_every_outcome(self):
        def refuse(*args, **kwargs):
            raise OSError("no space")
        with unittest.mock.patch.object(cli.tempfile, "mkstemp", refuse):
            result = cli.summarize_reconcile(self.OUTCOMES)
        self.assertEqual(result, {"summary_failed": "no space", "outcomes": self.OUTCOMES})

    def test_reconcile_takes_a_summary_flag(self):
        args = cli.parser().parse_args(["reconcile", "--lease", "L", "--summary"])
        self.assertTrue(args.summary)
        self.assertFalse(cli.parser().parse_args(["reconcile", "--lease", "L"]).summary)


if __name__ == "__main__":
    unittest.main()
