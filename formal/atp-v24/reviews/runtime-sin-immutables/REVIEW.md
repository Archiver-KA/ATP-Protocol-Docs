# SIN inherited EIP712 mapping correction — 20 September 2026

The first protocol runtime attempt failed closed before RPC: `SIN` was the first protocol artifact, and its inherited EIP712 `_cachedDomainSeparator` had no expected-value mapping. The failed public report remains unchanged, SHA-256 `765f8b9f94d35cef8009f7d21182da25c9a6d54ab032ab8b1c280934295ea05e`. Copies of that report, the old verifier (`7bb8ba6eb5226fc20d1c70fff47b8585708409c2ae256d261a08d740847bac17`) and old tests are retained here under `before-*` names.

`src/token/SIN.sol` calls `ERC20Permit("Sinera")`. The pinned OpenZeppelin constructor calls `EIP712(name, "1")`; SIN's domain is therefore **Sinera / 1**, independent of SIN's VERSION getter. Actual frozen AST/runtime references contain seven inherited EIP712 declarations. Their slots are: `_cachedDomainSeparator` 2466, `_cachedChainId` 2670, `_cachedThis` 2419, `_hashedName` 2545, `_hashedVersion` 2583, `_name` 992 and `_version` 1034, all 32 bytes. Another agent independently confirmed these constructor semantics and AST slots.

The corrected verifier uses an explicit domain table for SIN (Sinera / 1) and ArbitrationCaseManager (ATP / 2.4.0). Each cached domain includes chain 97 and that module's own address. Name/version hashes and ShortStrings are derived from the corresponding constructor literals. Full artifact/source/AST binding, zero-placeholder bounds, unknown-declaration rejection, complete byte comparison and CBOR preservation are unchanged.

The prior synthetic test incorrectly asserted SIN had no immutables. It is corrected, and a new actual-build check requires exact set equality between expected maps and compiled immutable declarations for every one of the sixteen modules. All other module maps were already complete. Focused controls check both exact domain encodings and prove that removing any of SIN's seven mappings fails closed, while changing any encoded value cannot match the correctly patched complete runtime.

`python -B deployments/bsc-testnet-v24/test_verify_runtime_linkage.py` completed **22/22 PASS** in 15.675 seconds. These are local Python, fake-RPC and read-only artifact checks, with a pinned local Keccak encoder; no compiler or EVM was run. `protocol-offline19.json` completed **OFFLINE_EXPECTED_RUNTIME_PREPARED**, covering the three helper runtimes and all sixteen ATP modules, with all input/source/artifact/tool bindings unchanged through the check.

Final verifier SHA-256: `309426aa9abe0273613279f6bbf1369c3b0558a400c3c3097c5c8107ee7d15dd`.
Final test SHA-256: `b2ecfb9b3b8fbf727c090abfb768fb62feafff212f636c2a39805629ddf19bb0`.
Offline report SHA-256: `646f9447d301a8f8ad3dad16bc401ddfe1bd0cfb41744e4768f23b4731be3bc4`.

`review.json` binds the relevant files and records the exact SIN expected values. This correction does not establish a live protocol match; the parent must run a fresh finalized online comparison. No production sources, public inputs, compiler artifacts, signing paths or historical evidence were changed by this task.
