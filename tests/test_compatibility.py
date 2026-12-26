"""
Contract with the installations that already exist.

Nothing here can change without a migration: these are identifiers stored in the
registries and in the media browser, attributes and actions used by automations,
and a pairing token that only a person in front of the TV can replace.
"""

from unittest.mock import patch

import pytest
from homeassistant.components.media_source import (
    async_browse_media,
    async_resolve_media,
)
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.service import async_get_all_descriptions
from pytest_homeassistant_custom_component.common import MockConfigEntry
from samsungtvws import SamsungTVArt, exceptions
from samsungtvws.rest import SamsungTVRest

from custom_components.samsung_frame.const import DOMAIN

from . import reframed_pages as pages

DEVICE_ID = "00000000-0000-4000-8000-000000000001"
MAC = "02:00:00:00:00:01"
ENTRY_DATA = {"host": "192.0.2.10", "token": "test-token"}

SENSOR = "sensor.device_1_current_artwork"
SWITCH = "switch.device_1_art_mode"
BUTTON = "button.device_1_delete_all_photos"

ACTIONS = {
    "upload_artwork": {
        "config_entry_id": True,
        "image": True,
        "matte_style": False,
        "matte_color": False,
        "show": False,
        "name": False,
        "replace": False,
    },
    "select_artwork": {"config_entry_id": True, "content_id": True, "show": False},
    "delete_artwork": {"config_entry_id": True, "content_id": True},
    "rename_artwork": {"config_entry_id": True, "content_id": True, "name": True},
}


@pytest.fixture
def tv():
    """Replace what the library sends to the TV, whoever calls it."""
    device = {
        "FrameTVSupport": "true",
        "id": f"uuid:{DEVICE_ID}",
        "modelName": "MODEL0001",
        "name": "Device 1",
        "wifiMac": MAC,
    }
    with (
        patch.object(
            SamsungTVRest, "rest_device_info", return_value={"device": device}
        ),
        patch.multiple(
            SamsungTVArt,
            open=lambda _: None,
            get_artmode=lambda _: "on",
            get_current=lambda _: {"content_id": "MY_F0001"},
            upload=lambda *_, **__: "MY_F0002",
            select_image=lambda *_, **__: None,
        ),
    ):
        yield


@pytest.fixture
async def entry(hass, hass_storage, tv, tmp_path, enable_custom_integrations):
    hass.config.media_dirs = {"local": str(tmp_path)}
    entry = MockConfigEntry(
        domain=DOMAIN,
        version=1,
        title="Device 1",
        unique_id=DEVICE_ID,
        data=ENTRY_DATA,
    )
    hass_storage[f"samsung_frame.{entry.entry_id}.artwork_names"] = {
        "version": 1,
        "key": f"samsung_frame.{entry.entry_id}.artwork_names",
        "data": {"names": {"MY_F0001": "Sunrise"}},
    }
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_the_entry_loads_with_its_token(hass, entry):
    assert entry.state is ConfigEntryState.LOADED
    assert entry.version == 1
    assert dict(entry.data) == ENTRY_DATA
    assert not hass.config_entries.flow.async_progress()


async def test_the_registries_keep_their_ids(hass, entry):
    entities = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    assert {entity.entity_id: entity.unique_id for entity in entities} == {
        SENSOR: f"{DEVICE_ID}_current_artwork",
        SWITCH: f"{DEVICE_ID}_art_mode",
        BUTTON: f"{DEVICE_ID}_delete_all_photos",
    }
    [device] = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    assert device.identifiers == {("samsung_frame", DEVICE_ID)}
    assert device.connections == {(dr.CONNECTION_NETWORK_MAC, MAC)}
    assert (device.name, device.manufacturer, device.model) == (
        "Device 1",
        "Samsung",
        "MODEL0001",
    )


async def test_the_states_and_attributes_are_the_same(hass, entry):
    sensor = hass.states.get(SENSOR)
    assert sensor.state == "Sunrise"
    assert sensor.attributes["content_id"] == "MY_F0001"
    assert sensor.attributes["friendly_name"] == "Device 1 Current artwork"
    assert hass.states.get(SWITCH).state == "on"
    assert hass.states.get(SWITCH).attributes["friendly_name"] == "Device 1 Art mode"
    assert hass.states.get(BUTTON).state == "unknown"


@pytest.mark.parametrize(
    "failure",
    [
        ConnectionRefusedError(),
        TimeoutError(),
        exceptions.ConnectionFailure("Websocket Time out: timed out"),
    ],
)
async def test_the_first_poll_of_a_tv_that_is_off_makes_everything_unavailable(
    hass, entry, failure
):
    with patch.object(SamsungTVArt, "open", side_effect=failure):
        await entry.runtime_data.coordinator.async_refresh()
        await hass.async_block_till_done()
    assert {hass.states.get(entity).state for entity in (SENSOR, SWITCH, BUTTON)} == {
        "unavailable"
    }
    assert dict(entry.data) == ENTRY_DATA


async def test_the_actions_keep_their_fields(hass, entry):
    descriptions = (await async_get_all_descriptions(hass))["samsung_frame"]
    assert {
        action: {
            field: details.get("required", False)
            for field, details in description["fields"].items()
        }
        for action, description in descriptions.items()
    } == ACTIONS


async def test_the_upload_answers_with_the_id_and_the_name(hass, entry, tmp_path):
    (tmp_path / "Garden.jpg").write_bytes(b"\xff\xd8\xffimage")
    response = await hass.services.async_call(
        "samsung_frame",
        "upload_artwork",
        {
            "config_entry_id": entry.entry_id,
            "image": {
                "media_content_id": "media-source://media_source/local/Garden.jpg",
                "media_content_type": "image/jpeg",
            },
        },
        blocking=True,
        return_response=True,
    )
    assert response == {"content_id": "MY_F0002", "name": "Garden"}


async def test_the_media_source_keeps_its_identifiers(hass, entry, aioclient_mock):
    root = "media-source://samsung_frame"
    gallery = "https://www.reframed.gallery"
    aioclient_mock.get(f"{gallery}/recent", text=pages.RECENT)
    aioclient_mock.get(f"{gallery}/collections", text=pages.COLLECTIONS)
    aioclient_mock.get(f"{gallery}/artists", text=pages.ARTISTS_A_C)

    async def children(identifier):
        folder = await async_browse_media(hass, f"{root}{identifier}")
        return [child.media_content_id.removeprefix(root) for child in folder.children]

    assert await children("") == ["/recent", "/collections", "/artists"]
    assert (await children("/recent"))[0] == f"/artwork/{pages.MONET_SUNRISE}"
    assert (await children("/collections"))[0] == "/collection/after-the-storm"
    assert await children("/artists") == ["/artist-index/1", "/artist-index/2"]
    assert await children("/artist-index/1") == ["/artist/claude-monet"]
    artwork = await async_resolve_media(
        hass, f"{root}/artwork/{pages.MONET_SUNRISE}", None
    )
    assert artwork.url == (
        f"https://cdn.reframed.gallery/originals/{pages.MONET_SUNRISE}"
    )
