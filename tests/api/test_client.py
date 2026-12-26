import threading
from unittest.mock import patch

import pytest
import requests
from samsungtvws import exceptions as samsung_exceptions
from websocket import WebSocketConnectionClosedException, WebSocketTimeoutException

from custom_components.samsung_frame import UPLOAD_GRACE_SECONDS
from custom_components.samsung_frame.api import (
    SamsungFrameApiClient,
    SamsungFrameApiClientAuthenticationError,
    SamsungFrameApiClientCommunicationError,
    SamsungFrameApiClientError,
)
from custom_components.samsung_frame.api.client import (
    CLIENT_NAME,
    DELETE_TIMEOUT_SECONDS,
    MY_PHOTOS_CATEGORY,
    PAIRING_TIMEOUT_SECONDS,
    REQUEST_TIMEOUT_SECONDS,
    UPLOAD_TIMEOUT_SECONDS,
    WEBSOCKET_PORT,
)
from custom_components.samsung_frame.models import (
    SamsungFrameArtState,
    SamsungFrameArtworkImage,
    SamsungFrameDeviceInfo,
    SamsungFrameUploadedArtwork,
)

HOST = "192.168.1.50"
TOKEN = "12345678"

REST_DEVICE_INFO = {
    "device": {
        "FrameTVSupport": "true",
        "id": "uuid:784b12b6-0e03-4fd9-9c41-92eefcba3657",
        "modelName": "QN55LS03FAGXZD",
        "name": "Living Room TV",
        "wifiMac": "74:6d:fa:63:59:4d",
    }
}


@pytest.fixture
def art():
    with patch("custom_components.samsung_frame.api.client.SamsungTVArt") as art_class:
        instance = art_class.return_value
        instance.token = TOKEN
        instance.get_artmode.return_value = "on"
        instance.get_current.return_value = {"content_id": "MY_F0004"}
        instance.upload.return_value = "MY_F0020"
        instance.delete.return_value = True
        instance.available.return_value = [
            {"content_id": "MY_F0004", "category_id": "MY-C0002"},
            {"content_id": "MY_F0005", "category_id": "MY-C0002"},
        ]
        instance.delete_list.return_value = True
        instance.art_class = art_class
        yield instance


@pytest.fixture
def remote():
    with patch(
        "custom_components.samsung_frame.api.client.SamsungTVWS"
    ) as remote_class:
        instance = remote_class.return_value
        instance.token = "fresh-token"
        instance.remote_class = remote_class
        yield instance


@pytest.fixture
def rest():
    with patch(
        "custom_components.samsung_frame.api.client.SamsungTVRest"
    ) as rest_class:
        instance = rest_class.return_value
        instance.rest_device_info.return_value = REST_DEVICE_INFO
        instance.rest_class = rest_class
        yield instance


def _client(hass, token=TOKEN) -> SamsungFrameApiClient:
    return SamsungFrameApiClient(hass, host=HOST, token=token)


async def test_get_device_info_maps_rest_payload(hass, rest):
    device_info = await _client(hass).async_get_device_info()
    assert device_info == SamsungFrameDeviceInfo(
        device_id="784b12b6-0e03-4fd9-9c41-92eefcba3657",
        name="Living Room TV",
        model_name="QN55LS03FAGXZD",
        mac="74:6d:fa:63:59:4d",
        frame_tv_support=True,
    )
    rest.rest_class.assert_called_once_with(
        HOST, WEBSOCKET_PORT, REQUEST_TIMEOUT_SECONDS
    )


async def test_get_device_info_reports_missing_frame_support(hass, rest):
    rest.rest_device_info.return_value = {
        "device": {
            "id": "uuid:abc",
            "modelName": "QN65Q60",
            "name": "Bedroom TV",
        }
    }
    device_info = await _client(hass).async_get_device_info()
    assert device_info.frame_tv_support is False
    assert device_info.mac is None


async def test_get_device_info_unreachable_is_communication_error(hass, rest):
    rest.rest_device_info.side_effect = samsung_exceptions.HttpApiError("down")
    with pytest.raises(SamsungFrameApiClientCommunicationError):
        await _client(hass).async_get_device_info()


async def test_get_device_info_read_timeout_is_communication_error(hass, rest):
    rest.rest_device_info.side_effect = requests.ReadTimeout("slow")
    with pytest.raises(SamsungFrameApiClientCommunicationError):
        await _client(hass).async_get_device_info()


