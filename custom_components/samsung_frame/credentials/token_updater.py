"""Keep the token of the config entry equal to the one the TV accepts."""

from typing import TYPE_CHECKING

from homeassistant.core import callback

if TYPE_CHECKING:
    from collections.abc import Callable

    from homeassistant.core import HomeAssistant

    from ..models import SamsungFrameConfigEntry


@callback
def async_token_updater(
    hass: HomeAssistant, entry: SamsungFrameConfigEntry
) -> Callable[[str | None], None]:
    """
    Return the function that stores the token of ``entry``.

    Storing it never reloads the entry, which has no update listener. A token
    that a new pairing stored meanwhile is kept: the change is about the old one.
    """
    known: str | None = entry.data["token"]

    @callback
    def update_token(token: str | None) -> None:
        nonlocal known
        if entry.data["token"] == known:
            hass.config_entries.async_update_entry(
                entry, data={**entry.data, "token": token}
            )
        known = token

    return update_token
