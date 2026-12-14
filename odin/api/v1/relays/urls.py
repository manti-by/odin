from django.urls import path

from odin.api.v1.relays.views import RelayBreakdownView, RelayRetrieveUpdateView, RelaysView


app_name = "relays"


urlpatterns = [
    path("", RelaysView.as_view({"get": "list"}), name="list"),
    path("breakdown/", RelayBreakdownView.as_view(), name="breakdown"),
    path(
        "<str:relay_id>/",
        RelayRetrieveUpdateView.as_view({"get": "retrieve", "patch": "partial_update"}),
        name="retrieve_update",
    ),
]
