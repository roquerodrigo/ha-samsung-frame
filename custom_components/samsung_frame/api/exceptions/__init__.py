"""Exceptions raised by the API client."""

from .api_client_authentication_error import SamsungFrameApiClientAuthenticationError
from .api_client_communication_error import SamsungFrameApiClientCommunicationError
from .api_client_error import SamsungFrameApiClientError

__all__ = [
    "SamsungFrameApiClientAuthenticationError",
    "SamsungFrameApiClientCommunicationError",
    "SamsungFrameApiClientError",
]
