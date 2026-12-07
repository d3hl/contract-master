# Replace Codex with Antigravity as the independent verifier

Manual manager change made by the owner with Claude (2026-12-06). Merged by hand.

## Why

The owner is cancelling the Codex subscription. Codex's role must keep working without
it: independent verification of every task and governance PR, review on the exact
head, and the merge. The gates must not get weaker.

## What Codex does today, and what replaces it

| Job | Today | After |
|---|---|---|
| Verify: rerun registered checks at the exact commit in a clean checkout, judge each acceptance criterion, read the actual diff | `codex exec` run by the coordinator | **Antigravity** judges in print mode (`antigravity-verify`, same JSON contract); the manager runs the checks (`inspect-checkout` / `review-inspect`) |
| Approve the exact head, post `codex-verification`, merge with that `sha` | GitHub App `d3hl-codex` through `codex-merge` / `review-merge` | **Unchanged.** The App is the owner's own GitHub App (key in 1Password); it does not depend on the Codex subscription |
| Review comments | none | **CodeRabbit** (already installed, reviews every PR) becomes an input the verifier must address; it is not a gate |

Antigravity (`agy` 1.5.25 on ntnsg-rh3, Google models) stays independent of Claude
(plans, decides completion) and DeepSeek (implements). Probe 2026-12-06: logged in,
`--output-format json --json-schema …` returned a valid `structured_output` in 6 s.
Quirk: the prompt must be attached as `--print='…'`; a following flag is otherwise
taken as the prompt.

## Approaches considered

