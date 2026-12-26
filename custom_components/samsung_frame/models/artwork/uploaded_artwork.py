"""Outcome of an upload."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SamsungFrameUploadedArtwork:
    """Artwork that is on the TV, and whether the TV was made to show it."""

    content_id: str
    is_shown: bool
