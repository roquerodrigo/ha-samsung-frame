"""Coordinator that polls the art mode state of the TV."""

from typing import TYPE_CHECKING

from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
    UpdateFailedUnreachable,
)

from ..api import (
    SamsungFrameApiClientAuthenticationError,
    SamsungFrameApiClientCommunicationError,
    SamsungFrameApiClientError,
)
from ..const import DOMAIN, LOGGER

if TYPE_CHECKING:
    from datetime import timedelta

    from homeassistant.core import HomeAssistant

    from ..api import SamsungFrameApiClient
    from ..models import SamsungFrameArtState, SamsungFrameConfigEntry


class SamsungFrameArtStateCoordinator(DataUpdateCoordinator["SamsungFrameArtState"]):
    """Poll the art mode state of the TV."""

    config_entry: SamsungFrameConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        config_entry: SamsungFrameConfigEntry,
        client: SamsungFrameApiClient,
        scan_interval: timedelta,
    ) -> None:
        """Initialize the coordinator with the polling interval of the entry."""
        super().__init__(
            hass=hass,
            logger=LOGGER,
            config_entry=config_entry,
            name=DOMAIN,
            update_interval=scan_interval,
            always_update=False,
        )
        self._client = client

    async def _async_update_data(self) -> SamsungFrameArtState:
        """
        Fetch the art mode state from the TV.

        A TV that does not answer was turned off, which is ordinary and is what
        the entities have to show, so no failure is covered with old data.
        """
        try:
            art_state = await self._client.async_get_art_state()
        except SamsungFrameApiClientAuthenticationError as exception:
            raise ConfigEntryAuthFailed(
                translation_domain=DOMAIN,
                translation_key="pairing_rejected",
            ) from exception
        except SamsungFrameApiClientCommunicationError as exception:
            raise UpdateFailedUnreachable(
                translation_domain=DOMAIN,
                translation_key="tv_unreachable",
                translation_placeholders={"error": str(exception)},
            ) from exception
        except SamsungFrameApiClientError as exception:
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="unexpected_answer",
                translation_placeholders={"error": str(exception)},
            ) from exception
        self._async_forget_revoked_token()
        return art_state

    def _async_forget_revoked_token(self) -> None:
        """
        Stop storing a token the TV revoked.

        Presenting a revoked token makes the TV revoke the one the core Samsung
        TV integration holds as well, so both would need approval on every start.
        Only that very token is forgotten: a new pairing may have stored another
        one while the TV was being read.
        """
        revoked = self._client.revoked_token
        if revoked is None or self.config_entry.data["token"] != revoked:
            return
        self.hass.config_entries.async_update_entry(
            self.config_entry, data={**self.config_entry.data, "token": None}
        )
