#!/usr/bin/env bash
# Builds the base snapshot: agent-browser template + OpenCode 2 + a git credential
# helper that reads the GH_TOKEN Secret placeholder. Run by hand, not by orca.yaml.
# Stdout: the state JSON. Progress: stderr.
source "$(dirname "${BASH_SOURCE[0]}")/instabox-lib.sh"
require_cmd instabox python3

base_name="$(json_value baseName orca-cm-base)"
template="$(json_value template agent-browser)"
build_box="${base_name}-build"

box_exists "$build_box" && die "box $build_box already exists; remove it first (instabox rm --yes $build_box)"

cleanup() {
  local rc=$?
  if [ $rc -ne 0 ] && box_exists "$build_box"; then
    log "build failed; removing $build_box"
    instabox rm --yes "$build_box" >/dev/null 2>&1 || log "could not remove $build_box; remove it by hand"
  fi
}
trap cleanup EXIT

provision="$(mktemp)"
cat >"$provision" <<'REMOTE'
#!/usr/bin/env bash
set -euo pipefail
# OpenCode 2 (the npm package and opencode.ai/install stay on OpenCode 1).
curl -fsSL https://opencode.ai/v2/install -o /tmp/opencode-v2-install.sh
bash /tmp/opencode-v2-install.sh --no-modify-path
rm -f /tmp/opencode-v2-install.sh
mkdir -p "$HOME/.local/bin"
ln -sfn "$HOME/.opencode/bin/opencode" "$HOME/.local/bin/opencode"
ln -sfn "$HOME/.opencode/bin/opencode" "$HOME/.local/bin/opencode2"
sudo ln -sfn "$HOME/.opencode/bin/opencode" /usr/local/bin/opencode
sudo ln -sfn "$HOME/.opencode/bin/opencode" /usr/local/bin/opencode2
# Git over HTTPS to GitHub: the GH_TOKEN Secret is a placeholder the instabox proxy
# swaps for the real token. Non-login shells (Orca's relay) do not source
# /etc/profile.d, so the helper loads the placeholder itself.
git config --global --unset-all credential.https://github.com.helper || true
git config --global --add credential.https://github.com.helper ''
git config --global --add credential.https://github.com.helper \
  '!f() { [ -r /run/instabox/secrets/env ] && . /run/instabox/secrets/env; exec gh auth git-credential "$@"; }; f'
opencode --version
opencode2 --version
python3 --version
git --version
REMOTE

log "creating $build_box from template $template"
instabox create --name "$build_box" --template "$template" --no-vault --secrets none \
  --meta purpose=orca-base-build --delete-after 2h --setup-file "$provision" --json >/dev/null
rm -f "$provision"

# The Orca runtime never runs on this box (SSH mode), so no runtime user-data exists to scrub.
log "stopping $build_box and saving snapshot $base_name"
instabox stop "$build_box" >/dev/null
snapshot_id="$(instabox snapshot save "$build_box" --name "$base_name" --json | python3 -c 'import json,sys
d=json.load(sys.stdin); print(d.get("id") or d.get("snapshot",{}).get("id",""), end="")')"
[ -n "$snapshot_id" ] || die "could not parse the snapshot id"

instabox rm --yes "$build_box" >/dev/null
trap - EXIT
merge_state "$(python3 -c 'import json,sys; print(json.dumps({"baseName":sys.argv[1],"baseSnapshotId":sys.argv[2],
"snapshotId":"","authSourceSnapshotId":"","template":sys.argv[3]}))' "$base_name" "$snapshot_id" "$template")"
cat "$STATE_FILE"
