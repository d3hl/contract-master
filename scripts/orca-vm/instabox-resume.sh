#!/usr/bin/env bash
# Orca recipe `resume`: wake the sandbox, refresh its 24-hour SSH certificate and
# re-emit the recipe result. Stdout: one recipe-result JSON object.
source "$(dirname "${BASH_SOURCE[0]}")/instabox-lib.sh"
require_cmd instabox python3 ssh

payload="$(cat)"
box_id="$(payload_value "$payload" 'd.get("recipeResult",{}).get("userData",{}).get("resourceId")')"
[ -n "$box_id" ] || die "no resource id in the lifecycle payload"
check_known_hosts
name="$(box_field "$box_id" 'd.get("name")')"
[ -n "$name" ] || die "instabox has no box $box_id"
project_root="$(payload_value "$payload" 'd.get("recipeResult",{}).get("connection",{}).get("projectRoot")')"
[ -n "$project_root" ] || project_root="$(json_value projectRoot /data/home/contract-master)"

state="$(box_field "$box_id" 'd.get("state")')"
case "$state" in
  suspended|paused) instabox resume "$box_id" >/dev/null ;;
  stopped) instabox start "$box_id" >/dev/null ;;
esac
identity="$(prepare_identity "$box_id")"
ssh_box "$box_id" "$identity" true || die "ssh to $box_id failed after resume"
emit_connection "$box_id" "$name" "$identity" "$project_root"