async def test_get_device_info_unexpected_payload_is_api_error(hass, rest):
    rest.rest_device_info.return_value = {}
    with pytest.raises(SamsungFrameApiClientError) as error:
        await _client(hass).async_get_device_info()
    assert not isinstance(error.value, SamsungFrameApiClientCommunicationError)


async def test_art_connection_uses_stored_token(hass, art):
    await _client(hass).async_get_art_state()
    art.art_class.assert_called_once_with(
        HOST,
        token=TOKEN,
        port=WEBSOCKET_PORT,
        timeout=REQUEST_TIMEOUT_SECONDS,
        key_press_delay=0,
        name=CLIENT_NAME,
    )
    art.open.assert_called_once()
    art.close.assert_called_once()


async def test_get_art_state(hass, art):
    assert await _client(hass).async_get_art_state() == SamsungFrameArtState(
        art_mode=True, current_artwork_id="MY_F0004"
    )


async def test_get_art_state_without_current_artwork(hass, art):
    art.get_artmode.return_value = "off"
    art.get_current.return_value = {}
    assert await _client(hass).async_get_art_state() == SamsungFrameArtState(
        art_mode=False, current_artwork_id=None
    )


async def test_pair_opens_the_remote_channel_and_keeps_the_new_token(hass, art, remote):
    client = _client(hass, token=None)
    assert await client.async_pair() == "fresh-token"
    remote.remote_class.assert_called_once_with(
        HOST,
        token=None,
        port=WEBSOCKET_PORT,
        timeout=PAIRING_TIMEOUT_SECONDS,
        key_press_delay=0,
        name=CLIENT_NAME,
    )
    remote.open.assert_called_once()
    remote.close.assert_called_once()
    art.art_class.assert_not_called()

    await client.async_get_art_state()
    assert art.art_class.call_args.kwargs["token"] == "fresh-token"


async def test_pair_refused_is_authentication_error(hass, remote):
    remote.open.side_effect = samsung_exceptions.UnauthorizedError({"event": "x"})
    with pytest.raises(SamsungFrameApiClientAuthenticationError):
        await _client(hass, token=None).async_pair()
    remote.close.assert_called_once()


async def test_pair_not_accepted_in_time_is_communication_error(hass, remote):
    remote.open.side_effect = WebSocketTimeoutException("timed out")
    with pytest.raises(SamsungFrameApiClientCommunicationError):
        await _client(hass, token=None).async_pair()


async def test_refused_connection_is_authentication_error(hass, art):
    art.open.side_effect = samsung_exceptions.UnauthorizedError({"event": "x"})
    with pytest.raises(SamsungFrameApiClientAuthenticationError):
        await _client(hass).async_get_art_state()
    art.close.assert_called_once()


async def test_rejected_token_is_authentication_error(hass, art):
    art.open.side_effect = samsung_exceptions.ConnectionFailure(
        {"event": "ms.channel.timeOut"}
    )
    with pytest.raises(
        SamsungFrameApiClientAuthenticationError,
        match="the TV no longer accepts the pairing",
    ):
        await _client(hass).async_get_art_state()
    assert [call.kwargs["token"] for call in art.art_class.call_args_list] == [
        TOKEN,
        None,
    ]


async def test_revoked_token_falls_back_to_a_tokenless_connection(hass, art):
    art.open.side_effect = [
        samsung_exceptions.ConnectionFailure({"event": "ms.channel.timeOut"}),
        None,
        None,
    ]
    client = _client(hass)
    assert await client.async_get_art_state() == SamsungFrameArtState(
        art_mode=True, current_artwork_id="MY_F0004"
    )
    await client.async_get_art_state()
    assert [call.kwargs["token"] for call in art.art_class.call_args_list] == [
        TOKEN,
        None,
        None,
    ]
    assert client.revoked_token == TOKEN


@pytest.mark.parametrize(
    "second_failure",
    [
        samsung_exceptions.ConnectionFailure({"event": "ms.channel.timeOut"}),
        samsung_exceptions.UnauthorizedError({"event": "ms.channel.unauthorized"}),
        WebSocketTimeoutException("timed out"),
    ],
)
async def test_a_tv_that_refuses_both_attempts_keeps_the_token(
    hass, art, second_failure
):
    art.open.side_effect = [
        samsung_exceptions.ConnectionFailure({"event": "ms.channel.timeOut"}),
        second_failure,
        None,
    ]
    client = _client(hass)
    with pytest.raises(SamsungFrameApiClientError):
        await client.async_get_art_state()
    assert client.revoked_token is None
    await client.async_get_art_state()
    assert art.art_class.call_args.kwargs["token"] == TOKEN


