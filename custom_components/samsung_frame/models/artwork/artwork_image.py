"""Image ready to be uploaded to the TV."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SamsungFrameArtworkImage:
    """Raw image bytes and the file type the TV expects for them."""

    content: bytes
    file_type: str
