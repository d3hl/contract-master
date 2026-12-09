# HANDOFF — current state (2026-12-09)

Only what is true now. Dated history is in [history.md](history.md); per-task HANDOFF
lives in Linear and the manager database.

## Running

- Coordinator: automation `c0e63d16-…` on ntnsg-rh3, enabled, `0 12 * * *` SGT,
  agent `claude` ([orca.md](orca.md)). `doctor`: no blockers; outbox fully delivered.
- Workers: DeepSeek via OpenCode `opencode2` on `alma-worker` ([worker host](worker-host.md)).
- Verification: Antigravity (`antigravity-verify`); the `d3hl-codex` App approves and merges.

## Open blockers

- None for the coordinator.
- Governance record `d3hl/contract-master#70` is `escalated` (the owner merged the PR on
  2026-11-25); escalated records are final for automation.
- Ownership rows of finished tasks are kept; reconcile before any cleanup.

## Owner actions

- Before cancelling the Codex subscription: move or disable the enabled automations
  still on Codex (Docs upkeep `30bb32b9`, Intake desk `8c4e078c` and `10891a78`,
  OrcaUP `5a884f94`, Owner briefing `1595e58f`, Security check `1136b77f`), and update
  target repositories' `AGENTS.md` wording.
- corp-integrated-dashboard is still on phase A protection although `d3hl-codex` has
  merged there (PR #12, 2026-11-26); phase B is the owner's call.

## Rollback deadline

- RH1 rollback window ends **2026-12-20**: `sudo systemctl enable --now d3-worker-orca`
  on RH1 and `systemctl --user enable --now rh1-d3-tunnel` on RH3, then the
  [cutover plan](../plans/cutover-alma-worker.md). After it, plan step 5 only on the owner's word.

## Next action

- I-3 is complete: D3S-175 to D3S-179 and D3S-181 are merged (#102, #103, #105–#108).
- Coordinator token plan ([plan](../plans/coordinator-token-reduction.md)): phases 1–3
  are merged (#119–#125; D5 stops at `turn-brief`). Phase 4 (D1) is next: run 2
  coordinator turns with `--effort medium` on Opus 5.5, compare with the Phase 0
  baseline, then keep or revert and record it in `config/orca-automation.json` `notes`.
