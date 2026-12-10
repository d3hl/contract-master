# OpenCode provider keys live in opencode.db

Observed on OpenCode 2.1.4, 2026-12-06 (D3S-160 cutover to alma-worker).

## Behaviour

OpenCode 2.1.4 reads provider keys from its database `opencode.db`, table
`credential` (on alma-worker,
`/var/lib/orca-worker/data/opencode/opencode.db`). A key written to `auth.json` is
ignored without an error. This is observed behaviour of the installed binary; no
OpenCode document is claimed to state the storage location.

## Symptom

Without a stored key the worker silently runs on OpenCode's default model instead
of the pinned model (then `openrouter/deepseek/deepseek-v4.1-flash-1017`, since
2026-12-08 `opencode-go/deepseek-v4.1-flash`). The first
alma-worker probe reported `opencode/big-pickle`, and `opencode2 models` listed
only 12 `opencode/...` models; after the key was stored the same command listed
355 `openrouter/...` models.

## Storing the key

Store it with `opencode2 auth login` as `worker`, started in a directory the
worker account can read (`/var/lib/orca-worker`). Started from `/home/admin` the
login fails with `UnexpectedStatus: 500`, because `worker` cannot read that
directory. [worker host: provider key](../operations/worker-host.md#provider-key)
gives the full command. Do not copy a key or secret into this repository.

## Reproducible read-only check

```sh
sudo -u worker /usr/bin/env -C /var/lib/orca-worker -i HOME=/var/lib/orca-worker \
  XDG_CONFIG_HOME=/var/lib/orca-worker/config XDG_DATA_HOME=/var/lib/orca-worker/data \
  XDG_CACHE_HOME=/var/lib/orca-worker/cache XDG_STATE_HOME=/var/lib/orca-worker/state \
  PATH=/opt/orca-worker/bin:/usr/bin \
  opencode2 models | grep -cx 'opencode-go/deepseek-v4.1-flash'
```

The check prints only a model count, never a key. `1` means the key is in use and
the pinned model is available; `0` means OpenCode falls back to its default model;
other `opencode-go/` models do not count
([pve-orchenv PR #23](https://github.com/d3hl/pve-orchenv/pull/23),
[worker-vm.md around "Resume tasks only when this check prints `1`"](https://github.com/d3hl/pve-orchenv/blob/main/docs/worker-vm.md)).
A probe confirms it when the worker's session reports provider `opencode-go`.

A repository's own `.opencode/opencode.json` overrides this host pin. On 2026-12-08 a
contract-master worker still ran on `openrouter` for that reason while a pve-orchenv
worker on the same host ran on `opencode-go`; contract-master no longer carries one.

## Sources

- [worker host: provider key](../operations/worker-host.md#provider-key)
- [runner verification: alma-worker probe](../operations/runner-verification.md#alma-worker-probe-2026-12-06)
