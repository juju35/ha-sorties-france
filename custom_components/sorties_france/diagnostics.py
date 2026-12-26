"""Diagnostics: what is known, without the place."""

from __future__ import annotations

from collections import Counter
from typing import Any

from homeassistant.core import HomeAssistant

from .const import VERSION
from .coordinator import SortiesConfigEntry


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: SortiesConfigEntry) -> dict[str, Any]:
    """The settings and the counts. No coordinates, title, venue or calendar: they tell where the home is."""
    coordinator = entry.runtime_data
    outings = coordinator.data or []
    return {
        "version": VERSION,
        "last_update_success": coordinator.last_update_success,
        "last_error": type(coordinator.last_exception).__name__ if coordinator.last_exception else None,
        "radius": coordinator.radius,
        "reach": coordinator.reach,
        "days": coordinator.days,
        "has_calendar": coordinator.target is not None,
        "chosen_kinds": sorted(coordinator.taste.kinds),
        "interests": len(coordinator.taste.interests),
        "outings": len(outings),
        "long_runs": sum(outing.long_run for outing in outings),
        "with_an_age": sum(outing.age_min is not None for outing in outings),
        "kinds": dict(Counter(outing.kind for outing in outings)),
        "added": len(coordinator.added),
    }
