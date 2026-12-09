#!/usr/bin/env bash
# Bakes the OpenCode sign-in into a second snapshot layer. Run by hand, in two steps:
#   instabox-base-auth.sh start    boot the auth box from the base snapshot
#   (you)  instabox ssh <auth-box> -- opencode2 auth login     interactive, in your terminal
#   instabox-base-auth.sh finish   verify the sign-in, snapshot, remove the auth box
# Stdout: the state JSON (finish) or the login command (start). Progress: stderr.
source "$(dirname "${BASH_SOURCE[0]}")/instabox-lib.sh"
require_cmd instabox python3

step="${1:-}"
base_name="$(json_value baseName orca-cm-base)"
auth_box="${base_name}-auth"
source_snapshot="$(json_value baseSnapshotId)"
[ -n "$source_snapshot" ] || die "state has no baseSnapshotId; run instabox-base-snapshot.sh first"

case "$step" in
  start)
    box_exists "$auth_box" && die "box $auth_box already exists; run '$0 finish' or remove it"
    log "booting $auth_box from $source_snapshot"
    instabox create --name "$auth_box" --snapshot "$source_snapshot" --no-vault --secrets none \
      --meta purpose=orca-auth --delete-after 2h --json >/dev/null
    printf 'instabox ssh %s -- opencode2 auth login\n' "$auth_box"
    ;;
  finish)
    box_exists "$auth_box" || die "box $auth_box does not exist; run '$0 start' first"
    # Verify by provider name: `auth list` exits 0 even with no providers.
    providers="$(instabox exec "$auth_box" --timeout 60 -- 'opencode2 auth list 2>&1' || true)"
    required="$(json_value opencodeProvider OpenCode)"
    if ! printf '%s\n' "$providers" | grep -qE "^[[:space:]]*${required}[[:space:]].*stored"; then
      die "opencode2 has no stored '$required' sign-in on $auth_box; refusing to snapshot.
Run: instabox ssh $auth_box -- opencode2 auth login"
    fi
    log "stopping $auth_box and saving snapshot ${base_name}-authed"
    instabox stop "$auth_box" >/dev/null
    snapshot_id="$(instabox snapshot save "$auth_box" --name "${base_name}-authed" --json | python3 -c 'import json,sys
d=json.load(sys.stdin); print(d.get("id") or d.get("snapshot",{}).get("id",""), end="")')"
    [ -n "$snapshot_id" ] || die "could not parse the snapshot id; $auth_box is kept"
    instabox rm --yes "$auth_box" >/dev/null
    merge_state "$(python3 -c 'import json,sys; print(json.dumps({"snapshotId":sys.argv[1],"authSourceSnapshotId":sys.argv[2]}))' \
      "$snapshot_id" "$source_snapshot")"
    cat "$STATE_FILE"
    ;;
  *)
    die "usage: $0 start|finish"
    ;;
esac
