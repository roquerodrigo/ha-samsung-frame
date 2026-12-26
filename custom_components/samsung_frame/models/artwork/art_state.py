"""Art mode state polled by the coordinator."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SamsungFrameArtState:
    """Art mode status and the artwork currently selected on the TV."""

    art_mode: bool | None
    current_artwork_id: str | None
