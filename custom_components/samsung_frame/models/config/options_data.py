"""Typed shape of the options writable by the options flow."""

from typing import TypedDict


class SamsungFrameOptionsData(TypedDict, total=False):
    """Shape of the options writable by the options flow."""

    scan_interval: int
