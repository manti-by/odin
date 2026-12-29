import logging
from datetime import UTC, datetime
from decimal import Decimal
from unittest.mock import patch

import pytest

from django.utils import timezone

from odin.apps.core import scheduler
from odin.apps.relays import services
from odin.apps.relays.models import RelayMode, RelayState, RelayType
from odin.apps.relays.services import update_relay_states
from odin.tests.factories import RelayFactory, SensorFactory, SensorLogFactory, create_weather


@pytest.fixture(autouse=True)
def _clear_pending_relay_controls():
    services._pending_relay_controls.clear()
    yield
    services._pending_relay_controls.clear()


def _servo(sensor_temp: str = "27.0", **kwargs):
    relay = RelayFactory(type=RelayType.SERVO, force_state=None, **kwargs)
    sensor = SensorFactory(relay=relay)
    sensor.context = {"target_temp": "25.0", "hysteresis": "1.0"}
    sensor.save()
    SensorLogFactory(sensor=sensor, temp=Decimal(sensor_temp), created_at=timezone.now())
    return relay


@pytest.mark.django_db
class TestUpdateRelayStates:
    @patch("odin.apps.relays.services.RedisBus.publish_relay_control")
    def test__cycle_end_updates_state_mode_logs_and_publishes(self, mock_publish):
        create_weather("0.0")
        relay = _servo(state=RelayState.OFF, mode=RelayMode.CYCLE)
        clock = datetime(2025, 1, 6, 10, 20, tzinfo=UTC)

        with patch("odin.apps.relays.services.timezone.localtime", return_value=clock):
            logs = update_relay_states([relay])

        relay.refresh_from_db()
        assert relay.state == RelayState.ON
        assert relay.mode == RelayMode.BASIC
        assert len(logs) == 1
        log = relay.logs.get()
        assert log.old_state == RelayState.OFF
        assert log.new_state == RelayState.ON
        assert log.old_mode == RelayMode.CYCLE
        assert log.new_mode == RelayMode.BASIC
        mock_publish.assert_called_once_with(relay_id=relay.relay_id, state=RelayState.ON, mode=RelayMode.BASIC)

    @patch("odin.apps.relays.services.RedisBus.publish_relay_control")
    def test__cycle_end_with_unchanged_pump_state_still_updates_mode(self, mock_publish):
        """A pump whose schedule is ON stays ON but must stop reporting CYCLE after the window."""
        create_weather("0.0")
        relay = RelayFactory(
            type=RelayType.PUMP,
            state=RelayState.ON,
            mode=RelayMode.CYCLE,
            force_state=None,
            context={"schedule": {"periods": [{"start_time": "00:00", "end_time": "23:59", "target_state": "ON"}]}},
        )
        clock = datetime(2025, 1, 6, 10, 30, tzinfo=UTC)

        with patch("odin.apps.relays.services.timezone.localtime", return_value=clock):
            logs = update_relay_states([relay])

        relay.refresh_from_db()
        assert relay.state == RelayState.ON
        assert relay.mode == RelayMode.BASIC
        assert len(logs) == 1
        log = relay.logs.get()
        assert log.old_state == RelayState.ON
        assert log.new_state == RelayState.ON
        assert log.old_mode == RelayMode.CYCLE
        assert log.new_mode == RelayMode.BASIC
        mock_publish.assert_called_once_with(relay_id=relay.relay_id, state=RelayState.ON, mode=RelayMode.BASIC)

    @patch("odin.apps.relays.services.RedisBus.publish_relay_control")
    def test__cycle_start_switches_servo_to_cycle(self, mock_publish):
        create_weather("0.0")
        relay = _servo(state=RelayState.ON, mode=RelayMode.BASIC)
        clock = datetime(2025, 1, 6, 10, 0, tzinfo=UTC)

        with patch("odin.apps.relays.services.timezone.localtime", return_value=clock):
            logs = update_relay_states([relay])

        relay.refresh_from_db()
        assert relay.state == RelayState.OFF
        assert relay.mode == RelayMode.CYCLE
        assert len(logs) == 1
        mock_publish.assert_called_once_with(relay_id=relay.relay_id, state=RelayState.OFF, mode=RelayMode.CYCLE)

    @patch("odin.apps.relays.services.RedisBus.publish_relay_control")
    def test__no_change_writes_no_log_and_does_not_publish(self, mock_publish):
        create_weather("0.0")
        relay = _servo(state=RelayState.ON, mode=RelayMode.BASIC)
        clock = datetime(2025, 1, 6, 10, 30, tzinfo=UTC)

        with patch("odin.apps.relays.services.timezone.localtime", return_value=clock):
            logs = update_relay_states([relay])

        assert logs == []
        assert relay.logs.count() == 0
        mock_publish.assert_not_called()

    @patch("odin.apps.relays.services.RedisBus.publish_relay_control")
    def test__preserves_known_valve_state_without_manual_target(self, mock_publish):
        relay = RelayFactory(
            type=RelayType.VALVE,
            state=RelayState.ON,
            mode=RelayMode.BASIC,
            force_state=None,
        )

        logs = update_relay_states([relay])

        relay.refresh_from_db()
        assert relay.state == RelayState.ON
        assert relay.mode == RelayMode.BASIC
        assert logs == []
        assert relay.logs.count() == 0
        mock_publish.assert_not_called()

    @patch("odin.apps.relays.services.RedisBus.publish_relay_control")
    def test__isolates_failed_relay_and_updates_the_rest(self, mock_publish, caplog):
        create_weather("0.0")
        bad = _servo(state=RelayState.OFF, mode=RelayMode.BASIC)
        bad_sensor = bad.sensor
        bad_sensor.context = {"target_temp": "not-a-number", "hysteresis": "1.0"}
        bad_sensor.save()
        good = _servo(state=RelayState.OFF, mode=RelayMode.BASIC)
        clock = datetime(2025, 1, 6, 10, 30, tzinfo=UTC)

        with (
            caplog.at_level(logging.ERROR),
            patch("odin.apps.relays.services.timezone.localtime", return_value=clock),
        ):
            logs = update_relay_states([bad, good])

        bad.refresh_from_db()
        good.refresh_from_db()
        assert bad.state == RelayState.OFF
        assert bad.mode == RelayMode.BASIC
        assert good.state == RelayState.ON
        assert good.mode == RelayMode.BASIC
        assert len(logs) == 1
        assert bad.relay_id in caplog.text

    @patch("odin.apps.relays.services.RedisBus.publish_relay_control")
    def test__audit_failure_rolls_back_the_state_update(self, mock_publish):
        create_weather("0.0")
        relay = _servo(state=RelayState.OFF, mode=RelayMode.CYCLE)
        clock = datetime(2025, 1, 6, 10, 20, tzinfo=UTC)

        with (
            patch(
                "odin.apps.relays.services.RelayLogService.log_change",
                side_effect=RuntimeError("audit unavailable"),
            ),
            patch("odin.apps.relays.services.timezone.localtime", return_value=clock),
        ):
            logs = update_relay_states([relay])

        relay.refresh_from_db()
        assert relay.state == RelayState.OFF
        assert relay.mode == RelayMode.CYCLE
        assert logs == []
        assert relay.logs.count() == 0
        mock_publish.assert_not_called()

    @patch("odin.apps.relays.services.RedisBus.publish_relay_control")
    def test__failed_control_message_is_retried_on_later_tick(self, mock_publish):
        mock_publish.side_effect = [False, True]
        create_weather("0.0")
        relay = _servo(state=RelayState.OFF, mode=RelayMode.CYCLE)
        clock = datetime(2025, 1, 6, 10, 20, tzinfo=UTC)

        with patch("odin.apps.relays.services.timezone.localtime", return_value=clock):
            first_logs = update_relay_states([relay])
            second_logs = update_relay_states([relay])
            third_logs = update_relay_states([relay])

        assert len(first_logs) == 1
        assert second_logs == []
        assert third_logs == []
        assert mock_publish.call_count == 2
        assert mock_publish.call_args.kwargs == {
            "relay_id": relay.relay_id,
            "state": RelayState.ON,
            "mode": RelayMode.BASIC,
        }

    @patch("odin.apps.core.redis_bus.RedisBus.get_relay_latest_message")
    def test__refresh_state_does_not_restore_stale_cached_mode(self, mock_get_message):
        create_weather("0.0")
        relay = RelayFactory(type=RelayType.PUMP, state=RelayState.ON, mode=RelayMode.BASIC, force_state=None)
        mock_get_message.return_value = {"data": {"state": "ON", "mode": "CYCLE"}}
        clock = datetime(2025, 1, 6, 10, 30, tzinfo=UTC)

        with patch("odin.apps.relays.services.timezone.localtime", return_value=clock):
            assert relay.refresh_state() == RelayState.ON

        relay.refresh_from_db()
        assert relay.state == RelayState.ON
        assert relay.mode == RelayMode.BASIC

    @patch("odin.apps.relays.services.RedisBus.publish_relay_control")
    def test__reconciles_active_relays_only_by_default(self, mock_publish):
        create_weather("0.0")
        active = RelayFactory(type=RelayType.PUMP, state=RelayState.ON, mode=RelayMode.CYCLE, force_state=None)
        inactive = RelayFactory(
            type=RelayType.PUMP, state=RelayState.ON, mode=RelayMode.CYCLE, force_state=None, is_active=False
        )
        clock = datetime(2025, 1, 6, 10, 30, tzinfo=UTC)

        with patch("odin.apps.relays.services.timezone.localtime", return_value=clock):
            update_relay_states()

        active.refresh_from_db()
        inactive.refresh_from_db()
        assert active.mode == RelayMode.BASIC
        assert inactive.mode == RelayMode.CYCLE
        assert inactive.logs.count() == 0


class TestScheduleUpdateRelays:
    def test__calls_update_relay_states(self, monkeypatch):
        called = []
        monkeypatch.setattr("odin.apps.relays.services.update_relay_states", lambda: called.append(True))

        scheduler.schedule_update_relays()

        assert called == [True]

    def test__swallows_errors(self, monkeypatch):
        def fail():
            raise RuntimeError("db unavailable")

        monkeypatch.setattr("odin.apps.relays.services.update_relay_states", fail)

        scheduler.schedule_update_relays()
