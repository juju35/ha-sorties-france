"""The outings as a calendar, for Home Assistant's own, the calendar cards and the automations."""

from __future__ import annotations

from datetime import datetime

import voluptuous as vol
from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_platform
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import ATTR_CALENDAR, ATTR_EVENT, SERVICE_ADD
from .coordinator import SortiesConfigEntry
from .entity import SortiesEntity
from .outings import Outing


async def async_setup_entry(
    hass: HomeAssistant, entry: SortiesConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add the calendar and its action."""
    async_add_entities([SortiesCalendar(entry.runtime_data, "outings")])
    entity_platform.async_get_current_platform().async_register_entity_service(
        SERVICE_ADD,
        {vol.Required(ATTR_EVENT): cv.string, vol.Optional(ATTR_CALENDAR): cv.entity_domain("calendar")},
        _async_add,
    )


async def _async_add(entity: SortiesCalendar, call: ServiceCall) -> None:
    await entity.coordinator.async_add(call.data[ATTR_EVENT], call.data.get(ATTR_CALENDAR), call.context)


def _event(outing: Outing) -> CalendarEvent:
    return CalendarEvent(
        start=outing.start,
        end=outing.end,
        summary=outing.title,
        description="\n\n".join(part for part in (outing.about, outing.conditions, outing.url) if part),
        location=outing.place,
        uid=outing.id,
    )


class SortiesCalendar(SortiesEntity, CalendarEntity):
    """The outings on a few dates; the exhibitions, there every day, are for the cards only."""

    @property
    def event(self) -> CalendarEvent | None:
        """The outing under way, or the next one."""
        return next((_event(o) for o in self.coordinator.outings if not o.long_run), None)

    async def async_get_events(
        self, hass: HomeAssistant, start_date: datetime, end_date: datetime
    ) -> list[CalendarEvent]:
        """The outings between two instants."""
        return [
            _event(o)
            for o in self.coordinator.data or []
            if not o.long_run and o.end > start_date and o.start < end_date
        ]
