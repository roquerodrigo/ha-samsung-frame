import pytest
from homeassistant.exceptions import ServiceValidationError


async def test_unknown_entry_is_rejected(call_action, setup_integration):
    with pytest.raises(ServiceValidationError) as error:
        await call_action(
            "delete_artwork", {"config_entry_id": "missing", "content_id": "MY_F0004"}
        )
    assert error.value.translation_key == "entry_not_found"


async def test_unloaded_entry_is_rejected(hass, call_action, setup_integration):
    await hass.config_entries.async_unload(setup_integration.entry_id)
    with pytest.raises(ServiceValidationError) as error:
        await call_action(
            "select_artwork",
            {"config_entry_id": setup_integration.entry_id, "content_id": "MY_F0004"},
        )
    assert error.value.translation_key == "entry_not_loaded"
