# Replace an unstarted simulated dispatch (Beads contract-master-50o)

## Problem

`prepare-dispatch` without `--live` records a **simulated** dispatch: it increments the
attempt, moves the task `ready` -> `implementing` and sets `dispatch_mode: simulated`.
`open-pr`, `codex-merge` and `review-merge` treat the missing `--live` as a dry run, so a
coordinator can expect the same here. On 2026-12-11 that happened to D3S-195
(`task-32915f338be99ed566db62f9`): attempt 1 was spent and no worker started. Since
`prepare_dispatch` ran only in `ready` and `rework`, the task could never be dispatched
live; the only exits were a new machine-block revision or a database edit.

## Options

1. Make the non-live form a read-only preview. Rejected: the simulated lifecycle is how
   the test suite and the failure scenarios exercise the manager (`tests/support.py`,
   `test_workflow.py`), and changing its meaning touches every one of them.
2. Let a live dispatch replace an unstarted simulated one. Chosen.
3. Let the owner reset the attempt counter by hand. Rejected: the attempt cap is a
   workflow rule, and a manual reset path invites misuse.

## Design

- `phases.OPERATIONS["prepare_dispatch"]` adds `implementing`.
- In `implementing`, `prepare_dispatch` refuses unless all hold: `live=True`, the task's
  `dispatch_mode` is `simulated`, it has no `orca_receipts` and no `output_commit`.
  Then it keeps the attempt and phase, sets `dispatch_mode: live`, issues a new
  `dispatch_request_id` and records the replaced request ID in
  `replaced_simulated_requests`.
- All other gates (runner, activation gates, pinned context, attempt cap) run as before.
- `coordinator-phases.md` (Dispatch) says the non-live form is a simulation that spends
  an attempt, and names this recovery.

## Tests

`tests/test_phase_gates.py`: the reviewed policy table adds `implementing`.
`tests/test_workflow.py`: a live dispatch replaces a simulated one with the same attempt
and a new request ID; it is refused when not live, after an Orca receipt, after an
output commit, and when the current dispatch is already live.

## After merge

The next coordinator turn runs `prepare-dispatch task-32915f338be99ed566db62f9 TOKEN
config/deepseek-runner.json --live` and dispatches D3S-195 as attempt 1. Its Linear
HANDOFF says "await owner decision": the owner chose this fix on 2026-12-11.
