"""scripts/bot_precheck.py: wake Ops watch and PR desk only when findings change (docs/plans/bot-precheck.md)."""
import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from contract_master.contracts import ROOT

SPEC = importlib.util.spec_from_file_location("bot_precheck", ROOT / "scripts/bot_precheck.py")
precheck = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(precheck)

SGT = ZoneInfo("Asia/Singapore")
NOW = datetime(2026, 12, 9, 10, 0, tzinfo=SGT).timestamp()
HOUR = 3600


def fake(responses):
    """A `run` that answers by the first key contained in the joined argv."""
    def run(argv):
        joined = " ".join(argv)
        for key, value in responses.items():
            if key in joined:
                if isinstance(value, Exception):
                    raise value
                return value
        raise AssertionError("unexpected command: " + joined)
    return run


def ops(blockers=(), tasks=(), reviews=(), spool=(), complete=True, enabled=True, last_run=NOW - HOUR,
        status="completed"):
    return fake({
        "contract_master doctor": {"blockers": list(blockers)},
        "contract_master turn-brief": {"complete": complete, "tasks": list(tasks), "reviews": list(reviews),
                                       "outbox": [], "spool": list(spool)},
        "automations show": {"automation": {"enabled": enabled}},
        "automations runs": {"runs": [{"status": status, "scheduledFor": last_run * 1000}]},
    })


QUIET_PRS = fake({"--state open": [], "--state merged": []})


class FindingTests(unittest.TestCase):
    def test_ops_findings_from_doctor_brief_and_coordinator(self):
        run = ops(blockers=["registry unreadable"],
                  tasks=[{"id": "task-1", "phase": "verifying", "attempt": 2, "blocked": "escalated",
                          "needs_replan": False}],
                  enabled=False, last_run=NOW - 27 * HOUR)
        self.assertEqual(precheck.ops_findings(run, NOW), {
            "doctor:registry unreadable", "task:task-1:verifying:a2:blocked",
            "coordinator:disabled", "coordinator:stale"})

    def test_ops_quiet_state_has_no_findings(self):
        self.assertEqual(precheck.ops_findings(ops(), NOW), set())

    def test_ops_reviews_spool_replan_and_failed_run(self):
        run = ops(tasks=[{"id": "task-2", "phase": "planning", "attempt": 1, "blocked": None,
                          "needs_replan": True}],
                  reviews=[{"key": "d3hl/x#5", "phase": "verifying", "head_sha": "abcdef1234567890"}],
                  spool=["/tmp/a.json", "/tmp/b.json"], status="dispatch_failed")
        self.assertEqual(precheck.ops_findings(run, NOW), {
            "task:task-2:planning:a1:replan", "review:d3hl/x#5:verifying:abcdef123456", "spool:2",
            "coordinator:dispatch_failed"})

    def test_run_without_scheduled_for_uses_created_at(self):
        run = fake({
            "contract_master doctor": {"blockers": []},
            "contract_master turn-brief": {"complete": True, "tasks": [], "reviews": [], "spool": []},
            "automations show": {"automation": {"enabled": True}},
            "automations runs": {"runs": [{"status": "completed", "scheduledFor": None,
                                           "createdAt": (NOW - HOUR) * 1000}]},
        })
        self.assertEqual(precheck.ops_findings(run, NOW), set())

    def test_command_past_the_deadline_is_not_started(self):
        with self.assertRaises(TimeoutError):
            precheck.run_command(["false"], deadline=0)

    def test_incomplete_brief_is_a_finding(self):
        self.assertEqual(precheck.ops_findings(ops(complete=False), NOW), {"brief:incomplete"})

    def test_prs_pending_failed_changes_requested_and_merged(self):
        sha = "0123456789abcdef"
        run = fake({"--state open": [
            {"number": 7, "headRefOid": sha, "latestReviews": [], "statusCheckRollup": [
                {"__typename": "CheckRun", "status": "IN_PROGRESS", "conclusion": ""},
                {"__typename": "CheckRun", "status": "COMPLETED", "conclusion": "SUCCESS"}]},
            {"number": 8, "headRefOid": sha, "latestReviews": [], "statusCheckRollup": [
                {"__typename": "StatusContext", "state": "FAILURE"},
                {"__typename": "CheckRun", "status": "IN_PROGRESS", "conclusion": ""}]},
            {"number": 9, "headRefOid": sha, "statusCheckRollup": [
                {"__typename": "CheckRun", "status": "COMPLETED", "conclusion": "SKIPPED"}],
             "latestReviews": [{"author": {"login": "someone"}, "state": "CHANGES_REQUESTED"},
                               {"author": {"login": "coderabbitai"}, "state": "CHANGES_REQUESTED"}]},
        ], "--state merged": [{"number": 6}]})
        self.assertEqual(precheck.prs_findings(run, ["d3hl/x"]), {
            "pr:d3hl/x#7:0123456789ab:pending", "pr:d3hl/x#8:0123456789ab:failed",
            "pr:d3hl/x#9:changes-requested", "merged:d3hl/x#6"})

    def test_repos_come_from_the_registry(self):
        repos = precheck.repos(ROOT / "config/registry.json")
        self.assertIn("d3hl/contract-master", repos)
        self.assertEqual(repos, sorted(repos))


