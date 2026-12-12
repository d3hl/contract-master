# Reduce owner touches in the loop

Manual manager change. The owner settled this design with Claude in chat sessions on
2026-12-12 and 2026-12-13. Claude wrote this plan; DeepSeek implements it through
Orca. Linear: parent D3S-199, children D3S-200 to D3S-204.

## 1. Terms

Terms in **bold** are defined in [GLOSSARY.md](../../GLOSSARY.md): owner touch,
approval, escalation resolution, hand merge or close, escalation, blocker, finding,
correction, advisory finding, escalated issue, follow-up issue, attempt, revision,
governance record. The v1 schema field `corrections` holds findings; that name is
kept for compatibility.

## 2. Goal and non-goals

**Goal:** fewer **escalation resolutions** and **hand merges or closes** per merged
task, while every gate the owner relies on stays.

**Non-goals:** removing `needs-approval` from Claude-written issues; **blockers**
(provider errors, quota, merge races); owner actions in HANDOFF; automated merge of
`contract_master/**` or `.claude/**` PRs (decided after the measurement).

**Human-only, unchanged:** changes to `governance_review`; the guard and
`.claude/settings.json`; registry fields outside `registry_fields`; `--live` and
activation gates; a human's latest `CHANGES_REQUESTED` veto. No change may let
automation widen its own permissions, scope or checks.

## 3. Metric

Three **owner touch** counts, reported separately per 30 days:

1. **Approvals**: `needs-approval` removed by a person.
2. **Escalation resolutions**: escalated tasks and governance records a person acted on.
3. **Hand merges or closes**: task or governance PRs merged or closed outside the
   Codex App.

Success: counts 2 and 3 fall; count 1 rises by at most the number of **follow-up
issues** (a follow-up turns an escalation resolution into an approval, a cheaper
touch, not a removed one). `settle-external` is not counted: it is the coordinator's
record of a hand merge or close, which is already counted.

30 days after D3S-204 merges, Claude reruns the baseline queries read-only and
appends the result here. No new manager command.

## 4. Baseline (2026-12-12)

Read-only from the coordinator's manager database
(`Main/contract-master/.state/manager.sqlite3`, `tasks`, `show`, `review-list`):

- 63 task records: 46 done, 9 superseded, **8 escalations**, all from a verifier
  `rework` verdict at attempt 2; 18 records needed attempt 2.
- In every escalation the registry checks passed; the verifier failed 0–2 of 4–11
  criteria. D3S-182 failed none and still got rework for a docs wording point. Seven
  of eight were large `pve-orchenv` Ansible/security tasks (D3S-157: 11 criteria).
