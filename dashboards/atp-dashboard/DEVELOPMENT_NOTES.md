# ATP Dashboard: development notes

Notes for people changing the internal dashboard (`Archiver-KA/ATP-Dashboard`). The repository's own README covers running and configuring it; its `docs/guides/` cover using it.

## Stack

- Next.js 16 (App Router, `src/`, Cache Components on), React 19, TypeScript, pnpm.
- Tailwind CSS v4, shadcn/ui on Base UI, ReUI registry (`@reui`), style `base-maia` from shadcn preset `bNQPxzeiI`: neutral base and theme, lime chart tokens, HugeIcons, Inter.
- next-themes, sonner, TanStack Table v9, Recharts, viem, the vendored `@sinera/atp-sdk` 0.1.0.
- This Next.js has breaking changes. Read `AGENTS.md` and `node_modules/next/dist/docs/` before writing routes: `error.tsx` receives `retry`, and `params`, `searchParams`, `cookies()` and `usePathname` on dynamic routes must sit under `<Suspense>`.

## Folder map

| Path | What |
| --- | --- |
| `src/app/(dashboard)/layout.tsx` | Mounts the shell, the snapshot provider and the ledger gate |
| `src/app/(dashboard)/**` | One folder per route, each with a private `_components/` |
| `src/components/shell/` | App shell adapted from ReUI `app-shell-7` |
| `src/components/atp/` | Shared primitives: page header, status badges, `Hex`, `FactList`, provenance badge, empty and error states, snapshot context |
| `src/components/ui/`, `src/components/reui/` | Installed shadcn and ReUI components. Not restyled; excluded from lint |
| `src/lib/atp/` | Types, enums, queries, network registry, ledger adapters, chain reader, fixtures |
| `src/proxy.ts` | Applies `?network=<id>` links |
| `scripts/verify-chain.mjs` | Checks a live chain snapshot against the recorded 2026-10-08 live run |
| `scripts/screenshot.mjs` | Review screenshots to the git-ignored `docs/handoff/` |

## Design-system provenance

- Pages were adapted from the ReUI Pro blocks `app-shell-7`, `chart-2`, `chart-13`, `chart-19`, `chart-32`, `stats-7`, `stats-13`, `data-grid-filtering-1`, `sheet-14` and `solution-users-6`. The unmodified block sources are not kept in the repository.
- Installing Pro blocks needs a ReUI license key in `.env.local` as `REUI_LICENSE_KEY` (never committed). Free components and shadcn parts need no key.
- One installed file carries a deliberate edit: `src/components/ui/spinner.tsx` (HugeIcons types `strokeWidth` as a number). Reinstalling that component loses it.

## Data rules

- Pages read data only from `@/lib/atp`. Client components import the pure helper modules (`format`, `types`, `enums`), not the index, so the ledger stays out of the browser bundle.
- `enums.ts` is transcribed from the specification section 3 in ABI ordinal order and changes only with the specification.
- Release gates, findings, the conformance matrix and deployment records are transcribed from this documentation repository and carry their source file.
- The chain ledger is one verified, finalized snapshot; the snapshot block's timestamp is the clock. Deadlines are reconstructed from verified history because Core does not expose them.

## Known limits

- The live-check mismatch state and the vault-insolvent state have never been rendered against real data.
- With Solana selected, the ledger gate keeps the page mounted but hidden to avoid a development-time navigation validation error.
- The in-process log scan is adequate for testnet volume only.
