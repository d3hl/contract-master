#!/usr/bin/env bash
# Shared helpers for the instabox per-workspace environment recipe.
# Sourced by the other scripts; never prints to stdout (stdout is reserved for
# each script's final JSON object).

set -euo pipefail

ORCA_VM_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
STATE_FILE="${INSTABOX_STATE_FILE:-$ORCA_VM_DIR/instabox-state.json}"
INSTABOX_SSH_DIR="${INSTABOX_SSH_DIR:-${XDG_CONFIG_HOME:-$HOME/.config}/instabox/ssh}"
INSTABOX_SSH_HOST="ssh.instabox.sh"
INSTABOX_SSH_PORT=2222
# instabox issues SSH certificates for at most 24 hours.
CERT_TTL_SECONDS=86400

log() { printf '[instabox-recipe] %s\n' "$*" >&2; }
die() { log "error: $*"; exit 1; }

require_cmd() {
  local c
  for c in "$@"; do command -v "$c" >/dev/null 2>&1 || die "missing command: $c"; done
}

# json_value <key> [fallback]: env var (upper-snake of key) wins, then state, then fallback.
json_value() {
  local key="$1" fallback="${2:-}" env_name value=""
  env_name="INSTABOX_$(printf '%s' "$key" | sed -E 's/([a-z0-9])([A-Z])/\1_\2/g' | tr '[:lower:]' '[:upper:]')"
  if [ -n "${!env_name:-}" ]; then
    printf '%s' "${!env_name}"; return
  fi
  if [ -f "$STATE_FILE" ]; then
    value="$(python3 -c 'import json,sys
d=json.load(open(sys.argv[1])); v=d.get(sys.argv[2], "")
print(v if v is not None else "", end="")' "$STATE_FILE" "$key")"
  fi
  printf '%s' "${value:-$fallback}"
}

# merge_state '<json object>': merges keys into the state file (non-secret wiring only).
merge_state() {
  python3 - "$STATE_FILE" "$1" <<'PY'
import json, os, sys
path, patch = sys.argv[1], json.loads(sys.argv[2])
state = json.load(open(path)) if os.path.exists(path) else {}
state.update(patch)
tmp = path + ".tmp"
with open(tmp, "w") as fh:
    json.dump(state, fh, indent=2)
    fh.write("\n")
os.replace(tmp, path)
PY
}

# box_name_for_instance <instance-id>: deterministic, sanitized, <= 63 chars.
box_name_for_instance() {
  local raw="${1:?instance id}" prefix
  prefix="$(json_value boxPrefix orca-cm)"
  # Orca instance ids already start with "orca-"; drop it so names read orca-cm-<id>.
  raw="$(printf '%s' "$raw" | tr '[:upper:]' '[:lower:]' | sed -E 's/[^a-z0-9-]+/-/g; s/^-+//; s/-+$//; s/^orca-//')"
  printf '%s' "${prefix}-${raw}" | cut -c1-63 | sed -E 's/-+$//'
}

# box_field <box> <python-expr on d>: reads one field of `instabox get --json`, "" when absent.
box_field() {
  instabox get "$1" --json 2>/dev/null | python3 -c 'import json,sys
try:
    d=json.load(sys.stdin)
except Exception:
    sys.exit(0)
if "error" in d:
    sys.exit(0)
v=eval(sys.argv[1], {}, {"d": d})
print("" if v is None else v, end="")' "$2" || true
}

box_exists() { [ -n "$(box_field "$1" 'd.get("id")')" ]; }

# check_known_hosts: system ssh (which Orca uses) must trust the instabox SSH CA.
check_known_hosts() {
  local kh="$HOME/.ssh/known_hosts"
  if ! grep -qF "[${INSTABOX_SSH_HOST}]:${INSTABOX_SSH_PORT}" "$kh" 2>/dev/null; then
    grep -qF "[${INSTABOX_SSH_HOST}]:${INSTABOX_SSH_PORT}" "$INSTABOX_SSH_DIR/known_hosts" 2>/dev/null ||
      die "instabox wrote no SSH CA to $INSTABOX_SSH_DIR/known_hosts; run instabox ssh-cert <box> and check instabox login"
    die "~/.ssh/known_hosts does not trust the instabox SSH CA. Add it once with:
  mkdir -p ~/.ssh && grep '^@cert-authority \\[${INSTABOX_SSH_HOST}\\]:${INSTABOX_SSH_PORT} ' '$INSTABOX_SSH_DIR/known_hosts' >> ~/.ssh/known_hosts"
  fi
}

# prepare_identity <box-id>: refreshes the box's SSH certificate and returns an
# identity path whose "<path>-cert.pub" sibling is that certificate, so plain
# `ssh -i <path>` (and Orca's relay) presents it without extra options.
prepare_identity() {
  local id="${1:?box id}" dir
  instabox ssh-cert "$id" --ttl "$CERT_TTL_SECONDS" >/dev/null
  [ -f "$INSTABOX_SSH_DIR/id_ed25519" ] || die "no instabox SSH key at $INSTABOX_SSH_DIR/id_ed25519"
  [ -f "$INSTABOX_SSH_DIR/$id-cert.pub" ] || die "instabox ssh-cert wrote no certificate for $id"
  dir="$INSTABOX_SSH_DIR/orca"
  mkdir -p "$dir"
  chmod 700 "$dir"
  ln -sfn "$INSTABOX_SSH_DIR/id_ed25519" "$dir/$id"
  ln -sfn "$INSTABOX_SSH_DIR/$id-cert.pub" "$dir/$id-cert.pub"
  printf '%s' "$dir/$id"
}

remove_identity() {
  local id="${1:?box id}"
  rm -f "$INSTABOX_SSH_DIR/orca/$id" "$INSTABOX_SSH_DIR/orca/$id-cert.pub"
}

# ssh_box <box-id> <identity> <command>: noninteractive system ssh, as Orca dials it.
ssh_box() {
  local id="$1" identity="$2"; shift 2
  ssh -p "$INSTABOX_SSH_PORT" -i "$identity" -o IdentitiesOnly=yes -o BatchMode=yes \
    -o StrictHostKeyChecking=yes -o ConnectTimeout=20 "$id@$INSTABOX_SSH_HOST" "$@"
}

# emit_connection <box-id> <box-name> <identity> <project-root>: the recipe result.
emit_connection() {
  python3 - "$@" <<'PY'
import json, sys
box_id, name, identity, root = sys.argv[1:5]
print(json.dumps({
    "schemaVersion": 1,
    "connection": {
        "type": "ssh",
        "projectRoot": root,
        "target": {
            "label": f"instabox {name}",
            "host": "ssh.instabox.sh",
            "port": 2222,
            "username": box_id,
            "identityFile": identity,
            "identitiesOnly": True,
        },
    },
    "userData": {"provider": "instabox", "resourceId": box_id, "name": name},
}))
PY
}

# payload_value <payload-json> <python-expr on d>
payload_value() {
  python3 -c 'import json,sys
d=json.loads(sys.argv[1] or "{}")
try:
    v=eval(sys.argv[2], {}, {"d": d})
except Exception:
    v=None
print("" if v is None else v, end="")' "$1" "$2"
}
