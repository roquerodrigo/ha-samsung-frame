"""Handler for the ``samsung_frame.upload_artwork`` action."""

import asyncio
from typing import TYPE_CHECKING

import probatio
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import selector

from ..const import DOMAIN, LOGGER
from ..coordinators import async_run_command
from .artwork_image_loader import SamsungFrameArtworkImageLoader
from .artwork_name import suggested_artwork_name, validated_artwork_name
from .const import (
    ATTR_CONFIG_ENTRY_ID,
    ATTR_CONTENT_ID,
    ATTR_IMAGE,
    ATTR_MATTE_COLOR,
    ATTR_MATTE_STYLE,
    ATTR_NAME,
    ATTR_REPLACE,
    ATTR_SHOW,
    MATTE_COLORS,
    MATTE_STYLE_NONE,
    MATTE_STYLES,
)
from .loaded_entry import loaded_entry_data

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse

    from ..models import (
        SamsungFrameArtworkImage,
        SamsungFrameData,
        SamsungFrameUploadedArtwork,
    )

UPLOAD_ARTWORK_SCHEMA: probatio.Schema = probatio.Schema(
    {
        probatio.Required(ATTR_CONFIG_ENTRY_ID): cv.string,
        probatio.Required(ATTR_IMAGE): selector.MediaSelector(
            selector.MediaSelectorConfig(accept=["image/*"]),
        ),
        probatio.Optional(ATTR_MATTE_STYLE, default=MATTE_STYLE_NONE): probatio.In(
            MATTE_STYLES
        ),
        probatio.Optional(ATTR_MATTE_COLOR, default=MATTE_COLORS[0]): probatio.In(
            MATTE_COLORS
        ),
        probatio.Optional(ATTR_SHOW, default=True): cv.boolean,
        probatio.Optional(ATTR_NAME): cv.string,
        probatio.Optional(ATTR_REPLACE, default=True): cv.boolean,
    },
)


class SamsungFrameUploadArtworkService:
    """Upload an image to the art collection of the TV."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Store the hass instance used to resolve the entry and the image."""
        self._hass = hass
        self._image_loader = SamsungFrameArtworkImageLoader(hass)

    async def async_handle(self, call: ServiceCall) -> ServiceResponse:
        """
        Upload and name the image, optionally show it, and return its id.

        With ``replace``, the artworks that carried the same name are deleted
        only after the new one is on the TV, so the screen never goes blank. An
        artwork the TV would not show is named all the same, for the next upload
        to replace it. So is one whose caller was cancelled in the meantime.
        """
        data = loaded_entry_data(self._hass, call.data[ATTR_CONFIG_ENTRY_ID])
        media_content_id: str = call.data[ATTR_IMAGE]["media_content_id"]
        name = validated_artwork_name(
            call.data.get(ATTR_NAME, "")
        ) or suggested_artwork_name(
            media_content_id, call.data[ATTR_IMAGE].get("metadata", {}).get("title")
        )
        show: bool = call.data[ATTR_SHOW]
        image = await self._image_loader.async_load(media_content_id)
        matte = _matte_id(call.data[ATTR_MATTE_STYLE], call.data[ATTR_MATTE_COLOR])
        uploading = self._hass.async_create_task(
            _async_upload_and_name(data, image, matte, name, show=show)
        )
        try:
            await asyncio.wait({uploading})
        except asyncio.CancelledError:
            uploading.add_done_callback(_log_outcome)
            raise
        uploaded = uploading.result()
        content_id = uploaded.content_id
        replaced: tuple[str, ...] = ()
        if name and call.data[ATTR_REPLACE]:
            replaced = _other_artworks_named(data, name, content_id)
        if show and not uploaded.is_shown:
            await data.coordinator.async_request_refresh()
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="show_failed",
                translation_placeholders={"content_id": content_id},
            )
        if replaced and name:
            deleting = data.client.async_delete_photos(frozenset(replaced))
            await async_run_command(
                data.coordinator,
                deleting,
                translation_key="replace_failed",
                translation_placeholders={"name": name},
            )
            await data.artwork_names.async_remove_many(replaced)
        await data.coordinator.async_request_refresh()
        if not call.return_response:
            return None
        return {ATTR_CONTENT_ID: content_id, ATTR_NAME: name}


async def _async_upload_and_name(
    data: SamsungFrameData,
    image: SamsungFrameArtworkImage,
    matte: str,
    name: str | None,
    *,
    show: bool,
) -> SamsungFrameUploadedArtwork:
    """Upload the image and store its name, as one step."""
    async with data.upload_lock:
        uploaded = await async_run_command(
            data.coordinator,
            data.client.async_upload_artwork(image, matte, show=show),
            translation_key="upload_failed",
        )
        if name:
            await data.artwork_names.async_set(uploaded.content_id, name)
        return uploaded


def _log_outcome(uploading: asyncio.Task[SamsungFrameUploadedArtwork]) -> None:
    """Read the outcome of an upload whose caller did not wait for it."""
    if not uploading.cancelled() and (exception := uploading.exception()):
        LOGGER.debug("The upload of a cancelled action failed: %s", exception)


def _other_artworks_named(
    data: SamsungFrameData, name: str, content_id: str
) -> tuple[str, ...]:
    """Return the artworks an upload named ``name`` replaces."""
    return tuple(
        previous_id
        for previous_id in data.artwork_names.content_ids_named(name)
        if previous_id != content_id
    )


def _matte_id(style: str, color: str) -> str:
    """Combine the style and color into the matte id the TV understands."""
    if style == MATTE_STYLE_NONE:
        return MATTE_STYLE_NONE
    return f"{style}_{color}"
