"""The calendar, the counts, what is added to a calendar, who may do it, and what stays out of the log."""

from __future__ import annotations

import json
import traceback
from datetime import datetime, timedelta

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import Context, HomeAssistant, SupportsResponse
from homeassistant.exceptions import ServiceValidationError, Unauthorized
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_fire_time_changed, async_mock_service

from custom_components.sorties_france.api import PAGE_SIZE, SortiesApi, SortiesError
from custom_components.sorties_france.const import ADDED_GRACE, DOMAIN, UPDATE_INTERVAL
from custom_components.sorties_france.diagnostics import async_get_config_entry_diagnostics

from .common import entry_of, event, setup, slot

CALENDAR = "calendar.sorties_outings"
TARGET = "calendar.family"


def count(hass: HomeAssistant, name: str) -> str:
    return hass.states.get(f"sensor.sorties_outings_{name}").state


async def test_the_calendar_and_the_counts(hass: HomeAssistant, portal, freezer) -> None:
    await setup(hass, entry_of())
    assert hass.states.get(CALENDAR).attributes["message"] == "Concert de l'harmonie"
    assert (count(hass, "today"), count(hass, "this_weekend")) == ("1", "4")
    answer = await hass.services.async_call(
        "calendar",
        "get_events",
        {
            "entity_id": CALENDAR,
            "start_date_time": "2026-06-13T00:00:00+02:00",
            "end_date_time": "2026-06-14T00:00:00+02:00",
        },
        blocking=True,
        return_response=True,
    )
    # The exhibition, there every day, is for the cards only.
    assert [e["summary"] for e in answer[CALENDAR]["events"]] == ["Marché des producteurs", "Contes sous l'arbre"]
    # On Sunday, what is over no longer counts.
    freezer.move_to("2026-06-14T17:00:00+02:00")
    async_fire_time_changed(hass, datetime.fromisoformat("2026-06-14T17:00:06+02:00"))
    await hass.async_block_till_done()
    assert (count(hass, "today"), count(hass, "this_weekend")) == ("1", "1")


async def test_what_is_asked(hass: HomeAssistant, portal) -> None:
    portal.events = [event(str(i), "Fête", slot(12, 9)) for i in range(PAGE_SIZE + 1)]
    coordinator = await setup(hass, entry_of(radius=30, days=7))
    assert len(coordinator.data) == PAGE_SIZE + 1
    assert [query["offset"] for query in portal.requests] == ["0", "100"]
    where = portal.requests[0]["where"]
    # The home rounded to about a kilometre, the longitude first, a margin on the distance.
    assert "geom'POINT(1.54 47.51)', 31km)" in where
    assert "lastdate_end >= date'2026-06-10T08:00:00Z' and firstdate_begin <= date'2026-06-17T22:00:00Z'" in where


async def test_a_big_city_is_read_nearer_but_whole(hass: HomeAssistant, portal, hass_ws_client, monkeypatch) -> None:
    monkeypatch.setattr("custom_components.sorties_france.api.MAX_PAGES", 2)
    # 400 events, spread from the home to 20 km; the portal does not know distances: the test filters for it.
    everything = [event(str(i), "Fête", slot(12, 9), north=i / 400 * 0.18) for i in range(400)]

    def near(query: dict[str, str]) -> list:
        km = float(query["where"].split("', ")[1].split("km")[0])
        return [e for e in everything if (e["location_coordinates"]["lat"] - 47.512345) * 111.2 <= km]

    portal.near = near
    coordinator = await setup(hass, entry_of())
    assert 1 < coordinator.reach < 20
    # All those within the distance told, none missing.
    within = [
        e["uid"] for e in everything if (e["location_coordinates"]["lat"] - 47.512345) * 111.2 < coordinator.reach
    ]
    assert {o.uid for o in coordinator.data} >= set(within[:-1]) and len(within) > 50
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": f"{DOMAIN}/subscribe", "entity_id": CALENDAR})
    await client.receive_json()
    assert (await client.receive_json())["event"]["radius"] == coordinator.reach


