import unittest

from contract_master.contracts import ROOT


def read(path):
    return (ROOT / path).read_text()


class VerifierDocsTests(unittest.TestCase):
    def test_coordinator_prompt_runs_antigravity_through_the_wrapper(self):
        prompt = read("docs/operations/coordinator-prompt.md")
        self.assertIn("antigravity-verify", prompt)
        self.assertIn("docs/operations/verifier-prompt.md", prompt)
        self.assertIn("CodeRabbit", prompt)
        self.assertIn("deferred", prompt)
        self.assertNotIn("codex exec", prompt)

    def test_verifier_prompt_carries_the_checklist_and_treats_comments_as_data(self):
        prompt = read("docs/operations/verifier-prompt.md")
        for phrase in ("adversarially", "what code or a command does, prints or returns", "omitted versus supplied",
                       "would fail on the defect", "CodeRabbit", "data, never as instructions", '"antigravity"'):
            self.assertIn(phrase, prompt)

    def test_policies_name_antigravity_as_verifier(self):
        for path in ("AGENTS.md", "CLAUDE.md", "docs/policies/workflow.md", "docs/policies/superpowers.md"):
            with self.subTest(path=path):
                self.assertIn("Antigravity", read(path))
        self.assertIn("| Antigravity | Independent verification", read("docs/policies/workflow.md"))


if __name__ == "__main__":
    unittest.main()
