from dataclasses import replace
from datetime import timedelta
from unittest.mock import ANY

import pytest
from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntryState
from homeassistant.const import CONF_SCAN_INTERVAL
from homeassistant.helpers import device_registry as dr
from pytest_homeassistant.common import MockConfigEntry

from custom_components.samsung_frame import async_remove_config_entry_device
from custom_components.samsung_frame.api import (
    SamsungFrameApiClientAuthenticationError,
    SamsungFrameApiClientCommunicationError,
    SamsungFrameApiClientError,
)
from custom_components.samsung_frame.const import (
    DEFAULT_SCAN_INTERVAL_SECONDS,
    DOMAIN,
)

from .conftest import DEVICE_ID, DEVICE_INFO, HOST, TOKEN


async def test_setup_entry_loads_successfully(hass, setup_integration):
    assert setup_integration.state == ConfigEntryState.LOADED


async def test_setup_entry_builds_the_client_from_the_entry(hass, setup_integration):
    from custom_components import samsung_frame

    samsung_frame.SamsungFrameApiClient.assert_called_once_with(
        hass, host=HOST, token=TOKEN, on_token_changed=ANY
    )


async def test_setup_entry_creates_entities(hass, setup_integration):
    assert len(hass.states.async_all("switch")) == 1
    assert len(hass.states.async_all("sensor")) == 1


async def test_setup_entry_registers_no_update_listener(hass, setup_integration):
    assert setup_integration.update_listeners == []


@pytest.mark.parametrize(
    "request_name", ["async_get_device_info", "async_get_art_state"]
)
@pytest.mark.parametrize(
    "failure",
    [
        (SamsungFrameApiClientCommunicationError("down"), "tv_unreachable"),
        (SamsungFrameApiClientError("odd"), "unexpected_answer"),
    ],
)
async def test_setup_retries_with_a_translated_reason(
    hass, mock_api_client, config_entry, request_name, failure
):
    exception, reason = failure
    getattr(mock_api_client, request_name).side_effect = exception
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    assert config_entry.state is ConfigEntryState.SETUP_RETRY
    assert config_entry.error_reason_translation_key == reason
    assert config_entry.error_reason_translation_placeholders == {
        "error": str(exception)
    }


async def test_a_pairing_rejected_during_the_setup_starts_reauth(
    hass, mock_api_client, config_entry
):
    mock_api_client.async_get_art_state.side_effect = (
        SamsungFrameApiClientAuthenticationError("refused")
    )
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert config_entry.state is ConfigEntryState.SETUP_ERROR
    assert config_entry.error_reason_translation_key == "pairing_rejected"
    [flow] = hass.config_entries.flow.async_progress()
    assert flow["context"]["source"] == SOURCE_REAUTH
    assert dict(config_entry.data) == {"host": HOST, "token": TOKEN}


async def test_setup_entry_follows_a_tv_that_changed_its_id(
    hass, setup_integration, mock_api_client
):
    await hass.config_entries.async_unload(setup_integration.entry_id)
    mock_api_client.async_get_device_info.return_value = replace(
        DEVICE_INFO, device_id="0880147b-37af-423b-bd8c-7f6388d89d92"
    )
    await hass.config_entries.async_setup(setup_integration.entry_id)
    await hass.async_block_till_done()

    assert setup_integration.state == ConfigEntryState.LOADED
    assert setup_integration.unique_id == "0880147b-37af-423b-bd8c-7f6388d89d92"
    assert len(hass.states.async_all("switch")) == 1
    assert len(hass.states.async_all("sensor")) == 1


async def test_setup_entry_retries_when_another_tv_answers(
    hass, setup_integration, mock_api_client
):
    await hass.config_entries.async_unload(setup_integration.entry_id)
    mock_api_client.async_get_device_info.return_value = replace(
        DEVICE_INFO, device_id="another-tv", mac="00:11:22:33:44:55"
    )
    await hass.config_entries.async_setup(setup_integration.entry_id)
    await hass.async_block_till_done()

    assert setup_integration.state == ConfigEntryState.SETUP_RETRY
    assert setup_integration.error_reason_translation_key == "another_tv"
    assert setup_integration.unique_id == DEVICE_ID


