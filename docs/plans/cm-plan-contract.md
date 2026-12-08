# cm-plan-contract skill

Manual manager change, dispatched to a Claude worker through Orca on 2026-12-09
(`docs/policies/superpowers.md`, "Manual manager changes"). Adds one project skill and
its test; no manager code changes.

## Inferred purpose

The owner did not state it. **Inference:** the skill covers the planning phase of a
Linear task, where Claude turns a queued task into the plan contract and records it with
`record_plan` (`author: claude`). Sources:

- `docs/policies/superpowers.md`, "Phase mapping": the two planning rows
  (`brainstorming` non-interactive, then `writing-plans` into the plan contract).
- `docs/policies/workflow.md`, "Phase gates" step 1.
- `docs/contracts/v1.md`, the `plan` row, and `contracts/v1/plan.schema.json`.
- `contract_master/manager.py` `record_plan`, `_owned`, `_binding`, `pin_context`.

**Goal:** give Claude one procedure for a plan that the manager accepts and that a
DeepSeek worker can follow, with each refusal named by its real error text.

**Non-goals:** a new gate in `contract_master/`; writing Linear issues; rework
corrections (`superpowers:systematic-debugging` owns those); person-led contract-master
changes, which plan in `docs/plans/`; wiring the skill into the coordinator prompt.

## What the code adds to the policy wording

Checked against the code and a throwaway test on `8f2506b`:

- A recorded plan is final. `record_plan` runs only in `planning` and no transition
  returns there (`phases.py`), so `revision` is 1 for every task.
- The task envelope has no goal, description or comments (`manager.py` `envelope`), so
  the plan steps must carry what DeepSeek needs.
- `documentation_sources` must repeat the registry's `dependency_versions` key and value
  exactly (for example `node`, `24.22.2`), not a Context7 library ID.
- The manager checks no step content: not test-first order, files, check IDs, scope or
  superpowers version. Those rest on Claude.
- Every context bundle failure reports `Missing or corrupted required context`.

## Approaches

1. **Chosen: project skill in `.claude/skills/cm-plan-contract/`.** Loads only in
   planning and sits next to `cm-completion` and `cm-trust-review`.
2. More text in `docs/operations/coordinator-prompt.md`. Rejected: loaded every turn,
   and a chat-session planner does not read it.
3. Stricter plan schema or `record_plan` checks. Rejected here: it changes policy and
   contract behavior, which this task does not ask for.

## Steps

1. Test first: `tests/test_skill_cm_plan_contract.py` asserts the frontmatter, the
   500-line limit, the required terms, every `plan.schema.json` required field, that each
   quoted refusal exists in the manager source, and that nothing returns to `planning`.
   It fails before the skill is written.
2. Write `.claude/skills/cm-plan-contract/SKILL.md`, each rule citing its source.
3. Run `python3 -m unittest discover -s tests -v`.
4. Open one PR; it merges under the governance rules.

The `superpowers:writing-skills` pressure scenarios were not run: the dispatching task
forbids subagents. The test above is the only automated evidence.

## Open questions

Left to the owner. The skill states no rule on these.

1. **Posting a planning question.** `superpowers.md` requires a missing-information
   comment through the outbox, but no CLI command posts a free-form comment
   (`__main__.py` `COMMANDS`). `handoff` queues one prefixed `HANDOFF`. Is that the
   intended comment, or should the manager gain a command?
2. **Revising a recorded plan.** The contract has `revision` and `workflow.md` says
   material scope changes return to planning, yet a plan can be replaced only by a new
   task for a new issue revision. Is a same-task replan intended?
3. **Library identity.** `context-and-security.md` says to resolve Context7 IDs;
   `record_plan` compares `library_id` with registry keys such as `node`. Should the
   registry use Context7 IDs, or the field keep the registry key?
4. **Registered and installed versions differ.** The policy says to read lockfiles
   first; the manager accepts only the registered version. What should the plan do?
5. **No test location in scope.** `superpowers.md` asks for a test to write first, but
   some scopes hold no tests (contract-master allows only `docs/knowledge`).
6. **Which reviewed commit to bundle** when `reviewed_master_commits` lists several.
7. **Duplicate names.** `AGENTS.md` is both a pinned shared file and a target entry
   point; `read_documents` holds one string for both.
8. **Superseding a task that never dispatched.** `supersede` asks for Orca settlement
   evidence; the docs do not say what that is for a task still in `planning`.
9. **Coordinator prompt.** Should it name this skill, as it names `cm-completion`?
