# Codex fallback verifier

Manual manager change made by the owner with Claude (2026-12-12). A human merges it,
because Antigravity's quota is out and it cannot review its own replacement.

## Why

Antigravity is the only independent verifier. When its quota runs out,
`antigravity-verify` returns `deferred` and every task and governance PR waits in
verification until the quota resets, which can take days for the weekly limit. Codex
(OpenAI models) is independent of Claude, which plans and decides completion, and of
DeepSeek, which implements. The contracts already accept `author: codex`. A fallback
keeps the gates and removes the wait.

## Decisions (owner, 2026-12-12)

| Question | Decision |
|---|---|
| Model | `gpt-6-luna`, `model_reasoning_effort=high`, fixed in code. The owner first chose `gpt-6.1-sol`; Codex refuses it on a ChatGPT sign-in, so the owner switched to `gpt-6-luna` |
| Trigger | Only when `antigravity-verify` returned `deferred` in the same turn. "Not signed in" still escalates, and other agy failures still raise |
| Guard | Block raw `agy` and raw `codex exec` during a coordinator turn; the two wrappers stay allowed |
| Proof | Supervised D3S-173 proof before the coordinator uses it |

## Design

### `codex-verify` command

`python3 -m contract_master codex-verify CHECKOUT PROMPT SCHEMA OUTPUT`, in a new
`contract_master/codex_verify.py`. Same shape as `antigravity.py`, and it never writes
to the manager:

1. Reuse the checkout check: the checkout must be outside the temp directory and be a
   clean git checkout. Move `_check_checkout` to a shared helper, or import it from
   `antigravity.py`; don't copy it.
2. Run one fixed argv with stdin closed and a timeout (2400 s, the same as agy):
   `codex exec --sandbox read-only --ephemeral --model gpt-6-luna
   -c model_reasoning_effort=high --output-schema <schema> -o <tmp file> -C CHECKOUT
   <prompt text>`. No approval-bypass flag, no `--dangerously-bypass-approvals-and-sandbox`,
   no profile. The prompt is passed as one argv word, never through a shell. The proof
   confirms each flag on codex-cli 0.175.0.
3. Quota: if `codex exec` fails with a usage-limit, rate-limit or quota error, return
   `{"outcome": "deferred", "reason": "Codex quota: ..."}`. Match on the exit status
   plus the error text (stderr, or the error event when `--json` is used). Any other
   failure, a timeout, or a missing or non-JSON last message raises `ContractError`.
4. Read the last message as JSON and require an object whose `author` is `"codex"`.
   Then validate it with the manager's own validator (`contracts.validate`) against the
   contract that SCHEMA names (`verification-result` or `governance-verification`). Only
   a valid result is written to OUTPUT. Return
   `{"outcome": "verdict", "verdict": ..., "output": ...}`.
5. Strict structured output: `--output-schema` uses OpenAI strict mode, which may reject
   value constraints such as `minLength`, `uniqueItems` or `pattern`. The structure of
   both contracts already fits strict mode (every object lists all its properties as
   required, with `additionalProperties: false`). So the wrapper always passes Codex a
   copy in the temp directory with only the structure, and with `author` narrowed to
   `codex`. Step 4 still enforces the real contract, so the copy can never lower the bar.
   *Changed while implementing:* the plan first derived the copy only if the proof
   showed it was needed. Always deriving it is simpler and keeps one path.

Register it in `__main__.py` next to `antigravity-verify`, with the same argument names.

### Coordinator sequence

Changes to step 5 of "Independent verification" in `docs/operations/orca.md`:

