#!/usr/bin/env bash
# ExecStart of the rh3 user unit instabox-worker-tunnel: forwards local port 6794 to the
# worker box's Orca server on 127.0.0.1:6792 over the box's SSH. instabox certificates
# last at most 24 hours, so each start refreshes it first. Requesting a certificate
# wakes a paused box, so the unit runs only on demand: the coordinator starts it after
# `instabox wake` and stops it once no dispatch is active, and systemd never restarts
# it. While it runs the box may stay awake; stopped, an idle box can pause.
set -euo pipefail

die() { printf '[instabox-worker-tunnel] error: %s\n' "$*" >&2; exit 1; }

box="${INSTABOX_WORKER_BOX:-orca-cmw-worker}"
ssh_dir="${INSTABOX_SSH_DIR:-${XDG_CONFIG_HOME:-$HOME/.config}/instabox/ssh}"
local_port="${INSTABOX_WORKER_LOCAL_PORT:-6794}"
case "$box" in orca-cmw-?*) ;; *) die "worker box names start with orca-cmw-: $box" ;; esac

id="$(instabox get "$box" --json | python3 -c 'import json,sys; print(json.load(sys.stdin)["id"], end="")')" ||
  die "cannot read box $box"
instabox ssh-cert "$id" --ttl 86400 >/dev/null
[ -f "$ssh_dir/$id-cert.pub" ] || die "instabox ssh-cert wrote no certificate for $id"

exec ssh -N -p 2222 -i "$ssh_dir/id_ed25519" -o CertificateFile="$ssh_dir/$id-cert.pub" \
  -o IdentitiesOnly=yes -o BatchMode=yes -o StrictHostKeyChecking=yes \
  -o ExitOnForwardFailure=yes -o ServerAliveInterval=30 -o ServerAliveCountMax=3 \
  -L "127.0.0.1:${local_port}:127.0.0.1:6792" "$id@ssh.instabox.sh"
