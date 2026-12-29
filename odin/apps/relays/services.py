import copy
import logging
import re
from collections import defaultdict
from collections.abc import Iterable
from datetime import datetime, timedelta
from decimal import Decimal
from enum import Enum, auto
from typing import TYPE_CHECKING, Any

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from odin.apps.core.redis_bus import RedisBus
from odin.apps.relays.models import Relay, RelayLog, RelayMode, RelayState, RelayType
from odin.apps.sensors.services import round_to_5_minutes
from odin.apps.weather.services import apparent_temp, get_latest_weather


if TYPE_CHECKING:
    from django.contrib.auth.models import User


MAX_SCHEDULE_PERIODS = 5

BREAKDOWN_INTERVAL = timedelta(minutes=5)
BREAKDOWN_DEFAULT_WINDOW = timedelta(hours=24)

TIME_PATTERN = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
TIME_ERROR = "Time must be in HH:MM format"

logger = logging.getLogger(__name__)


def _time_to_minutes(value: str) -> int:
    hours, minutes = value.split(":")
    return int(hours) * 60 + int(minutes)


def _time_ranges(start: str, end: str) -> list[tuple[int, int]]:
    """Split a period into one or two half-open minute ranges, handling overnight spans."""
    start_minutes = _time_to_minutes(start)
    end_minutes = _time_to_minutes(end)

    if start_minutes < end_minutes:
        return [(start_minutes, end_minutes)]
    if start_minutes > end_minutes:
        return [(start_minutes, 24 * 60), (0, end_minutes)]
    return []


