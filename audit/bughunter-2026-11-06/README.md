# ATP v2.4 — Claude-BugHunter protocol bug hunt, 6 November 2026

Status: **3 CONFIRMED FINDINGS (1 Medium, 2 Low), 12 REJECTED CANDIDATES, NO CRITICAL/HIGH.**
PoC run [20261106T154851Z](runs/20261106T154851Z/result.json): 5/5 tests pass on unchanged
production source. Details: [FINDINGS.md](FINDINGS.md) · sweep and rejections:
[CLASS_REVIEW.md](CLASS_REVIEW.md) · runner: [run_poc.ps1](run_poc.ps1).

| ID | Severity | Summary |
|---|---|---|
| BH-01 | Medium | Seller session `objectScope` binds a buyer-chosen label, not the reserved inventory; also accepted as the only bounded scope of a `NO_EXPIRY` session. |
| BH-02 | Low | Admission accepts fee snapshots that `SettlementEngine` rejects; such Atoms can never reach a terminal state and their escrow stays locked. |
| BH-03 | Low | Sinera authority "contract" checks are only `code.length != 0`; an EIP-7702 EOA passes and its raw key signs consensus approvals. |

Scope: ATP implementation at commit `7e176ca766a9389bf4ae53604a00c6d2947ff4c5`
(`main`, synchronized with `https://github.com/Archiver-KA/ATP-Protocol` on 6 November 2026):
all 34 production Solidity files under `src/`, `script/DeployATP.s.sol`, the TypeScript SDK
client-side validation in `sdk/typescript/src`, and the offchain metadata builder.

Method source: [Claude-BugHunter](https://github.com/elementalsouls/Claude-BugHunter) at commit
`3e71af03d48b7bca94a815cfff97431f932748d0`, cloned separately to `C:\Sinera\Claude-BugHunter`
(not inside this repository). Applied files and SHA-256:

| Skill file | SHA-256 |
|---|---|
| `skills/web3-audit/SKILL.md` | `6f29b97b4fc944b8a8b258f73890ab17d5672d85ceedae2a955a825c98c8a06b` |
| `commands/web3-audit.md` | `c6202c7230a94ff2bf9c4e6bc2d39c9327c3022581409bf130f8b73ecc72b8cf` |
| `skills/triage-validation/SKILL.md` | `7dd455768e31aedefbce6d416952cb0fbb276a584889f21c8c8d0407e8745741` |

The skill's bug-bounty "pre-dive kill signals" (TVL, bounty size) are ignored: this is an internal
review of an unreleased protocol, so every class was hunted. Its 7-question gate was adapted for
smart contracts: each candidate needs a concrete step-by-step path, an in-scope root cause, no
privileged-actor assumption beyond what ATP documents as untrusted, and a runnable Foundry PoC.
Candidates that fail the gate are recorded in the rejected list instead of disappearing.

This is an internal engineering review. It is not an independent audit, it does not close any
release gate, and absence of a finding is not proof of absence of vulnerabilities.

## Reproduce

```powershell
cd C:\Sinera\ATP
& "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -ExecutionPolicy Bypass -File audit\bughunter-2026-11-06\run_poc.ps1
```

The runner builds an isolated Foundry project under `.audit-runs/` containing only copies of
`src`, `lib`, the shared `MockTokens.sol` and the PoCs, uses the repository's compiler settings,
and writes a new `runs/<UTC>/` record with raw output, PoC hashes and before/after production
source hashes. About seven minutes on this host (via-IR compile of 72 files).

## Relationship to the formal lane

The same day's formal continuation re-decided the retained Vault Halmos timeout queries; see
[formal/atp-v24/timeout-requery](../../formal/atp-v24/timeout-requery/README.md). None of the 16
queries returned `sat`, consistent with no Vault accounting finding here.
