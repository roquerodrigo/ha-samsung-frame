"""Device information the TV reports over REST."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SamsungFrameDeviceInfo:
    """Identity and capabilities of the TV."""

    device_id: str
    name: str
    model_name: str
    mac: str | None
    frame_tv_support: bool
