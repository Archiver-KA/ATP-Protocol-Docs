"""Read-only binding for the award harness review; never imports/runs Halmos."""
from __future__ import annotations

import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
TOOL_ROOT = '/home/orina/.local/share/atp-halmos-v24/venv/lib/python3.12/site-packages/halmos'
REPO_FILES = (
    'formal/atp-v24/source-proof-award/ArbitrationAwardAuthoritySourceProof.t.sol',
    'formal/atp-v24/source-proof-award/README.md',
    'formal/atp-v24/source-proof-award/preparation.json',
    'src/resolution/ArbitrationAwardAuthority.sol',
    'src/resolution/ArbitrationCaseManager.sol',
    'src/interfaces/IArbitrationCaseManager.sol',
    'lib/openzeppelin-contracts/contracts/utils/cryptography/SignatureChecker.sol',
    'lib/openzeppelin-contracts/contracts/utils/cryptography/ECDSA.sol',
    'formal/atp-v24/toolchain/halmos/README.md',
    'formal/atp-v24/toolchain/halmos/installed-files.json',
    'formal/atp-v24/toolchain/halmos/installed-freeze.txt',
    'formal/atp-v24/toolchain/halmos/source-proof-runner.py',
    'formal/atp-v24/toolchain/halmos/source-proof-worker.py',
)
ANCHORS = {
    'sevm.py': ('def sha3_hash(', 'def sha3_expr(', 'def sha3_data(', 'def assume_sha3_distinct(',
                'def resolve_prank(', 'self.path.append(ULE(sha3_expr', 'if byte_length(data) > 128:',
                'sha3_expr_core = Extract(159, 0, sha3_expr)'),
    'cheatcodes.py': ('class Prank:', 'def lookup(', 'def prank(',
                      'elif funsig == hevm_cheat_code.assume_sig:',
                      'elif funsig == hevm_cheat_code.prank_sig:'),
    'calldata.py': ('def encode(', 'return EncodingResult([BitVec(new_symbol, 256)], 32, True)'),
    '__main__.py': ('class TestResult:', 'normal += 1', 'elif normal == 0:',
                    'num_paths: tuple[int, int, int]'),
    'solve.py': ('def refine(', 'def is_model_valid(', 'if result == sat and not model.is_valid'),
}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def snapshot_repo() -> dict:
    return {name: {'sha256': sha((ROOT / name).read_bytes()), 'bytes': (ROOT / name).stat().st_size}
            for name in REPO_FILES}


def main() -> None:
    before = snapshot_repo()
    installed = {row['path']: row['sha256'] for row in json.loads(
        (ROOT / 'formal/atp-v24/toolchain/halmos/installed-files.json').read_text())}
    tool_rows = []
    excerpts = []
    for filename, patterns in ANCHORS.items():
        path = TOOL_ROOT + '/' + filename
        command = ['wsl.exe', '-d', 'Ubuntu', '--', 'cat', path]
        result = subprocess.run(command, check=True, capture_output=True)
        data = result.stdout
        digest = sha(data)
        if installed[path] != digest:
            raise RuntimeError('Installed tool source digest changed: ' + path)
        lines = data.decode().splitlines()
        selected = set()
        anchor_rows = []
        for pattern in patterns:
            matches = [index for index, line in enumerate(lines) if pattern in line]
            if not matches:
                raise RuntimeError('Missing review anchor: ' + pattern)
            anchor_rows.append({'pattern': pattern, 'lines': [index + 1 for index in matches]})
            for index in matches:
                selected.update(range(max(0, index - 2), min(len(lines), index + 46)))
        excerpts.append(f'\nFILE {path}\nSHA256 {digest}\n')
        last = -2
        for index in sorted(selected):
            if index != last + 1:
                excerpts.append('...\n')
            excerpts.append(f'{index + 1:5}: {lines[index]}\n')
            last = index
        tool_rows.append({'path': path, 'sha256': digest, 'bytes': len(data),
                          'matchesInstalledManifest': True, 'readCommand': command, 'anchors': anchor_rows})
    after = snapshot_repo()
    if before != after:
        raise RuntimeError('Reviewed repository inputs changed during capture')
    excerpt_path = HERE / 'halmos-source-excerpts.txt'
    excerpt_path.write_text(''.join(excerpts), encoding='utf-8')
    binding = {
        'schema': 'atp-v24-award-harness-review-v1',
        'capturedAtUtc': datetime.now(timezone.utc).isoformat(),
        'method': 'Read-only self-review by harness author, not an independent external audit',
        'compilerInvocations': 0, 'proofInvocations': 0,
        'repositoryInputs': before, 'repositoryInputsUnchangedDuringCapture': True,
        'installedHalmosSources': tool_rows,
        'excerptsSha256': sha(excerpt_path.read_bytes()),
        'captureScriptSha256': sha(Path(__file__).read_bytes()),
    }
    (HERE / 'inputs.json').write_text(json.dumps(binding, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'status': 'READ_ONLY_INPUTS_CAPTURED', 'repositoryFiles': len(before),
                      'installedToolFiles': len(tool_rows), 'compilerInvocations': 0, 'proofInvocations': 0}))


if __name__ == '__main__':
    main()
