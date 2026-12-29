---
title: 'MNT-215: Midseason mode'
date: '2026-09-19'
generated: {by: 'opencode/deepseek-v4.1-flash-free', at: '2026-12-16T19:27:37Z'}
description: "This page documents the MNT-215 implementation of midseason relay mode, configuring pumps to cycle during daytime hours while keeping servos unconditionally open, removing the ignored relay state, and switching test settings to MD5 password hashing, later shortened to a 20-minute cadence and updated for FALLBACK removal."
type: implementation
status: stable
resolution: resolved
session_id: ses_f47a82a55ffe6EHsQbDq9UIfPs
services: [Makefile, services, models, frontend, test_relays, pyproject, uv, .sessions, INDEX, 2026-09-19-mnt-215-midseason-mode]
branch: mnt-215-midseason-mode
tickets: [MNT-215]
tags: [wiki, feature, backend, frontend]
related: [2026-09-18-relay-state-mode-refactor.md, 2026-09-21-esp8266-indicator-icons.md, 2026-09-22-mnt-217-relay-schedule-component.md, 2026-09-23-relay-mode-compute-on-read.md, 2026-10-11-midseason-pump-cadence-30min.md, 2026-10-15-mnt-250-schedule-cycle-rule.md]
---

# MNT-215: Midseason mode

## TL;DR

Midseason mode activates the pump in the daytime window defined by
`self.now.hour >= 6 and self.now.hour % 2 == 0 and self.now.minute < 30` — **30 minutes every 2 hours**
— replacing the original *1 hour every 3 hours* (`hour >= 6 and hour % 3 == 0`, which this page
describes as originally shipped) and the still-earlier 10-minute-every-hour rule. Servos stay open
(`OFF, MIDSEASON`) for the whole midseason window rather than inverting with the pump. The
`hour % 3` cadence below is historical; see [Midseason pump cadence — 30 minutes every 2 hours](/pages/2026-10-11-midseason-pump-cadence-30min.md).

---

## Overview

The implementation updated the relay state service in `odin/apps/relays/services.py` to enable midseason mode on a repeating daytime window. Key changes include updates to the `get_pump_target_state` and `get_servo_target_state` methods, as well as the addition of a new wiki page `wiki/pages/2026-09-19-mnt-215-midseason-mode.md` and test updates in `odin/tests/models/test_relays.py`. A later refinement scoped the pump activation to daytime hours (`hour >= 6`) and made servos unconditionally open during midseason.

The cadence shipped here was *1 hour every 3 hours*; it is now *30 minutes every 2 hours* — see the
note above and [Midseason pump cadence — 30 minutes every 2 hours](/pages/2026-10-11-midseason-pump-cadence-30min.md).

## Changed files

- `Makefile` (6/1)
- `odin/apps/relays/models.py` (1/1)
- `odin/apps/relays/services.py` (4/4)
- `odin/settings/test.py` (2/0)
- `odin/tests/models/test_relays.py` (84/10)
- `frontend/` (relay indicator icons — see [ESP8266 relay indicators: SVG icons + mode tooltip](/pages/2026-09-21-esp8266-indicator-icons.md))
- `pyproject.toml` (1/1)
- `uv.lock` (1/1)
- `wiki/.sessions.json` (2/1)
- `wiki/INDEX.md` (1/0)
- `wiki/pages/2026-09-19-mnt-215-midseason-mode.md` (146/0)

## Stat

```text
Makefile                                        |   7 +-

 odin/apps/relays/services.py                    |   8 +-

 odin/tests/models/test_relays.py                |  94 +++++++++++++--

 pyproject.toml                                  |   2 +-

 uv.lock                                         |   2 +-

 wiki/.sessions.json                             |   3 +-

 wiki/INDEX.md                                   |   1 +

 wiki/pages/2026-09-19-mnt-215-midseason-mode.md | 146 ++++++++++++++++++++++++

 8 files changed, 245 insertions(+), 18 deletions(-)
```


>
> **Note 2026-12-11 (Consistency Agent):** the band edges in the Refinements/Implementation Steps
> below (`8 < outside_temp < 15` servo/pump branches) are superseded — the shipped bands are
> 10/17 °C on the raw temperature, extended to 20 °C by the Steadman apparent temperature
> (`MIDSEASON_TEMP_MIN`/`SUMMER_TEMP_MIN`/`MIDSEASON_EXTENDED_TEMP_MAX` in
> `odin/apps/relays/services.py`). The cadence notes above remain current. See the MNT-253 and
> MNT-255 pages.

## Build plan

## Implementation Plan

