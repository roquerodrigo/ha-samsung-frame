"""Turn the image an action points at into bytes the TV accepts."""

import asyncio
from http import HTTPStatus
from typing import TYPE_CHECKING

import aiohttp
from homeassistant.components import media_source
from homeassistant.components.media_player.browse_media import (
    async_process_play_media_url,
)
from homeassistant.components.media_source.error import MediaSourceError
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from ..const import DOMAIN
from ..models import SamsungFrameArtworkImage

if TYPE_CHECKING:
    from pathlib import Path

    from homeassistant.core import HomeAssistant

DOWNLOAD_TIMEOUT_SECONDS = 30
DOWNLOAD_CHUNK_BYTES = 64 * 1024
# Several times a 4K picture, and still little enough to hold in memory.
MAX_IMAGE_BYTES = 50 * 1024 * 1024

_JPEG_SIGNATURE = b"\xff\xd8\xff"
_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
_DOWNLOADABLE_SCHEMES: tuple[str, ...] = ("http://", "https://")


class SamsungFrameArtworkImageLoader:
    """
    Load an image from a media source or a URL.

    Local media resolves straight to a file on disk; any other media source
    (image entities, for example) resolves to a URL served by Home Assistant
    itself, which is downloaded like a plain URL would be.
    """

    def __init__(self, hass: HomeAssistant) -> None:
        """Store the hass instance used to resolve and download media."""
        self._hass = hass

    async def async_load(self, media_content_id: str) -> SamsungFrameArtworkImage:
        """Return the image bytes together with the file type the TV expects."""
        content = await self._async_read(media_content_id)
        if content.startswith(_JPEG_SIGNATURE):
            return SamsungFrameArtworkImage(content=content, file_type="jpg")
        if content.startswith(_PNG_SIGNATURE):
            return SamsungFrameArtworkImage(content=content, file_type="png")
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="unsupported_image_format",
        )

    async def _async_read(self, media_content_id: str) -> bytes:
        if not media_source.is_media_source_id(media_content_id):
            if not media_content_id.startswith(_DOWNLOADABLE_SCHEMES):
                raise ServiceValidationError(
                    translation_domain=DOMAIN,
                    translation_key="unsupported_image_source",
                    translation_placeholders={"media_content_id": media_content_id},
                )
            return await self._async_download(media_content_id)

        try:
            play_media = await media_source.async_resolve_media(
                self._hass, media_content_id, None
            )
        except MediaSourceError as exception:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="image_not_resolved",
                translation_placeholders={"media_content_id": media_content_id},
            ) from exception

        if play_media.path is not None:
            return await self._async_read_file(play_media.path, media_content_id)
        return await self._async_download(
            async_process_play_media_url(self._hass, play_media.url)
        )

    async def _async_read_file(self, path: Path, media_content_id: str) -> bytes:
        def read() -> bytes:
            with path.open("rb") as file:
                return file.read(MAX_IMAGE_BYTES + 1)

        try:
            content = await self._hass.async_add_executor_job(read)
        except OSError as exception:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="image_not_read",
                translation_placeholders={"media_content_id": media_content_id},
            ) from exception
        _raise_if_too_large(len(content))
        return content

    async def _async_download(self, url: str) -> bytes:
        """Download the image, giving up as soon as it is too large."""
        content = bytearray()
        try:
            async with (
                asyncio.timeout(DOWNLOAD_TIMEOUT_SECONDS),
                async_get_clientsession(self._hass).get(url) as response,
            ):
                if response.status >= HTTPStatus.BAD_REQUEST:
                    cause = f"HTTP {response.status}"
                    raise _download_error(cause)
                async for chunk in response.content.iter_chunked(DOWNLOAD_CHUNK_BYTES):
                    content.extend(chunk)
                    _raise_if_too_large(len(content))
        except (TimeoutError, aiohttp.ClientError) as exception:
            # The text of the exception may quote the URL, credentials included.
            raise _download_error(type(exception).__name__) from None
        return bytes(content)


def _raise_if_too_large(size: int) -> None:
    if size > MAX_IMAGE_BYTES:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="image_too_large",
            translation_placeholders={"limit": str(MAX_IMAGE_BYTES // 1024**2)},
        )


def _download_error(cause: str) -> HomeAssistantError:
    return HomeAssistantError(
        translation_domain=DOMAIN,
        translation_key="image_download_failed",
        translation_placeholders={"error": cause},
    )
