import asyncio
import traceback
from unittest.mock import AsyncMock, patch

import aiohttp
import pytest
from aiohttp import web
from homeassistant.components.media_source import PlayMedia, Unresolvable
from homeassistant.components.media_source.error import UnknownMediaSource
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError

from custom_components.samsung_frame.services.artwork_image_loader import (
    DOWNLOAD_TIMEOUT_SECONDS,
    MAX_IMAGE_BYTES,
    SamsungFrameArtworkImageLoader,
)

JPEG = b"\xff\xd8\xff\xe0jpeg-body"
PNG = b"\x89PNG\r\n\x1a\npng-body"
MODULE = "custom_components.samsung_frame.services.artwork_image_loader"
LOCAL_MEDIA_ID = "media-source://media_source/local/frame.jpg"
IMAGE_ENTITY_ID = "media-source://image/image.living_room"


def _resolve_to(play_media):
    return patch(
        f"{MODULE}.media_source.async_resolve_media",
        AsyncMock(return_value=play_media),
    )


async def test_local_media_is_read_from_disk(hass, tmp_path):
    image_path = tmp_path / "frame.jpg"
    image_path.write_bytes(JPEG)
    play_media = PlayMedia("/media/local/frame.jpg", "image/jpeg", path=image_path)
    with _resolve_to(play_media):
        image = await SamsungFrameArtworkImageLoader(hass).async_load(LOCAL_MEDIA_ID)
    assert image.content == JPEG
    assert image.file_type == "jpg"


async def test_media_without_path_is_downloaded(hass, aioclient_mock):
    aioclient_mock.get("http://ha.local/api/image_proxy/image.living_room", content=PNG)
    play_media = PlayMedia("/api/image_proxy/image.living_room", "image/png")
    with (
        _resolve_to(play_media),
        patch(
            f"{MODULE}.async_process_play_media_url",
            return_value="http://ha.local/api/image_proxy/image.living_room",
        ),
    ):
        image = await SamsungFrameArtworkImageLoader(hass).async_load(IMAGE_ENTITY_ID)
    assert image.content == PNG
    assert image.file_type == "png"


async def test_plain_url_is_downloaded(hass, aioclient_mock):
    aioclient_mock.get("https://example.com/art.jpg", content=JPEG)
    image = await SamsungFrameArtworkImageLoader(hass).async_load(
        "https://example.com/art.jpg"
    )
    assert image.file_type == "jpg"


async def test_failed_download_raises(hass, aioclient_mock):
    aioclient_mock.get("https://example.com/art.jpg", status=404, content=JPEG)
    with pytest.raises(HomeAssistantError) as error:
        await SamsungFrameArtworkImageLoader(hass).async_load(
            "https://example.com/art.jpg"
        )
    assert error.value.translation_key == "image_download_failed"
    assert error.value.translation_placeholders == {"error": "HTTP 404"}


async def test_download_connection_error_raises(hass, aioclient_mock):
    aioclient_mock.get(
        "https://example.com/art.jpg", exc=aiohttp.ClientConnectionError()
    )
    with pytest.raises(HomeAssistantError) as error:
        await SamsungFrameArtworkImageLoader(hass).async_load(
            "https://example.com/art.jpg"
        )
    assert error.value.translation_key == "image_download_failed"


async def test_unknown_source_is_rejected(hass):
    with pytest.raises(ServiceValidationError) as error:
        await SamsungFrameArtworkImageLoader(hass).async_load("/config/www/art.jpg")
    assert error.value.translation_key == "unsupported_image_source"


@pytest.mark.parametrize("failure", [Unresolvable("gone"), UnknownMediaSource("gone")])
async def test_unresolvable_media_is_rejected(hass, failure):
    with (
        patch(
            f"{MODULE}.media_source.async_resolve_media",
            AsyncMock(side_effect=failure),
        ),
        pytest.raises(ServiceValidationError) as error,
    ):
        await SamsungFrameArtworkImageLoader(hass).async_load(LOCAL_MEDIA_ID)
    assert error.value.translation_key == "image_not_resolved"


