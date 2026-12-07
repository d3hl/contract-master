import unittest
from unittest import mock

from contract_master.github import GitHub
from support import B, C

REPO = "https://github.com/example/repo"
PULL = "repos/example/repo/pulls/12"
ISSUE = "repos/example/repo/issues/12"


def pull_payload(**changes):
    payload = {"number": 12, "state": "closed", "merged": True, "merged_by": {"login": "d3adc3II", "type": "User"},
               "head": {"sha": B}, "merge_commit_sha": C, "closed_at": "2026-12-05T10:00:00Z"}
    payload.update(changes)
    return payload


class PullFactsTests(unittest.TestCase):
    def facts(self, paths):
        requested = []

        def api(path):
            requested.append(path)
            return paths[path]
        with mock.patch.object(GitHub, "api", side_effect=api):
            return GitHub().pull_facts(REPO, 12), requested

    def test_merged_pull_facts(self):
        facts, _ = self.facts({PULL: pull_payload(), ISSUE: {"closed_by": {"login": "d3adc3II"}}})
        self.assertEqual(facts, {"state": "closed", "merged": True, "merged_by": "d3adc3II", "closed_by": "d3adc3II",
                                 "head_sha": B, "merge_commit_sha": C, "closed_at": "2026-12-05T10:00:00Z"})

    def test_closed_unmerged_pull_reads_closed_by(self):
        facts, _ = self.facts({PULL: pull_payload(merged=False, merged_by=None, merge_commit_sha=None),
                               ISSUE: {"closed_by": {"login": "person"}}})
        self.assertIsNone(facts["merged_by"])
        self.assertFalse(facts["merged"])
        self.assertEqual(facts["closed_by"], "person")

    def test_open_pull_skips_issue_read(self):
        facts, requested = self.facts({PULL: pull_payload(state="open", merged=False, merged_by=None, closed_at=None)})
        self.assertIsNone(facts["closed_by"])
        self.assertEqual(requested, [PULL])


if __name__ == "__main__":
    unittest.main()
