# Sorties France Integration — Agent Context

## Purpose
The public events around a place in France, as a calendar and cards. Reads the open data of OpenAgenda (dataset
`evenements-publics-openagenda` of public.opendatasoft.com, API v2.1, no key), no dependency. Ships its own Lovelace
cards, served by the integration.

## Architecture

```
custom_components/sorties_france/
├── __init__.py        # Setup; serves the cards; forgets the outings added when a place is removed
├── api.py             # SortiesApi: the REST client, its errors, bounded answers and pages
├── outings.py         # Pure functions: one Outing per date, its kind, the weekend, between two days
├── coordinator.py     # SortiesCoordinator (entry.runtime_data): reads every 6 hours, keeps the outings added (Store)
├── entity.py          # The device and the names the entities share
├── calendar.py        # The outings as a calendar; the action add_to_calendar
├── sensor.py          # How many are left today and this weekend
├── websocket.py       # sorties_france/subscribe: what the cards show
├── config_flow.py     # Name and place, reconfigure, options (distance, days, calendar)
├── diagnostics.py     # Settings and counts, no place
├── const.py           # Constants, VERSION
└── frontend/sorties-card.js   # Assembled from src/sorties-card/, not committed
```

## Rules
- The place is rounded to 2 decimals before it is sent; errors of aiohttp hold the address asked: `api.py` replaces
  them (`from None`).
- More than 1,500 events around: they are read within a shorter distance (`reach`, what the cards say), all of them.
- An event has several dates (`timings`): one Outing per date, its `id` is the event and the date.
- Cancelled, postponed and online events are left out. More than 3 days within a week: `long_run`, in the cards only.
- `scripts/check_open_data.py` reads the real open data (Open data workflow: every week, and when the reading changes).
- Only an `https` page goes to the cards, which check it again.
- The types and interests chosen (`Taste`) are applied at the reading: what is left out is nowhere. The cards then filter by type on their own.
- A type is a word list (`KINDS`), as is an interest (`INTERESTS`); a new type needs its name in every translation, card and integration, and in `KINDS` of `outing-data.js` (tests check it).
- `add_to_calendar` calls `calendar.create_event` with the context of the caller, so their permissions apply.
- `sorties_france/subscribe` follows the place across the reloads of its entry (`SIGNAL_LOADED`): each has its own coordinator.
- An outing added is looked for in its calendar (`async_check_added`): deleted there, it can be added again.
- The cards follow one subscription per place and keep what was received between two views: a card filled late would move
  the page (`test/scroll.test.mjs`).

## Release
The version is in `manifest.json`, `const.py` and `SORTIES_CARD_VERSION`; see `CLAUDE.md`.
