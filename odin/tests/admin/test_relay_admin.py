from datetime import UTC, datetime
from datetime import timezone as dt_timezone
from unittest.mock import MagicMock, patch

import pytest

from django.contrib.admin.helpers import ACTION_CHECKBOX_NAME
from django.contrib.admin.templatetags.admin_urls import admin_urlname
from django.urls import reverse
from rest_framework import status

from odin.apps.relays.admin import RelayAdmin
from odin.apps.relays.models import Relay, RelayLog, RelayMode, RelayState, RelayType
from odin.tests.factories import DjangoAdminUserFactory, RelayFactory, create_weather


@pytest.mark.django_db
@pytest.mark.views
class TestRelayAdmin:
    def setup_method(self) -> None:
        self.user = DjangoAdminUserFactory()
        self.relay = RelayFactory()

    def test_relay_changelist(self, client: MagicMock) -> None:
        """Test relay changelist page loads."""
        client.force_login(self.user)
        response = client.get(reverse(admin_urlname(Relay._meta, "changelist")), follow=True)
        assert response.status_code == status.HTTP_200_OK

    def test_relay_change(self, client: MagicMock) -> None:
        """Test relay change page loads."""
        client.force_login(self.user)
        response = client.get(reverse(admin_urlname(Relay._meta, "change"), args=[self.relay.id]), follow=True)
        assert response.status_code == status.HTTP_200_OK


@pytest.mark.django_db
@pytest.mark.views
class TestRelayAdminSaveModel:
    def setup_method(self) -> None:
        create_weather()
        self.user = DjangoAdminUserFactory()
        self.relay = RelayFactory()

    @patch("odin.apps.relays.admin.RedisBus.publish_relay_control")
    def test_save_model_publishes_relay_control_on_change(self, mock_publish_relay_control: MagicMock) -> None:
        """Test that saving relay sends Redis message with relay_id and state."""
        self.relay.force_state = "OFF"
        self.relay.save()

        admin_instance = RelayAdmin(Relay, None)
        form = MagicMock()
        form.data = {}

        admin_instance.save_model(None, self.relay, form, change=True)
        mock_publish_relay_control.assert_called_once_with(
            relay_id=self.relay.relay_id, state="OFF", mode=RelayMode.FORCED, user=None
        )

    @patch("odin.apps.relays.admin.RedisBus.publish_relay_control")
    def test_save_model_publishes_relay_control_on_add(self, mock_publish_relay_control):
        """Test that adding new relay sends Redis message."""
        new_relay = RelayFactory.build(relay_id="new_relay_123", force_state=None)

        admin_instance = RelayAdmin(Relay, None)
        form = MagicMock()
        form.data = {}

        admin_instance.save_model(None, new_relay, form, change=False)

        mock_publish_relay_control.assert_called_once()
        call_kwargs = mock_publish_relay_control.call_args.kwargs
        assert call_kwargs["relay_id"] == "new_relay_123"

    @patch("odin.apps.relays.admin.RedisBus.publish_relay_control")
    def test_save_model_publishes_relay_control_with_correct_target_state(self, mock_publish_relay_control):
        """Test that Redis message contains correct state."""
        self.relay.type = RelayType.PUMP
        self.relay.force_state = "OFF"
        self.relay.save()

        admin_instance = RelayAdmin(Relay, None)
        form = MagicMock()
        form.data = {}

        admin_instance.save_model(None, self.relay, form, change=True)

        call_args = mock_publish_relay_control.call_args
        assert call_args.kwargs["state"] == "OFF"

    @patch("odin.apps.relays.admin.RedisBus.publish_relay_control")
    def test_save_model_publishes_relay_control_when_force_state_cleared(self, mock_publish_relay_control):
        """Test Redis message when force_state is cleared (set to None)."""
        self.relay.force_state = None
        self.relay.save()

        admin_instance = RelayAdmin(Relay, None)
        form = MagicMock()
        form.data = {}

        admin_instance.save_model(None, self.relay, form, change=True)

        mock_publish_relay_control.assert_called_once()

    @patch("odin.apps.relays.admin.RedisBus.publish_relay_control")
    def test_save_model_publishes_relay_control_with_pump_target_state_from_schedule(self, mock_publish_relay_control):
        """Test Redis message uses pump schedule for target_state when force_state is None."""

        self.relay.type = RelayType.PUMP
        self.relay.force_state = None
        self.relay.context = {
            "schedule": {"periods": [{"start_time": "08:00", "end_time": "18:00", "target_state": "ON"}]}
        }
        self.relay.save()

        admin_instance = RelayAdmin(Relay, None)
        form = MagicMock()
        form.data = {}

        admin_instance.save_model(None, self.relay, form, change=True)

        mock_publish_relay_control.assert_called_once()
        call_kwargs = mock_publish_relay_control.call_args.kwargs
        assert call_kwargs["relay_id"] == self.relay.relay_id
        assert call_kwargs["state"] == "ON"