async def test_a_token_received_on_the_art_channel_is_ignored(hass, art):
    art.token = "another-token"
    client = _client(hass)
    await client.async_get_art_state()
    await client.async_get_art_state()
    assert [call.kwargs["token"] for call in art.art_class.call_args_list] == [
        TOKEN,
        TOKEN,
    ]
    assert client.revoked_token is None


async def test_missing_token_is_not_retried(hass, art):
    art.open.side_effect = samsung_exceptions.ConnectionFailure(
        {"event": "ms.channel.timeOut"}
    )
    with pytest.raises(SamsungFrameApiClientAuthenticationError):
        await _client(hass, token=None).async_get_art_state()
    art.art_class.assert_called_once()


async def test_other_channel_failures_are_not_retried(hass, art):
    art.open.side_effect = samsung_exceptions.ConnectionFailure({"event": "ms.error"})
    with pytest.raises(SamsungFrameApiClientCommunicationError):
        await _client(hass).async_get_art_state()
    art.art_class.assert_called_once()


async def test_pairing_not_accepted_is_communication_error(hass, remote):
    remote.open.side_effect = samsung_exceptions.ConnectionFailure(
        {"event": "ms.channel.timeOut"}
    )
    with pytest.raises(SamsungFrameApiClientCommunicationError):
        await _client(hass, token=None).async_pair()


async def test_unexpected_channel_event_is_communication_error(hass, art):
    art.open.side_effect = samsung_exceptions.ConnectionFailure({"event": "ms.error"})
    with pytest.raises(SamsungFrameApiClientCommunicationError):
        await _client(hass).async_get_art_state()


async def test_channel_failure_without_payload_is_communication_error(hass, art):
    art.open.side_effect = samsung_exceptions.ConnectionFailure
    with pytest.raises(SamsungFrameApiClientCommunicationError):
        await _client(hass).async_get_art_state()


async def test_timeout_is_communication_error(hass, art):
    art.open.side_effect = WebSocketTimeoutException("timed out")
    with pytest.raises(SamsungFrameApiClientCommunicationError):
        await _client(hass).async_get_art_state()


async def test_unreachable_tv_is_communication_error(hass, art):
    art.open.side_effect = ConnectionRefusedError("refused")
    with pytest.raises(SamsungFrameApiClientCommunicationError):
        await _client(hass).async_get_art_state()


async def test_rejected_request_is_api_error(hass, art):
    art.set_artmode.side_effect = samsung_exceptions.ResponseError("error -1")
    with pytest.raises(SamsungFrameApiClientError):
        await _client(hass).async_set_art_mode(enabled=False)
    art.close.assert_called_once()


async def test_set_art_mode(hass, art):
    await _client(hass).async_set_art_mode(enabled=False)
    assert art.set_artmode.call_args.args == (False,)


async def test_set_art_mode_already_in_place_sends_nothing(hass, art):
    await _client(hass).async_set_art_mode(enabled=True)
    art.set_artmode.assert_not_called()


async def test_upload_artwork_and_show_it(hass, art):
    image = SamsungFrameArtworkImage(content=b"\xff\xd8\xffdata", file_type="jpg")
    uploaded = await _client(hass).async_upload_artwork(
        image, "shadowbox_polar", show=True
    )
    assert uploaded == SamsungFrameUploadedArtwork("MY_F0020", is_shown=True)
    art.upload.assert_called_once_with(
        b"\xff\xd8\xffdata",
        matte="shadowbox_polar",
        portrait_matte="shadowbox_polar",
        file_type="jpg",
    )
    art.select_image.assert_called_once_with("MY_F0020", show=True)
    assert art.art_class.call_args.kwargs["timeout"] == UPLOAD_TIMEOUT_SECONDS


async def test_upload_artwork_without_showing_it(hass, art):
    image = SamsungFrameArtworkImage(content=b"png", file_type="png")
    uploaded = await _client(hass).async_upload_artwork(image, "none", show=False)
    assert uploaded == SamsungFrameUploadedArtwork("MY_F0020", is_shown=False)
    art.select_image.assert_not_called()


async def test_an_upload_the_tv_would_not_show_is_not_lost(hass, art):
    art.select_image.side_effect = samsung_exceptions.ResponseError("error -1")
    image = SamsungFrameArtworkImage(content=b"png", file_type="png")
    uploaded = await _client(hass).async_upload_artwork(image, "none", show=True)
    assert uploaded == SamsungFrameUploadedArtwork("MY_F0020", is_shown=False)
    art.close.assert_called_once()


