# Contract Master

The language of the contract-master loop: how a Linear issue becomes a task, gets
implemented, verified and merged, and where a person still steps in.

## Work items

**Task**:
The manager's record of one revision of one executable issue, from planning to Done.
_Avoid_: job, ticket (for the record itself)

**Revision**:
One version of an issue's machine block (repository, base, goal, scope, acceptance,
checks); a changed block is a new revision and supersedes the old task.
_Avoid_: version, edit

**Attempt**:
One implementation by DeepSeek within a task; a task has at most two.
_Avoid_: try, run, retry

**Governance record**:
The manager's record of one governance PR, keyed `<repo>#<number>`; never a task.
_Avoid_: review task, PR task

## Verification

**Verdict**:
The verifier's judgement of one attempt's output commit: `pass` or `rework`.
_Avoid_: review result, approval

**Finding**:
Anything the verifier reports about an attempt, with a severity of blocking or
advisory. The v1 schema field that holds findings is still named `corrections`.
_Avoid_: issue, comment, note

**Correction**:
A blocking finding: work DeepSeek must do before the task can pass.
_Avoid_: fix request, advisory correction

**Advisory finding**:
A non-blocking finding; it is recorded in the acceptance comment and never causes
rework.
_Avoid_: nit, advisory correction, suggestion

## Escalation and follow-up

**Escalation**:
A task or governance record entering the `escalated` phase, after which only a person
can act on it.
_Avoid_: using it for provider errors or HANDOFF notes (those are blockers)

**Blocker**:
Something recorded in HANDOFF that stops progress without changing a task's phase,
such as a provider error or quota.
_Avoid_: escalation

**Escalated issue**:
The Linear issue whose task escalated.
_Avoid_: original issue, failed issue

**Follow-up issue**:
A new Linear issue the manager drafts for an escalated task, starting from that
task's last output commit, scoped to its open corrections, at most one per escalated
issue. It is a different issue with a different base, so it is not a counter reset.
_Avoid_: retry, re-run, new revision

## People in the loop

**Owner touch**:
An action a person takes inside the loop; one of approval, escalation resolution, or
hand merge or close.
_Avoid_: human interaction, intervention

**Approval**:
A person removing `needs-approval` from a Claude-written issue.
_Avoid_: sign-off, review

**Escalation resolution**:
A person acting on an escalated task or governance record.
_Avoid_: unblocking

**Hand merge or close**:
A person merging or closing a task or governance PR outside the Codex App.
_Avoid_: manual merge (ambiguous with `manual` issues)
