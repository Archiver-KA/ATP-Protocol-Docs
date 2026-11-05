#!/usr/bin/env bash
set -euo pipefail
task_input="$1"
task_user_root="$2"
shift 2
case "$task_input" in
  /home/orina/.local/share/atp-halmos-v24/runs/*/input) ;;
  *) echo 'Unexpected proof input path' >&2; exit 2 ;;
esac
case "$task_user_root" in
  /home/orina/.local/share/atp-halmos-v24/runs/*/work/user-root) ;;
  *) echo 'Unexpected proof cache root' >&2; exit 2 ;;
esac
mount --bind "$task_input" "$task_input"
mount -o remount,bind,ro,nosuid,nodev "$task_input"
mount --bind "$task_user_root" /root
cd "$task_input"
exec "$@"
