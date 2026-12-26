"""Parser of the art mode state."""

from typing import TYPE_CHECKING

from ...models import SamsungFrameArtState
from ..exceptions import SamsungFrameApiClientError

if TYPE_CHECKING:
    from ...models import JsonValue

_ART_MODES = {"on": True, "off": False}


def parse_art_state(
    art_mode: JsonValue, current_artwork: JsonValue
) -> SamsungFrameArtState:
    """Return the state from the art mode status and the selected artwork."""
    if not isinstance(current_artwork, dict):
        msg = "Failed to read the art mode state: unexpected current artwork"
        raise SamsungFrameApiClientError(msg)
    content_id = current_artwork.get("content_id")
    return SamsungFrameArtState(
        art_mode=_ART_MODES.get(art_mode) if isinstance(art_mode, str) else None,
        current_artwork_id=str(content_id) if content_id else None,
    )
