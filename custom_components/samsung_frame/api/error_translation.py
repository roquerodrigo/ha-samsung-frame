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
    # The library asserts and reads the answers of the TV without checking them.
    AssertionError,
    AttributeError,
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

    The upstream error is not chained: its text may hold the URL of the channel,
    pairing token included, and the traceback would print it.
    """
    try:
        yield
    except samsung_exceptions.UnauthorizedError:
        msg = f"Failed to {action}: the TV refused the connection"
        raise SamsungFrameApiClientAuthenticationError(msg) from None
    except samsung_exceptions.ConnectionFailure as exception:
        if is_channel_timeout(exception) and not pairing:
            msg = f"Failed to {action}: the TV no longer accepts the pairing"
            raise SamsungFrameApiClientAuthenticationError(msg) from None
        msg = f"Failed to {action}: {_describe(exception)}"
        raise SamsungFrameApiClientCommunicationError(msg) from None
    except _COMMUNICATION_ERRORS as exception:
        msg = f"Failed to {action}: {_describe(exception)}"
        raise SamsungFrameApiClientCommunicationError(msg) from None
    except _RESPONSE_ERRORS as exception:
        msg = f"Failed to {action}: {_describe(exception)}"
        raise SamsungFrameApiClientError(msg) from None


def _describe(exception: Exception) -> str:
    """Return the cause without the pairing token or the address of the TV."""
    if isinstance(exception, requests.RequestException):
        return type(exception).__name__
    if exception.args and isinstance(exception.args[0], dict):
        # A whole frame, which may list the paired clients with their tokens.
        return f"unexpected event {exception.args[0].get('event')}"
    text = _TOKEN_QUERY.sub("token=<redacted>", str(exception))
    return text or type(exception).__name__
