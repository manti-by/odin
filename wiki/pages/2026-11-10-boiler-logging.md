---
title: Boiler logging — hourly mode and setpoint snapshots
date: '2026-11-10'
generated: {by: 'process:demetra', at: '2026-12-11T00:00:00Z'}
description: CH-9 added an hourly BoilerLog snapshot of the boiler mode and setpoints via a BoilerLog model, shared state reader, service, management command and RQ-backed scheduler job, later extended with live eBus setpoint fallback, a full JSON eBus status context, Django admin registration, and deletion of 44 historical NULL rows, with all 646 tests, 226 MCP tests and quality checks passing.
type: implementation
status: stable
resolution: resolved
session_id: ses_e391db859ffe3C5XRczuMAHjcQ
services: [boiler, boiler-models, boiler-services, scheduler, rq, api-boiler, django-admin, test_boiler_log]
branch: ch-9-boiler-logging
tickets: [CH-9]
tags: [boiler, logging, rq, scheduler, models, django-admin]
related: [2026-09-27-boiler-live-status-api.md, 2026-09-18-mnt-208-boiler-dashboard.md, 2026-09-17-mnt-206-boiler-mode-controller.md]
---

# Boiler logging — hourly mode and setpoint snapshots

> Rewritten 2026-11-25: the original implementation stored only override-file setpoints, which left
> `flow_temp` / `hwc_temp` NULL in panel mode. The log now falls back to the live eBus setpoints shown
> on the dashboard, stores every readable eBus field in a JSON `context`, has an admin page, and the
> old NULL-only rows were deleted.

## TL;DR

CH-9 added an hourly `BoilerLog` row with the mode in effect plus the active setpoints, written by
`BoilerLogService` through the RQ `default` queue: the boiler app's first model and migration, a
shared `get_current_state()` reader used by both the status API and the log, a `boiler_log`
management command, and an hourly `@scheduler.scheduled_job` that enqueues the callable. A later fix
made the setpoints useful in panel mode: override values win when present, otherwise the service
reads the same live eBus fields the dashboard tile displays (`FlowTempDesired`,
`StorageTempDesired`). Each row also carries a JSON `context` with every field from
`BoilerStatusService.status()`. `BoilerLog` is registered in Django admin, and the 44 historical rows
with NULL setpoints were removed because that data could not be backfilled.

---

## Symptom (2026-11-25)

The new admin page listed `mixed` rows with empty `flow_temp` / `hwc_temp`, while the dashboard tile
showed real numbers (`Flow 35°C`, `Tank 45°C`).

Evidence:

- `SELECT count(*) FROM boiler_boilerlog` → 44 rows, all with both setpoint columns NULL.
- `/var/lib/boiler-set/state` did not exist: the boiler was running on its panel settings, with no
  SetMode override.
- `GET /api/v1/boiler/status/` also returned `target_temp: null` / `hwc_temp: null` in panel mode —
  those fields are override-derived too.
- `ebusctl read -f -c bai FlowTempDesired` → `35.00`, `StorageTempDesired` → `45.00`, and the tile
  renders exactly those two live fields (`frontend/src/components/tile/BoilerTile.tsx:79,83`).

Root cause: `get_current_state()` reads setpoints only from the override file. The original ticket
explicitly chose that source, so a snapshot without an override stored NULL even though the panel
setpoints were available on the bus.

## Overview of the feature

Three decisions were settled on the ticket before implementation:

- The setpoints were originally read only from the saved override file — the way
  `BoilerStatusView.target_temp` / `hwc_temp` are derived — not from the live bus fields. The
  2026-11-25 update kept override precedence but added live `FlowTempDesired` /
  `StorageTempDesired` as a fallback, so panel mode no longer logs empty temperatures.
- `hcmode` stores the display mode (`BoilerMode`: `heating` / `mixed` / `off` / `boiling`), not the
  raw SetMode token, while keeping the ticket's column name.
- The job enqueues the callable `log_boiler_status` on the existing queue handle instead of calling
  a management command inline. It is the first production use of RQ in this project.

Other pieces:

