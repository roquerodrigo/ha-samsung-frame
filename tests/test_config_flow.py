from dataclasses import replace
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr

from custom_components.samsung_frame.api import (
    SamsungFrameApiClientAuthenticationError,
    SamsungFrameApiClientCommunicationError,
    SamsungFrameApiClientError,
)
from custom_components.samsung_frame.const import DOMAIN

from .conftest import DEVICE_ID, DEVICE_INFO, HOST, TOKEN

NEW_HOST = "192.168.1.60"


@pytest.fixture
def flow_client():
    with patch(
        "custom_components.samsung_frame.config_flow.SamsungFrameApiClient"
    ) as client_class:
        instance = client_class.return_value
        instance.async_get_device_info = AsyncMock(return_value=DEVICE_INFO)
        instance.async_pair = AsyncMock(return_value=TOKEN)
        instance.async_close = AsyncMock(return_value=None)
        instance.client_class = client_class
        yield instance


@pytest.fixture(autouse=True)
def skip_setup():
    with patch(
        "custom_components.samsung_frame.async_setup_entry", return_value=True
    ) as mock_setup:
        yield mock_setup


async def _start_user_flow(hass):
    return await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )


async def _submit_host(hass, host=HOST):
    flow = await _start_user_flow(hass)
    return await hass.config_entries.flow.async_configure(
        flow["flow_id"], user_input={"host": host}
    )


async def test_step_user_shows_form(hass):
    result = await _start_user_flow(hass)
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "user"


async def test_valid_host_moves_to_pairing(hass, flow_client):
    result = await _submit_host(hass, host=f"  {HOST} ")
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "pair"
    assert result["description_placeholders"] == {"name": "Living Room TV"}
    assert flow_client.client_class.call_args.kwargs == {"host": HOST, "token": None}


async def test_pairing_creates_entry(hass, flow_client):
    result = await _submit_host(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={}
    )
    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert result["title"] == "Living Room TV"
    assert result["data"] == {"host": HOST, "token": TOKEN}
    assert result["result"].unique_id == DEVICE_ID


@pytest.mark.parametrize(
    ("side_effect", "error"),
    [
        (SamsungFrameApiClientAuthenticationError("refused"), "pairing_refused"),
        (SamsungFrameApiClientCommunicationError("timeout"), "pairing_timeout"),
        (SamsungFrameApiClientError("odd"), "unknown"),
    ],
)
async def test_pairing_errors_keep_the_form(hass, flow_client, side_effect, error):
    flow_client.async_pair.side_effect = side_effect
    result = await _submit_host(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={}
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "pair"
    assert result["errors"] == {"base": error}


async def test_pairing_can_be_retried(hass, flow_client):
    flow_client.async_pair.side_effect = [
        SamsungFrameApiClientCommunicationError("timeout"),
        TOKEN,
    ]
    result = await _submit_host(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={}
    )
    assert result["type"] == FlowResultType.CREATE_ENTRY


@pytest.mark.parametrize(
    ("side_effect", "error"),
    [
        (SamsungFrameApiClientCommunicationError("down"), "cannot_connect"),
        (SamsungFrameApiClientError("odd"), "unknown"),
    ],
)
async def test_host_errors_keep_the_form(hass, flow_client, side_effect, error):
    flow_client.async_get_device_info.side_effect = side_effect
    result = await _submit_host(hass)
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "user"
    assert result["errors"] == {"base": error}


async def test_tv_without_art_mode_is_rejected(hass, flow_client):
    flow_client.async_get_device_info.return_value = replace(
        DEVICE_INFO, frame_tv_support=False
    )
    result = await _submit_host(hass)
    assert result["type"] == FlowResultType.FORM
    assert result["errors"] == {"base": "not_supported"}


async def test_configured_tv_aborts_and_updates_host(hass, flow_client, config_entry):
    config_entry.add_to_hass(hass)
    result = await _submit_host(hass, host=NEW_HOST)
    assert result["type"] == FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert config_entry.data["host"] == NEW_HOST


async def test_reauth_shows_confirm_form(hass, config_entry):
    config_entry.add_to_hass(hass)
    result = await config_entry.start_reauth_flow(hass)
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "reauth_confirm"
    assert result["description_placeholders"] == {"name": "Living Room TV"}


async def test_reauth_stores_the_new_token(hass, flow_client, config_entry):
    config_entry.add_to_hass(hass)
    flow_client.async_pair.return_value = "new-token"
    result = await config_entry.start_reauth_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={}
    )
    assert result["type"] == FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert config_entry.data == {"host": HOST, "token": "new-token"}


