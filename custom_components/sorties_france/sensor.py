"""How many outings today and this weekend."""

from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .coordinator import SortiesConfigEntry
from .entity import SortiesEntity
from .outings import between, weekend


async def async_setup_entry(
    hass: HomeAssistant, entry: SortiesConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add the counts."""
    async_add_entities(SortiesCount(entry.runtime_data, key) for key in ("today", "weekend"))


class SortiesCount(SortiesEntity, SensorEntity):
    """The outings of some days that are not over, the exhibitions left out."""

    @property
    def native_value(self) -> int:
        """Their number."""
        now = dt_util.now()
        today = now.date()
        days = weekend(today) if self._key == "weekend" else (today, today)
        return len(between(self.coordinator.data or [], *days, now, now.tzinfo or dt_util.UTC))
