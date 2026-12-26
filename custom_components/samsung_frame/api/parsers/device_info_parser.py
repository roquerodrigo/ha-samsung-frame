"""Parser of the device information the TV reports over REST."""

from typing import TYPE_CHECKING

from ...models import SamsungFrameDeviceInfo

if TYPE_CHECKING:
    from ...models import JsonObject


def parse_device_info(device: JsonObject) -> SamsungFrameDeviceInfo:
    """Return the identity and the capabilities of the TV."""
    mac = device.get("wifiMac")
    return SamsungFrameDeviceInfo(
        device_id=str(device["id"]).removeprefix("uuid:"),
        name=str(device["name"]),
        model_name=str(device["modelName"]),
        mac=str(mac) if mac else None,
        frame_tv_support=str(device.get("FrameTVSupport")).lower() == "true",
    )