async def test_reauth_refused_shows_error(hass, flow_client, config_entry):
    config_entry.add_to_hass(hass)
    flow_client.async_pair.side_effect = SamsungFrameApiClientAuthenticationError(
        "refused"
    )
    result = await config_entry.start_reauth_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={}
    )
    assert result["type"] == FlowResultType.FORM
    assert result["errors"] == {"base": "pairing_refused"}
    assert config_entry.data["token"] == TOKEN


async def test_reconfigure_shows_form(hass, config_entry):
    config_entry.add_to_hass(hass)
    result = await config_entry.start_reconfigure_flow(hass)
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "reconfigure"


async def test_reconfigure_updates_host_and_keeps_token(
    hass, flow_client, config_entry
):
    config_entry.add_to_hass(hass)
    result = await config_entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={"host": NEW_HOST}
    )
    assert result["type"] == FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert config_entry.data == {"host": NEW_HOST, "token": TOKEN}


async def test_reconfigure_to_another_tv_aborts(hass, flow_client, config_entry):
    config_entry.add_to_hass(hass)
    flow_client.async_get_device_info.return_value = replace(
        DEVICE_INFO, device_id="another-tv"
    )
    result = await config_entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={"host": NEW_HOST}
    )
    assert result["type"] == FlowResultType.ABORT
    assert result["reason"] == "unique_id_mismatch"
    assert config_entry.data["host"] == HOST


async def test_reconfigure_follows_a_tv_that_changed_its_id(
    hass, flow_client, config_entry
):
    config_entry.add_to_hass(hass)
    dr.async_get(hass).async_get_or_create(
        config_entry_id=config_entry.entry_id,
        identifiers={(DOMAIN, DEVICE_ID)},
        connections={(dr.CONNECTION_NETWORK_MAC, DEVICE_INFO.mac)},
    )
    flow_client.async_get_device_info.return_value = replace(
        DEVICE_INFO, device_id="0880147b-37af-423b-bd8c-7f6388d89d92"
    )
    result = await config_entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={"host": NEW_HOST}
    )
    assert result["type"] == FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert config_entry.data["host"] == NEW_HOST


async def test_reconfigure_unreachable_shows_error(hass, flow_client, config_entry):
    config_entry.add_to_hass(hass)
    flow_client.async_get_device_info.side_effect = (
        SamsungFrameApiClientCommunicationError("down")
    )
    result = await config_entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={"host": NEW_HOST}
    )
    assert result["type"] == FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}


@pytest.mark.parametrize("failure", [None, SamsungFrameApiClientError("odd")])
async def test_the_flow_closes_every_client_it_opens(hass, flow_client, failure):
    flow_client.async_pair.side_effect = failure
    result = await _submit_host(hass)
    assert flow_client.async_close.await_count == 1
    await hass.config_entries.flow.async_configure(result["flow_id"], user_input={})
    assert flow_client.async_close.await_count == 2


async def test_reauth_never_pairs_with_another_tv(hass, flow_client, config_entry):
    config_entry.add_to_hass(hass)
    flow_client.async_get_device_info.return_value = replace(
        DEVICE_INFO, device_id="another-tv"
    )
    result = await config_entry.start_reauth_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={}
    )
    assert result["type"] == FlowResultType.ABORT
    assert result["reason"] == "unique_id_mismatch"
    flow_client.async_pair.assert_not_awaited()
    assert config_entry.data["token"] == TOKEN


async def test_reauth_of_a_tv_that_is_off_keeps_the_form(
    hass, flow_client, config_entry
):
    config_entry.add_to_hass(hass)
    flow_client.async_get_device_info.side_effect = (
        SamsungFrameApiClientCommunicationError("down")
    )
    result = await config_entry.start_reauth_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={}
    )
    assert result["type"] == FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}
    assert config_entry.data["token"] == TOKEN


@pytest.mark.parametrize(
    "submission",
    [("start_reauth_flow", {}), ("start_reconfigure_flow", {"host": NEW_HOST})],
)
async def test_a_loaded_entry_is_set_up_once_more(
    hass, flow_client, config_entry, skip_setup, submission
):
    start, user_input = submission
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    with patch("custom_components.samsung_frame.async_unload_entry", return_value=True):
        flow = await getattr(config_entry, start)(hass)
        await hass.config_entries.flow.async_configure(
            flow["flow_id"], user_input=user_input
        )
        await hass.async_block_till_done()
    assert skip_setup.await_count == 2
