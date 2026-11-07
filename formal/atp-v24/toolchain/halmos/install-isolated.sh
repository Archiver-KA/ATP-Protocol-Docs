#!/usr/bin/env bash
# Bootstrap only, from public package registries; never runs proofs.
set -euo pipefail
task_root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../../../.." && pwd)"
task_tools="$task_root/.audit-tools/halmos-v24-tools"
task_linux="/home/orina/.local/share/atp-halmos-v24"
task_python="$task_linux/python/cpython-3.12.13-linux-x86_64-gnu/bin/python3.12"
task_venv="$task_linux/venv"
task_spec="$task_root/formal/atp-v24/toolchain/halmos"
export UV_CACHE_DIR="$task_linux/cache"
export UV_PYTHON_INSTALL_DIR="$task_linux/python"
export UV_LINK_MODE=copy
export UV_CONCURRENT_DOWNLOADS=1
export TMPDIR="$task_linux/tmp"
mkdir -p "$TMPDIR"
chmod 755 "$task_tools/uv" "$task_tools/forge" "$task_tools/solc-0.8.24"
if [[ ! -x "$task_python" ]]; then
  "$task_tools/uv" python install 3.12.13 --no-bin --no-config --no-progress
fi
export UV_PYTHON_DOWNLOADS=never
if [[ ! -x "$task_venv/bin/python" ]]; then
  "$task_tools/uv" venv --python "$task_python" --no-config "$task_venv"
fi
if [[ ! -f "$task_spec/requirements.lock" ]]; then
  "$task_tools/uv" pip compile --python "$task_python" --no-config --generate-hashes \
    --only-binary :all: --output-file "$task_spec/requirements.lock" "$task_spec/requirements.in" > /dev/null
fi
"$task_tools/uv" pip install --python "$task_venv/bin/python" --no-config --require-hashes \
  --only-binary :all: --requirements "$task_spec/requirements.lock"
"$task_tools/uv" pip freeze --python "$task_venv/bin/python" --no-config > "$task_spec/installed-freeze.txt"
