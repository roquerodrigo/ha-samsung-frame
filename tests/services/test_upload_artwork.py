from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError

from custom_components.samsung_frame.api import (
    SamsungFrameApiClientCommunicationError,
)
from custom_components.samsung_frame.models import (
    SamsungFrameArtState,
    SamsungFrameArtworkImage,
    SamsungFrameUploadedArtwork,
)

IMAGE = SamsungFrameArtworkImage(content=b"\xff\xd8\xffjpeg", file_type="jpg")
MEDIA = {
    "media_content_id": "media-source://media_source/local/frame.jpg",
    "media_content_type": "image/jpeg",
}


@pytest.fixture
def image_loader():
    with patch(
        "custom_components.samsung_frame.services.upload_artwork."
        "SamsungFrameArtworkImageLoader.async_load",
        AsyncMock(return_value=IMAGE),
    ) as async_load:
        yield async_load


async def test_upload_returns_content_id(
    call_action, setup_integration, mock_api_client, image_loader
):
    response = await call_action(
        "upload_artwork",
        {"config_entry_id": setup_integration.entry_id, "image": MEDIA},
        return_response=True,
    )
    assert response == {"content_id": "MY_F0020", "name": "frame"}
    image_loader.assert_awaited_once_with(MEDIA["media_content_id"])
    mock_api_client.async_upload_artwork.assert_awaited_once_with(
        IMAGE, "none", show=True
    )


async def test_upload_without_response(
    call_action, setup_integration, mock_api_client, image_loader
):
    response = await call_action(
        "upload_artwork",
        {"config_entry_id": setup_integration.entry_id, "image": MEDIA},
    )
    assert response is None
    mock_api_client.async_upload_artwork.assert_awaited_once()


async def test_upload_combines_matte_style_and_color(
    call_action, setup_integration, mock_api_client, image_loader
):
    await call_action(
        "upload_artwork",
        {
            "config_entry_id": setup_integration.entry_id,
            "image": MEDIA,
            "matte_style": "shadowbox",
            "matte_color": "navy",
            "show": False,
        },
    )
    mock_api_client.async_upload_artwork.assert_awaited_once_with(
        IMAGE, "shadowbox_navy", show=False
    )


async def test_upload_ignores_color_without_matte(
    call_action, setup_integration, mock_api_client, image_loader
):
    await call_action(
        "upload_artwork",
        {
            "config_entry_id": setup_integration.entry_id,
            "image": MEDIA,
            "matte_color": "navy",
        },
    )
    assert mock_api_client.async_upload_artwork.await_args.args[1] == "none"


async def test_upload_refreshes_state(
    hass, call_action, setup_integration, mock_api_client, image_loader
):
    mock_api_client.async_get_art_state.return_value = SamsungFrameArtState(
        art_mode=True, current_artwork_id="MY_F0020"
    )
    await call_action(
        "upload_artwork",
        {"config_entry_id": setup_integration.entry_id, "image": MEDIA},
    )
    await hass.async_block_till_done()
    state = hass.states.get("sensor.living_room_tv_current_artwork")
    assert state.state == "frame"
    assert state.attributes["content_id"] == "MY_F0020"


async def test_upload_failure_raises_translated_error(
    call_action, setup_integration, mock_api_client, image_loader
):
    mock_api_client.async_upload_artwork.side_effect = (
        SamsungFrameApiClientCommunicationError("down")
    )
    with pytest.raises(HomeAssistantError) as error:
        await call_action(
            "upload_artwork",
            {"config_entry_id": setup_integration.entry_id, "image": MEDIA},
        )
    assert error.value.translation_key == "upload_failed"


async def test_upload_rejects_unknown_matte(
    call_action, setup_integration, image_loader
):
    with pytest.raises(Exception, match="matte_style"):
        await call_action(
            "upload_artwork",
            {
                "config_entry_id": setup_integration.entry_id,
                "image": MEDIA,
                "matte_style": "baroque",
            },
        )


async def test_upload_prefers_the_given_name(
    call_action, setup_integration, mock_api_client, image_loader
):
    response = await call_action(
        "upload_artwork",
        {
            "config_entry_id": setup_integration.entry_id,
            "image": {**MEDIA, "metadata": {"title": "Browser title"}},
            "name": "Living room sunrise",
        },
        return_response=True,
    )
    assert response["name"] == "Living room sunrise"
    names = setup_integration.runtime_data.artwork_names
    assert names.get("MY_F0020") == "Living room sunrise"


async def test_upload_uses_the_media_browser_title(
    call_action, setup_integration, mock_api_client, image_loader
):
    await call_action(
        "upload_artwork",
        {
            "config_entry_id": setup_integration.entry_id,
            "image": {
                **MEDIA,
                "metadata": {"title": "Impression, Sunrise (Claude Monet)"},
            },
        },
    )
    names = setup_integration.runtime_data.artwork_names
    assert names.get("MY_F0020") == "Impression, Sunrise (Claude Monet)"


async def test_upload_without_any_name_stores_nothing(
    call_action, setup_integration, mock_api_client, image_loader
):
    response = await call_action(
        "upload_artwork",
        {
            "config_entry_id": setup_integration.entry_id,
            "image": {
                "media_content_id": "https:///",
                "media_content_type": "image/jpeg",
            },
        },
        return_response=True,
    )
    assert response == {"content_id": "MY_F0020", "name": None}
    assert setup_integration.runtime_data.artwork_names.get("MY_F0020") is None


