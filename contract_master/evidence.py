"""Independent checkout checks; trusted registry supplies argv, never an issue.

Candidate code runs only in the bwrap sandbox (sandbox.py), each check in a throwaway clone,
after the diff has been read. The verifier's checkout is never touched by candidate code.
"""
import os
import subprocess
import tempfile
from pathlib import Path
from .context import git
from .contracts import ContractError, within
from .sandbox import Sandbox


def _at(workspace, commit, message):
    workspace = Path(workspace).resolve()
    if git(workspace, "rev-parse", "HEAD").decode().strip() != commit or git(workspace, "status", "--porcelain"):
        raise ContractError(message)
    return workspace


# Host git config could add filters (git-lfs smudge reads the candidate's .lfsconfig), hooks or
# credential helpers to the clone; candidate content must not drive host-side programs.
PLAIN_GIT = {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1", "GIT_LFS_SKIP_SMUDGE": "1",
             "GIT_TERMINAL_PROMPT": "0"}


def _plain_git(repo, *args):
    subprocess.run(["git", "-c", "core.hooksPath=" + os.devnull, "-C", str(repo), *args], check=True,
                   capture_output=True, env=dict(os.environ, **PLAIN_GIT))


def clone(workspace, commit, target):
    """A private copy of `commit` with its history and no hard links back to the checkout."""
    _plain_git(target.parent, "init", "--quiet", str(target))
    _plain_git(target, "fetch", "--quiet", "--no-tags", str(workspace), "HEAD")
    _plain_git(target, "checkout", "--quiet", "--detach", commit)
    return target


def isolation_line(isolation, refused, commit):
    hosts = ",".join(isolation["allowed_hosts"]) or "(none)"
    return ("sandbox: " + isolation["mechanism"] + " " + isolation["version"] + "; net: " + isolation["network"]
            + " " + hosts + "; refused: " + (", ".join(refused) or "none") + "; tree: clone " + commit)


def run_checks(workspace, commit, checks, sandbox=None):
    """(isolation, results) for registered checks at `commit`; raises before any check if isolation fails."""
    sandbox = Sandbox() if sandbox is None else sandbox
    isolation = sandbox.probe()
    results, refused_all = [], []
    with sandbox.session() as session:
        for check_id, config in checks.items():
            timeout = config.get("timeout_seconds", 120)
            with tempfile.TemporaryDirectory(prefix="cm-check-") as temp:
                work = clone(workspace, commit, Path(temp) / "work")
                try:
                    run = session.run(config["argv"], work, timeout)
                    passed = run.returncode == 0
                    output = (run.stdout + run.stderr).strip() or "exit=" + str(run.returncode)
                except subprocess.TimeoutExpired:
                    # A hung check is a failed check, not a crash of the verifier.
                    passed, output = False, "timed out after " + str(timeout) + " seconds"
            refused = session.refused()
            refused_all += refused
            results.append({"id": check_id, "commit": commit, "passed": passed,
                            "evidence": isolation_line(isolation, refused, commit) + "\n" + output})
    return dict(isolation, refused=sorted(set(refused_all))), results


def inspect_checkout(workspace, base, output, allowed_scope, checks, sandbox=None):
    workspace = _at(workspace, output, "Checkout HEAD differs from output commit or the checkout is not clean")
    ancestry = subprocess.run(["git", "-C", str(workspace), "merge-base", "--is-ancestor", base, output],
                              capture_output=True, check=False)
    if ancestry.returncode:
        raise ContractError("Output commit does not descend from the task base")
    paths = git(workspace, "diff", "--name-only", "-z", base, output).decode().strip("\x00").split("\x00")
    for name in paths:
        if not name or not within(name, allowed_scope):
            raise ContractError("Actual diff exceeds allowed scope or is empty")
    # Save/read the actual diff as evidence before any candidate code runs; tests alone do not prove acceptance.
    diff = git(workspace, "diff", "--no-ext-diff", base, output).decode()
    isolation, results = run_checks(workspace, output, checks, sandbox)
    _at(workspace, output, "Checks changed HEAD or left uncommitted changes")
    return {"changed_files": paths, "diff": diff, "checks": results, "isolation": isolation}


def commit_checks(workspace, commit, checks, sandbox=None):
    """Registered checks at one commit with no scope diff: the done-phase rerun on the merged commit."""
    workspace = _at(workspace, commit, "Checkout HEAD differs from the commit or the checkout is not clean")
    isolation, results = run_checks(workspace, commit, checks, sandbox)
    return {"commit": commit, "checks": results, "isolation": isolation}
