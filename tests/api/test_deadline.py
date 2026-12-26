import threading
from unittest.mock import MagicMock

import pytest
from samsungtvws import exceptions as samsung_exceptions
from websocket import WebSocketConnectionClosedException, WebSocketTimeoutException

from custom_components.samsung_frame.api import (
    SamsungFrameApiClientCommunicationError,
)
from custom_components.samsung_frame.api.deadline import deadline


def _hang_until_aborted(channel: MagicMock, seconds: float) -> None:
    aborted = threading.Event()
    channel.connection.abort.side_effect = aborted.set
    with deadline(channel, seconds, "read the art mode state"):
        assert aborted.wait(5)
        raise WebSocketConnectionClosedException


def _hang_without_connection(channel: MagicMock, seconds: float) -> None:
    channel.connection = None
    with deadline(channel, seconds, "pair with the TV"):
        threading.Event().wait(seconds * 20)
        raise WebSocketTimeoutException


def _fail_in_time(channel: MagicMock) -> None:
    with deadline(channel, 5, "read the art mode state"):
        raise samsung_exceptions.ResponseError


def test_deadline_aborts_a_channel_the_tv_stops_answering():
    with pytest.raises(
        SamsungFrameApiClientCommunicationError,
        match=r"the TV did not answer within 0\.05 seconds",
    ):
        _hang_until_aborted(MagicMock(), 0.05)


def test_deadline_expires_before_the_connection_exists():
    with pytest.raises(SamsungFrameApiClientCommunicationError):
        _hang_without_connection(MagicMock(), 0.01)


def test_deadline_keeps_errors_raised_in_time():
    channel = MagicMock()
    with pytest.raises(samsung_exceptions.ResponseError):
        _fail_in_time(channel)
    channel.connection.abort.assert_not_called()


def test_deadline_is_cancelled_when_the_operation_finishes():
    channel = MagicMock()
    with deadline(channel, 0.05, "read the art mode state"):
        pass
    threading.Event().wait(0.2)
    channel.connection.abort.assert_not_called()
