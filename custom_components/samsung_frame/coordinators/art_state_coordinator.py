"""Coordinator that polls the art mode state of the TV."""

from typing import TYPE_CHECKING

from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from ..api import (
    SamsungFrameApiClientAuthenticationError,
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
        """Fetch the art mode state from the TV."""
        try:
            return await self._client.async_get_art_state()
        except SamsungFrameApiClientAuthenticationError as exception:
            raise ConfigEntryAuthFailed(exception) from exception
        except SamsungFrameApiClientError as exception:
            raise UpdateFailed(exception) from exception