> **Note 2026-10-11 (Consistency Agent):** the `hour % 3` predicate below was **superseded**. The
> midseason pump cadence is now *30 minutes every 2 hours*, guarded by
> `self.now.hour >= 6 and self.now.hour % 2 == 0 and self.now.minute < 30`
> (`odin/apps/relays/services.py:107`; it was `:101` until the MNT-250 schedule cycle shifted it,
> and the predicate itself moved to `services.py:136-140` on 2026-10-22 when MNT-253 extracted the
> band check into `get_weather_mode()` at `:101`).
> The servo rule and the `hour >= 6` night guard are unchanged. See
> [Midseason pump cadence — 30 minutes every 2 hours](/pages/2026-10-11-midseason-pump-cadence-30min.md).
>
> **Note 2026-10-16 (Consistency Agent):** MNT-250 did **not** touch midseason — band, cadence and night
> guard are all as documented above. It added a separate, night-guard-free `CYCLE` rule in the *schedule*
> branch, which looks similar but is a different decision path. See
> [MNT-250 spec review — schedule cycle rule](/pages/2026-10-15-mnt-250-schedule-cycle-rule.md).
>
> **Note 2026-12-16 (Consistency Agent):** the cadence was shortened again to **20 minutes**:
> `is_cycle_window()` is now `hour % 2 == 0 and minute < 20` (`[H:00, H:20)`), so midseason runs
> 6:00–6:20, 8:00–8:20, … The earlier 30-minute predicates in the notes above are historical; the
> `hour >= 6` night guard and the always-open servo rule are unchanged. `RelayMode.FALLBACK` was
> also removed on 2026-12-16.

### Key Technical Decisions
- Window selection is based on `self.now.hour % 3 == 0`, using the modulus operator against the 24-hour clock. *(superseded — see the note above)*
- The pump runs only inside the active hour during the day: the guard is `self.now.hour >= 6 and self.now.hour % 3 == 0`, so night hours (0–5) never activate midseason heating.
- Servos are always open (OFF) in midseason — the original pump↔servo inversion was removed, since a servo must not close while the pump cycles.
- The `hour % 3` predicate is independent of `minute`, so the existing `get_current_period_from_schedule()` call only matters when the weather branch is skipped.

### Implementation Steps
1. **Update pump midseason branch in `odin/apps/relays/services.py`**: Replace the `8 < outside_temp < 15` block in `RelayTargetStateService.get_pump_target_state` with a new guard based on `self.now.hour >= 6 and self.now.hour % 3 == 0` — returns `(ON, MIDSEASON)` in the active daytime hour, `(OFF, MIDSEASON)` otherwise.
2. **Update servo midseason branch in `odin/apps/relays/services.py`**: In `RelayTargetStateService.get_servo_target_state`, return `(OFF, MIDSEASON)` unconditionally inside the `8 < outside_temp < 15` block — servos stay open for the whole midseason window.

## Refinements

Follow-up changes in the working tree after the initial merge adjust the midseason behavior further:

- **`odin/apps/relays/services.py`** — the pump midseason guard is now
  `self.now.hour >= 6 and self.now.hour % 3 == 0`, so midseason heating never runs at night
  (hours 0–5). The servo midseason branch dropped its hour-based inversion and now returns
  `(OFF, MIDSEASON)` unconditionally — servos always stay open during midseason.
- **`odin/apps/relays/models.py`** — removed `RelayState.IGNORED` from the `RelayState` choices;
  `state` is now `ON`/`OFF`/`UNKNOWN` only. `RelayMode.IGNORED` (used when a servo's related pump
  is off) is kept.
- **Frontend** — the ESP8266 tile now renders relay state/mode via SVG icons and dots instead of
  the old `is_on`-based dots; the `MIDSEASON` mode is surfaced as a tooltip on the indicator. See
  [ESP8266 relay indicators: SVG icons + mode tooltip](/pages/2026-09-21-esp8266-indicator-icons.md).
- **`odin/tests/models/test_relays.py`** — midseason tests updated to the refined behavior.
- **`odin/settings/test.py`** — `PASSWORD_HASHERS` set to the fast MD5 hasher (test speedup).

## Test Results

- Session status: `resolved`
- OpenCode session id: `ses_f47a82a55ffe6EHsQbDq9UIfPs`
- The midseason tests in `odin/tests/models/test_relays.py` were synced to the refined behavior:
  pump cadence is day-only (`hour >= 6`) and servos stay open at every hour — `58 passed`.
- Test speedup: the slow suite (~82 s) was traced to PBKDF2 password hashing in `UserFactory`
  (≈535 ms per hash, two hashes per API test); `PASSWORD_HASHERS` in `odin/settings/test.py` now
  uses the fast MD5 hasher, dropping the full run to ~4 s.

---

## Follow-ups

- None

## References

- Related: [Relay state/mode refactor — review, test sync, and fixes](/pages/2026-09-18-relay-state-mode-refactor.md) — established the compute-on-read `RelayMode` split this page extended
- Related: [MNT-217: Relay schedule component](/pages/2026-09-22-mnt-217-relay-schedule-component.md)
- Related: [Relay mode computed on read](/pages/2026-09-23-relay-mode-compute-on-read.md)
- External: https://linear.app/mnt/issue/MNT-215/midseason-mode