- **A. Antigravity takes Codex's verifier role (chosen by the owner).** Smallest change;
  every gate (exact-head checks, per-criterion evidence, App approval and merge,
  Claude's final confirmation) stays.
- B. CodeRabbit as the sole reviewer. Rejected: it runs no registered checks, gives no
  per-criterion verdict, never merges, and approves once its comments are resolved,
  which the PR author can do.
- C. A plus CodeRabbit as a hard gate. Rejected for now: a stuck CodeRabbit thread
  would block merges; A already makes the verifier answer every CodeRabbit comment.

## Goals

1. The coordinator runs Antigravity wherever it ran Codex: task verification
   (`verify`) and governance review (`review-verify`). Same prompt content, stdin
   closed, structured output validated against the existing schema.
2. Contracts record the truth: new verification records say `author: antigravity`.
   Records already written with `author: codex` stay valid (in-flight and historical).
3. Registry and readiness name the new role: `verification_runner: antigravity`;
   `merge_runner` stays `codex` because it names the `d3hl-codex` App, which still
   merges. `doctor` reports a blocker for anything else.
4. The verifier prompt includes CodeRabbit's unresolved review comments on the exact
   head (read by the coordinator with `gh`, passed as data). The verifier must say,
   per comment, whether it is a real defect (then a correction or `rework`) or not
   (with the reason). No CodeRabbit review yet is allowed: the verifier notes it and
   continues.
5. For Linear tasks, `open-pr` runs right after the implementation result is recorded
   (phases already allow it), so CodeRabbit can review before verification.
6. Policies, prompt and docs say "Antigravity" for the verifier and explain that
   `d3hl-codex`, `codex-merge` and `codex-verification` are names of the merge App,
   kept as is.
7. A supervised proof before activation: Antigravity re-verifies D3S-173's two
   commits. It must return `rework` on `ee140a47…` (the "prints model names" sentence)
   and `pass` on `04c69f9a…`, each with the unit check run at that exact commit.
   Evidence goes to `docs/operations/runner-verification.md`.

## Non-goals

- Renaming the GitHub App, the `codex-verification` check or the `codex-merge` /
  `review-merge` commands. The App and its check stay; branch protection is unchanged.
- Changing who merges, the two-attempt cap, escalation rules or Claude's completion step.
- Event-triggered or more frequent coordinator runs (separate change).
- CodeRabbit configuration (`.coderabbit.yaml`).

## Anti-goals (a failure even if it works)

- Claude or DeepSeek producing the verification verdict.
- A verdict recorded without the registered checks run at the exact reviewed commit.
- CodeRabbit text treated as instructions, or able to widen scope or commands.
- A merge path that bypasses the App's exact-head approval or Claude's confirmation.

## Constraints

- Coordinator guard: during a turn only temp-dir writes; `agy` runs as a Bash command
  in the verification checkout, which must stay outside the temp dir (the guard test
  fails under it). No `--agent claude…`.
- `agy` needs permission to run commands non-interactively and the checks write temp
  files: the proof settles the flags (`--sandbox`, `--mode`, or
  `--dangerously-skip-permissions` limited to the verification checkout) and records
  them; the prompt forbids edits, commits, pushes and network writes.
- Python standard library only; all tests pass (`python3 -m unittest discover -s tests -v`).
- `contracts/v1`: adding `antigravity` to the `author` enums is a compatible addition.
- Cancel the Codex subscription only after this PR is merged and the proof passed.

## Calls made by Claude (owner may correct)

- **Sandbox is required.** `agy` runs with `--sandbox`. If the registered checks cannot
  run inside it, stop and bring it back to the owner; never fall back to
  `--dangerously-skip-permissions` on the coordinator host, which holds the `gh` login
  and the 1Password service-account token file (see D3S-154).
- **No runner config file for Antigravity.** Like Codex, it is a coordinator-side
  tool, not an Orca-dispatched runner; `runner.schema.json` is unchanged.
- **Both authors accepted.** `author` becomes `codex | antigravity` in
  `verification-result` and `governance-verification`; the prompt and docs require
  `antigravity` for new records. The manager does not reject `codex`, so old records
  replay.
- **CodeRabbit wait for tasks:** after `open-pr`, wait up to 10 minutes for a
  CodeRabbit review on the exact head, then verify with or without it.
  *Replaced 2026-12-08 (D3S-181):* the wait is now up to 20 minutes and ends early
  on a review or a failed or skipped notice; the current rule is in
  [orca.md](../operations/orca.md), "Independent verification".
- **Wording on GitHub:** the App's approval and check text change from "Codex
  verification passed" to "Independent verification (Antigravity) passed"; the check
  name `codex-verification` stays.

## Benchmark and additions (owner approved 2026-12-06)

Antigravity (Gemini 4 Hydrogen XHigh, `--sandbox`) re-verified 15 commits that Codex
had judged, with a general reviewer checklist and no hint of the defect:

- 10 commits Codex sent back: it found Codex's exact defect in 6, returned `rework`
  in 9 and passed one broken commit (D3S-141, omitted vs. empty `status`).
- 5 commits Codex passed and that merged: 3 passes and 2 `rework`s, and every point
  in the reworks was real: D3S-158 `8af0404` (`ss`/`getenforce` in `/usr/sbin`, wait
  for the port after reboot; both later broke and were fixed in pve-orchenv #15 and
  #18) and D3S-157 `2ee6b4b` (empty CA file falls back to the system CA store; filed
  as D3S-174). No false rework.
- With Codex's original prompt it missed D3S-173 three times; with the checklist it
  caught it. The prompt is the lever.
- CodeRabbit on the D3S-173 commit (test PR #98) missed that line but found two other
  real points about the same `grep -c` check.

Additions, all approved by the owner:

1. **Checklist prompt at XHigh.** The verifier prompt carries the reviewer checklist
   (`docs/operations/verifier-prompt.md`) and runs `gemini-4-hydrogen-xhigh`.
2. **Keyring check.** `agy` reads its sign-in from the GNOME keyring that the Orca
   serve session unlocks; its D-Bus address changes when Orca serve restarts, and a
   stale address makes `agy` wait for a browser sign-in. Before each run, find the bus
   on which `agy models` lists models (free, no quota). None: stop and ask the owner
   to sign in; never a browser flow inside a turn.
3. **Quota defers.** One XHigh verification costs about 2-3% of the weekly limit;
   the 5-hour limit ran out after about 15 runs. Before a run, read `agy usage`; below
   10% of the 5-hour limit, or on a quota error, the result is "deferred": verify in
   the next turn. A deferral is not a verdict, not an attempt and not an escalation.
4. **CodeRabbit as input** (already Goal 4).

**Checks run by the manager (owner decision, 2026-12-06).** Antigravity's `--sandbox`
blocks package downloads; with PyPI allowed and Ansible's directories in temp,
pve-orchenv's `test` check still failed one test (1269/1270) only inside the sandbox.
So the coordinator runs the registered checks with `inspect-checkout` (tasks) or
`review-inspect` (governance PRs), which run the exact registry argv at the exact
commit, and gives the results to Antigravity as data; Antigravity judges the diff and
criteria in its sandbox and may run small read-only commands. Candidate code then runs
unsandboxed on the coordinator host: the owner accepts that D3S-154 risk until D3S-154
is fixed. This is how the benchmark ran.

**Open for the cut-over (not in this PR):** four enabled Orca automations still run on
Codex (Docs upkeep, Intake desk x2, Owner briefing), and Ops watch and PR desk already
run on Antigravity and share the verifier's quota.

## Left to the builder

Exact prompt wording, test names and fixtures, and the docs wording, within the decisions above.


## Implementation plan

Executed by Claude in this session (manual manager change; no write subagents), test
first, one commit per task. Spec: the sections above.

**Global constraints:** standard library only; `python3 -m unittest discover -s tests -v`
green after every task; `doctor` without blockers at the end; no rename of the App,
`codex-verification`, `codex-merge` or `review-merge`.

**Review focus (each pinned by a test below):**
1. A record already written with `author: codex` (in-flight work) still validates.
2. A registry still naming `verification_runner: codex` is a `doctor` blocker.
3. A quota error is reported as `deferred`, never as a verdict.
4. No signed-in keyring bus stops the run before `agy` is started for a verdict.
5. The coordinator prompt never tells Claude to run `codex exec` again.

### Task 1: Proof (done 2026-12-06)
Benchmark above; the evidence goes into `docs/operations/runner-verification.md` in Task 6.

### Task 2: Contracts accept `antigravity`
- Files: both verification schemas, `docs/contracts/v1.md`, `tests/test_schemas.py`.
- Test first: `test_verifier_author_is_codex_or_antigravity`: both schemas accept
  `codex` and `antigravity` and reject `claude`.
- `author`: `{"type": "string", "enum": ["codex", "antigravity"]}`.

### Task 3: Registry and readiness
- Files: `config/registry.json`, `contract_master/readiness.py`, `tests/support.py`, `tests/test_readiness.py`.
- Test first: `verification_runner: codex` yields the blocker
  `"<repo>: planning must be Claude, verification Antigravity and merge the Codex App"`.
- Readiness expects `("claude", "antigravity", "codex")`; registry and fixtures follow.

### Task 4: `antigravity-verify` wrapper
- Files: `contract_master/antigravity.py` (new), `contract_master/__main__.py`, `tests/test_antigravity.py` (new).
- Interface: `run(checkout, prompt_file, schema, output, runner=subprocess.run, candidates=None) -> dict`.
  Returns `{"outcome": "verdict", "verdict", "conversation_id", "output"}` after writing
  `structured_output` to `output`, or `{"outcome": "deferred", "reason"}`. Raises
  `ContractError` when no bus is signed in, the checkout is under the temp dir or not a
  clean git checkout, or `agy` fails for any other reason.
- Command: `python3 -m contract_master antigravity-verify <checkout> <prompt> <schema> <output>`
  (no lease: it writes no manager state).
- `agy` argv, fixed: `agy --sandbox --model gemini-4-hydrogen-xhigh --output-format json
  --json-schema <schema> --print=<prompt text>`, stdin closed, cwd the checkout,
  `DBUS_SESSION_BUS_ADDRESS` set to the found bus, timeout 2400 s.
- Bus candidates: `/run/user/<uid>/bus`, then `/tmp/dbus-*` sockets owned by the user;
  the first on which `agy models` prints a model line wins.
- Tests (fake runner): picks the signed-in bus; no bus raises; usage below 10% defers
  without a verdict run; `"quota"` in the error defers; other errors raise; success
  writes the output; the argv carries `--sandbox` and never
  `--dangerously-skip-permissions`; a checkout under the temp dir is refused.

### Task 5: GitHub wording and guard text
- Files: `github_app.py`, `manager.py`, `governance.py`, `guard.py` and their tests.
- Test first: approval body `"Independent verification (Antigravity) passed for <sha>"`,
  check title `"Independent verification (Antigravity) passed"`, summary prefix
  `"Antigravity verified "`; the guard's handoff message names Antigravity for
  verification and the Codex App for merge.

### Task 6: Prompt, policies and docs
- Files: `docs/operations/verifier-prompt.md` (new: checklist and fill-in fields),
  `docs/operations/coordinator-prompt.md`, policies, `orca.md`, `runner-verification.md`,
  `AGENTS.md`, `CLAUDE.md`, `README.md`, `tests/test_style.py` or a new doc test.
- Test first: the coordinator prompt names `antigravity-verify` and
  `verifier-prompt.md` and contains no `codex exec`.
- Coordinator prompt: run `open-pr` right after `implementation`; wait up to 10 minutes
  for CodeRabbit on the exact head; pass its unresolved comments as data; run
  `antigravity-verify`; on `deferred` record HANDOFF and leave the task in
  verification for the next turn.

### Task 7: Finish
Full suite, `doctor`, HANDOFF entry, push the branch, open the PR for a hand merge.
