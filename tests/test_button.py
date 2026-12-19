from __future__ import annotations

import pytest
from homeassistant.const import EntityCategory
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er

from custom_components.samsung_frame.exceptions import (
    SamsungFrameApiClientCommunicationError,
)

from .conftest import DEVICE_ID

ENTITY_ID = "button.living_room_tv_delete_all_photos"


async def _press(hass):
    await hass.services.async_call(
        "button", "press", {"entity_id": ENTITY_ID}, blocking=True
    )


async def test_button_is_a_configuration_entity(hass, setup_integration):
    entry = er.async_get(hass).async_get(ENTITY_ID)
    assert entry.unique_id == f"{DEVICE_ID}_delete_all_photos"
    assert entry.entity_category is EntityCategory.CONFIG


async def test_press_deletes_the_photos_and_their_names(
    hass, setup_integration, mock_api_client
):
    names = setup_integration.runtime_data.artwork_names
    await names.async_set("MY_F0010", "dashboard")
    await names.async_set("MY_F0011", "Garden")
    mock_api_client.async_delete_all_photos.return_value = ("MY_F0010", "MY_F0011")
    mock_api_client.async_get_art_state.reset_mock()
    await _press(hass)
    await hass.async_block_till_done()
    mock_api_client.async_delete_all_photos.assert_awaited_once_with()
    assert names.get("MY_F0010") is None
    assert names.get("MY_F0011") is None
    mock_api_client.async_get_art_state.assert_awaited()


async def test_failed_press_keeps_the_names(hass, setup_integration, mock_api_client):
    names = setup_integration.runtime_data.artwork_names
    await names.async_set("MY_F0010", "dashboard")
    mock_api_client.async_delete_all_photos.side_effect = (
        SamsungFrameApiClientCommunicationError("down")
    )
    with pytest.raises(HomeAssistantError) as error:
        await _press(hass)
    assert error.value.translation_key == "delete_all_photos_failed"
    assert names.get("MY_F0010") == "dashboard"
