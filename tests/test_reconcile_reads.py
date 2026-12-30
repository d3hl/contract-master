"""How one reconcile pass reads Linear issues: several at once, each one once."""
import json
import threading
import time
import unittest
from contract_master.adapters import Intake
from contract_master.contracts import ContractError, ProviderError
from support import WorkflowFixture


class Linear:
    """Fake Orca source over full issues; it records every read and the most reads in flight."""

    def __init__(self, issues):
        self.issues = {full["issue"]["identifier"]: full for full in issues}
        self.reads, self.active, self.most = [], 0, 0
        self.lock = threading.Lock()

    def project_issues(self, project, workspace):
        for identifier, full in self.issues.items():
            yield {"id": full["issue"]["id"], "identifier": identifier}

    def issue(self, identifier, workspace):
        with self.lock:
            self.reads.append(identifier)
            self.active += 1
            self.most = max(self.most, self.active)
        # The first issue answers last of the first four, so listing order is not completion order.
        time.sleep(0.1 if identifier == "TEST-1" else 0.02)
        with self.lock:
            self.active -= 1
        return self.issues[identifier]


class ReconcileReadTests(WorkflowFixture):
    def full(self, number, blocked_by=()):
        block = {key: self.issue[key] for key in ("repo_id", "base_commit", "goal", "allowed_scope",
                                                  "acceptance_criteria", "required_checks")}
        relations = [{"type": "blocks", "direction": "inbound", "relationship": "blockedBy",
                      "relatedIssue": {"id": f"issue-{other}", "identifier": f"TEST-{other}"}} for other in blocked_by]
        return {"issue": {"id": f"issue-{number}", "identifier": f"TEST-{number}", "project": {"id": "project-1"},
                          "state": {"name": "Todo", "type": "unstarted"}, "labels": [],
                          "description": "```contract-master\n" + json.dumps(block) + "\n```",
                          "updatedAt": self.issue["updated_at"]},
                "children": [], "relations": relations, "comments": []}

    def reconcile(self, linear):
        return Intake(self.manager, linear, "workspace").reconcile()

    def test_four_issues_are_read_at_once_and_outcomes_keep_the_listing_order(self):
        linear = Linear([self.full(number) for number in range(1, 13)])
        queued = [outcome["issue"] for outcome in self.reconcile(linear) if outcome["queued"]]
        self.assertEqual(linear.most, 4)
        self.assertEqual(queued, [f"TEST-{number}" for number in range(1, 13)])

    def test_a_dependency_that_is_also_listed_is_read_once(self):
        linear = Linear([self.full(1, blocked_by=[3]), self.full(2, blocked_by=[3]), self.full(3)])
        outcomes = self.reconcile(linear)
        self.assertEqual(sorted(linear.reads), ["TEST-1", "TEST-2", "TEST-3"])
        self.assertEqual([outcome["issue"] for outcome in outcomes if outcome["queued"]], ["TEST-3"])
        self.assertEqual(outcomes[0]["reason"], "Blocked dependencies: issue-3")

    def test_a_failed_read_is_tried_again_for_a_dependent_issue(self):
        class FailsOnce(Linear):
            def issue(self, identifier, workspace):
                full = super().issue(identifier, workspace)
                if identifier == "TEST-1" and self.reads.count("TEST-1") == 1:
                    raise ProviderError("Orca CLI did not complete: TimeoutExpired")
                return full

        outcomes = self.reconcile(FailsOnce([self.full(1), self.full(2, blocked_by=[1])]))
        self.assertTrue(outcomes[0]["retry"])
        self.assertEqual(outcomes[1]["reason"], "Blocked dependencies: issue-1")

    def test_a_pass_that_lost_its_lease_stops_reading(self):
        def refuse(db):
            raise ContractError("Turn lease is not live")

        linear = Linear([self.full(number) for number in range(1, 61)])
        self.manager.store.authorize = refuse
        with self.assertRaisesRegex(ContractError, "Turn lease is not live"):
            self.reconcile(linear)
        stopped = len(linear.reads)
        self.assertLess(stopped, 60)
        time.sleep(0.1)
        self.assertEqual(len(linear.reads), stopped)

    def test_a_failed_listing_stops_the_pass(self):
        class NoListing(Linear):
            def project_issues(self, project, workspace):
                raise ProviderError("Partial project listing; reconciliation must retry")

        with self.assertRaisesRegex(ProviderError, "Partial project listing"):
            self.reconcile(NoListing([self.full(1)]))


if __name__ == "__main__":
    unittest.main()