@pytest.mark.django_db
@pytest.mark.views
class TestRelayAdminOverrideSchedule:
    def setup_method(self) -> None:
        create_weather()
        self.user = DjangoAdminUserFactory(is_staff=True)
        self.relay = RelayFactory(type=RelayType.PUMP)

    @staticmethod
    def _form(data: dict[str, str]) -> MagicMock:
        form = MagicMock()
        form.data = data
        return form

    def test_relay_change_renders_override_schedule_component(self, client: MagicMock) -> None:
        """Test that the change page renders the override schedule component with the stored periods."""
        self.relay.context = {
            "override_schedule": {"periods": [{"start_time": "08:00", "end_time": "18:00", "target_state": "OFF"}]}
        }
        self.relay.save()

        client.force_login(self.user)
        response = client.get(reverse(admin_urlname(Relay._meta, "change"), args=[self.relay.id]))

        content = response.content.decode()
        assert 'id="override-periods-container"' in content
        assert 'id="override-add-period"' in content
        assert 'name="override_schedule-periods-0-start_time" value="08:00"' in content
        assert 'name="override_schedule-periods-0-end_time" value="18:00"' in content
        assert 'name="override_schedule-periods-0-target_state"' in content

    def test_relay_change_renders_no_override_periods_by_default(self, client: MagicMock) -> None:
        """Test that a relay without an override schedule renders an empty override component."""
        client.force_login(self.user)
        response = client.get(reverse(admin_urlname(Relay._meta, "change"), args=[self.relay.id]))

        content = response.content.decode()
        assert 'id="override-periods-container"' in content
        assert 'name="override_schedule-periods-0-start_time"' not in content

    @patch("odin.apps.relays.admin.RedisBus.publish_relay_control")
    def test_save_model_stores_override_periods(self, mock_publish_relay_control: MagicMock) -> None:
        """Test that override periods from the admin component land in the relay context."""
        admin_instance = RelayAdmin(Relay, None)
        form = self._form(
            {
                "override_schedule-periods-0-start_time": "08:00",
                "override_schedule-periods-0-end_time": "18:00",
                "override_schedule-periods-0-target_state": "OFF",
            }
        )

        admin_instance.save_model(None, self.relay, form, change=True)

        assert self.relay.context["override_schedule"] == {
            "periods": [{"start_time": "08:00", "end_time": "18:00", "target_state": "OFF"}]
        }

    @patch("odin.apps.relays.admin.RedisBus.publish_relay_control")
    def test_save_model_clears_override_periods_when_all_removed(self, mock_publish_relay_control: MagicMock) -> None:
        """Test that removing every override row empties the stored override schedule."""
        self.relay.context = {
            "override_schedule": {"periods": [{"start_time": "08:00", "end_time": "18:00", "target_state": "OFF"}]}
        }
        self.relay.save()

        admin_instance = RelayAdmin(Relay, None)

        admin_instance.save_model(None, self.relay, form=self._form({}), change=True)

        assert self.relay.context["override_schedule"] == {"periods": []}

    @patch("odin.apps.relays.admin.RedisBus.publish_relay_control")
    def test_save_model_keeps_context_clean_without_override_periods(
        self, mock_publish_relay_control: MagicMock
    ) -> None:
        """Test that a relay without an override schedule does not get an empty override key."""
        admin_instance = RelayAdmin(Relay, None)

        admin_instance.save_model(None, self.relay, form=self._form({}), change=True)

        assert "override_schedule" not in self.relay.context

    @patch("odin.apps.relays.admin.RedisBus.publish_relay_control")
    def test_save_model_keeps_schedule_and_override_periods_apart(self, mock_publish_relay_control: MagicMock) -> None:
        """Test that both components are parsed independently on one save."""
        admin_instance = RelayAdmin(Relay, None)
        form = self._form(
            {
                "schedule-periods-0-start_time": "05:00",
                "schedule-periods-0-end_time": "07:00",
                "schedule-periods-0-target_state": "ON",
                "override_schedule-periods-0-start_time": "08:00",
                "override_schedule-periods-0-end_time": "18:00",
                "override_schedule-periods-0-target_state": "OFF",
            }
        )

        admin_instance.save_model(None, self.relay, form, change=True)

        assert self.relay.context["schedule"] == {
            "periods": [{"start_time": "05:00", "end_time": "07:00", "target_state": "ON"}]
        }
        assert self.relay.context["override_schedule"] == {
            "periods": [{"start_time": "08:00", "end_time": "18:00", "target_state": "OFF"}]
        }

    @patch("odin.apps.relays.admin.RedisBus.publish_relay_control")
    def test_save_model_publishes_override_target_state(self, mock_publish_relay_control: MagicMock) -> None:
        """Test that an active override period is published as the recomputed (state, mode) pair."""
        admin_instance = RelayAdmin(Relay, None)
        form = self._form(
            {
                "override_schedule-periods-0-start_time": "08:00",
                "override_schedule-periods-0-end_time": "18:00",
                "override_schedule-periods-0-target_state": "OFF",
            }
        )
        local_time = datetime(2025, 1, 6, 10, 30, 0, tzinfo=dt_timezone(UTC.utcoffset(datetime.now(UTC))))

        with patch("odin.apps.relays.services.timezone.localtime", return_value=local_time):
            admin_instance.save_model(None, self.relay, form, change=True)

        mock_publish_relay_control.assert_called_once_with(
            relay_id=self.relay.relay_id, state="OFF", mode=RelayMode.OVERRIDE, user=None
        )


