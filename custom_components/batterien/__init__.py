"""Batterien: Typ und Anzahl erkennen, eintragen und in einer Karte zeigen."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration

from .const import DOMAIN
from .library import BatteryLibrary
from .manager import BatteryManager

PLATFORMS = [Platform.SENSOR]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
CARD_URL = "/batterien_static/batterie-karte.js"

type BatterienConfigEntry = ConfigEntry[BatteryManager]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Stellt die Dashboard-Karte bereit."""
    integration = await async_get_integration(hass, DOMAIN)
    path = Path(__file__).parent / "frontend" / "batterie-karte.js"
    await hass.http.async_register_static_paths(
        [StaticPathConfig(CARD_URL, str(path), True)]
    )
    add_extra_js_url(hass, f"{CARD_URL}?v={integration.version}")
    return True


async def async_setup_entry(hass: HomeAssistant, entry: BatterienConfigEntry) -> bool:
    """Startet die Integration."""
    library = await hass.async_add_executor_job(BatteryLibrary.load)
    entry.runtime_data = BatteryManager(hass, entry, library)
    entry.runtime_data.async_start()
    entry.async_on_unload(entry.add_update_listener(_options_changed))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def _options_changed(hass: HomeAssistant, entry: BatterienConfigEntry) -> None:
    entry.runtime_data.notify()


async def async_unload_entry(hass: HomeAssistant, entry: BatterienConfigEntry) -> bool:
    """Beendet die Integration."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
