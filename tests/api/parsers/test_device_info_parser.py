import pytest

from custom_components.samsung_frame.api import SamsungFrameApiClientError
from custom_components.samsung_frame.api.parsers import parse_device_info
from custom_components.samsung_frame.models import SamsungFrameDeviceInfo

DEVICE = {
    "FrameTVSupport": "true",
    "id": "uuid:00000000-0000-4000-8000-000000000001",
    "modelName": "MODEL0001",
    "name": "Device 1",
    "wifiMac": "02:00:00:00:00:01",
}


def test_the_identity_and_the_capabilities_are_read():
    assert parse_device_info({"device": DEVICE}) == SamsungFrameDeviceInfo(
        device_id="00000000-0000-4000-8000-000000000001",
        name="Device 1",
        model_name="MODEL0001",
        mac="02:00:00:00:00:01",
        frame_tv_support=True,
    )


def test_the_mac_and_the_frame_support_are_optional():
    device = {
        key: value
        for key, value in DEVICE.items()
        if key not in ("wifiMac", "FrameTVSupport")
    }
    device_info = parse_device_info({"device": device})
    assert device_info.mac is None
    assert device_info.frame_tv_support is False


@pytest.mark.parametrize("value", [None, "", 7])
def test_a_tv_without_an_identifier_is_an_error(value):
    """``str(None)`` would become the identifier of the entry."""
    with pytest.raises(SamsungFrameApiClientError, match="no id"):
        parse_device_info({"device": {**DEVICE, "id": value}})


@pytest.mark.parametrize("value", [None, ""])
def test_a_tv_without_a_name_or_a_model_is_accepted(value):
    device = {**DEVICE, "name": value, "modelName": value}
    device_info = parse_device_info({"device": device})
    assert (device_info.name, device_info.model_name) == ("", "")


@pytest.mark.parametrize("payload", [None, [], {}, {"device": None}, {"device": []}])
def test_an_unexpected_answer_is_an_error(payload):
    with pytest.raises(SamsungFrameApiClientError):
        parse_device_info(payload)
