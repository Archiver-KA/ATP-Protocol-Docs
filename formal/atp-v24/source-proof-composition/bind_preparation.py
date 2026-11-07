"""Record unexecuted composition harness inputs; no compiler/prover is launched."""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
HARNESS = HERE / 'DisputeCompositionV24SourceProof.t.sol'


def row(path: Path) -> dict:
    data = path.read_bytes()
    return {'path': path.relative_to(ROOT).as_posix(), 'sha256': hashlib.sha256(data).hexdigest(), 'bytes': len(data)}


def main() -> None:
    source = HARNESS.read_text()
    predicates = re.findall(r'^\s*function\s+(check_\w+)\(([^)]*)\)', source, re.M)
    if len(predicates) != 6 or len({name for name, _ in predicates}) != 6:
        raise RuntimeError('Expected exactly six distinct preparation predicates')
    own_files = [HARNESS, HERE / 'README.md', Path(__file__).resolve()]
    production_files = sorted((ROOT / 'src').rglob('*.sol'))
    dependency_files = [ROOT / path for path in (
        'lib/openzeppelin-contracts/contracts/token/ERC20/ERC20.sol',
        'lib/openzeppelin-contracts/contracts/utils/cryptography/SignatureChecker.sol',
        'lib/openzeppelin-contracts/contracts/utils/cryptography/ECDSA.sol',
        'foundry.toml', 'remappings.txt',
    )]
    manifest = {
        'schema': 'atp-v24-composed-source-harness-preparation-v1',
        'createdAtUtc': datetime.now(timezone.utc).isoformat(),
        'status': 'PREPARED_NOT_COMPILED_OR_PROVED',
        'compilerInvocations': 0, 'proofInvocations': 0, 'contract': 'DisputeCompositionV24SourceProof',
        'predicates': [{'name': name, 'parameters': params, 'status': 'NOT_RUN'} for name, params in predicates],
        'scope': 'One actual configuration/Atom; deterministic ERC1271 wallets; exact synchronous token; fixed value 10000, asset quantity 10; finite route/time/endpoint selectors',
        'harnessAndDocs': [row(path) for path in own_files],
        'productionSourceCount': len(production_files), 'productionSources': [row(path) for path in production_files],
        'selectedDependenciesAndRepoConfig': [row(path) for path in dependency_files],
        'runnerReady': False,
        'remaining': ['typecheck', 'review', 'runner lane selection', 'frozen full dependency/compiler inputs',
                      'scheduled execution', 'feasible path evidence', 'mutation sensitivity'],
    }
    (HERE / 'preparation.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'status': manifest['status'], 'predicates': len(predicates),
                      'productionSources': len(production_files), 'compilerInvocations': 0, 'proofInvocations': 0}))


if __name__ == '__main__':
    main()
