"""A small client for the public events of OpenAgenda, published as open data. No key is needed."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any

import aiohttp

URL = "https://public.opendatasoft.com/api/explore/v2.1/catalog/datasets/evenements-publics-openagenda"
TIMEOUT = aiohttp.ClientTimeout(total=60)
MAX_JSON = 15 * 1024 * 1024
PAGE_SIZE = 100
# A big city has thousands of events: the ones ending first are read.
MAX_PAGES = 15
# Two decimals are about a kilometre: the home itself is not told. The margin makes up for it, the distances are worked
# out here.
PLACE_DECIMALS = 2
PLACE_MARGIN = 1
FIELDS = (
    "uid",
    "title_fr",
    "description_fr",
    "conditions_fr",
    "keywords_fr",
    "canonicalurl",
    "timings",
    "firstdate_begin",
    "firstdate_end",
    "location_coordinates",
    "location_name",
    "location_address",
    "location_city",
    "age_min",
    "age_max",
    "status",
    "attendancemode",
)


class SortiesError(Exception):
    """The open data could not be read."""


def _date(when: datetime) -> str:
    return f"date'{when.astimezone(UTC):%Y-%m-%dT%H:%M:%SZ}'"


class SortiesApi:
    """The question the integration asks."""

    def __init__(self, session: aiohttp.ClientSession, url: str = URL) -> None:
        self._session = session
        self._url = url

    async def _async_page(self, params: dict[str, str]) -> dict[str, Any]:
        # The errors of aiohttp hold the address asked, with where the home is: none goes further.
        try:
            async with self._session.get(f"{self._url}/records", params=params, timeout=TIMEOUT) as answer:
                if answer.status != 200:
                    raise SortiesError(f"HTTP {answer.status}")
                body = bytearray()
                async for chunk in answer.content.iter_chunked(65536):
                    body += chunk
                    if len(body) > MAX_JSON:
                        raise SortiesError("the answer is too large")
        except TimeoutError:
            raise SortiesError("no answer in time") from None
        except aiohttp.ClientError as err:
            raise SortiesError(type(err).__name__) from None
        try:
            data = json.loads(body)
        except ValueError:
            raise SortiesError("the answer is not JSON") from None
        if not isinstance(data, dict) or not isinstance(data.get("results"), list):
            raise SortiesError("unexpected answer")
        return data

    async def async_events(
        self, latitude: float, longitude: float, radius: float, start: datetime, end: datetime, pages: int = MAX_PAGES
    ) -> list[dict[str, Any]]:
        """The events around a place between two instants, those ending first first."""
        point = f"geom'POINT({longitude:.{PLACE_DECIMALS}f} {latitude:.{PLACE_DECIMALS}f})'"
        params = {
            "select": ",".join(FIELDS),
            "where": f"within_distance(location_coordinates, {point}, {radius + PLACE_MARGIN:g}km)"
            f" and lastdate_end >= {_date(start)} and firstdate_begin <= {_date(end)}",
            "order_by": "lastdate_end",
            "limit": str(PAGE_SIZE),
        }
        events: list[dict[str, Any]] = []
        for page in range(pages):
            answer = await self._async_page({**params, "offset": str(page * PAGE_SIZE)})
            events += [item for item in answer["results"] if isinstance(item, dict)]
            if len(answer["results"]) < PAGE_SIZE:
                break
        return events
