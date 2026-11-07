"""Prepare immutable, private source-check inputs; execute only with explicit --execute."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import subprocess
import tarfile
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
LINUX = '/home/orina/.local/share/atp-halmos-v24'
LANES = {
    'award': ('formal/atp-v24/source-proof-award/ArbitrationAwardAuthoritySourceProof.t.sol',
              'ArbitrationAwardAuthoritySourceProof'),
    'vault': ('formal/atp-v24/source-proof-vault/EscrowVaultV24SourceProof.t.sol',
              'EscrowVaultV24SourceProof'),
}
RUNNER_FILES = ('source-proof-runner.py', 'source-proof-worker.py', 'source-proof-entry.sh',
                'source-proof-observer.py')
TOOL_BINDINGS = ('public-artifacts.json', 'python-runtime-lock.json', 'requirements.lock',
                 'installed-files.json', 'installed-symlinks.json', 'installed-freeze.txt')


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2) + '\n', encoding='utf-8')


def current_bindings(harness: str) -> dict[str, str]:
    paths = sorted({*(p for base in ('src', 'lib') for p in (ROOT / base).rglob('*.sol')),
                    ROOT / harness, ROOT / 'foundry.toml', ROOT / 'remappings.txt',
                    *(HERE / name for name in RUNNER_FILES + TOOL_BINDINGS)})
    for path in paths:
        if path.is_symlink() or not path.resolve().is_relative_to(ROOT):
            raise RuntimeError(f'Input outside repository or symlink: {path}')
    return {p.relative_to(ROOT).as_posix(): digest(p.read_bytes()) for p in paths}


def linux_path(path: Path) -> str:
    absolute = path.resolve().as_posix()
    if re.match(r'^[A-Za-z]:/', absolute):
        return '/mnt/' + absolute[0].lower() + absolute[2:]
    return absolute


def frozen_config(harness: str) -> bytes:
    test_dir = str(Path(harness).parent).replace('\\', '/')
    return f'''[profile.default]
src = "_empty_src"
test = "{test_dir}"
script = "_empty_script"
out = "out"
cache_path = "cache"
libs = ["lib"]
solc = "/mnt/c/Sinera/ATP/.audit-tools/halmos-v24-tools/solc-0.8.24"
offline = true
optimizer = true
optimizer_runs = 500
via_ir = true
evm_version = "cancun"
bytecode_hash = "ipfs"
cbor_metadata = true
build_info = true
auto_detect_remappings = false
'''.encode()


def prepare(args: argparse.Namespace) -> Path:
    harness, contract = LANES[args.lane]
    start = current_bindings(harness)
    captured = {path: (ROOT / path).read_bytes() for path in start}
    if {path: digest(data) for path, data in captured.items()} != start:
        raise RuntimeError('Captured source/runner/tool bytes differ from starting manifest')
    checks = re.findall(r'^\s*function\s+(check_\w+)\s*\(', captured[harness].decode('utf-8'), re.M)
    if not checks or len(checks) != len(set(checks)):
        raise RuntimeError('Expected a nonempty, unique source check list')
    if args.lane == 'award' and len(checks) != 13:
        raise RuntimeError('Award preparation requires exactly 13 declared checks')
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    run_id = f'{stamp}-{args.lane}'
    run_dir = HERE / 'runs' / run_id
    run_dir.mkdir(parents=True)
    files = {p: captured[p] for p in start
             if p.endswith('.sol') or p == 'remappings.txt'}
    files['foundry.toml'] = frozen_config(harness)
    manifest = {path: digest(data) for path, data in sorted(files.items())}
    archive = run_dir / 'input.tar'
    with tarfile.open(archive, 'w') as tar:
        for directory in ('_empty_src', '_empty_script'):
            entry = tarfile.TarInfo(directory)
            entry.type, entry.mode, entry.mtime = tarfile.DIRTYPE, 0o555, 0
            tar.addfile(entry)
        for path, data in sorted(files.items()):
            entry = tarfile.TarInfo(path)
            entry.size, entry.mode, entry.mtime = len(data), 0o444, 0
            tar.addfile(entry, io.BytesIO(data))
    end = current_bindings(harness)
    if start != end:
        write_json(run_dir / 'prepare-failure.json', {'status': 'INPUT_CHANGED_DURING_SNAPSHOT'})
        raise RuntimeError('Inputs changed while preparing snapshot')
    write_json(run_dir / 'repo-bindings.json', start)
    write_json(run_dir / 'input-manifest.json', manifest)
    for folder, names in (('runner-source', RUNNER_FILES), ('toolchain-bindings', TOOL_BINDINGS)):
        (run_dir / folder).mkdir()
        for name in names:
            (run_dir / folder / name).write_bytes(captured[(HERE / name).relative_to(ROOT).as_posix()])
    (run_dir / 'repository-foundry.toml').write_bytes(captured['foundry.toml'])
    write_json(run_dir / 'snapshot-capture-validation.json', {
        'capturedRepositoryFiles': len(manifest) - 1, 'captureDigestMismatches': [],
        'allCapturedBytesMatchStartingBindings': True, 'checkSelectionUsesCapturedHarnessBytes': True,
        'capturedHarnessSha256': digest(captured[harness]), 'status': 'PASS',
    })
    write_json(run_dir / 'run-config.json', {
        'schemaVersion': 1, 'runId': run_id, 'lane': args.lane, 'harness': harness,
        'contract': contract, 'expectedChecks': sorted(checks),
        'archiveSha256': digest(archive.read_bytes()), 'inputFileCount': len(manifest),
        'linuxRunDir': f'{LINUX}/runs/{run_id}',
        'limits': {'wallSeconds': args.wall_seconds, 'addressSpaceMiBPerProcess': 3072,
                   'solverMemoryMiB': 1024, 'solverThreads': 1, 'cpuCount': 2,
                   'branchingTimeoutSeconds': 2, 'assertionTimeoutSeconds': args.assertion_seconds,
                   'loopBound': args.loop, 'normalWitnessTimeoutSeconds': 30},
        'scope': 'Selected production-import source checks only; no whole-protocol claim',
        'network': 'fresh namespace, no interfaces except down loopback',
        'sourceMount': 'read-only bind mount in private mount namespace',
    })
    return run_dir


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lane', choices=LANES)
    parser.add_argument('--prepared', type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--prepare-only', action='store_true')
    mode.add_argument('--execute', action='store_true')
    parser.add_argument('--wall-seconds', type=int, default=3600)
    parser.add_argument('--assertion-seconds', type=int, default=120)
    parser.add_argument('--loop', type=int, default=2)
    args = parser.parse_args()
    if not 60 <= args.wall_seconds <= 14400 or not 1 <= args.assertion_seconds <= 600 or not 1 <= args.loop <= 32:
        parser.error('Resource limits outside allowed range')
    if args.prepared:
        run_dir = args.prepared.resolve()
        if not run_dir.is_relative_to((HERE / 'runs').resolve()):
            parser.error('--prepared must be an existing runner-owned run directory')
        prior_hashes = json.loads((run_dir / 'artifact-hashes.json').read_text())
        for relative, expected_hash in prior_hashes.items():
            path = run_dir / relative
            if not path.resolve().is_relative_to(run_dir) or digest(path.read_bytes()) != expected_hash:
                raise SystemExit(f'Prepared artifact changed: {relative}')
        if args.execute:
            write_json(run_dir / 'pre-execution-artifact-hashes.json', prior_hashes)
        config = json.loads((run_dir / 'run-config.json').read_text())
        if args.lane and args.lane != config['lane']:
            parser.error('Lane differs from prepared snapshot')
    else:
        if not args.lane:
            parser.error('--lane is required for a new snapshot')
        run_dir = prepare(args)
        config = json.loads((run_dir / 'run-config.json').read_text())
    expected = json.loads((run_dir / 'repo-bindings.json').read_text())
    before = current_bindings(config['harness'])
    if before != expected:
        raise SystemExit('Prepared source, harness, runner or tool bindings differ from current repository')
    write_json(run_dir / 'repo-before.json', before)
    worker_command = ['wsl.exe', '-d', 'Ubuntu', '--', f'{LINUX}/venv/bin/python',
                      linux_path(HERE / 'source-proof-worker.py'), '--run-dir', linux_path(run_dir),
                      '--execute' if args.execute else '--prepare-only']
    write_json(run_dir / 'host-command.json', {'command': worker_command,
                                              'startedAt': datetime.now(timezone.utc).isoformat()})
    print(f'RUN_DIR={run_dir}', flush=True)
    result = subprocess.run(worker_command, cwd=ROOT)
    after = current_bindings(config['harness'])
    write_json(run_dir / 'repo-after.json', after)
    consistent = before == after
    write_json(run_dir / 'host-status.json', {
        'completedAt': datetime.now(timezone.utc).isoformat(), 'workerExitCode': result.returncode,
        'repoBindingsUnchanged': consistent, 'mode': 'execute' if args.execute else 'prepare-only',
    })
    artifact_hashes = {p.relative_to(run_dir).as_posix(): digest(p.read_bytes())
                       for p in sorted(run_dir.rglob('*')) if p.is_file() and p.name != 'artifact-hashes.json'}
    write_json(run_dir / 'artifact-hashes.json', artifact_hashes)
    if result.returncode or not consistent:
        raise SystemExit(result.returncode or 2)


if __name__ == '__main__':
    main()
