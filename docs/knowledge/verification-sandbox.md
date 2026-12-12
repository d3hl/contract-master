# Verification sandbox

Since D3S-154, the manager runs every registered check (`inspect-checkout`,
`review-inspect`, `run-checks`) under rootless bubblewrap. The design
and the rejected options are in [the plan](../plans/verification-sandbox.md). Code:
`contract_master/sandbox.py`, `egress.py`, `sandbox_relay.py` and `evidence.py`.

## What a check sees

| Inside | Source |
|---|---|
| `/work` (read-write) | A throwaway `git init` + `git fetch <checkout> HEAD` clone of the exact commit, one per check, so checks can't affect each other or the verifier's checkout |
| `/usr`, `/bin`, `/lib*`, `/sbin` (read-only) | The host's toolchains (`python3.12`, `node`/`npm`, `ansible`) |
| `/etc` | Only `sandbox.ETC`: `alternatives`, `crypto-policies`, `group`, `hosts`, `ld.so.cache`, `localtime`, `nsswitch.conf`, `passwd`, `pki`, `ssl` |
| `/tmp`, `/home/sandbox` | Empty tmpfs; `HOME=/home/sandbox` |
| `/run/cm/proxy.sock` | The manager's allowlist proxy |
| Environment | Only `sandbox.ENV`; `HTTPS_PROXY` and `HTTP_PROXY` are `http://127.0.0.1:3128`; `NO_PROXY` covers loopback, which is the sandbox's own |

The check gets its own user, PID, IPC, UTS, cgroup and network namespaces (loopback
only). It runs with no capabilities, no nested user namespaces (`--disable-userns`) and
`--new-session`. The host home, `.state/`, `/run/user` (agent, D-Bus and 1Password
sockets) and the LAN are absent.

## Network

`sandbox_relay.py` listens on `127.0.0.1:3128` inside the sandbox and forwards to
`/run/cm/proxy.sock`. The proxy (`egress.Proxy`) runs on a thread of the manager command
and stops with it. It accepts only `CONNECT <host>:443` for `egress.ALLOWED_HOSTS`
(`registry.npmjs.org`, `pypi.org`, `files.pythonhosted.org`, `galaxy.ansible.com`). It
resolves the name itself, refuses it if any answer is not a global address, and connects
to the address it checked. `npm`, `pip` and `ansible-galaxy` honour the proxy variables.

## Reading the evidence

Each check's `evidence` starts with one line, for example:

    sandbox: bwrap 0.10.0; net: proxy registry.npmjs.org,pypi.org,files.pythonhosted.org,galaxy.ansible.com; refused: none; tree: clone <sha>

`refused:` lists each blocked `host:port` with its reason: `not allowlisted`,
`non-global address` or `unreachable`. A check that fails with a refused host most likely
needs a host outside the list. Adding one is a manual manager change made with the owner,
never a workaround in a coordinator turn.

## Failure

`Check sandbox unavailable: …` means `bwrap --version` or a probe run of `/usr/bin/true`
in the full sandbox failed, before any candidate code ran. Common causes: `bwrap`
missing, or unprivileged user namespaces turned off (`user.max_user_namespaces`).
Verification stops and the coordinator escalates. Nothing falls back to unsandboxed
checks.

To check by hand on the coordinator host:
`python3 -c "from contract_master.sandbox import Sandbox; print(Sandbox().probe())"`.
