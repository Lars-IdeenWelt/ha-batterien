"""Findet Batterien, bestimmt den Typ und wertet den Stand aus."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
import math

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.start import async_at_started

from .const import (
    CONF_BATTERIES,
    CONF_EMPTY_BELOW,
    CONF_HIDDEN,
    CONF_QUANTITY,
    CONF_TYPE,
    DEFAULT_EMPTY_BELOW,
    NOT_REPLACEABLE,
)
from .library import Battery, BatteryLibrary, normalize


@dataclass(slots=True)
class BatteryItem:
    """Eine Batterie, wie Home Assistant sie meldet."""

    key: str
    entity_id: str
    device_id: str | None
    name: str
    model: tuple[str, str, str, str] | None
    library: Battery | None


class BatteryManager:
    """Hält alle Batterien und meldet Änderungen."""

    def __init__(
        self, hass: HomeAssistant, entry: ConfigEntry, library: BatteryLibrary
    ) -> None:
        self.hass = hass
        self.entry = entry
        self.library = library
        self.items: dict[str, BatteryItem] = {}
        self._listeners: set[Callable[[], None]] = set()
        self._unsub_states: Callable[[], None] | None = None

    @callback
    def async_start(self) -> None:
        """Beobachtet Geräte, Entitäten und Batteriestände."""
        self.discover()
        for event_type in (
            er.EVENT_ENTITY_REGISTRY_UPDATED,
            dr.EVENT_DEVICE_REGISTRY_UPDATED,
        ):
            self.entry.async_on_unload(
                self.hass.bus.async_listen(event_type, self._registry_changed)
            )
        self.entry.async_on_unload(async_at_started(self.hass, self._started))
        self.entry.async_on_unload(self._stop_states)

    @callback
    def _registry_changed(self, _event: Event) -> None:
        self.discover()

    @callback
    def _started(self, _hass: HomeAssistant) -> None:
        self.discover()

    @callback
    def _stop_states(self) -> None:
        if self._unsub_states:
            self._unsub_states()
            self._unsub_states = None

    @callback
    def discover(self) -> None:
        """Sucht alle Entitäten mit der Geräteklasse Batterie."""
        entities = er.async_get(self.hass)
        devices = dr.async_get(self.hass)
        found: list[tuple[str, er.RegistryEntry | None]] = []
        for entry in entities.entities.values():
            if (
                entry.domain in ("sensor", "binary_sensor")
                and (entry.device_class or entry.original_device_class) == "battery"
                and not entry.disabled_by
                and not entry.hidden_by
                and entry.platform != "battery_notes"
            ):
                found.append((entry.entity_id, entry))
        for state in self.hass.states.async_all(("sensor", "binary_sensor")):
            if state.attributes.get("device_class") == "battery" and not (
                entities.async_get(state.entity_id)
            ):
                found.append((state.entity_id, None))

        with_percent = {
            entry.device_id
            for entity_id, entry in found
            if entry and entry.device_id and entity_id.startswith("sensor.")
        }
        found = [
            (entity_id, entry)
            for entity_id, entry in found
            if entity_id.startswith("sensor.")
            or not entry
            or entry.device_id not in with_percent
        ]
        per_device = Counter(e.device_id for _, e in found if e and e.device_id)

        items: dict[str, BatteryItem] = {}
        for entity_id, entry in found:
            device = (
                devices.async_get(entry.device_id) if entry and entry.device_id else None
            )
            state = self.hass.states.get(entity_id)
            own_name = (entry and (entry.name or entry.original_name)) or (
                state.name if state else entity_id
            )
            name = own_name
            model = library = None
            if device:
                name = device.name_by_user or device.name or own_name
                if per_device[device.id] > 1:
                    name = f"{name} {own_name}"
                if device.manufacturer and device.model:
                    model = (
                        device.manufacturer,
                        device.model,
                        device.model_id or "",
                        device.hw_version or "",
                    )
                    library = self.library.find(*model)
            key = entry.id if entry else entity_id
            items[key] = BatteryItem(
                key, entity_id, device.id if device else None, name, model, library
            )
        self.items = items
        self._stop_states()
        if items:
            self._unsub_states = async_track_state_change_event(
                self.hass, [i.entity_id for i in items.values()], self._state_changed
            )
        self.notify()

    @callback
    def _state_changed(self, _event: Event) -> None:
        self.notify()

    @callback
    def notify(self) -> None:
        """Sagt den Sensoren Bescheid."""
        for listener in list(self._listeners):
            listener()

    @callback
    def async_add_listener(self, listener: Callable[[], None]) -> Callable[[], None]:
        """Meldet einen Zuhörer an."""
        self._listeners.add(listener)
        return lambda: self._listeners.discard(listener)

    def settings(self, key: str) -> dict:
        """Von Hand eingetragene Werte."""
        return self.entry.options.get(CONF_BATTERIES, {}).get(key, {})

    def detected(self, item: BatteryItem) -> Battery | None:
        """Automatisch erkannter Typ: Datenbank, sonst Angaben des Geräts."""
        if item.library:
            return item.library
        if state := self.hass.states.get(item.entity_id):
            attributes = state.attributes
            return normalize(
                attributes.get("battery_type") or attributes.get("battery_size"),
                attributes.get("battery_quantity"),
            )
        return None

    def battery(self, item: BatteryItem) -> Battery | None:
        """Gültiger Typ: Eingabe von Hand geht vor."""
        settings = self.settings(item.key)
        if settings.get(CONF_TYPE):
            return settings[CONF_TYPE], int(settings.get(CONF_QUANTITY, 1))
        return self.detected(item)

    @property
    def empty_below(self) -> int:
        """Grenze für leer."""
        return int(self.entry.options.get(CONF_EMPTY_BELOW, DEFAULT_EMPTY_BELOW))

    def twins(self, item: BatteryItem) -> list[BatteryItem]:
        """Andere Geräte mit demselben Modell."""
        return [
            i
            for i in self.items.values()
            if item.model and i.model == item.model and i.device_id != item.device_id
        ]

    @callback
    def async_set_battery(
        self, key: str, battery_type: str | None, quantity: int, all_same: bool
    ) -> None:
        """Speichert Typ und Anzahl. Ohne Typ gilt wieder der erkannte Wert."""
        item = self.items[key]
        entered = ((battery_type or "").strip(), quantity)
        batteries = dict(self.entry.options.get(CONF_BATTERIES, {}))
        for target in [item, *self.twins(item)] if all_same else [item]:
            settings: dict = {}
            if entered[0] and entered != self.detected(target):
                settings = {CONF_TYPE: entered[0], CONF_QUANTITY: quantity}
            if self.settings(target.key).get(CONF_HIDDEN):
                settings[CONF_HIDDEN] = True
            if settings:
                batteries[target.key] = settings
            else:
                batteries.pop(target.key, None)
        self.hass.config_entries.async_update_entry(
            self.entry, options={**self.entry.options, CONF_BATTERIES: batteries}
        )

    @callback
    def async_set_visible(self, keys: set[str]) -> None:
        """Speichert, welche Geräte in der Liste stehen."""
        batteries = dict(self.entry.options.get(CONF_BATTERIES, {}))
        for key in self.items:
            settings = dict(batteries.get(key, {}))
            settings.pop(CONF_HIDDEN, None)
            if key not in keys:
                settings[CONF_HIDDEN] = True
            if settings:
                batteries[key] = settings
            else:
                batteries.pop(key, None)
        self.hass.config_entries.async_update_entry(
            self.entry, options={**self.entry.options, CONF_BATTERIES: batteries}
        )

    def is_empty(self, item: BatteryItem) -> bool:
        """Ist die Batterie leer? Ohne gültigen Wert: nein."""
        state = self.hass.states.get(item.entity_id)
        if state is None:
            return False
        if item.entity_id.startswith("binary_sensor."):
            return state.state == "on"
        try:
            level = float(state.state)
        except ValueError:
            return False
        return math.isfinite(level) and level <= self.empty_below

    def visible(self) -> list[BatteryItem]:
        """Alle nicht ausgeblendeten Batterien."""
        return [
            i for i in self.items.values() if not self.settings(i.key).get(CONF_HIDDEN)
        ]

    def to_replace(self) -> list[BatteryItem]:
        """Leere Batterien, die man wechseln kann."""
        return [
            i
            for i in self.visible()
            if self.is_empty(i)
            and ((battery := self.battery(i)) is None or battery[0] not in NOT_REPLACEABLE)
        ]

    def shopping(self) -> dict[str, int]:
        """Benötigte Batterien, je Gerät und Typ nur einmal gezählt."""
        need: Counter[str] = Counter()
        seen: set[tuple[str, str]] = set()
        for item in self.to_replace():
            if not (battery := self.battery(item)):
                continue
            manual = bool(self.settings(item.key).get(CONF_TYPE))
            if not manual and item.device_id:
                if (item.device_id, battery[0]) in seen:
                    continue
                seen.add((item.device_id, battery[0]))
            need[battery[0]] += battery[1]
        return dict(sorted(need.items()))

    def card_items(self) -> list[dict]:
        """Daten für die Karte."""
        result = []
        for item in sorted(self.items.values(), key=lambda i: i.name.casefold()):
            battery = self.battery(item)
            detected = self.detected(item)
            result.append(
                {
                    "key": item.key,
                    "entity_id": item.entity_id,
                    "name": item.name,
                    "type": battery[0] if battery else None,
                    "quantity": battery[1] if battery else None,
                    "detected": f"{detected[1]}× {detected[0]}" if detected else None,
                    "same_model": len(self.twins(item)),
                    "hidden": bool(self.settings(item.key).get(CONF_HIDDEN)),
                }
            )
        return result
