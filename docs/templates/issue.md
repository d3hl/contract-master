# Executable issue template

This file is the specification of the `contract-master` machine block. The Linear
workspace holds the matching issue templates that people and Claude fill in:

| Linear template | Use | Machine block |
|---|---|---|
| **Executable Task** | One bounded task that intake may queue | Required |
| **Feature Parent** | Tracking parent; its children carry the work | Never |
| **Bug Report** | Intake form for a reproducible bug; not queued itself | None: Claude turns it into an Executable Task |

Any other Linear issue template is not part of this workflow. When this file and
a Linear template disagree, this file wins; correct the Linear template.

Add human-readable requirements, non-goals, priority and acceptance details above
the machine block. Use actual Linear blocking relations for dependencies; do not
encode a hidden dependency list in prose or grant permissions through this block.
Feature parents are tracking items and need no executable block. Intake treats an
issue as a tracking parent only once it has children, so create the child issues
before removing `needs-approval` from a Claude-written parent.

For a repository whose registry entry sets `linear_label`, apply exactly that one
`repo:<name>` label; it must match the block's `repo_id`
([repository labels](../onboarding/repositories.md#repository-labels)).

Claude writes issues from a chat with a person and adds the `needs-approval` label to
each one. The issue is held until a person removes that label; Claude never removes it.

The block below is illustrative and fails validation as written. Replace the base
SHA placeholder with a **real full commit**
and scope/check IDs with registered values. Ordinary incomplete prose remains
unqueued until clarified; no agent invents the missing fields.

```contract-master
{
  "repo_id": "d3hl/contract-master",
  "base_commit": "<replace with a real full 40-character commit SHA>",
  "goal": "Document one verified reusable workflow fact",
  "allowed_scope": ["docs/knowledge"],
  "acceptance_criteria": ["The note includes a reproducible check and primary source link"],
  "required_checks": ["unit"]
}
```

Identity, project, parent kind, status and dependency facts are supplied by current
Linear reads. These fields are forbidden inside the block. The manager resolves
only registered check IDs; issue content cannot introduce command strings.
