import logging
from datetime import datetime
from typing import TYPE_CHECKING

from django.conf import settings
from django.db import models
from django.db.models import query
from django.utils.translation import gettext_lazy as _

from odin.apps.core.exceptions import RedisReadError
from odin.apps.core.redis_bus import RedisBus


if TYPE_CHECKING:
    from odin.apps.sensors.models import Sensor

logger = logging.getLogger(__name__)


class RelayType(models.TextChoices):
    PUMP = "PUMP", _("Pump")
    SERVO = "SERVO", _("Servo")
    VALVE = "VALVE", _("Valve")


class RelayState(models.TextChoices):
    ON = "ON", _("ON")
    OFF = "OFF", _("OFF")
    UNKNOWN = "UNKNOWN", _("Unknown")

    @classmethod
    def active_choices(cls) -> list:
        return [(cls.ON.value, cls.ON.label), (cls.OFF.value, cls.OFF.label)]

    @classmethod
    def active_values(cls) -> tuple[str, str]:
        return cls.ON.value, cls.OFF.value


class RelayMode(models.TextChoices):
    UNKNOWN = "UNKNOWN", _("Unknown")
    FORCED = "FORCED", _("Forced")
    OVERRIDE = "OVERRIDE", _("Override")
    IGNORED = "IGNORED", _("Ignored")

    SUMMER = "SUMMER", _("Summer")
    MIDSEASON = "MIDSEASON", _("Midseason")
    BASIC = "BASIC", _("Basic")
    CYCLE = "CYCLE", _("Cycle")
    ANTIFREEZE = "ANTIFREEZE", _("Antifreeze")


class RelayStateError(Exception):
    """Raised when relay state cannot be retrieved from Redis."""


class RelayQuerySet(query.QuerySet):
    def active(self) -> query.QuerySet:
        return self.filter(is_active=True)


class RelayManager(models.Manager):
    def get_queryset(self) -> RelayQuerySet:
        return RelayQuerySet(self.model, using=self._db)

    def active(self) -> query.QuerySet:
        return self.get_queryset().active()


class Relay(models.Model):
    relay_id: models.CharField[str] = models.CharField(max_length=32, db_index=True, verbose_name=_("Relay ID"))
    name: models.CharField[str] = models.CharField(max_length=32, verbose_name=_("Name"))
    type: models.CharField[str] = models.CharField(max_length=32, choices=RelayType.choices, verbose_name=_("Type"))
    is_active: models.BooleanField[bool] = models.BooleanField(default=True, verbose_name=_("Is active"))

    state: models.CharField[RelayState] | None = models.CharField(
        choices=RelayState.choices, null=True, blank=True, max_length=32, verbose_name=_("Relay state")
    )
    mode: models.CharField[RelayMode] | None = models.CharField(
        choices=RelayMode.choices, null=True, blank=True, max_length=32, verbose_name=_("Relay mode")
    )
    force_state: models.CharField[RelayState] | None = models.CharField(
        choices=RelayState.active_choices(), null=True, blank=True, max_length=32, verbose_name=_("Force relay state")
    )
    pending_control: models.BooleanField[bool] = models.BooleanField(default=False, verbose_name=_("Pending control"))

    related_relay: models.ForeignKey[Relay] | None = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="related_relays",
        verbose_name=_("Related relay"),
    )
    context: models.JSONField[dict] = models.JSONField(default=dict, verbose_name=_("Context"))

    created_at: models.DateTimeField[datetime] = models.DateTimeField(auto_now_add=True, verbose_name=_("Created at"))
    updated_at: models.DateTimeField[datetime] = models.DateTimeField(auto_now=True, verbose_name=_("Updated at"))

    objects = RelayManager()

    class Meta:
        verbose_name = _("relay")
        verbose_name_plural = _("relays")

    def __str__(self):
        return f"Relay {self.relay_id}"

    @property
    def is_on(self) -> bool:
        return self.state == RelayState.ON and not self.pending_control

    @property
    def is_pump(self) -> bool:
        return self.type == RelayType.PUMP

    @property
    def sensor(self) -> Sensor | None:
        return self.sensors.order_by("-created_at").first()  # ty: ignore

    @property
    def target_state(self) -> RelayState:
        """Computed target state. Read-only: does not persist or log."""
        return self.get_target_state()[0]

    def get_target_state(self) -> tuple[RelayState, RelayMode]:
        """Compute the target state and mode without persisting them."""
        from odin.apps.relays.services import RelayTargetStateService

        return RelayTargetStateService(self).get_target_state()

    def refresh_state(self) -> str | None:
        """Refresh relay state from Redis and persist it.

        Fetches the latest state (and mode, when the producer reported one)
        for this relay from Redis, updates the model, and saves the change.
        This is a reconciliation path (admin rendering, SPA polling) that can
        observe transient states - including ODIN's own control echo before
        Coruscant confirms it - so it deliberately does not append a RelayLog
        row. Audit rows are written at the explicit command boundaries instead
        (API update, consumer relay message handling).

        Returns:
            The state value from Redis if available, otherwise None.
        """
        try:
            message = RedisBus.get_relay_latest_message(self.relay_id)
        except RedisReadError:
            logger.error(f"Failed to get state from Redis for relay {self.relay_id}")
            return

        if message is None:
            logger.error(f"There are no messages for relay {self.relay_id}")
            return

        data = message.get("data", {})
        update_fields = []
        state_changed = False
        if (state := data.get("state")) in RelayState.values:
            state_changed = state != self.state
            self.state = state
            update_fields = ["state"]

        if (mode := data.get("mode")) in RelayMode.values:
            accept_mode = state_changed or self.mode is None
            if not accept_mode:
                try:
                    _, target_mode = self.get_target_state()
                except ArithmeticError, AttributeError, TypeError, ValueError:
                    target_mode = None
                accept_mode = mode == str(target_mode)
            if accept_mode:
                self.mode = mode
                update_fields.append("mode")

        if update_fields:
            self.save(update_fields=[*update_fields, "updated_at"])

        return state


