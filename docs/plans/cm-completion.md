# cm-completion skill

Manual manager change. Requested by the owner in a chat session on 2026-12-08 and
implemented by a dispatched DeepSeek worker (`docs/policies/superpowers.md`, "Manual
manager changes"). Adds one project skill; no manager code changes.

**Goal:** give Claude a checklist it must satisfy in the done phase, before a Linear
task's Done status is enqueued or a governance PR is confirmed with `review-confirm`.
It makes completion depend on provider merge facts, the Codex App approval and merge at
the accepted head, merged-commit correspondence, checks rerun on the merged commit, and
Claude's own recorded acceptance. A GitHub merge notification alone never completes a
task.

**Non-goals:** a new workflow gate in `contract_master/`; replacing Antigravity's
verification or the Codex App's merge; loading rules into DeepSeek or Antigravity (they
do not load skills, so those rules stay in plans and AGENTS.md).

## Approaches

1. **Chosen: project skill in `.claude/skills/cm-completion/`.** Versioned and
   reviewed next to the policy it repeats, loads only in the done phase, and can carry
   the evidence table Claude must fill.
2. More text in AGENTS.md. Rejected: loaded on every turn, and the done gate is one
   phase among six.
3. A generic completion or verification skill from a public plugin. Rejected: none
   knows this repository's `d3hl-codex`, `merge_receipt` or `review-confirm` rules,
   and `superpowers:verification-before-completion` alone does not name them.

## Steps

1. Test first: `tests/test_skill_cm_completion.py` asserts the skill exists, has
   `name: cm-completion` and a `description` starting "Use when", stays under 500
   lines, and names each rule it must cover (including `author: claude`, `d3hl-codex`,
   `squash`, `rebase`, `merged commit`, `accepted head`, `CHANGES_REQUESTED`,
   `worker_done`, `outbox`, `review-confirm`, `verification-before-completion` and
   `docs/policies/workflow.md`). It fails before the skill is written.
2. Write `.claude/skills/cm-completion/SKILL.md` from `docs/policies/workflow.md`
   (Phase gates step 6 and Governance PRs), `docs/policies/superpowers.md` (done row),
   `docs/contracts/v1.md` (completion and governance-completion) and the
   `complete`/`confirm-merge`/`review-confirm` checks in `contract_master/manager.py`
   and `contract_master/governance.py`.
3. Run `python3 -m unittest discover -s tests -v`.
4. Open a PR; it merges under the governance rules.

## Review corrections (2026-12-08)

Claude's review of the first draft against `manager.py` (`confirm_merge`, `complete`)
and `governance.py` (`confirm`) found two errors, fixed test-first at the owner's
request:

1. Completion evidence must copy the stored `merge_receipt` (from `confirm-merge` or
   `review-merge`). The manager refuses evidence that differs from it, so a hand-built
   `gh api` read is now a cross-check only. The test requires `merge_receipt`,
   `confirm-merge` and `review-merge`.
2. `complete` queues the Linear Done status itself, and `review-confirm` sets `done`,
   so the separate "Enqueue Done" step and checklist row were removed. The test forbids
   that wording.
3. Missing governance receipt recovery now directs Claude to `review-merge KEY --live`
   with the active lease (or escalation for human merges) rather than `confirm-merge`,
   which handles Linear tasks only (`manager.py` `confirm_merge`).
4. Human veto checks in Step 3 and Checklist Row 6 now match `contract_master/github.py`
   (`latest_reviews` + `human_veto`): no human reviewer's latest non-comment review
   across the PR may be `CHANGES_REQUESTED`, regardless of head or other approvals.
5. Squash and rebase correspondence in Step 5 and Checklist Row 4 now compare explicit
   diff ranges (`<merge-base>..<accepted-head>` vs `<merged-commit>^..<merged-commit>`
   or `<base-before-merge>..<merged-commit>`) or the expected integration tree on the
   recorded base so unrelated base commits do not cause false failures.

## Open questions

- The docs say Claude "inspects correspondence (including squash/rebase)" but do not
  fix one command or proof for a rebase merge. The skill states the content match that
  must hold and leaves the exact command to the checker.
- The docs do not say whether branch-protection checks that run only on the PR head
  also count on the merged commit. The completion schema requires checks on
  `merged_commit`, so the skill follows the schema and requires a rerun there.
- `review-confirm` needs `merge_receipt` from `review-merge`, so a governance PR merged
  by a person by hand (allowed when escalated) has no automated completion path. The
  docs do not define one; the skill does not invent one.
