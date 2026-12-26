"""Reads the open data four times a day, and keeps which outings were added to a calendar."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any

from homeassistant.components.calendar import DOMAIN as CALENDAR_DOMAIN
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_ENTITY_ID, CONF_LATITUDE, CONF_LONGITUDE
from homeassistant.core import Context, HomeAssistant, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import SortiesApi, SortiesError
from .const import (
    CONF_CALENDAR,
    CONF_DAYS,
    CONF_RADIUS,
    DEFAULT_DAYS,
    DEFAULT_RADIUS,
    DOMAIN,
    KEPT,
    RETRY_INTERVAL,
    UPDATE_INTERVAL,
)
from .outings import Outing, read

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
        self.days = int(entry.options.get(CONF_DAYS, DEFAULT_DAYS))
        self.target: str | None = entry.options.get(CONF_CALENDAR) or None
        self._store = store_of(hass, entry.entry_id)
        # The outings added, with when they end.
        self.added: dict[str, str] = {}
        self._read_at: datetime | None = None
        self._misses = 0

    async def async_load(self) -> None:
        """Read the outings added, those over forgotten."""
        now = dt_util.utcnow().isoformat()
        added = (await self._store.async_load() or {}).get("added", {})
        self.added = {key: end for key, end in added.items() if end > now}

    @callback
    def async_follow_time(self) -> None:
        """The outings of the day and of the weekend are counted again every hour."""

        @callback
        def _count(_: datetime) -> None:
            self.async_update_listeners()

        self.config_entry.async_on_unload(async_track_time_change(self.hass, _count, minute=0, second=5))

    async def _async_update_data(self) -> list[Outing]:
        start = dt_util.now()
        end = start.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=self.days + 1)
        try:
            events = await self.api.async_events(*self.home, self.radius, start, end)
        except SortiesError as err:
            self._misses += 1
            self.update_interval = min(RETRY_INTERVAL * 2 ** min(self._misses - 1, 5), UPDATE_INTERVAL)
            if self._read_at is None or dt_util.utcnow() - self._read_at >= KEPT:
                raise UpdateFailed(f"The open data could not be read ({err})") from err
            _LOGGER.debug("%s: what was known is kept", err)
            return self.data
        self._misses = 0
        self.update_interval = UPDATE_INTERVAL
        self._read_at = dt_util.utcnow()
        return await self.hass.async_add_executor_job(read, events, self.home, self.radius, start, end)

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
        if outing_id in self.added:
            return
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
        self.added[outing_id] = dt_util.as_utc(outing.end).isoformat()
        await self._store.async_save({"added": self.added})
        self.async_update_listeners()
