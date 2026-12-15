import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from itertools import pairwise
from unittest.mock import patch

import pytest

from django.core.cache import cache
from django.utils import timezone
from rest_framework import status
from rest_framework.reverse import reverse
from rest_framework.test import APIClient

from odin.apps.relays.models import RelayLog, RelayMode, RelayState, RelayType
from odin.tests.factories import RelayFactory, SensorFactory, SensorLogFactory


NOW = datetime(2025, 1, 6, 10, 32, 17, tzinfo=UTC)

_BUCKET_KEYS = ("buckets", "timestamps", "starts", "slots")
_RELAY_KEYS = ("relays", "series", "breakdown", "items")
_STATE_KEYS = ("states", "state", "values", "data")
_MODE_KEYS = ("modes", "mode", "reasons")


@pytest.fixture
def fixed_now(monkeypatch):
    monkeypatch.setattr(timezone, "now", lambda: NOW)
    return NOW


def _buckets(payload) -> list:
    for key in _BUCKET_KEYS:
        value = payload.get(key)
        if isinstance(value, list):
            return value
    raise AssertionError(f"No bucket grid found in payload keys {sorted(payload)}")


def _relay_entries(payload) -> list:
    for key in _RELAY_KEYS:
        value = payload.get(key)
        if isinstance(value, list):
            return value
    raise AssertionError(f"No relay entries found in payload keys {sorted(payload)}")


def _state_series(entry) -> list:
    for key in _STATE_KEYS:
        value = entry.get(key)
        if isinstance(value, list):
            return value
    raise AssertionError(f"No state series found in relay entry keys {sorted(entry)}")


def _mode_series(entry) -> list:
    for key in _MODE_KEYS:
        value = entry.get(key)
        if isinstance(value, list):
            return value
    raise AssertionError(f"No mode series found in relay entry keys {sorted(entry)}")


def _entry(payload, relay_id: str) -> dict:
    matches = [entry for entry in _relay_entries(payload) if entry.get("relay_id") == relay_id]
    assert len(matches) == 1, f"expected one entry for {relay_id}, got {len(matches)}"
    return matches[0]