async def test_an_outing_is_added_and_remembered(hass: HomeAssistant, portal, hass_ws_client) -> None:
    entry = entry_of(calendar=TARGET)
    coordinator = await setup(hass, entry)
    calls = async_mock_service(hass, "calendar", "create_event")
    outing = next(o for o in coordinator.data if o.uid == "2")
    data = {"entity_id": CALENDAR, "event": outing.id}
    await hass.services.async_call(DOMAIN, "add_to_calendar", data, blocking=True)
    assert len(calls) == 1
    sent = calls[0].data
    assert (sent["entity_id"], sent["summary"]) == (TARGET, "Contes sous l'arbre")
    assert sent["start_date_time"] == "2026-06-13T15:00:00+02:00"
    assert sent["location"] == "Salle des fêtes, 1 place de la Mairie, Saint-Exemple"
    # Twice is once, after a restart too.
    assert await hass.config_entries.async_reload(entry.entry_id)
    calls = async_mock_service(hass, "calendar", "create_event")
    await hass.services.async_call(DOMAIN, "add_to_calendar", data, blocking=True)
    assert not calls
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": f"{DOMAIN}/subscribe", "entity_id": CALENDAR})
    assert (await client.receive_json())["success"]
    seen = (await client.receive_json())["event"]
    assert seen["added"] == [outing.id] and seen["can_add"] and seen["radius"] == 20
    assert [o["long_run"] for o in seen["outings"]].count(True) == 12
    assert await hass.config_entries.async_remove(entry.entry_id)


async def test_what_cannot_be_added(hass: HomeAssistant, portal) -> None:
    coordinator = await setup(hass, entry_of())
    calls = async_mock_service(hass, "calendar", "create_event")
    data = {"entity_id": CALENDAR, "event": coordinator.data[0].id}
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(DOMAIN, "add_to_calendar", data, blocking=True)
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN, "add_to_calendar", {**data, "event": "x", "calendar": TARGET}, blocking=True
        )
    assert not calls
    await hass.services.async_call(DOMAIN, "add_to_calendar", {**data, "calendar": TARGET}, blocking=True)
    assert calls[0].data["entity_id"] == TARGET


async def test_the_rights_of_the_users(hass: HomeAssistant, portal, hass_ws_client, hass_admin_user) -> None:
    coordinator = await setup(hass, entry_of(calendar=TARGET))
    calls = async_mock_service(hass, "calendar", "create_event")
    client = await hass_ws_client(hass)

    async def subscribe(entity_id: str = CALENDAR) -> dict:
        await client.send_json_auto_id({"type": f"{DOMAIN}/subscribe", "entity_id": entity_id})
        return await client.receive_json()

    assert (await subscribe("calendar.other"))["error"]["code"] == "not_found"
    hass_admin_user.groups = []
    hass_admin_user.mock_policy({"entities": {"entity_ids": {CALENDAR: {"read": True}}}})
    # Reads, but may not write in the family's calendar: the cards show no button, the action is refused.
    assert (await subscribe())["success"]
    assert (await client.receive_json())["event"]["can_add"] is False
    data = {"entity_id": CALENDAR, "event": coordinator.data[0].id}
    with pytest.raises(Unauthorized):
        await hass.services.async_call(
            DOMAIN, "add_to_calendar", data, blocking=True, context=Context(user_id=hass_admin_user.id)
        )
    hass_admin_user.mock_policy({})
    assert (await subscribe())["error"]["code"] == "unauthorized"
    assert not calls
    # An automation has no user.
    await hass.services.async_call(DOMAIN, "add_to_calendar", data, blocking=True, context=Context())
    assert len(calls) == 1


async def test_a_push_only_for_what_changes(hass: HomeAssistant, portal, hass_ws_client) -> None:
    coordinator = await setup(hass, entry_of())
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": f"{DOMAIN}/subscribe", "entity_id": CALENDAR})
    await client.receive_json()
    await client.receive_json()
    coordinator.async_update_listeners()
    await coordinator.async_refresh()
    portal.events = portal.events[:1]
    await coordinator.async_refresh()
    assert len((await client.receive_json())["event"]["outings"]) == 1


async def test_the_cards_follow_a_change_of_options(hass: HomeAssistant, portal, hass_ws_client) -> None:
    entry = entry_of()
    await setup(hass, entry)
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": f"{DOMAIN}/subscribe", "entity_id": CALENDAR})
    assert (await client.receive_json())["success"]
    assert (await client.receive_json())["event"]["radius"] == 20
    old = entry.runtime_data
    hass.config_entries.async_update_entry(entry, options={"radius": 3})
    assert await hass.config_entries.async_reload(entry.entry_id)
    assert (await client.receive_json())["event"]["radius"] == 3
    # The new place alone is followed, until the card leaves.
    assert not old._listeners
    followed = len(entry.runtime_data._listeners)
    await client.send_json_auto_id({"type": "unsubscribe_events", "subscription": 1})
    assert (await client.receive_json())["success"]
    assert len(entry.runtime_data._listeners) == followed - 1


