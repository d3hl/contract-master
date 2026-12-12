import subprocess
import tempfile
import unittest
from pathlib import Path

from contract_master import context
from contract_master.manager import Manager
from contract_master.outbox import BeforeSendError
from contract_master.store import Store
from contract_master.turns import TurnLease

A = "a" * 40
B = "b" * 40
C = "c" * 40


class DirectSandbox:
    """Test double for sandbox.Sandbox: runs checks unisolated so CI hosts without bwrap can test the flow."""
    def __init__(self, fail=None, refused=()):
        self.calls, self.fail, self._refused = [], fail, list(refused)

    def probe(self):
        self.calls.append(("probe",))
        if self.fail:
            from contract_master.contracts import ContractError
            raise ContractError("Check sandbox unavailable: " + self.fail)
        return {"mechanism": "direct", "version": "test", "network": "host", "allowed_hosts": [], "tree": "clone"}

    def session(self):
        return self

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def run(self, command, work, timeout):
        self.calls.append(("run", str(work)))
        return subprocess.run(command, cwd=str(work), stdin=subprocess.DEVNULL, capture_output=True, text=True,
                              timeout=timeout, check=False)

    def refused(self):
        taken, self._refused = self._refused, []
        return taken


class FakeLinear:
    """Deterministic transport; NOT a model run or proof of provider compatibility."""
    def __init__(self):
        self.messages = {}
        self.calls = 0
        self.offline = False
        self.lose_ack = False

    def send(self, entry, authorize=None):
        if self.offline:
            raise BeforeSendError("not sent")
        if authorize is not None:
            authorize()
        self.calls += 1
        self.messages[entry["key"]] = {"id": str(self.calls)}
        if self.lose_ack:
            self.lose_ack = False
            raise TimeoutError("accepted but response lost")
        return self.messages[entry["key"]]

    def lookup(self, entry):
        return self.messages.get(entry["key"])


