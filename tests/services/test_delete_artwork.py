import pytest
from homeassistant.exceptions import HomeAssistantError

from custom_components.samsung_frame.api import (
    SamsungFrameApiClientCommunicationError,
)


async def test_delete_artwork(call_action, setup_integration, mock_api_client):
    await call_action(
        "delete_artwork",
        {"config_entry_id": setup_integration.entry_id, "content_id": "MY_F0008"},
    )
    mock_api_client.async_delete_artwork.assert_awaited_once_with("MY_F0008")


async def test_delete_failure_raises_translated_error(
    call_action, setup_integration, mock_api_client
):
    mock_api_client.async_delete_artwork.side_effect = (
        SamsungFrameApiClientCommunicationError("down")
    )
    with pytest.raises(HomeAssistantError) as error:
        await call_action(
            "delete_artwork",
            {"config_entry_id": setup_integration.entry_id, "content_id": "MY_F0008"},
        )
    assert error.value.translation_key == "delete_failed"


async def test_delete_forgets_the_name(call_action, setup_integration, mock_api_client):
    names = setup_integration.runtime_data.artwork_names
    await names.async_set("MY_F0008", "Garden")
    await call_action(
        "delete_artwork",
        {"config_entry_id": setup_integration.entry_id, "content_id": "MY_F0008"},
    )
    assert names.get("MY_F0008") is None


async def test_failed_delete_keeps_the_name(
    call_action, setup_integration, mock_api_client
):
    names = setup_integration.runtime_data.artwork_names
    await names.async_set("MY_F0008", "Garden")
    mock_api_client.async_delete_artwork.side_effect = (
        SamsungFrameApiClientCommunicationError("down")
    )
    with pytest.raises(HomeAssistantError):
        await call_action(
            "delete_artwork",
            {"config_entry_id": setup_integration.entry_id, "content_id": "MY_F0008"},
        )
    assert names.get("MY_F0008") == "Garden"
