---
name: cm-completion
description: Use when Claude is in the done phase for a Linear task or is about to run review-confirm for a governance PR, to prove the Codex App approved and merged the accepted head, that the merged commit matches, that required checks pass on the merged commit, and that Claude records acceptance before Done is enqueued.
---

# contract-master completion

`docs/policies/workflow.md` owns the done gate (Phase gates step 6 and the Governance
PRs section). `superpowers:verification-before-completion` says how to gather evidence;
it does not change who accepts or where the record lives. When they differ, the policy
wins. A GitHub merge notification is a hint, never proof (workflow: Phase gates step 6).
An Orca `worker_done` settles one attempt; it is not product acceptance (workflow:
"Orca task settlement and product acceptance are separate").

## How to confirm completion

1. Read the task or governance record and fix the **accepted head** before any provider
   read. For a task it is the verified output commit; for a governance PR it is the
   recorded `head_sha` (workflow: Phase gates step 5; Governance PRs; v1: completion and
   governance-completion).
2. Read the stored provider `merge_receipt`, not the notification. For a task,
   `confirm-merge TASK TOKEN PR_URL` stores it (`codex-merge` runs it); for a
   governance PR, `review-merge` stores it. If there is no receipt, stop and never
   build one by hand: for a task, run `confirm-merge TASK TOKEN PR_URL` first; for an
   eligible governance PR already merged at the verified head, rerun
   `review-merge KEY --live` with the active lease to collect it (escalate if merged by
   a human). The manager refuses completion unless the evidence fields
   `accepted_commit`, `merged_commit`, `reviewer`, `merger` and `pr_url` equal the
   receipt exactly (governance: `accepted_commit`, `merged_commit`, `merger`), so copy
   them from it (workflow: Phase gates step 6; v1: "For completion use confirm-merge").
   A `gh api repos/<owner>/<repo>/pulls/<n>` read of `merged`, `head.sha`,
   `merge_commit_sha` and `merged_by` is a cross-check only; a mismatch with the
   receipt is a Fail.
3. Confirm the Codex App `d3hl-codex` (GitHub login `d3hl-codex[bot]`, the registered
   `merge_identity`) is the latest approval on the exact accepted head, and that no
   human reviewer's latest non-comment review across the PR is `CHANGES_REQUESTED`
   (another reviewer's approval does not clear an active human veto; workflow: Phase
   gates steps 5-6; Governance PRs).
4. Confirm the merger is the Codex App `d3hl-codex` itself, not a relay account and not
   a person (workflow: Phase gates step 5; Trust).
5. Confirm the merged commit corresponds to the accepted head. A squash or rebase merge
   rewrites commit IDs, so compare content, not IDs, while accounting for unrelated
   commits already on the recorded base (which cause the merged tree to differ from
   the accepted head's tree when base is ahead of the PR's merge base): for a squash
   merge compare the PR diff (`<merge-base>..<accepted-head>`) against the squash
   commit's diff (`<merged-commit>^..<merged-commit>`), or compare the merged tree
   against the expected integration result on the recorded base; for a rebase merge
   compare the rewritten commit patches (`<merge-base>..<accepted-head>` vs
   `<base-before-merge>..<merged-commit>`) or the expected integration tree; a merge
   commit must have the accepted head as a parent (workflow: Phase gates step 6).
6. Rerun every registered check ID against the `merged_commit`, not the accepted head,
   and keep the command and its output as evidence (workflow: Phase gates step 6;
   v1: completion `checks`).
7. Only when steps 2-6 all pass, record acceptance with `author: claude` as the last
   action: `complete` for a task, `review-confirm KEY FILE` for a governance PR. This
   single call is the Done step: `complete` moves the task to `done` and itself queues
   the COMPLETION comment and the Linear Done status in the manager outbox;
   `review-confirm` moves the record to `done` and writes nothing to Linear. There is no
   separate Done write afterwards, and never a direct Linear or PR status write
   (workflow: Phase gates step 6; Governance PRs; superpowers.md: "Every Linear
   workflow write ... goes through the manager outbox").
8. Any failure stops completion and escalates; do not run `complete` or
   `review-confirm`. A moved head or base invalidates the verdict and the merge receipt
   (workflow: Phase gates steps 5-6; Governance PRs).
9. Fill in the table below. Every row gets **Pass**, **Fail** or **N/A** plus its
   evidence: `file:line`, command output, 40-character SHA or URL. A blank row is an
   unfinished check.

## Checklist

| # | Rule | Passes when... | Evidence |
|---|---|---|---|
| 1 | Provider receipt, not the notification | a stored `merge_receipt` exists (from `confirm-merge` or `review-merge`), its `accepted_commit` is the accepted head, the evidence copies its fields exactly, and a `gh api` cross-check agrees | receipt JSON and `gh api` output |
| 2 | Codex App approval at the accepted head | the latest approval is `d3hl-codex` (registered `merge_identity`) and its `commit_id` equals the accepted head | review JSON: login, state, `commit_id` |
| 3 | Merger is the Codex App | `merged_by` is `d3hl-codex` (`d3hl-codex[bot]`, type `Bot`); no relay or person merged | `merge_commit_sha` and merger JSON |
| 4 | Merged commit corresponds | squash/rebase diff against explicit bases (or expected integration tree on the recorded base) matches the accepted head, or the merge commit has the accepted head as parent | diff comparison or merge-parent output |
| 5 | Checks on the merged commit | every required check ID ran against the merged commit (`commit` equals it) and passed, with output | per-check id, commit, `passed`, command tail |
| 6 | No human veto | no human reviewer's latest non-comment review across the PR is `CHANGES_REQUESTED` (per reviewer, regardless of head or other approvals) | review list: login, type, state, `commit_id` |
| 7 | Settlement is separate | `worker_done` is treated as Orca settlement only, never as acceptance | Orca receipt or task state |
| 8 | Acceptance is the last action | `complete` or `review-confirm` with `author: claude` evidence ran only after rows 1-7 passed; no separate Done write and no direct Linear write followed | command output and the task or record phase `done` |

## Report

Report in this order:

- **Target:** task id or governance key, accepted head, merged commit, PR URL.
- **Provider receipt:** the stored `merge_receipt` fields, then the `gh api` cross-check
  command and its `merged`, `head.sha`, `merge_commit_sha`, `merged_by`.
- **Checklist:** the filled table, one row per rule with its evidence.
- **Checks on the merged commit:** each check ID with commit, result and command output.
- **Correspondence:** the squash, rebase or merge-parent proof with its command output.
- **Verdict:** **COMPLETE** only if every row is Pass or N/A; otherwise **HOLD** with
  each Fail as a finding and the escalation. A deadline or an Orca `worker_done`
  changes nothing.
