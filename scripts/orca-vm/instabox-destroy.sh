#!/usr/bin/env bash
# Orca recipe `destroy`: delete the workspace's sandbox. Finds it by the resource id
# in the payload, or, when create never returned, by the name built from instanceId.
source "$(dirname "${BASH_SOURCE[0]}")/instabox-lib.sh"
require_cmd instabox python3

payload="$(cat)"
target="$(payload_value "$payload" 'd.get("recipeResult",{}).get("userData",{}).get("resourceId")')"
if [ -z "$target" ]; then
  instance_id="$(payload_value "$payload" 'd.get("instanceId")')"
  instance_id="${instance_id:-${ORCA_VM_INSTANCE_ID:-}}"
  [ -n "$instance_id" ] || die "no resource id or instance id in the lifecycle payload"
  target="$(box_name_for_instance "$instance_id")"
fi

box_id="$(box_field "$target" 'd.get("id")')"
if [ -z "$box_id" ]; then
  log "no box $target; nothing to delete"
  exit 0
fi
log "deleting $box_id"
instabox rm --yes "$box_id" >/dev/null
remove_identity "$box_id"
