"""Models of what a config entry persists and of what its forms return."""

from .config_data import SamsungFrameConfigData
from .host_input import SamsungFrameHostInput
from .options_data import SamsungFrameOptionsData

__all__ = [
    "SamsungFrameConfigData",
    "SamsungFrameHostInput",
    "SamsungFrameOptionsData",
]