async def test_non_image_content_is_rejected(hass, aioclient_mock):
    aioclient_mock.get("https://example.com/art.gif", content=b"GIF89a")
    with pytest.raises(ServiceValidationError) as error:
        await SamsungFrameArtworkImageLoader(hass).async_load(
            "https://example.com/art.gif"
        )
    assert error.value.translation_key == "unsupported_image_format"


async def test_a_file_that_is_gone_is_reported(hass, tmp_path):
    play_media = PlayMedia("/media/frame.jpg", "image/jpeg", path=tmp_path / "gone.jpg")
    with _resolve_to(play_media), pytest.raises(HomeAssistantError) as error:
        await SamsungFrameArtworkImageLoader(hass).async_load(LOCAL_MEDIA_ID)
    assert error.value.translation_key == "image_not_read"


@pytest.fixture
def small_limit():
    with patch(f"{MODULE}.MAX_IMAGE_BYTES", len(JPEG)):
        yield


@pytest.mark.parametrize("extra", [b"", b"x"])
async def test_the_size_of_a_file_is_limited(hass, tmp_path, small_limit, extra):
    image_path = tmp_path / "frame.jpg"
    image_path.write_bytes(JPEG + extra)
    loader = SamsungFrameArtworkImageLoader(hass)
    with _resolve_to(PlayMedia("/frame.jpg", "image/jpeg", path=image_path)):
        if not extra:
            assert (await loader.async_load(LOCAL_MEDIA_ID)).content == JPEG
            return
        with pytest.raises(ServiceValidationError) as error:
            await loader.async_load(LOCAL_MEDIA_ID)
    assert error.value.translation_key == "image_too_large"


@pytest.fixture
async def endless_server(hass, aiohttp_server, socket_enabled):
    """Serve ``/endless``, which never stops sending, and ``/silent``."""

    async def endless(request):
        response = web.StreamResponse()
        await response.prepare(request)
        try:
            while True:
                await response.write(JPEG)
                await asyncio.sleep(0)
        except ConnectionError:
            return response

    async def silent(_request):
        await asyncio.sleep(5)

    app = web.Application()
    app.router.add_get("/endless", endless)
    app.router.add_get("/silent", silent)
    return await aiohttp_server(app)


async def test_a_download_stops_at_the_limit(hass, endless_server, small_limit):
    async with asyncio.timeout(3):
        with pytest.raises(ServiceValidationError) as error:
            await SamsungFrameArtworkImageLoader(hass).async_load(
                str(endless_server.make_url("/endless"))
            )
    assert error.value.translation_key == "image_too_large"


async def test_a_server_that_never_answers_is_given_up(hass, endless_server):
    with (
        patch(f"{MODULE}.DOWNLOAD_TIMEOUT_SECONDS", 0.1),
        pytest.raises(HomeAssistantError) as error,
    ):
        await SamsungFrameArtworkImageLoader(hass).async_load(
            str(endless_server.make_url("/silent"))
        )
    assert error.value.translation_key == "image_download_failed"
    assert error.value.translation_placeholders == {"error": "TimeoutError"}


def test_the_limits():
    assert DOWNLOAD_TIMEOUT_SECONDS == 30
    assert MAX_IMAGE_BYTES == 50 * 1024 * 1024


async def test_a_failed_download_does_not_quote_the_url(hass, aioclient_mock):
    url = "https://example.com/art.jpg?key=test-token"
    aioclient_mock.get(url, exc=aiohttp.ClientConnectionError(url))
    with pytest.raises(HomeAssistantError) as error:
        await SamsungFrameArtworkImageLoader(hass).async_load(url)
    assert "test-token" not in "".join(traceback.format_exception(error.value))
