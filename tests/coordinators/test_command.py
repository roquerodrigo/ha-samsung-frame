from unittest.mock import AsyncMock

import pytest
from homeassistant.exceptions import HomeAssistantError

from custom_components.samsung_frame.api import (
    SamsungFrameApiClientCommunicationError,
)
from custom_components.samsung_frame.coordinators import async_run_command


async def test_a_failed_command_is_translated_and_reads_the_tv_again(
    hass, setup_integration, mock_api_client
):
    mock_api_client.async_get_art_state.reset_mock()

    command = AsyncMock(side_effect=SamsungFrameApiClientCommunicationError("down"))

    with pytest.raises(HomeAssistantError) as error:
        await async_run_command(
            setup_integration.runtime_data.coordinator,
            command(),
            translation_key="select_failed",
            translation_placeholders={"content_id": "MY_F0001"},
        )
    assert error.value.translation_key == "select_failed"
    assert error.value.translation_placeholders == {"content_id": "MY_F0001"}
    await hass.async_block_till_done(wait_background_tasks=True)
    mock_api_client.async_get_art_state.assert_awaited_once()
