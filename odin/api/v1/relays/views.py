import logging
from typing import Any

from django.db import transaction
from rest_framework import mixins
from rest_framework.authentication import SessionAuthentication
from rest_framework.exceptions import NotFound
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework.viewsets import GenericViewSet

from odin.api.authentication import TokenAuthentication
from odin.api.v1.relays.serializers import RelayBreakdownQuerySerializer, RelaySerializer, RelayUpdateSerializer
from odin.apps.core.redis_bus import RedisBus
from odin.apps.relays.models import Relay, RelayState
from odin.apps.relays.services import RelayLogService, RelayTargetStateService, get_relay_breakdown


logger = logging.getLogger(__name__)


class RelaysBaseView(GenericViewSet):
    authentication_classes = (SessionAuthentication, TokenAuthentication)
    queryset = Relay.objects.active()
    lookup_field = "relay_id"
    lookup_url_kwarg = "relay_id"


class RelaysView(mixins.ListModelMixin, RelaysBaseView):
    permission_classes = (AllowAny,)
    serializer_class = RelaySerializer


class RelayRetrieveUpdateView(mixins.RetrieveModelMixin, mixins.UpdateModelMixin, RelaysBaseView):
    throttle_scope = "relays_update"
    serializer_class = RelayUpdateSerializer

    def get_serializer_class(self):
        if self.action == "retrieve":
            return RelaySerializer
        return self.serializer_class

    def get_permissions(self):
        if self.action in ("update", "partial_update"):
            return (IsAuthenticated(),)
        return (AllowAny(),)

    def get_throttles(self):
        if self.action in ("update", "partial_update"):
            return (ScopedRateThrottle(),)
        return ()

    def perform_update(self, serializer: RelayUpdateSerializer) -> None:
        data: dict[str, Any] = serializer.validated_data
        if not (item := serializer.instance):
            raise ValueError("Relay instance not found")

        before = RelayLogService.snapshot(item)
        update_fields = []
        if "context" in data:
            item.context.update(**data["context"])
            update_fields.append("context")

        if "force_state" in data:
            item.force_state = data["force_state"]
            update_fields.append("force_state")

        if "context" in data or "force_state" in data:
            item.state, item.mode = RelayTargetStateService(item).get_target_state()
            update_fields.extend(["state", "mode"])

        if update_fields:
            user = self.request.user if self.request.user.is_authenticated else None
            with transaction.atomic():
                item.save(update_fields=update_fields)
                RelayLogService(item, user=user).log_change(before)

            if item.state in (RelayState.ON, RelayState.OFF):
                published = RedisBus.publish_relay_control(
                    relay_id=item.relay_id, state=item.state, mode=item.mode, user=user
                )
                if not published:
                    logger.error(f"Failed to publish relay control message to Redis for relay {item.relay_id}")


class RelayBreakdownView(APIView):
    """Read-only 5-minute ON/OFF schedule built from the relay audit log."""

    authentication_classes = (SessionAuthentication, TokenAuthentication)
    permission_classes = (AllowAny,)
    serializer_class = RelayBreakdownQuerySerializer

    def get(self, request: Request) -> Response:
        serializer = self.serializer_class(data=request.query_params)
        serializer.is_valid(raise_exception=True)

        relays = Relay.objects.active().order_by("type", "relay_id")
        if relay_id := serializer.validated_data.get("relay_id"):
            relays = relays.filter(relay_id=relay_id)
            if not relays.exists():
                # Do not echo the requested id: a substring of an inactive relay id would leak it
                raise NotFound()

        data = get_relay_breakdown(
            relays,
            start=serializer.validated_data.get("start"),
            end=serializer.validated_data.get("end"),
        )
        return Response(data)
