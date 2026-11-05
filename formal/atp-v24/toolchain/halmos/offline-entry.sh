#!/usr/bin/env bash
set -euo pipefail
# user-root is visible as /root only inside the fresh private mount namespace.
# This accommodates upstream Halmos's hard-coded Path.home()/.halmos cache
# without changing HOME or writing the host's /root or real user's home.
task_user_root="$1"
shift
if [[ "$task_user_root" != /home/orina/.local/share/atp-halmos-v24/work/user-root ]]; then
  echo 'Unexpected isolated cache root' >&2
  exit 2
fi
mount --bind "$task_user_root" /root
exec "$@"
