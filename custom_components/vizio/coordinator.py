"""Coordinator: one TCP probe plus one state poll, and never an unavailable entity.

The core integration raises when the TV cannot be reached, which leaves the config entry
in setup_retry and every entity unavailable. A VIZIO TV that is off drops off the network,
so that is the normal case, not a fault. This coordinator models it as state: the data
simply says ``reachable=False, is_on=False``. Only rejected credentials raise.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from dataclasses import dataclass

from aiohttp import ClientError
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .const import (
    DEFAULT_PORTS,
    DOMAIN,
    POLL_INTERVAL,
    PROBE_INTERVAL,
    PROBE_TIMEOUT,
    VIZIO_AUDIO_SETTINGS,
    VIZIO_MUTE,
    VIZIO_MUTE_ON,
    VIZIO_SOUND_MODE,
    VIZIO_VOLUME,
)
from .vizaio import (
    AppConfig,
    Vizio,
    VizioAuthError,
    VizioError,
    is_app_input,
)
from .vizaio.apps import BUNDLED_APPS, NO_APP_RUNNING, UNKNOWN_APP, find_app_name

_LOGGER = logging.getLogger(__name__)

type VizioConfigEntry = ConfigEntry[VizioCoordinator]


@dataclass(frozen=True)
class VizioData:
    """One snapshot of the device. Lists survive a power-off so the UI keeps its choices."""

    reachable: bool
    is_on: bool
    volume: int | None = None
    muted: bool | None = None
    sound_mode: str | None = None
    sound_mode_list: tuple[str, ...] = ()
    current_input: str | None = None
    inputs: tuple[str, ...] = ()
    app_name: str | None = None
    app_config: AppConfig | None = None


def split_host(host: str) -> tuple[str, tuple[int, ...]]:
    """Return the bare host and the ports to try (the stored one, else the defaults)."""
    bare, sep, port = host.rpartition(":")
    if sep and port.isdigit():
        return bare, (int(port),)
    return host, DEFAULT_PORTS


class VizioCoordinator(DataUpdateCoordinator[VizioData]):
    """Poll the TV, and watch its reachability on a much shorter interval."""

    config_entry: VizioConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: VizioConfigEntry,
        device: Vizio,
        host: str,
        is_tv: bool,
    ) -> None:
        super().__init__(
            hass, _LOGGER, config_entry=entry, name=DOMAIN, update_interval=POLL_INTERVAL
        )
        self.device = device
        self.is_tv = is_tv
        self._bare_host, self._ports = split_host(host)
        self._last = VizioData(reachable=False, is_on=False)

    async def _tcp_up(self) -> bool:
        """Return True when any known SmartCast port accepts a connection."""
        for port in self._ports:
            try:
                _, writer = await asyncio.wait_for(
                    asyncio.open_connection(self._bare_host, port), PROBE_TIMEOUT
                )
            except (OSError, TimeoutError):
                continue
            writer.close()
            with contextlib.suppress(OSError, TimeoutError):
                await asyncio.wait_for(writer.wait_closed(), PROBE_TIMEOUT)
            return True
        return False

    def _offline(self) -> VizioData:
        """Off, with the last known lists kept so source pickers stay populated."""
        return VizioData(
            reachable=False,
            is_on=False,
            sound_mode_list=self._last.sound_mode_list,
            inputs=self._last.inputs,
        )

    async def _async_update_data(self) -> VizioData:
        """Return the device state; an unreachable device is data, not an error."""
        if not await self._tcp_up():
            self._last = self._offline()
            return self._last
        try:
            data = await self._read()
        except VizioAuthError as err:
            raise ConfigEntryAuthFailed from err
        except (VizioError, ClientError, TimeoutError, OSError) as err:
            _LOGGER.debug("Vizio %s answered the probe but not the API: %r", self.name, err)
            data = self._offline()
        self._last = data
        return data

    async def _read(self) -> VizioData:
        device = self.device
        is_on = await device.get_power_state()
        if not is_on:
            return VizioData(
                reachable=True,
                is_on=False,
                sound_mode_list=self._last.sound_mode_list,
                inputs=self._last.inputs,
            )

        volume: int | None = None
        muted: bool | None = None
        sound_mode: str | None = None
        sound_mode_list = self._last.sound_mode_list
        try:
            audio = await device.get_settings(VIZIO_AUDIO_SETTINGS)
        except VizioAuthError:
            raise
        except VizioError:
            audio = {}
        if VIZIO_VOLUME in audio:
            volume = int(audio[VIZIO_VOLUME].value)
        else:
            volume = await self._optional(device.get_volume())
        if VIZIO_MUTE in audio:
            muted = str(audio[VIZIO_MUTE].value).lower() == VIZIO_MUTE_ON
        else:
            muted = await self._optional(device.is_muted())
        if VIZIO_SOUND_MODE in audio:
            sound_mode = str(audio[VIZIO_SOUND_MODE].value)
            setting = await self._optional(
                device.get_setting(VIZIO_AUDIO_SETTINGS, VIZIO_SOUND_MODE)
            )
            if setting:
                sound_mode_list = tuple(setting.options)

        current_input = await self._optional(device.get_current_input())
        input_infos = await self._optional(device.get_inputs())
        inputs = tuple(i.name for i in input_infos) if input_infos else self._last.inputs

        app_name: str | None = None
        app_config: AppConfig | None = None
        if self.is_tv and any(is_app_input(name) for name in inputs):
            app_config = await self._optional(device.get_current_app_config())
            found = find_app_name(app_config, BUNDLED_APPS)
            if found == NO_APP_RUNNING:
                app_name = None
            elif found is None:
                app_name = UNKNOWN_APP if current_input and is_app_input(current_input) else None
            else:
                app_name = found

        return VizioData(
            reachable=True,
            is_on=True,
            volume=volume,
            muted=muted,
            sound_mode=sound_mode,
            sound_mode_list=sound_mode_list,
            current_input=current_input,
            inputs=inputs,
            app_name=app_name,
            app_config=app_config,
        )

    @staticmethod
    async def _optional(coro):
        """Return the call result, or None when this one read fails (auth still raises)."""
        try:
            return await coro
        except VizioAuthError:
            raise
        except VizioError:
            return None

    async def _probe_loop(self) -> None:
        """Refresh at once when the TV appears or disappears, instead of at the next poll."""
        while True:
            await asyncio.sleep(PROBE_INTERVAL)
            up = await self._tcp_up()
            known = self.data.reachable if self.data else None
            if up != known:
                await self.async_refresh()

    def start_probe(self) -> None:
        """Run the probe loop for the life of the config entry."""
        self.config_entry.async_create_background_task(
            self.hass, self._probe_loop(), name=f"{DOMAIN}_probe_{self.config_entry.entry_id}"
        )
