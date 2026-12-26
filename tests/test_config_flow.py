"""Adding and changing a place."""

from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from custom_components.sorties_france.const import DOMAIN

from .common import HOME, entry_of, setup


def form(name: str = "Chez nous", **more: float) -> dict:
    return {"name": name, "location": {**HOME, **more}}


async def test_a_place_is_added(hass: HomeAssistant, portal) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    suggested = [key.description["suggested_value"] for key in result["data_schema"].schema]
    assert suggested == ["Sorties", {"latitude": hass.config.latitude, "longitude": hass.config.longitude}]
    result = await hass.config_entries.flow.async_configure(result["flow_id"], form())
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert (result["title"], result["data"]) == ("Chez nous", HOME)
    again = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER}, data=form())
    assert again["reason"] == "already_configured"


async def test_no_answer_is_told(hass: HomeAssistant, portal) -> None:
    portal.status = 500
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER}, data=form())
    assert result["errors"] == {"base": "cannot_connect"}
    portal.status = 200
    result = await hass.config_entries.flow.async_configure(result["flow_id"], form(" "))
    await hass.async_block_till_done()
    assert result["title"] == "Sorties"


async def test_another_place(hass: HomeAssistant, portal) -> None:
    entry = entry_of()
    await setup(hass, entry)
    result = await entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], form("Vacances", latitude=48.0))
    await hass.async_block_till_done()
    assert result["reason"] == "reconfigure_successful"
    assert (entry.title, entry.data["latitude"]) == ("Vacances", 48.0)


async def test_the_options(hass: HomeAssistant, portal) -> None:
    entry = entry_of()
    await setup(hass, entry)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    chosen = {
        "radius": 5,
        "days": 30,
        "calendar": "calendar.family",
        "kinds": ["music"],
        "interests": ["jardinage", "producteurs"],
    }
    await hass.config_entries.options.async_configure(result["flow_id"], chosen)
    await hass.async_block_till_done()
    coordinator = entry.runtime_data
    assert (coordinator.radius, coordinator.days, coordinator.target) == (5, 30, "calendar.family")
    # The concert, and the market by one's own word.
    assert {outing.uid for outing in coordinator.data} == {"1", "3"}
    assert ", 6km)" in portal.requests[-1]["where"]
