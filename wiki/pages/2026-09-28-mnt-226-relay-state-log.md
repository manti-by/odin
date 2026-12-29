---
title: 'MNT-226: Relay state log'
date: '2026-09-28'
generated: {by: 'process:demetra', at: '2026-12-11T00:00:00Z'}
description: MNT-226 implemented a RelayLog model and RelayLogService to record relay state, mode, force-state, and context changes across the API, admin, and Redis consumer, completing the feature with a migration, passing tests, and documentation while later reviews noted potential drift between logged stored modes and live-computed API modes.
type: implementation
status: stable
resolution: resolved
session_id: ses_f16739d48ffen6HyahSVMY3X25
services: [views, admin, 0010_relaylog, models, services, test_sensors_dashboard, test_consumer, test_relays, test_relay_log, pyproject, uv, INDEX, 2026-09-28-mnt-226-relay-state-log]
branch: mnt-226-relay-state-log
tickets: [MNT-226]
tags: [wiki, feature, backend]
related: [2026-09-11-relay-state-redis-consumer.md, 2026-09-18-relay-state-mode-refactor.md, 2026-09-22-mnt-217-relay-schedule-component.md, 2026-09-23-relay-mode-compute-on-read.md, 2026-09-29-relay-log-consumer-fixes.md, 2026-10-15-mnt-250-schedule-cycle-rule.md]
---

# MNT-226: Relay state log

## TL;DR

The relay state log feature has been implemented, allowing for the tracking of changes to relay state, mode, and force state. A new RelayLog model and RelayLogService have been added to store and manage these changes. The implementation includes tests and a new migration, and all tests have passed. A wiki page has been added to document the changes.

---

## Overview

A new RelayLog model has been added to odin/apps/relays/models.py to store changes to relay state, mode, and force state. The RelayLogService class in odin/apps/relays/services.py creates a new RelayLog entry when any tracked field changes. Explicit calls to the RelayLogService have been added in various locations, including odin/api/v1/relays/views.py and odin/apps/relays/admin.py. Tests have been added to odin/tests/services/test_relay_log.py to cover the new functionality. This builds on the relay state/mode column refactor ([Relay state/mode refactor — review, test sync, and fixes](/pages/2026-09-18-relay-state-mode-refactor.md)), the compute-on-read change ([Relay mode computed on read](/pages/2026-09-23-relay-mode-compute-on-read.md)), and the Redis consumer ([Relay state sync — admin refresh and Redis consumer](/pages/2026-09-11-relay-state-redis-consumer.md)).

> **Note 2026-09-29 (Consistency Agent):** `RelayLogService.snapshot()` logs the **stored** `mode`
> column (`getattr(relay, "mode")` in `odin/apps/relays/services.py:28`), recomputed on write via
> `RelayTargetStateService` in `odin/api/v1/relays/views.py:68` — not the live-computed read value
> from `Relay.get_target_state()`. The logged mode and the API-served mode can therefore differ
> between writes; see the cosmetic-drift follow-up in [Relay mode computed on read](/pages/2026-09-23-relay-mode-compute-on-read.md).

## Changed files

- `odin/api/v1/relays/views.py` (7/2)
- `odin/apps/relays/admin.py` (19/1)
- `odin/apps/relays/migrations/0010_relaylog.py` (130/0)
- `odin/apps/relays/models.py` (92/7)
- `odin/apps/relays/services.py` (49/2)
- `odin/tests/api/test_sensors_dashboard.py` (13/0)
- `odin/tests/commands/test_consumer.py` (19/0)
- `odin/tests/models/test_relays.py` (37/37)
- `odin/tests/services/test_relay_log.py` (274/0)
- `pyproject.toml` (1/1)
- `uv.lock` (2/2)
- `wiki/INDEX.md` (2/0)
- `wiki/pages/2026-09-28-mnt-226-relay-state-log.md` (198/0)

## Stat