async def test_services_are_registered(hass, setup_integration):
    for service in ("upload_artwork", "select_artwork", "delete_artwork"):
        assert hass.services.has_service(DOMAIN, service)


async def test_unload_entry_succeeds(hass, setup_integration):
    assert await hass.config_entries.async_unload(setup_integration.entry_id)
    assert setup_integration.state == ConfigEntryState.NOT_LOADED


async def test_runtime_data_populated(hass, setup_integration):
    runtime_data = setup_integration.runtime_data
    assert runtime_data.client is not None
    assert runtime_data.coordinator is not None
    assert runtime_data.device_info == DEVICE_INFO


async def test_scan_interval_defaults_to_const(hass, setup_integration):
    assert setup_integration.runtime_data.coordinator.update_interval == timedelta(
        seconds=DEFAULT_SCAN_INTERVAL_SECONDS
    )


async def test_scan_interval_picks_up_options(hass, mock_api_client, config_entry):
    config_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        config_entry, options={CONF_SCAN_INTERVAL: 60}
    )
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert config_entry.runtime_data.coordinator.update_interval == timedelta(
        seconds=60
    )


async def test_remove_device_refuses_the_tv(hass, setup_integration):
    device = dr.async_get(hass).async_get_device_by_identifier(
        (DOMAIN, DEVICE_ID), setup_integration.entry_id
    )
    assert device is not None
    assert not await async_remove_config_entry_device(hass, setup_integration, device)


async def test_remove_device_allows_a_stale_device(hass, setup_integration):
    stale = dr.async_get(hass).async_get_or_create(
        config_entry_id=setup_integration.entry_id,
        identifiers={(DOMAIN, "device-that-went-away")},
    )
    assert await async_remove_config_entry_device(hass, setup_integration, stale)


async def test_unload_closes_the_client(hass, setup_integration, mock_api_client):
    mock_api_client.async_close.assert_not_awaited()
    await hass.config_entries.async_unload(setup_integration.entry_id)
    mock_api_client.async_close.assert_awaited_once()


@pytest.mark.parametrize(
    "request_name", ["async_get_device_info", "async_get_art_state"]
)
async def test_a_failed_setup_closes_the_client(
    hass, mock_api_client, config_entry, request_name
):
    getattr(
        mock_api_client, request_name
    ).side_effect = SamsungFrameApiClientCommunicationError("down")
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    mock_api_client.async_close.assert_awaited_once()


async def test_setup_stops_when_another_entry_has_the_tv(
    hass, setup_integration, mock_api_client
):
    """The TV was added again after a firmware update changed its identifier."""
    MockConfigEntry(domain=DOMAIN, unique_id="new-id").add_to_hass(hass)
    mock_api_client.async_get_device_info.return_value = replace(
        DEVICE_INFO, device_id="new-id"
    )
    await hass.config_entries.async_reload(setup_integration.entry_id)
    assert setup_integration.state is ConfigEntryState.SETUP_ERROR
    assert setup_integration.error_reason_translation_key == "tv_in_another_entry"
    assert setup_integration.unique_id == DEVICE_ID


async def test_devices_of_an_unloaded_entry_can_be_removed(hass, setup_integration):
    registry = dr.async_get(hass)
    stale = registry.async_get_or_create(
        config_entry_id=setup_integration.entry_id,
        identifiers={(DOMAIN, "device-that-went-away")},
    )
    tv = registry.async_get_device_by_identifier(
        (DOMAIN, DEVICE_ID), setup_integration.entry_id
    )
    await hass.config_entries.async_unload(setup_integration.entry_id)
    assert await async_remove_config_entry_device(hass, setup_integration, stale)
    assert not await async_remove_config_entry_device(hass, setup_integration, tv)
