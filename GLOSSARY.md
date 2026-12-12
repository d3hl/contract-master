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

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:3af3f89ddc3a1cd45e80dfb8f72948a6d66988833f94f3d428f364b5c1aabae7 -->

**Finding**:
An observation the verifier reports about an attempt. The current v1
`corrections` field accepts only non-empty strings, and a passing verdict
requires an empty list. D3S-202 plans to distinguish blocking and advisory findings
and allow advisory findings on a passing verdict.
_Avoid_: issue, comment, note

<!-- /coderabbit-ai-generated:v1 -->

**Correction**:
A blocking finding: work DeepSeek must do before the task can pass.
_Avoid_: fix request, advisory correction

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:b35d17ca13af5bcc799fc422d11a29185971b37783b6d82b1bab78c4dff5544a -->

**Advisory finding**:
In the D3S-202 plan, a non-blocking finding recorded in the acceptance comment
that does not require rework.
_Avoid_: nit, advisory correction, suggestion

<!-- /coderabbit-ai-generated:v1 -->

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

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:4604682273c06f54b2b3fe666ffe2664c280c0028150f67fa3b3db7e423733c6 -->

**Follow-up issue**:
In the D3S-204 plan, a new Linear issue the manager would draft for an escalated
task, starting from that task's last output commit and scoped to its open
corrections. Each escalated issue can have at most one follow-up with its own base
and approval, preserving the original attempt count.
_Avoid_: retry, re-run, new revision

<!-- /coderabbit-ai-generated:v1 -->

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
