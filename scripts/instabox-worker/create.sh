#!/usr/bin/env bash
# Creates the instabox worker box (docs/plans/instabox-worker.md). Run by hand with the
# owner present, never by orca.yaml or a coordinator turn. The box lives in the worker
# org, which holds no Secrets; the create also refuses Secrets and Vault delivery, so a
# mistake in either place alone cannot put a credential on the box.
# Needs INSTABOX_API_KEY (the worker org's scoped key) and INSTABOX_WORKER_ORG.
# Stdout: instabox's create JSON. Progress: stderr.
set -euo pipefail

die() { printf '[instabox-worker] error: %s\n' "$*" >&2; exit 1; }

org="${INSTABOX_WORKER_ORG:?set INSTABOX_WORKER_ORG to the worker org (it must hold no Secrets)}"
box="${INSTABOX_WORKER_BOX:-orca-cmw-worker}"
snapshot="${INSTABOX_WORKER_SNAPSHOT:-orca-cmw-base}"
case "$box" in orca-cmw-?*) ;; *) die "worker box names start with orca-cmw-: $box" ;; esac
command -v instabox >/dev/null 2>&1 || die "missing command: instabox"

exec instabox create --org "$org" --name "$box" --snapshot "$snapshot" \
  --vcpus 4 --mem-mib 8192 --auto-suspend 15m \
  --secrets none --no-vault --json
