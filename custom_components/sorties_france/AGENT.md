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
- An event has several dates (`timings`): one Outing per date, its `id` is the event and the date.
- Cancelled, postponed and online events are left out. More than 3 days: `long_run`, in the cards only.
- Only an `https` page goes to the cards, which check it again.
- `add_to_calendar` calls `calendar.create_event` with the context of the caller, so their permissions apply.
- The cards follow one subscription per place and keep what was received between two views: a card filled late would move
  the page (`test/scroll.test.mjs`).

## Release
The version is in `manifest.json`, `const.py` and `SORTIES_CARD_VERSION`; see `CLAUDE.md`.
