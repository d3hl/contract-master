#!/usr/bin/env bash
# Orca recipe `create`: one instabox sandbox per workspace, reached over SSH.
# Idempotent per ORCA_VM_INSTANCE_ID (the box name derives from it).
# Stdout: one recipe-result JSON object. Progress: stderr.
source "$(dirname "${BASH_SOURCE[0]}")/instabox-lib.sh"
require_cmd instabox python3 ssh

instance_id="${ORCA_VM_INSTANCE_ID:?ORCA_VM_INSTANCE_ID is not set (run through Orca or set it)}"
snapshot_id="$(json_value snapshotId)"
[ -n "$snapshot_id" ] || die "state has no authenticated snapshotId; run instabox-base-snapshot.sh, then instabox-base-auth.sh start/finish"
repo_url="$(json_value repoUrl https://github.com/d3hl/contract-master.git)"
repo_ref="$(json_value repoRef main)"
project_root="$(json_value projectRoot /data/home/contract-master)"
secrets="$(json_value secrets GH_TOKEN)"

name="$(box_name_for_instance "$instance_id")"
created_here=0
cleanup() {
  local rc=$?
  if [ $rc -ne 0 ] && [ "$created_here" = 1 ]; then
    log "create failed; removing $name"
    instabox rm --yes "$name" >/dev/null 2>&1 || log "could not remove $name; remove it by hand"
  fi
}
trap cleanup EXIT

if box_exists "$name"; then
  log "reusing $name"
  state="$(box_field "$name" 'd.get("state")')"
  case "$state" in
    suspended|paused) instabox resume "$name" >/dev/null ;;
    stopped) instabox start "$name" >/dev/null ;;
  esac
else
  log "creating $name from snapshot $snapshot_id"
  created_here=1
  instabox create --name "$name" --snapshot "$snapshot_id" --no-vault --secrets "$secrets" \
    --meta "orca-recipe=${ORCA_RECIPE_ID:-instabox}" --meta "orca-instance=$instance_id" --json >/dev/null
fi
box_id="$(box_field "$name" 'd.get("id")')"
[ -n "$box_id" ] || die "instabox has no box named $name"

identity="$(prepare_identity "$box_id")"
# After prepare_identity: its `instabox ssh-cert` writes the CA file check_known_hosts names.
check_known_hosts
remote_sync='set -euo pipefail
export GIT_TERMINAL_PROMPT=0
if [ ! -d "$project_root/.git" ]; then
  git clone --quiet "$repo_url" "$project_root"
fi
cd "$project_root"
git fetch --quiet origin "$repo_ref"
if [ -z "$(git status --porcelain)" ]; then git checkout --quiet -B "$repo_ref" FETCH_HEAD; fi
git rev-parse --short HEAD'
log "syncing $repo_url@$repo_ref into $project_root"
ssh_box "$box_id" "$identity" "$(printf 'project_root=%q repo_url=%q repo_ref=%q bash -lc %q' \
  "$project_root" "$repo_url" "$repo_ref" "$remote_sync")" >&2

trap - EXIT
emit_connection "$box_id" "$name" "$identity" "$project_root"
