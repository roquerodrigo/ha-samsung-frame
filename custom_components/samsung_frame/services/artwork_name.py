"""Names Home Assistant gives to the artworks."""

import re
from pathlib import PurePosixPath
from typing import TYPE_CHECKING
from urllib.parse import unquote, urlsplit

from homeassistant.const import MAX_LENGTH_STATE_STATE
from homeassistant.exceptions import ServiceValidationError

from ..const import DOMAIN

if TYPE_CHECKING:
    from ..models import JsonValue

_REFRAMED_ARTWORK_PREFIX = f"media-source://{DOMAIN}/artwork/"
_REFRAMED_SUFFIX = re.compile(r" - reframed(?:-\d+)?$", re.IGNORECASE)


def validated_artwork_name(name: str) -> str:
    """
    Return the name without surrounding spaces, or raise for the user.

    The name is the state of a sensor, which Home Assistant limits.
    """
    name = name.strip()
    if len(name) > MAX_LENGTH_STATE_STATE:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="name_too_long",
            translation_placeholders={"limit": str(MAX_LENGTH_STATE_STATE)},
        )
    return name


def suggested_artwork_name(
    media_content_id: str, title: JsonValue = None
) -> str | None:
    """
    Return the name to give an artwork when the user did not pick one.

    The media browser hands over the title it displayed, which is the best
    name. Without it (actions written in YAML), the name comes from the file
    name: Reframed Gallery files read ``Artist - Title - reframed.jpg``, any
    other file contributes its name without the extension.
    """
    name = _title_or_file_name(media_content_id, title)
    return name[:MAX_LENGTH_STATE_STATE].rstrip() or None


def _title_or_file_name(media_content_id: str, title: JsonValue) -> str:
    if isinstance(title, str) and title.strip():
        return title.strip()
    stem = PurePosixPath(unquote(urlsplit(media_content_id).path)).stem.strip()
    if media_content_id.startswith(_REFRAMED_ARTWORK_PREFIX):
        artist, separator, artwork = _REFRAMED_SUFFIX.sub("", stem).partition(" - ")
        if separator:
            return f"{artwork} ({artist})"
    return stem
