# Add an instabox worker box as a second DeepSeek runner

Manual manager change made by the owner with Claude (grilling session 2026-12-12);
merged by Antigravity review with the Codex App merge, or by hand. Decision record:
[ADR 0001](../adr/0001-instabox-worker-box.md). Terms: [GLOSSARY](../../GLOSSARY.md).

## Goal

DeepSeek work for a registered repository can run on an instabox **worker box**, a
second **runner** next to `alma-worker`. `alma-worker` stays primary and stays the
rollback. The pilot moves `subscription-tracker` only.

## Settled design

1. **Shape.** One long-lived worker box runs `orca serve` as an unprivileged user and
   is paired with the coordinator on rh3 as saved environment `instabox-worker`, like
   `alma-worker`. Runner kind, guard rule and dispatch (`worker-start --on
   instabox-worker`) are unchanged; the runner is a second (environment, agent) pair.
   (A box per task was chosen first and dropped: Orca 1.4.304 can't provision a recipe
   workspace from the CLI. See the ADR and the step 0 findings below.)
2. **Separate org.** The box lives in an instabox org of its own that holds no
   Secrets and no Vault items. rh3's instabox API key belongs to that org only, so it
   cannot attach the owner's `GH_TOKEN`. The create still passes `--secrets none
   --no-vault`.
3. **Coordinator key.** Scopes `machines:read machines:write machines:delete
   images:read`, with an expiry, held in 1Password and passed as `INSTABOX_API_KEY`;
   no `instabox login` on rh3. Residual risk (a compromised coordinator can wake,
   reach, delete or re-create the worker box) goes into
   `docs/policies/context-and-security.md`.
4. **Credentials on the box.** No GitHub credential, no instabox Secret. The capped
   OpenCode Go key and the pinned config (`opencode-go/deepseek-v4.1-flash`) are baked
   into the worker snapshot. Target repositories carry no `.opencode/` config.
5. **In-host isolation.** As on `alma-worker`: `orca serve` and every worker run as
   user `worker` with no sudo, no login shell, no Docker socket and `NoNewPrivileges`;
   system paths are read-only to it; outbound traffic to private networks is blocked
   (instabox `--allow-cidr`/`--block-outbound` at create, plus the guest firewall if
   needed). The probe uses `alma-worker`'s bar.
6. **Idle pause and wake.** The box pauses after 15 minutes idle
   (`--auto-suspend 15m`). Before any step that needs the box (dispatch, worker
   reads, result fetch, context copy) the coordinator runs `instabox wake <box>`, starts
   rh3's tunnel unit and waits for the pairing to answer. On resume, `orca serve`
   restarts from its unit. Once the result is fetched and no dispatch is active, the
   coordinator stops the tunnel so the box can pause again.
7. **Pairing path.** rh3 reaches `orca serve` through a user unit
   `instabox-worker-tunnel` that forwards a local port over the box's SSH
   (`ssh.instabox.sh:2222`, box certificate issued with the scoped key). It runs only on
   demand, never enabled and never restarted by systemd (`Restart=no`): requesting the
   certificate wakes a paused box, so a self-restarting tunnel would keep the box awake
   (Codex review of PR #157, checked against instabox's auto-pause docs). No port is
   published.
8. **Results and context.** As on `alma-worker`: pinned context is copied in
   read-only for `worker` and checked by digest; the output commit is fetched by its
   full SHA over SSH; `open-pr` (d3hl-orca) pushes as today. The box never pushes.
9. **Size and concurrency.** 4 vCPU / 8 GB; at most 2 workers at once on the box.
10. **Re-create on demand.** No scheduled rebuild. A person re-creates the box from the
    worker snapshot when needed (failed probe check, suspicion, snapshot refresh),
    after draining it: no active Dispatch, every output commit fetched. Re-creating
    means re-pairing, documented as a runbook.
11. **Activation.** The runner config is committed with `enabled: false` and enabled
    only after a supervised probe, recorded in
    `docs/operations/runner-verification.md`.
12. **Pilot.** After activation `subscription-tracker`'s `runner_config` points at
    the instabox runner; every other repository, contract-master included, stays on
    `config/deepseek-runner.json`.

## Step 0 findings (2026-12-12, Orca 1.4.304, instabox CLI on rh3)

- **No CLI recipe provisioning.** The composer reads `environmentRecipes` from the
  worked repository's primary checkout, and only the desktop "Run on" picker
  provisions a recipe workspace; `orca worktree create` has no recipe option and SSH
  targets can only be added from the desktop app. This is why the box-per-task design
  was dropped. The existing human `instabox` recipe in `orca.yaml` is unaffected.
- **Secret attachment.** `instabox create --secrets …` and `instabox secrets select`
  attach org Secrets, and a create without `--no-vault` delivers legacy Vault items; a
  `machines:write` key can do both. Hence the separate org (design point 2).
- **Auto-pause.** `instabox create --auto-suspend 15m` (paid plans 5m–30m);
  `instabox wake <box>` resumes a box that paused itself and waits up to 45 s.
- **Network.** `instabox create --block-outbound | --allow-domain D … --allow-cidr C …`
  gives an egress allowlist; actual reachability is left to the probe.
- **Fetch path.** Not checked (needs a live box); left to the probe.

## Steps (test first, `python3 -m unittest discover -s tests -v` after each)

1. **Runner config.** Add `config/instabox-runner.json` (`id` `deepseek-instabox`,
   `environment` `instabox-worker`, `agent` `opencode2`, `enabled: false`, evidence
   "not probed"). Tests: `tests/test_guard.py`, the instabox pair is refused while
   disabled and allowed when a test registry enables it, with alma-worker unchanged;
   `tests/test_readiness.py`, a repository pointing at the disabled runner reports the
   "verify and enable" blocker.
2. **Wake before use.** Test in `tests/test_adapters.py` first: for a runner whose
   config names `instabox_box`, `worker_command` also returns `wake_argv`
   (`["instabox", "wake", <box>]`) to run before the start, `connect_argv`
   (`systemctl --user restart instabox-worker-tunnel`) to run after it, and
   `release_argv` (`systemctl --user stop instabox-worker-tunnel`) once no dispatch is
   active; runners without it return none. Then add the optional `instabox_box` field to
   `contracts/v1/runner.schema.json` (`tests/test_schemas.py`, `docs/contracts/v1.md`)
   and to `adapters.worker_command`. The adapter still never launches a process.
3. **Box scripts.** Done: `create.sh`, `tunnel.sh` and the
   `instabox-worker-tunnel.service` unit, with the `create.sh` tests. **Open:** the
   worker snapshot can't be built from `orca-cm-base`, because that snapshot lives in the
   owner's org and carries a GitHub credential helper; it has to be built from a
   template in the worker org. How it gets the Orca server, user `worker`, the
   `orca-worker` unit and the firewall: **decided 2026-12-12, pve-orchenv's
   `worker_host` role run over the build box's SSH**, checked with its
   `verify_worker.yml`, so `alma-worker` and the worker box share one source of truth.
   First, read-only: whether an instabox sandbox runs systemd and nftables at all; if
   not, stop for the owner. The role change belongs to pve-orchenv, not this repository. Originally planned:
   `snapshot.sh` (from `orca-cm-base`:
   user `worker`, `orca-worker` systemd unit for `orca serve`, pinned OpenCode config
   and capped key owned so `worker` can read but not change the config, no git
   credential helper, no sudo for `worker`; saves `orca-cmw-base`), `create.sh`
   (`instabox create --org <worker org> --snapshot orca-cmw-base --vcpus 4 --mem-mib
   8192 --auto-suspend 15m --secrets none --no-vault` plus the egress allowlist), and
   the `instabox-worker-tunnel` user unit for rh3. Tests in `tests/test_instabox.py`:
   `create.sh` always passes `--secrets none --no-vault` and an `--org`, and never
   `--secrets all` or a Secret name.
4. **Docs.** `docs/operations/worker-host.md` (a worker box section: accounts,
   layout, wake, tunnel, context transfer, result fetch, re-create runbook),
   `docs/operations/orca.md` (wake before dispatch, reads and fetch),
   `docs/policies/context-and-security.md` (scoped key and separate org),
   `docs/onboarding/repositories.md` (choosing a runner per repository).
   `tests/test_docs.py` link checks.
5. **Build and pair (owner present).** Create the worker org and scoped key, build
   the snapshot, create the box, install the tunnel unit (not enabled), pair it with `orca
   environment add --name instabox-worker`, and register `subscription-tracker` on it
   (`orca repo add --environment instabox-worker …`, `orca project setup-update …`).
6. **Probe (supervised).** One probe task on `subscription-tracker` with the runner
   enabled only in a local, uncommitted copy. Record in `runner-verification.md`:
   OpenCode session provider and model; as `worker`, NoNewPrivs 1, sudo refused,
   `/etc` read-only, no Docker socket, no `~/.ssh` or `~/.config/gh`, no Secret
   (environment, `/run/instabox/secrets`, git credential); private networks and rh3
   blocked, public HTTPS open; pinned context matches its digest and is read-only;
   output commit fetched by full SHA; the box resumes from an idle pause through `wake`
   with the pairing restored; a worker run longer than 15 minutes is not paused
   mid-run; with the tunnel stopped after the result fetch, the box is still paused
   20 minutes later and nothing but the coordinator's wake resumes it.
7. **Activate.** Separate PR after the probe: `enabled: true`, probe evidence in the
   runner config, `subscription-tracker` `runner_config` →
   `config/instabox-runner.json` and `implementation_runner` → `deepseek-instabox`
   (readiness requires both to match). The pilot gates in `docs/operations/pilot.md` apply.

## Rollback

Follow the [worker host removal procedure](../operations/worker-host.md#instabox-worker-box-second-runner-not-enabled)
to pause dispatch, wait for active dispatches to finish and bring every task still
queued with `deepseek-instabox` to an end (its stored policy cannot dispatch to
`deepseek-portable`). Restore
`subscription-tracker`'s `runner_config` to `config/deepseek-runner.json` and its
`implementation_runner` to `deepseek-portable` to return dispatch to `alma-worker`.
Set the instabox runner `enabled: false`. Fetch all outstanding output commits before
removing the pairing and tunnel, deleting the box and revoking the instabox API key.

## Out of scope

A box per task (revisit when Orca can provision a recipe workspace from the CLI),
moving other repositories, retiring `alma-worker`, a proxy-swapped provider key,
scheduled rebuilds.
