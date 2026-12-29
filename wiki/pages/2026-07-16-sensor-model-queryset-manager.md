---
title: Sensor Model QuerySet and Manager Investigation
date: '2026-07-16'
generated: {by: 'process:demetra', at: '2026-12-11T00:00:00Z'}
description: This investigation documents the Sensor model, its queryset filters and manager proxies, and latest-log-per-sensor querying, finding no code changes or follow-ups were needed while noting that later work converted relations to foreign keys, denormalized readings, and replaced the original current() subquery with PostgreSQL DISTINCT ON.
type: investigation
status: stable
resolution: reference
session_id: ses_0962f4978ffe74aY6KpTYHBzEk
services: [sensors]
branch: master
tickets: []
tags: [models, queryset, manager]
related: [2026-07-16-fix-type-errors-ci-flow.md, 2026-09-24-sensor-fks-and-denormalized-readings.md]
---

# Sensor Model QuerySet and Manager Investigation

## TL;DR

Investigated `Sensor` model, `SensorQuerySet`, and `SensorManager` in `odin/apps/sensors/models.py`. Found four QuerySet filter methods (`active`, `visible`, `ds18b20`, `esp8266`), a custom `SensorManager` proxying `active()` and `visible()` at the manager level, and a `SensorLogManager` with a `current()` method for latest-log-per-sensor queries.

> **Note 2026-09-25 (Consistency Agent):** the model shape described below has since changed. The
> `linked_sensor_id`/`relay_id` string columns are now FKs (`Sensor.linked_sensor`, `Sensor.relay`),
> the `latest_log`/`temp`/`humidity` properties were replaced by denormalized `temp`/`humidity`
> fields plus an `is_alive` derived from `updated_at`, and `SensorLog.sensor_id` is now an FK to
> `Sensor`. See [Sensor relation FKs and denormalized readings](/pages/2026-09-24-sensor-fks-and-denormalized-readings.md). `SensorQuerySet`,
> `SensorManager`, and `SensorLogManager` are otherwise unchanged, except that
> `SensorLogManager.current()` now uses `.distinct("sensor")` (PostgreSQL `DISTINCT ON`) at
> `odin/apps/sensors/models.py:130-131` rather than the subquery described under `SensorLogManager`
> below (verified 2026-09-29).
>
> **Note 2026-12-11 (Consistency Agent):** "`SensorLog.sensor_id` is now an FK" above is
> shorthand — the FK attribute is `sensor`, pointing at the `Sensor` PK; `sensor_id` survives
> only as the string in the ingest API contract (unknown IDs are stored with `sensor=None`).
> Body line refs have also drifted: `SensorType` is at `models.py:17-19`, `SensorQuerySet` at
> `:22-33`, `SensorManager` at `:36-44`, and `SensorLogManager.current()` at `:127-129`.


---

## SensorType

**File:** `odin/apps/sensors/models.py:20-22`

```python
class SensorType(models.TextChoices):
    DS18B20 = "DS18B20", "DS18B20"
    ESP8266 = "ESP8266", "ESP8266"
```

## SensorQuerySet

**File:** `odin/apps/sensors/models.py:25-36`

```python
class SensorQuerySet(query.QuerySet):
    def active(self):
        return self.filter(is_active=True)

    def visible(self):
        return self.filter(is_visible=True)

    def ds18b20(self):
        return self.filter(type=SensorType.DS18B20)

    def esp8266(self):
        return self.filter(type=SensorType.ESP8266)
```

## SensorManager

**File:** `odin/apps/sensors/models.py:39-47`

```python
class SensorManager(models.Manager):
    def get_queryset(self):
        return SensorQuerySet(self.model, using=self._db)

    def active(self):
        return self.get_queryset().active()

    def visible(self):
        return self.get_queryset().visible()
```

`active()` and `visible()` are callable directly on the manager; `ds18b20()` and `esp8266()` require chaining through `Sensor.objects.all().ds18b20()`.

## Sensor Model

**File:** `odin/apps/sensors/models.py:50`

Fields: `sensor_id` (db_index), `linked_sensor_id`, `relay_id`, `name`, `type` (DS18B20/ESP8266 via `SensorType`), `is_active`, `is_visible`, `order`, `context` (JSONField), `temp_offset`, `humidity_offset`, `created_at`, `updated_at`. Manager: `objects = SensorManager()`. Properties: `latest_log`, `is_alive`, `linked_sensor`, `relay`, `temp`, `target_temp`, `temp_hysteresis`, `humidity`.

## SensorLogManager

**File:** `odin/apps/sensors/models.py:139-147`

Custom manager on `SensorLog` with a `current()` method returning the latest log per active sensor via a subquery.

---

## Follow-ups

- None

## References

- Related: [Fix type errors and verify CI flow](/pages/2026-07-16-fix-type-errors-ci-flow.md)

- **File:** `odin/apps/sensors/models.py`
