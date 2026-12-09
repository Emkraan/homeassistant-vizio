"""Shared fixtures: a fake vizaio device and a pre-built config entry."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.vizio.const import DOMAIN

SERIAL = "30LBSFY2JC05110"


@pytest.fixture(autouse=True)
def _enable_custom_integrations(enable_custom_integrations):
    """Let Home Assistant load custom_components/vizio instead of the core vizio."""


def make_device(*, on: bool = True) -> MagicMock:
    device = MagicMock()
    device.profile.max_volume = 100
    device.aclose = AsyncMock()
    device.get_serial_number = AsyncMock(return_value=SERIAL)
    device.get_power_state = AsyncMock(return_value=on)
    audio = {
        "volume": MagicMock(value=20),
        "mute": MagicMock(value="off"),
        "eq": MagicMock(value="Music"),
    }
    device.get_settings = AsyncMock(return_value=audio)
    device.get_setting = AsyncMock(return_value=MagicMock(options=["Music", "Movie"]))
    device.get_current_input = AsyncMock(return_value="HDMI-2")
    device.get_inputs = AsyncMock(return_value=[_input("HDMI-1"), _input("HDMI-2")])
    device.get_current_app_config = AsyncMock(return_value=None)
    for name in (
        "power_on",
        "power_off",
        "mute",
        "unmute",
        "set_volume",
        "volume_up",
        "volume_down",
        "send_key",
        "set_input",
        "launch_app",
        "set_setting",
    ):
        setattr(device, name, AsyncMock())
    return device


def _input(name: str) -> MagicMock:
    item = MagicMock()
    item.name = name
    return item


@pytest.fixture
def device() -> MagicMock:
    return make_device()


@pytest.fixture
def entry() -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN,
        title="TV - Living Room",
        unique_id=SERIAL,
        data={
            "host": "10.20.31.97:7345",
            "name": "TV - Living Room",
            "device_class": "tv",
            "access_token": "token",
        },
    )


@pytest.fixture
def patched(device):
    """Patch the vizaio client and the TCP probe; tests flip ``patched.up``."""
    state = MagicMock()
    state.up = True
    pair = MagicMock()
    pair.__aenter__ = AsyncMock(return_value=pair)
    pair.complete = AsyncMock(return_value="new-token")
    with (
        patch("custom_components.vizio.Vizio", return_value=device),
        patch("custom_components.vizio.config_flow.Vizio", return_value=device),
        patch("custom_components.vizio.config_flow.PairSession", return_value=pair),
        patch(
            "custom_components.vizio.coordinator.VizioCoordinator._tcp_up",
            new=AsyncMock(side_effect=lambda *a: state.up),
        ),
    ):
        yield state
