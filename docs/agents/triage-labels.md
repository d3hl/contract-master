# Triage labels

The engineering skills speak in triage roles. This repo has no separate triage
labels: each role maps to vocabulary contract-master intake already uses.

| Role | In this tracker | Meaning |
|---|---|---|
| `bug` | `type:bug` | Something is broken |
| `enhancement` | `type:feature` | New feature or improvement |
| `needs-triage` | Linear **Triage** state (no label) | Not yet evaluated |
| `needs-info` | Intake's `TRIAGE:` missing-information comment, via the manager outbox (no label) | Waiting for clarification |
| `ready-for-agent` | No `needs-approval` and a valid machine block | Intake may queue it |
| `ready-for-human` | `manual` | A person, or a manual manager change, handles it |
| `wontfix` | Linear **Canceled** state | Will not be actioned |

Rules for this repo:

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:e7e71b2f4fdc1c8017b3657a3900c4209288525cd2c2ab05eb7dd45eef386526 -->

- Run `triage` only in a chat session with a person.
- Never apply `ready-for-agent` yourself: only a person removes `needs-approval`.
- Add `needs-approval` when Claude creates an issue or edits its description or
  machine block. A milestone-only edit to an approved issue leaves its approval
  in place. See [Claude-written issues](../policies/workflow.md#claude-written-issues).
- Comments that are workflow writes (TRIAGE, plans, status) go through the manager
  outbox; never post them with Linear tools.
- Never create a new label for a triage role.

<!-- /coderabbit-ai-generated:v1 -->
