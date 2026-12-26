"""Payload of the diagnostics dump."""

from typing import TYPE_CHECKING, TypedDict

if TYPE_CHECKING:
    from ..json_types import JsonObject
    from .diagnostics_entry import SamsungFrameDiagnosticsEntry


class SamsungFrameDiagnosticsPayload(TypedDict):
    """Payload of the diagnostics dump."""

    entry: SamsungFrameDiagnosticsEntry
    device: JsonObject | None
    coordinator_data: JsonObject | None
