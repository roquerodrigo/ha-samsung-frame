"""Typed shape of the connection settings persisted on the config entry."""

from typing import TypedDict


class SamsungFrameConfigData(TypedDict):
    """Shape of the connection settings persisted on the config entry."""

    host: str
    token: str | None
