"""Config flow: add by host, pair with a PIN when the TV asks, reauth and reconfigure."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from homeassistant.components.media_player import MediaPlayerDeviceClass
from homeassistant.config_entries import SOURCE_REAUTH, ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_ACCESS_TOKEN, CONF_DEVICE_CLASS, CONF_HOST, CONF_NAME, CONF_PIN
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .const import DEFAULT_NAME, DEFAULT_PORTS, DOMAIN, REQUEST_TIMEOUT
from .vizaio import DeviceType, PairSession, Vizio, VizioError

PAIR_ID = "emkraan-homeassistant-vizio"


def _schema(defaults: Mapping[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(CONF_HOST, default=defaults.get(CONF_HOST, "")): str,
            vol.Required(CONF_NAME, default=defaults.get(CONF_NAME, DEFAULT_NAME)): str,
            vol.Required(
                CONF_DEVICE_CLASS,
                default=defaults.get(CONF_DEVICE_CLASS, MediaPlayerDeviceClass.TV),
            ): SelectSelector(
                SelectSelectorConfig(
                    options=[MediaPlayerDeviceClass.TV.value, MediaPlayerDeviceClass.SPEAKER.value],
                    mode=SelectSelectorMode.DROPDOWN,
                    translation_key="device_class",
                )
            ),
        }
    )


class VizioConfigFlow(ConfigFlow, domain=DOMAIN):
    """Add a VIZIO device. The device must be on while it is first added."""

    VERSION = 1

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}
        self._pair: PairSession | None = None

    def _client(self, token: str | None = None) -> Vizio:
        host = self._data[CONF_HOST]
        if ":" not in host:
            host = f"{host}:{DEFAULT_PORTS[0]}"
        device_type = (
            DeviceType.SOUNDBAR
            if self._data[CONF_DEVICE_CLASS] == MediaPlayerDeviceClass.SPEAKER
            else DeviceType.TV
        )
        return Vizio(
            host,
            device_type=device_type,
            auth_token=token,
            session=async_get_clientsession(self.hass, False),
            timeout=REQUEST_TIMEOUT,
        )

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            self._data = dict(user_input)
            try:
                serial = await self._client().get_serial_number()
            except VizioError:
                errors["base"] = "cannot_connect"
            else:
                if not serial:
                    errors["base"] = "no_serial"
                else:
                    await self.async_set_unique_id(serial)
                    self._abort_if_unique_id_configured()
                    return await self.async_step_pair()
        return self.async_show_form(
            step_id="user",
            data_schema=_schema(user_input or {}),
            errors=errors,
        )

    async def async_step_pair(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask the TV for a PIN, then finish with the token it returns."""
        errors: dict[str, str] = {}
        client = self._client()
        if user_input is None:
            try:
                self._pair = PairSession(client, device_id=PAIR_ID, device_name="Home Assistant")
                await self._pair.__aenter__()
            except VizioError:
                return self.async_abort(reason="cannot_connect")
            return self.async_show_form(
                step_id="pair", data_schema=vol.Schema({vol.Required(CONF_PIN): str}), errors=errors
            )
        try:
            token = await self._pair.complete(pin=user_input[CONF_PIN])
        except VizioError:
            errors["base"] = "invalid_pin"
            return self.async_show_form(
                step_id="pair", data_schema=vol.Schema({vol.Required(CONF_PIN): str}), errors=errors
            )
        if self.source == SOURCE_REAUTH:
            return self.async_update_reload_and_abort(
                self._get_reauth_entry(), data_updates={CONF_ACCESS_TOKEN: token}
            )
        return self.async_create_entry(
            title=self._data[CONF_NAME],
            data={**self._data, CONF_ACCESS_TOKEN: token},
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        self._data = dict(entry_data)
        return await self.async_step_pair()

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        entry = self._get_reconfigure_entry()
        if user_input is not None:
            return self.async_update_reload_and_abort(
                entry, data_updates={CONF_HOST: user_input[CONF_HOST]}
            )
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=vol.Schema({vol.Required(CONF_HOST, default=entry.data[CONF_HOST]): str}),
        )
