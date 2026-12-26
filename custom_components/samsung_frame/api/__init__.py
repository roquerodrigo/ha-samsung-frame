"""Client for the Art Mode API of the TV."""

from .client import SamsungFrameApiClient
from .exceptions import (
    SamsungFrameApiClientAuthenticationError,
    SamsungFrameApiClientCommunicationError,
    SamsungFrameApiClientError,
)

__all__ = [
    "SamsungFrameApiClient",
    "SamsungFrameApiClientAuthenticationError",
    "SamsungFrameApiClientCommunicationError",
    "SamsungFrameApiClientError",
]