```text
odin/api/v1/relays/views.py                      |   9 +-

 odin/apps/relays/admin.py                        |  20 +-

 odin/apps/relays/migrations/0010_relaylog.py     | 130 +++++++++++

 odin/apps/relays/models.py                       |  99 +++++++-

 odin/apps/relays/services.py                     |  51 ++++-

 odin/tests/api/test_sensors_dashboard.py         |  13 ++

 odin/tests/commands/test_consumer.py             |  19 ++

 odin/tests/models/test_relays.py                 |  74 +++---

 odin/tests/services/test_relay_log.py            | 274 +++++++++++++++++++++++

 pyproject.toml                                   |   2 +-

 uv.lock                                          |   4 +-

 wiki/INDEX.md                                    |   2 +

 wiki/pages/2026-09-28-mnt-226-relay-state-log.md | 198 ++++++++++++++++

 13 files changed, 843 insertions(+), 52 deletions(-)
```

## Build plan

## Implementation Plan
### Step 1: Add RelayLog Model
Create a new `RelayLog` model in `odin/apps/relays/models.py` with the following fields:
- `relay`: ForeignKey to `Relay`
- `old_state`, `new_state`: nullable CharField with `RelayState.choices`
- `old_mode`, `new_mode`: nullable CharField with `RelayMode.choices`
  (> **Note 2026-10-16 (Consistency Agent):** `RelayMode` gained `CYCLE` on 2026-10-16
  ([MNT-250 spec review — schedule cycle rule](/pages/2026-10-15-mnt-250-schedule-cycle-rule.md)), which required migration
  `0011_alter_relay_mode_alter_relaylog_new_mode_and_more` — a third `AlterField` on top of the two
  above. Adding a mode to that enum is never just a model edit: it always means three migrations.)
- `old_force_state`, `new_force_state`: nullable CharField with `RelayState.active_choices()`
- `old_context`, `new_context`: nullable JSONField
- `updated_by`: nullable ForeignKey to `AUTH_USER_MODEL`
- `updated_at`, `created_at`: DateTimeField

### Step 2: Add RelayLogService
Create a `RelayLogService` class in `odin/apps/relays/services.py` with a `log_change` method to create a `RelayLog` row when at least one tracked field changes.

### Step 3: Wire Explicit Calls

> **Note 2026-10-22 (Consistency Agent):** the session text below was truncated mid-sentence.
> Completed from the shipped code (see also [Relay log consumer — review and fixes](/pages/2026-09-29-relay-log-consumer-fixes.md)): snapshot the
> relay with `RelayLogService.snapshot()` before a mutation, then call
> `RelayLogService.log_change(before)` after persisting it — in the Redis consumer under
> `RELAY_STATE_UPDATE` handling, in the relay API `perform_update`, and in `RelayAdmin.save_model`.
>
> **Note 2026-12-02 (Consistency Agent):** `RelayAdmin.save_model` is no longer a logging call site.
> Since the async relay-log rework it only publishes `obj.get_target_state()`; the `RelayLog` row is
> written by the consumer when the state comes back. Logging call sites today are the consumer and
> `perform_update` only — see [Relay log consumer — review and fixes](/pages/2026-09-29-relay-log-consumer-fixes.md), finding 4.

## Test Results

- Session status: `resolved`
- OpenCode session id: `ses_f16739d48ffen6HyahSVMY3X25`

---


>
> **Note 2026-12-11 (Consistency Agent):** the logging call-site claims above ("consumer and
> `perform_update` only" / admin is publish-only) are superseded by CH-22: the relay admin's
> batch force actions (`_apply_force_state` in `odin/apps/relays/admin.py`) now also log
> synchronously via `RelayLogService.log_change()`. `Relay.refresh_state()` persists state+mode
> with deliberately no `RelayLog` row — unchanged.

## Follow-ups

- None

## References

- Related: [MNT-217: Relay schedule component](/pages/2026-09-22-mnt-217-relay-schedule-component.md)
- Related: [Relay log consumer — review and fixes](/pages/2026-09-29-relay-log-consumer-fixes.md)
- External: https://linear.app/mnt/issue/MNT-226/relay-state-log
