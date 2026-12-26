"""The outings for the cards: too many for the attributes of an entity, they come over a subscription."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import voluptuous as vol
from homeassistant.auth.models import User
from homeassistant.auth.permissions.const import POLICY_CONTROL, POLICY_READ
from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import Unauthorized
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.util import dt as dt_util

from .const import DOMAIN, MAX_SHOWN, SIGNAL_LOADED
from .coordinator import SortiesCoordinator
from .outings import nearest


def _entry_id(hass: HomeAssistant, entity_id: str) -> str | None:
    found = er.async_get(hass).async_get(entity_id)
    return found.config_entry_id if found and found.platform == DOMAIN else None


def _coordinator(hass: HomeAssistant, entry_id: str) -> SortiesCoordinator | None:
    """The place as it is now, None while it is not loaded."""
    entry = hass.config_entries.async_get_entry(entry_id)
    return entry.runtime_data if entry and entry.state is ConfigEntryState.LOADED else None


def seen_by(coordinator: SortiesCoordinator, user: User) -> dict[str, Any]:
    """What the cards are given; `can_add`: there is a calendar to add to, and this user may write in it."""
    target = coordinator.target
    return {
        "radius": coordinator.radius,
        "can_add": bool(target and user.permissions.check_entity(target, POLICY_CONTROL)),
        "added": list(coordinator.added),
        "outings": [o.shown() for o in nearest(coordinator.outings, MAX_SHOWN, dt_util.get_default_time_zone())],
    }


@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/subscribe", vol.Required("entity_id"): cv.entity_domain("calendar")}
)
@callback
def ws_subscribe(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Follow the outings of a place."""
    if not connection.user.permissions.check_entity(msg["entity_id"], POLICY_READ):
        raise Unauthorized(entity_id=msg["entity_id"])
    if (entry_id := _entry_id(hass, msg["entity_id"])) is None:
        connection.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "No such place")
        return
    sent: dict[str, Any] = {}
    unfollow: Callable[[], None] | None = None

    @callback
    def _follow(coordinator: SortiesCoordinator) -> None:
        nonlocal unfollow

        @callback
        def _push() -> None:
            # The listeners are called every hour and at every reading: what has not changed is not sent again.
            nonlocal sent
            if (seen := seen_by(coordinator, connection.user)) != sent:
                sent = seen
                connection.send_message(websocket_api.event_message(msg["id"], seen))

        if unfollow:
            unfollow()
        unfollow = coordinator.async_add_listener(_push)
        _push()
        coordinator.async_check_added()

    @callback
    def _loaded(loaded: str, coordinator: SortiesCoordinator) -> None:
        # Loaded at last, or again with other options: another coordinator.
        if loaded == entry_id:
            _follow(coordinator)

    unlisten = async_dispatcher_connect(hass, SIGNAL_LOADED, _loaded)

    @callback
    def _stop() -> None:
        unlisten()
        if unfollow:
            unfollow()

    connection.subscriptions[msg["id"]] = _stop
    connection.send_result(msg["id"])
    if coordinator := _coordinator(hass, entry_id):
        _follow(coordinator)
