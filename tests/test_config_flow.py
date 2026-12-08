"""Config flow: add, pair, duplicate, reauth, reconfigure."""

from __future__ import annotations

from homeassistant.data_entry_flow import FlowResultType

from custom_components.vizio.const import DOMAIN
from custom_components.vizio.vizaio import VizioConnectionError

USER = {"host": "10.20.31.97", "name": "TV", "device_class": "tv"}


async def test_user_flow_pairs_and_creates_entry(hass, patched):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER)
    assert result["step_id"] == "pair"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"pin": "1234"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"]["access_token"] == "new-token"
    assert result["result"].unique_id == "30LBSFY2JC05110"


async def test_user_flow_unreachable_shows_error(hass, patched, device):
    device.get_serial_number.side_effect = VizioConnectionError("off")
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}


async def test_duplicate_aborts(hass, patched, entry):
    entry.add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], USER)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_reauth_updates_token(hass, patched, entry):
    entry.add_to_hass(hass)
    result = await entry.start_reauth_flow(hass)
    assert result["step_id"] == "pair"
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"pin": "1234"})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.data["access_token"] == "new-token"


async def test_reconfigure_changes_host(hass, patched, entry):
    entry.add_to_hass(hass)
    result = await entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"host": "10.0.0.9:7345"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert entry.data["host"] == "10.0.0.9:7345"
