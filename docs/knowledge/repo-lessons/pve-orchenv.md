# pve-orchenv planning lessons

Read when planning a pve-orchenv task. Each lesson came from a failed attempt or a
live-host fault; it was a `bd remember` memory until 2026-12-09
(`docs/plans/coordinator-token-reduction.md`, D4).

## Ansible link tasks: mode chmods the target

`ansible.builtin.file` with `state: link` and `mode` follows the link by default and
chmods the **target**. On D3S-158, mode 0777 on runtime links would have made
node/npm/npx/opencode world-writable. Plans must not require `mode` on link tasks;
test instead that link targets keep root-only write.

## The lint check installs no collections

The registered lint check installs no Ansible collections: `ansible/collections` is
gitignored, and ansible-lint does not read `ansible/requirements.yml`. Any
`community.*` or `ansible.posix` module in a statically imported task fails with
`syntax-check[unknown-module]` (D3S-168 attempt 1, `community.general.sefcontext`,
2026-12-05). The repository uses no `community.*` module; `vm_create.yml` names one
only in a comment. Plans use `ansible.builtin` modules (for example `command` with
`semanage fcontext`), and workers run lint with `ansible/collections` absent.

## `ansible/worker.yml` is pinned by a test

`bootserver/answer/tests/test_pve_worker_vm.py::test_worker_playbook_shape` pins
`ansible/worker.yml`: one play, `roles == [worker_vm]`, and actions exactly
provision/start/destroy. An issue that changes `ansible/worker.yml` must include
that test file in `allowed_scope`, or the registered test check cannot pass
(D3S-158 attempt 1, 2026-12-03).

## worker_host: unpacked runtimes need read and traverse

`unarchive` keeps the vendor tarball's modes. Orca 1.4.281 ships `resources/` as
0700, so a mode that only removed write (`go-w`) left the worker unable to read
`app.asar` (orca-worker exit 1, D3S-164, 2026-12-04). Plans that unpack a runtime for
a non-root service grant read and traverse (`go+rX`) and test that the service user
can read its entry files.

## worker_host: SELinux blocks running a runtime under /var/lib

Observed 2026-12-05, after PR #13 (`63b9b0e`): `orca-worker.service` failed with
`203/EXEC` "Permission denied". The unpacked orcad node runtime under
`/var/lib/orca-worker/orca-serve/orcad-artifacts/*/runtimes/*/bin/node` is labelled
`var_lib_t`, and SELinux (Enforcing, dontaudit, so no AVC is logged) stops systemd
services (`init_t`) from running `var_lib_t` files. Capabilities, `noexec` and modes
were ruled out. Proof: `chcon -t bin_t`, then `systemd-run -p User=worker node
--version` returned 0. The configure step's `runuser` check misses it because the
admin shell is unconfined. The fix needs a persistent `sefcontext` `bin_t` rule with
`restorecon`, and a `systemd-run` check in the service context during configure.
Check the current role before planning; a later task may already carry the rule.
