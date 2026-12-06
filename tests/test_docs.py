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


class HandoffDocsTests(unittest.TestCase):
    def test_handoff_is_short_current_state(self):
        text = read("docs/operations/HANDOFF.md")
        self.assertLessEqual(len(text.splitlines()), 40)
        self.assertNotIn("pilot gate 8", text)
        self.assertNotIn("Codex confirms", text)
        self.assertIn("history.md", text)

    def test_history_keeps_the_old_log_and_pilot_evidence(self):
        text = read("docs/operations/history.md")
        for phrase in ("Gate 8 **passed**", "RH1 stopped 2026-12-06", "Live test passed 2026-10-29",
                       "Rechecked 2026-11-26 on Orca 1.4.274"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)

    def test_history_is_not_startup_reading(self):
        self.assertNotIn("history.md", read("AGENTS.md"))
        self.assertNotIn("history.md", read("config/registry.json"))

    def test_coordinator_prompt_forbids_the_local_turn_log(self):
        prompt = read("docs/operations/coordinator-prompt.md")
        self.assertIn("Do not write `.state/coordinator-turn-HANDOFF.md`", prompt)


if __name__ == "__main__":
    unittest.main()
