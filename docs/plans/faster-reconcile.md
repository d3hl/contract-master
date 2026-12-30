# Read Linear issues four at a time in reconcile (D3S-479)

Manual manager change (`docs/policies/skills.md`, "Manual manager changes"). Tracked by
[D3S-479](https://linear.app/d3space/issue/D3S-479). Requested by the owner in chat on
2026-12-30. The code is outside `governance_review.allowed_paths`, so a person merges.
Fixes Beads `contract-master-cu9`.

## Why

The precheck runs `preflight --hold`, and its `reconcile` read every listed issue in full, one at a
time. On 2026-12-30 that was 159 reads for 150 issues, at about 3.1 s each; the other 9 read a
dependency again. The 33 issues created on 2026-12-22 and 2026-12-23 pushed the precheck over 600 s,
the most Orca allows. A precheck that times out skips the run: 25 did between 2026-12-24 and
2026-12-29. On 2026-12-30 two finished, after 544 s and 599 s.

## Design

`Intake.reconcile` still lists the projects one by one. For each project it starts the issue reads
in a pool of four threads, then triages the issues in listing order as their reads arrive.

- **Only reads overlap.** Every manager write stays on the calling thread, one issue at a time.
- **Each issue is read once per pass.** A dependency that was already read is reused. A failed read is
  forgotten, so the next issue that needs it reads it again.
- **No watermark.** Every issue is still read in full on every pass, closed and waiting ones
  included (`docs/policies/workflow.md`).
- **A pass that stops early stops reading.** When triage stops the pass, for example on a lost
  lease, reads that have not started are canceled. A failed listing still stops the pass too.

Four, because six at once were no faster: 0.80 s an issue with four and 0.75 s with six.

Two differences:

- A project's listing is now read to its last page before its first issue is triaged. A listing that
  fails on a later page used to stop the pass after the earlier pages were triaged.
- A reused dependency can be up to one pass old. If it is reopened in Linear in those minutes, the
  next pass sees it.

## Evidence

One pass over live Linear on a copy of the manager database, 2026-12-30: 158 s, 150 reads, none
failed. The old code, given the same recorded reads on a second copy, produced the same 200 outcomes
and the same rows in every table except the turn lease, which was not compared.

## Not in this change

- The precheck command, its 600 s limit and the schedule.
- Smaller reads. `--full` also fetches sections that reconcile does not use.
- The time still grows with every issue, closed ones included: about 1 s each.

## Tests

`tests/test_reconcile_reads.py`: four reads at once with outcomes in listing order, a listed
dependency read once, a failed read tried again, a pass without its lease that stops reading, and a
failed listing that stops the pass.
