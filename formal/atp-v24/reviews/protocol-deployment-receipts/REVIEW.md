# Offline review of protocol deployment receipts

The retained public deployment evidence is internally consistent with the reviewed
simulation. No discrepancy was found in this bounded review.

- All **45 transaction bodies** match the simulation byte for byte after excluding
  only the transaction hash. The reviewed simulation SHA256 is
  `865682b0dfdc01e59fcbf48dbbf5bccddd648b7d24b700293cac30a710fe943c`.
- Nonces are exactly **15 through 59**, with no gaps or duplicate hashes. The public
  evidence contains **45 successful receipts**, matching the transaction order.
- All **15 outer CREATE addresses** match independently calculated sender/nonce RLP
  addresses and the sixteen-module manifest. The remaining **30 transactions are CALLs**.
- The internal SessionExecutor address agrees with CREATE(factory, nonce 1):
  `0xee793133591ac2400cad88c937c9b0645a878676`. This is address-formula evidence;
  no internal execution trace was fetched.
- Receipt blocks are ordered and span **132156927–132157270**, exactly the manifest range.
- Independently calculated committee/profile/config hashes match the retained
  simulation CALL check and manifest. The registerConfig and activateConfig calldata
  at nonces 39 and 40 encode the expected modules, profile and config ID:
  `0x5d1738cc79859b6c854d9b3d2a6edd368393b4b3c323cf879bd55689ad802e07`.
- Published gas consumption totals **30,932,123**, at **0.1 gwei**, costing
  **0.0030932123 tBNB**. This is below the reviewed transaction gas-limit budget of
  **0.0040415386 tBNB**. No transaction transfers native value.

The separate successful CREATE-input report is bound to this exact broadcast report,
public inputs, artifact bundle and manifest. Its fifteen complete-input hashes and
byte counts match the actual public transaction inputs. This review did not rerun or
modify that checker, its artifacts, the deployment driver or any Solidity source.

Evidence: `runs/20260920T153129603374Z/result.json`, SHA256
`5c4d68fc16e4832e759ae2e7f578cba609a0de27a7c6b6acefac3ae1d9f343a2`.
All bound public inputs, relevant source files, reviewer code and the local Keccak
executable remained unchanged before/after the review. The standalone script imports
no project validator; its only subprocess operation is environment-scrubbed local
`cast keccak` on public hex.

This is an **offline consistency review of retained public evidence**. It does not
independently establish RPC provenance, receipt finality/canonicality, current protocol
state, runtime equivalence, role history, canary/soak results or readiness to unpause.
Those gates remain separate.

Reproduce from the workspace root:

```powershell
python -B formal/atp-v24/reviews/protocol-deployment-receipts/review_receipts.py
```