class DecideTests(unittest.TestCase):
    def test_decide_wakes_on_new_and_resolved_but_not_on_aged_out_merged(self):
        state = {"findings": ["merged:r#1", "pr:r#2:abc:pending"], "daily": "2026-12-09"}
        self.assertFalse(precheck.decide("prs", {"merged:r#1", "pr:r#2:abc:pending"}, state, NOW)[0])
        self.assertTrue(precheck.decide("prs", {"merged:r#1", "pr:r#2:abc:pending", "merged:r#3"}, state, NOW)[0])
        self.assertTrue(precheck.decide("prs", {"merged:r#1"}, state, NOW)[0])
        wake, new = precheck.decide("prs", {"pr:r#2:abc:pending"}, state, NOW)
        self.assertFalse(wake)
        self.assertEqual(new["findings"], ["pr:r#2:abc:pending"])

    def test_daily_due_once_after_0800_singapore(self):
        before = datetime(2026, 12, 9, 7, 59, tzinfo=SGT).timestamp()
        at = datetime(2026, 12, 9, 8, 0, tzinfo=SGT).timestamp()
        state = {"findings": [], "daily": "2026-12-08"}
        self.assertFalse(precheck.decide("ops", set(), state, before)[0])
        wake, new = precheck.decide("ops", set(), state, at)
        self.assertTrue(wake)
        self.assertEqual(new["daily"], "2026-12-09")
        self.assertFalse(precheck.decide("ops", set(), new, at + HOUR)[0])
        self.assertFalse(precheck.decide("prs", set(), state, at)[0])


class MainTests(unittest.TestCase):
    def main(self, directory, mode="prs", run=QUIET_PRS):
        with contextlib.redirect_stderr(io.StringIO()) as err, contextlib.redirect_stdout(io.StringIO()):
            code = precheck.main([mode, "--state-dir", directory], run=run, now=NOW)
        return code, err.getvalue()

    def test_main_first_run_wakes_and_writes_state(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(self.main(directory)[0], 0)
            state = json.loads((Path(directory) / "bot-precheck-prs.json").read_text())
            self.assertEqual(state["findings"], [])

    def test_main_unchanged_skips(self):
        with tempfile.TemporaryDirectory() as directory:
            self.main(directory)
            self.assertEqual(self.main(directory)[0], 1)

    def test_main_ops_after_daily_and_quiet_skips(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(self.main(directory, "ops", ops())[0], 0)
            self.assertEqual(self.main(directory, "ops", ops())[0], 1)

    def test_main_error_wakes_and_keeps_state(self):
        with tempfile.TemporaryDirectory() as directory:
            self.main(directory)
            path = Path(directory) / "bot-precheck-prs.json"
            before = path.read_text()
            code, err = self.main(directory, run=fake({"--state open": RuntimeError("gh failed")}))
            self.assertEqual(code, 0)
            self.assertIn("gh failed", err)
            self.assertEqual(path.read_text(), before)

    def test_main_corrupt_state_wakes(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bot-precheck-prs.json"
            path.write_text("{not json")
            code, err = self.main(directory)
            self.assertEqual(code, 0)
            self.assertTrue(err)
            self.assertEqual(path.read_text(), "{not json")

    def test_main_unknown_mode_wakes(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(self.main(directory, "nope")[0], 0)


if __name__ == "__main__":
    unittest.main()
