"""Button that deletes the pictures of the user."""

from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.exceptions import HomeAssistantError

from ..api import SamsungFrameApiClientError
from ..const import DOMAIN
from ..entities import SamsungFrameEntity


class SamsungFrameDeleteAllPhotosButton(SamsungFrameEntity, ButtonEntity):
    """
    Delete every photo under My Photos, leaving the Art Store untouched.

    It is a configuration entity so auto-generated dashboards leave it out:
    a stray tap wipes the collection.
    """

    _attr_entity_category = EntityCategory.CONFIG
    _attr_icon = "mdi:image-multiple-outline"
    _attr_translation_key = "delete_all_photos"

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