- `BoilerLog` is the boiler app's first model (`odin/apps/boiler/models.py`), with `hcmode`
  (`BoilerMode`), nullable `flow_temp` / `hwc_temp` columns (whole degrees, `None` when a field is
  `-`/not controlled or no override is active — not floats), a JSON `context`, and indexed
  `created_at`; ordering is newest first.
- `get_current_state()` (`odin/apps/boiler/services/state.py`) still supplies the mode in effect and
  the override setpoints to `GET /api/v1/boiler/status/`. The API is deliberately unchanged.
- `BoilerLogService` (`odin/apps/boiler/services/log.py`) is the only place that augments those
  override setpoints with live eBus values. It takes an optional `BoilerStatusService` for injection,
  reads `status()` once per snapshot, and reuses that dict for both the fallback setpoints and the
  stored `context`. `status()` catches `EbusdError` per field, so an outage records `error: ...`
  strings in the context rather than losing the whole row.
- `log_boiler_status()` is a module-level function (RQ serializes jobs by import path), exposed via
  `manage.py boiler_log` and scheduled hourly in `odin/apps/core/scheduler.py` on the `default` queue.
- `BoilerLogAdmin` (`odin/apps/boiler/admin.py`) registers the model with `list_display`,
  `search_fields` and `list_filter`, mirroring `SensorLogAdmin`.
- The mode is always recorded: `BoilerModeService.get_current_mode()` falls back to the weather/pump
  decision when no override is active. A setpoint can still be `NULL` only when eBus is unreachable.

## Step 1 — model and enum

**File:** `odin/apps/boiler/models.py` (new), `odin/apps/boiler/migrations/0001_initial.py` (new),
`odin/apps/boiler/migrations/0002_boilerlog_context.py` (2026-11-25)

`BoilerMode` moved here from `services/mode.py` (and is re-exported there), because every other enum
in the repo lives in its app's `models.py`. The re-export keeps
`from odin.apps.boiler.services.mode import BoilerMode` and
`from odin.apps.boiler.services import BoilerMode` working. The fields are nullable integers on
purpose: the log can still record the mode when eBus is unreachable. `context` is a
`JSONField(default=dict, blank=True)` added by `0002_boilerlog_context` and filled with the live
status dict. `objects = models.Manager()` is explicit so `ty` does not complain about a missing
manager.

```python
class BoilerMode(models.TextChoices):
    HEATING = "heating", "Heating"
    MIXED = "mixed", "Mixed"
    OFF = "off", "Off"
    BOILING = "boiling", "Boiling"
    CLEAR_OVERRIDE = "clear_override", "Clear override"


class BoilerLog(models.Model):
    """One snapshot of the boiler's mode and setpoints."""

    hcmode: models.CharField[BoilerMode] = models.CharField(
        max_length=16, choices=BoilerMode.choices, verbose_name=_("Mode")
    )
    flow_temp: models.IntegerField[int] | None = models.IntegerField(
        null=True, blank=True, verbose_name=_("Flow temperature")
    )
    hwc_temp: models.IntegerField[int] | None = models.IntegerField(
        null=True, blank=True, verbose_name=_("Hot-water temperature")
    )
    context: models.JSONField[dict] = models.JSONField(default=dict, blank=True, verbose_name=_("Context"))

    created_at: models.DateTimeField[datetime] = models.DateTimeField(
        auto_now_add=True, db_index=True, verbose_name=_("Created at")
    )

    objects = models.Manager()

    class Meta:
        verbose_name = _("boiler log")
        verbose_name_plural = _("boiler logs")
        ordering = ("-created_at",)
```

## Step 2 — shared state reader (unchanged)

**File:** `odin/apps/boiler/services/state.py`

```python
@dataclass(frozen=True)
class BoilerState:
    """Boiler mode plus the setpoints saved in the active override."""

    mode: BoilerMode
    flow_temp: int | None
    hwc_temp: int | None


def get_current_state() -> BoilerState:
    override = BoilerStatusService().current_override()
    flow_temp = hwc_temp = None
    if override:
        _, flow_temp, hwc_temp = parse_override(override)

    return BoilerState(mode=BoilerModeService().get_current_mode(), flow_temp=flow_temp, hwc_temp=hwc_temp)
```