async def test_select_artwork(hass, art):
    await _client(hass).async_select_artwork("MY_F0004", show=False)
    art.select_image.assert_called_once_with("MY_F0004", show=False)


async def test_delete_artwork(hass, art):
    await _client(hass).async_delete_artwork("MY_F0004")
    art.delete.assert_called_once_with("MY_F0004")


async def test_delete_artwork_kept_by_tv_is_api_error(hass, art):
    art.delete.return_value = False
    with pytest.raises(SamsungFrameApiClientError):
        await _client(hass).async_delete_artwork("MY_F0004")


async def test_delete_photos_skips_those_no_longer_on_the_tv(hass, art):
    deleted = await _client(hass).async_delete_photos(
        frozenset({"MY_F0005", "MY_F0009"})
    )
    assert deleted == ("MY_F0005",)
    art.available.assert_called_once_with(MY_PHOTOS_CATEGORY)
    art.delete_list.assert_called_once_with(("MY_F0005",))
    assert art.art_class.call_args.kwargs["timeout"] == DELETE_TIMEOUT_SECONDS


async def test_delete_photos_already_gone_sends_nothing(hass, art):
    deleted = await _client(hass).async_delete_photos(frozenset({"MY_F0009"}))
    assert deleted == ()
    art.delete_list.assert_not_called()


async def test_delete_all_photos(hass, art):
    deleted = await _client(hass).async_delete_all_photos()
    assert deleted == ("MY_F0004", "MY_F0005")
    art.delete_list.assert_called_once_with(("MY_F0004", "MY_F0005"))


async def test_delete_photos_kept_by_tv_is_api_error(hass, art):
    art.delete_list.return_value = False
    with pytest.raises(SamsungFrameApiClientError):
        await _client(hass).async_delete_all_photos()


async def test_delete_photos_unexpected_listing_is_api_error(hass, art):
    art.available.return_value = [{"category_id": "MY-C0002"}]
    with pytest.raises(SamsungFrameApiClientError):
        await _client(hass).async_delete_all_photos()


async def test_error_message_does_not_leak_token(hass, art):
    art.open.side_effect = OSError("wss://tv?token=12345678 unreachable")
    with pytest.raises(SamsungFrameApiClientCommunicationError) as error:
        await _client(hass).async_get_art_state()
    assert "12345678" not in str(error.value)


async def test_leaving_an_unknown_art_mode_is_sent(hass, art):
    art.get_artmode.return_value = {"event": "artmode_status"}
    await _client(hass).async_set_art_mode(enabled=False)
    art.set_artmode.assert_called_once_with(False)  # noqa: FBT003 -- signature of the library


def test_the_time_limits():
    assert REQUEST_TIMEOUT_SECONDS == 10
    assert PAIRING_TIMEOUT_SECONDS == 30
    assert UPLOAD_TIMEOUT_SECONDS == 60
    assert DELETE_TIMEOUT_SECONDS == 60
    assert 3 * UPLOAD_TIMEOUT_SECONDS < UPLOAD_GRACE_SECONDS


@pytest.fixture
def hanging_channel():
    """Return what waits for a TV that never answers, until it is aborted."""

    def hang_on(channel):
        aborted = threading.Event()
        channel.connection.abort.side_effect = aborted.set

        def hang(*_, **__):
            assert aborted.wait(5), "nothing aborted the channel"
            raise WebSocketConnectionClosedException

        return hang

    return hang_on


NO_ANSWER = r"the TV did not answer within 0\.05 seconds"
CLIENT_MODULE = "custom_components.samsung_frame.api.client"


@pytest.mark.parametrize("step", ["open", "upload"])
async def test_every_step_of_an_operation_has_a_time_limit(
    hass, art, hanging_channel, step
):
    getattr(art, step).side_effect = hanging_channel(art)
    image = SamsungFrameArtworkImage(content=b"png", file_type="png")
    with (
        patch(f"{CLIENT_MODULE}.UPLOAD_TIMEOUT_SECONDS", 0.05),
        pytest.raises(SamsungFrameApiClientCommunicationError, match=NO_ANSWER),
    ):
        await _client(hass).async_upload_artwork(image, "none", show=False)
    art.close.assert_called()


async def test_pairing_has_a_time_limit(hass, remote, hanging_channel):
    remote.open.side_effect = hanging_channel(remote)
    with (
        patch(f"{CLIENT_MODULE}.PAIRING_TIMEOUT_SECONDS", 0.05),
        pytest.raises(SamsungFrameApiClientCommunicationError, match=NO_ANSWER),
    ):
        await _client(hass, token=None).async_pair()
    remote.close.assert_called_once()
