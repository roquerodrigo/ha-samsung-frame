"""Models of the artworks on the TV."""

from .art_state import SamsungFrameArtState
from .artwork_image import SamsungFrameArtworkImage
from .uploaded_artwork import SamsungFrameUploadedArtwork

__all__ = [
    "SamsungFrameArtState",
    "SamsungFrameArtworkImage",
    "SamsungFrameUploadedArtwork",
]
