#!/bin/bash
# Invoked only through env -i + unshare --user --map-root-user --net.
# Every path is an argv parameter, never evaluated as shell source.
set -euo pipefail
umask 077

mode=$1
run_dir=$2
compiler_sha=$3
input_sha=$4
version_token=$5
address_kib=$6
cpu_seconds=$7
wall_seconds=$8
kill_grace=$9

[[ "$mode" == "preflight" || "$mode" == "compile" ]]
[[ "$address_kib" =~ ^[0-9]+$ && "$address_kib" -le 2621440 ]]
[[ "$cpu_seconds" =~ ^[0-9]+$ && "$cpu_seconds" -gt 0 ]]
[[ "$wall_seconds" =~ ^[0-9]+$ && "$wall_seconds" -gt 0 ]]
[[ "$kill_grace" =~ ^[0-9]+$ && "$kill_grace" -gt 0 ]]
cd -- "$run_dir"
ulimit -c 0
ulimit -v "$address_kib"
ulimit -t "$cpu_seconds"

printf '%s\n' "$$" > linux-wrapper-pid.txt
printf '%s\n' "$(id -u)" > linux-uid.txt
cat /proc/self/uid_map > linux-uid-map.txt
cat /proc/self/gid_map > linux-gid-map.txt
cat /proc/self/limits > linux-limits.txt
readlink /proc/self/ns/net > linux-network-namespace.txt
# An inherited sysfs mount can still display the parent's network namespace.
# /proc/net resolves through this process's current network namespace.
ls -1 /sys/class/net > linux-inherited-sysfs-interfaces.txt
cat /proc/net/dev > linux-network-devices.txt
awk -F: 'NR > 2 { gsub(/[[:space:]]/, "", $1); print $1 }' /proc/net/dev > linux-network-interfaces.txt
cat /proc/net/route > linux-routes.txt
uname -a > linux-uname.txt
date -u '+%Y-%m-%dT%H:%M:%SZ' > linux-started-at.txt
printf '%s\n' "$PATH" > linux-path.txt
# Environment was cleared before namespace entry. This contains only the
# controlled PATH/locale and bash's own bookkeeping, not the user's environment.
env -0 > linux-environment.bin

test "$(sha256sum -- compiler.solc | cut -d ' ' -f 1)" = "$compiler_sha"
test "$(sha256sum -- input.json | cut -d ' ' -f 1)" = "$input_sha"
test "$(cat linux-network-interfaces.txt)" = "lo"
chmod u+x -- compiler.solc

set +e
./compiler.solc --version > compiler-version.stdout 2> compiler-version.stderr
version_status=$?
set -e
printf '%s\n' "$version_status" > compiler-version.exit-code.txt
test "$version_status" -eq 0
grep -F -- "$version_token" compiler-version.stdout > /dev/null

if [[ "$mode" == "preflight" ]]; then
    date -u '+%Y-%m-%dT%H:%M:%SZ' > linux-finished-at.txt
    exit 0
fi

set +e
timeout --signal=TERM --kill-after="${kill_grace}s" "${wall_seconds}s" \
    /bin/bash --noprofile --norc -c '
        set +e
        ./compiler.solc --standard-json < input.json > compiler-output.json.raw 2> compiler.stderr
        compiler_status=$?
        printf "%s\n" "$compiler_status" > compiler.exit-code.txt
        exit "$compiler_status"
    ' > timeout.stdout 2> timeout.stderr
timeout_status=$?
set -e
printf '%s\n' "$timeout_status" > timeout.exit-code.txt
date -u '+%Y-%m-%dT%H:%M:%SZ' > linux-finished-at.txt
test "$(sha256sum -- compiler.solc | cut -d ' ' -f 1)" = "$compiler_sha"
test "$(sha256sum -- input.json | cut -d ' ' -f 1)" = "$input_sha"
exit "$timeout_status"
