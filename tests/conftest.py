from typing import TYPE_CHECKING
from unittest.mock import AsyncMock, patch

import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.samsung_frame.const import DOMAIN
from custom_components.samsung_frame.models import (
    SamsungFrameArtState,
    SamsungFrameDeviceInfo,
    SamsungFrameUploadedArtwork,
)

if TYPE_CHECKING:
    from collections.abc import Generator


DEVICE_ID = "784b12b6-0e03-4fd9-9c41-92eefcba3657"
HOST = "192.168.1.50"
TOKEN = "12345678"

DEVICE_INFO = SamsungFrameDeviceInfo(
    device_id=DEVICE_ID,
    name="Living Room TV",
    model_name="QN55LS03FAGXZD",
    mac="74:6d:fa:63:59:4d",
    frame_tv_support=True,
)

ART_STATE = SamsungFrameArtState(art_mode=True, current_artwork_id="MY_F0004")


@pytest.fixture(autouse=True)
def fail_on_deprecated_usage(caplog) -> Generator:
    yield
    assert not [
        record.getMessage()
        for phase in ("setup", "call")
        for record in caplog.get_records(phase)
        if record.name == "homeassistant.helpers.frame"
    ]


@pytest.fixture
def mock_api_client() -> Generator:
    with patch("custom_components.samsung_frame.SamsungFrameApiClient") as mock_class:
        instance = mock_class.return_value
        instance.async_get_device_info = AsyncMock(return_value=DEVICE_INFO)
        instance.async_get_art_state = AsyncMock(return_value=ART_STATE)
        instance.async_set_art_mode = AsyncMock(return_value=None)
        instance.async_upload_artwork = AsyncMock(
            return_value=SamsungFrameUploadedArtwork("MY_F0020", is_shown=True)
        )
        instance.async_select_artwork = AsyncMock(return_value=None)
        instance.async_delete_artwork = AsyncMock(return_value=None)
        instance.async_delete_photos = AsyncMock(return_value=())
        instance.async_delete_all_photos = AsyncMock(return_value=())
        instance.revoked_token = None
        instance.async_close = AsyncMock(return_value=None)
        yield instance


@pytest.fixture
def config_entry():
    return MockConfigEntry(
        domain=DOMAIN,
        title="Living Room TV",
        data={"host": HOST, "token": TOKEN},
        unique_id=DEVICE_ID,
    )


@pytest.fixture
async def setup_integration(hass, mock_api_client, config_entry):
    config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    return config_entry