async def test_a_card_ahead_of_the_place(hass: HomeAssistant, portal, hass_ws_client) -> None:
    entry = entry_of()
    await setup(hass, entry)
    await hass.config_entries.async_unload(entry.entry_id)
    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": f"{DOMAIN}/subscribe", "entity_id": CALENDAR})
    assert (await client.receive_json())["success"]
    assert await hass.config_entries.async_setup(entry.entry_id)
    assert (await client.receive_json())["event"]["outings"]


async def test_an_event_deleted_can_be_added_again(hass: HomeAssistant, portal, freezer) -> None:
    coordinator = await setup(hass, entry_of(calendar=TARGET))
    async_mock_service(hass, "calendar", "create_event")
    outing = next(o for o in coordinator.data if o.uid == "2")
    data = {"entity_id": CALENDAR, "event": outing.id}
    await hass.services.async_call(DOMAIN, "add_to_calendar", data, blocking=True)
    there = {"summary": outing.title, "start": outing.start.isoformat()}
    answer = {TARGET: {"events": []}}
    asked = async_mock_service(hass, "calendar", "get_events", response=answer, supports_response=SupportsResponse.ONLY)

    async def kept() -> bool:
        await coordinator.async_forget_removed()
        return outing.id in coordinator.added

    # Just added: some calendars take a while to show it. Without its calendar, nothing is known.
    assert await kept()
    freezer.tick(ADDED_GRACE * 2)
    assert await kept() and not asked
    hass.states.async_set(TARGET, "unavailable")
    assert await kept() and not asked
    hass.states.async_set(TARGET, "off")
    # There, renamed, or moved
    for found in (there, {**there, "summary": "Contes"}, {**there, "start": "2026-06-13T17:00:00+02:00"}):
        answer[TARGET]["events"] = [found]
        assert await kept()
    answer[TARGET]["events"] = [{"summary": "Dentiste", "start": "2026-06-13T09:00:00+02:00"}]
    assert not await kept()


async def test_what_was_known_stays_a_while(hass: HomeAssistant, portal, freezer) -> None:
    coordinator = await setup(hass, entry_of())
    portal.status = 503
    waits = []
    for _ in range(6):
        freezer.tick(coordinator.update_interval)
        await coordinator.async_refresh()
        waits.append(coordinator.update_interval / timedelta(minutes=30))
    assert waits == [1, 2, 4, 8, 12, 12]
    assert coordinator.last_update_success
    freezer.tick(timedelta(days=2))
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(CALENDAR).state == "unavailable"
    portal.status = 200
    await coordinator.async_refresh()
    assert coordinator.update_interval == UPDATE_INTERVAL


async def test_down_then_back(hass: HomeAssistant, portal) -> None:
    entry = entry_of()
    portal.status = 502
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY
    portal.status = 200
    await hass.config_entries.async_reload(entry.entry_id)
    assert entry.state is ConfigEntryState.LOADED
    assert await hass.config_entries.async_unload(entry.entry_id)


@pytest.mark.parametrize("body", [b"", b"<html>", b"[]", b'{"results": 1}'])
async def test_other_answers(hass: HomeAssistant, portal, body: bytes) -> None:
    portal.body = body
    entry = entry_of()
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_an_answer_too_large(hass: HomeAssistant, portal, monkeypatch) -> None:
    monkeypatch.setattr("custom_components.sorties_france.api.MAX_JSON", 100)
    entry = entry_of()
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY
    assert "too large" in entry.reason


async def test_the_place_is_not_logged(hass: HomeAssistant, caplog: pytest.LogCaptureFixture, socket_enabled) -> None:
    now = dt_util.now()
    home = 47.51, 1.54
    with pytest.raises(SortiesError) as raised:
        await SortiesApi(async_get_clientsession(hass), "http://127.0.0.1:9").async_events(*home, 20, now, now)
    told = "".join(traceback.format_exception(raised.value)) + caplog.text
    assert "47.51" not in told and "POINT" not in told


async def test_diagnostics_do_not_tell_where(hass: HomeAssistant, portal) -> None:
    entry = entry_of(calendar=TARGET)
    await setup(hass, entry)
    data = await async_get_config_entry_diagnostics(hass, entry)
    assert (data["outings"], data["long_runs"], data["has_calendar"]) == (18, 12, True)
    text = json.dumps(data)
    for secret in ("47.5", "Saint", "Salle", "family", "Contes"):
        assert secret not in text
