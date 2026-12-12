# instabox worker: one long-lived paired box, in an org without Secrets

DeepSeek work can run on an instabox **worker box** as a second runner next to
`alma-worker`. The worker box is one long-lived sandbox that runs `orca serve` and is
paired with the coordinator as a saved environment, exactly like `alma-worker`, so the
existing runner kind, guard rule and dispatch (`worker-start --on <environment>`) apply
unchanged. It is created with the instabox CLI in a separate instabox org that holds
no Secrets, and the coordinator's instabox API key belongs to that org alone, so no
key on the coordinator can attach the owner's GitHub Secret to it.

## Considered options

- **A box per task through an Orca per-workspace recipe** (chosen first): the
  strongest isolation, but Orca 1.4.304 provisions a recipe workspace only from the
  desktop composer, never from the CLI, so a coordinator turn cannot create one.
- **A box per task, created with the instabox CLI and paired per task**: possible
  with today's CLI, but every task would install and pair an Orca server and unpair
  it again, and the guard would need a rule for short-lived environments.
- **Waiting for a CLI recipe command in Orca**: no date.

Revisit the per-task box when Orca can provision a recipe workspace from the CLI.

## Consequences

- State survives between tasks on the worker box, as on `alma-worker`, so the worker
  box needs in-host isolation and the same kind of probe `alma-worker` passed.
- Keeping Secrets out rests on the separate org, not on create flags; worker creates
  still pass `--secrets none --no-vault`.
