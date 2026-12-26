import json
from dataclasses import asdict

import pytest

from custom_components.samsung_frame.api import (
    SamsungFrameApiClientCommunicationError,
)
from custom_components.samsung_frame.diagnostics import (
    async_get_config_entry_diagnostics,
)

from .conftest import ART_STATE, DEVICE_INFO, HOST, TOKEN


async def test_diagnostics_hold_what_a_report_needs(hass, setup_integration):
    diagnostics = await async_get_config_entry_diagnostics(hass, setup_integration)
    assert diagnostics["entry"]["domain"] == "samsung_frame"
    assert diagnostics["entry"]["version"] == 1
    assert diagnostics["entry"]["options"] == {}
    assert diagnostics["device"]["model_name"] == DEVICE_INFO.model_name
    assert diagnostics["device"]["frame_tv_support"] is True
    assert diagnostics["coordinator_data"] == asdict(ART_STATE)


@pytest.mark.parametrize(
    "secret",
    [TOKEN, HOST, DEVICE_INFO.device_id, DEVICE_INFO.mac, DEVICE_INFO.name],
    ids=["token", "host", "device id", "mac", "name"],
)
async def test_diagnostics_hold_no_identifier(hass, setup_integration, secret):
    diagnostics = await async_get_config_entry_diagnostics(hass, setup_integration)
    assert secret not in json.dumps(diagnostics)


async def test_diagnostics_of_a_tv_that_is_off(hass, mock_api_client, config_entry):
    mock_api_client.async_get_device_info.side_effect = (
        SamsungFrameApiClientCommunicationError("down")
    )
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    diagnostics = await async_get_config_entry_diagnostics(hass, config_entry)
    assert diagnostics["device"] is None
    assert diagnostics["coordinator_data"] is None
    assert HOST not in json.dumps(diagnostics)
