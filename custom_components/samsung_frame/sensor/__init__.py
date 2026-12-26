"""Sensor platform for samsung_frame."""

from typing import TYPE_CHECKING

from .current_artwork_sensor import SamsungFrameCurrentArtworkSensor

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from ..models import SamsungFrameConfigEntry

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,  # noqa: ARG001 -- part of the signature Home Assistant calls
    entry: SamsungFrameConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the sensors of an entry."""
    async_add_entities(
        [SamsungFrameCurrentArtworkSensor(entry.runtime_data.coordinator)]
    )
