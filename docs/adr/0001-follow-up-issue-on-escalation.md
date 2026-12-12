---
status: accepted
---

# A follow-up issue, not a third attempt, after an escalation

Escalations almost always came from a verifier `rework` verdict at attempt 2 on work
that was mostly right: checks passed and only 0–2 criteria failed. We decided that
after an escalation the manager drafts **one** follow-up issue. It is a new Linear
issue that starts from the escalated task's output commit, is scoped to the open
corrections, and is held by `needs-approval` until the owner approves it. When the
merged follow-up contains the escalated output commit, the escalated issue is marked
Done, while its task record stays `escalated`. This keeps the two-attempt rule and
the "never reset the counter for the same revision" rule. The follow-up is a
different issue with a different base, a narrower scope and its own approval. It
also turns an investigation into a one-click approval.

## Considered options

- **A third attempt** when checks pass and at most one criterion fails. Rejected: it
  breaks the two-attempt rule in AGENTS.md.
- **Editing the escalated issue's machine block** (a new revision). Rejected: it
  overwrites the escalation's evidence. The escalated task and its PR stay intact as
  the record.
- **Starting the follow-up from the default branch**. Rejected: it redoes all the
  criteria to fix one or two and brings back the task-size problem.
- **Cancelling the escalated issue** once the follow-up merges. Rejected: its goal was
  delivered (its commit is in the merge), and Done says so. Ancestry is checked, not
  assumed.

## Consequences

- At most one follow-up per escalated issue. A follow-up that escalates goes to the
  owner.
- The escalated output commit must be on GitHub (a pushed `task/…` branch). Without
  it, no follow-up is drafted.
- An issue can be Done while its task record is `escalated`. This already happened
  once, for D3S-146.
