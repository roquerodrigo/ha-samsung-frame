import pytest
from homeassistant.exceptions import HomeAssistantError

from custom_components.samsung_frame.api import (
    SamsungFrameApiClientCommunicationError,
)


async def test_select_artwork(call_action, setup_integration, mock_api_client):
    await call_action(
        "select_artwork",
        {"config_entry_id": setup_integration.entry_id, "content_id": "MY_F0008"},
    )
    mock_api_client.async_select_artwork.assert_awaited_once_with("MY_F0008", show=True)


async def test_select_failure_raises_translated_error(
    call_action, setup_integration, mock_api_client
):
    mock_api_client.async_select_artwork.side_effect = (
        SamsungFrameApiClientCommunicationError("down")
    )
    with pytest.raises(HomeAssistantError) as error:
        await call_action(
            "select_artwork",
            {"config_entry_id": setup_integration.entry_id, "content_id": "MY_F0008"},
        )
    assert error.value.translation_key == "select_failed"
    assert error.value.translation_placeholders == {"content_id": "MY_F0008"}
