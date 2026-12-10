---
title: 'CH-22: Batch force update'
generated: {by: demetra, at: '2026-12-10T00:00:00Z'}
description: Added three Django admin actions (`force_on`, `force_off`, `clear_force_state`) to batch-update relay forced states, ensuring atomic persistence and Redis publication, with all 29 admin tests passing and adjusted test settings for platform network compatibility.
type: implementation
status: stable
session_id: ses_da0d54740ffeztYss0YLMyRMBH
services: [admin, test, test_relay_admin, pyproject, uv, .sessions, INDEX, 2026-12-10-ch-22-batch-force-update]
branch: ch-22-batch-force-update
tickets: [CH-22]
tags: [wiki, feature, backend]
related: [2026-09-29-relay-log-consumer-fixes.md, 2026-10-27-mnt-267-override-schedule-admin-component.md, 2026-10-25-mnt-255-override-by-schedule.md, 2026-10-26-relay-target-state-antifreeze-review.md]
---

# CH-22: Batch force update

## TL;DR

Added three Django admin actions (`force_on`, `force_off`, `clear_force_state`) to batch-update relay forced states, mirroring the existing single-relay form behavior. The changes persist `force_state` and publish the recomputed `(state, mode)` pairs through Redis, with all 29 admin tests passing. Also adjusted test settings to resolve service connections in the platform network.

## Overview

The implementation adds batch force-state actions to `RelayAdmin` while maintaining the existing Redis-based state propagation pattern. Key aspects:

1. Three simple actions sharing a helper method
2. Atomic persistence of `force_state` followed by Redis publication
3. Test coverage for success/failure cases
4. Test environment bootstrap for platform network runs

## Step 1 — Core implementation

**File:** odin/apps/relays/admin.py:217-264

Added the shared helper and three action methods:

```python
def _apply_force_state(self, request: HttpRequest, queryset: QuerySet, force_state: str | None) -> None:
    pairs: list[tuple[str, RelayState, RelayMode]] = []
    
    with transaction.atomic():
        for relay in queryset:
            relay.force_state = force_state
            relay.save(update_fields=["force_state", "updated_at"])
            state, mode = relay.get_target_state()
            pairs.append((relay.relay_id, state, mode))
    
    # Publish after commit to avoid partial updates
    for relay_id, state, mode in pairs:
        RedisBus.publish_relay_control(...)
```

## Step 2 — Test coverage

**File:** odin/tests/admin/test_relay_admin.py:341-479

Added 7 tests verifying:
- State persistence and Redis publication
- Selective relay updates
- Failure handling (Redis down)
- Clear-force-state behavior

```python
def test_force_on_persists_and_publishes_forced_state(self):
    with patch("...publish_relay_control", return_value=True) as mock_publish:
        self._post(client, "force_on")
    assert self.relay.force_state == RelayState.ON
    mock_publish.assert_called_once_with(..., state=RelayState.ON, mode=RelayMode.FORCED)
```

## Step 3 — Test environment bootstrap

**File:** odin/settings/test.py:17-22

Added platform network detection to resolve service connections:

```python
if (platform_db_host := os.getenv("DB_HOST")) and not os.getenv("POSTGRES_HOST"):
    DATABASES["default"].update(HOST=platform_db_host, ...)
    REDIS_URL = "redis://redis:6379/5"  # Avoid platform's db 1
```

## Test Results

- **29 passed** in admin tests (including 7 new)
- **443 passed** in related API/commands/views tests
- All Redis-backed paths agree with changes
- Settings changes maintain local/CI compatibility

## Follow-ups

- None

## References

- External: <linear ticket URL>
- Related: [2026-09-29-relay-log-consumer-fixes](/pages/2026-09-29-relay-log-consumer-fixes.md)
- Related: [2026-10-27-mnt-267-override-schedule-admin-component](/pages/2026-10-27-mnt-267-override-schedule-admin-component.md)
- Related: [2026-10-25-mnt-255-override-by-schedule](/pages/2026-10-25-mnt-255-override-by-schedule.md)
- Related: [2026-10-26-relay-target-state-antifreeze-review](/pages/2026-10-26-relay-target-state-antifreeze-review.md)
