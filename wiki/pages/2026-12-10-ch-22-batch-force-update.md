---
title: 'CH-22: Batch force update'
date: '2026-12-10'
generated: {by: 'process:demetra', at: '2026-12-29T00:00:00Z'}
description: Added batch force-state actions (force_on, force_off, clear_force_state) to Django relay admin with transactional updates, audit logging, and Redis publishing while maintaining consistency with single-relay behavior.
type: implementation
status: stable
resolution: resolved
session_id: ses_da0d54740ffeztYss0YLMyRMBH
services: [.pre-commit-config, AGENTS, admin, test, test_relay_admin, opencode, pyproject, sk, uv, .sessions, INDEX, README, TEMPLATE, 2026-07-16-fix-type-errors-ci-flow, 2026-07-16-github-pr-webhooks-search, 2026-07-16-merge-rebase-pr-comment-handlers, 2026-07-16-merge-rebase-pr-comment-listener, 2026-07-16-sensor-model-queryset-manager, 2026-07-17-mock-kafka-systemctl-in-tests, 2026-07-21-react-frontend-pr-review-fixes, 2026-08-11-proterm-lynx-25-ebus-protocol, 2026-08-24-react-spa-dev-mode-debug, 2026-09-11-add-related-relay-field, 2026-09-11-relay-state-redis-consumer, 2026-09-17-mnt-206-boiler-mode-controller, 2026-09-18-mnt-207-wire-boiler-mode-controller-into-scheduler-tick-cron, 2026-09-18-mnt-208-boiler-dashboard, 2026-09-18-relay-state-mode-refactor, 2026-09-19-mnt-215-midseason-mode, 2026-09-21-esp8266-indicator-icons, 2026-09-23-mnt-218-split-dashboard-api, 2026-09-23-relay-mode-compute-on-read, 2026-09-24-sensor-fks-and-denormalized-readings, 2026-09-24-silk-route-spa-catchall-shadow, 2026-09-27-boiler-live-status-api, 2026-09-28-mnt-226-relay-state-log, 2026-09-29-relay-log-consumer-fixes, 2026-10-11-mcp-server-review-agnostic-refactor, 2026-10-15-mnt-250-schedule-cycle-rule, 2026-10-22-mnt-253-midseason-humidity-wind-research, 2026-10-25-mnt-255-override-by-schedule, 2026-10-26-relay-target-state-antifreeze-review, 2026-10-31-mnt-275-video-backend, 2026-11-10-boiler-logging, 2026-11-26-mnt-254-mcp-network-server, 2026-12-10-ch-22-batch-force-update]
branch: ch-22-batch-force-update
tickets: [CH-22]
tags: [wiki, feature, backend]
related: [2026-09-29-relay-log-consumer-fixes.md, 2026-10-27-mnt-267-override-schedule-admin-component.md, 2026-10-25-mnt-255-override-by-schedule.md, 2026-10-26-relay-target-state-antifreeze-review.md]
---

# CH-22: Batch force update

## TL;DR
Added three Django admin list-page actions (`force_on`, `force_off`, `clear_force_state`) to batch update relay forced states. Each action persists the new `force_state` atomically, audits the change, and publishes the resulting `(state, mode)` pair to Redis. The implementation mirrors the single-relay behavior from `RelayAdmin.save_model` while adding proper transaction isolation with `select_for_update`.

> **Note 2026-12-29 (Consistency Agent):** the "mirrors `RelayAdmin.save_model`" and audit wording
> above needs nuance. `save_model` does not call `RelayLogService` — it only persists and publishes,
> and the consumer writes the resulting state/mode audit row. `_apply_force_state` deliberately
> differs: it snapshots and writes one `RelayLog` row for the `force_state` change synchronously
> inside the transaction (the consumer, snapshotting after the save, could not recover the old
> `force_state`), then publishes the freshly computed `(state, mode)` pair after commit. The
> consumer logs the resulting transition separately when it processes the envelope, so one batch
> force can produce two `RelayLog` rows per relay (force-state change + applied transition); the
> second row depends on the consumer. See the `_apply_force_state` docstring in
> `odin/apps/relays/admin.py`.

## Overview
The change adds batch force-state controls to the relay admin interface while maintaining consistency with existing single-relay behavior. Key aspects:

1. Three new `@admin.action` methods share a private `_apply_force_state` helper
2. Changes are applied transactionally with proper row locking
3. Both the forced-state change and resulting state/mode transition are audited
4. Control messages are published after successful DB commit

## Step 1 — Implement batch force-state helper

**File:** odin/apps/relays/admin.py:217

```python
def _apply_force_state(self, request: HttpRequest, queryset: QuerySet, force_state: str | None) -> None:
    """Persist the forced state of every selected relay and publish the resulting pair."""
    pairs: list[tuple[str, RelayState, RelayMode]] = []
    user = getattr(request, "user", None)

    with transaction.atomic():
        for relay in queryset.select_for_update():
            before = RelayLogService.snapshot(relay)
            relay.force_state = force_state
            relay.save(update_fields=["force_state", "updated_at"])
            RelayLogService(relay, user=user).log_change(before)
            state, mode = relay.get_target_state()
            pairs.append((relay.relay_id, state, mode))
```

Key points:
- Uses `select_for_update` to prevent concurrent modifications
- Snapshots pre-change state for audit logging
- Saves only modified fields (`force_state`, `updated_at`)
- Computes target state after change

## Step 2 — Publish control messages post-commit

**File:** odin/apps/relays/admin.py:232

```python
failed: list[str] = []
for relay_id, state, mode in pairs:
    published = RedisBus.publish_relay_control(relay_id=relay_id, state=state, mode=mode, user=user)
    if not published:
        logger.error(f"Failed to publish relay control message to Redis for relay {relay_id}")
        failed.append(relay_id)

self.message_user(request, f"{_('Relays updated')}: {len(pairs)}", messages.SUCCESS)
if failed:
    self.message_user(request, f"{_('Failed to publish relay control message')}: {', '.join(failed)}", messages.ERROR)
```

## Step 3 — Add admin actions

**File:** odin/apps/relays/admin.py:247

```python
@admin.action(description=_("Force ON"), permissions=["change"])
def force_on(self, request: HttpRequest, queryset: QuerySet) -> None:
    """Force every selected relay to ON."""
    self._apply_force_state(request, queryset, RelayState.ON.value)


@admin.action(description=_("Force OFF"), permissions=["change"])
def force_off(self, request: HttpRequest, queryset: QuerySet) -> None:
    """Force every selected relay to OFF."""
    self._apply_force_state(request, queryset, RelayState.OFF.value)


@admin.action(description=_("Clear forced state"), permissions=["change"])
def clear_force_state(self, request: HttpRequest, queryset: QuerySet) -> None:
    """Remove the forced state from every selected relay."""
    self._apply_force_state(request, queryset, None)
```

## Test Results
- All 660 pytest tests pass
- Admin interface shows all three new actions
- Audit logs show both forced-state changes and resulting transitions
- Failed Redis publishes are properly reported

## Follow-ups
- None

## References
- External: <linear ticket URL>
- Related: [Relay log consumer — review and fixes](/pages/2026-09-29-relay-log-consumer-fixes.md)
- Related: [MNT-267: Override schedule admin component](/pages/2026-10-27-mnt-267-override-schedule-admin-component.md)
- Related: [MNT-255: Override by schedule](/pages/2026-10-25-mnt-255-override-by-schedule.md)
- Related: [RelayTargetStateService review — antifreeze fail-safe and rule order](/pages/2026-10-26-relay-target-state-antifreeze-review.md)
