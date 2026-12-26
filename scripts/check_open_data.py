#!/usr/bin/env python3
"""Does the real open data still answer as the integration reads it?

Reads the outings of a few big towns with the integration's own code and checks what the tests can only imitate: the
fields, their shapes, the filters on the place and the dates. Prints counts, no event. Needs Home Assistant installed.
"""

from __future__ import annotations

import asyncio
import json
import re
import sys
from collections import Counter
from datetime import timedelta
from pathlib import Path

import aiohttp
from homeassistant.util import dt as dt_util

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from custom_components.sorties_france.api import FIELDS, SortiesApi
from custom_components.sorties_france.outings import INTERESTS, Taste, _plain, between, nearest, read, weekend

TOWNS = {"Paris": (48.86, 2.35), "Lyon": (45.76, 4.84), "Toulouse": (43.60, 1.44)}
RADIUS = 20


async def main() -> int:
    """Read every town; returns how many problems were found."""
    problems = []
    zone = dt_util.get_time_zone("Europe/Paris")
    now = dt_util.now(zone)
    end = now + timedelta(days=14)
    async with aiohttp.ClientSession() as session:
        api = SortiesApi(session)
        await api.async_answers()
        for town, place in TOWNS.items():
            events, reach = await api.async_events(*place, RADIUS, now, end)
            outings = read(events, place, reach, now, end)
            days = weekend(now.date())
            shown = {
                "events": len(events),
                "reach": reach,
                "outings": len(outings),
                "weekend": len(between(outings, *days, now, zone)),
                "long runs": sum(o.long_run for o in outings),
                "with an age": sum(o.age_min is not None for o in outings),
                "with a page": sum(bool(o.url) for o in outings),
                "sent to the cards": len(nearest(outings, 1000, zone)),
                "kinds": dict(Counter(o.kind for o in outings).most_common()),
                "days": len({o.start.astimezone(zone).date() for o in outings}),
            }
            print(town, json.dumps(shown, ensure_ascii=False))
            # Which events each interest finds, and the words of the titles no type tells
            tastes = {name: Taste.of([], [name]) for name in INTERESTS}
            found = {name: len(read(events, place, reach, now, end, taste)) for name, taste in tastes.items()}
            print("  interests:", json.dumps(found, ensure_ascii=False))
            titles = {o.uid: o.title for o in outings if o.kind == "other"}.values()
            words = Counter(w for title in titles for w in set(re.findall(r"[a-z]{4,}", _plain(title))))
            print(f"  {len(titles)} events of no type:", json.dumps(words.most_common(60)))
            filled = {field: sum(event.get(field) not in (None, "", []) for event in events) for field in FIELDS}
            print("  filled:", json.dumps(filled))
            shapes = {field: Counter(type(event.get(field)).__name__ for event in events) for field in FIELDS}
            print("  shapes:", json.dumps({field: dict(shape) for field, shape in shapes.items()}))
            problems += [f"{town}: no event has {field}" for field in FIELDS if events and field not in events[0]]
            needed = ("uid", "title_fr", "timings", "location_coordinates", "canonicalurl")
            problems += [f"{town}: {field} is empty everywhere" for field in needed if events and not filled[field]]
            if not outings:
                problems.append(f"{town}: {len(events)} events, no outing")
    for problem in problems:
        print(f"::error::{problem}")
    return len(problems)


if __name__ == "__main__":
    sys.exit(1 if asyncio.run(main()) else 0)
