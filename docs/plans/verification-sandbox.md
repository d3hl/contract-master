# Verification sandbox (D3S-154)

Manual manager change made by the owner with Claude (2026-12-12). It changes how the
manager runs candidate code, so it follows the governance rules: Antigravity review
with the Codex App merge, or a human merge.

## Why

`inspect_checkout` (`contract_master/evidence.py`) runs every registered check with
`subprocess.run(argv, cwd=checkout)`. That means the full coordinator environment, the
real network and the real verification checkout. The argv is trusted, but it runs
tests, builds and package installs from the candidate commit, so a malicious test can
reach anything the coordinator account can reach: 1Password and agent sockets, the
manager database, GitHub App keys read through `op`, Orca, and the LAN. Both
`inspect-checkout` (tasks) and `review-inspect` (governance PRs) call this one
function, and the done-phase rerun on the merged commit uses the same commands
(`cm-completion` step 6).

## Decisions (owner, 2026-12-12)

| Question | Decision |
|---|---|
| Mechanism | Rootless `bwrap` on the coordinator host, one sandbox per check, using host toolchains (`python3.12`, `node`/`npm`, `ansible`). Rejected: rootless podman (an image to keep in step with every repo's toolchain) and a dedicated VM (a new moving part every turn) |
| Network | No direct network. A manager-run HTTPS `CONNECT` proxy admits only package registry hosts on port 443. Rejected: `pasta` without LAN (any public host can be reached, so data can be sent out) and offline only (breaks the current npm and pip checks) |
| Checkout | Each check runs in a throwaway clone of the exact commit. Candidate code never touches the verifier's checkout, so planted ignored files can't mislead Antigravity or Codex. Rejected: bind-mounting the real checkout |
| Rollout | All repositories at once, with no opt-out and no environment override. If the sandbox can't be set up, `inspect_checkout` raises before any check runs |

## Design

### Flow in `inspect_checkout`

1. Keep today's checks on the real checkout: HEAD equals the output commit, the tree
   is clean, the base is an ancestor, the diff is within scope. Then read the diff.
   Candidate code has not run at this point.
2. `sandbox.probe()`: run `bwrap … /usr/bin/true` with the same arguments as a real
   check. A missing `bwrap`, a non-zero exit or a timeout raises
   `ContractError("Check sandbox unavailable: …")`. No check runs and nothing falls back.
3. Start the allowlist proxy (below) for the life of the command.
4. For each check: `git init <tmp>/work`, `git fetch <checkout> HEAD` and
   `git checkout --detach <output>`, with host git config, hooks and LFS smudge turned
   off (`GIT_CONFIG_GLOBAL=/dev/null`, `GIT_CONFIG_NOSYSTEM=1`, `core.hooksPath=/dev/null`),
   so candidate content such as `.lfsconfig` or `.gitattributes` filters can't drive
   host programs. Run the check argv in the sandbox with `/work` as its working
   directory and the same timeout as today, then delete `<tmp>`. A fresh clone per check
   stops checks from affecting each other. The clone keeps `.git` because the
   contract-master unit tests read Git history (`bundle`). A fetch copies objects, so
   writes to the clone never reach the real checkout.
5. Stop the proxy. Re-check that the real checkout's HEAD and status have not changed
   (defence in depth).

### Sandbox (`contract_master/sandbox.py`)

A fixed argv built in code. No registry or issue field changes it.

- `bwrap --unshare-all --die-with-parent --new-session --cap-drop ALL`: its own
  user, PID, IPC, UTS, cgroup and network namespaces. In the network namespace only
  loopback exists.
- Read-only: `/usr`, the `/bin`, `/sbin`, `/lib` and `/lib64` symlinks, and an
  allowlist of `/etc` entries (`alternatives`, `pki`, `ssl`, `crypto-policies`,
  `passwd`, `group`, `nsswitch.conf`, `localtime`, `ld.so.cache`). The tests fix the
  exact list.
- Fresh: `--proc /proc`, `--dev /dev`, `--tmpfs /tmp`, `--tmpfs /home/sandbox`.
- Read-write: only the throwaway clone at `/work`. Read-only: the relay script and the
  proxy socket directory at `/run/cm`.
- `--clearenv`, then only `PATH=/usr/bin`, `HOME=/home/sandbox`, `TMPDIR=/tmp`,
  `LANG=C.UTF-8`, `CI=1`, `HTTPS_PROXY`/`https_proxy`/`HTTP_PROXY`/`http_proxy`
  set to `http://127.0.0.1:3128`, and `NO_PROXY=localhost,127.0.0.1,::1` (loopback is
  the sandbox's own namespace; pve-orchenv's `test_rebuild_gate.py` serves HTTP there). No `SSH_AUTH_SOCK`, D-Bus, `OP_*`,
  `GH_*` or Orca variables reach the check.
- Nothing from `$HOME`, the manager database, `config/`, the Orca runtime or
  `/run/user` is mounted.

### Allowlist proxy (`contract_master/egress.py`)

- It runs inside the `inspect-checkout` or `review-inspect` process, on a thread
  bound to a Unix socket in a private `0700` temp directory. It exists only while the
  command runs, so there is no daemon.
- It accepts `CONNECT host:443` only, where host is exactly one of `registry.npmjs.org`,
  `pypi.org`, `files.pythonhosted.org` or `galaxy.ansible.com`, a constant in code. IP
  literals, other ports, plain HTTP requests and other hosts get `403`.
- It resolves the name itself and refuses any address that is not
  `ipaddress.ip_address(a).is_global`, so DNS can't point it at the LAN, loopback or
  link-local addresses. It connects to the address it checked, not to the name a second
  time.
- It logs each allowed or refused `host:port` and returns the log to the evidence.
- Inside the sandbox, `contract_master/sandbox_relay.py` (run as `python3 -I`) listens
  on `127.0.0.1:3128` and forwards each connection to `/run/cm/proxy.sock`, then runs
  the check argv as a child and exits with its code. Candidate code could reach the
  socket directly, but that gives it nothing more: the host proxy enforces the
  allowlist.

### Evidence

There is no contract change. `verification-result` check items stay
`id/commit/passed/evidence` (`additionalProperties: false`). Every check's `evidence`
begins with one line that records the isolation actually in force:

`sandbox: bwrap 0.10.0; net: proxy registry.npmjs.org,pypi.org,…; refused: <hosts or none>; tree: clone <output>`

`inspect_checkout` also returns a top-level `isolation` object (mechanism, bwrap
version, proxy allowlist, refused hosts) so the coordinator can put it in HANDOFF.

### Docs and skill

- `docs/operations/orca.md` (verification step 2): remove "Candidate code runs
  unsandboxed … until D3S-154 is fixed". Say the checks run sandboxed, that they fail
  closed, and that a "Check sandbox unavailable" error escalates; it is never routed
  around.
- New read-only command `run-checks TARGET WORKSPACE COMMIT` (TARGET is a task ID or a
  `repo#N` governance key): the sandboxed checks at one commit with no scope diff.
  `inspect-checkout` can't be used on the merged commit, because base..merged includes
  other merged work and fails the scope check.
- `.claude/skills/cm-completion/SKILL.md` step 6: the done-phase rerun uses
  `run-checks` on the merged commit, never the raw argv.
- `docs/knowledge/`: one note on the bwrap and proxy layout and how to debug a refused
  host.

## Steps (test first)

1. `tests/test_sandbox.py`: the argv builder produces the exact flags, mounts and
   environment above. No host path outside `/usr`, the `/etc` allowlist, the clone and
   `/run/cm` appears, and no inherited variable survives (fake `os.environ` with
   `SSH_AUTH_SOCK`, `OP_SESSION_x`, `GH_TOKEN`).
2. `tests/test_sandbox.py`: `probe()` raises `ContractError` when `bwrap` is missing
   or exits non-zero (injected runner).
3. `tests/test_egress.py`: the proxy allows an allowlisted host; refuses other hosts,
   other ports, IP literals, plain `GET` and a name that resolves to `10.x`, `127.x`,
   `169.254.x` or `::1` (injected resolver); and logs each decision.
4. `tests/test_evidence.py`: `inspect_checkout` reads the diff before any runner call;
   runs each check in its own clone at the output commit; never passes the real
   checkout as the working directory; adds the isolation line to each check's
   evidence; and raises before the first check when the probe fails.
5. `tests/test_sandbox.py` `RealSandboxTests`, skipped when rootless `bwrap` can't run
   (CI): a real sandboxed check can't see the host home, `.state/` or `/run/user`;
   can't connect to `127.0.0.1` on the host or to a LAN address; sees no
   `SSH_AUTH_SOCK`; can't write outside the clone and temp; a timeout kills its
   background children; and the proxy refuses other hosts and tunnels allowlisted ones.
6. Implement `sandbox.py`, `egress.py`, `sandbox_relay.py` and the `evidence.py`
   changes until 1–5 pass. Then run `python3 -m unittest discover -s tests -v`.
7. Update the docs and skill text above. Update `tests/test_skill_cm_completion.py`
   if it pins the step 6 wording.
8. Supervised proof on the coordinator host before the PR leaves draft: run
   `inspect-checkout` against one recent commit of each registered repository
   (contract-master `unit`, cf-mcp-gw `tests`, subscription-tracker `test`,
   pve-orchenv `test` and `lint`). All must pass as they do unsandboxed, and the
   evidence must list only allowlisted hosts. If `ansible-lint` or Galaxy needs a
   download host outside the list, stop and ask the owner before adding it.

## Out of scope

- The verifier CLIs (`agy --sandbox`, `codex exec --sandbox read-only`) keep their own
  sandboxes. They read the untouched checkout and don't run candidate code through
  the manager.
- DeepSeek's worker workspace isolation (the runner's job).
- Per-repository allowlists. Add a registry field only if a repository needs a host
  outside the constant list.

