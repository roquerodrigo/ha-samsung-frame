import pytest
from homeassistant.config_entries import SOURCE_REAUTH
from homeassistant.const import STATE_ON, STATE_UNAVAILABLE
from pytest_homeassistant.common import async_fire_time_changed

from custom_components.samsung_frame.api import (
    SamsungFrameApiClientAuthenticationError,
    SamsungFrameApiClientCommunicationError,
    SamsungFrameApiClientError,
)

from ..conftest import HOST, TOKEN

OFF = SamsungFrameApiClientCommunicationError("Failed to read: TimeoutError")
SWITCH = "switch.living_room_tv_art_mode"


@pytest.fixture
def poll(hass, freezer, setup_integration):
    """Wait for the next poll and return the state of the switch."""

    async def _poll() -> str:
        coordinator = setup_integration.runtime_data.coordinator
        freezer.tick(coordinator.update_interval * 1.1)
        async_fire_time_changed(hass)
        await hass.async_block_till_done(wait_background_tasks=True)
        return hass.states.get(SWITCH).state

    return _poll


async def test_a_tv_that_is_off_is_unavailable_at_once_and_returns(
    poll, mock_api_client
):
    mock_api_client.async_get_art_state.side_effect = OFF
    assert await poll() == STATE_UNAVAILABLE
    assert await poll() == STATE_UNAVAILABLE
    mock_api_client.async_get_art_state.side_effect = None
    assert await poll() == STATE_ON


@pytest.mark.parametrize(
    ("exception", "level"),
    [(OFF, "INFO"), (SamsungFrameApiClientError("Failed to read: odd"), "ERROR")],
)
async def test_an_outage_is_logged_once(
    poll, mock_api_client, caplog, exception, level
):
    mock_api_client.async_get_art_state.side_effect = exception
    for _ in range(4):
        await poll()
    [record] = [r for r in caplog.records if str(exception) in r.getMessage()]
    assert record.levelname == level


async def test_a_rejected_pairing_starts_reauth(hass, poll, mock_api_client):
    mock_api_client.async_get_art_state.side_effect = (
        SamsungFrameApiClientAuthenticationError("refused")
    )
    assert await poll() == STATE_UNAVAILABLE
    [flow] = hass.config_entries.flow.async_progress()
    assert flow["context"]["source"] == SOURCE_REAUTH


async def test_a_tv_that_is_off_never_asks_to_pair(hass, poll, mock_api_client):
    mock_api_client.async_get_art_state.side_effect = OFF
    await poll()
    assert not hass.config_entries.flow.async_progress()


async def test_a_revoked_token_is_forgotten_without_a_reload(
    poll, setup_integration, mock_api_client
):
    mock_api_client.revoked_token = TOKEN
    assert await poll() == STATE_ON
    assert dict(setup_integration.data) == {"host": HOST, "token": None}
    mock_api_client.async_get_device_info.assert_awaited_once()


async def test_a_poll_never_loses_the_token_of_a_new_pairing(
    hass, poll, setup_integration, mock_api_client
):
    hass.config_entries.async_update_entry(
        setup_integration, data={"host": HOST, "token": "paired-again"}
    )
    mock_api_client.revoked_token = TOKEN
    await poll()
    assert setup_integration.data["token"] == "paired-again"


@pytest.mark.parametrize(
    "failure", [None, OFF, SamsungFrameApiClientAuthenticationError("refused")]
)
async def test_a_poll_keeps_a_token_the_tv_did_not_revoke(
    poll, setup_integration, mock_api_client, failure
):
    mock_api_client.async_get_art_state.side_effect = failure
    await poll()
    assert setup_integration.data["token"] == TOKEN
