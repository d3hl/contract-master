import unittest

from contract_master.contracts import ROOT

PATH = ".claude/skills/cm-completion/SKILL.md"
REQUIRED_TERMS = (
    "author: claude",
    "d3hl-codex",
    "squash",
    "rebase",
    "merged commit",
    "accepted head",
    "CHANGES_REQUESTED",
    "worker_done",
    "outbox",
    "review-confirm",
    "verification-before-completion",
    "docs/policies/workflow.md",
    "merge_receipt",
    "confirm-merge",
    "review-merge",
    "review-merge KEY --live",
    "no human reviewer's latest non-comment review across the PR",
    "<merge-base>..<accepted-head>",
)
FORBIDDEN_TERMS = (
    "Enqueue Done",
    "status enqueue receipt",
)


class CompletionSkillTests(unittest.TestCase):
    def setUp(self):
        self.text = (ROOT / PATH).read_text()

    def test_skill_exists_with_frontmatter_that_says_when_to_use_it(self):
        self.assertTrue(self.text.startswith("---\nname: cm-completion\n"))
        self.assertIn("\ndescription: Use when", self.text.split("\n---\n", 1)[0])
        self.assertLess(len(self.text.splitlines()), 500)

    def test_skill_covers_each_completion_rule(self):
        for term in REQUIRED_TERMS:
            self.assertIn(term, self.text, term)

    def test_skill_does_not_describe_a_separate_done_enqueue(self):
        # complete queues Done itself; there is no separate enqueue step.
        for term in FORBIDDEN_TERMS:
            self.assertNotIn(term, self.text, term)

    def test_skill_avoids_known_inaccuracies(self):
        flat = " ".join(self.text.split())
        self.assertNotIn("stop: run `confirm-merge` first", flat)
        self.assertNotIn("is not `CHANGES_REQUESTED` on that head", flat)


if __name__ == "__main__":
    unittest.main()
