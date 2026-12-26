"""Media source of samsung_frame."""

from typing import TYPE_CHECKING

from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .reframed import ReframedGalleryClient, SamsungFrameMediaSource

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant


async def async_get_media_source(hass: HomeAssistant) -> SamsungFrameMediaSource:
    """Expose the artworks of Reframed Gallery in the media browser."""
    return SamsungFrameMediaSource(ReframedGalleryClient(async_get_clientsession(hass)))