@pytest.mark.django_db
@pytest.mark.views
class TestRelayAdminOverrideScheduleValidation:
    """The admin must reject schedule-level conflicts instead of storing them."""

    def setup_method(self) -> None:
        create_weather()
        self.user = DjangoAdminUserFactory(is_staff=True)
        self.relay = RelayFactory(type=RelayType.PUMP)
        self.url = reverse(admin_urlname(Relay._meta, "change"), args=[self.relay.id])

    def _payload(self, *periods: tuple[str, str, str]) -> dict[str, str]:
        payload = {
            "relay_id": self.relay.relay_id,
            "name": self.relay.name,
            "type": self.relay.type,
            "is_active": "on",
            "related_relay": "",
            "state": "",
            "mode": "",
            "force_state": "",
        }
        for index, (start_time, end_time, target_state) in enumerate(periods):
            payload[f"override_schedule-periods-{index}-start_time"] = start_time
            payload[f"override_schedule-periods-{index}-end_time"] = end_time
            payload[f"override_schedule-periods-{index}-target_state"] = target_state
        return payload

    def test_change_rejects_overlapping_override_periods(self, client: MagicMock) -> None:
        """Overlapping override periods are rejected with a form error and nothing is saved."""
        client.force_login(self.user)

        with patch("odin.apps.relays.admin.RedisBus.publish_relay_control", return_value=True) as mock_publish:
            response = client.post(
                self.url,
                self._payload(("08:00", "12:00", "ON"), ("09:00", "10:00", "OFF")),
            )

        assert response.status_code == status.HTTP_200_OK
        assert "must not overlap" in response.content.decode()
        mock_publish.assert_not_called()

        self.relay.refresh_from_db()
        assert "override_schedule" not in self.relay.context

    def test_change_rejects_zero_duration_override_period(self, client: MagicMock) -> None:
        """A period with equal start and end times is rejected with a form error."""
        client.force_login(self.user)
        response = client.post(self.url, self._payload(("08:00", "08:00", "ON")))

        assert response.status_code == status.HTTP_200_OK
        assert "must differ" in response.content.decode()

        self.relay.refresh_from_db()
        assert "override_schedule" not in self.relay.context

    def test_change_rejects_more_than_max_override_periods(self, client: MagicMock) -> None:
        """More than MAX_SCHEDULE_PERIODS override periods are rejected with a form error."""
        client.force_login(self.user)
        periods = tuple((f"{hour:02d}:00", f"{hour:02d}:30", "ON") for hour in range(6))
        response = client.post(self.url, self._payload(*periods))

        assert response.status_code == status.HTTP_200_OK
        assert "At most 5 periods are allowed" in response.content.decode()

        self.relay.refresh_from_db()
        assert "override_schedule" not in self.relay.context

    def test_change_saves_valid_override_periods(self, client: MagicMock) -> None:
        """A valid override schedule is still saved from the admin."""
        client.force_login(self.user)

        with patch("odin.apps.relays.admin.RedisBus.publish_relay_control", return_value=True) as mock_publish:
            response = client.post(self.url, self._payload(("08:00", "12:00", "ON"), ("12:00", "18:00", "OFF")))

        assert response.status_code == status.HTTP_302_FOUND
        mock_publish.assert_called_once()

        self.relay.refresh_from_db()
        assert self.relay.context["override_schedule"] == {
            "periods": [
                {"start_time": "08:00", "end_time": "12:00", "target_state": "ON"},
                {"start_time": "12:00", "end_time": "18:00", "target_state": "OFF"},
            ]
        }


