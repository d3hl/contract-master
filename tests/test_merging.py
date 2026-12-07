import unittest
from unittest import mock

from contract_master.contracts import ContractError
from contract_master.github import GitHub
from support import B, FakeApp, FakeReader

REPO = "https://github.com/example/repo"


def run(id_, name, status="completed", conclusion="success"):
    return {"id": id_, "name": name, "status": status, "conclusion": conclusion, "head_sha": B}


class ChecksReaderTests(unittest.TestCase):
    def read(self, pages, statuses):
        def api(path):
            if "/status?" in path:
                return {"statuses": statuses}
            page = int(path.rsplit("page=", 1)[1])
            return {"check_runs": pages[page - 1] if page <= len(pages) else []}
        with mock.patch.object(GitHub, "api", staticmethod(api)):
            return GitHub().checks(REPO, B)

    def test_reads_every_page_of_check_runs(self):
        first = [run(i, "lint-" + str(i)) for i in range(100)]
        second = [run(200, "tests", conclusion="failure")]
        self.assertEqual(self.read([first, second], []), {"pending": [], "failed": ["tests"]})

    def test_only_the_latest_run_per_name_counts(self):
        runs = [run(1, "tests", conclusion="failure"), run(2, "tests")]
        self.assertEqual(self.read([runs], []), {"pending": [], "failed": []})
        runs = [run(2, "tests", conclusion="failure"), run(1, "tests")]
        self.assertEqual(self.read([runs], []), {"pending": [], "failed": ["tests"]})

    def test_in_progress_run_is_pending(self):
        runs = [run(1, "tests", status="in_progress", conclusion=None)]
        self.assertEqual(self.read([runs], []), {"pending": ["tests"], "failed": []})

    def test_commit_statuses_count(self):
        statuses = [{"context": "ci/legacy", "state": "error"}, {"context": "review", "state": "pending"},
                    {"context": "ok", "state": "success"}]
        self.assertEqual(self.read([[]], statuses), {"pending": ["review"], "failed": ["ci/legacy"]})

    def test_failed_conclusions(self):
        names = ["failure", "cancelled", "timed_out", "action_required", "startup_failure"]
        runs = [run(i, name, conclusion=name) for i, name in enumerate(names)]
        runs += [run(10, "neutral", conclusion="neutral"), run(11, "skipped", conclusion="skipped")]
        self.assertEqual(self.read([runs], []), {"pending": [], "failed": sorted(names)})

    def test_refuses_unregistered_repository_url(self):
        with self.assertRaises(ContractError):
            GitHub().checks("https://example.com/repo", B)


class FakeDoubleTests(unittest.TestCase):
    def test_fake_reader_reads_runs_and_statuses_on_the_commit(self):
        app = FakeApp()
        app.create_check(B, "summary")
        app.runs.append(dict(run(50, "tests", conclusion="failure")))
        app.statuses.append({"context": "legacy", "state": "pending", "sha": B})
        app.statuses.append({"context": "other", "state": "failure", "sha": "c" * 40})
        self.assertEqual(FakeReader(app).checks(REPO, B), {"pending": ["legacy"], "failed": ["tests"]})
        self.assertEqual(app.runs[0]["name"], "codex-verification")

    def test_fake_pull_defaults_to_clean(self):
        app = FakeApp()
        app.pulls[1] = {"number": 1, "head": {"sha": B}}
        self.assertEqual(app.pull(1)["mergeable_state"], "clean")
        app.pulls[1]["mergeable_state"] = "blocked"
        self.assertEqual(app.pull(1)["mergeable_state"], "blocked")


if __name__ == "__main__":
    unittest.main()
