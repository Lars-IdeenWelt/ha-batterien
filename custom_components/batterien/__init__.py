"""Batterien: Typ und Anzahl erkennen, eintragen und in einer Karte zeigen."""

from __future__ import annotations

from pathlib import Path

from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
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
    websocket_api.async_register_command(hass, _websocket_select)
    websocket_api.async_register_command(hass, _websocket_set_battery)
    return True


@websocket_api.websocket_command(
    {
        vol.Required("type"): "batterien/select",
        vol.Required("visible"): [str],
    }
)
@websocket_api.require_admin
@callback
def _websocket_select(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Auswahl aus der Karte speichern."""
    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    if not entries:
        connection.send_error(msg["id"], "not_loaded", "Integration nicht geladen")
        return
    entries[0].runtime_data.async_set_visible(set(msg["visible"]))
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): "batterien/set_battery",
        vol.Required("key"): str,
        vol.Optional("battery_type"): vol.Any(None, vol.All(str, vol.Length(max=60))),
        vol.Required("quantity"): vol.All(int, vol.Range(min=1, max=50)),
        vol.Optional("all_same", default=False): bool,
    }
)
@websocket_api.require_admin
@callback
def _websocket_set_battery(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Typ und Anzahl aus der Karte speichern."""
    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    if not entries or msg["key"] not in entries[0].runtime_data.items:
        connection.send_error(msg["id"], "not_found", "Gerät nicht gefunden")
        return
    entries[0].runtime_data.async_set_battery(
        msg["key"], msg.get("battery_type"), msg["quantity"], msg["all_same"]
    )
    connection.send_result(msg["id"])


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
