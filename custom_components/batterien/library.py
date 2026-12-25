"""Erkennt den Batterietyp anhand von Hersteller und Modell."""

from __future__ import annotations

from collections import defaultdict
import json
from pathlib import Path
from typing import Any

from .const import TYPE_BUILT_IN, TYPE_RECHARGEABLE, TYPE_SOLAR

TYPE_NAMES = {
    "rechargeable": TYPE_RECHARGEABLE,
    "irreplaceable": TYPE_BUILT_IN,
    "built in": TYPE_BUILT_IN,
    "solar": TYPE_SOLAR,
    "pp3": "9V",
    "9v": "9V",
    "cr123": "CR123A",
}
UNKNOWN_TYPES = {"", "manual", "other", "unknown", "no battery", "none"}

type Battery = tuple[str, int]


def normalize(battery_type: Any, quantity: Any) -> Battery | None:
    """Vereinheitlicht Typ und Anzahl, None wenn nicht brauchbar."""
    text = str(battery_type or "").strip()
    if text.casefold() in UNKNOWN_TYPES:
        return None
    try:
        count = max(1, int(quantity or 1))
    except (TypeError, ValueError):
        count = 1
    return TYPE_NAMES.get(text.casefold(), text), count


def _same(left: str | None, right: str | None) -> bool:
    return (left or "").casefold() == (right or "").casefold()


class BatteryLibrary:
    """Mitgelieferte Datenbank aus dem Projekt Battery Notes (MIT)."""

    def __init__(self, devices: list[dict[str, Any]]) -> None:
        self._devices: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for device in devices:
            self._devices[device["manufacturer"].casefold()].append(device)

    @classmethod
    def load(cls) -> BatteryLibrary:
        """Liest die Datenbank (blockierend)."""
        path = Path(__file__).parent / "library.json"
        return cls(json.loads(path.read_text(encoding="utf-8"))["devices"])

    def find(
        self,
        manufacturer: str | None,
        model: str | None,
        model_id: str | None = None,
        hw_version: str | None = None,
    ) -> Battery | None:
        """Sucht ein Gerät. Bei widersprüchlichen Treffern lieber None als raten."""
        if not manufacturer or not model:
            return None
        wanted = {"model_id": model_id, "hw_version": hw_version}
        best_score = -1
        best: list[dict[str, Any]] = []
        for device in self._devices.get(manufacturer.casefold(), []):
            name, own = device["model"].casefold(), model.casefold()
            if device.get("model_match_method") == "startswith":
                if not own.startswith(name):
                    continue
            elif own != name:
                continue
            fields = [key for key in wanted if device.get(key)]
            if any(not _same(device[key], wanted[key]) for key in fields):
                continue
            if len(fields) > best_score:
                best_score, best = len(fields), []
            if len(fields) == best_score:
                best.append(device)
        results = {
            normalize(d["battery_type"], d.get("battery_quantity")) for d in best
        }
        return results.pop() if len(results) == 1 else None
