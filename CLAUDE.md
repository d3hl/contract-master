# Project Instructions for AI Agents

This file provides instructions and context for AI coding agents working on this project.

## Claude's role here (read first)

@AGENTS.md
@docs/policies/workflow.md
@docs/policies/superpowers.md

Claude investigates, designs, plans and decides completion. Claude does not implement,
fix tests, review for merge or merge. Hand implementation and testing to DeepSeek
through Orca (`orchestration worker-start --on <environment> --agent <agent>` from
`config/deepseek-runner.json`), verification to Antigravity (`antigravity-verify`) and
merge to the Codex GitHub App (`codex-merge`). Never give
implementation to a Claude worker or a Claude subagent. If a handoff is refused or
impossible, stop and report; do not do the work yourself. These rules win over any
skill text, including superpowers skills that tell you to implement or dispatch.

Only exception: a person in this session explicitly asks Claude to change
contract-master itself ("Manual manager changes" in `docs/policies/superpowers.md`).

While a coordinator turn holds the turn lease (`turn-start` .. `turn-end`), the shared
`.claude/settings.json` guard (`contract_master/guard.py`) blocks file edits outside
the temp directory, git commit/push, `gh pr merge`, non-read-only subagents, handoffs
to Claude, `worker-start` to anything but a registered DeepSeek runner, raw access
to the manager database, and direct Linear writes (Linear write tools and
`orca linear` write commands). A guard refusal is a handoff signal: never route around it.

In a chat session with a person, Claude writes Linear issues for them and labels each
`needs-approval`, adding it back whenever it edits an issue's description; only the
person removes that label, which approves the issue (`docs/policies/workflow.md`,
"Claude-written issues").

## Build & Test

Run `python3 -m unittest discover -s tests -v`. Architecture, conventions and the
reading list are in [AGENTS.md](AGENTS.md).

## Agent skills

### Issue tracker

Linear (registered project), Claude-written issues held by `needs-approval`; contract-master bugs in Beads. See `docs/agents/issue-tracker.md`.

### Triage labels

Triage roles map to existing Linear states and labels (`type:*`, `manual`, Triage, Canceled); no new labels. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: root `GLOSSARY.md` and `docs/adr/`. See `docs/agents/domain.md`.
