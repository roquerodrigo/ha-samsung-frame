"""Gallery page listing artworks: recent additions, a collection or an artist."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .artwork import ReframedArtwork


@dataclass(frozen=True, slots=True)
class ReframedArtworkPage:
    """Heading of the page and the artworks it lists, in page order."""

    title: str
    artworks: tuple[ReframedArtwork, ...]
