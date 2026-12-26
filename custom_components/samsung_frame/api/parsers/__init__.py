"""Parsers that turn the answers of the TV into models."""

from .art_state_parser import parse_art_state
from .device_info_parser import parse_device_info
from .photo_list_parser import parse_photo_list

__all__ = ["parse_art_state", "parse_device_info", "parse_photo_list"]