`BoilerStatusView` still builds `mode` / `target_temp` / `hwc_temp` from this helper, so the API and
the log cannot drift. The view keeps its own `BoilerStatusService()` for `override_active`,
`override_updated_at()`, `is_alive()` and `status()`, so the override file is read at least three times per request
(view, `get_current_state()`, `get_current_mode()`; a fourth if `get_target_mode()` is reached)
— harmless, since `_save_state` writes it atomically with `os.replace`. Leaving the helper alone
keeps the API contract stable; only the log needs live values.

## Step 3 — live setpoint fallback and the eBus context

**File:** `odin/apps/boiler/services/log.py`

```python
class BoilerLogService:
    """Persist the boiler's current state as ``BoilerLog`` rows."""

    def __init__(self, status: BoilerStatusService | None = None):
        self.status = status or BoilerStatusService()

    def get_state(self, status: dict[str, str] | None = None) -> BoilerState:
        """The mode in effect plus the active setpoints, falling back to live eBus setpoints."""
        status = self.status.status() if status is None else status
        state = get_current_state()
        return BoilerState(
            mode=state.mode,
            flow_temp=state.flow_temp if state.flow_temp is not None else parse_temp(status.get("FlowTempDesired", "")),
            hwc_temp=state.hwc_temp if state.hwc_temp is not None else parse_temp(status.get("StorageTempDesired", "")),
        )

    def log(self) -> BoilerLog:
        status = self.status.status()
        state = self.get_state(status)
        entry = BoilerLog.objects.create(
            hcmode=state.mode,
            flow_temp=state.flow_temp,
            hwc_temp=state.hwc_temp,
            context=status,
        )
        logger.info(f"Boiler state logged: {entry}")
        return entry


def log_boiler_status() -> BoilerLog:
    """Scheduler entry point: store one snapshot of the current boiler state."""
    return BoilerLogService().log()
```

Rules to remember:

- `log()` calls `status()` once per snapshot and reuses that dict for both the fallback setpoints and
  `context`, so the columns and the JSON describe the same eBus read. `log_boiler_status` returns the
  stored row; RQ serializes a job by import path
  (`odin.apps.boiler.services.log.log_boiler_status`), so the worker rebuilds it from the queue
  payload.
- **File:** `odin/apps/boiler/services/status.py` — `status()` iterates `STATUS_FIELDS`:
  `FlowTempDesired`, `HwcTempDesired`, `StorageTempDesired`, `FlowTemp`, `ReturnTemp`, `StorageTemp`,
  `ModulationDesired`, `Status01`, `Status02`. These are the nine bai fields that currently return
  data; `ebusctl find -c bai` reports the rest as "no data stored". Values stay raw strings (e.g.
  `"37.12;ok"`), and a failed read is stored as `"error: ..."` by `status()`.
- The saved override wins per field. A field written as `-` (not controlled) falls back to the live
  value, which is what the boiler actually uses from its panel.
- `StorageTempDesired` is the tank field the dashboard labels "Tank"; `HwcTempDesired` is not used
  for the `hwc_temp` column, but it is preserved in `context`.
- **File:** `odin/apps/boiler/services/status.py` — `parse_temp()` (formerly private `_parse_temp`)
  accepts both override integers (`45`) and eBus decimals (`45.00`), and maps `-` or garbage to
  `None`. `parse_override()` uses the same helper.

## Step 4 — management command and hourly job

**File:** `odin/apps/boiler/management/commands/boiler_log.py`, `odin/apps/core/scheduler.py`

```python
class Command(BaseCommand):
    help = description = "Store a snapshot of the current boiler mode and setpoints."

    def handle(self, *args, **options):
        entry = log_boiler_status()

        self.stdout.write(self.style.SUCCESS(f"logged {entry}"))
```

A plain `BaseCommand`, like `boiler_set` / `boiler_status` in the same app, for manual runs and
diagnostics. APScheduler enqueues the same callable hourly
(`id="log_boiler_status"`, `max_instances=1`):

```python
@scheduler.scheduled_job("interval", hours=1, id="log_boiler_status", max_instances=1)
def schedule_log_boiler_status():
    """Store an hourly snapshot of the boiler's mode and setpoints. ..."""
    from odin.apps.boiler.services.log import log_boiler_status

    try:
        queue.enqueue(log_boiler_status)
    except Exception:
        logger.exception("Boiler log job could not be enqueued")
```

