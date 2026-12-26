"""Parser of the device information the TV reports over REST."""

from typing import TYPE_CHECKING

from ...models import SamsungFrameDeviceInfo
from ..exceptions import SamsungFrameApiClientError

if TYPE_CHECKING:
    from ...models import JsonValue


def parse_device_info(payload: JsonValue) -> SamsungFrameDeviceInfo:
    """Return the identity and the capabilities of the TV."""
    device = payload.get("device") if isinstance(payload, dict) else None
    if not isinstance(device, dict):
        msg = "Failed to read the device information: no device in the answer"
        raise SamsungFrameApiClientError(msg)
    mac = device.get("wifiMac")
    return SamsungFrameDeviceInfo(
        device_id=_required_text(device, "id").removeprefix("uuid:"),
        name=_required_text(device, "name"),
        model_name=_required_text(device, "modelName"),
        mac=mac if isinstance(mac, str) and mac else None,
        frame_tv_support=str(device.get("FrameTVSupport")).lower() == "true",
    )


def _required_text(device: dict[str, JsonValue], key: str) -> str:
    value = device.get(key)
    if not isinstance(value, str) or not value:
        msg = f"Failed to read the device information: no {key} in the answer"
        raise SamsungFrameApiClientError(msg)
    return value
