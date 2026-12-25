"""Einrichtung und Einstellungen über die Oberfläche."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import (
    COMMON_TYPES,
    CONF_BATTERIES,
    CONF_EMPTY_BELOW,
    CONF_HIDDEN,
    CONF_QUANTITY,
    CONF_TYPE,
    DOMAIN,
)
from .library import Battery
from .manager import BatteryItem, BatteryManager

CONF_BATTERY = "battery"
CONF_ALL_SAME = "all_same"
CONF_VISIBLE = "visible"


def _label(battery: Battery | None) -> str:
    return f"{battery[1]}× {battery[0]}" if battery else "?"


def _number(minimum: int, maximum: int, unit: str | None = None):
    config = selector.NumberSelectorConfig(
        min=minimum, max=maximum, step=1, mode=selector.NumberSelectorMode.BOX
    )
    if unit:
        config["unit_of_measurement"] = unit
    return vol.All(selector.NumberSelector(config), vol.Coerce(int))


class BatterienConfigFlow(ConfigFlow, domain=DOMAIN):
    """Einmalige Einrichtung."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Nur bestätigen, der Rest wird erkannt."""
        if user_input is not None:
            return self.async_create_entry(title="Batterien", data={})
        return self.async_show_form(step_id="user")

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Einstellungen."""
        return BatterienOptionsFlow()


class BatterienOptionsFlow(OptionsFlow):
    """Geräte auswählen und Batterien eintragen."""

    _key: str

    @property
    def _manager(self) -> BatteryManager:
        return self.config_entry.runtime_data

    def _save(self, changes: dict[str, Any]) -> None:
        """Sofort speichern, damit mehrere Geräte nacheinander gehen."""
        self.hass.config_entries.async_update_entry(
            self.config_entry, options={**self.config_entry.options, **changes}
        )

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Menü."""
        if getattr(self.config_entry, "runtime_data", None) is None:
            return self.async_abort(reason="not_loaded")
        items = self._manager.items.values()
        missing = sum(self._manager.battery(i) is None for i in items)
        options = ["select", "battery"] if items else []
        options += ["limits", "finish"]
        return self.async_show_menu(
            step_id="init",
            menu_options=options,
            description_placeholders={
                "total": str(len(items)),
                "missing": str(missing),
            },
        )

    async def async_step_select(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Welche Geräte stehen in der Liste?"""
        if user_input is not None:
            self._manager.async_set_visible(set(user_input[CONF_VISIBLE]))
            return await self.async_step_init()
        items = sorted(self._manager.items.values(), key=lambda i: i.name.casefold())
        return self.async_show_form(
            step_id="select",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_VISIBLE, default=[i.key for i in self._manager.visible()]
                    ): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=[
                                selector.SelectOptionDict(
                                    value=i.key,
                                    label=f"{i.name} – {_label(self._manager.battery(i))}",
                                )
                                for i in items
                            ],
                            multiple=True,
                            mode=selector.SelectSelectorMode.LIST,
                        )
                    )
                }
            ),
        )

    async def async_step_battery(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Gerät auswählen, unbekannte zuerst."""
        if user_input is not None:
            self._key = user_input[CONF_BATTERY]
            return await self.async_step_edit()
        items = sorted(
            self._manager.items.values(),
            key=lambda i: (self._manager.battery(i) is not None, i.name.casefold()),
        )
        options = [
            selector.SelectOptionDict(
                value=i.key, label=f"{i.name} – {_label(self._manager.battery(i))}"
            )
            for i in items
        ]
        return self.async_show_form(
            step_id="battery",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_BATTERY): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=options,
                            mode=selector.SelectSelectorMode.DROPDOWN,
                        )
                    )
                }
            ),
        )

    def _twins(self, item: BatteryItem) -> list[BatteryItem]:
        """Andere Geräte mit demselben Modell."""
        return [
            i
            for i in self._manager.items.values()
            if item.model and i.model == item.model and i.device_id != item.device_id
        ]

    async def async_step_edit(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Typ und Anzahl eintragen."""
        manager = self._manager
        if (item := manager.items.get(self._key)) is None:
            return await self.async_step_init()
        twins = self._twins(item)

        if user_input is not None:
            batteries = dict(self.config_entry.options.get(CONF_BATTERIES, {}))
            battery_type = (user_input.get(CONF_TYPE) or "").strip()
            entered = (battery_type, user_input[CONF_QUANTITY])
            targets = [item, *twins] if user_input.get(CONF_ALL_SAME) else [item]
            for target in targets:
                settings: dict[str, Any] = {}
                if battery_type and entered != manager.detected(target):
                    settings = {CONF_TYPE: entered[0], CONF_QUANTITY: entered[1]}
                if manager.settings(target.key).get(CONF_HIDDEN):
                    settings[CONF_HIDDEN] = True
                if settings:
                    batteries[target.key] = settings
                else:
                    batteries.pop(target.key, None)
            self._save({CONF_BATTERIES: batteries})
            return await self.async_step_init()

        battery = manager.battery(item)
        fields: dict[Any, Any] = {
            vol.Optional(
                CONF_TYPE,
                description={"suggested_value": battery[0] if battery else None},
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=COMMON_TYPES,
                    custom_value=True,
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            ),
            vol.Required(
                CONF_QUANTITY, default=battery[1] if battery else 1
            ): _number(1, 50),
        }
        if twins:
            fields[vol.Required(CONF_ALL_SAME, default=True)] = (
                selector.BooleanSelector()
            )
        return self.async_show_form(
            step_id="edit",
            data_schema=vol.Schema(fields),
            description_placeholders={
                "name": item.name,
                "model": " ".join(item.model[:2]) if item.model else "–",
                "detected": _label(manager.detected(item)),
            },
        )

    async def async_step_limits(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ab wann gilt eine Batterie als leer?"""
        if user_input is not None:
            self._save(user_input)
            return await self.async_step_init()
        return self.async_show_form(
            step_id="limits",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_EMPTY_BELOW, default=self._manager.empty_below
                    ): _number(0, 99, "%")
                }
            ),
        )

    async def async_step_finish(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Fertig, alles ist schon gespeichert."""
        return self.async_create_entry(data=dict(self.config_entry.options))
