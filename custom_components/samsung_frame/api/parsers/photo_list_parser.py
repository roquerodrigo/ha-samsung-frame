"""Parser of the pictures listed under My Photos."""

from typing import TYPE_CHECKING

from ...const import LOGGER
from ..exceptions import SamsungFrameApiClientError

if TYPE_CHECKING:
    from ...models import JsonValue


def parse_photo_list(artworks: JsonValue) -> tuple[str, ...]:
    """Return the content ids the TV lists, in its order."""
    if not isinstance(artworks, list):
        msg = "Failed to list the photos: unexpected answer"
        raise SamsungFrameApiClientError(msg)
    content_ids = tuple(
        content_id
        for artwork in artworks
        if isinstance(artwork, dict)
        and isinstance(content_id := artwork.get("content_id"), str)
        and content_id
    )
    if len(content_ids) < len(artworks):
        LOGGER.debug(
            "Skipped %d photos without a content id", len(artworks) - len(content_ids)
        )
        if not content_ids:
            msg = "Failed to list the photos: none has a content id"
            raise SamsungFrameApiClientError(msg)
    return content_ids