- `antigravity-verify` → `verdict`: submit, as today.
- `antigravity-verify` → `deferred`: in the same turn, run `codex-verify` with the
  same checkout, the same filled prompt (with Codex's verifier name and author) and
  the same schema.
  - `verdict`: submit OUTPUT with `verify` or `review-verify` as usual. Record in
    HANDOFF that Codex verified because Antigravity deferred.
  - `deferred`: record HANDOFF (both verifiers out of quota) and leave the task or
    record in verification for the next turn. This is not a verdict, not an attempt
    and not an escalation.
  - Error: handled the same way as an Antigravity error today.
- Antigravity is tried first again on every turn. A Codex verdict counts exactly like
  an Antigravity verdict: the two-attempt cap, the escalation after a second unresolved
  verification, the moved-head reset and `codex-merge`/`review-merge` don't change.
- Never run `agy` or `codex exec` directly in a turn (the guard now enforces this).

`docs/operations/coordinator-phases.md`: "Governance" and "Verification" name the
fallback in one sentence each and point to orca.md for the details.

### Prompt

`docs/operations/verifier-prompt.md` stays one checklist, with two placeholders:
`{verifier}` (Antigravity or Codex) and `{author}` (`antigravity` or `codex`). The title
and the opening line become verifier-neutral. The checklist itself does not change, so
the benchmarked behaviour is kept.

### Guard

In `contract_master/guard.py`, during an active turn lease, refuse a Bash segment
whose command is `agy`, or `codex` with `exec`, its alias `e`, or `review` among its
words, which are the non-interactive model runs (after the same prefix stripping the
guard already does: env assignments, `timeout`, absolute paths). `codex --version` and
`codex login status` stay allowed.
The refusal names `antigravity-verify` and `codex-verify`. The wrappers start these
tools as Python subprocesses, not as Bash segments, so they are unaffected. Refusal
texts that say "verification to Antigravity" also mention the Codex fallback.

### Unchanged

- `contracts/v1` (already `codex | antigravity`), the registry, `verification_runner`
  and readiness/`doctor`: Codex is a coordinator-side fallback, not a registered role.
- `verify`, `review-verify`, `merging.py`. GitHub text becomes "Independent verification
  (Codex) passed" through the existing `verification_title(author)`.

## Steps (test first)

1. `tests/test_codex_verify.py`, written before the module. It uses a fake runner,
   like `tests/test_antigravity.py`, and covers:
   - The exact argv: read-only sandbox, fixed model and effort, `--ephemeral`,
     `--output-schema`, `-C`, stdin closed, and no bypass flag.
   - A temp-dir checkout and a dirty checkout are refused before Codex runs.
   - A quota or rate-limit failure returns `deferred` and writes no OUTPUT.
   - Another failure, a timeout or non-JSON output raises `ContractError`.
   - The verdict is written only when `author == "codex"` and the contract validates.
     A wrong author or a contract violation raises and leaves OUTPUT unwritten.
   - Both schemas (task and governance) work.
2. Implement `codex_verify.py`, share the checkout check, and register the command.
3. `tests/test_guard.py`: during a lease, `agy ...`, `codex exec ...`,
   `timeout 60 /home/x/.local/bin/codex exec ...` and `FOO=1 agy ...` are blocked.
   Both wrappers stay allowed. Outside a lease nothing changes. Flip the current
   `codex exec review` allowance. Then change the guard.
4. Docs: orca.md step 5, coordinator-phases.md, verifier-prompt.md placeholders,
   and the HANDOFF note on the Codex subscription (below). `tests/test_docs.py` gets
   assertions that orca.md and coordinator-phases.md name `codex-verify`, and that a
   Codex quota failure defers without spending an attempt.
5. A `review-verify` and a `verify` test with an `author: codex` verdict, to pin that
   the manager accepts it (no code change expected).
6. `python3 -m unittest discover -s tests -v` passes.
7. Supervised proof, run by the owner with Claude outside a turn: `codex-verify`
   re-verifies D3S-173 and must return `rework` on `ee140a47…` (the "prints model
   names" sentence) and `pass` on `04c69f9a…`. Each run uses the unit check results
   from `inspect-checkout` at that commit. Record the argv, the flags confirmed, whether
   strict mode needed the derived schema, the run time and the verdicts in
   `docs/operations/runner-verification.md`. The coordinator uses the fallback only
   after the proof passes.

## Proof result (2026-12-12): failed

`codex-verify` with `gpt-6-luna` at high effort returned `pass` on `ee140a4` (it missed
the "prints model names" sentence) and `rework` on `04c69f9`. That rework said a
positive model count does not prove a key is in use, which is a fair nuance but not
the proof's defect. The plumbing worked: strict mode accepted the structure-only
schema, both results passed the real contract with `author: codex`, each run took
about 1 minute, and the checkouts stayed clean. The fallback stays inactive (orca.md
step 6) until a proof passes. Details are in
[runner verification](../operations/runner-verification.md#codex-fallback-verifier-proof-2026-12-12).

## Non-goals

- Making Codex the primary verifier, or picking a verifier by cost or speed.
- A Codex quota pre-check. Codex has no quota-free usage probe like `agy usage`, so
  the wrapper relies on the error at run time.
- Registry, contract or merge changes. Renaming `codex-merge`/`codex-verification`.

## Anti-goals (a failure even if it works)

- Claude or DeepSeek producing a verdict, or the coordinator running `codex exec`
  with a write-capable sandbox or a bypass flag.
- A Codex quota failure counted as an attempt, a verdict or an escalation.
- A verdict written without passing the real contract, or with an author other
  than `codex`.
- Falling back to Codex to hide an Antigravity sign-in or tool failure.

## Risks

- **The Codex subscription.** HANDOFF still plans to cancel it. This fallback works
  only while it stays. Step 4 updates that HANDOFF item: cancelling the subscription
  removes the fallback, so remove this plan's coordinator step first.
- **Quota text.** The usage-limit wording in Codex errors can change between CLI
  versions. Unknown errors raise rather than defer, which fails closed: the turn
  stops for a person instead of passing a task.
- **Shared quota.** Docs upkeep and Intake desk still run on Codex and use the same
  quota.

## Version

codex-cli 0.175.0, signed in through ChatGPT, on the coordinator host.
