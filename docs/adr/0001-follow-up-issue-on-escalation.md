---
status: accepted
---

# A follow-up issue, not a third attempt, after an escalation

Escalations almost always came from a verifier `rework` verdict at attempt 2 on work
that was mostly right: checks passed and only 0–2 criteria failed. Today the manager
then moves the task to `escalated` and the owner investigates by hand.

We decided that after an escalation the manager will draft **one** follow-up issue
([D3S-204](../plans/reduce-human-interaction.md#pr-5--d3s-204-follow-up-issue-on-escalation)).
It is a new Linear issue whose base is the escalated task's output commit, scoped to
the open corrections, and held by `needs-approval` until the owner approves it. The
escalated issue is marked Done, while its task record stays `escalated`, only when
all of these hold:

1. the follow-up task's recorded base is the escalated `output_commit`;
2. the follow-up's verified head descends from that commit
   (`git merge-base --is-ancestor`);
3. the follow-up passes the normal completion gate, which already proves the squash
   commit corresponds to the verified head (`complete --workspace` compares trees).

The merged commit itself is not checked for ancestry: `codex-merge` squash-merges, so
the escalated commit is never an ancestor of `main`. This keeps the two-attempt rule
and the "never reset the counter for the same revision" rule. The follow-up is a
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
- **Reviewing the escalated diff against the squash commit by hand** before Done.
  Rejected: it adds a judgement step to every follow-up; the three checks above prove
  the same in Git.
- **Cancelling the escalated issue** once the follow-up merges. Rejected: its goal was
  delivered (the follow-up was built on its commit and merged), and Done says so.
  Ancestry is checked at the verified head, not assumed.

## Planned consequences

- At most one follow-up per escalated issue. A follow-up that escalates goes to the
  owner.
- The escalated output commit must be on GitHub (a pushed `task/…` branch). Without
  it, no follow-up will be drafted.
- An issue can be Done while its task record is `escalated`. This already happened
  once, for D3S-146.
