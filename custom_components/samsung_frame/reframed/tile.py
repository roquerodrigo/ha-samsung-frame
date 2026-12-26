"""Linked image tile scraped from a Reframed Gallery page."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ReframedTile:
    """Link target, caption and image of one tile on a gallery page."""

    path: str
    title: str
    image_source: str
