---
title: 'MNT-349: Relays swithes breakdown'
date: '2026-12-14'
generated: {by: 'process:demetra', at: '2026-12-29T00:00:00Z'}
description: Implemented a relay switch breakdown feature showing ON/OFF state history in 5-minute intervals over 24 hours, with backend aggregation from RelayLog, a new API endpoint, and frontend grid visualization grouped by relay type (PUMP/SERVO/VALVE), as part of MNT-349.
type: implementation
status: stable
resolution: resolved
session_id: ses_d8bc7fc25ffedLonWkwl9QBVtq
services: [README, Header, RelayBreakdownGrid, relays, main, RelayBreakdownPage, components, tokens, serializers, urls, views, services, test_relay_breakdown, test_wiki_pages, test_index, pyproject, uv, .sessions, INDEX, 2026-12-14-mnt-349-relay-switches-breakdown]
branch: mnt-349-relays-swithes-breakdown
tickets: [MNT-349]
tags: [wiki, feature, backend, frontend]
related: [2026-09-28-mnt-226-relay-state-log.md, 2026-09-29-relay-log-consumer-fixes.md, 2026-09-22-mnt-217-relay-schedule-component.md, 2026-12-15-relays-page-live-iteration.md]
---

# MNT-349: Relays swithes breakdown

## TL;DR

Implemented a relay switch breakdown feature that shows the ON/OFF state history of relays in 5-minute intervals over the last 24 hours. The backend aggregates data from `RelayLog` into fixed buckets, while the frontend renders an hour-row × 5-minute-column grid per relay, grouped by relay type. The implementation includes a new API endpoint, frontend components, and comprehensive tests.

> **Note 2026-12-29 (Consistency Agent):** two points are clarified by the later
> [Relays page live iteration: aligned window, filters, squares, servo colors, linked ordering](/pages/2026-12-15-relays-page-live-iteration.md)
> pass. The grid tooltip shows the bucket's time range, state and mode — not a per-switch "reason"
> (no reason field is stored). And the frontend described in Step 4 has since changed: it requests
> an hour-aligned 24h window, defaults to the Servo type filter, renders 14 px square cells with
> inverted servo colors and flex-wrapped groups, and shows only relays linked to active/visible
> dashboard sensors in sensor order. The API endpoint and `get_relay_breakdown()` in Steps 1–3 are
> unchanged; the backend default window still ends at the current 5-minute bucket.

## Overview

The feature provides visibility into relay switching patterns by:
- Aggregating `RelayLog` data into 5-minute buckets
- Forward-filling state when no changes occur in a bucket
- Grouping relays by type (PUMP/SERVO/VALVE)
- Showing the reason for each switch via tooltips
- Supporting filtering by relay ID

Key design decisions:
- Uses existing `RelayLog` audit trail as data source
- Maintains read-only invariant (no writes on breakdown reads)
- Follows existing API patterns from sensor/weather charts
- Handles DST/timezone transitions in frontend rendering

## Step 1 — Backend service

**File:** odin/apps/relays/services.py

Added `get_relay_breakdown()` function that:
- Takes optional `start`/`end` parameters (defaults to last 24h)
- Seeds initial state from last log before window
- Aggregates in-window logs into 5-minute buckets
- Returns dense time series with state/mode values

```python
def get_relay_breakdown(
    relays: Iterable[Relay],
    start: datetime | None = None,
    end: datetime | None = None,
) -> dict[str, Any]:
    relays = list(relays)
    end_dt = end or timezone.now()
    if start is None:
        grid_end = round_to_5_minutes(end_dt) + BREAKDOWN_INTERVAL
        start_dt = round_to_5_minutes(grid_end - BREAKDOWN_DEFAULT_WINDOW)
    else:
        grid_end = end_dt
        start_dt = round_to_5_minutes(start)
```

## Step 2 — API endpoint

**File:** odin/api/v1/relays/views.py

Added `RelayBreakdownView` that:
- Validates query parameters (`relay_id`, `start`, `end`)
- Filters relays by ID when specified
- Returns 404 for unknown relay IDs
- Calls service function and returns response

```python
class RelayBreakdownView(APIView):
    authentication_classes = (SessionAuthentication, TokenAuthentication)
    permission_classes = (AllowAny,)
    serializer_class = RelayBreakdownQuerySerializer

    def get(self, request):
        relays = Relay.objects.active().order_by("type", "relay_id")
        if relay_id := serializer.validated_data.get("relay_id"):
            relays = relays.filter(relay_id=relay_id)
            if not relays.exists():
                raise NotFound()
```

## Step 3 — Frontend components

**File:** frontend/src/components/relay/RelayBreakdownGrid.tsx

Added presentational component that:
- Groups bucket indices by local hour
- Renders one row per hour with 12 cells
- Applies color classes based on state
- Shows tooltip with timestamp range and mode

```typescript
function cellClassName(state: string | null): string {
  switch (state) {
    case "ON":
      return "relay-breakdown__cell relay-breakdown__cell--on";
    case "OFF":
      return "relay-breakdown__cell relay-breakdown__cell--off";
    default:
      return "relay-breakdown__cell relay-breakdown__cell--unknown";
  }
}
```

## Step 4 — Frontend page

**File:** frontend/src/pages/RelayBreakdownPage.tsx

Added page component that:
- Fetches data via polling (every 5 minutes)
- Groups relays by type (PUMP → SERVO → VALVE)
- Shows loading/error states
- Renders grid for each relay

## Test Results

- Backend tests (PostgreSQL): 539 assertions in `test_relay_breakdown.py`
- Frontend checks: Biome lint + TypeScript compilation passed
- Django checks: No migrations needed, no warnings
- Full test suite: All tests pass
- Frontend production build: Successful

## Follow-ups

- None

## References

- External: [MNT-349: Relays swithes breakdown](https://linear.app/mnt/issue/MNT-349/relays-swithes-breakdown)
- Related: [2026-09-28-mnt-226-relay-state-log](/pages/2026-09-28-mnt-226-relay-state-log.md)
- Related: [2026-09-29-relay-log-consumer-fixes](/pages/2026-09-29-relay-log-consumer-fixes.md)
- Related: [2026-09-22-mnt-217-relay-schedule-component](/pages/2026-09-22-mnt-217-relay-schedule-component.md)
