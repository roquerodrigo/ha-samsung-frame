"""An upload outlives a reload and the cancellation of its action, with its name."""

import asyncio
from unittest.mock import patch

import pytest
from homeassistant.config_entries import ConfigEntryState

from custom_components import samsung_frame
from custom_components.samsung_frame.api import (
    SamsungFrameApiClientCommunicationError,
)
from custom_components.samsung_frame.models import (
    SamsungFrameArtworkImage,
    SamsungFrameUploadedArtwork,
)

UPLOAD = "custom_components.samsung_frame.services.upload_artwork"


@pytest.fixture
def slow_upload(mock_api_client):
    """Return the events of an upload that starts and waits to be let go."""
    started, proceed = asyncio.Event(), asyncio.Event()

    async def upload(*_, **__):
        started.set()
        await proceed.wait()
        if mock_api_client.upload_failure:
            raise mock_api_client.upload_failure
        return SamsungFrameUploadedArtwork("MY_F0020", is_shown=True)

    mock_api_client.upload_failure = None
    mock_api_client.async_upload_artwork.side_effect = upload
    return started, proceed


@pytest.fixture
async def uploading(call_action, setup_integration, slow_upload):
    """Return the action, once its picture is on the way to the TV."""
    started, _ = slow_upload
    data = {
        "config_entry_id": setup_integration.entry_id,
        "image": {
            "media_content_id": "https://example.com/garden.png",
            "media_content_type": "image/png",
        },
        "name": "Garden",
    }
    image = SamsungFrameArtworkImage(content=b"png", file_type="png")
    with patch(
        f"{UPLOAD}.SamsungFrameArtworkImageLoader.async_load", return_value=image
    ):
        action = asyncio.create_task(call_action("upload_artwork", data))
        async with asyncio.timeout(5):
            await started.wait()
        yield action


async def test_a_reload_waits_for_the_upload_and_keeps_its_name(
    hass, setup_integration, uploading, slow_upload, mock_api_client
):
    _, proceed = slow_upload
    reload = asyncio.create_task(
        hass.config_entries.async_reload(setup_integration.entry_id)
    )
    await asyncio.sleep(0.05)
    samsung_frame.SamsungFrameApiClient.assert_called_once()
    mock_api_client.async_close.assert_not_awaited()

    proceed.set()
    await reload
    await uploading
    assert samsung_frame.SamsungFrameApiClient.call_count == 2
    assert setup_integration.state is ConfigEntryState.LOADED
    names = setup_integration.runtime_data.artwork_names
    assert names.get("MY_F0020") == "Garden"


async def test_a_reload_does_not_wait_forever(
    hass, setup_integration, uploading, mock_api_client
):
    with patch("custom_components.samsung_frame.UPLOAD_GRACE_SECONDS", 0.05):
        async with asyncio.timeout(5):
            await hass.config_entries.async_reload(setup_integration.entry_id)
    assert setup_integration.state is ConfigEntryState.LOADED
    mock_api_client.async_close.assert_awaited()


async def test_a_cancelled_action_still_names_its_picture(
    hass, setup_integration, uploading, slow_upload
):
    _, proceed = slow_upload
    uploading.cancel()
    with pytest.raises(asyncio.CancelledError):
        await uploading
    proceed.set()
    await hass.async_block_till_done()
    names = setup_integration.runtime_data.artwork_names
    assert names.get("MY_F0020") == "Garden"


async def test_the_failure_of_an_abandoned_upload_is_not_forgotten(
    hass, uploading, slow_upload, mock_api_client, caplog
):
    _, proceed = slow_upload
    uploading.cancel()
    with pytest.raises(asyncio.CancelledError):
        await uploading
    mock_api_client.upload_failure = SamsungFrameApiClientCommunicationError("down")
    proceed.set()
    await hass.async_block_till_done()
    assert "The upload of a cancelled action failed" in caplog.text
    assert "never retrieved" not in caplog.text
