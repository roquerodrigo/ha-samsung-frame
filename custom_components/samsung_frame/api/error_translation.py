"""Map the errors of the upstream library onto those of the client."""

import re
from contextlib import contextmanager
from typing import TYPE_CHECKING

import requests
from samsungtvws import exceptions as samsung_exceptions
from websocket import WebSocketException

from .exceptions import (
    SamsungFrameApiClientAuthenticationError,
    SamsungFrameApiClientCommunicationError,
    SamsungFrameApiClientError,
)

if TYPE_CHECKING:
    from collections.abc import Iterator

_TOKEN_QUERY = re.compile(r"token=[^&\s'\"]+")
_CHANNEL_TIMEOUT_EVENT = "ms.channel.timeOut"

_COMMUNICATION_ERRORS: tuple[type[Exception], ...] = (
    samsung_exceptions.ConnectionFailure,
    samsung_exceptions.HttpApiError,
    requests.RequestException,
    WebSocketException,
    OSError,
)
_RESPONSE_ERRORS: tuple[type[Exception], ...] = (
    samsung_exceptions.ResponseError,
    samsung_exceptions.MessageError,
    KeyError,
    TypeError,
    ValueError,
)


def is_channel_timeout(exception: samsung_exceptions.ConnectionFailure) -> bool:
    """Return whether the TV closed the channel without accepting the client."""
    response = exception.args[0] if exception.args else None
    return (
        isinstance(response, dict) and response.get("event") == _CHANNEL_TIMEOUT_EVENT
    )


@contextmanager
def translated_errors(action: str, *, pairing: bool = False) -> Iterator[None]:
    """
    Raise the errors of the upstream library as errors of the client.

    Outside pairing, a channel timeout means the TV no longer accepts the
    stored token, which only a new pairing fixes.
    """
    try:
        yield
    except samsung_exceptions.UnauthorizedError as exception:
        msg = f"Failed to {action}: the TV refused the connection"
        raise SamsungFrameApiClientAuthenticationError(msg) from exception
    except samsung_exceptions.ConnectionFailure as exception:
        if is_channel_timeout(exception) and not pairing:
            msg = f"Failed to {action}: the TV no longer accepts the pairing"
            raise SamsungFrameApiClientAuthenticationError(msg) from exception
        msg = f"Failed to {action}: {_sanitized_error_text(exception)}"
        raise SamsungFrameApiClientCommunicationError(msg) from exception
    except _COMMUNICATION_ERRORS as exception:
        msg = f"Failed to {action}: {_sanitized_error_text(exception)}"
        raise SamsungFrameApiClientCommunicationError(msg) from exception
    except _RESPONSE_ERRORS as exception:
        msg = f"Failed to {action}: {_sanitized_error_text(exception)}"
        raise SamsungFrameApiClientError(msg) from exception


def _sanitized_error_text(exception: BaseException) -> str:
    """Strip the pairing token from upstream error text before it reaches the log."""
    return _TOKEN_QUERY.sub("token=<redacted>", str(exception))
