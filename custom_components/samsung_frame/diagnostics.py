"""Diagnostics support for samsung_frame."""

from dataclasses import asdict
from typing import TYPE_CHECKING

from homeassistant.components.diagnostics import async_redact_data

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from .models import SamsungFrameConfigEntry, SamsungFrameDiagnosticsPayload

TO_REDACT: frozenset[str] = frozenset({"token", "mac"})


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant,  # noqa: ARG001 -- part of the signature Home Assistant calls
    entry: SamsungFrameConfigEntry,
) -> SamsungFrameDiagnosticsPayload:
    """Return diagnostics for a config entry."""
    runtime_data = entry.runtime_data
    return {
        "entry": {
            "title": entry.title,
            "version": entry.version,
            "domain": entry.domain,
            "data": async_redact_data(entry.data, TO_REDACT),
            "options": async_redact_data(entry.options, TO_REDACT),
        },
        "device": async_redact_data(asdict(runtime_data.device_info), TO_REDACT),
        "coordinator_data": asdict(runtime_data.coordinator.data),
    }
