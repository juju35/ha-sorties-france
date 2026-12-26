"""A small open data portal, served over HTTP, shared by the tests. Everything in it is invented."""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from typing import Any

from aiohttp import web
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.sorties_france.const import DOMAIN

HOME = {"latitude": 47.512345, "longitude": 1.543219}
# A Wednesday.
NOW = "2026-06-10T10:00:00+02:00"


def slot(day: int, hour: int, hours: int = 1) -> dict[str, str]:
    """A date of June 2026, as OpenAgenda writes it."""
    start = datetime.fromisoformat(f"2026-06-{day:02}T{hour:02}:00:00+02:00")
    return {"begin": start.isoformat(), "end": (start + timedelta(hours=hours)).isoformat()}


def event(uid: str, title: str, *slots: dict[str, str], north: float = 0.02, **more: Any) -> dict[str, Any]:
    """An event of the open data, whose lists and states are JSON in a text."""
    return {
        "uid": uid,
        "title_fr": title,
        "description_fr": "Une sortie",
        "conditions_fr": None,
        "keywords_fr": None,
        "canonicalurl": f"https://openagenda.com/exemple/events/{uid}",
        "timings": json.dumps(list(slots)),
        "firstdate_begin": slots[0]["begin"] if slots else None,
        "firstdate_end": slots[0]["end"] if slots else None,
        "location_coordinates": {"lon": HOME["longitude"], "lat": HOME["latitude"] + north},
        "location_name": "Salle des fêtes",
        "location_address": "1 place de la Mairie, Saint-Exemple",
        "location_city": "Saint-Exemple",
        "age_min": None,
        "age_max": None,
        "status": json.dumps({"id": 1, "label": {"fr": "Programmé"}}),
        "attendancemode": json.dumps({"id": 1, "label": {"fr": "Sur place"}}),
        **more,
    }


def events() -> list[dict[str, Any]]:
    """What is on around the home."""
    return [
        event("1", "Marché des producteurs", slot(13, 9, 4), age_min=0, age_max=99),
        event("2", "Contes sous l'arbre", slot(13, 15), slot(14, 15), age_min=4, age_max=10, north=0.05),
        event("3", "Concert de l'harmonie", slot(10, 20, 2), slot(20, 20, 2)),
        event("4", "Exposition de cartes", *(slot(day, 10, 8) for day in range(8, 22))),
        event("5", "Trop loin", slot(13, 9), north=0.5),
        event("6", "Annulé", slot(13, 9), status=json.dumps({"id": 6})),
        event("7", "En ligne", slot(13, 9), attendancemode=json.dumps({"id": 2})),
        event("8", "Complet", slot(14, 18), status=json.dumps({"id": 5}), canonicalurl="javascript:alert(1)"),
        event("9", "Déjà fini", slot(9, 9)),
        {"uid": "10", "title_fr": "Sans rien"},
    ]


class Portal:
    """What the portal answers, and what it was asked."""

    def __init__(self) -> None:
        self.events = events()
        self.status = 200
        self.body: bytes | None = None
        self.requests: list[dict[str, str]] = []
        # What is around, from the question asked; everything unless told.
        self.near = lambda query: self.events

    def app(self) -> web.Application:
        app = web.Application()
        app.router.add_get("/records", self.handle)
        return app

    async def handle(self, request: web.Request) -> web.Response:
        query = dict(request.query)
        self.requests.append(query)
        if self.status != 200 or self.body is not None:
            return web.Response(status=self.status, body=self.body)
        first, size = int(query.get("offset", 0)), int(query["limit"])
        found = self.near(query)
        return web.json_response({"total_count": len(found), "results": found[first : first + size]})


def entry_of(entry_id: str = "home", **options: Any) -> MockConfigEntry:
    """A place's entry."""
    return MockConfigEntry(domain=DOMAIN, title="Sorties", entry_id=entry_id, data=dict(HOME), options=options)


async def setup(hass: HomeAssistant, entry: MockConfigEntry) -> Any:
    """Add the entry and load it; returns its coordinator."""
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry.runtime_data
