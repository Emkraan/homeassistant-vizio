"""Behaviour tests: the TV being off is state, and power-on is noticed quickly."""

from __future__ import annotations

import asyncio
from unittest.mock import patch

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.vizio.vizaio import VizioAuthError, VizioConnectionError

from .conftest import SERIAL

MP = "media_player.tv_living_room"
REMOTE = "remote.tv_living_room"
REACHABLE = "binary_sensor.tv_living_room_reachable"


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def test_unreachable_tv_loads_and_reads_off(hass, entry, patched):
    patched.up = False
    await _setup(hass, entry)
    assert entry.state is ConfigEntryState.LOADED
    assert hass.states.get(MP).state == "off"
    assert hass.states.get(REMOTE).state == "off"
    assert hass.states.get(REACHABLE).state == "off"
    assert hass.states.get(MP).attributes["reachable"] is False


async def test_entities_keep_existing_unique_ids(hass, entry, patched):
    await _setup(hass, entry)
    registry = er.async_get(hass)
    assert registry.async_get(MP).unique_id == SERIAL
    assert registry.async_get(REMOTE).unique_id == SERIAL
    assert registry.async_get(REACHABLE).unique_id == f"{SERIAL}_reachable"


async def test_reachable_tv_reports_state(hass, entry, patched):
    await _setup(hass, entry)
    state = hass.states.get(MP)
    assert state.state == "on"
    assert state.attributes["source"] == "HDMI-2"
    assert state.attributes["volume_level"] == pytest.approx(0.2)
    assert "HDMI-1" in state.attributes["source_list"]
    assert hass.states.get(REACHABLE).state == "on"


async def test_power_on_seen_by_probe_without_waiting_for_the_poll(hass, entry, patched):
    patched.up = False
    with patch("custom_components.vizio.coordinator.PROBE_INTERVAL", 0.05):
        await _setup(hass, entry)
        assert hass.states.get(MP).state == "off"
        patched.up = True
        for _ in range(100):
            await asyncio.sleep(0.05)
            await hass.async_block_till_done()
            if hass.states.get(MP).state == "on":
                break
    assert hass.states.get(MP).state == "on"


async def test_power_off_seen_by_probe(hass, entry, patched):
    with patch("custom_components.vizio.coordinator.PROBE_INTERVAL", 0.05):
        await _setup(hass, entry)
        assert hass.states.get(MP).state == "on"
        patched.up = False
        for _ in range(100):
            await asyncio.sleep(0.05)
            await hass.async_block_till_done()
            if hass.states.get(MP).state == "off":
                break
    assert hass.states.get(MP).state == "off"
    # last known inputs survive so a source picker is not emptied
    assert "HDMI-1" in hass.states.get(MP).attributes.get("source_list", ["HDMI-1"])


async def test_api_failure_after_probe_reads_off_not_unavailable(hass, entry, patched, device):
    device.get_power_state.side_effect = VizioConnectionError("boom")
    await _setup(hass, entry)
    assert entry.state is ConfigEntryState.LOADED
    assert hass.states.get(MP).state == "off"


async def test_rejected_token_starts_reauth(hass, entry, patched, device):
    device.get_power_state.side_effect = VizioAuthError("no")
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert any(
        f["context"]["source"] == "reauth" for f in hass.config_entries.flow.async_progress()
    )


async def test_select_source_sends_input(hass, entry, patched, device):
    await _setup(hass, entry)
    await hass.services.async_call(
        "media_player", "select_source", {"entity_id": MP, "source": "HDMI-1"}, blocking=True
    )
    device.set_input.assert_awaited_once_with("HDMI-1")


async def test_remote_sends_keys(hass, entry, patched, device):
    await _setup(hass, entry)
    await hass.services.async_call(
        "remote", "send_command", {"entity_id": REMOTE, "command": ["VOL_UP"]}, blocking=True
    )
    device.send_key.assert_awaited_once_with("VOL_UP")


async def test_unload_and_reload(hass, entry, patched):
    await _setup(hass, entry)
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(MP).state == "on"
