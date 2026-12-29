---
title: Mock Kafka and systemctl in dashboard tests for CI
date: '2026-07-17'
generated: {by: 'process:demetra', at: '2026-12-11T00:00:00Z'}
description: The page documents mocking Kafka and systemctl in dashboard tests to remove CI dependencies, which made all 9 dashboard tests pass and reduced full-suite failures from 7 to 0, though Kafka mocking is now obsolete after Kafka’s removal while systemctl mocking remains relevant.
type: implementation
status: stable
resolution: resolved
session_id: ses_090b6cef1ffeZJhabRdjqA2WRX
services: [main]
branch: master
tickets: []
tags: [testing, ci, kafka, mocking]
related: [2026-07-21-react-frontend-pr-review-fixes.md, 2026-09-23-mnt-218-split-dashboard-api.md]
---

# Mock Kafka and systemctl in dashboard tests for CI

## TL;DR

Dashboard tests fail in CI / macOS because `KafkaService.get_relay_data()` tries to connect to Kafka (not available) and `systemd_status()` calls `/usr/bin/systemctl` (not available). Both are mocked in `test_dashboard.py` — `systemd_status` at the class level via `setup_method`, Kafka per test where needed. All 9 dashboard tests pass after the fix.

> **Note 2026-10-11 (Consistency Agent):** the Kafka half of this page is **historical**. Kafka was
> removed from the project entirely; there is no `KafkaService`, no `kafka` dependency, and no
> `refresh_state_from_kafka` in the current tree. The `systemd_status` half still holds — it lives in
> `odin/apps/core/services.py` and is still patched in `odin/tests/api/test_systemd.py`. The
> aggregate dashboard view was also removed, so `test_dashboard.py` no longer exists; the dashboard
> tests now live in `odin/tests/api/test_sensors_dashboard.py`. See
> [MNT-218: Split dashboard API](/pages/2026-09-23-mnt-218-split-dashboard-api.md).

---

## Overview

GitHub Actions and dev machines (macOS) don't have Kafka brokers or `systemctl`. The dashboard view's `build_index_context` calls both `systemd_status` and `KafkaService.get_relay_data` (through the relay's `refresh_state_from_kafka`), so every dashboard test blows up with either `NoBrokersAvailable` or `FileNotFoundError` for `/usr/bin/systemctl`.

Fix: add `unittest.mock.patch` to the test class.

## Step 1 — Mock `systemd_status` at the class level

`build_index_context` calls `systemd_status(service)` which runs `subprocess.run(["/usr/bin/systemctl", ...])`. Every dashboard test triggers this, so the mock is applied in `setup_method` and torn down in `teardown_method`.

**File:** `odin/tests/views/test_dashboard.py` — `setup_method`

**Before:** no mocking → `FileNotFoundError` on non-Linux.
**After:** `setup_method` patches `odin.apps.core.services.systemd_status` → returns a canned dict `{"active": "active", ...}`.

## Step 2 — Mock `KafkaService.get_relay_data` per test

`test_dashboard__sensor_relay_and_linked_sensor` is the only test that exercises a relay with Kafka state refresh.

**File:** `odin/tests/views/test_dashboard.py` — `test_dashboard__sensor_relay_and_linked_sensor`

**Before:** `KafkaService.get_relay_data` → `KafkaConsumer(...)` → `NoBrokersAvailable`.
**After:** patched to return `{"state": "ON"}`.

## Test Results

```text
9 passed in test_dashboard.py        ✓
Full suite: 7 failed → 0 failed     ✓
```

> **Note 2026-08-24:** Kafka has since been removed from odin entirely (Redis
> pub/sub cutover). The `KafkaService.get_relay_data` mock no longer exists;
> the equivalent CI mock now patches `RedisBus.get_relay_latest_message`
> (`odin/apps/core/redis_bus.py:120`) in `odin/tests/api/test_sensors_dashboard.py`.
> (Corrected 2026-12-11: there is no `get_relay_state` and no
> `odin/tests/views/test_dashboard.py` — deleted by MNT-218. `systemd_status()` takes no
> argument (`odin/apps/core/services.py:10`) and is patched per-test in
> `odin/tests/api/test_systemd.py`, not at class level; the `systemd_status(service)` call in
> Step 1 above is likewise historical.)

---

## Follow-ups

- None

## References

- Related: [React frontend PR review — apply CodeRabbit + coding-guideline fixes](/pages/2026-07-21-react-frontend-pr-review-fixes.md)
- Related: [MNT-218: Split dashboard API](/pages/2026-09-23-mnt-218-split-dashboard-api.md) — removed the aggregate dashboard endpoint this page's mocks targeted
