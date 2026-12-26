"""Parser of the art mode state."""

from typing import TYPE_CHECKING

from ...models import SamsungFrameArtState

if TYPE_CHECKING:
    from ...models import JsonObject, JsonValue


def parse_art_state(
    art_mode: JsonValue, current_artwork: JsonObject
) -> SamsungFrameArtState:
    """Return the state from the art mode status and the selected artwork."""
    content_id = current_artwork.get("content_id")
    return SamsungFrameArtState(
        art_mode=art_mode == "on",
        current_artwork_id=str(content_id) if content_id else None,
    )
