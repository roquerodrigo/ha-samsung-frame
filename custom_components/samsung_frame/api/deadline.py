"""Time limit of a whole operation on a channel of the TV."""

import threading
from contextlib import contextmanager
from typing import TYPE_CHECKING

from .exceptions import SamsungFrameApiClientCommunicationError

if TYPE_CHECKING:
    from collections.abc import Iterator

    from samsungtvws.connection import SamsungTVWSConnection


@contextmanager
def deadline(
    channel: SamsungTVWSConnection, seconds: float, action: str
) -> Iterator[None]:
    """
    Abort the channel once the operation outlives ``seconds``.

    The TV pings every few seconds, which restarts the per-read socket timeout,
    so a channel the TV stops answering would otherwise block forever.
    """
    expired = threading.Event()

    def abort() -> None:
        expired.set()
        if channel.connection is not None:
            channel.connection.abort()

    timer = threading.Timer(seconds, abort)
    timer.daemon = True
    timer.start()
    try:
        yield
    except Exception as exception:
        if expired.is_set():
            msg = f"Failed to {action}: the TV did not answer within {seconds} seconds"
            raise SamsungFrameApiClientCommunicationError(msg) from exception
        raise
    finally:
        timer.cancel()
