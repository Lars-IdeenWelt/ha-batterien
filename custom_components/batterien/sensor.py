"""Sensoren: Anzahl zu wechselnder Batterien und Einkaufsliste."""

from __future__ import annotations

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import BatterienConfigEntry
from .const import DOMAIN
from .manager import BatteryManager


async def async_setup_entry(
    hass: HomeAssistant,
    entry: BatterienConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Legt die Sensoren an."""
    async_add_entities([ReplaceSensor(entry), ShoppingSensor(entry)])


class BatterienSensor(SensorEntity):
    """Gemeinsame Basis."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, entry: BatterienConfigEntry) -> None:
        self.manager: BatteryManager = entry.runtime_data
        self._attr_unique_id = f"{entry.entry_id}_{self._attr_translation_key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="Batterien",
            entry_type=DeviceEntryType.SERVICE,
        )

    async def async_added_to_hass(self) -> None:
        """Auf Änderungen hören."""
        self.async_on_remove(
            self.manager.async_add_listener(self.async_write_ha_state)
        )


class ReplaceSensor(BatterienSensor):
    """Wie viele Geräte brauchen neue Batterien?"""

    _attr_translation_key = "replace"
    _attr_icon = "mdi:battery-alert"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _unrecorded_attributes = frozenset({"batteries"})

    @property
    def native_value(self) -> int:
        """Anzahl."""
        return len(self.manager.to_replace())

    @property
    def extra_state_attributes(self) -> dict:
        """Daten für die Karte."""
        return {
            "devices": [i.name for i in self.manager.to_replace()],
            "shopping": self.manager.shopping(),
            "empty_below": self.manager.empty_below,
            "half_below": self.manager.half_below,
            "batteries": self.manager.card_items(),
        }


class ShoppingSensor(BatterienSensor):
    """Welche Batterien werden gebraucht?"""

    _attr_translation_key = "shopping"
    _attr_icon = "mdi:cart"

    @property
    def native_value(self) -> str:
        """Zum Beispiel: 2× AAA, 1× CR2032."""
        text = ", ".join(f"{n}× {t}" for t, n in self.manager.shopping().items())
        return text[:255] or "–"