def validate_schedule_periods(periods: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Reject schedules the relay logic cannot resolve, shared by the API and the admin.

    Equal start and end times, overlapping periods and more than `MAX_SCHEDULE_PERIODS` periods are
    rejected: the relay applies the first matching period, so the remaining ones would be stored but
    silently ignored.
    """
    if len(periods) > MAX_SCHEDULE_PERIODS:
        raise ValidationError(f"At most {MAX_SCHEDULE_PERIODS} periods are allowed")

    for period in periods:
        start_time = period.get("start_time")
        end_time = period.get("end_time")
        if start_time is None or end_time is None:
            raise ValidationError("Schedule period requires start_time and end_time")
        if not (TIME_PATTERN.match(str(start_time)) and TIME_PATTERN.match(str(end_time))):
            raise ValidationError(TIME_ERROR)
        if start_time == end_time:
            raise ValidationError("Schedule period start and end times must differ")

    ranges = [range_ for period in periods for range_ in _time_ranges(period["start_time"], period["end_time"])]
    for index, (start_a, end_a) in enumerate(ranges):
        for start_b, end_b in ranges[index + 1 :]:
            if start_a < end_b and start_b < end_a:
                raise ValidationError("Schedule periods must not overlap")

    return periods


class WeatherMode(Enum):
    """Outside weather classification driving the relay rules.

    Kept apart from `RelayMode` so "no usable weather" stays distinct from the `-8 … 10 °C` default
    band: they only share the `ANTIFREEZE` label, and only where a mode is reported.
    """

    NONE = auto()
    ANTIFREEZE = auto()
    DEFAULT = auto()
    MIDSEASON = auto()
    SUMMER = auto()


class RelayLogService:
    """Audit trail for relay state, mode, force_state and context changes."""

    TRACKED_FIELDS = ("state", "mode", "force_state", "context")

    def __init__(self, relay: Relay, user: User | None = None):
        self.relay = relay
        self.user = user

    @classmethod
    def snapshot(cls, relay: Relay) -> dict[str, Any]:
        """Capture the tracked fields before a mutation."""
        return {
            field: copy.deepcopy(getattr(relay, field)) if field == "context" else getattr(relay, field)
            for field in cls.TRACKED_FIELDS
        }

    def log_change(self, before: dict[str, Any]) -> RelayLog | None:
        """Create a RelayLog row when any tracked field differs from the snapshot.

        Args:
            before: snapshot of the relay taken before the change.

        Returns:
            The created RelayLog, or None when nothing changed.
        """
        after = self.snapshot(self.relay)
        if all(before.get(field) == after[field] for field in self.TRACKED_FIELDS):
            return None

        return RelayLog.objects.create(
            relay=self.relay,
            old_state=before.get("state"),
            new_state=after["state"],
            old_mode=before.get("mode"),
            new_mode=after["mode"],
            old_force_state=before.get("force_state"),
            new_force_state=after["force_state"],
            old_context=before.get("context") or {},
            new_context=after["context"] or {},
            updated_by=self.user,
        )


def get_relay_breakdown(
    relays: Iterable[Relay],
    start: datetime | None = None,
    end: datetime | None = None,
) -> dict[str, Any]:
    """Build a 5-minute state/mode schedule for each relay over the window.

    Buckets are forward-filled from `RelayLog` rows: a bucket carries the last logged `new_state`
    and `new_mode` before the bucket ends, seeded by the newest row before the window, and stays
    `None` until the first known value. Buckets without a log therefore repeat the previous value
    instead of leaving holes, so the same payload can drive a chart later.

    Args:
        relays: relays to build the breakdown for; ordering is preserved.
        start: window start, floored to the 5-minute grid; defaults to a full 24 hours of buckets
            ending with the bucket that holds `end`.
        end: window end; defaults to now.

    Returns:
        Bucket timestamps plus one aligned `states`/`modes` series per relay.
    """
    relays = list(relays)
    end_dt = end or timezone.now()
    if start is None:
        # The bucket holding `end` stays the newest slot, so the default window spans exactly
        # BREAKDOWN_DEFAULT_WINDOW instead of that span plus the partial tail bucket.
        grid_end = round_to_5_minutes(end_dt) + BREAKDOWN_INTERVAL
        start_dt = round_to_5_minutes(grid_end - BREAKDOWN_DEFAULT_WINDOW)
    else:
        grid_end = end_dt
        start_dt = round_to_5_minutes(start)

    timestamps: list[datetime] = []
    cursor = start_dt
    while cursor < grid_end:
        timestamps.append(cursor)
        cursor += BREAKDOWN_INTERVAL

    seed_logs = (
        RelayLog.objects.filter(relay__in=relays, created_at__lt=start_dt)
        .order_by("relay_id", "-created_at")
        .distinct("relay_id")
        .values("relay_id", "new_state", "new_mode")
    )
    seeds = {log["relay_id"]: (log["new_state"], log["new_mode"]) for log in seed_logs}

    window_logs = (
        RelayLog.objects.filter(relay__in=relays, created_at__gte=start_dt, created_at__lte=end_dt)
        .order_by("created_at")
        .values("relay_id", "created_at", "new_state", "new_mode")
    )
    logs: dict[int, list[tuple[datetime, str | None, str | None]]] = defaultdict(list)
    for log in window_logs:
        logs[log["relay_id"]].append((log["created_at"], log["new_state"], log["new_mode"]))

    series: list[dict[str, Any]] = []
    for relay in relays:
        seed_state, seed_mode = seeds.get(relay.pk, (None, None))
        state: str | None = seed_state
        mode: str | None = seed_mode
        pending = logs.get(relay.pk, [])
        states: list[str | None] = []
        modes: list[str | None] = []
        for bucket_start in timestamps:
            bucket_end = bucket_start + BREAKDOWN_INTERVAL
            while pending and pending[0][0] < bucket_end:
                _, state, mode = pending.pop(0)
            states.append(state)
            modes.append(mode)

        series.append(
            {
                "relay_id": relay.relay_id,
                "name": relay.name,
                "type": relay.type,
                "states": states,
                "modes": modes,
            }
        )

    return {
        "start": start_dt.isoformat(),
        "end": end_dt.isoformat(),
        "interval": int(BREAKDOWN_INTERVAL.total_seconds()),
        "timestamps": [timestamp.isoformat() for timestamp in timestamps],
        "relays": series,
    }


class RelayTargetStateService:
    ANTIFREEZE_TEMP = Decimal("-8")
    MIDSEASON_TEMP_MIN = Decimal("10")
    SUMMER_TEMP_MIN = Decimal("17")
    MIDSEASON_EXTENDED_TEMP_MAX = Decimal("20")

    def __init__(self, relay: Relay):
        self.relay = relay
        self.weather = get_latest_weather()
        self.now = timezone.localtime()

    def is_cycle_window(self) -> bool:
        """Whether the relay must be forced into its open circuit position for the current cycle slot.

        A half-open [H:00, H:20) on even local hours, anchored at local midnight. Unlike midseason
        there is no night guard: the cycle runs around the clock.
        """
        return self.now.hour % 2 == 0 and self.now.minute < 20

    def get_current_period(self, schedule: dict) -> dict | None:
        """Return the period covering the current local time, or None.

        Periods are half-open `[start_time, end_time)` and may span midnight. Malformed entries are
        skipped rather than raised: `context` is a free-form JSON column that can be edited by hand.
        """
        if not isinstance(schedule, dict) or not isinstance(periods := schedule.get("periods"), list):
            return None

        current_time = timezone.localtime().time()
        for period in periods:
            if not isinstance(period, dict):
                continue
            try:
                start_time = timezone.datetime.strptime(period["start_time"], "%H:%M").time()
                end_time = timezone.datetime.strptime(period["end_time"], "%H:%M").time()
            except KeyError, TypeError, ValueError:
                continue

            if start_time <= end_time and start_time <= current_time < end_time:
                return period
            elif end_time < start_time and (current_time >= start_time or current_time < end_time):
                return period

        return None

    def get_context(self) -> dict:
        """Return the relay context as a dict.

        `context` is a free-form JSON column, so a hand-edited value may be a list, a string or
        null; those are treated as empty instead of raising on `.get()`.
        """
        return self.relay.context if isinstance(self.relay.context, dict) else {}

    def get_current_period_from_schedule(self) -> dict | None:
        return self.get_current_period(self.get_context().get("schedule", {}))

    def get_current_override_period(self) -> dict | None:
        """Return the override period covering now, or None.

        Periods without an `ON`/`OFF` `target_state` are dropped before the lookup, so a later
        overlapping valid period still applies instead of the override being silently ignored.
        """
        schedule = self.get_context().get("override_schedule", {})
        if isinstance(schedule, dict) and isinstance(periods := schedule.get("periods"), list):
            schedule = {
                "periods": [
                    period
                    for period in periods
                    if isinstance(period, dict) and period.get("target_state") in RelayState.active_values()
                ]
            }
        return self.get_current_period(schedule)

    def get_weather_mode(self) -> WeatherMode:
        """Classify the current weather into the mode that drives the relay rules.

        Missing weather and the whole `-8 … 10 °C` gap are different things: only the former is
        `WeatherBand.NONE`, which is what the antifreeze fail-safe keys off. Antifreeze and the
        lower midseason edge stay on the raw temperature, so the fail-safe heat answer never depends
        on fetched humidity/wind. Above `SUMMER_TEMP_MIN` the Steadman apparent temperature extends
        midseason up to `MIDSEASON_EXTENDED_TEMP_MAX`, so a windy warm day keeps cycling radiators.
        """
        if not self.weather or (outside_temp := self.weather.temp) is None:
            return WeatherMode.NONE

        if outside_temp < self.ANTIFREEZE_TEMP:
            return WeatherMode.ANTIFREEZE

        if outside_temp < self.MIDSEASON_TEMP_MIN:
            return WeatherMode.DEFAULT

        if outside_temp < self.SUMMER_TEMP_MIN:
            return WeatherMode.MIDSEASON

        feels_like = apparent_temp(outside_temp, self.weather.humidity, self.weather.wind_speed)
        extended_midseason = (
            outside_temp < self.MIDSEASON_EXTENDED_TEMP_MAX
            and feels_like is not None
            and feels_like < self.SUMMER_TEMP_MIN
        )
        return WeatherMode.MIDSEASON if extended_midseason else WeatherMode.SUMMER

    def get_manual_target_state(self) -> tuple[RelayState, RelayMode] | None:
        """Return the operator-requested state: `force_state`, else the active override period.

        Pumps and servos call this after the antifreeze fail-safe, so a manual stop never wins over
        the freeze protection. The state is applied verbatim, in the same physical vocabulary as the
        reported `state`: for a servo `ON` means the circuit is closed, nothing is flipped at
        compute time.

        Returns:
            The forced or overridden state and its mode, or None when neither applies.
        """
        if (force_state := self.relay.force_state) in RelayState.active_values():
            return RelayState(force_state), RelayMode.FORCED

        if period := self.get_current_override_period():
            if (override_state := period.get("target_state")) in RelayState.active_values():
                return RelayState(override_state), RelayMode.OVERRIDE

        return None

    def get_pump_target_state(self, weather_mode: WeatherMode) -> tuple[RelayState, RelayMode]:
        # Missing weather and real antifreeze both call for heat, and outrank any manual input
        if weather_mode in (WeatherMode.NONE, WeatherMode.ANTIFREEZE):
            return RelayState.ON, RelayMode.ANTIFREEZE

        # Forced state and override schedule outrank the weather rules below
        if manual := self.get_manual_target_state():
            return manual

        # Do not activate pumps at Summer
        if weather_mode == WeatherMode.SUMMER:
            return RelayState.OFF, RelayMode.SUMMER

        # Midseason mode, should work for 20 minutes every 2nd hour, but not at night
        if weather_mode == WeatherMode.MIDSEASON:
            if self.now.hour >= 6 and self.is_cycle_window():
                return RelayState.ON, RelayMode.MIDSEASON
            return RelayState.OFF, RelayMode.MIDSEASON

        # Schedule branch, forced open circuit for 20 minutes every 2 hours
        if self.is_cycle_window():
            return RelayState.ON, RelayMode.CYCLE

        # Default target state from schedule
        if period := self.get_current_period_from_schedule():
            if (target_state := period.get("target_state")) in RelayState.active_values():
                return RelayState(target_state), RelayMode.BASIC

        return RelayState.ON, RelayMode.BASIC

    def get_servo_target_state(self, weather_mode: WeatherMode) -> tuple[RelayState, RelayMode]:
        # Open circuit if the linked sensor is missing, stale or has no reading
        sensor = self.relay.sensor
        if not sensor or not sensor.is_alive or sensor.temp is None:
            return RelayState.OFF, RelayMode.UNKNOWN

        # Missing weather and real antifreeze both call for heat, and outrank any manual input
        if weather_mode in (WeatherMode.NONE, WeatherMode.ANTIFREEZE):
            return RelayState.OFF, RelayMode.ANTIFREEZE

        # A servo must not close while its pump is off, not even for a forced or overridden close
        if related_relay := self.relay.related_relay:
            if related_relay.is_pump and not related_relay.is_on:
                return RelayState.OFF, RelayMode.IGNORED

        # Forced state and override schedule outrank the weather rules below
        if manual := self.get_manual_target_state():
            return manual

        # Do not close servos at Summer or at Midseason
        if weather_mode == WeatherMode.SUMMER:
            return RelayState.OFF, RelayMode.SUMMER

        if weather_mode == WeatherMode.MIDSEASON:
            return RelayState.OFF, RelayMode.MIDSEASON

        # Schedule branch, forced open circuit for 20 minutes every 2 hours
        if self.is_cycle_window():
            return RelayState.OFF, RelayMode.CYCLE

        # Get target temp from schedule
        target_temp = sensor.target_temp
        if period := self.get_current_period_from_schedule():
            if period.get("target_temp") is not None:
                target_temp = Decimal(str(period["target_temp"]))

        # No target temperature configured, nothing to regulate against
        if target_temp is None or sensor.temp_hysteresis is None:
            return RelayState.OFF, RelayMode.UNKNOWN

        if sensor.temp < target_temp - sensor.temp_hysteresis:
            return RelayState.OFF, RelayMode.BASIC

        if sensor.temp > target_temp + sensor.temp_hysteresis:
            return RelayState.ON, RelayMode.BASIC

        held_state = RelayState.ON if self.relay.state == RelayState.ON else RelayState.OFF
        return held_state, RelayMode.BASIC

    def get_valve_target_state(self) -> tuple[RelayState, RelayMode]:
        """Valves are driven locally: weather is irrelevant, only explicit input applies."""
        if manual := self.get_manual_target_state():
            return manual

        return RelayState.UNKNOWN, RelayMode.UNKNOWN

    def get_target_state(self) -> tuple[RelayState, RelayMode]:
        # Valves never read weather, so an unusable weather row must not break their rules
        if self.relay.type == RelayType.VALVE:
            return self.get_valve_target_state()

        weather_mode = self.get_weather_mode()
        match self.relay.type:
            case RelayType.PUMP:
                return self.get_pump_target_state(weather_mode=weather_mode)
            case RelayType.SERVO:
                return self.get_servo_target_state(weather_mode=weather_mode)
            case _:
                return self.get_valve_target_state()


def _publish_relay_control(relay: Relay, state: RelayState, mode: RelayMode | None) -> None:
    """Publish a relay control message and clear the persisted pending marker on success."""
    if RedisBus.publish_relay_control(relay_id=relay.relay_id, state=state, mode=mode):
        if relay.pending_control:
            relay.pending_control = False
            relay.save(update_fields=["pending_control", "updated_at"])
    else:
        logger.error(f"Failed to publish relay control message to Redis for relay {relay.relay_id}")


def update_relay_states(relays: Iterable[Relay] | None = None) -> list[RelayLog]:
    """Recompute and persist each relay's target state and mode, logging every transition.

    The target state depends on the clock, weather and schedules, so without reconciliation the
    stored state/mode and the breakdown only move when an external update arrives. Coruscant only
    reports physical state changes, which leaves `CYCLE` persisted past the end of its 20-minute
    window whenever the relay stays in the same state (or an echo is lost).

    Args:
        relays: relays to reconcile; defaults to every active relay ordered pumps first.

    Returns:
        The `RelayLog` rows created for transitions.
    """
    if relays is None:
        relays = Relay.objects.active().order_by("type", "relay_id")

    logs: list[RelayLog] = []
    for relay in relays:
        relay_pk = relay.pk
        relay_id = relay.relay_id
        try:
            with transaction.atomic():
                locked = Relay.objects.select_for_update().filter(pk=relay_pk).first()
                if locked is None:
                    continue

                state, mode = RelayTargetStateService(locked).get_target_state()
                if (
                    state == RelayState.UNKNOWN
                    and mode == RelayMode.UNKNOWN
                    and locked.state in RelayState.active_values()
                ):
                    state = locked.state
                    mode = locked.mode

                previous_state, previous_mode = locked.state, locked.mode
                changed = previous_state != state or previous_mode != mode
                should_publish = state in RelayState.active_values()
                pending_after = should_publish and (changed or locked.pending_control)
                pending_changed = locked.pending_control != pending_after

                if changed:
                    before = RelayLogService.snapshot(locked)
                    locked.state = state
                    locked.mode = mode
                    locked.pending_control = pending_after
                    locked.save(update_fields=["state", "mode", "pending_control", "updated_at"])
                    if log := RelayLogService(locked).log_change(before):
                        logs.append(log)
                elif pending_changed:
                    locked.pending_control = pending_after
                    locked.save(update_fields=["pending_control", "updated_at"])

            if pending_after:
                _publish_relay_control(locked, state, mode)
        except Exception:
            logger.exception(f"Failed to update relay {relay_id}")

    return logs