async def _upload_named(call_action, entry, name, *, replace):
    return await call_action(
        "upload_artwork",
        {
            "config_entry_id": entry.entry_id,
            "image": MEDIA,
            "name": name,
            "replace": replace,
        },
        return_response=True,
    )


async def test_upload_replaces_the_artworks_with_the_same_name(
    call_action, setup_integration, mock_api_client, image_loader
):
    names = setup_integration.runtime_data.artwork_names
    await names.async_set("MY_F0010", "dashboard")
    await names.async_set("MY_F0011", "dashboard")
    await names.async_set("MY_F0012", "Garden")
    mock_api_client.async_delete_photos.return_value = ("MY_F0010",)
    response = await _upload_named(
        call_action, setup_integration, "dashboard", replace=True
    )
    assert response == {"content_id": "MY_F0020", "name": "dashboard"}
    mock_api_client.async_delete_photos.assert_awaited_once_with(
        frozenset({"MY_F0010", "MY_F0011"})
    )
    assert names.content_ids_named("dashboard") == ("MY_F0020",)
    assert names.get("MY_F0012") == "Garden"


async def test_upload_replaces_by_default(
    call_action, setup_integration, mock_api_client, image_loader
):
    names = setup_integration.runtime_data.artwork_names
    await names.async_set("MY_F0010", "dashboard")
    await call_action(
        "upload_artwork",
        {
            "config_entry_id": setup_integration.entry_id,
            "image": MEDIA,
            "name": "dashboard",
        },
    )
    mock_api_client.async_delete_photos.assert_awaited_once_with(
        frozenset({"MY_F0010"})
    )


async def test_upload_keeps_the_same_name_without_replace(
    call_action, setup_integration, mock_api_client, image_loader
):
    names = setup_integration.runtime_data.artwork_names
    await names.async_set("MY_F0010", "dashboard")
    await _upload_named(call_action, setup_integration, "dashboard", replace=False)
    mock_api_client.async_delete_photos.assert_not_awaited()
    assert names.content_ids_named("dashboard") == ("MY_F0010", "MY_F0020")


async def test_replace_never_deletes_the_new_upload(
    call_action, setup_integration, mock_api_client, image_loader
):
    names = setup_integration.runtime_data.artwork_names
    await names.async_set("MY_F0020", "dashboard")
    await _upload_named(call_action, setup_integration, "dashboard", replace=True)
    mock_api_client.async_delete_photos.assert_not_awaited()


async def test_replace_without_a_name_deletes_nothing(
    call_action, setup_integration, mock_api_client, image_loader
):
    await call_action(
        "upload_artwork",
        {
            "config_entry_id": setup_integration.entry_id,
            "image": {
                "media_content_id": "https:///",
                "media_content_type": "image/jpeg",
            },
            "replace": True,
        },
    )
    mock_api_client.async_delete_photos.assert_not_awaited()


async def test_failed_replace_keeps_both_names(
    call_action, setup_integration, mock_api_client, image_loader
):
    names = setup_integration.runtime_data.artwork_names
    await names.async_set("MY_F0010", "dashboard")
    mock_api_client.async_delete_photos.side_effect = (
        SamsungFrameApiClientCommunicationError("down")
    )
    with pytest.raises(HomeAssistantError) as error:
        await _upload_named(call_action, setup_integration, "dashboard", replace=True)
    assert error.value.translation_key == "replace_failed"
    assert error.value.translation_placeholders == {"name": "dashboard"}
    assert names.content_ids_named("dashboard") == ("MY_F0010", "MY_F0020")


async def test_an_artwork_the_tv_would_not_show_is_named_and_replaces_nothing(
    call_action, setup_integration, mock_api_client, image_loader
):
    names = setup_integration.runtime_data.artwork_names
    await names.async_set("MY_F0010", "dashboard")
    mock_api_client.async_upload_artwork.return_value = SamsungFrameUploadedArtwork(
        "MY_F0020", is_shown=False
    )
    with pytest.raises(HomeAssistantError) as error:
        await _upload_named(call_action, setup_integration, "dashboard", replace=True)
    assert error.value.translation_key == "show_failed"
    assert error.value.translation_placeholders == {"content_id": "MY_F0020"}
    assert names.content_ids_named("dashboard") == ("MY_F0010", "MY_F0020")
    mock_api_client.async_delete_photos.assert_not_awaited()


async def test_a_blank_name_is_the_same_as_none(
    call_action, setup_integration, image_loader
):
    response = await _upload_named(call_action, setup_integration, "  ", replace=True)
    assert response["name"] == "frame"


async def test_a_name_that_is_too_long_is_refused_before_anything_is_read(
    call_action, setup_integration, mock_api_client, image_loader
):
    with pytest.raises(ServiceValidationError) as error:
        await _upload_named(call_action, setup_integration, "x" * 256, replace=True)
    assert error.value.translation_key == "name_too_long"
    image_loader.assert_not_awaited()
    mock_api_client.async_upload_artwork.assert_not_awaited()
