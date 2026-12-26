"""Diagnostics support for samsung_frame."""

from dataclasses import asdict
from typing import TYPE_CHECKING

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.config_entries import ConfigEntryState

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from .models import SamsungFrameConfigEntry, SamsungFrameDiagnosticsPayload

TO_REDACT: frozenset[str] = frozenset({"device_id", "host", "mac", "name", "token"})


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant,  # noqa: ARG001 -- part of the signature Home Assistant calls
    entry: SamsungFrameConfigEntry,
) -> SamsungFrameDiagnosticsPayload:
    """
    Return diagnostics without the entry title, which is the name of the TV.

    They are also asked for when the TV is off, and the runtime data only exists
    on a loaded entry.
    """
    device = None
    art_state = None
    if entry.state is ConfigEntryState.LOADED:
        device = async_redact_data(asdict(entry.runtime_data.device_info), TO_REDACT)
        art_state = asdict(entry.runtime_data.coordinator.data)
    return {
        "entry": {
            "version": entry.version,
            "domain": entry.domain,
            "data": async_redact_data(entry.data, TO_REDACT),
            "options": async_redact_data(entry.options, TO_REDACT),
        },
        "device": device,
        "coordinator_data": art_state,
    }
