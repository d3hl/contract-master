# subscription-tracker planning lessons

Read when planning a subscription-tracker task. It was a `bd remember` memory until
2026-12-09 (`docs/plans/coordinator-token-reduction.md`, D4).

## Migrations are pinned by a test

`tests/db/repo.test.ts` asserts that `PRAGMA user_version` equals the migration count
(around lines 291, 362 and 367). An issue that appends a migration must include that
file in `allowed_scope`, or the registered test check cannot pass (D3S-149 attempt 1,
2026-11-29).
