"""Constants for the Sorties France integration."""

from __future__ import annotations

from datetime import timedelta
from typing import Final

DOMAIN: Final = "sorties_france"
VERSION: Final = "1.3.4"

# How far around the place, in kilometres, how many days ahead, and the calendar an outing is added to.
CONF_RADIUS: Final = "radius"
DEFAULT_RADIUS: Final = 20
MAX_RADIUS: Final = 60
CONF_DAYS: Final = "days"
DEFAULT_DAYS: Final = 14
MAX_DAYS: Final = 60
CONF_CALENDAR: Final = "calendar"
# What is looked for: the types of outings, and words. Neither: everything.
CONF_KINDS: Final = "kinds"
CONF_INTERESTS: Final = "interests"

UPDATE_INTERVAL: Final = timedelta(hours=6)
# After a failure: asked again sooner, then less and less often.
RETRY_INTERVAL: Final = timedelta(minutes=30)
# How long what was read stays shown while the open data does not answer.
KEPT: Final = timedelta(days=2)

# On more days than this within a week, an event is an exhibition or the like: on every day, it would hide the others.
LONG_RUN_DAYS: Final = 3
# How many outings the cards are given: past it, each day keeps its nearest ones.
MAX_SHOWN: Final = 1000

# Sent once a place is loaded, again after a change of its options: the cards that follow it take the new one.
SIGNAL_LOADED: Final = f"{DOMAIN}_loaded"
# An outing added is looked for in its calendar from then on (some take a while to show it), at most this often.
ADDED_GRACE: Final = timedelta(minutes=5)
ADDED_CHECK: Final = timedelta(minutes=1)

ATTR_EVENT: Final = "event"
ATTR_CALENDAR: Final = "calendar"
SERVICE_ADD: Final = "add_to_calendar"

FRONTEND_URL: Final = "/sorties_france_static"
CARD_FILENAME: Final = "sorties-card.js"
