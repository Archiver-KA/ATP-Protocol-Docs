# Isolated Halmos toolchain for the v2.4 campaign

This directory prepares tools only. `smoke.json` records version/help and network-namespace checks;
it does not represent a Solidity build, a source proof, or a deployed-bytecode claim.

## Versions and provenance

| Component | Pin | Binding |
| --- | --- | --- |
| Halmos | 0.3.3 | `requirements.lock`, PyPI wheel hashes |
| Z3 | 4.12.6.0 | Halmos upstream requirement and wheel hashes |
| CPython | 3.12.13, standalone build 20260807 | `python-runtime-lock.json` |
| uv | 0.12.16 | `public-artifacts.json` |
| Forge | 1.5.1, commit b0a9dd9ceda36f63e2326ce530c10e6916f4b8a2 | `public-artifacts.json` |
| solc | 0.8.24+commit.e11b9ed9, Linux amd64 | `public-artifacts.json` |

Halmos upstream recommends Python 3.12 and supports isolated installation;
its v0.3.3 dependencies require Z3 4.12.6.0. This lane therefore does not reuse the separate
v2.4 model-checking environment's Z3 5.1.0.0.
Sources: [installation](https://github.com/a16z/halmos/blob/v0.3.3/README.md),
[pinned dependencies](https://github.com/a16z/halmos/blob/v0.3.3/pyproject.toml),
[release package](https://pypi.org/project/halmos/0.3.3/).

The historical Dockerfile pinned the Halmos commit `ba94bdc`; the PyPI v0.3.3 provenance identifies
the same source commit. The current environment is **not** a reproduction of that Docker image:
Python and transitive dependencies are separately pinned here. Historical proof evidence remains
untouched and must not be promoted to current source evidence by this setup.

Binary download digests come from the official
[uv release](https://github.com/astral-sh/uv/releases/tag/0.12.16),
[Foundry release](https://github.com/foundry-rs/foundry/releases/tag/v1.5.1), and
[Solidity binary repository](https://github.com/ethereum/solc-bin/tree/gh-pages/linux-amd64).
The Python archive pin is taken from
[uv's versioned download metadata](https://github.com/astral-sh/uv/blob/0.12.16/crates/uv-python/download-metadata.json).

## Local locations

- Public binary archives and extracted binaries:
  `C:\Sinera\ATP\.audit-tools\halmos-v24-downloads` and `halmos-v24-tools`.
- Persistent WSL Ubuntu runtime, virtual environment, cache, temporary files and proof outputs:
  `/home/orina/.local/share/atp-halmos-v24`.
- Original NTFS Python/venv/cache attempts remain under `.audit-tools/halmos-v24-*` as unused
  setup remnants. They are not selected by `run-offline.sh`.

The Linux location was selected after uv repeatedly failed an atomic archive-directory rename on
the WSL NTFS mount. No system Python, global package, shell profile, Docker daemon or other project
environment was changed.

## Reproduction

The bootstrap phase requires network access only to retrieve public tools and packages. No ATP
source or configuration is uploaded. From this repository in PowerShell:

```powershell
python formal/atp-v24/toolchain/halmos/bootstrap-public-tools.py
wsl.exe -d Ubuntu -- bash /mnt/c/Sinera/ATP/formal/atp-v24/toolchain/halmos/install-isolated.sh
wsl.exe -d Ubuntu -- /home/orina/.local/share/atp-halmos-v24/venv/bin/python /mnt/c/Sinera/ATP/formal/atp-v24/toolchain/halmos/smoke.py
```

`requirements.lock` is retained on reruns, installed with `--require-hashes` and binary wheels only.
Removing it would resolve a new set of transitive dependencies and requires a new evidence binding.
`installed-freeze.txt` records package versions; `installed-files.json` binds installed regular files
except Python bytecode caches, and `installed-symlinks.json` records symbolic-link targets.

## Offline execution boundary

```powershell
wsl.exe -d Ubuntu -- bash /mnt/c/Sinera/ATP/formal/atp-v24/toolchain/halmos/run-offline.sh --version
```

The launcher creates new user/network/private mount namespaces with `unshare`, empties inherited
environment variables, disables dotenv loading, selects the local compiler, and sets Foundry offline
mode. Inside that process's mount namespace only, its scratch `work/user-root` directory is bound
over `/root` for Halmos's hard-coded home cache. The host's `/root` and user home are unchanged;
the `HOME` variable is not repurposed.
Version smoke observes only the down loopback interface and no routes in the namespace.
No process can obtain an external network connection through that namespace's interfaces.

This is **not** a read-only filesystem mount or a container sandbox. The later proof runner must
use a frozen harness/source snapshot, bind inputs before and after execution, and record exact
commands, compiler settings, output artifacts, solver bounds and failures. The launcher deliberately
does not pick a proof suite or claim coverage. Supply a dedicated `--root` with the intended harness
configuration so a proof does not accidentally compile the entire test repository.

The launcher selects Z3 and defaults `--forge-build-out` to the isolated Linux work output.
Additional Halmos options can be
passed to the launcher. `halmos-help.txt` records the installed CLI, including solver, timeout,
memory, loop-bound and JSON-output options. No source compilation or proof runs are part of this
setup task.