class WorkflowFixture(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.master = self.root / "master"
        self.master.mkdir()
        self.git("init", "-q")
        self.git("config", "user.email", "fixture@example.invalid")
        self.git("config", "user.name", "Fixture")
        (self.master / "AGENTS.md").write_text("Read shared workflow and local guidance.\n")
        self.git("add", ".")
        self.git("commit", "-qm", "Reviewed fixture")
        self.commit = self.git("rev-parse", "HEAD").strip()
        self.reference = context.build(self.master, self.commit, ["AGENTS.md"], self.root / "context", [self.commit])
        self.registry = {"automation_enabled": False, "reviewed_master_commits": [self.commit], "repositories": {
            "example/repo": {"linear_projects": ["project-1"], "required_context": ["AGENTS.md"],
                "documentation_entrypoints": ["README.md"], "allowed_scope": ["src", "tests"],
                "checks": {"unit": {"argv": ["python3", "-c", "print('ok')"]}}, "merge_gate_audited": False,
                "url": "https://github.com/example/repo", "implementation_runner": "deepseek-portable",
                "merge_identity": {"login": "codex-bot[bot]", "type": "Bot"}}}}
        self.database = self.root / "state" / "manager.sqlite3"
        self.lease = TurnLease(Store(self.database)).start()["lease"]
        self.manager = Manager(self.database, self.registry)
        self.manager.lease = self.lease
        self.issue = {"issue_id": "issue-1", "identifier": "TEST-1", "project_id": "project-1", "repo_id": "example/repo",
                      "base_commit": A, "kind": "executable", "goal": "Correct the parser", "allowed_scope": ["src", "tests"],
                      "acceptance_criteria": ["Reject malformed input"], "required_checks": ["unit"], "dependencies": [],
                      "status": "open", "updated_at": "2026-10-25T00:00:00.000Z"}
        self.runner = {"version": "1.0", "id": "deepseek-portable", "role": "deepseek", "mode": "simulated",
                       "capabilities": ["read_files", "edit_files", "execute_commands", "git", "structured_results"],
                       "evidence": "Fixture capabilities only", "agent": "unconfigured", "enabled": False}

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.master), *args], stderr=subprocess.PIPE).decode()

    def start(self):
        self.task_id = self.manager.intake(self.issue)["task_id"]
        self.token = self.manager.claim(self.task_id, "coordinator", self.root / "workspace", "task/one")
        self.manager.pin_context(self.task_id, self.token, self.reference)
        self.plan = {"version": "1.0", "task_id": self.task_id, "author": "claude", "revision": 1,
                     "steps": ["Investigate parser; implement and check malformed input"], "context_digest": self.reference["digest"],
                     "read_documents": ["AGENTS.md", "README.md"], "investigation_evidence": ["src/parser.py inspected"], "latest_handoff_read": True, "documentation_sources": []}
        self.manager.record_plan(self.task_id, self.token, self.plan)

    def implement(self):
        task = self.manager.prepare_dispatch(self.task_id, self.token, self.runner)
        self.assertEqual(task["phase"], "implementing")
        self.result = {"version": "1.0", "task_id": self.task_id, "attempt": self.manager.task(self.task_id)["attempt"],
                       "plan_revision": 1, "context_digest": self.reference["digest"], "output_commit": B,
                       "change_summary": "Parser rejects malformed input", "tests": self.checks(B), "unresolved_concerns": [],
                       "artifacts": ["test log fixture"], "changed_files": ["src/parser.py", "tests/test_parser.py"]}
        self.manager.implementation(self.task_id, self.token, self.result)

    @staticmethod
    def checks(commit, passed=True):
        return [{"id": "unit", "commit": commit, "passed": passed, "evidence": "Independent test output fixture"}]

    def verification(self, passed=True, commit=B):
        return {"version": "1.0", "task_id": self.task_id, "author": "codex", "reviewed_commit": commit,
                "plan_revision": 1, "context_digest": self.reference["digest"], "verdict": "pass" if passed else "rework",
                "acceptance_evidence": [{"criterion": "Reject malformed input", "passed": passed, "evidence": "Malformed-input test and actual diff reviewed"}],
                "checks": self.checks(commit, passed), "corrections": [] if passed else ["Add missing empty-token rejection in src/parser.py"],
                "diff_evidence": "git diff base..output reviewed independently"}

    def completion(self, confirm=True):
        manager = self.manager
        task_id, token = self.task_id, self.token
        class Provider:
            def confirm(self, repo, url, commit, identity):
                return {"accepted_commit": commit, "merged_commit": C, "reviewer": "codex-bot[bot]", "merger": "codex-bot[bot]",
                        "pr_url": url, "evidence": "Fake provider: Codex approval and merge on exact head"}
        if confirm and manager.task(task_id)["phase"] == "awaiting_review":
            manager.confirm_merge(task_id, token, Provider(), "https://example.invalid/pull/1")
        return {"version": "1.0", "task_id": self.task_id, "author": "claude", "accepted_commit": B, "merged_commit": C,
                "pr_url": "https://example.invalid/pull/1", "reviewer": "codex-bot[bot]", "merger": "codex-bot[bot]",
                "provider_evidence": "Provider merge receipt fixture", "correspondence_evidence": "Merged diff matches accepted change",
                "acceptance_evidence": ["Acceptance reconfirmed on merged commit"], "checks": self.checks(C)}

    def handoff(self):
        return {"version": "1.0", "task_id": self.task_id, "phase": self.manager.task(self.task_id)["phase"],
                "owner": "coordinator", "workspace": str(self.root / "workspace"), "branch": "task/one", "commit": B,
                "completed_work": ["Implementation returned"], "verification_evidence": [], "blockers": ["Linear outage"],
                "next_action": "Recover recorded Dispatch; independently verify output commit"}



CODEX_LOGIN = "codex-bot[bot]"


