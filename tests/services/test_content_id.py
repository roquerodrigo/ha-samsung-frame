import pytest
from homeassistant.exceptions import ServiceValidationError

from custom_components.samsung_frame.services.content_id import validated_content_id


@pytest.mark.parametrize("content_id", ["MY_F0017", "SAM-S0100", "MY-F0001"])
def test_the_ids_of_the_tv_are_accepted(content_id):
    assert validated_content_id(f" {content_id} ") == content_id


@pytest.mark.parametrize("content_id", ["", "  ", "MY F0017", "MY_F0017\n1", "x" * 65])
def test_anything_else_is_refused(content_id):
    with pytest.raises(ServiceValidationError) as error:
        validated_content_id(content_id)
    assert error.value.translation_key == "invalid_content_id"


@pytest.mark.parametrize(
    ("action", "extra"),
    [("select_artwork", {}), ("delete_artwork", {}), ("rename_artwork", {"name": "x"})],
)
async def test_every_action_checks_the_id_before_the_tv_is_reached(
    call_action, setup_integration, mock_api_client, action, extra
):
    data = {"config_entry_id": setup_integration.entry_id, "content_id": " ", **extra}
    with pytest.raises(ServiceValidationError) as error:
        await call_action(action, data)
    assert error.value.translation_key == "invalid_content_id"
    mock_api_client.async_select_artwork.assert_not_awaited()
    mock_api_client.async_delete_artwork.assert_not_awaited()
