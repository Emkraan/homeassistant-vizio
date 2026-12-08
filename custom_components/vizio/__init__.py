"""VIZIO SmartCast: a TV that is off is a state, never an unavailable entity."""

from __future__ import annotations

from homeassistant.components.media_player import MediaPlayerDeviceClass
from homeassistant.const import CONF_ACCESS_TOKEN, CONF_DEVICE_CLASS, CONF_HOST, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import CONF_DEVICE_TYPE, DEFAULT_PORTS, REQUEST_TIMEOUT
from .coordinator import VizioConfigEntry, VizioCoordinator, split_host
from .vizaio import DeviceType, Vizio
from .vizaio.apps import BUNDLED_APPS, BUNDLED_AVAILABILITY

PLATFORMS = [Platform.BINARY_SENSOR, Platform.MEDIA_PLAYER, Platform.REMOTE]


def device_type_for(entry: VizioConfigEntry) -> DeviceType:
    """Map the stored device class (or stored vizaio type) to a vizaio DeviceType."""
    stored = entry.data.get(CONF_DEVICE_TYPE)
    if stored is not None:
        return DeviceType(stored)
    if entry.data.get(CONF_DEVICE_CLASS) == MediaPlayerDeviceClass.SPEAKER:
        return DeviceType.SOUNDBAR
    return DeviceType.TV


async def async_setup_entry(hass: HomeAssistant, entry: VizioConfigEntry) -> bool:
    """Set up the entry. This never waits for, or fails on, an unreachable device."""
    host = entry.data[CONF_HOST]
    bare, ports = split_host(host)
    # Entries from before the host was stored with a port: assume the TV default, which the
    # probe also tries, instead of asking a device that may be off.
    client_host = host if ports != DEFAULT_PORTS else f"{bare}:{DEFAULT_PORTS[0]}"
    device = Vizio(
        client_host,
        device_type=device_type_for(entry),
        auth_token=entry.data.get(CONF_ACCESS_TOKEN),
        session=async_get_clientsession(hass, False),
        timeout=REQUEST_TIMEOUT,
        apps=BUNDLED_APPS,
        availability=BUNDLED_AVAILABILITY,
    )
    is_tv = (
        entry.data.get(CONF_DEVICE_CLASS, MediaPlayerDeviceClass.TV) == MediaPlayerDeviceClass.TV
    )
    coordinator = VizioCoordinator(hass, entry, device, client_host, is_tv)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    coordinator.start_probe()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: VizioConfigEntry) -> bool:
    """Unload the entry; the probe task is bound to the entry and stops with it."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await entry.runtime_data.device.aclose()
    return unloaded