class RelayLog(models.Model):
    relay: models.ForeignKey[Relay] | None = models.ForeignKey(
        Relay,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="logs",
        verbose_name=_("Relay"),
    )

    old_state: models.CharField[RelayState] | None = models.CharField(
        choices=RelayState.choices, null=True, blank=True, max_length=32, verbose_name=_("Old state")
    )
    new_state: models.CharField[RelayState] | None = models.CharField(
        choices=RelayState.choices, null=True, blank=True, max_length=32, verbose_name=_("New state")
    )
    old_mode: models.CharField[RelayMode] | None = models.CharField(
        choices=RelayMode.choices, null=True, blank=True, max_length=32, verbose_name=_("Old mode")
    )
    new_mode: models.CharField[RelayMode] | None = models.CharField(
        choices=RelayMode.choices, null=True, blank=True, max_length=32, verbose_name=_("New mode")
    )
    old_force_state: models.CharField[RelayState] | None = models.CharField(
        choices=RelayState.active_choices(), null=True, blank=True, max_length=32, verbose_name=_("Old force state")
    )
    new_force_state: models.CharField[RelayState] | None = models.CharField(
        choices=RelayState.active_choices(), null=True, blank=True, max_length=32, verbose_name=_("New force state")
    )
    old_context: models.JSONField[dict] = models.JSONField(default=dict, verbose_name=_("Old context"))
    new_context: models.JSONField[dict] = models.JSONField(default=dict, verbose_name=_("New context"))

    updated_by: models.ForeignKey[settings.AUTH_USER_MODEL] | None = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="relay_logs",
        verbose_name=_("Updated by"),
    )

    updated_at: models.DateTimeField[datetime] = models.DateTimeField(auto_now=True, verbose_name=_("Updated at"))
    created_at: models.DateTimeField[datetime] = models.DateTimeField(auto_now_add=True, verbose_name=_("Created at"))

    objects = models.Manager()

    class Meta:
        verbose_name = _("relay log")
        verbose_name_plural = _("relay logs")
        ordering = ("-created_at",)

    def __str__(self):
        return f"RelayLog {self.relay} @ {self.created_at}"
