"""Read-only GitHub merge gate. No review, merge or write operations exist here."""
import json
import re
import subprocess
from .contracts import ContractError, ProviderError

MAX_PAGES = 100


def latest_reviews(reviews):
    """Latest decision per reviewer; later dismissals/changes-requested replace earlier ones."""
    latest = {}
    for review in reviews:
        if review["state"] != "COMMENTED":
            latest[(review["user"]["login"], review["user"]["type"])] = review
    return latest


def approved_by(latest, identity, commit):
    review = latest.get((identity["login"], identity["type"]))
    return bool(review) and review["state"] == "APPROVED" and review["commit_id"] == commit


def human_veto(latest):
    return any(r["user"]["type"] == "User" and r["state"] == "CHANGES_REQUESTED" for r in latest.values())


FAILED_CONCLUSIONS = ("failure", "cancelled", "timed_out", "action_required", "startup_failure")
FAILED_STATES = ("failure", "error")


def _repo(repository_url):
    repo = re.fullmatch(r"https://github.com/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?)(?:\.git)?", repository_url)
    if not repo:
        raise ContractError("Only registered GitHub repositories supported by this adapter")
    return repo[1]


def summarize_checks(runs, statuses):
    """Pending and failed names: latest check run per name, latest commit status per context."""
    latest = {}
    for run in runs:
        if run["name"] not in latest or run["id"] > latest[run["name"]]["id"]:
            latest[run["name"]] = run
    pending = [name for name, run in latest.items() if run["status"] != "completed"]
    failed = [name for name, run in latest.items()
              if run["status"] == "completed" and run["conclusion"] in FAILED_CONCLUSIONS]
    pending += [s["context"] for s in statuses if s["state"] == "pending"]
    failed += [s["context"] for s in statuses if s["state"] in FAILED_STATES]
    return {"pending": sorted(pending), "failed": sorted(failed)}


class GitHub:
    @staticmethod
    def api(path):
        try:
            run = subprocess.run(["gh", "api", path], capture_output=True, text=True,
                                 timeout=45, check=False)
        except subprocess.TimeoutExpired:
            raise ProviderError("GitHub read timed out; preserve review state") from None
        if run.returncode:
            raise ProviderError("GitHub read failed; preserve review state")
        try:
            return json.loads(run.stdout)
        except ValueError:
            raise ProviderError("GitHub read returned invalid JSON; preserve review state") from None

    def checks(self, repository_url, commit):
        """Every check run and commit status on the exact commit, read-only."""
        endpoint = "repos/" + _repo(repository_url) + "/commits/" + commit
        runs, page = [], 1
        while True:
            if page > MAX_PAGES:
                raise ProviderError("GitHub check-runs list has more than " + str(MAX_PAGES) + " pages")
            value = self.api(endpoint + "/check-runs?per_page=100&page=" + str(page))
            if not isinstance(value, dict) or not isinstance(value.get("check_runs"), list):
                raise ProviderError("GitHub check-runs response is not a list")
            batch = value["check_runs"]
            runs.extend(batch)
            if len(batch) < 100:
                break
            page += 1
        statuses = self.api(endpoint + "/status?per_page=100")["statuses"]
        return summarize_checks(runs, statuses)

    def required_checks(self, repository_url, branch):
        """Required status-check contexts of a branch: rulesets plus classic branch protection."""
        repo = "repos/" + _repo(repository_url)
        contexts = set()
        for rule in self.api(repo + "/rules/branches/" + branch):
            if rule.get("type") == "required_status_checks":
                contexts.update(c["context"] for c in rule["parameters"]["required_status_checks"])
        protection = self.api(repo + "/branches/" + branch).get("protection") or {}
        contexts.update((protection.get("required_status_checks") or {}).get("contexts") or [])
        return sorted(contexts)

    def pull_facts(self, repository_url, number):
        """What GitHub says about one PR: state, merger, closer and head, read-only."""
        repo = _repo(repository_url)
        pull = self.api("repos/" + repo + "/pulls/" + str(number))
        closed_by = None
        if pull["state"] == "closed":
            issue = self.api("repos/" + repo + "/issues/" + str(number))
            closed_by = (issue.get("closed_by") or {}).get("login")
        return {"state": pull["state"], "merged": bool(pull.get("merged")),
                "merged_by": (pull.get("merged_by") or {}).get("login"), "closed_by": closed_by,
                "head_sha": pull["head"]["sha"], "merge_commit_sha": pull.get("merge_commit_sha"),
                "closed_at": pull.get("closed_at")}

    def confirm(self, repository_url, pr_url, accepted_commit, merge_identity):
        """Confirm the Codex App approved and merged the exact accepted head; a human may still veto."""
        if not merge_identity or not merge_identity.get("login") or not merge_identity.get("type"):
            raise ContractError("Codex merge identity is not configured for this repository")
        repo = re.fullmatch(r"https://github.com/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?)(?:\.git)?", repository_url)
        if not repo:
            raise ContractError("Only registered GitHub repositories supported by this adapter")
        pr = re.fullmatch(r"https://github.com/" + re.escape(repo[1]) + r"/pull/([1-9][0-9]*)", pr_url)
        if not pr:
            raise ContractError("PR must belong to registered repository")
        endpoint = "repos/" + repo[1] + "/pulls/" + pr[1]
        value = self.api(endpoint)
        # merged_by can be null; `or {}` keeps that a clean refusal rather than a crash.
        merger = value.get("merged_by") or {}
        codex_merge = (merger.get("login"), merger.get("type")) == (merge_identity["login"], merge_identity["type"])
        if not value.get("merged") or value["head"]["sha"] != accepted_commit or not codex_merge:
            raise ContractError("Codex merge of current accepted head is not confirmed")
        reviews, page = [], 1
        while True:
            batch = self.api(endpoint + "/reviews?per_page=100&page=" + str(page))
            reviews.extend(batch)
            if len(batch) < 100:
                break
            page += 1
        latest = latest_reviews(reviews)
        if not approved_by(latest, merge_identity, accepted_commit):
            raise ContractError("No current Codex approval on accepted head")
        if human_veto(latest):
            raise ContractError("A human requested changes; escalate instead of completing")
        return {"accepted_commit": accepted_commit, "merged_commit": value["merge_commit_sha"],
                "reviewer": merge_identity["login"], "merger": merger["login"], "pr_url": pr_url,
                "evidence": "GitHub REST " + endpoint + ": merged; Codex merger; latest Codex approval on exact head;"
                            " no human change request"}
