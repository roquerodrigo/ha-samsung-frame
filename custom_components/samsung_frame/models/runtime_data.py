"""Runtime data stored on the config entry."""

import asyncio
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry

    from ..api import SamsungFrameApiClient
    from ..coordinators import SamsungFrameArtStateCoordinator
    from ..storage import SamsungFrameArtworkNames
    from .tv import SamsungFrameDeviceInfo


@dataclass(frozen=True, slots=True)
class SamsungFrameData:
    """
    What a loaded entry of a Samsung The Frame TV holds.

    ``upload_lock`` is held from the start of an upload until its artwork has a
    name.
    """

    client: SamsungFrameApiClient
    artwork_names: SamsungFrameArtworkNames
    coordinator: SamsungFrameArtStateCoordinator
    device_info: SamsungFrameDeviceInfo
    upload_lock: asyncio.Lock = field(default_factory=asyncio.Lock)


type SamsungFrameConfigEntry = ConfigEntry[SamsungFrameData]
