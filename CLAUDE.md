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
to Claude, `worker-start` to anything but a registered DeepSeek runner, and direct
Linear writes (Linear write tools and `orca linear` write commands). A guard
refusal is a handoff signal: never route around it.

In a chat session with a person, Claude writes Linear issues for them and labels each
`needs-approval`, adding it back whenever it edits an issue's description; only the
person removes that label, which approves the issue (`docs/policies/workflow.md`,
"Claude-written issues").

<!-- BEGIN BEADS INTEGRATION v:1 profile:minimal hash:1105d646 -->
## Beads Issue Tracker

This project uses **bd (beads)** for issue tracking. Run `bd prime` to see full workflow context and commands.

### Quick Reference

```bash
bd ready              # Find available work
bd show <id>          # View issue details
bd update <id> --claim  # Claim work
bd close <id>         # Complete work
```

### Rules

- Use `bd` for ALL task tracking — do NOT use TodoWrite, TaskCreate, or markdown TODO lists
- Run `bd prime` for detailed command reference and session close protocol
- Use `bd remember` for persistent knowledge — do NOT use MEMORY.md files

**Architecture in one line:** issues live in a local Dolt DB; sync uses `refs/dolt/data` on your git remote; `.beads/issues.jsonl` is a passive export. See https://github.com/gastownhall/beads/blob/main/docs/core-concepts/sync-concepts.md for details and anti-patterns.

## Agent Context Profiles

The managed Beads block is task-tracking guidance, not permission to override repository, user, or orchestrator instructions.

- **Conservative (default)**: Use `bd` for task tracking. Do not run git commits, git pushes, or Dolt remote sync unless explicitly asked. At handoff, report changed files, validation, and suggested next commands.
- **Minimal**: Keep tool instruction files as pointers to `bd prime`; use the same conservative git policy unless active instructions say otherwise.
- **Team-maintainer**: Only when the repository explicitly opts in, agents may close beads, run quality gates, commit, and push as part of session close. A current "do not commit" or "do not push" instruction still wins.

## Session Completion

This protocol applies when ending a Beads implementation workflow. It is subordinate to explicit user, repository, and orchestrator instructions.

1. **File issues for remaining work** - Create beads for anything that needs follow-up
2. **Run quality gates** (if code changed) - Tests, linters, builds
3. **Update issue status** - Close finished work, update in-progress items
4. **Handle git/sync by active profile**:
   ```bash
   # Conservative/minimal/default: report status and proposed commands; wait for approval.
   git status

   # Team-maintainer opt-in only, unless current instructions forbid it:
   git pull --rebase
   git push
   git status
   ```
5. **Hand off** - Summarize changes, validation, issue status, and any blocked sync/commit/push step

**Critical rules:**
- Explicit user or orchestrator instructions override this Beads block.
- Do not commit or push without clear authority from the active profile or the current user request.
- If a required sync or push is blocked, stop and report the exact command and error.
<!-- END BEADS INTEGRATION -->


## Build & Test

_Add your build and test commands here_

```bash
# Example:
# npm install
# npm test
```

## Architecture Overview

_Add a brief overview of your project architecture_

## Conventions & Patterns

_Add your project-specific conventions here_
