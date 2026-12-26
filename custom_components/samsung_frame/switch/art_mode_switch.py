"""Switch of the art mode."""

from dataclasses import replace

from homeassistant.components.switch import SwitchEntity

from ..coordinators import async_run_command
from ..entities import SamsungFrameEntity


class SamsungFrameArtModeSwitch(SamsungFrameEntity, SwitchEntity):
    """Switch between art mode and regular TV content."""

    _attr_icon = "mdi:image-frame"
    _attr_translation_key = "art_mode"

    @property
    def unique_id(self) -> str:
        """Return a unique id derived from the TV identifier."""
        return f"{self.device_id}_art_mode"

    @property
    def is_on(self) -> bool | None:
        """Return whether the TV is showing art, ``None`` when it does not say."""
        return self.coordinator.data.art_mode

    async def async_turn_on(self, **kwargs: bool) -> None:  # noqa: ARG002 -- part of the signature Home Assistant calls
        """Show art on the TV."""
        await self._async_set_art_mode(enabled=True)

    async def async_turn_off(self, **kwargs: bool) -> None:  # noqa: ARG002 -- part of the signature Home Assistant calls
        """Leave art mode."""
        await self._async_set_art_mode(enabled=False)

    async def _async_set_art_mode(self, *, enabled: bool) -> None:
        """Change the art mode and show it without waiting for the next poll."""
        client = self.coordinator.config_entry.runtime_data.client
        await async_run_command(
            self.coordinator,
            client.async_set_art_mode(enabled=enabled),
            translation_key="art_mode_failed",
        )
        self.coordinator.async_set_updated_data(
            replace(self.coordinator.data, art_mode=enabled)
        )
