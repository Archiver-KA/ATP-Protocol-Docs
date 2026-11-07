# Runtime Verification Boundary

This suite is static. It tests package structure, schemas, declared authority semantics, and adversarial flow properties.

It MUST NOT claim deployed ATP correctness. Runtime verification requires an explicit deployed/code snapshot and environment identity, for example repository commit or verified bytecode/addresses plus chain/network/configuration where applicable, together with deterministic runtime tests.

Until such evidence is pinned:

```text
runtimeVerified = false
ATP runtime status = NOT_VERIFIED_BY_THIS_SUITE
```

Static conformance PASS therefore never implies runtime safety PASS.
