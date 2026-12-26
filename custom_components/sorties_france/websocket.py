"""The outings for the cards: too many for the attributes of an entity, they come over a subscription."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.auth.models import User
from homeassistant.auth.permissions.const import POLICY_CONTROL, POLICY_READ
from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import Unauthorized
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN, MAX_SHOWN
from .coordinator import SortiesCoordinator


def _coordinator(hass: HomeAssistant, entity_id: str) -> SortiesCoordinator | None:
    found = er.async_get(hass).async_get(entity_id)
    if found is None or found.platform != DOMAIN or found.config_entry_id is None:
        return None
    entry = hass.config_entries.async_get_entry(found.config_entry_id)
    return getattr(entry, "runtime_data", None) if entry else None


def seen_by(coordinator: SortiesCoordinator, user: User) -> dict[str, Any]:
    """What the cards are given; `can_add`: there is a calendar to add to, and this user may write in it."""
    target = coordinator.target
    return {
        "radius": coordinator.radius,
        "can_add": bool(target and user.permissions.check_entity(target, POLICY_CONTROL)),
        "added": list(coordinator.added),
        "outings": [outing.shown() for outing in coordinator.outings[:MAX_SHOWN]],
    }


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/subscribe", vol.Required("entity_id"): cv.entity_domain("calendar")}
)
@callback
def ws_subscribe(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Follow the outings of a place."""
    if not connection.user.permissions.check_entity(msg["entity_id"], POLICY_READ):
        raise Unauthorized(entity_id=msg["entity_id"])
    if (coordinator := _coordinator(hass, msg["entity_id"])) is None:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "No such place")
        return
    sent: dict[str, Any] = {}

    @callback
    def _push() -> None:
        # The listeners are called every hour and at every reading: what has not changed is not sent again.
        nonlocal sent
        if (seen := seen_by(coordinator, connection.user)) != sent:
            sent = seen
            connection.send_message(websocket_api.event_message(msg["id"], seen))

    connection.subscriptions[msg["id"]] = coordinator.async_add_listener(_push)
    connection.send_result(msg["id"])
    _push()
