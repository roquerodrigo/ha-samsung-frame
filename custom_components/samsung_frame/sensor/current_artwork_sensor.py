"""Sensor with the artwork selected on the TV."""

from homeassistant.components.sensor import SensorEntity

from ..entities import SamsungFrameEntity


class SamsungFrameCurrentArtworkSensor(SamsungFrameEntity, SensorEntity):
    """Artwork currently selected on the TV."""

    _attr_icon = "mdi:image-outline"
    _attr_translation_key = "current_artwork"

    @property
    def unique_id(self) -> str:
        """Return a unique id derived from the TV identifier."""
        return f"{self.device_id}_current_artwork"

    @property
    def native_value(self) -> str | None:
        """Return the name of the selected artwork, or its id when it has none."""
        content_id = self.coordinator.data.current_artwork_id
        if content_id is None:
            return None
        names = self.coordinator.config_entry.runtime_data.artwork_names
        return names.get(content_id) or content_id

    @property
    def extra_state_attributes(self) -> dict[str, str | None]:
        """Return the content id the actions expect."""
        return {"content_id": self.coordinator.data.current_artwork_id}