@pytest.mark.django_db
@pytest.mark.views
@pytest.mark.usefixtures("pin_clock_outside_cycle_window")
class TestRelayAdminBatchForceState:
    """The changelist actions force `force_state` for every selected relay and publish the pair."""

    def setup_method(self) -> None:
        create_weather()
        self.user = DjangoAdminUserFactory(is_staff=True)
        self.relay = RelayFactory(type=RelayType.PUMP, force_state=None, context={})
        self.url = reverse(admin_urlname(Relay._meta, "changelist"))

    def _post(self, client: MagicMock, action: str, *relays: Relay):
        return client.post(
            self.url,
            {
                "action": action,
                "index": "0",
                "select_across": "0",
                ACTION_CHECKBOX_NAME: [str(relay.pk) for relay in relays or (self.relay,)],
            },
        )

    def test_force_on_persists_and_publishes_forced_state(self, client: MagicMock) -> None:
        """Forcing ON stores the state, publishes it and audits the forced-state transition itself."""
        client.force_login(self.user)

        with (
            patch("odin.apps.relays.models.RedisBus.get_relay_latest_message", return_value=None),
            patch("odin.apps.relays.admin.RedisBus.publish_relay_control", return_value=True) as mock_publish,
        ):
            self._post(client, "force_on")

        self.relay.refresh_from_db()
        assert self.relay.force_state == RelayState.ON
        mock_publish.assert_called_once_with(
            relay_id=self.relay.relay_id, state=RelayState.ON, mode=RelayMode.FORCED, user=self.user
        )
        log = RelayLog.objects.get()
        assert log.relay == self.relay
        assert log.old_force_state is None
        assert log.new_force_state == RelayState.ON
        assert log.updated_by == self.user

    def test_force_off_persists_and_publishes_forced_state(self, client: MagicMock) -> None:
        """Forcing OFF stores OFF and publishes it with the forced mode."""
        client.force_login(self.user)

        with (
            patch("odin.apps.relays.models.RedisBus.get_relay_latest_message", return_value=None),
            patch("odin.apps.relays.admin.RedisBus.publish_relay_control", return_value=True) as mock_publish,
        ):
            self._post(client, "force_off")

        self.relay.refresh_from_db()
        assert self.relay.force_state == RelayState.OFF
        mock_publish.assert_called_once_with(
            relay_id=self.relay.relay_id, state=RelayState.OFF, mode=RelayMode.FORCED, user=self.user
        )

    def test_clear_force_state_publishes_recomputed_target_state(self, client: MagicMock) -> None:
        """Clearing the forced state falls back to the regular rules and publishes their pair."""
        self.relay.force_state = RelayState.OFF
        self.relay.save()
        client.force_login(self.user)

        with (
            patch("odin.apps.relays.models.RedisBus.get_relay_latest_message", return_value=None),
            patch("odin.apps.relays.admin.RedisBus.publish_relay_control", return_value=True) as mock_publish,
        ):
            self._post(client, "clear_force_state")

        self.relay.refresh_from_db()
        assert self.relay.force_state is None
        mock_publish.assert_called_once_with(
            relay_id=self.relay.relay_id, state=RelayState.ON, mode=RelayMode.FALLBACK, user=self.user
        )

    def test_action_only_touches_the_selected_relays(self, client: MagicMock) -> None:
        """A batch action applies to the checked rows only."""
        other_relay = RelayFactory(type=RelayType.PUMP, force_state=None, context={})
        client.force_login(self.user)

        with (
            patch("odin.apps.relays.models.RedisBus.get_relay_latest_message", return_value=None),
            patch("odin.apps.relays.admin.RedisBus.publish_relay_control", return_value=True) as mock_publish,
        ):
            self._post(client, "force_on", self.relay)

        self.relay.refresh_from_db()
        other_relay.refresh_from_db()
        assert self.relay.force_state == RelayState.ON
        assert other_relay.force_state is None
        assert mock_publish.call_count == 1

    def test_publish_failure_still_persists_the_forced_state(self, client: MagicMock) -> None:
        """A Redis outage keeps the stored force state and only reports the failed relay."""
        client.force_login(self.user)

        with (
            patch("odin.apps.relays.models.RedisBus.get_relay_latest_message", return_value=None),
            patch("odin.apps.relays.admin.RedisBus.publish_relay_control", return_value=False),
        ):
            response = self._post(client, "force_on")

        self.relay.refresh_from_db()
        assert self.relay.force_state == RelayState.ON
        assert response.status_code == status.HTTP_302_FOUND

    def test_failure_on_a_later_relay_rolls_back_without_publishing(self, client: MagicMock) -> None:
        """Nothing is sent when the transaction rolls back, so the consumer never learns of it."""
        other_relay = RelayFactory(type=RelayType.PUMP, force_state=None, context={})
        client.force_login(self.user)

        with (
            patch("odin.apps.relays.models.RedisBus.get_relay_latest_message", return_value=None),
            patch("odin.apps.relays.admin.RedisBus.publish_relay_control", return_value=True) as mock_publish,
            patch(
                "odin.apps.relays.services.RelayTargetStateService.get_target_state",
                side_effect=[(RelayState.ON, RelayMode.FALLBACK), RuntimeError("boom")],
            ),
            pytest.raises(RuntimeError),
        ):
            self._post(client, "force_on", self.relay, other_relay)

        self.relay.refresh_from_db()
        other_relay.refresh_from_db()
        assert self.relay.force_state is None
        assert other_relay.force_state is None
        mock_publish.assert_not_called()

    def test_changelist_renders_batch_force_actions(self, client: MagicMock) -> None:
        """The changelist exposes the three forcing actions in its action bar."""
        client.force_login(self.user)

        with patch("odin.apps.relays.models.RedisBus.get_relay_latest_message", return_value=None):
            response = client.get(self.url)

        content = response.content.decode()
        for action in ("force_on", "force_off", "clear_force_state"):
            assert f'<option value="{action}">' in content
