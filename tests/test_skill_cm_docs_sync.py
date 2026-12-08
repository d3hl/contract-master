import unittest

from contract_master.contracts import ROOT

PATH = ".claude/skills/cm-docs-sync/SKILL.md"
REQUIRED_TERMS = (
    "docs/policies/context-and-security.md",
    "Context7",
    "lockfiles",
    "version-specific",
    "queried doc version",
    "limitations",
    "version compatibility",
    "excerpts",
    "confidential",
    "untrusted",
    "cm-plan-contract",
    "documentation_entrypoints",
    "required_context",
    "read_documents",
    "dependency_versions",
    "docs/knowledge",
    "config/registry.json",
    "governance",
    "human-merged",
)


class DocsSyncSkillTests(unittest.TestCase):
    def setUp(self):
        self.text = (ROOT / PATH).read_text()
        self.flat = " ".join(self.text.split())

    def test_skill_exists_with_frontmatter_that_says_when_to_use_it(self):
        self.assertTrue(self.text.startswith("---\nname: cm-docs-sync\n"))
        self.assertIn("\ndescription: Use when", self.text.split("\n---\n", 1)[0])
        self.assertLess(len(self.text.splitlines()), 500)

    def test_skill_covers_each_documentation_rule(self):
        for term in REQUIRED_TERMS:
            self.assertIn(term, self.flat, term)

    def test_skill_leaves_the_plan_format_to_cm_plan_contract(self):
        # cm-plan-contract owns the plan format; it may merge after this skill.
        for term in ("```json", "`library_id`", "plan.schema.json", "latest_handoff_read",
                     "equal to the registry", "Plan must explicitly load",
                     "documentation for installed dependency version is required"):
            self.assertNotIn(term, self.flat, term)

    def test_skill_states_each_settled_ruling(self):
        for term in (
            "ntnsg-rh3", "alma-worker", "the lower compatible version", "is not drift",
            "lockfile or manifest drift", "Context7 unindexed", "Context7 unavailable: <reason>",
            "Retry once in the same turn", "Never fabricate", "official `https://` docs",
            "`documentation_sources[].notes`", "on every plan", "outside the turns",
            "no recurring job", "calls, configures or upgrades a third-party library",
        ):
            self.assertIn(term, self.flat, term)

    def test_skill_never_lets_claude_bypass_review_for_registry_fields(self):
        self.assertIn("Never edit `config/registry.json` to make a plan pass", self.flat)


if __name__ == "__main__":
    unittest.main()
