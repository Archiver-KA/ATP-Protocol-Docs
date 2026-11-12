# Page builder guide

Rules every page of the ATP Dashboard follows. Read this before building or changing a page.

## What the dashboard is

A read-only operations view of the ATP Protocol 2.4.0. It has no wallet and submits no transactions: never render a control that implies a protocol write (accept, cancel, open dispute, sign, claim). Navigation, filtering, sorting, copy and export are the only actions.

## Read first

1. `AGENTS.md` — this Next.js version differs from older ones; consult `node_modules/next/dist/docs/` before writing route code. Cache Components are on: reading `params`/`searchParams` or `usePathname` on a dynamic route needs a `<Suspense>` boundary.
2. `docs/PROTOCOL_BRIEF.md` — the sections for your page. Use the protocol's own terms in labels. The "UI invariants" list is binding.
3. `src/lib/atp/README.md`, then the types you need in `src/lib/atp/types.ts`.
4. `src/components/atp/*` — the shared primitives. Use them; do not re-implement them.
5. An existing page that already does something close to what you need (`src/app/(dashboard)/*/_components/`). To start from a ReUI block instead, install it with the shadcn CLI, adapt it into your route folder and delete the installed source: block sources are not kept in the repository.

## Design system: ReUI over shadcn/ui

Load the ReUI MCP tools with ToolSearch (`select:mcp__ReUI__get_agent_skill,mcp__ReUI__get_component,mcp__ReUI__get_examples,mcp__ReUI__validate_usage,mcp__ReUI__get_audit_checklist`). Call `get_agent_skill` with no topic, then topics `compose`, `layout`, `color`; `components` before writing props for data-grid, filters, timeline, code-block or frame; `quality` and `anti-patterns` before handing off. Those rules win over personal taste.

Decisions that are already made:

- Operational surface, **Frame-led**. Never a Card inside a Frame or a Frame inside a Card. A data-grid sits in `<FramePanel className="p-0">`.
- Dense controls (`size="sm"` where a control takes it). No entrance animation. Hover uses `transition-colors` only.
- State colour only through Badge `-light` variants (the status badges in `src/components/atp/status-badges.tsx`) or ReUI `Alert` variants. No raw palette colours for meaning.
- Spacing with `gap-*`, numbers with `tabular-nums`, nothing smaller than `text-xs`, no `rounded-*`/`shadow-*`/`h-*`/`px-*` on Button, Input, Select or Frame.
- Base UI, not Radix: `render={<Link href="…" />}` (plus `nativeButton={false}` on a Button that navigates), never `asChild`.
- Tables are `data-grid`, filtering is `filters`, modals are `Dialog`/`Sheet`, toasts are `sonner`. Never hand-roll them. When adapting a ReUI block, keep its structure and classes and change data, columns and copy.
- Never write a prop, variant or component name you have not read in an installed file or an MCP API answer.

Everything needed is installed. Do not run `shadcn add`, do not add npm dependencies. If something is missing, compose from what exists and say so in your report.

## Data

- Import data only from `@/lib/atp`. The page (`page.tsx`) is a server component that awaits the queries and passes plain data to client components.
- Token amounts are base-unit decimal strings: format with `formatTokenAmount` and the token's `decimals`. Never add amounts of different tokens together; show them per token.
- Time is unix seconds against the fixed clock `NOW`. Use `formatTimestamp` (UTC) and `relativeToNow`. Never call `Date.now()` or `new Date()` without an argument, and never use locale-dependent formatting: pages are server-rendered and must hydrate identically.
- Addresses, hashes and ids render through `<Hex>`.
- A panel backed by synthetic records carries `<SampleDataBadge />` in its header. A panel backed by real records names its source document.

## States and responsiveness

- Every data region has an empty state (`RegionEmpty`), and the route has a `loading.tsx` built from `Skeleton` in the real layout. Client regions that can fail show `RegionError`.
- Light and dark both work.
- At 390 px there is no horizontal page scroll: grids collapse to one column, side columns stack, tables scroll inside their Frame, every toolbar action stays reachable.

## Ownership

You own only the route folder(s) named in your brief (`page.tsx`, `loading.tsx`, and a private `_components/` folder). Do not edit `src/components/**`, `src/lib/**`, `src/app/(dashboard)/layout.tsx`, `globals.css`, `package.json` or another page's folder. Other builders are working in the same tree at the same time. If a shared file is wrong or missing something, work around it locally and report it.

Run no git command that writes. Do not run `next build`. Do not start or stop a dev server: one is already running on `http://localhost:3000` with hot reload.

## Verify and hand off

1. `pnpm exec tsc --noEmit` — no errors in your files (errors in other route folders belong to other builders).
2. `pnpm exec eslint "<your route folder>"` — clean.
3. `node scripts/screenshot.mjs <route> <name> --mobile` — writes `docs/handoff/<name>-light.png`, `-dark.png`, `-mobile.png` (git-ignored) and fails on console errors, hydration warnings or mobile horizontal scroll.
4. Open the PNGs and look at them. Fix overlap, clipped or truncated text, empty-looking panels, unreadable dark theme, misaligned numbers, wrong protocol terms. Re-shoot until they are right.
5. `validate_usage` for components you used and the `get_audit_checklist` items.

Report: the ReUI 7-line plan you built (surface, archetype, container family, density, regions, states, motion), files written, screenshot paths, the last lines of tsc and eslint, and every deviation or unfinished item stated plainly.
