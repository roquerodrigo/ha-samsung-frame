"""Send a command to the TV on behalf of an entity or an action."""

from typing import TYPE_CHECKING

from homeassistant.exceptions import HomeAssistantError

from ..api import SamsungFrameApiClientError
from ..const import DOMAIN

if TYPE_CHECKING:
    from collections.abc import Awaitable

    from .art_state_coordinator import SamsungFrameArtStateCoordinator


async def async_run_command[Result](
    coordinator: SamsungFrameArtStateCoordinator,
    command: Awaitable[Result],
    translation_key: str,
    translation_placeholders: dict[str, str] | None = None,
) -> Result:
    """
    Return the result of a command, translating a failure of the client.

    A command that failed may still have reached the TV, so its state is read
    again, in the background for the person not to wait for a TV that is off.
    """
    try:
        return await command
    except SamsungFrameApiClientError as exception:
        coordinator.config_entry.async_create_background_task(
            coordinator.hass,
            coordinator.async_request_refresh(),
            name="samsung_frame refresh after a failed command",
        )
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key=translation_key,
            translation_placeholders=translation_placeholders,
        ) from exception
