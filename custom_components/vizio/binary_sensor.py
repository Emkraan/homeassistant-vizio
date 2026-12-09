"""Reachable: the one place a real network fault is visible, since off and unreachable look alike."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import VizioConfigEntry
from .entity import VizioEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: VizioConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Add the reachability sensor."""
    async_add_entities(
        [VizioReachable(entry.runtime_data, entry.unique_id or entry.entry_id, entry.title)]
    )


class VizioReachable(VizioEntity, BinarySensorEntity):
    """On while the TV answers on its SmartCast port."""

    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_translation_key = "reachable"

    def __init__(self, coordinator, unique_id: str, title: str) -> None:
        super().__init__(coordinator, unique_id, title)
        self._attr_unique_id = f"{unique_id}_reachable"

    @property
    def is_on(self) -> bool:
        return self.coordinator.data.reachable
