#!/usr/bin/env bash
# Orca recipe `suspend`: pause the workspace's sandbox (memory and processes kept).
source "$(dirname "${BASH_SOURCE[0]}")/instabox-lib.sh"
require_cmd instabox python3

payload="$(cat)"
box_id="$(payload_value "$payload" 'd.get("recipeResult",{}).get("userData",{}).get("resourceId")')"
[ -n "$box_id" ] || die "no resource id in the lifecycle payload"
state="$(box_field "$box_id" 'd.get("state")')"
case "$state" in
  suspended|paused|stopped) log "$box_id is already $state" ;;
  *) instabox suspend "$box_id" >/dev/null ;;
esac
