---
title: 'MNT-349: Relays swithes breakdown'
generated: {by: demetra, at: '2026-12-14T00:00:00Z'}
description: Implemented a relay switch breakdown feature showing the last 24 hours of state changes in 5-minute intervals via a new API endpoint and frontend grid visualization, grouped by relay type with color-coded states.
type: implementation
status: stable
session_id: ses_d8bc7fc25ffedLonWkwl9QBVtq
services: [README, Header, RelayBreakdownGrid, relays, main, RelayBreakdownPage, components, tokens, serializers, urls, views, services, test_relay_breakdown, test_wiki_pages, test_index, pyproject, uv, .sessions, INDEX, 2026-12-14-mnt-349-relay-switches-breakdown]
branch: mnt-349-relays-swithes-breakdown
tickets: [MNT-349]
tags: [wiki, feature, backend, frontend]
related: [2026-09-28-mnt-226-relay-state-log.md, 2026-09-29-relay-log-consumer-fixes.md, 2026-09-22-mnt-217-relay-schedule-component.md]
---

# MNT-349: Relays swithes breakdown

## TL;DR

Implemented a relay switch breakdown feature showing the last 24 hours of relay state changes in 5-minute intervals, grouped by relay type. Added a new backend API endpoint `/api/v1/relays/breakdown/` that returns the switch history and a frontend SPA page at `/relays` that renders it as a grid of hour rows with 5-minute cells colored by state (ON=red, OFF=navy). The implementation uses existing `RelayLog` data without model changes and follows the repository's patterns for similar time-series endpoints.

## Overview

The feature provides visibility into relay state changes by:
1. Aggregating `RelayLog` entries into fixed 5-minute buckets
2. Forward-filling state/mode values between changes
3. Grouping relays by type (PUMP/SERVO/VALVE)
4. Rendering as a color-coded grid with tooltips showing switch reasons

Key design decisions:
- Uses only explicit state changes from `RelayLog` (not `refresh_state()` updates)
- Maintains dense time series (288 buckets for 24h) even with sparse logs
- Preserves unknown/null states rather than inventing values
- Matches existing API patterns from sensor/weather charts

## Step 1 — Backend service function

**File:** odin/apps/relays/services.py

Added `get_relay_breakdown()` function that:
- Takes relay queryset and optional time window
- Seeds initial state from last pre-window log per relay
- Aggregates in-window logs into 5-minute buckets
- Returns dense time series with state/mode values

```python
def get_relay_breakdown(relays, start=None, end=None):
    start_dt = _floor_bucket(start or (end - BREAKDOWN_DEFAULT_WINDOW))
    seed_logs = RelayLog.objects.filter(
        relay__in=relays, 
        created_at__lt=start_dt
    ).order_by("relay_id", "-created_at").distinct("relay_id")
    
    window_logs = RelayLog.objects.filter(
        relay__in=relays,
        created_at__gte=start_dt,
        created_at__lte=end_dt
    ).order_by("created_at")
```

## Step 2 — API endpoint

**File:** odin/api/v1/relays/views.py

Added `RelayBreakdownView` with:
- Read-only `AllowAny` permissions
- Optional `relay_id` filter
- 24h default window (configurable up to 7 days)
- Same response shape as sensor/weather charts

```python
class RelayBreakdownView(APIView):
    authentication_classes = (SessionAuthentication, TokenAuthentication)
    permission_classes = (AllowAny,)
    
    def get(self, request):
        relays = Relay.objects.active()
        if relay_id := validated.get("relay_id"):
            relays = relays.filter(relay_id=relay_id)
        return Response(get_relay_breakdown(relays, **validated))
```

## Step 3 — Frontend components

**File:** frontend/src/components/relay/RelayBreakdownGrid.tsx

Added presentational component that:
- Groups buckets by local hour
- Handles DST transitions with UTC offsets
- Shows state/mode in cell tooltips
- Uses semantic CSS classes for colors

```tsx
function cellClassName(state: string | null): string {
  switch (state) {
    case "ON": return "relay-breakdown__cell--on";
    case "OFF": return "relay-breakdown__cell--off";
    default: return "relay-breakdown__cell--unknown";
  }
}
```

## Step 4 — SPA page

**File:** frontend/src/pages/RelayBreakdownPage.tsx

Added lazy-loaded page that:
- Polls API every 5 minutes
- Groups relays by type
- Shows loading/error states
- Reuses existing tile styles

```tsx
const { data, loading, error } = usePollingData(
  () => relaysApi.breakdown(), 
  "Failed to load relay breakdown"
);
```

## Step 5 — Styling

**File:** frontend/src/styles/tokens.css

Added semantic color tokens:
```css
--color-relay-on: var(--color-error);  /* red */
--color-relay-off: #1b2a4e;            /* navy */
```

**File:** frontend/src/styles/components.css

Added grid styles reusing existing tokens:
```css
.relay-breakdown__cell--on {
  background-color: var(--color-relay-on);
}
```

## Test Results

All acceptance criteria verified:
- Backend tests (30 new pytest cases) pass
- Frontend lint/typecheck/build pass
- Django checks/migrations clean
- Wiki page added and indexed
- Full test suite remains green

Key test coverage:
- Bucket alignment and forward-filling
- Relay filtering and grouping
- Window parameter validation
- Read-only invariant
- DST/timezone handling
- Error cases (unknown relay, malformed times)

## Follow-ups

- None

## References
- External: https://linear.app/mnt/issue/MNT-349/relays-swithes-breakdown
- Related: [2026-09-28-mnt-226-relay-state-log](/pages/2026-09-28-mnt-226-relay-state-log.md)
- Related: [2026-09-29-relay-log-consumer-fixes](/pages/2026-09-29-relay-log-consumer-fixes.md)
- Related: [2026-09-22-mnt-217-relay-schedule-component](/pages/2026-09-22-mnt-217-relay-schedule-component.md)