## Proof (2026-12-12, coordinator host)

`commit_checks` on each repository's `origin/main` with the real sandbox (bwrap 0.10.0,
RHEL 10, SELinux enforcing):

| Repository | Commit | Checks | Result | Refused hosts |
|---|---|---|---|---|
| d3hl/contract-master | `a530cd8` | unit | pass (441 tests) | none |
| d3-corp/cf-mcp-gw | `dcd2c64` | typecheck, docs, secrets, tests | 4 pass | none |
| d3-corp/action1-dashboard | `c12fce7` | test | pass | none |
| d3-corp/corp-integrated-dashboard | `3b2d967` | typecheck, build | 2 pass | none |
| d3hl/pve-orchenv | `9f4e559` | test, lint | pass (1456 tests), pass | `api.github.com:443` (ansible-lint version check; lint still passes) |
| d3hl/subscription-tracker | `40877f5` | test, typecheck | 2 pass | none |

The first run had one pve-orchenv `test` failure: `test_rebuild_gate.py` serves HTTP on
`127.0.0.1` inside the sandbox, and an empty `NO_PROXY` sent that request to the proxy.
`NO_PROXY` now covers loopback, and the rerun passes 1456 of 1456. That test also
failed under Antigravity's sandbox (runner-verification). Galaxy needed no download host
outside the list.
