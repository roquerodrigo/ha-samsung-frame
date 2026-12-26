"""Parser of the pictures listed under My Photos."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ...models import JsonObject


def parse_photo_list(artworks: list[JsonObject]) -> tuple[str, ...]:
    """Return the content ids the TV lists, in its order."""
    return tuple(str(artwork["content_id"]) for artwork in artworks)
