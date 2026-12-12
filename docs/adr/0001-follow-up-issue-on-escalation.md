---
status: accepted
---

# A follow-up issue, not a third attempt, after an escalation

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:5cb24ff0b3270a740df6b373cf9d44773a382bdedbec40f3cfcb731881c8aa52 -->

After a second verifier `rework` verdict, the manager moves the task to
`escalated` and queues a verification comment. It does not draft a follow-up.

[D3S-204](../plans/reduce-human-interaction.md#pr-5--d3s-204-follow-up-issue-on-escalation)
plans for the manager to draft **one** follow-up issue from the escalated task's
output commit, scoped to its open corrections. The new Linear issue will carry
`needs-approval` until the owner approves it. The plan checks that the verified
follow-up head descends from the escalated output commit and that the squash
merge delivers the escalated work with the approved corrections. Only after
that verification succeeds will the manager queue a completion comment and mark
the escalated issue Done; its task record will stay `escalated`. A separate issue,
base and approval preserve the two-attempt limit and the attempt count for the
original revision.

<!-- /coderabbit-ai-generated:v1 -->

## Considered options

- **A third attempt** when checks pass and at most one criterion fails. Rejected: it
  breaks the two-attempt rule in AGENTS.md.
- **Editing the escalated issue's machine block** (a new revision). Rejected: it
  overwrites the escalation's evidence. The escalated task and its PR stay intact as
  the record.
- **Starting the follow-up from the default branch**. Rejected: it redoes all the
  criteria to fix one or two and brings back the task-size problem.
<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:61b29fcfc4a48a25f36ffed230892850ee806dc633f8391c3343c103e3cb72ac -->

- **Cancelling the escalated issue** once the follow-up merges. Rejected: when
  verification confirms the merge delivered its goal, Done records that outcome.

## Planned consequences

- At most one follow-up per escalated issue. A follow-up that escalates goes to the
  owner.
- The escalated output commit must be on GitHub (a pushed `task/…` branch). Without
  it, no follow-up will be drafted.
- An issue can be Done while its task record is `escalated`. This already happened
  once, for D3S-146.

<!-- /coderabbit-ai-generated:v1 -->