class FakeApp:
    """In-memory GitHub for open_pr/codex_merge. Records every write; never touches the network."""
    def __init__(self, login=CODEX_LOGIN, app_id=7, opener=("coordinator", "User")):
        self.login, self.app_id, self.opener = login, app_id, opener
        self.pulls, self.review_list, self.runs, self.writes = {}, [], [], []
        self.statuses = []  # commit statuses: {"context", "state", "sha"}
        self.required = []  # required status-check contexts on the base branch
        self.texts = []  # (kind, text) sent to GitHub, kept apart from writes
        self.fail = {}

    def _maybe_fail(self, name):
        if name in self.fail:
            raise self.fail.pop(name)

    def find_pull(self, branch):
        return next((p for p in self.pulls.values() if p["head"]["ref"] == branch), None)

    def push(self, workspace, commit, branch):
        self.writes.append(("push", commit, branch))
        for pull in self.pulls.values():
            if pull["head"]["ref"] == branch:
                pull["head"]["sha"] = commit
        self.pushed = commit

    def open_pull(self, branch, base, title, body):
        self.writes.append(("open", branch, base, body))
        number = len(self.pulls) + 1
        self.pulls[number] = {"number": number, "state": "open", "merged": False, "html_url":
                              "https://github.com/example/repo/pull/" + str(number), "head": {"ref": branch,
                              "sha": getattr(self, "pushed", None)}, "user": {"login": self.opener[0],
                              "type": self.opener[1]}, "base": {"ref": base}}
        return self.pulls[number]

    def pull(self, number):
        pull = dict(self.pulls[number])
        pull.setdefault("mergeable_state", "clean")
        return pull

    def reviews(self, number):
        return list(self.review_list)

    def check_runs(self, commit):
        return [r for r in self.runs if r["head_sha"] == commit]

    def create_check(self, commit, summary, author="antigravity"):
        self._maybe_fail("create_check")
        self.writes.append(("check", commit))
        self.texts.append(("check", summary, author))
        self.runs.append({"id": len(self.runs) + 1, "name": "codex-verification", "app": {"id": self.app_id},
                          "head_sha": commit, "status": "completed", "conclusion": "success"})

    def approve(self, number, commit, body):
        self._maybe_fail("approve")
        self.writes.append(("approve", number, commit))
        self.texts.append(("approve", body))
        self.review_list.append({"user": {"login": self.login, "type": "Bot"}, "state": "APPROVED", "commit_id": commit})

    def merge(self, number, commit, method="squash"):
        self._maybe_fail("merge")
        self.writes.append(("merge", number, commit))
        pull = self.pulls[number]
        if pull["head"]["sha"] != commit:
            raise AssertionError("merge without matching sha")
        pull.update(merged=True, state="closed", merged_by={"login": self.login, "type": "Bot"})


class FakeReader:
    """Read-only merge gate double: confirms what FakeApp recorded."""
    def __init__(self, app):
        self.app = app

    def confirm(self, repo, url, commit, identity):
        pull = self.app.pulls[int(url.rsplit("/", 1)[1])]
        if not pull["merged"] or pull["head"]["sha"] != commit:
            from contract_master.contracts import ContractError
            raise ContractError("not merged")
        return {"accepted_commit": commit, "merged_commit": C, "reviewer": identity["login"],
                "merger": identity["login"], "pr_url": url, "evidence": "Fake read-only gate"}

    def pull_facts(self, repo, number):
        pull = self.app.pulls[number]
        return {"state": pull["state"], "merged": bool(pull["merged"]),
                "merged_by": (pull.get("merged_by") or {}).get("login"), "closed_by": pull.get("closed_by"),
                "head_sha": pull["head"]["sha"], "merge_commit_sha": pull.get("merge_commit_sha"),
                "closed_at": pull.get("closed_at")}

    def required_checks(self, repo, branch):
        return sorted(self.app.required)

    def checks(self, repo, commit):
        from contract_master.github import summarize_checks
        return summarize_checks([r for r in self.app.runs if r["head_sha"] == commit],
                                [s for s in self.app.statuses if s["sha"] == commit])
