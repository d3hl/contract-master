# HANDOFF — current state (2026-12-07)

Only what is true now. Dated history is in [history.md](history.md); per-task HANDOFF
lives in Linear and the manager database.

## Running

- Coordinator: automation `c0e63d16-…` on ntnsg-rh3, enabled, `0 12 * * *` SGT,
  agent `claude` ([orca.md](orca.md)). `doctor`: no blockers; outbox fully delivered.
- Workers: DeepSeek via OpenCode `opencode2` on `alma-worker` ([worker host](worker-host.md)).
- Verification: Antigravity (`antigravity-verify`); the `d3hl-codex` App approves and merges.

## Open blockers

- None for the coordinator.
- Manager records for D3S-166 (`awaiting_review`) and D3S-169 (`planning`) stay active,
  blocked "Issue is closed"; both issues are Done. D3S-179 adds the settle path.
- Governance record `d3hl/contract-master#70` is `escalated` (the owner merged the PR on
  2026-11-25); escalated records are final for automation.
- Ownership rows of finished tasks are kept; reconcile before any cleanup.

## Owner actions

- D3S-160 is In Progress but carries `needs-approval`: approve or close it.
- Before cancelling the Codex subscription: move or disable the enabled automations
  still on Codex (Docs upkeep `30bb32b9`, Intake desk `8c4e078c` and `10891a78`,
  Owner briefing `1595e58f`), and update target repositories' `AGENTS.md` wording.
- corp-integrated-dashboard is still on phase A protection; phase B is the owner's call.

## Rollback deadline

- RH1 rollback window ends **2026-12-20**: `sudo systemctl enable --now d3-worker-orca`
  on RH1 and `systemctl --user enable --now rh1-d3-tunnel` on RH3, then the
  [cutover plan](../plans/cutover-alma-worker.md). After it, plan step 5 only on the owner's word.

## Next action

- I-3 Wave 1: merge the D3S-175 and D3S-176 PRs, then D3S-177. Wave 2: D3S-178, then D3S-179.
