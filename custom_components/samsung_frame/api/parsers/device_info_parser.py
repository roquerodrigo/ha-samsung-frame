"""Parser of the device information the TV reports over REST."""

from typing import TYPE_CHECKING

from ...models import SamsungFrameDeviceInfo
from ..exceptions import SamsungFrameApiClientError

if TYPE_CHECKING:
    from ...models import JsonValue


def parse_device_info(payload: JsonValue) -> SamsungFrameDeviceInfo:
    """
    Return the identity and the capabilities of the TV.

    Only the identifier is required: a TV may have an empty name.
    """
    device = payload.get("device") if isinstance(payload, dict) else None
    if not isinstance(device, dict):
        msg = "Failed to read the device information: no device in the answer"
        raise SamsungFrameApiClientError(msg)
    device_id = device.get("id")
    if not isinstance(device_id, str) or not device_id:
        msg = "Failed to read the device information: no id in the answer"
        raise SamsungFrameApiClientError(msg)
    mac = device.get("wifiMac")
    return SamsungFrameDeviceInfo(
        device_id=device_id.removeprefix("uuid:"),
        name=str(device.get("name") or ""),
        model_name=str(device.get("modelName") or ""),
        mac=mac if isinstance(mac, str) and mac else None,
        frame_tv_support=str(device.get("FrameTVSupport")).lower() == "true",
    )
