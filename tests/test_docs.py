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


class AgentInstructionTests(unittest.TestCase):
    def test_agents_md_has_one_hand_written_beads_section(self):
        text = read("AGENTS.md")
        self.assertEqual(text.count("\n## Beads"), 1)
        self.assertNotIn("BEGIN BEADS", text)
        self.assertIn("bd remember", text)
        self.assertIn("--check", text)

    def test_claude_md_keeps_its_role_and_drops_generated_text(self):
        text = read("CLAUDE.md")
        self.assertNotIn("BEGIN BEADS", text)
        self.assertNotIn("_Add your", text)
        self.assertIn("Claude does not implement", text)
        self.assertIn("Never give\nimplementation to a Claude worker or a Claude subagent", text)
        self.assertIn("python3 -m unittest discover -s tests -v", text)

    def test_no_stale_tracker_or_bootstrap_rules(self):
        for path in ("AGENTS.md", "CLAUDE.md"):
            text = read(path)
            for phrase in ("for ALL", "external issue trackers", "during initial implementation"):
                with self.subTest(path=path, phrase=phrase):
                    self.assertNotIn(phrase, text)


if __name__ == "__main__":
    unittest.main()