- `queue` is the `get_queue(name="default", is_async=settings.QUEUE_SCHEDULED_TASKS)` handle declared
  at `odin/apps/core/scheduler.py:12`, unused until this job; the worker already runs as
  `manage.py rqworker default` (`configs/worker.service`), so no new service unit.
- The import is function-local, mirroring the commented-out `update_boiler_mode` job below it, which
  keeps the core app free of a module-level boiler dependency during app loading.
- `max_instances=1` prevents overlap; the `try/except` keeps a Redis outage from surfacing as an
  unhandled job error, and the next tick retries.
- The callable is not `queue_`-prefixed — a deliberate, documented exception to the background-task
  convention in `AGENTS.md`.

## Step 5 — Django admin

**File:** `odin/apps/boiler/admin.py` (new 2026-11-25)

```python
@admin.register(BoilerLog)
class BoilerLogAdmin(admin.ModelAdmin):
    list_display = ("hcmode", "flow_temp", "hwc_temp", "created_at")
    search_fields = ("hcmode",)
    list_filter = ("hcmode", "created_at")
```

Mirrors `SensorLogAdmin`. No read API for the rows was requested.

## Step 6 — data cleanup

All 44 existing rows had both setpoints NULL. They could not be backfilled: the historical panel
setpoints were never written anywhere, so they were deleted with
`DELETE FROM boiler_boilerlog WHERE flow_temp IS NULL OR hwc_temp IS NULL;`. New rows created after
the fix carry real values (except when eBus itself is unreachable). Migration
`0002_boilerlog_context` was applied to the live database; the row written before the migration had
`context = {}` and was removed, so the remaining sample row has all nine eBus fields in `context`.

## Tests

- `odin/tests/services/test_boiler_log.py`: 8 tests — override precedence (heating/boiling/mixed),
  live fallback in panel mode with and without weather, context equals the full `STATUS_FIELDS` dict,
  `EbusdError` per field → `error: ...` strings in context and NULL setpoints, the
  `log_boiler_status` entry point, and the scheduler enqueue wiring.
- `odin/tests/commands/test_boiler_log.py`: 2 tests — the command creates and prints the row,
  including context.
- `odin/tests/conftest.py` gained a shared `boiler_state` fixture (temporary override file paths) and
  later `boiler_live_status`, which stubs `BoilerStatusService.status` with a full nine-field dict so
  no test talks to the eBus daemon.
- `odin/tests/api/test_boiler.py` (8) and `odin/tests/services/test_boiler_mode_controller.py` pass,
  so the view refactor and the enum move are behaviour-preserving.
- Full `odin/` suite on PostgreSQL: **645 passed** originally, **646 passed** after the updates.
  `mcp_server/`: **226 passed**. `ruff check` / `ruff format --check`, `ty check`, targeted
  `pre-commit run` (incl. bandit) and `makemigrations --check` / `manage.py check` are clean. The repo
  has no coverage tooling configured, so no coverage figure is claimed here.

---

## Follow-ups

- `BoilerLog` rows are never pruned — 24 rows/day; add a retention job if the table needs bounding.
- The API's `target_temp` / `hwc_temp` remain override-only; clients wanting live setpoints should
  read `status.FlowTempDesired` / `status.StorageTempDesired`, as the tile does.
- `hcmode` keeps the ticket's column name while storing a `BoilerMode` value, not the raw eBus token
  (`auto`/`heat`/`water`/`off`, which stays in the override file only).
- The `boiler_state` fixture is still duplicated in two older boiler test modules and can now be
  dropped in favour of the conftest copy.

## References

- Related: [Boiler tile shows no temperatures — API returns override, not live status](/pages/2026-09-27-boiler-live-status-api.md) — the fix that added live eBus fields to the status API the snapshot mirrors
- Related: [MNT-208: Boiler dashboard](/pages/2026-09-18-mnt-208-boiler-dashboard.md) — boiler tile and the status endpoint
- Related: [MNT-206: Boiler mode controller](/pages/2026-09-17-mnt-206-boiler-mode-controller.md) — `BoilerModeService`, the mode decision
