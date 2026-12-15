---
title: 'Relays page live iteration: aligned window, filters, squares, servo colors, linked ordering'
generated: {by: 'opencode/deepseek-v4.1-flash-free', at: '2026-12-15T15:42:12Z'}
description: Iterated the /relays breakdown UI against the live backend on a Vite dev server, adding hour-aligned windows, type filters, square cells, inverted servo colors, horizontal wrapping, and visibility/order filtering from linked dashboard sensors, after diagnosing a stale collectstatic 404 for the SPA bundle.
type: implementation
status: stable
session_id: ses_d85d77fa8ffeBtHmQCLbXnems5
services: [RelayBreakdownPage, RelayBreakdownGrid, components, vite.config, relays, sensors-dashboard, INDEX]
branch: "-"
tickets: []
tags: [frontend, react, vite, relays, dev-server, ux]
related: [2026-12-14-mnt-349-relay-switches-breakdown.md, 2026-09-23-mnt-218-split-dashboard-api.md]
---

# Relays page live iteration: aligned window, filters, squares, servo colors, linked ordering

## TL;DR

Diagnosed a production 404 on the SPA bundle as a stale `collectstatic` after the frontend rebuild, then ran a Vite dev server on port 3030 proxying the live backend for interactive `/relays` iteration. The page now uses an hour-aligned 24h window, multiselect type filters defaulting to Servo, square 14×14 cells, inverted servo colors (ON navy, OFF red), flex-wrapped graphs per type group, and only relays linked to active/visible dashboard sensors in sensor order. Frontend lint and typecheck pass and the behavior was verified live.

## Overview

The session started with a 404 for the React bundle after a frontend rebuild: `index.html` is served from `frontend/dist/`, but nginx serves `/static/` from `static/`, which had not been refreshed by `collectstatic` since September. Running `collectstatic` restored the referenced hashed assets.

For live design iteration, the Vite dev server proxies to the production backend instead of local Django. `VITE_PROXY_TARGET` was added to `frontend/vite.config.ts` (default remains `http://127.0.0.1:8000`) with `secure: false` for HTTPS targets, and the server was started on `0.0.0.0:3030` with `VITE_PROXY_TARGET=https://odin.manti.by`.

## Step 1 — Diagnose the SPA bundle 404

**Files:** frontend/dist/index.html, odin/apps/core/views.py, configs/nginx.conf

- `index_view` serves `frontend/dist/index.html` live, which referenced new hashed files (`index-D-uFYbL2.js`, `index-laYp1Zo6.css`).
- nginx's `/static/` location aliases `/home/manti/www/odin/static/`, which still held the old build (`index-DqHnoGaL.js`, `index-SKv0DXh_.css`).
- `make deploy` intentionally skips `collectstatic`, so rebuilds leave the static tree stale. Running `uv run manage.py collectstatic --no-input` copied the missing bundles; `make static` must be run after frontend builds on the server.

## Step 2 — Point the Vite dev server at the live backend

**File:** frontend/vite.config.ts

The proxy targets now read `process.env.VITE_PROXY_TARGET`, falling back to `http://127.0.0.1:8000`:

```typescript
const proxyTarget = process.env.VITE_PROXY_TARGET || "http://127.0.0.1:8000";
```

Launched with `VITE_PROXY_TARGET=https://odin.manti.by bun run dev -- --port 3030 --host 0.0.0.0`, verified `/relays` returns 200 locally and on `192.168.1.100:3030`, and `/api/v1/relays/` proxies live data.

## Step 3 — Hour-aligned breakdown window

**File:** frontend/src/pages/RelayBreakdownPage.tsx

Added `alignedBreakdownWindow()` to request the 24h window ending at the floor of the current local hour (18:27 → 18:00) through the existing `start`/`end` query parameters, so the backend returns 288 buckets starting at `:00` with full hour rows. Verified the response starts at 18:00 local and ends at 17:55 the same day.

## Step 4 — Relay type multiselect filter

**Files:** frontend/src/pages/RelayBreakdownPage.tsx, frontend/src/styles/components.css

Added a `fieldset.relay-filter` with checkbox pills for Pump / Servo / Valve; default state is `["SERVO"]`. Switching all types off shows "Select at least one relay type"; groups are rendered only for selected types.

## Step 5 — Square cells, servo inversion, and flex layout

**Files:** frontend/src/components/relay/RelayBreakdownGrid.tsx, frontend/src/styles/components.css

- Changed the grid to `grid-template-columns: auto repeat(12, 14px)` with `width: fit-content`; cells are fixed `14×14px` squares.
- Added `data-relay-type={relay.type}` to the grid and CSS overrides swapping servo colors: ON uses the cold/navy `--color-relay-off` tone, OFF uses red `--color-relay-on`.
- Changed `.relay-breakdown__group` to `display: flex; flex-wrap: wrap` so relay graphs sit in the same row and wrap by viewport width, with the group heading spanning full width.

## Step 6 — Show linked active/visible sensors in sensor order

**File:** frontend/src/pages/RelayBreakdownPage.tsx

The fetcher now loads the breakdown together with both dashboard sensor endpoints:

```typescript
const [breakdown, esp8266, ds18b20] = await Promise.all([
  relaysApi.breakdown(alignedBreakdownWindow()),
  sensorsDashboardApi.getEsp8266(),
  sensorsDashboardApi.getDs18b20(),
]);
```

Because the dashboard endpoints return only active and visible sensors sorted by `order`, the page builds a relay-id → sensor-position map from those responses, filters breakdown relays to linked ones, and sorts them by that position before grouping by type. Live verification showed 5 servos in order (Гостинная, Кабинет, Гостевая, Санузел, Коридор*) and excluded the unlinked `SERVO-NC` / `PUMP-NC` reserve relays.

## Test Results

- `bun run lint` — passed (Biome check, 67 files)
- `bun run typecheck` — passed (`tsc -b --noEmit`)
- Live Playwright verification — `/relays` renders the default Servo filter, 5 linked servos in sensor order, square 14×14 cells, and expected inverted colors
- `uv run manage.py collectstatic --no-input` — copied missing hashed assets to `static/assets/`
- Backend tests not run (no backend files changed)

## Follow-ups

- `RelayBreakdownView` still returns all active relays ordered by type/relay_id; the visibility/active-sensor filtering and sensor ordering live in the frontend. Mirroring this in the API would keep the contract consistent for other clients.
- The hour-aligned window is requested by the frontend; the backend default window still starts at the current 5-minute bucket.
- `static/assets/` accumulates old hashed bundles across builds; consider `collectstatic --clear` or manifest storage.

## References

- Related: [MNT-349: Relays swithes breakdown](/pages/2026-12-14-mnt-349-relay-switches-breakdown.md)
- Related: [MNT-218: Split dashboard API](/pages/2026-09-23-mnt-218-split-dashboard-api.md)
