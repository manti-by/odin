from datetime import UTC, datetime, timedelta
from itertools import pairwise

import pytest

from odin.apps.relays.models import RelayLog, RelayMode, RelayState, RelayType
from odin.apps.relays.services import get_relay_breakdown
from odin.tests.factories import RelayFactory


START = datetime(2025, 1, 6, 10, 30, tzinfo=UTC)
END = START + timedelta(hours=24)


def _log(relay, at: datetime, *, new_state, new_mode=None) -> RelayLog:
    log = RelayLog.objects.create(relay=relay, new_state=new_state, new_mode=new_mode)
    RelayLog.objects.filter(pk=log.pk).update(created_at=at)
    log.refresh_from_db()
    return log


def _at(data, relay_id: str, index: int):
    relay = next(entry for entry in data["relays"] if entry["relay_id"] == relay_id)
    return relay["states"][index], relay["modes"][index]


@pytest.mark.django_db
class TestGetRelayBreakdown:
    def test__grid_is_dense_and_five_minute_aligned(self):
        relay = RelayFactory(type=RelayType.PUMP)

        data = get_relay_breakdown([relay], start=START, end=END)

        timestamps = data["timestamps"]
        assert len(timestamps) == 288
        starts = [datetime.fromisoformat(timestamp) for timestamp in timestamps]
        assert starts[0] == START
        assert starts[-1] == END - timedelta(minutes=5)
        for previous, current in pairwise(starts):
            assert current - previous == timedelta(minutes=5)
            assert current.minute % 5 == 0
            assert current.second == 0
            assert current.microsecond == 0

        entry = data["relays"][0]
        assert entry["relay_id"] == relay.relay_id
        assert entry["states"] == [None] * 288
        assert entry["modes"] == [None] * 288

    def test__carries_forward_from_seed_and_newest_bucket_log_wins(self):
        relay = RelayFactory(type=RelayType.PUMP)
        _log(relay, START - timedelta(hours=10), new_state=RelayState.OFF, new_mode=RelayMode.BASIC)
        _log(relay, START + timedelta(hours=1), new_state=RelayState.ON, new_mode=RelayMode.FORCED)
        _log(relay, START + timedelta(hours=2, minutes=1), new_state=RelayState.ON, new_mode=RelayMode.FORCED)
        _log(relay, START + timedelta(hours=2, minutes=3), new_state=RelayState.OFF, new_mode=RelayMode.CYCLE)

        data = get_relay_breakdown([relay], start=START, end=END)

        assert _at(data, relay.relay_id, 0) == (RelayState.OFF, RelayMode.BASIC)
        assert _at(data, relay.relay_id, 12) == (RelayState.ON, RelayMode.FORCED)
        assert _at(data, relay.relay_id, 23) == (RelayState.ON, RelayMode.FORCED)
        assert _at(data, relay.relay_id, 24) == (RelayState.OFF, RelayMode.CYCLE)
        assert _at(data, relay.relay_id, 287) == (RelayState.OFF, RelayMode.CYCLE)

    def test__aggregation_follows_created_at_not_insertion_order(self):
        relay = RelayFactory(type=RelayType.PUMP)
        _log(relay, START + timedelta(hours=1), new_state=RelayState.OFF)
        _log(relay, START + timedelta(minutes=30), new_state=RelayState.ON)

        data = get_relay_breakdown([relay], start=START, end=END)

        assert _at(data, relay.relay_id, 6)[0] == RelayState.ON
        assert _at(data, relay.relay_id, 12)[0] == RelayState.OFF
        assert _at(data, relay.relay_id, 287)[0] == RelayState.OFF

    def test__preserves_unknown_and_null_states(self):
        relay_unknown = RelayFactory(relay_id="unknown-relay", type=RelayType.PUMP)
        relay_null = RelayFactory(relay_id="null-relay", type=RelayType.VALVE)
        _log(relay_unknown, START + timedelta(minutes=30), new_state=RelayState.UNKNOWN)
        _log(relay_null, START + timedelta(hours=1), new_state=None)

        data = get_relay_breakdown([relay_unknown, relay_null], start=START, end=END)

        assert _at(data, relay_unknown.relay_id, 6)[0] == RelayState.UNKNOWN
        assert _at(data, relay_unknown.relay_id, 287)[0] == RelayState.UNKNOWN
        assert _at(data, relay_null.relay_id, 12)[0] is None
        assert _at(data, relay_null.relay_id, 287)[0] is None
