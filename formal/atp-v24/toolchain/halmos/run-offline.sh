#!/usr/bin/env bash
# Run Halmos with an empty inherited environment and a fresh network namespace.
# This is local isolation, not a container or read-only source mount.
set -euo pipefail
task_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../../../.." && pwd)"
task_tools="$task_root/.audit-tools/halmos-v24-tools"
task_linux="/home/orina/.local/share/atp-halmos-v24"
task_venv="$task_linux/venv"
task_work="$task_linux/work"
mkdir -p "$task_work/cache" "$task_work/out" "$task_work/xdg-cache" "$task_work/xdg-config" "$task_work/tmp" "$task_work/user-root"
exec unshare --user --map-root-user --net --mount --propagation private -- \
  bash "$task_root/formal/atp-v24/toolchain/halmos/offline-entry.sh" "$task_work/user-root" \
  env -i \
  PATH="$task_venv/bin:$task_tools:/usr/bin:/bin" \
  LANG=C.UTF-8 \
  PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 PYTHON_DOTENV_DISABLED=1 \
  XDG_CACHE_HOME="$task_work/xdg-cache" XDG_CONFIG_HOME="$task_work/xdg-config" \
  TMPDIR="$task_work/tmp" \
  FOUNDRY_CACHE_PATH="$task_work/cache" FOUNDRY_OUT="$task_work/out" \
  FOUNDRY_SOLC="$task_tools/solc-0.8.24" FOUNDRY_OFFLINE=true \
  "$task_venv/bin/halmos" --forge-build-out "$task_work/out" --solver z3 "$@"
