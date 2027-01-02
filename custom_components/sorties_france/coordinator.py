"""Reads the open data four times a day, and keeps which outings were added to a calendar."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Any

import voluptuous as vol
from homeassistant.components.calendar import DOMAIN as CALENDAR_DOMAIN
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_ENTITY_ID, CONF_LATITUDE, CONF_LONGITUDE, STATE_UNAVAILABLE
from homeassistant.core import Context, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import SortiesApi, SortiesError
from .const import (
    ADDED_CHECK,
    ADDED_GRACE,
    CONF_CALENDAR,
    CONF_DAYS,
    CONF_INTERESTS,
    CONF_KINDS,
    CONF_RADIUS,
    DEFAULT_DAYS,
    DEFAULT_RADIUS,
    DOMAIN,
    KEPT,
    RETRY_INTERVAL,
    UPDATE_INTERVAL,
)
from .markets import async_fetch_markets, async_fill_cities, merge_outings, osm_markets
from .outings import Outing, Taste, read

_LOGGER = logging.getLogger(__name__)

type SortiesConfigEntry = ConfigEntry[SortiesCoordinator]


def store_of(hass: HomeAssistant, entry_id: str) -> Store[dict[str, Any]]:
    """The outings added to a calendar."""
    return Store(hass, 1, f"{DOMAIN}.{entry_id}")


class SortiesCoordinator(DataUpdateCoordinator[list[Outing]]):
    """The outings around a place."""

    config_entry: SortiesConfigEntry

    def __init__(self, hass: HomeAssistant, entry: SortiesConfigEntry) -> None:
        super().__init__(hass, _LOGGER, config_entry=entry, name=DOMAIN, update_interval=UPDATE_INTERVAL)
        self.api = SortiesApi(async_get_clientsession(hass))
        self.home: tuple[float, float] = (entry.data[CONF_LATITUDE], entry.data[CONF_LONGITUDE])
        self.radius: float = entry.options.get(CONF_RADIUS, DEFAULT_RADIUS)
        # How far the outings were read: nearer than asked where there are too many.
        self.reach = self.radius
        self.days = int(entry.options.get(CONF_DAYS, DEFAULT_DAYS))
        self.taste = Taste.of(entry.options.get(CONF_KINDS, ()), entry.options.get(CONF_INTERESTS, ()))
        self.target: str | None = entry.options.get(CONF_CALENDAR) or None
        self._store = store_of(hass, entry.entry_id)
        # The outings added: which calendar, the title and the dates of the event there, and when it was added.
        self.added: dict[str, dict[str, str]] = {}
        self._adding = asyncio.Lock()
        self._checked_at: datetime | None = None
        self._read_at: datetime | None = None
        self._misses = 0
        self._market_cities: dict[tuple[float, float], tuple[str, str]] = {}

    async def async_load(self) -> None:
        """Read the outings added, those over forgotten."""
        now = dt_util.utcnow().isoformat()
        added = (await self._store.async_load() or {}).get("added", {})
        self.added = {key: event for key, event in added.items() if event["end"] > now}

    @callback
    def async_follow_time(self) -> None:
        """The outings of the day and of the weekend are counted again every hour."""

        @callback
        def _count(_: datetime) -> None:
            self.async_update_listeners()
            self.async_check_added()

        self.config_entry.async_on_unload(async_track_time_change(self.hass, _count, minute=0, second=5))

    async def _async_update_data(self) -> list[Outing]:
        start = dt_util.now()
        end = start.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=self.days + 1)
        try:
            events, reach = await self.api.async_events(*self.home, self.radius, start, end)
        except SortiesError as err:
            self._misses += 1
            self.update_interval = min(RETRY_INTERVAL * 2 ** min(self._misses - 1, 5), UPDATE_INTERVAL)
            if self._read_at is None or dt_util.utcnow() - self._read_at >= KEPT:
                raise UpdateFailed(f"The open data could not be read ({err})") from err
            _LOGGER.debug("%s: what was known is kept", err)
            return self.data
        self._misses = 0
        self._market_cities: dict[tuple[float, float], tuple[str, str]] = {}
        self.update_interval = UPDATE_INTERVAL
        self._read_at = dt_util.utcnow()
        self.reach = reach
        zone = dt_util.get_default_time_zone()
        session = async_get_clientsession(self.hass)
        market_elements = await async_fetch_markets(session, *self.home, reach)
        if market_elements:
            market_elements = await async_fill_cities(session, market_elements, self._market_cities)

        def _combine() -> list[Outing]:
            open_agenda = read(events, self.home, reach, start, end, self.taste)
            markets = osm_markets(market_elements, self.home, reach, start, end, zone, self.taste)
            return merge_outings(open_agenda, markets)

        return await self.hass.async_add_executor_job(_combine)

    @property
    def outings(self) -> list[Outing]:
        """The outings that are not over."""
        now = dt_util.utcnow()
        return [outing for outing in self.data or [] if outing.end > now]

    async def async_add(self, outing_id: str, calendar: str | None, context: Context) -> None:
        """Add an outing to a calendar, in the name of who asks, and remember it."""
        target = calendar or self.target
        if target is None:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="no_calendar")
        outing = next((o for o in self.data or [] if o.id == outing_id), None)
        if outing is None:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="unknown_outing")
        async with self._adding:
            if outing_id not in self.added:
                await self._async_create(outing, target, context)

    async def _async_create(self, outing: Outing, target: str, context: Context) -> None:
        about = "\n\n".join(part for part in (outing.about, outing.conditions, outing.url) if part)
        await self.hass.services.async_call(
            CALENDAR_DOMAIN,
            "create_event",
            {
                ATTR_ENTITY_ID: target,
                "summary": outing.title,
                "start_date_time": outing.start.isoformat(),
                "end_date_time": outing.end.isoformat(),
                "location": ", ".join(dict.fromkeys(part for part in (outing.place, outing.address) if part)),
                "description": about,
            },
            blocking=True,
            context=context,
        )
        self.added[outing.id] = {
            "calendar": target,
            "title": outing.title,
            "start": dt_util.as_utc(outing.start).isoformat(),
            "end": dt_util.as_utc(outing.end).isoformat(),
            "at": dt_util.utcnow().isoformat(),
        }
        await self._async_added_changed()

    async def _async_added_changed(self) -> None:
        await self._store.async_save({"added": self.added})
        self.async_update_listeners()

    @callback
    def async_check_added(self) -> None:
        """Look, in the background, whether the outings added are still in their calendar."""
        now = dt_util.utcnow()
        if not self.added or (self._checked_at and now - self._checked_at < ADDED_CHECK):
            return
        self._checked_at = now
        self.config_entry.async_create_background_task(self.hass, self.async_forget_removed(), f"{DOMAIN} added")

    async def async_forget_removed(self) -> None:
        """Forget the outings whose event was deleted from the calendar: they can be added again."""
        before = (dt_util.utcnow() - ADDED_GRACE).isoformat()
        gone = [
            key for key, event in list(self.added.items()) if event["at"] < before and await self._async_gone(event)
        ]
        if gone:
            self.added = {key: event for key, event in self.added.items() if key not in gone}
            await self._async_added_changed()

    async def _async_gone(self, event: dict[str, str]) -> bool:
        """Is the event no longer there? Not when nothing answers, nor when it was only moved or renamed."""
        target = event["calendar"]
        start, end = (datetime.fromisoformat(event[key]) for key in ("start", "end"))
        day = timedelta(days=1)
        state = self.hass.states.get(target)
        if state is None or state.state == STATE_UNAVAILABLE:
            return False
        try:
            answer = await self.hass.services.async_call(
                CALENDAR_DOMAIN,
                "get_events",
                {
                    ATTR_ENTITY_ID: target,
                    "start_date_time": (start - day).isoformat(),
                    "end_date_time": (end + day).isoformat(),
                },
                blocking=True,
                return_response=True,
            )
        except (HomeAssistantError, vol.Invalid) as err:
            _LOGGER.debug("The events added could not be looked for: %s", type(err).__name__)
            return False
        events = ((answer or {}).get(target) or {}).get("events")
        return events is not None and not any(
            found.get("summary") == event["title"] or dt_util.parse_datetime(str(found.get("start"))) == start
            for found in events
        )