- 27 governance records: **4 done** through automation, 17 hand merges, 5 ineligible
  (files outside `allowed_paths`), 1 escalation (#70). Of the 22 that did not finish:
  6 touched only docs, config or README (#56, #67, #69 were eligible and merged by
  hand before the daily turn), 3 added `tests` or `scripts`, 5 touched
  `.claude/skills`, 5 `contract_master/*.py`, 2 `AGENTS.md`/`CLAUDE.md`, 1
  `.claude/settings.json`.

## 5. Verified code facts

- The only way into the task phase `escalated` is `verify` with a `rework` verdict at
  attempt 2 (`contract_master/manager.py:402`). A human veto or a closed or
  unmergeable PR raises an error and leaves the task in `awaiting_review`
  (`manager.py:432`, `:487`): a **blocker**, not an escalation.
- `escalated` is terminal (`contract_master/phases.py:41`); `settle_external` is not
  allowed from it (`phases.py` `settle_external`). An escalated task whose issue is
  Done in Linear already exists (D3S-146, `docs/operations/history.md:226`).
- `verify` refuses `pass` with any correction and `rework` with none
  (`manager.py:394-397`). Corrections are plain strings
  (`contracts/v1/verification-result.schema.json`).
- Governance eligibility checks draft, base, fork, author, then each file against
  `allowed_paths` (`contract_master/governance.py:225-243`).
- The outbox adapter sends only `comment` and `status` today
  (`contract_master/adapters.py` `send`). `orca linear` offers `create`,
  `save-issue` and `relation add`.
- A task's output commit only exists on GitHub once `open-pr` pushed its `task/…`
  branch; workspaces are released after escalation.
- contract-master's registered task scope is only `docs/knowledge`
  (`config/registry.json`), so these changes are `manual` issues, not queued tasks.

## 6. Decisions

| # | Decision | Rejected |
|---|---|---|
| D1 | Widen governance `allowed_paths` to low-risk paths | Automating code/skill PRs now (after measurement) |
| D2 | `owner-merge` label removes a PR from governance review | A more frequent scan (second automation) |
| D3 | Findings carry a severity; only corrections cause rework | A third attempt |
| D4 | The manager forces an advisory finding to blocking when its text names a security class (fixed word list) | Prompt-only severity |
| D5 | Warn at more than 6 acceptance criteria; count only | Keyword detection of "security-heavy" scope; refusing |
| D6 | On escalation, the manager drafts one follow-up issue from the escalated output commit | Leaving escalations to the owner; edits to the escalated issue |
| D7 | When the follow-up is based on the escalated output commit, its verified head descends from it, its verification passed the manager-added carry-over criterion and it passes the completion gate, the escalated issue is marked Done; its task stays `escalated` | Canceling the escalated issue; a manual diff review or a re-verification at Done |

D6 and D7 are recorded in
[ADR 0001](../adr/0001-follow-up-issue-on-escalation.md).

## 7. The five PRs

Each PR runs `python3 -m unittest discover -s tests -v` (check `unit`), writes the
tests first, and is merged by a person (each touches files outside
`allowed_paths`; PR 1 changes `governance_review` itself).

### PR 1 — D3S-200: widen governance allowed paths

- `config/registry.json`, `d3hl/contract-master` `governance_review.allowed_paths`:
  add `docs/operations/d3s-99-review.md`, `docs/plans`, `README.md`, `tests`; keep `config/registry.json`,
  `docs/onboarding`, `docs/knowledge`, `docs/operations/HANDOFF.md`.
  `docs/operations` is listed file by file: the rest of it holds the activation
  gates and their evidence (`pilot.md`, `linear-status-audit.md`,
  `verification.md`, `runner-verification.md`) and the instructions automation
  follows (`verifier-prompt.md`, `coordinator-prompt.md`, `coordinator-phases.md`,
  `orca.md`, `worker-host.md`). `history.md` stays out because the registry must
  not name it (`test_history_is_not_startup_reading`). A new file there is
  human-merged until listed.
- Stay out: `docs/policies`, `docs/contracts`, `docs/adr`, `docs/agents`,
  `AGENTS.md`, `CLAUDE.md`, `GLOSSARY.md`, `.claude/**`, `contract_master/**`,
  `contracts/**`, other `config/` files, the other `docs/operations` files, and
  `scripts/**` (the bot precheck and host provisioning run on hosts). `checks`
  stays `["unit"]`.
- Also ships this plan, `GLOSSARY.md`, the ADR, `docs/agents/` and the AGENTS.md and
  CLAUDE.md lines that point at them.
- Acceptance: a PR changing only `docs/plans/x.md`, `tests/test_x.py` or
  `docs/operations/HANDOFF.md` is eligible; one changing `docs/policies/workflow.md`,
  `AGENTS.md`, `.claude/skills/x/SKILL.md`, `contract_master/x.py`, any other
  `docs/operations` file (including a new one) or any `scripts/` file stays
  ineligible with the existing reason.

### PR 2 — D3S-201: `owner-merge` label

- `contract_master/governance.py` eligibility, next to the draft/fork/author checks:
  a PR labelled `owner-merge` returns `Owner merges this PR`. Labels come from the PR
  payload already fetched. Removing the label makes the PR eligible again on the
  next `review-scan`.
- Docs: `docs/policies/workflow.md` (Governance PRs), `docs/operations/orca.md`.
- Acceptance: labelled → ineligible with that reason; unlabelled → eligible; other
  labels change nothing.

### PR 3 — D3S-202: finding severity

- Contract (additive, v1): in `contracts/v1/verification-result.schema.json` and the
  `corrections` copy in `contracts/v1/task.schema.json`, an item is a non-empty
  string (a correction) or `{"text": <non-empty>, "severity": "blocking" |
  "advisory"}` with `additionalProperties: false`. Governance schemas unchanged.
- `manager.py` `verify`:
  - A finding is a correction if it is a string, has `severity: blocking`, or is
    advisory but its text contains (case-insensitive) one of: `secret`, `token`,
    `credential`, `password`, `permission`, `chmod`, `0777`, `world-writable`,
    `sandbox`, `injection`, `no_log`.
  - `pass` is allowed with advisory findings only; refused with any correction or any
    failed criterion or check.
  - `rework` needs a correction or a failed criterion or check; advisory findings
    alone are refused with `Advisory findings do not need rework`.
  - Rework sends DeepSeek all findings with their severity; advisory ones are marked
    optional.
  - `verify` also takes the verifier's own output file (from `antigravity-verify` or
    `codex-verify`). The recorded verdict may raise an advisory finding to blocking
    (Claude's judgement while recording the verdict, before merge); it may not lower
    a blocking one or change a finding's text.
- Verifier prompts (`docs/operations/verifier-prompt.md`, Codex fallback): tag every
  finding; a failed criterion, any security, secret, permission, file-mode or sandbox
  finding and any behavior bug is blocking; when unsure, blocking.
- Done phase: Claude lists advisory findings in the final acceptance comment
  (`.claude/skills/cm-completion/SKILL.md`), never as new issues.
- Docs: `docs/contracts/v1.md`, `docs/policies/workflow.md` phase gates 3–4,
  `docs/operations/coordinator-phases.md`.
- Acceptance: schema accepts string and both object forms, rejects unknown severity,
  extra key, empty text; `pass` with advisory only → `awaiting_review`; `pass` with a
  string → refused; advisory text containing `0777` → treated as a correction;
  `rework` with advisory only → refused; one correction → `rework` at attempt 1,
  `escalated` at attempt 2; raising accepted, lowering refused.

### PR 4 — D3S-203: size warning

- `contract_master/adapters.py` `validate_issue` returns `warnings`; the
  `validate-issue` CLI prints them. More than 6 criteria adds `More than 6
  acceptance criteria (N); consider splitting`. Never refuses, no `TRIAGE:` comment,
  no revision change.
- `.claude/skills/cm-plan-contract/SKILL.md` and workflow.md "Claude-written issues":
  propose a split to the person before writing an issue with more than 6 criteria.
- Acceptance: 6 → no warning; 7 → warning with count, still valid; invalid block
  fails as before; intake queues a warned issue as usual.

### PR 5 — D3S-204: follow-up issue on escalation

- New command `draft-followup <task_id> --file <draft.json>`, coordinator-only,
  under the turn lease. Draft schema `contracts/v1/followup-draft.schema.json`:
  title, readable description, goal, acceptance criteria, root-cause note. The
  manager builds the machine block.
- Carry-over criterion: the manager appends one acceptance criterion to every
  follow-up, "the escalated issue's criteria that passed at attempt 2 still hold",
  listing the criteria with `passed: true` in the attempt-2 verification result. The
  draft cannot remove or reword it. It counts as one criterion toward the D3S-203
  warning.
- The manager refuses unless:
  - the task's phase is `escalated` (by construction, a verifier rework at attempt 2);
  - the task has a recorded `pull_request` (its output commit is on GitHub);
  - the escalated issue is not itself a follow-up issue and has no follow-up yet
    (stored in SQLite);
  - repository = the escalated task's; base = its `output_commit`; scope ⊆ its
    `allowed_scope`; check IDs = its check IDs;
  - every correction maps to an acceptance criterion, and none needs a file outside
    that scope;
  - the built block passes `validate_issue`.
- New outbox kind `draft_issue`: the adapter creates the issue (`orca linear create`
  or `save-issue`) in the escalated issue's team and project, always with
  `needs-approval` and its `repo:` label (added by the manager, not the draft), then
  `orca linear relation add` (related). Idempotent: the manager marker is in the
  description and `_lookup` finds an existing issue by it before writing. A comment
  on the escalated issue gives root cause, open corrections and the link.
- In the follow-up's done phase the manager checks, in Git and from its own records:
  (1) the follow-up task's base is the escalated `output_commit`; (2) the follow-up's
  verified head descends from it (`git merge-base --is-ancestor`); (3) the follow-up's
  passing verification includes the carry-over criterion; (4) the normal completion
  gate passed: required checks pass on the merged commit, or are reused when the
  merged tree equals the verified tree (`merged_checks` in `evidence.py`). The merged
  commit is not checked for ancestry, and equal trees are not required:
  `codex-merge` squash-merges, and `main` may have moved.
- Only when all four hold does the manager enqueue a completion comment and Done for
  the escalated issue and close the escalated task's PR with a link to the merged
  follow-up. The escalated task record stays `escalated`. If any check fails, the
  escalated issue and its PR are left as they are.
- Docs: `docs/operations/coordinator-phases.md` (on escalation:
  `superpowers:systematic-debugging`, then `draft-followup`; on refusal, HANDOFF as
  today), workflow.md phase gate 4, `docs/operations/orca.md`, `docs/contracts/v1.md`.
- Review with `cm-trust-review` (Linear writes, outbox).
- Acceptance: each refusal above; a valid draft enqueues one `draft_issue` and one
  comment with base = escalated `output_commit` and `needs-approval`; second draft and
  follow-up-of-follow-up refused; adapter retry after an interrupted ack does not
  create twice; the built block always holds the carry-over criterion listing exactly
  the attempt-2 passed criteria, and a draft that omits or edits it still gets the
  manager's version; when all four done-phase checks hold (with a squash merge), the
  completion comment and Done are enqueued for the escalated issue, its PR is closed
  and its task stays `escalated`; when the base differs, the verified head does not
  descend from the escalated `output_commit`, or the carry-over criterion is missing
  from the passing verification, the escalated issue and its PR are left as they are.

## 8. Handoff

PRs in order 1 → 5; each Linear child is blocked by the previous one and carries
`needs-approval`. After the owner approves a child, Claude hands it to DeepSeek with
`orchestration worker-start` from `config/deepseek-runner.json`. Record the installed
superpowers version in each handoff.
