"""Remote platform: power plus key presses."""

from __future__ import annotations

import asyncio
from collections.abc import Iterable
from typing import Any

from homeassistant.components.remote import ATTR_DELAY_SECS, ATTR_NUM_REPEATS, RemoteEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import VizioConfigEntry
from .entity import VizioEntity
from .vizaio import VizioError


async def async_setup_entry(
    hass: HomeAssistant, entry: VizioConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Add the remote."""
    async_add_entities(
        [VizioRemote(entry.runtime_data, entry.unique_id or entry.entry_id, entry.title)]
    )


class VizioRemote(VizioEntity, RemoteEntity):
    """Send keys to the TV; state follows the media player."""

    def __init__(self, coordinator, unique_id: str, title: str) -> None:
        super().__init__(coordinator, unique_id, title)
        self._attr_unique_id = unique_id

    @property
    def is_on(self) -> bool:
        return self.coordinator.data.is_on

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._run(self.coordinator.device.power_on())

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._run(self.coordinator.device.power_off())

    async def async_send_command(self, command: Iterable[str], **kwargs: Any) -> None:
        repeats = kwargs.get(ATTR_NUM_REPEATS, 1)
        delay = kwargs.get(ATTR_DELAY_SECS, 0.0)
        for _ in range(repeats):
            for key in command:
                await self._run(self.coordinator.device.send_key(key))
                if delay:
                    await asyncio.sleep(delay)

    async def _run(self, coro) -> None:
        try:
            await coro
        except VizioError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="command_failed"
            ) from err
        await self.coordinator.async_request_refresh()
