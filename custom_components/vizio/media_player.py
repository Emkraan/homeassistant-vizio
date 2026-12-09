"""Media player: state is ON or OFF, never unavailable."""

from __future__ import annotations

from typing import Any

from homeassistant.components.media_player import (
    MediaPlayerDeviceClass,
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
    MediaPlayerState,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import (
    CONF_VOLUME_STEP,
    DEFAULT_VOLUME_STEP,
    DOMAIN,
    VIZIO_AUDIO_SETTINGS,
    VIZIO_SOUND_MODE,
)
from .coordinator import VizioConfigEntry
from .entity import VizioEntity
from .vizaio import RemoteKey, VizioError, is_app_input
from .vizaio.apps import BUNDLED_APPS

COMMON = (
    MediaPlayerEntityFeature.PAUSE
    | MediaPlayerEntityFeature.PLAY
    | MediaPlayerEntityFeature.SELECT_SOURCE
    | MediaPlayerEntityFeature.TURN_ON
    | MediaPlayerEntityFeature.TURN_OFF
    | MediaPlayerEntityFeature.VOLUME_MUTE
    | MediaPlayerEntityFeature.VOLUME_SET
    | MediaPlayerEntityFeature.VOLUME_STEP
)
TV_ONLY = MediaPlayerEntityFeature.NEXT_TRACK | MediaPlayerEntityFeature.PREVIOUS_TRACK


async def async_setup_entry(
    hass: HomeAssistant, entry: VizioConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Add the media player."""
    async_add_entities([VizioMediaPlayer(entry)])


class VizioMediaPlayer(VizioEntity, MediaPlayerEntity):
    """The TV or soundbar."""

    _attr_name = None

    def __init__(self, entry: VizioConfigEntry) -> None:
        coordinator = entry.runtime_data
        unique_id = entry.unique_id or entry.entry_id
        super().__init__(coordinator, unique_id, entry.title)
        self._entry = entry
        self._attr_unique_id = unique_id
        is_tv = coordinator.is_tv
        self._attr_device_class = (
            MediaPlayerDeviceClass.TV if is_tv else MediaPlayerDeviceClass.SPEAKER
        )
        self._base_features = COMMON | (TV_ONLY if is_tv else MediaPlayerEntityFeature(0))
        self._max_volume = float(coordinator.device.profile.max_volume)

    @property
    def _volume_step(self) -> int:
        return int(self._entry.options.get(CONF_VOLUME_STEP, DEFAULT_VOLUME_STEP))

    @property
    def supported_features(self) -> MediaPlayerEntityFeature:
        features = self._base_features
        if self.coordinator.data.sound_mode_list:
            features |= MediaPlayerEntityFeature.SELECT_SOUND_MODE
        return features

    @property
    def state(self) -> MediaPlayerState:
        return MediaPlayerState.ON if self.coordinator.data.is_on else MediaPlayerState.OFF

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"reachable": self.coordinator.data.reachable}

    @property
    def volume_level(self) -> float | None:
        volume = self.coordinator.data.volume
        return None if volume is None else float(volume) / self._max_volume

    @property
    def is_volume_muted(self) -> bool | None:
        return self.coordinator.data.muted

    @property
    def sound_mode(self) -> str | None:
        return self.coordinator.data.sound_mode

    @property
    def sound_mode_list(self) -> list[str]:
        return list(self.coordinator.data.sound_mode_list)

    @property
    def app_name(self) -> str | None:
        return self.coordinator.data.app_name

    @property
    def source(self) -> str | None:
        data = self.coordinator.data
        if data.app_name and data.current_input and is_app_input(data.current_input):
            return data.app_name
        return data.current_input

    @property
    def source_list(self) -> list[str]:
        data = self.coordinator.data
        inputs = [name for name in data.inputs if not is_app_input(name)]
        if self.coordinator.is_tv and any(is_app_input(name) for name in data.inputs):
            inputs += [record.name for record in BUNDLED_APPS]
        return inputs

    async def _run(self, coro) -> None:
        try:
            await coro
        except VizioError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="command_failed"
            ) from err
        await self.coordinator.async_request_refresh()

    async def async_turn_on(self) -> None:
        await self._run(self.coordinator.device.power_on())

    async def async_turn_off(self) -> None:
        await self._run(self.coordinator.device.power_off())

    async def async_mute_volume(self, mute: bool) -> None:
        device = self.coordinator.device
        await self._run(device.mute() if mute else device.unmute())

    async def async_set_volume_level(self, volume: float) -> None:
        await self._run(self.coordinator.device.set_volume(round(volume * self._max_volume)))

    async def async_volume_up(self) -> None:
        await self._run(self.coordinator.device.volume_up(steps=self._volume_step))

    async def async_volume_down(self) -> None:
        await self._run(self.coordinator.device.volume_down(steps=self._volume_step))

    async def async_media_play(self) -> None:
        await self._run(self.coordinator.device.send_key(RemoteKey.PLAY))

    async def async_media_pause(self) -> None:
        await self._run(self.coordinator.device.send_key(RemoteKey.PAUSE))

    async def async_media_next_track(self) -> None:
        await self._run(self.coordinator.device.send_key(RemoteKey.CH_UP))

    async def async_media_previous_track(self) -> None:
        await self._run(self.coordinator.device.send_key(RemoteKey.CH_DOWN))

    async def async_select_sound_mode(self, sound_mode: str) -> None:
        if sound_mode not in self.coordinator.data.sound_mode_list:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="invalid_sound_mode",
                translation_placeholders={"sound_mode": sound_mode},
            )
        await self._run(
            self.coordinator.device.set_setting(VIZIO_AUDIO_SETTINGS, VIZIO_SOUND_MODE, sound_mode)
        )

    async def async_select_source(self, source: str) -> None:
        device = self.coordinator.device
        if source in self.coordinator.data.inputs:
            await self._run(device.set_input(source))
        elif any(record.name == source for record in BUNDLED_APPS):
            await self._run(device.launch_app(source))
        else:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="invalid_source",
                translation_placeholders={"source": source},
            )
