"""Runtime data stored on the config entry."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry

    from ..api import SamsungFrameApiClient
    from ..coordinators import SamsungFrameArtStateCoordinator
    from ..storage import SamsungFrameArtworkNames
    from .tv import SamsungFrameDeviceInfo


@dataclass(frozen=True, slots=True)
class SamsungFrameData:
    """What a loaded entry of a Samsung The Frame TV holds."""

    client: SamsungFrameApiClient
    artwork_names: SamsungFrameArtworkNames
    coordinator: SamsungFrameArtStateCoordinator
    device_info: SamsungFrameDeviceInfo


type SamsungFrameConfigEntry = ConfigEntry[SamsungFrameData]
