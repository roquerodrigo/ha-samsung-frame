"""Check the content id an action received."""

import re

from homeassistant.exceptions import ServiceValidationError

from ..const import DOMAIN

_CONTENT_ID = re.compile(r"[\w.:-]{1,64}", re.ASCII)


def validated_content_id(content_id: str) -> str:
    """Return the content id without surrounding spaces, or raise for the user."""
    content_id = content_id.strip()
    if not _CONTENT_ID.fullmatch(content_id):
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="invalid_content_id",
            translation_placeholders={"content_id": content_id},
        )
    return content_id