def _timestamp(value) -> datetime:
    if isinstance(value, datetime):
        return value
    assert isinstance(value, str), f"bucket start is not a timestamp: {value!r}"
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _floor_bucket(value: datetime) -> datetime:
    return value.replace(minute=(value.minute // 5) * 5, second=0, microsecond=0)


def _bucket_index(payload, moment: datetime) -> int:
    target = _floor_bucket(moment)
    starts = [_timestamp(bucket) for bucket in _buckets(payload)]
    for index, start in enumerate(starts):
        if start == target:
            return index
    raise AssertionError(f"Bucket {target.isoformat()} is missing from the grid")


def _state_at(payload, entry, moment: datetime):
    states = _state_series(entry)
    assert len(states) == len(_buckets(payload))
    return states[_bucket_index(payload, moment)]


def _mode_at(payload, entry, moment: datetime):
    modes = _mode_series(entry)
    assert len(modes) == len(_buckets(payload))
    return modes[_bucket_index(payload, moment)]


def _create_log(
    relay,
    at: datetime,
    *,
    new_state,
    new_mode=None,
    old_state=None,
    old_mode=None,
) -> RelayLog:
    log = RelayLog.objects.create(
        relay=relay,
        old_state=old_state,
        new_state=new_state,
        old_mode=old_mode,
        new_mode=new_mode,
    )
    RelayLog.objects.filter(pk=log.pk).update(created_at=at)
    log.refresh_from_db()
    return log


def _create_logs_bulk(relay, entries: list[tuple[datetime, str]]) -> None:
    logs = [RelayLog(relay=relay, new_state=state) for _at, state in entries]
    created = RelayLog.objects.bulk_create(logs, batch_size=500)
    for log, (at, _state) in zip(created, entries, strict=True):
        log.created_at = at
    RelayLog.objects.bulk_update(created, ["created_at"], batch_size=500)


@pytest.mark.django_db
class TestRelayBreakdownAPI:
    def setup_method(self):
        self.client = APIClient()
        self.url = reverse("api:v1:relays:breakdown")

    def test_breakdown__route_is_reachable_and_not_shadowed_by_detail(self):
        relay = RelayFactory(type=RelayType.PUMP)

        response = self.client.get(self.url, format="json")

        assert response.status_code == status.HTTP_200_OK
        assert relay.relay_id in [entry["relay_id"] for entry in _relay_entries(response.data)]

    @pytest.mark.parametrize("method", ["post", "put", "patch", "delete"])
    def test_breakdown__only_get_is_allowed(self, method):
        relay = RelayFactory(
            type=RelayType.PUMP,
            state=RelayState.OFF,
            mode=RelayMode.BASIC,
            force_state=None,
        )

        response = getattr(self.client, method)(self.url, format="json")

        assert response.status_code == status.HTTP_405_METHOD_NOT_ALLOWED
        assert RelayLog.objects.count() == 0
        relay.refresh_from_db()
        assert relay.state == RelayState.OFF
        assert relay.mode == RelayMode.BASIC
        assert relay.force_state is None

    def test_breakdown__anonymous_client_can_read(self):
        relay = RelayFactory(type=RelayType.PUMP)
        client = APIClient()

        response = client.get(self.url, format="json")

        assert response.status_code == status.HTTP_200_OK
        assert len(_buckets(response.data)) == 288
        assert _entry(response.data, relay.relay_id)["type"] == RelayType.PUMP

    def test_breakdown__grid_is_dense_five_minute_last_24_hours(self, fixed_now):
        relay = RelayFactory(type=RelayType.PUMP)
        _create_log(relay, NOW - timedelta(hours=3), new_state=RelayState.ON)
        _create_log(relay, NOW - timedelta(hours=1), new_state=RelayState.OFF)

        response = self.client.get(self.url, format="json")

        assert response.status_code == status.HTTP_200_OK
        assert not (isinstance(response.data, dict) and {"count", "results"} <= set(response.data))
        buckets = _buckets(response.data)
        assert len(buckets) == 288

        starts = [_timestamp(bucket) for bucket in buckets]
        for start in starts:
            assert start.minute % 5 == 0
            assert start.second == 0
            assert start.microsecond == 0
        for previous, current in pairwise(starts):
            assert current - previous == timedelta(minutes=5)
            assert current > previous
        assert starts[-1] <= fixed_now
        assert fixed_now - starts[-1] < timedelta(minutes=5)

    def test_breakdown__entries_carry_identity_and_type(self):
        pump = RelayFactory(relay_id="pump-1", name="Pump One", type=RelayType.PUMP)
        servo = RelayFactory(relay_id="servo-1", name="Servo One", type=RelayType.SERVO)
        valve = RelayFactory(relay_id="valve-1", name="Valve One", type=RelayType.VALVE)

        response = self.client.get(self.url, format="json")

        assert response.status_code == status.HTTP_200_OK
        entries = _relay_entries(response.data)
        assert len(entries) == 3
        for relay in (pump, servo, valve):
            entry = _entry(response.data, relay.relay_id)
            assert entry["name"] == relay.name
            assert entry["type"] == relay.type

    def test_breakdown__relay_type_outside_relay_type_is_echoed(self):
        relay = RelayFactory()

        response = self.client.get(self.url, format="json")

        assert response.status_code == status.HTTP_200_OK
        assert _entry(response.data, relay.relay_id)["type"] == relay.type

    def test_breakdown__inactive_relays_are_excluded(self):
        active = RelayFactory(type=RelayType.PUMP, is_active=True)
        inactive = RelayFactory(type=RelayType.PUMP, is_active=False)
        _create_log(active, NOW - timedelta(hours=2), new_state=RelayState.ON)
        _create_log(inactive, NOW - timedelta(hours=2), new_state=RelayState.OFF)

        response = self.client.get(self.url, format="json")

        assert response.status_code == status.HTTP_200_OK
        entries = _relay_entries(response.data)
        assert [entry["relay_id"] for entry in entries] == [active.relay_id]

    def test_breakdown__bucket_reports_newest_log_state(self, fixed_now):
        relay = RelayFactory(type=RelayType.PUMP)
        _create_log(
            relay,
            NOW - timedelta(hours=3),
            old_state=RelayState.OFF,
            new_state=RelayState.ON,
        )
        _create_log(
            relay,
            NOW - timedelta(hours=2),
            old_state=RelayState.ON,
            new_state=RelayState.OFF,
        )

        response = self.client.get(self.url, format="json")

        assert response.status_code == status.HTTP_200_OK
        entry = _entry(response.data, relay.relay_id)
        assert _state_at(response.data, entry, NOW - timedelta(hours=3)) == RelayState.ON
        assert _state_at(response.data, entry, NOW - timedelta(hours=2)) == RelayState.OFF
        states = _state_series(entry)
        last_switch = _bucket_index(response.data, NOW - timedelta(hours=2))
        assert all(state == RelayState.OFF for state in states[last_switch:])

    def test_breakdown__last_log_inside_one_bucket_wins(self, fixed_now):
        relay = RelayFactory(type=RelayType.PUMP)
        _create_log(relay, NOW - timedelta(minutes=70), new_state=RelayState.ON)
        _create_log(relay, NOW - timedelta(minutes=65), new_state=RelayState.ON)
        _create_log(relay, NOW - timedelta(minutes=63), new_state=RelayState.OFF)

        response = self.client.get(self.url, format="json")

        assert response.status_code == status.HTTP_200_OK
        entry = _entry(response.data, relay.relay_id)
        assert _state_at(response.data, entry, NOW - timedelta(minutes=70)) == RelayState.ON
        assert _state_at(response.data, entry, NOW - timedelta(minutes=63)) == RelayState.OFF

    def test_breakdown__aggregation_follows_created_at_not_pk_order(self, fixed_now):
        relay = RelayFactory(type=RelayType.PUMP)
        later = _create_log(relay, NOW - timedelta(hours=1), new_state=RelayState.OFF)
        earlier = _create_log(relay, NOW - timedelta(hours=2), new_state=RelayState.ON)
        assert later.pk < earlier.pk

        response = self.client.get(self.url, format="json")

        assert response.status_code == status.HTTP_200_OK
        entry = _entry(response.data, relay.relay_id)
        assert _state_at(response.data, entry, NOW - timedelta(hours=2)) == RelayState.ON
        assert _state_at(response.data, entry, NOW - timedelta(hours=1)) == RelayState.OFF

    def test_breakdown__gap_carries_previous_value_forward(self, fixed_now):
        relay = RelayFactory(type=RelayType.PUMP)
        _create_log(relay, NOW - timedelta(hours=20), new_state=RelayState.ON)

        response = self.client.get(self.url, format="json")

        assert response.status_code == status.HTTP_200_OK
        entry = _entry(response.data, relay.relay_id)
        states = _state_series(entry)
        assert len(states) == 288
        start = _bucket_index(response.data, NOW - timedelta(hours=20))
        assert all(state == RelayState.ON for state in states[start:])
        assert all(state is not None for state in states[start:])

    def test_breakdown__carry_forward_seed_comes_from_log_before_window(self, fixed_now):
        relay = RelayFactory(type=RelayType.PUMP)
        _create_log(relay, NOW - timedelta(hours=30), new_state=RelayState.OFF)

        response = self.client.get(self.url, format="json")

        assert response.status_code == status.HTTP_200_OK
        entry = _entry(response.data, relay.relay_id)
        states = _state_series(entry)
        assert len(states) == 288
        assert states[0] == RelayState.OFF
        assert all(state == RelayState.OFF for state in states)

    def test_breakdown__relay_without_logs_has_full_grid_and_no_invented_state(self, fixed_now):
        relay = RelayFactory(type=RelayType.PUMP, state=None)
        sensor = SensorFactory(relay=relay)
        SensorLogFactory(sensor=sensor, temp=Decimal("23.0"), created_at=NOW)
        SensorLogFactory(sensor=sensor, temp=Decimal("24.0"), created_at=NOW - timedelta(hours=1))

        response = self.client.get(self.url, format="json")

        assert response.status_code == status.HTTP_200_OK
        entry = _entry(response.data, relay.relay_id)
        states = _state_series(entry)
        assert len(states) == 288
        assert all(state in (None, RelayState.UNKNOWN) for state in states)
        assert all(state not in (RelayState.ON, RelayState.OFF) for state in states)

    def test_breakdown__non_on_off_states_are_preserved(self, fixed_now):
        unknown_relay = RelayFactory(type=RelayType.PUMP)
        _create_log(unknown_relay, NOW - timedelta(hours=4), new_state=RelayState.UNKNOWN)
        null_relay = RelayFactory(type=RelayType.VALVE)
        _create_log(null_relay, NOW - timedelta(hours=2), new_state=None)

        response = self.client.get(self.url, format="json")

        assert response.status_code == status.HTTP_200_OK

        unknown_entry = _entry(response.data, unknown_relay.relay_id)
        unknown_states = _state_series(unknown_entry)
        unknown_start = _bucket_index(response.data, NOW - timedelta(hours=4))
        assert all(state == RelayState.UNKNOWN for state in unknown_states[unknown_start:])
        assert all(state not in (RelayState.ON, RelayState.OFF) for state in unknown_states[unknown_start:])

        null_entry = _entry(response.data, null_relay.relay_id)
        null_states = _state_series(null_entry)
        null_start = _bucket_index(response.data, NOW - timedelta(hours=2))
        assert all(state is None for state in null_states[null_start:])
        assert all(state not in (RelayState.ON, RelayState.OFF) for state in null_states[null_start:])

    def test_breakdown__relay_id_filter_isolates_a_single_relay(self, fixed_now):
        relay_a = RelayFactory(relay_id="relay-a-filter", type=RelayType.PUMP)
        relay_b = RelayFactory(relay_id="relay-b-filter", type=RelayType.PUMP)
        _create_log(relay_a, NOW - timedelta(hours=2), new_state=RelayState.ON)
        _create_log(relay_b, NOW - timedelta(hours=2), new_state=RelayState.OFF)

        response = self.client.get(self.url, {"relay_id": relay_a.relay_id}, format="json")

        assert response.status_code == status.HTTP_200_OK
        entries = _relay_entries(response.data)
        assert len(entries) == 1
        assert entries[0]["relay_id"] == relay_a.relay_id
        assert _state_at(response.data, entries[0], NOW - timedelta(hours=2)) == RelayState.ON
        states = _state_series(entries[0])
        start = _bucket_index(response.data, NOW - timedelta(hours=2))
        assert all(state == RelayState.ON for state in states[start:])
        assert RelayState.OFF not in states[start:]
        assert relay_b.relay_id not in json.dumps(response.data)

    def test_breakdown__unknown_or_inactive_relay_id_never_leaks_data(self, fixed_now):
        active = RelayFactory(relay_id="active-relay", type=RelayType.PUMP)
        inactive = RelayFactory(relay_id="inactive-relay", type=RelayType.PUMP, is_active=False)
        _create_log(active, NOW - timedelta(hours=2), new_state=RelayState.ON)
        _create_log(inactive, NOW - timedelta(hours=2), new_state=RelayState.OFF)

        for relay_id in ("does-not-exist", inactive.relay_id):
            response = self.client.get(self.url, {"relay_id": relay_id}, format="json")
            assert response.status_code in (status.HTTP_404_NOT_FOUND, status.HTTP_200_OK)
            if response.status_code == status.HTTP_200_OK:
                assert _relay_entries(response.data) == []
            assert active.relay_id not in json.dumps(response.data)

    def test_breakdown__blank_relay_id_does_not_break_request(self):
        active = RelayFactory(relay_id="active-relay", type=RelayType.PUMP)
        RelayFactory(relay_id="inactive-relay", type=RelayType.PUMP, is_active=False)

        response = self.client.get(self.url, {"relay_id": ""}, format="json")

        assert response.status_code in (status.HTTP_400_BAD_REQUEST, status.HTTP_200_OK)
        if response.status_code == status.HTTP_200_OK:
            assert [entry["relay_id"] for entry in _relay_entries(response.data)] == [active.relay_id]

    def test_breakdown__orphaned_logs_do_not_create_phantom_relay(self, fixed_now):
        deleted = RelayFactory(relay_id="deleted-relay", type=RelayType.PUMP)
        _create_log(deleted, NOW - timedelta(hours=2), new_state=RelayState.ON)
        deleted.delete()

        survivor = RelayFactory(relay_id="survivor-relay", type=RelayType.PUMP)
        _create_log(survivor, NOW - timedelta(hours=2), new_state=RelayState.OFF)

        response = self.client.get(self.url, format="json")

        assert response.status_code == status.HTTP_200_OK
        entries = _relay_entries(response.data)
        assert [entry["relay_id"] for entry in entries] == [survivor.relay_id]
        assert all(entry.get("relay_id") for entry in entries)
        assert "deleted-relay" not in json.dumps(response.data)

    def test_breakdown__log_volume_does_not_change_the_grid(self, fixed_now):
        relay = RelayFactory(type=RelayType.PUMP)
        entries = [
            (NOW - timedelta(minutes=minute), RelayState.OFF if minute == 0 else RelayState.ON)
            for minute in range(1440)
        ]
        _create_logs_bulk(relay, entries)

        response = self.client.get(self.url, format="json")

        assert response.status_code == status.HTTP_200_OK
        buckets = _buckets(response.data)
        assert len(buckets) == 288
        entry = _entry(response.data, relay.relay_id)
        assert _state_series(entry)[-1] == RelayState.OFF

    def test_breakdown__mode_series_exposes_reason_and_carries_forward(self, fixed_now):
        relay = RelayFactory(type=RelayType.PUMP)
        _create_log(
            relay,
            NOW - timedelta(hours=4),
            new_state=RelayState.ON,
            new_mode=RelayMode.FORCED,
        )
        _create_log(
            relay,
            NOW - timedelta(hours=2),
            new_state=RelayState.OFF,
            new_mode=RelayMode.CYCLE,
        )
        null_mode_relay = RelayFactory(type=RelayType.PUMP)
        _create_log(
            null_mode_relay,
            NOW - timedelta(hours=3),
            new_state=RelayState.ON,
            new_mode=None,
        )

        response = self.client.get(self.url, format="json")

        assert response.status_code == status.HTTP_200_OK
        entry = _entry(response.data, relay.relay_id)
        assert _state_at(response.data, entry, NOW - timedelta(hours=4)) == RelayState.ON
        assert _mode_at(response.data, entry, NOW - timedelta(hours=4)) == RelayMode.FORCED
        assert _state_at(response.data, entry, NOW - timedelta(hours=3)) == RelayState.ON
        assert _mode_at(response.data, entry, NOW - timedelta(hours=3)) == RelayMode.FORCED
        assert _state_at(response.data, entry, NOW - timedelta(hours=2)) == RelayState.OFF
        assert _mode_at(response.data, entry, NOW - timedelta(hours=2)) == RelayMode.CYCLE
        assert _state_at(response.data, entry, NOW - timedelta(hours=1)) == RelayState.OFF
        assert _mode_at(response.data, entry, NOW - timedelta(hours=1)) == RelayMode.CYCLE

        null_entry = _entry(response.data, null_mode_relay.relay_id)
        assert _state_at(response.data, null_entry, NOW - timedelta(hours=3)) == RelayState.ON
        assert _mode_at(response.data, null_entry, NOW - timedelta(hours=3)) is None
        assert _state_at(response.data, null_entry, NOW - timedelta(hours=2)) == RelayState.ON
        assert _mode_at(response.data, null_entry, NOW - timedelta(hours=2)) is None

    def test_breakdown__reading_writes_nothing(self, fixed_now):
        relay = RelayFactory(
            type=RelayType.PUMP,
            state=RelayState.ON,
            mode=RelayMode.FORCED,
            force_state=None,
        )
        _create_log(relay, NOW - timedelta(hours=2), new_state=RelayState.ON, new_mode=RelayMode.FORCED)
        relay.refresh_from_db()
        before = {
            "state": relay.state,
            "mode": relay.mode,
            "force_state": relay.force_state,
            "updated_at": relay.updated_at,
        }
        log_count = RelayLog.objects.count()

        with (
            patch("odin.api.v1.relays.views.RedisBus.publish_relay_control") as mock_publish,
            patch("odin.apps.core.redis_bus.RedisBus.get_relay_latest_message") as mock_get_latest,
        ):
            response = self.client.get(self.url, format="json")

        assert response.status_code == status.HTTP_200_OK
        assert RelayLog.objects.count() == log_count
        relay.refresh_from_db()
        assert relay.state == before["state"]
        assert relay.mode == before["mode"]
        assert relay.force_state == before["force_state"]
        assert relay.updated_at == before["updated_at"]
        mock_publish.assert_not_called()
        mock_get_latest.assert_not_called()

    def test_breakdown__optional_window_parameters(self, fixed_now):
        relay = RelayFactory(type=RelayType.PUMP)
        _create_log(relay, NOW - timedelta(minutes=30), new_state=RelayState.ON)

        invalid_start = self.client.get(self.url, {"start": "not-a-date"}, format="json")
        invalid_end = self.client.get(self.url, {"end": "garbage"}, format="json")

        assert invalid_start.status_code < 500
        assert invalid_end.status_code < 500
        if invalid_start.status_code == status.HTTP_200_OK and invalid_end.status_code == status.HTTP_200_OK:
            response = self.client.get(self.url, format="json")
            assert response.status_code == status.HTTP_200_OK
            assert len(_buckets(response.data)) == 288
            pytest.skip("breakdown window is fixed at 24 hours; no start/end parameters are exposed")

        assert invalid_start.status_code == status.HTTP_400_BAD_REQUEST
        assert invalid_end.status_code == status.HTTP_400_BAD_REQUEST

        start = _floor_bucket(NOW) - timedelta(hours=2)
        end = start + timedelta(hours=1)
        response = self.client.get(
            self.url,
            {"start": start.isoformat(), "end": end.isoformat()},
            format="json",
        )
        assert response.status_code == status.HTTP_200_OK
        buckets = _buckets(response.data)
        assert 12 <= len(buckets) <= 13
        starts = [_timestamp(bucket) for bucket in buckets]
        assert all(bucket.minute % 5 == 0 and bucket.second == 0 and bucket.microsecond == 0 for bucket in starts)


@pytest.mark.django_db
class TestRelayBreakdownThrottle:
    def setup_method(self):
        cache.clear()
        self.client = APIClient()
        self.url = reverse("api:v1:relays:breakdown")

    def test_breakdown__read_path_is_not_throttled(self):
        RelayFactory(type=RelayType.PUMP)

        for _ in range(40):
            response = self.client.get(self.url, format="json")
            assert response.status_code == status.HTTP_200_OK
