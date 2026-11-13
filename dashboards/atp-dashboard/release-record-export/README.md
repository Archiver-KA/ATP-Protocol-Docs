# Release record export

Exported from commit `c7badf8` of ATP-Dashboard (branch `claude/lucid-davinci-9dwc6p`), before the
internal material was removed from the source. Each file holds the exact objects the application
had at that commit, loaded through `scripts/verify-compile.mjs` from `src/lib/atp/fixtures/real.ts`.

- `gates.json`: `verdict` (the release verdict and gate counts) and `gates` (G0 to G9, 10 records).
- `findings.json`: `findings` (BH-01 to BH-03, 3 records) and `context` (the bug-hunt context lines).
- `conformance-rows.json`: the conformance matrix, ATP-C01 to ATP-C57 (57 rows).
- `authority-warnings.json`: both authority profiles (2 records), each with its `warnings` list.
- `deployment-limitations.json`: per deployment (2), the `limitations` notes.
- `network-notes.json`: per network (2), the internal `notes`.
