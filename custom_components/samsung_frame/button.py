"""Button platform for samsung_frame."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.exceptions import HomeAssistantError

from .const import DOMAIN
from .entity import SamsungFrameEntity
from .exceptions import SamsungFrameApiClientError

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddEntitiesCallback

    from .data import SamsungFrameConfigEntry


async def async_setup_entry(
    hass: HomeAssistant,  # noqa: ARG001
    entry: SamsungFrameConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the button platform."""
    async_add_entities(
        [SamsungFrameDeleteAllPhotosButton(coordinator=entry.runtime_data.coordinator)],
    )


class SamsungFrameDeleteAllPhotosButton(SamsungFrameEntity, ButtonEntity):
    """
    Delete every photo under My Photos, leaving the Art Store untouched.

    It is a configuration entity so auto-generated dashboards leave it out:
    a stray tap wipes the collection.
    """

    _attr_translation_key = "delete_all_photos"
    _attr_entity_category = EntityCategory.CONFIG

    @property
    def unique_id(self) -> str:
        """Return a unique id derived from the TV identifier."""
        return f"{self.device_id}_delete_all_photos"

    async def async_press(self) -> None:
        """Delete the photos together with their names."""
        runtime_data = self.coordinator.config_entry.runtime_data
        try:
            deleted = await runtime_data.client.async_delete_all_photos()
        except SamsungFrameApiClientError as exception:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="delete_all_photos_failed",
            ) from exception
        await runtime_data.artwork_names.async_remove_many(deleted)
        await self.coordinator.async_request_refresh()
