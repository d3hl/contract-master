# Cut over the DeepSeek runner from rh1-d3 to alma-worker

Linear: [D3S-160](https://linear.app/d3space/issue/D3S-160) (child of D3S-153). Manual
manager change made by the owner with Claude; merged by Codex review or by hand.

## Goal

DeepSeek workers run on the rebuildable AlmaLinux VM `alma-worker` (pve-orchenv
`worker_host` role) instead of user `d3` on NTNSG-RH1. RH1 stays stopped but intact for
14 days as the rollback.

## Done before this PR (2026-12-06)

- **Pairing.** The VM's Orca server listens on its own `127.0.0.1:6792`. RH3 reaches it
  through the user unit `alma-worker-tunnel` as the forward-only `courier` account, on
  local port 6793 because `rh1-d3` holds 6792. The pairing code names the server's own
  port, so it was rewritten to `ws://127.0.0.1:6793` before `orca environment add
  --name alma-worker`. Pasting the raw code would have paired over rh1-d3's tunnel.
- **Projects.** contract-master, pve-orchenv and subscription-tracker are cloned as
  `worker` (public HTTPS, no credential helper) under `/var/lib/orca-worker/repos` and
  registered with `worktreeBasePath` `/var/lib/orca-worker/worktrees`.
- **OpenRouter key.** OpenCode 2.1.4 reads keys from `opencode.db` (table `credential`),
  not `auth.json`. The owner entered the key with `opencode2 auth login` as `worker`,
  started in `/var/lib/orca-worker`. From `admin`'s home the login fails with
  `UnexpectedStatus: 500`, because `worker` cannot read `/home/admin`.
- **Drain.** Automation paused; no turn lease. Every Orca dispatch settled (51 succeeded,
  1 failed); no manager task implementing or in rework. Of 49 RH1 worktree heads, 46 are
  on GitHub (two as heads of merged d3-corp PRs). The other three (two probes, the
  superseded D3S-149 attempt) were bundled. Backups: RH3
  `~/backups/d3s-160-2026-12-06/` (manager database, `.state` copy, bundles), RH1
  `~/backups/rh1-worker-d3s160-2026-12-06.tgz` (`~/worker`, `~/.orca-serve`).
- **Probe.** Passed on the second run; evidence in
  [runner verification](../operations/runner-verification.md#alma-worker-probe-2026-12-06).
  The first run used OpenCode's default `opencode/big-pickle` because no OpenRouter
  credential was stored yet.

## This PR

1. Test first: `tests/test_guard.py` checks that the coordinator prompt names the
   configured runner's environment, so a runner switch cannot leave the prompt on the old
   host. It fails once the runner moves and passes after the prompt does.
2. `config/deepseek-runner.json`: `environment` `alma-worker`, new evidence.
3. `docs/operations/coordinator-prompt.md`, `orca.md`, `worker-host.md`, `pilot.md`,
   `runner-verification.md`, `HANDOFF.md`: the new host, accounts, paths, context copy to
   `/srv/orca-context` and collection by full SHA as `courier`. `worker-host.md` keeps
   the rh1-d3 setup as the rollback and corrects the stale note that `cm-worker` still
   runs (it was removed on 2026-11-26).
4. Fixtures in `tests/test_guard.py` and `tests/test_workflow.py` keep `rh1-d3`: they are
   deliberate placeholders, not the live route.
5. `python3 -m unittest discover -s tests -v` and `doctor` without blockers.

## After merge

1. Pull `main` in the coordinator checkout; the automation reads the prompt from it.
2. One small task end to end on `alma-worker`, then re-enable automation `c0e63d16-…`.
3. Stop RH1's `d3-worker-orca` and the `rh1-d3-tunnel` unit; keep RH1's files. Record the
   date in HANDOFF; the 14 days start then.
4. Rollback in that window: pause, drain alma-worker, start RH1's service and tunnel,
   revert this PR, probe, resume.
5. After 14 days without rollback and on the owner's word: `orca environment rm
   --environment rh1-d3`, release RH1, revoke RH1's OpenRouter key and the RH3→RH1 SSH
   key, delete `~/backups/cm-worker-home-2026-11-26.tgz` on RH1.
