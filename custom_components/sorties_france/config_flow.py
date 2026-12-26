"""Config flow: the place, then how far, how many days ahead and which calendar the outings are added to."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow, OptionsFlowWithReload
from homeassistant.const import CONF_LATITUDE, CONF_LOCATION, CONF_LONGITUDE, CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    EntityFilterSelectorConfig,
    EntitySelector,
    EntitySelectorConfig,
    LocationSelector,
    LocationSelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
)

from .api import SortiesApi, SortiesError
from .const import (
    CONF_CALENDAR,
    CONF_DAYS,
    CONF_INTERESTS,
    CONF_KINDS,
    CONF_RADIUS,
    DEFAULT_DAYS,
    DEFAULT_RADIUS,
    DOMAIN,
    MAX_DAYS,
    MAX_RADIUS,
)
from .outings import INTERESTS, KIND_NAMES

_LOGGER = logging.getLogger(__name__)

PLACE_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_NAME): TextSelector(),
        vol.Required(CONF_LOCATION): LocationSelector(LocationSelectorConfig(radius=False)),
    }
)


def _number(low: int, high: int, unit: str | None = None) -> NumberSelector:
    config = NumberSelectorConfig(min=low, max=high, step=1, mode=NumberSelectorMode.SLIDER)
    if unit:
        config["unit_of_measurement"] = unit
    return NumberSelector(config)


OPTIONS_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_RADIUS, default=DEFAULT_RADIUS): _number(1, MAX_RADIUS, "km"),
        vol.Required(CONF_DAYS, default=DEFAULT_DAYS): _number(3, MAX_DAYS),
        vol.Optional(CONF_KINDS, default=[]): SelectSelector(
            SelectSelectorConfig(
                options=list(KIND_NAMES), multiple=True, mode=SelectSelectorMode.DROPDOWN, translation_key="kinds"
            )
        ),
        vol.Optional(CONF_INTERESTS, default=[]): SelectSelector(
            SelectSelectorConfig(
                options=list(INTERESTS), multiple=True, custom_value=True, mode=SelectSelectorMode.DROPDOWN
            )
        ),
        vol.Optional(CONF_CALENDAR): EntitySelector(
            # Only the calendars an event can be written in: not the one of the outings, nor those read only
            EntitySelectorConfig(
                filter=EntityFilterSelectorConfig(
                    domain="calendar", supported_features=["calendar.CalendarEntityFeature.CREATE_EVENT"]
                )
            )
        ),
    }
)


class SortiesConfigFlow(ConfigFlow, domain=DOMAIN):
    """Add a place."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """The distance, the days and the calendar."""
        return SortiesOptionsFlow()

    async def _async_check(self) -> dict[str, str]:
        """Does the open data answer?"""
        try:
            await SortiesApi(async_get_clientsession(self.hass)).async_answers()
        except SortiesError as err:
            _LOGGER.debug("Open data: %s", err)
            return {"base": "cannot_connect"}
        return {}

    def _form(self, step: str, name: str, place: dict[str, float], errors: dict[str, str]) -> ConfigFlowResult:
        suggested = {CONF_NAME: name, CONF_LOCATION: place}
        return self.async_show_form(
            step_id=step,
            data_schema=self.add_suggested_values_to_schema(PLACE_SCHEMA, suggested),
            errors=errors,
        )

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """The place: the home, unless another one is chosen."""
        errors: dict[str, str] = {}
        config = self.hass.config
        place = {CONF_LATITUDE: config.latitude, CONF_LONGITUDE: config.longitude}
        name = "Sorties"
        if user_input is not None:
            name = user_input[CONF_NAME].strip() or name
            place = {key: user_input[CONF_LOCATION][key] for key in place}
            self._async_abort_entries_match(place)
            errors = await self._async_check()
            if not errors:
                return self.async_create_entry(title=name, data=place)
        return self._form("user", name, place, errors)

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Another place."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        place, name = dict(entry.data), entry.title
        if user_input is not None:
            name = user_input[CONF_NAME].strip() or name
            place = {key: user_input[CONF_LOCATION][key] for key in (CONF_LATITUDE, CONF_LONGITUDE)}
            errors = await self._async_check()
            if not errors:
                return self.async_update_reload_and_abort(entry, title=name, data=place)
        return self._form("reconfigure", name, place, errors)


class SortiesOptionsFlow(OptionsFlowWithReload):
    """The distance, the days and the calendar."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """What is looked for, and where it is written down."""
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(OPTIONS_SCHEMA, self.config_entry.options),
        )
