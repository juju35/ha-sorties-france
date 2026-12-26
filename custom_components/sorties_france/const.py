"""Constants for the Sorties France integration."""

from __future__ import annotations

from datetime import timedelta
from typing import Final

DOMAIN: Final = "sorties_france"
VERSION: Final = "1.0.0"

# How far around the place, in kilometres, how many days ahead, and the calendar an outing is added to.
CONF_RADIUS: Final = "radius"
DEFAULT_RADIUS: Final = 20
MAX_RADIUS: Final = 60
CONF_DAYS: Final = "days"
DEFAULT_DAYS: Final = 14
MAX_DAYS: Final = 60
CONF_CALENDAR: Final = "calendar"

UPDATE_INTERVAL: Final = timedelta(hours=6)
# After a failure: asked again sooner, then less and less often.
RETRY_INTERVAL: Final = timedelta(minutes=30)
# How long what was read stays shown while the open data does not answer.
KEPT: Final = timedelta(days=2)

# An event on more days than this is an exhibition or the like: on every day, it would hide the others.
LONG_RUN_DAYS: Final = 3
# How many outings the cards are given.
MAX_SHOWN: Final = 600

ATTR_EVENT: Final = "event"
ATTR_CALENDAR: Final = "calendar"
SERVICE_ADD: Final = "add_to_calendar"

FRONTEND_URL: Final = "/sorties_france_static"
CARD_FILENAME: Final = "sorties-card.js"
