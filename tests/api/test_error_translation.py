import traceback

import pytest
import requests
from samsungtvws import exceptions as samsung_exceptions
from websocket import WebSocketTimeoutException

from custom_components.samsung_frame.api import (
    SamsungFrameApiClientCommunicationError,
    SamsungFrameApiClientError,
)
from custom_components.samsung_frame.api.error_translation import translated_errors


def _translate(error):
    with pytest.raises(SamsungFrameApiClientError) as caught, translated_errors("read"):
        raise error
    return caught.value


@pytest.mark.parametrize(
    "error",
    [
        AssertionError(),
        AttributeError("'list' object has no attribute 'get'"),
        KeyError("content_id"),
        samsung_exceptions.MessageError("odd"),
        samsung_exceptions.ResponseError("error -1"),
    ],
)
def test_what_the_tv_answers_wrong_is_not_a_connection_error(error):
    translated = _translate(error)
    assert not isinstance(translated, SamsungFrameApiClientCommunicationError)


@pytest.mark.parametrize(
    "error",
    [TimeoutError(), WebSocketTimeoutException(), samsung_exceptions.HttpApiError()],
)
def test_an_error_without_a_text_still_says_what_happened(error):
    assert str(_translate(error)) == f"Failed to read: {type(error).__name__}"


@pytest.mark.parametrize(
    "error",
    [
        OSError("wss://192.0.2.10:8002/api/v2/channels/x?name=SA&token=test-token"),
        samsung_exceptions.ConnectionFailure(
            {"event": "ms.error", "data": {"token": "test-token"}}
        ),
        samsung_exceptions.UnauthorizedError({"data": {"token": "test-token"}}),
    ],
)
def test_the_token_is_in_neither_the_text_nor_the_traceback(error):
    text = "".join(traceback.format_exception(_translate(error)))
    assert "test-token" not in text


def test_the_address_of_the_tv_stays_out_of_the_text():
    error = requests.ReadTimeout("HTTPSConnectionPool(host='192.0.2.10', port=8002)")
    assert str(_translate(error)) == "Failed to read: ReadTimeout"
