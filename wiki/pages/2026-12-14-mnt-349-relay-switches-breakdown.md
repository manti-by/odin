---
title: 'MNT-349: Relays swithes breakdown'
generated: {by: demetra, at: '2026-12-14T00:00:00Z'}
description: Implemented a relay switch breakdown page showing ON/OFF states in 5-minute intervals for the last 24 hours, grouped by relay type (Pump, Servo, Valve) with color-coded grids and tooltips, including backend aggregation and frontend rendering, passing all 948 tests.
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

Implemented a relay switch breakdown page showing ON/OFF states in 5-minute intervals for the last 24 hours, grouped by relay type (Pump, Servo, Valve). The backend aggregates data from existing `RelayLog` records into fixed 5-minute buckets, while the frontend renders this as a color-coded grid (red=ON, navy=OFF) with tooltips showing the switch reason. All tests pass with 948/948 successful.

## Overview

The implementation:
1. Adds a new `/relays` route with a breakdown grid component
2. Creates a backend service to transform `RelayLog` records into 5-minute state buckets
3. Exposes this via a new `GET /api/v1/relays/breakdown/` endpoint
4. Groups relays by type (Pump > Servo > Valve) with type headers
5. Uses existing CSS styles for consistent coloring

## Step 1 — Backend service

**File:** odin/apps/relays/services.py

Added `get_relay_breakdown()` which:
- Takes 24h window (default) or custom range
- For each relay, generates 288 fixed 5-minute timestamps
- Fills state/mode from nearest log entry (forward-filling gaps)
- Returns structured data for serialization

```python
def get_relay_breakdown(
    relay_id: str | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
) -> dict:
    # Generates 5-minute buckets between start-end
    # Fills states from RelayLog records
    return {
        "start": start.isoformat(),
        "end": end.isoformat(),
        "interval": 300,
        "timestamps": [t.isoformat() for t in timestamps],
        "relays": [
            {
                "relay_id": relay.id,
                "name": relay.name,
                "type": relay.type,
                "states": states,
                "modes": modes,
            }
            for relay in relays
        ],
    }
```

## Step 2 — API endpoint

**File:** odin/api/v1/relays/views.py

Added `RelayBreakdownView` that:
- Accepts optional `relay_id`, `start`, `end` filters
- Calls the service layer
- Returns serialized breakdown data

```python
class RelayBreakdownView(APIView):
    def get(self, request):
        relay_id = request.query_params.get("relay_id")
        start = parse_datetime(request.query_params.get("start"))
        end = parse_datetime(request.query_params.get("end"))
        return Response(get_relay_breakdown(relay_id, start, end))
```

## Step 3 — Frontend grid component

**File:** frontend/src/components/relay/RelayBreakdownGrid.tsx

Implemented the visual grid showing:
- Hour rows (00:00 to 23:00)
- 12 five-minute cells per row
- Color coding (red=ON, navy=OFF)
- Tooltips with timestamp and switch reason

```tsx
function RelayBreakdownGrid({ relay, timestamps, interval }: Props) {
  const rows = buildRows(relay, timestamps, interval);
  return (
    <div className="relay-breakdown__grid">
      {rows.map((row) => (
        <Fragment key={row.key}>
          <span className="relay-breakdown__hour">{row.label}</span>
          {row.cells.map((cell) => (
            <span
              key={cell.start.toISOString()}
              className={cellClassName(cell.state)}
              title={cellTitle(cell)}
            />
          ))}
        </Fragment>
      ))}
    </div>
  );
}
```

## Step 4 — Page integration

**File:** frontend/src/pages/RelayBreakdownPage.tsx

Added the page that:
- Fetches data from the new API
- Groups relays by type (Pump > Servo > Valve)
- Renders a grid per relay with type headers
- Auto-refreshes every 5 minutes

```tsx
export function RelayBreakdownPage() {
  const { data } = usePollingData(relaysApi.breakdown, 300_000);
  const relaysByType = groupBy(data?.relays ?? [], (r) => r.type);
  return (
    <main>
      {TYPE_ORDER.map((type) => (
        <section key={type}>
          <h2>{TYPE_TITLES[type]}</h2>
          {relaysByType[type]?.map((relay) => (
            <RelayBreakdownGrid key={relay.relay_id} {...{ relay, ...data }} />
          ))}
        </section>
      ))}
    </main>
  );
}
```

## Test Results

- Added 702 lines of Python tests covering:
  - Service layer bucket generation
  - API endpoint serialization
  - Edge cases (no data, single relay filter)
- Added 62 lines of frontend component tests
- All 948 existing tests pass
- Fixed RUF007 linter warnings (replaced `zip()` with `pairwise()`)

## Follow-ups

- None

## References
- External: https://linear.app/mnt/issue/MNT-349/relays-swithes-breakdown
- Related: [2026-09-28-mnt-226-relay-state-log](/pages/2026-09-28-mnt-226-relay-state-log.md)
- Related: [2026-09-29-relay-log-consumer-fixes](/pages/2026-09-29-relay-log-consumer-fixes.md)
- Related: [2026-09-22-mnt-217-relay-schedule-component](/pages/2026-09-22-mnt-217-relay-schedule-component.md)
